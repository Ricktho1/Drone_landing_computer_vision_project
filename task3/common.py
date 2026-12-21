"""Shared helpers for Task 3 (rotation of the AO).

- Session registry (which video, which AO, which calibration)
- Video + per-frame timestamp reading
- AO initialisation with the Task 1 segmentation (run once, not timed)
- Fast per-frame circle tracking (follows the swing, ~1 ms per frame)
- Lifting image points onto the sphere (perspective model with K, or orthographic)
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import csv
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.join(ROOT, "task1"))   # Task 1 is imported, never modified

REC = os.path.join(DATA, "recordings", "recordings")
CAL_NOV = os.path.join(DATA, "stereo_pairs", "stereo_calibration.npz")          # rig used on 27/11
CAL_DEC = os.path.join(DATA, "Stereo Share", "stereo_calibration.npz")           # rig used on 03/12
SYNC = os.path.join(DATA, "Synced", "Floor6andGnow2_20261207_205155")           # two cameras, 07/12

# name -> (folder, AO type, calibration file, short description of the view)
SESSIONS = {
    "side":       (os.path.join(REC, "20261127_190136"), "earth", CAL_NOV, "side view, level with the AO"),
    "above":      (os.path.join(REC, "20261127_192908"), "earth", CAL_NOV, "oblique view from an upper floor"),
    "bottom":     (os.path.join(REC, "20261127_194333"), "earth", CAL_NOV, "bottom view, close, looking up"),
    "bottom2":    (os.path.join(REC, "20261127_200254"), "earth", CAL_NOV, "bottom view, tilted, looking up"),
    "sun":        (os.path.join(DATA, "Stereo Share", "JV_20261203_203426"), "sun", CAL_DEC, "side view, Sun AO"),
    # 30-min single-camera take of 08/12 (recording.json: standalone, view 6, 30 fps). Its own
    # calibration file was not shared, so the intrinsics of the same camera model (Arducam OV9782,
    # 1280x800) from the 03/12 rig calibration are used - see the sensitivity test in the README.
    "sun30":      (os.path.join(ROOT, "Dataset", "Task3_video"), "sun", CAL_DEC,
                   "side view, Sun AO, 30-min take", "video.mp4"),   # shared with Tasks 2 and 4
    # 07/12 two-camera take (Synced/): two laptops recording at the same time on one network-synced
    # clock (t_s in timestamps.csv), each camera with its own ChArUco calibration
    "sync_floorG": (SYNC, "sun", os.path.join(DATA, "Synced", "camera_calibration.npz"),
                    "bottom view from the ground floor, Sun AO (two-camera take)", "video.mp4"),
    "sync_floor6": (os.path.join(SYNC, "Follower"), "sun", os.path.join(SYNC, "Follower", "camera_calibration.npz"),
                    "side view from the 6th floor, Sun AO (two-camera take)", "video.mp4"),
}


# ----------------------------------------------------------------------------------------------
# I/O
# ----------------------------------------------------------------------------------------------
def read_timestamps(folder, side="left"):
    """Per-frame capture times in seconds. The recordings have a variable frame rate
    (14-31 fps, with jitter), so the container FPS must NOT be used for timing."""
    path = os.path.join(folder, "timestamps.csv")
    if not os.path.exists(path):
        return None
    rows = list(csv.DictReader(open(path)))
    # 27/11 files: time_s | 03/12 file: left_s/right_s | 08/12 file: t_s (capture time; rows with
    # repeat=1 are duplicated frames that carry the previous capture time and are skipped by run())
    key = next(k for k in (f"{side}_s", "time_s", "t_s") if k in rows[0])
    return np.array([float(r[key]) for r in rows])


def load_calibration(cal_file, side="left"):
    """K, dist for one camera of a stereo rig (K1/D1, K2/D2), or of a single camera (K/D), or
    (None, None)."""
    if cal_file is None or not os.path.exists(cal_file):
        return None, None
    d = np.load(cal_file, allow_pickle=True)
    if "K" in d:
        return d["K"], d["D"]
    k = "1" if side == "left" else "2"
    return d["K" + k], d["D" + k]


def ensure_joined(path):
    """GitHub LFS refuses files over 2 GB, so the 4 GB 30-min take is stored as byte-exact parts
    (<path>.part00, .part01, ... made with `split -b`). If <path> is missing, join the parts once and
    check the result against <path>.sha256 (written from the original file)."""
    if os.path.exists(path):
        return path
    parts = sorted(p for p in os.listdir(os.path.dirname(path))
                   if p.startswith(os.path.basename(path) + ".part"))
    if not parts:
        return path
    import hashlib
    print(f"joining {len(parts)} parts into {path} (once) ...")
    h, tmp = hashlib.sha256(), path + ".joining"
    with open(tmp, "wb") as out:
        for p in parts:
            with open(os.path.join(os.path.dirname(path), p), "rb") as f:
                while chunk := f.read(1 << 24):
                    out.write(chunk)
                    h.update(chunk)
    ref = path + ".sha256"
    if os.path.exists(ref) and open(ref).read().split()[0] != h.hexdigest():
        os.remove(tmp)
        raise IOError(f"joined {path} does not match {ref}; are the LFS parts downloaded (git lfs pull)?")
    os.replace(tmp, path)
    return path


def session(name, side="left"):
    folder, ao, cal, desc, *video = SESSIONS[name]
    K, D = load_calibration(cal, side)
    vid = ensure_joined(os.path.join(folder, video[0] if video else f"{side}.mp4"))
    return dict(name=name, video=vid, ts=read_timestamps(folder, side),
                ao=ao, K=K, D=D, desc=desc, side=side)


class VideoSource:
    """Frames + capture times. Works for a file (with or without timestamps.csv) and for a live
    camera index (times from the wall clock, so only the current frame is ever available)."""

    def __init__(self, src, ts=None, start=0):
        self.live = isinstance(src, int)
        self.cap = cv2.VideoCapture(src)
        if not self.cap.isOpened():
            raise IOError(f"cannot open {src}")
        self.ts = ts
        self.i = start
        if start:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, start)
        self.fps_nominal = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) if not self.live else -1
        self.t0 = time.perf_counter()

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None, None, None
        if self.live:
            t = time.perf_counter() - self.t0
        elif self.ts is not None and self.i < len(self.ts):
            t = self.ts[self.i]
        else:
            t = self.i / self.fps_nominal
        i = self.i
        self.i += 1
        return i, t, frame


# ----------------------------------------------------------------------------------------------
# AO localisation
# ----------------------------------------------------------------------------------------------
def init_circle_multi(frames, ao="earth"):
    """Median circle of the Task 1 segmentation over several frames (initialisation, not timed)."""
    cs = np.array([init_circle(f, ao) for f in frames])
    return tuple(np.median(cs, axis=0))


def init_circle(frame, ao="earth"):
    """Initial AO circle (cx, cy, r) in full-res pixels, from the Task 1 combined method
    (colour + Hough + GrabCut). ~0.4-1.3 s: used only at initialisation."""
    from combined_segmentation import segment_combined
    mask = segment_combined(frame, ao=ao)
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        raise RuntimeError("Task 1 segmentation found no AO in the first frame")
    c = max(cs, key=cv2.contourArea)
    if len(c) >= 5:
        (cx, cy), (a, b), _ = cv2.fitEllipse(c)
        r = 0.25 * (a + b)
    else:
        (cx, cy), r = cv2.minEnclosingCircle(c)
    # the contour is clipped by the image border when the AO leaves the frame (bottom view):
    # fit the circle only to contour points that are not on the border
    h, w = mask.shape
    p = c[:, 0, :].astype(float)
    inner = (p[:, 0] > 2) & (p[:, 0] < w - 3) & (p[:, 1] > 2) & (p[:, 1] < h - 3)
    if inner.sum() < len(p) * 0.9 and inner.sum() > 20:
        cx, cy, r = fit_circle(p[inner])
    return float(cx), float(cy), float(r)


def fit_circle(p):
    """Algebraic (Kasa) least-squares circle fit."""
    x, y = p[:, 0], p[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones_like(x)]
    b = x ** 2 + y ** 2
    # cv2.solve instead of np.linalg (the numpy LAPACK DLL crashes in this Anaconda install)
    _, sol = cv2.solve(A, b.reshape(-1, 1), flags=cv2.DECOMP_SVD)
    cx, cy, c = sol.ravel()
    return cx, cy, np.sqrt(c + cx ** 2 + cy ** 2)


def fit_centre(p, c0, r, iters=5):
    """Centre of a circle of KNOWN radius r through points p (Gauss-Newton from c0)."""
    c = np.array(c0, float)
    for _ in range(iters):
        d = p - c
        n = np.hypot(d[:, 0], d[:, 1]) + 1e-9
        res = n - r
        J = -d / n[:, None]                                    # d(res)/d(c)
        JTJ = J.T @ J
        step = -np.array([[JTJ[1, 1], -JTJ[0, 1]], [-JTJ[1, 0], JTJ[0, 0]]]) @ (J.T @ res) / \
            (JTJ[0, 0] * JTJ[1, 1] - JTJ[0, 1] * JTJ[1, 0] + 1e-12)
        c += step
        if np.hypot(*step) < 1e-3:
            break
    return np.array([c[0], c[1], r])


class CircleTracker:
    """Follows the AO outline from frame to frame (the AO swings slightly).

    Along 180 rays from the current centre, the strongest radial image gradient within +-`band`
    pixels of the current radius is located with sub-pixel accuracy (parabola through the peak).
    A least-squares circle is fitted to these edge points (outliers rejected), then smoothed in time:
    the centre with time constant `tau_c`, the radius (a sphere does not change size) with `tau_r`.
    With fixed_radius (default) only the centre is fitted and the radius stays at its initial value:
    a rigid sphere's image radius changes by < 1 % with the small swing, while a free radius was seen to
    drift by up to 10 % when the edge search locked onto bright cloud/ocean edges inside the AO.
    Only the outline is used, never the texture, so it does not depend on the AO's appearance.
    Runs on the half-resolution grey image that the rotation estimator already uses.

    Why it matters: a centre error of d pixels looks like a rotation of d / r radians, which at
    ~1 deg/s is as large as the true rotation within one second if d is only ~3 px."""

    def __init__(self, circle, scale=0.5, n_angles=180, band=5.0, tau_c=0.5, tau_r=5.0, fixed_radius=True):
        self.c = np.array(circle, float) * scale
        self.fixed_radius = fixed_radius
        self.scale, self.band, self.tau_c, self.tau_r = scale, band, tau_c, tau_r
        a = np.linspace(0, 2 * np.pi, n_angles, endpoint=False)
        self.cos, self.sin = np.cos(a), np.sin(a)
        self.off = np.arange(-band, band + 0.01, 0.5)
        self.t = None
        self.raw = self.c.copy()

    def measure(self, gray_small):
        h, w = gray_small.shape
        g = cv2.GaussianBlur(gray_small, (5, 5), 0)
        gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
        cx, cy, r = self.c
        rr = r + self.off[None, :]                                     # (1, D)
        X = (cx + rr * self.cos[:, None]).astype(np.float32)           # (A, D)
        Y = (cy + rr * self.sin[:, None]).astype(np.float32)
        sx = cv2.remap(gx, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        sy = cv2.remap(gy, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        prof = np.abs(sx * self.cos[:, None] + sy * self.sin[:, None])
        inside = (X[:, 0] > 2) & (X[:, -1] > 2) & (X[:, 0] < w - 3) & (X[:, -1] < w - 3) & \
                 (Y[:, 0] > 2) & (Y[:, -1] > 2) & (Y[:, 0] < h - 3) & (Y[:, -1] < h - 3)
        k = np.clip(prof.argmax(1), 1, len(self.off) - 2)
        a = np.arange(len(k))
        y0, y1, y2 = prof[a, k - 1], prof[a, k], prof[a, k + 1]
        den = y0 - 2 * y1 + y2
        sub = np.where(np.abs(den) > 1e-6, 0.5 * (y0 - y2) / den, 0.0)
        rad = r + self.off[k] + 0.5 * np.clip(sub, -1, 1)
        strong = prof[a, k] > 0.3 * np.median(prof[a, k][inside]) if inside.any() else inside
        ok = inside & strong
        if ok.sum() < 20:
            return None
        pts = np.c_[cx + rad * self.cos, cy + rad * self.sin][ok]
        fitter = (lambda p: fit_centre(p, self.c[:2], r)) if self.fixed_radius else (lambda p: np.array(fit_circle(p)))
        fit = fitter(pts)
        for _ in range(2):                                             # reject outliers, refit
            e = np.abs(np.hypot(pts[:, 0] - fit[0], pts[:, 1] - fit[1]) - fit[2])
            keep = e < max(2.5 * np.median(e), 0.5)
            if keep.sum() < 20:
                break
            fit = fitter(pts[keep])
        if abs(fit[2] - r) > 2 * self.band or np.hypot(*(fit[:2] - self.c[:2])) > 2 * self.band:
            return None                                               # implausible jump: ignore frame
        return fit

    def update(self, gray_small, t=None):
        m = self.measure(gray_small)
        if m is not None:
            self.raw = m
            if self.t is None or t is None:
                self.c = m
            else:
                dt = max(t - self.t, 0.0)
                ac, ar = 1 - np.exp(-dt / self.tau_c), 1 - np.exp(-dt / self.tau_r)
                self.c = np.r_[self.c[:2] + ac * (m[:2] - self.c[:2]), self.c[2] + ar * (m[2] - self.c[2])]
        self.t = t
        return self.c / self.scale                                     # full-res (cx, cy, r)


# ----------------------------------------------------------------------------------------------
# Image -> sphere
# ----------------------------------------------------------------------------------------------
def lift_to_sphere(pts, circle, K=None, D=None):
    """Map image points (N,2, full-res pixels) on the AO onto the unit sphere, centred on the
    AO centre, in camera axes (x right, y down, z forward).

    Perspective (K given): the AO is a sphere seen under angular radius alpha. Put the centre at
    distance 1/sin(alpha) along the ray through the disc centre, and intersect each pixel ray with
    the unit sphere (near intersection). Scale is irrelevant for rotation angles.
    Orthographic (no K): z = -sqrt(1 - x^2 - y^2), with x, y normalised by the radius."""
    cx, cy, r = circle
    pts = np.asarray(pts, float).reshape(-1, 2)
    if K is None:
        x = (pts[:, 0] - cx) / r
        y = (pts[:, 1] - cy) / r
        z = -np.sqrt(np.clip(1 - x ** 2 - y ** 2, 0, None))
        P = np.c_[x, y, z]
        return P / np.linalg.norm(P, axis=1, keepdims=True)

    def rays(p):
        u = cv2.undistortPoints(p.reshape(-1, 1, 2).astype(np.float64), K, D).reshape(-1, 2)
        v = np.c_[u, np.ones(len(u))]
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    rim = np.array([[cx, cy], [cx + r, cy], [cx - r, cy], [cx, cy + r], [cx, cy - r]])
    rr = rays(rim)
    c = rr[0]
    alpha = np.mean(np.arccos(np.clip(rr[1:] @ c, -1, 1)))
    C = c / np.sin(alpha)
    d = rays(pts)
    dc = d @ C
    disc = dc ** 2 - (C @ C - 1)
    t = dc - np.sqrt(np.clip(disc, 0, None))
    P = t[:, None] * d - C
    return P / np.linalg.norm(P, axis=1, keepdims=True)


def kabsch(P, Q):
    """Rotation R minimising sum |R p_i - q_i|^2 (both centred on the sphere centre)."""
    H = (P.T @ Q).astype(np.float64)
    _, U, Vt = cv2.SVDecomp(H)            # cv2 instead of np.linalg.svd (numpy LAPACK DLL crashes here)
    M = Vt.T @ U.T
    d = 1.0 if det3(M) >= 0 else -1.0
    return Vt.T @ np.diag([1, 1, d]) @ U.T


def det3(M):
    return float(M[0] @ np.cross(M[1], M[2]))


def rotation_angle_axis(R):
    ang = np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    ax = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    n = np.linalg.norm(ax)
    return ang, (ax / n if n > 1e-12 else np.array([0.0, 0.0, 0.0]))


if __name__ == "__main__":
    # `python common.py`: rebuild the 4 GB 30-min video from its LFS parts once (also for Tasks 2, 4)
    print(ensure_joined(os.path.join(ROOT, "Dataset", "Task3_video", "video.mp4")))
