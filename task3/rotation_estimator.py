"""Task 3e - real-time angular velocity of the AO (causal: only the current and past frames).

Pipeline per frame (all on a half-resolution grey image):
  1. Circle tracker   - follow the AO outline (swing) .......................... common.CircleTracker
  2. KLT tracking     - pyramidal Lucas-Kanade of corner features inside the AO, forward-backward checked
  3. Keyframes        - every `key_dt` s new Shi-Tomasi corners are seeded inside the AO disc and
                        their lifted 3-D sphere positions are stored
  4. Lift + Kabsch    - current positions of a keyframe's surviving tracks are lifted onto the sphere and
                        the 3-D rotation keyframe->now is solved in closed form (SVD), with outlier rejection
  5. Rate             - omega = angle / (t_now - t_key), using a keyframe ~`window` s old.
                        The rotation vector is projected on the running mean spin axis, which removes the
                        small pendulum (swing) rotations about horizontal axes.
  6. Smoothing        - median of the last `smooth` s of omega -> period T = 2*pi / omega

Nothing here depends on the AO's colours (only on texture + round outline), and the 3-D fit does not
assume where the rotation axis is in the image, so the same code works for side and bottom views.

Run (prints "FPS: x / Processing time: y" for every frame, visualisation off):
    python rotation_estimator.py --session side
    python rotation_estimator.py --session bottom --show          # with visualisation
    python rotation_estimator.py --video my.mp4 --ao earth         # any video (times from fps)
    python rotation_estimator.py --camera 0 --show                 # live camera
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import argparse
import time
from collections import deque

import cv2
import numpy as np

import common as C


class RotationEstimator:
    def __init__(self, circle, K=None, D=None, scale=0.5, window=2.0, key_dt=0.2, smooth=10.0,
                 max_corners=120, min_pts=12, inner=0.85, tau_axis=60.0, tau_c=0.5, signed=True):
        self.scale = scale
        self.K, self.D = K, D
        self.window, self.key_dt, self.smooth = window, key_dt, smooth
        self.max_corners, self.min_pts, self.inner = max_corners, min_pts, inner
        self.tracker = C.CircleTracker(circle, scale=scale, tau_c=tau_c)
        self.signed = signed
        self.spin_sign = 0.0               # running sum of the signed spin: the AO turns one way only
        self.circle = np.array(circle, float)
        self.prev = None
        self.keys = []                     # dicts: t, P (lifted pts at key time), pts (current 2-D, small res)
        self.last_key_t = -1e9
        self.axis_mean = None              # running spin axis (camera frame)
        self.M = np.zeros((3, 3))          # decaying sum of rv rv^T (sign-free, weighted by rotation size)
        self.tau_axis = tau_axis
        self.t_axis = None
        self.hist = deque()                # (t, omega) for smoothing
        self.phi_t, self.phi = [], []      # accumulated spin angle (rad) vs time, for the cycle period
        self.w_last, self.t_last = None, None
        self.lk = dict(winSize=(21, 21), maxLevel=3,
                       criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.03))

    # ------------------------------------------------------------------------------------------
    def _disc_mask(self, shape, radius_frac):
        m = np.zeros(shape, np.uint8)
        cx, cy, r = self.circle * self.scale
        cv2.circle(m, (int(round(cx)), int(round(cy))), int(radius_frac * r), 255, -1)
        return m

    def _seed(self, gray, t):
        pts = cv2.goodFeaturesToTrack(gray, self.max_corners, 0.01, 7, mask=self._disc_mask(gray.shape, self.inner))
        if pts is None or len(pts) < self.min_pts:
            return
        pts = pts.reshape(-1, 2)
        P = C.lift_to_sphere(pts / self.scale, self.circle, self.K, self.D)
        self.keys.append(dict(t=t, P=P, pts=pts.astype(np.float32)))
        self.last_key_t = t

    def _track(self, gray):
        if not self.keys:
            return
        allp = np.concatenate([k["pts"] for k in self.keys]).reshape(-1, 1, 2)
        nxt, st, _ = cv2.calcOpticalFlowPyrLK(self.prev, gray, allp, None, **self.lk)
        back, st2, _ = cv2.calcOpticalFlowPyrLK(gray, self.prev, nxt, None, **self.lk)
        fb = np.linalg.norm((allp - back).reshape(-1, 2), axis=1)
        good = (st.ravel() == 1) & (st2.ravel() == 1) & (fb < 0.5)
        nxt = nxt.reshape(-1, 2)
        # drop points that slid off the visible disc (limb: foreshortened, background leaks in)
        cx, cy, r = self.circle * self.scale
        good &= np.hypot(nxt[:, 0] - cx, nxt[:, 1] - cy) < 0.95 * r
        i = 0
        for k in self.keys:
            n = len(k["pts"])
            g = good[i:i + n]
            k["pts"], k["P"] = nxt[i:i + n][g], k["P"][g]
            i += n
        self.keys = [k for k in self.keys if len(k["pts"]) >= self.min_pts]

    def _rotation(self, key):
        Q = C.lift_to_sphere(key["pts"] / self.scale, self.circle, self.K, self.D)
        P = key["P"]
        keep = np.ones(len(P), bool)
        for _ in range(3):                                   # fit, reject outliers, refit
            R = C.kabsch(P[keep], Q[keep])
            e = np.linalg.norm(P @ R.T - Q, axis=1)
            thr = max(3.0 * np.median(e[keep]), 1e-4)
            new = e < thr
            if new.sum() < self.min_pts or (new == keep).all():
                break
            keep = new
        ang, ax = C.rotation_angle_axis(R)
        return ang, ax, int(keep.sum()), float(np.median(e[keep]))

    # ------------------------------------------------------------------------------------------
    def process(self, frame, t):
        """One frame in, current estimate out (dict). Only past frames are used."""
        small = cv2.resize(frame, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        self.circle = self.tracker.update(gray, t)
        if self.prev is not None:
            self._track(gray)
        self.prev = gray
        if t - self.last_key_t >= self.key_dt:
            self._seed(gray, t)

        out = dict(t=t, cx=self.circle[0], cy=self.circle[1], r=self.circle[2], omega=np.nan,
                   omega_raw=np.nan, omega_smooth=np.nan, period=np.nan, period_smooth=np.nan,
                   ax=np.nan, ay=np.nan, az=np.nan, npts=0, resid=np.nan, dt_key=np.nan,
                   phi=np.nan, period_cycle=np.nan)
        self._integrate(t)
        if self.phi:
            out.update(phi=self.phi[-1], period_cycle=self._cycle_period(t))
        # keyframe closest to `window` seconds old (older ones are kept up to 2*window)
        self.keys = [k for k in self.keys if t - k["t"] <= 2 * self.window]
        cands = [k for k in self.keys if t - k["t"] >= 0.5 * self.window]
        if not cands:
            return out
        key = min(cands, key=lambda k: abs((t - k["t"]) - self.window))
        ang, ax, n, res = self._rotation(key)
        dt = t - key["t"]
        if n < self.min_pts or ang <= 0:
            return out
        rv = ang * ax                                         # rotation vector over dt
        # Spin axis = dominant eigenvector of a decaying sum of rv rv^T (time constant tau_axis).
        # Sign-free and weighted by the rotation size, so frames with little/noisy rotation and the
        # small swing rotations about horizontal axes hardly move it.
        decay = np.exp(-(t - self.t_axis) / self.tau_axis) if self.t_axis is not None else 0.0
        self.M = decay * self.M + np.outer(rv, rv) / dt ** 2
        self.t_axis = t
        evals, evecs = np.linalg.eigh(self.M)
        a = evecs[:, -1]
        if self.axis_mean is not None and a @ self.axis_mean < 0:
            a = -a                                              # keep the reported sign continuous
        self.axis_mean = a
        ws_ = (rv @ self.axis_mean) / dt                       # signed spin about the axis (rad/s)
        if self.signed:
            # The AO always turns the same way, so keep the sign: zero-mean errors (e.g. the circle
            # centre lagging the swing) then cancel instead of being folded positive by abs().
            self.spin_sign += ws_
            w = ws_ * (1.0 if self.spin_sign >= 0 else -1.0)
        else:
            w = abs(ws_)
        self.hist.append((t, w))
        while self.hist and t - self.hist[0][0] > self.smooth:
            self.hist.popleft()
        ws = float(np.median([h[1] for h in self.hist]))
        self.w_last = w
        out.update(phi=self.phi[-1] if self.phi else np.nan, period_cycle=self._cycle_period(t))
        out.update(omega=w, omega_raw=ang / dt, omega_smooth=ws, period=2 * np.pi / w,
                   period_smooth=2 * np.pi / ws, ax=self.axis_mean[0], ay=self.axis_mean[1],
                   az=self.axis_mean[2], npts=n, resid=res, dt_key=dt)
        return out

    def _integrate(self, t):
        """Accumulated spin angle: integrate the latest omega over time (held through frames
        without an estimate). Only past values are used."""
        if self.w_last is None:
            self.t_last = t
            return
        self.phi.append((self.phi[-1] if self.phi else 0.0) + self.w_last * (t - self.t_last))
        self.phi_t.append(t)
        self.t_last = t

    def _cycle_period(self, t):
        """Duration of the last full turn: t - t' with phi(t') = phi(t) - 2*pi (causal).
        Available once the AO has turned 360 deg since the start."""
        if not self.phi or self.phi[-1] < 2 * np.pi:
            return np.nan
        target = self.phi[-1] - 2 * np.pi
        k = int(np.searchsorted(self.phi, target))
        if k == 0:
            return t - self.phi_t[0]
        p0, p1, t0, t1 = self.phi[k - 1], self.phi[k], self.phi_t[k - 1], self.phi_t[k]
        tt = t0 + (target - p0) / (p1 - p0) * (t1 - t0) if p1 > p0 else t0
        return t - tt

    def draw(self, frame, est):
        vis = frame.copy()
        cx, cy, r = self.circle
        cv2.circle(vis, (int(cx), int(cy)), int(r), (0, 255, 0), 2)
        for k in self.keys:
            for p in k["pts"] / self.scale:
                cv2.circle(vis, (int(p[0]), int(p[1])), 2, (0, 255, 255), -1)
        if np.isfinite(est["omega"]):
            txt = f"w={np.degrees(est['omega_smooth']):.2f} deg/s  T={est['period_smooth']:.0f} s/rot"
            if np.isfinite(est["period_cycle"]):
                txt += f"  last cycle {est['period_cycle']:.0f} s"
            cv2.putText(vis, txt, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
            a = np.array([est["ax"], est["ay"]])
            cv2.arrowedLine(vis, (int(cx), int(cy)), (int(cx + 0.8 * r * a[0]), int(cy + 0.8 * r * a[1])),
                            (255, 0, 255), 3)
        return vis


# ----------------------------------------------------------------------------------------------
def run(src, ts=None, ao="earth", K=None, D=None, show=False, verbose=True, max_frames=None,
        start=0, csv_out=None, **kw):
    """Run the estimator on a video/camera. Returns a list of per-frame dicts (with timing)."""
    circle = init_from_video(src, ts, ao, start)              # initialisation: not timed (brief, item 5)
    vs = C.VideoSource(src, ts, start=start)
    i, t, frame = vs.read()
    est = RotationEstimator(circle, K, D, **kw)
    rows = []
    t_prev = None
    while frame is not None:
        if t_prev is not None and t <= t_prev:            # repeated frame (same capture time): skip
            i, t, frame = vs.read()
            continue
        t0 = time.perf_counter()
        e = est.process(frame, t)
        proc = time.perf_counter() - t0
        fps = 1.0 / (t - t_prev) if t_prev is not None and t > t_prev else vs.fps_nominal
        e.update(frame=i, proc=proc, fps=fps)
        if show:
            t1 = time.perf_counter()
            cv2.imshow("rotation", cv2.resize(est.draw(frame, e), None, fx=0.6, fy=0.6))
            if cv2.waitKey(1) & 0xFF == 27:
                break
            e["proc_vis"] = time.perf_counter() - t1 + proc
        rows.append(e)
        if verbose:
            extra = f" / omega: {np.degrees(e['omega_smooth']):.3f} deg/s / T: {e['period_smooth']:.2f} s" \
                if np.isfinite(e["omega_smooth"]) else ""
            print(f"FPS: {fps:.1f} / Processing time: {proc:.4f}s{extra}")
        t_prev = t
        if max_frames and len(rows) >= max_frames:
            break
        i, t, frame = vs.read()
    if show:
        cv2.destroyAllWindows()
    if csv_out:
        save_rows(rows, csv_out)
    return rows


def init_from_video(src, ts, ao, start=0, n=5, spacing=0.5):
    """AO circle for initialisation: Task 1 segmentation on the first n frames `spacing` s apart
    (median). For a live camera only the current frames are used, so nothing from the future."""
    vs = C.VideoSource(src, ts, start=start)
    frames, t_next = [], None
    while len(frames) < n:
        i, t, f = vs.read()
        if f is None:
            break
        if t_next is None or t >= t_next:
            frames.append(f)
            t_next = t + spacing
    vs.cap.release()
    return C.init_circle_multi(frames, ao)


def save_rows(rows, path):
    keys = list(rows[-1].keys())
    with open(path, "w") as f:
        f.write(",".join(keys) + "\n")
        for r in rows:
            f.write(",".join(f"{r.get(k, np.nan):.6g}" for k in keys) + "\n")


def load_rows(path):
    d = np.genfromtxt(path, delimiter=",", names=True)
    return {k: d[k] for k in d.dtype.names}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", choices=list(C.SESSIONS))
    ap.add_argument("--side", default="left")
    ap.add_argument("--video")
    ap.add_argument("--timestamps", help="timestamps.csv for --video (optional)")
    ap.add_argument("--camera", type=int)
    ap.add_argument("--ao", default="earth", choices=["earth", "sun"])
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--max-frames", type=int)
    ap.add_argument("--csv")
    a = ap.parse_args()
    if a.session:
        s = C.session(a.session, a.side)
        run(s["video"], s["ts"], s["ao"], s["K"], s["D"], show=a.show, max_frames=a.max_frames, csv_out=a.csv)
    elif a.video:
        ts = C.read_timestamps(os.path.dirname(a.timestamps)) if a.timestamps else None
        run(a.video, ts, a.ao, show=a.show, max_frames=a.max_frames, csv_out=a.csv)
    else:
        run(a.camera if a.camera is not None else 0, None, a.ao, show=a.show, csv_out=a.csv)
