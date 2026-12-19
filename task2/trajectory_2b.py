"""2b - Movement of the AO centre over time (static camera).

For every `step`-th frame pair of a recording:
  1. rectify left and right, segment the AO in both (segment_orange)
  2. centre (u, v) and radius r in each image with the robust circle fit from 2a
  3. distance from stereo:  Z = f * B / (u_left - u_right)
  4. camera-motion compensation: background features (outside the AO) of the first frame are
     tracked into the current frame (pyramidal Lucas-Kanade) and a rotation+translation+scale is
     fitted with RANSAC; the AO centre is mapped back into the first frame's coordinates.
     Needed because the "static" side-view camera was knocked at t = 288 s: the whole background
     moved ~10 px, which without this looked like a sudden jump of the AO.

Pixels are converted to metres with the MEAN distance Z0 of the whole recording,
X = (u - cx) * Z0 / f,  Y = (v - cy) * Z0 / f, because a per-frame stereo Z is much noisier than u, v
(at 17 m one pixel of disparity is ~0.2 m of depth). The movement along the viewing direction is
taken from the per-frame stereo Z and is therefore much noisier.

Axes are the rectified left camera's: X right, Y down, Z forward.
  - side view (Floor6, camera roughly level):  X and Z horizontal, Y vertical
  - bottom view (FloorG, camera looking up):   X and Y roughly horizontal, Z mostly vertical

Time comes from timestamps.csv (NOT the fps in the video file, which is wrong).

Outputs (run from inside task2/):
  results/trajectory_<rec>.csv    per-frame values (cache: delete it to recompute)
  results/trajectory_<rec>.json   summary used in the report and by task4/velocity_4b.py
  figures/trajectory_2b_<rec>.png

Usage:  python trajectory_2b.py                      (both 10-min recordings, every 3rd frame)
        python trajectory_2b.py Floor6_20261207_170506 --step 1
"""
import argparse
import csv
import json
import time
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from centroid_2a import centre_circle
from segment_orange import segment_orange
from stereo_utils import SIDE_LONG, BOTTOM_LONG, load_calib, iter_frame_pairs, read_frame_pair

RESULTS = Path("results")
# u, v: raw centre in the left image; u_ref, v_ref: the same after camera-motion compensation
FIELDS = ["frame", "t", "u", "v", "r", "u_right", "v_right", "r_right", "Z",
          "u_ref", "v_ref", "cam_dx", "cam_dy"]
LK = dict(winSize=(21, 21), maxLevel=3)


class CameraMotion:
    """Motion of the camera relative to the first frame, from background features."""

    def __init__(self, gray, ao_mask):
        bg = 255 - cv2.dilate(ao_mask, np.ones((61, 61), np.uint8))   # AO and its glow excluded
        self.ref = gray
        self.pts = cv2.goodFeaturesToTrack(gray, 600, 0.01, 10, mask=bg)

    def to_reference(self, gray, u, v):
        """(u, v) in the current frame -> first-frame coordinates; also the shift at the image centre."""
        cur, st, _ = cv2.calcOpticalFlowPyrLK(self.ref, gray, self.pts, None, **LK)
        back, st2, _ = cv2.calcOpticalFlowPyrLK(gray, self.ref, cur, None, **LK)
        ok = (st[:, 0] == 1) & (st2[:, 0] == 1) & (np.linalg.norm(back - self.pts, axis=2)[:, 0] < 0.5)
        if ok.sum() < 20:
            return u, v, np.nan, np.nan
        M, _ = cv2.estimateAffinePartial2D(cur[ok], self.pts[ok], method=cv2.RANSAC,
                                           ransacReprojThreshold=1.0)
        if M is None:
            return u, v, np.nan, np.nan
        ur, vr = M @ np.array([u, v, 1.0])
        h, w = gray.shape
        c = np.array([w / 2, h / 2, 1.0])
        dx, dy = c[:2] - M @ c                          # how far the image content moved
        return ur, vr, dx, dy


def measure(rec, step, calib):
    rows, t0, cam = [], time.time(), None
    for idx, t, left, right in iter_frame_pairs(rec, step=step, calib=calib):
        mask = segment_orange(left)
        (u, v), r = centre_circle(mask)
        (ur, vr), rr = centre_circle(segment_orange(right))
        if u is None or ur is None or u - ur <= 0:
            continue                                     # AO not found in one of the images
        gray = cv2.cvtColor(left, cv2.COLOR_BGR2GRAY)
        if cam is None:
            cam = CameraMotion(gray, mask)
        u_ref, v_ref, cdx, cdy = cam.to_reference(gray, u, v)
        Z = calib["f"] * calib["B"] / (u - ur)
        rows.append([idx, t, u, v, r, ur, vr, rr, Z, u_ref, v_ref, cdx, cdy])
        if len(rows) % 500 == 0:
            print(f"   {rec}: frame {idx}  ({(time.time() - t0) / len(rows) * 1000:.0f} ms per pair)")
    return np.array(rows)


def load_or_measure(rec, step, calib):
    path = RESULTS / f"trajectory_{rec}.csv"
    if path.exists():
        print(f"{rec}: using cached {path} (delete it to recompute)")
        return np.loadtxt(path, delimiter=",", skiprows=1)
    print(f"{rec}: measuring every {step}. frame ...")
    data = measure(rec, step, calib)
    RESULTS.mkdir(exist_ok=True)
    np.savetxt(path, data, delimiter=",", header=",".join(FIELDS), comments="", fmt="%.4f")
    return data


def noise_std(x):
    """Measurement noise from second differences: a slow swing cancels out, white noise does not
    (var(x[i+1] - 2x[i] + x[i-1]) = 6 sigma^2)."""
    return np.std(np.diff(x, 2)) / np.sqrt(6)


def dominant_period(t, x, min_period=1.0, max_period=120.0):
    """Strongest period in x(t). Resampled to a uniform grid first because of dropped frames."""
    tu = np.arange(t[0], t[-1], np.median(np.diff(t)))
    xu = np.interp(tu, t, x - np.mean(x)) * np.hanning(len(tu))
    spec = np.abs(np.fft.rfft(xu))
    freq = np.fft.rfftfreq(len(tu), tu[1] - tu[0])
    band = (freq >= 1 / max_period) & (freq <= 1 / min_period)
    k = np.argmax(np.where(band, spec, 0))
    return 1 / freq[k], freq, spec


def running_median(x, n):
    pad = np.pad(x, (n // 2, n // 2), mode="edge")
    return np.nanmedian(np.lib.stride_tricks.sliding_window_view(pad, n), axis=1)


def compensate(d, window_s=5.0):
    """Camera-motion compensated centre. The per-frame correction (u_ref - u) is jittery (~0.4 px),
    but a camera that was knocked stands still again afterwards, so the correction is smoothed with
    a running median: that removes the jitter and keeps the step."""
    n = max(3, int(round(window_s / np.median(np.diff(d[:, 1])))) | 1)
    du = running_median(d[:, 9] - d[:, 2], n)
    dv = running_median(d[:, 10] - d[:, 3], n)
    return d[:, 2] + du, d[:, 3] + dv


def summarise(rec, d, calib):
    t, Zs = d[:, 1], d[:, 8]
    u, v = compensate(d)                                       # camera-motion compensated u, v
    Z0 = float(np.median(Zs))
    k = Z0 / calib["f"]                                      # metres per pixel at the AO
    axes = {"X (image x)": u * k, "Y (image y)": v * k, "Z (depth, stereo)": Zs}
    summary = {"recording": rec, "frames_used": int(len(t)), "duration_s": float(t[-1] - t[0]),
               "distance_Z0_m": Z0, "metres_per_pixel": k, "axes": {}}
    for name, x in axes.items():
        x = x - np.mean(x)
        period, _, _ = dominant_period(t, x)
        summary["axes"][name] = {
            "std_cm": 100 * float(np.std(x)),
            "peak_to_peak_cm": 100 * float(np.percentile(x, 99.5) - np.percentile(x, 0.5)),
            "noise_cm": 100 * float(noise_std(x)),
            "dominant_period_s": float(period),
        }
    # Speed of the centre across the image plane (smoothed over ~1 s), used by task4
    dt = np.median(np.diff(t))
    win = max(3, int(round(1.0 / dt)) | 1)
    kern = np.ones(win) / win
    X, Y = [np.convolve(a, kern, mode="same") for a in (u * k, v * k)]
    sl = slice(win, -win)
    speed = np.hypot(np.gradient(X, t), np.gradient(Y, t))[sl]
    summary["camera_shift_px"] = {"max_abs_dx": float(np.nanmax(np.abs(d[:, 11]))),
                                  "max_abs_dy": float(np.nanmax(np.abs(d[:, 12])))}
    summary["image_plane_speed_m_s"] = {"mean": float(np.mean(speed)),
                                        "p95": float(np.percentile(speed, 95))}
    return summary, axes


def plot(rec, d, axes, summary, calib):
    t = d[:, 1] - d[:, 1][0]
    d = d.copy()
    d[:, 9], d[:, 10] = compensate(d)
    moved = np.nanmax(np.abs(d[:, 2] - d[:, 9])) > 1          # camera was knocked during recording
    fig = plt.figure(figsize=(14, 9))
    cam = "camera knocked once, compensated" if moved else "static camera"
    fig.suptitle(f"2b - AO centre over time, {rec} ({cam}, distance {summary['distance_Z0_m']:.1f} m)")

    ax = fig.add_subplot(2, 2, 1)
    ax.plot(t, d[:, 9] - d[:, 9].mean(), lw=0.6, label="u (image x)")
    ax.plot(t, d[:, 10] - d[:, 10].mean(), lw=0.6, label="v (image y)")
    if moved:                                            # also show the raw values
        ax.plot(t, d[:, 2] - d[:, 9].mean(), lw=0.5, color="C0", alpha=0.35, label="u raw (no compensation)")
        ax.plot(t, d[:, 3] - d[:, 10].mean(), lw=0.5, color="C1", alpha=0.35, label="v raw")
        ax.plot(t, d[:, 2] - d[:, 9], lw=1, color="k", ls="--", label="camera shift x (background, smoothed)")
    ax.set(xlabel="time (s)", ylabel="offset from mean (px)",
           title="Centre in the image (camera motion removed)")
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo - 0.45 * (hi - lo), hi)                 # room for the legend below the curves
    ax.legend(fontsize=7, ncol=3, loc="lower center"); ax.grid(alpha=0.3)

    ax = fig.add_subplot(2, 2, 2)
    for name, x in axes.items():
        ax.plot(t, 100 * (x - x.mean()), lw=0.6, label=name, alpha=0.8 if "depth" not in name else 0.4)
    ax.set(xlabel="time (s)", ylabel="offset from mean (cm)", title="Centre in metres")
    ax.legend(fontsize=8); ax.grid(alpha=0.3)

    # Trajectory drawn on the AO itself, magnified about the mean centre (like Figure 3 of the brief)
    ax = fig.add_subplot(2, 2, 3)
    img, _ = read_frame_pair(rec, int(d[0, 0]), calib)
    uc, vc, rr = d[0, 2], d[0, 3], d[0, 4]                 # Sun centre in the frame shown
    half = int(rr * 1.15)
    y0, x0 = max(0, int(vc) - half), max(0, int(uc) - half)
    crop = cv2.cvtColor(img[y0:int(vc) + half, x0:int(uc) + half], cv2.COLOR_BGR2RGB)
    ax.imshow(crop, extent=(x0, x0 + crop.shape[1], y0 + crop.shape[0], y0))
    span = max(np.ptp(d[:, 9]), np.ptp(d[:, 10]))
    mag = max(1, int(round(0.8 * rr / span)))             # fill most of the disc
    mu = (d[:, 9].min() + d[:, 9].max()) / 2               # middle of the path ...
    mv = (d[:, 10].min() + d[:, 10].max()) / 2
    sc = ax.scatter(uc + mag * (d[:, 9] - mu), vc + mag * (d[:, 10] - mv),   # ... on the Sun's centre
                    c=t, s=1.5, cmap="viridis")
    ax.plot(uc, vc, "+", color="white", ms=12, mew=2)
    k = summary["metres_per_pixel"]
    bar = mag * 0.10 / k                                   # 10 cm, magnified, in pixels
    bx, by = x0 + 0.06 * crop.shape[1], y0 + 0.93 * crop.shape[0]
    ax.plot([bx, bx + bar], [by, by], color="white", lw=3)
    ax.text(bx + bar / 2, by - 0.03 * crop.shape[0], "10 cm", color="white", ha="center", fontsize=9)
    ax.set(title=f"Trajectory of the centre, magnified x{mag} (colour = time)", xlabel="u (px)",
           ylabel="v (px)")
    ax.set_anchor("C")                                   # keep the picture in the middle of its quarter
    cax = ax.inset_axes([1.03, 0.0, 0.04, 1.0])          # colour bar beside it, not taking its space
    fig.colorbar(sc, cax=cax, label="time (s)")

    ax = fig.add_subplot(2, 2, 4)
    for name, x in axes.items():
        if "depth" in name:
            continue
        p, freq, spec = dominant_period(d[:, 1], x)
        ax.semilogx(freq[1:], spec[1:] / spec[1:].max(), lw=0.8, label=f"{name}: peak at {p:.1f} s")
    ax.set(xlabel="frequency (Hz)", ylabel="normalised amplitude", title="Spectrum (swing period = peak)")
    ax.legend(fontsize=8); ax.grid(alpha=0.3, which="both")

    fig.tight_layout()
    out = f"figures/trajectory_2b_{rec}.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"saved {out}")


def plot_simple(rec, d, summary, n_swings=3):
    """Report figure: the swing in real centimetres, no magnification.
    Left: position against time. Right: the path seen from the camera, whole recording in grey,
    the first n_swings swings in colour (time = colour)."""
    side = rec.startswith("Floor6")
    u, v = compensate(d)
    k = summary["metres_per_pixel"]
    t = d[:, 1] - d[0, 1]
    x = 100 * k * (u - u.mean())                 # cm, image right
    y = -100 * k * (v - v.mean())                # cm, image up
    if side:
        labels = ("sideways (cm)", "up / down (cm)")
        title = "Side view (6th floor)"
    else:
        labels = ("horizontal direction 1 (cm)", "horizontal direction 2 (cm)")
        title = "Bottom view (ground floor, looking up)"
    period = summary["axes"]["X (image x)"]["dominant_period_s"]
    amp = max(np.percentile(np.abs(x), 99), np.percentile(np.abs(y), 99))

    fig, axs = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.6, 1]},
                            layout="constrained")
    fig.suptitle(f"{title}: the AO swings with a period of {period:.0f} s, up to about "
                 f"{amp:.0f} cm from its mean position", fontsize=12)
    ax = axs[0]
    ax.plot(t, x, lw=0.8, label=labels[0])
    ax.plot(t, y, lw=0.8, label=labels[1])
    ax.axhline(0, color="k", lw=0.5)
    ax.set(xlabel="time (s)", ylabel="position of the centre (cm)", xlim=(0, t[-1]))
    ax.legend(loc="upper right", fontsize=9); ax.grid(alpha=0.3)

    ax = axs[1]
    ax.plot(x, y, color="0.8", lw=0.5, label=f"whole recording ({t[-1] / 60:.0f} min)")
    sel = t <= n_swings * period
    sc = ax.scatter(x[sel], y[sel], c=t[sel], s=6, cmap="viridis", zorder=3,
                    label=f"first {n_swings} swings")
    ax.plot(x[sel][0], y[sel][0], "o", ms=9, mfc="none", mec="k", zorder=4, label="start")
    lim = 1.1 * max(np.abs(x).max(), np.abs(y).max())
    ax.set(xlim=(-lim, lim), ylim=(-lim, lim), xlabel=labels[0], ylabel=labels[1],
           title="Path of the centre (real size)")
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right", fontsize=8)
    fig.colorbar(sc, ax=ax, label="time (s)", fraction=0.05)
    out = f"figures/swing_2b_{rec}.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"saved {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("recordings", nargs="*", default=[SIDE_LONG, BOTTOM_LONG])
    ap.add_argument("--step", type=int, default=3, help="use every N-th frame (3 -> ~10 Hz)")
    args = ap.parse_args()
    calib = load_calib()
    for rec in args.recordings:
        d = load_or_measure(rec, args.step, calib)
        summary, axes = summarise(rec, d, calib)
        RESULTS.mkdir(exist_ok=True)
        with open(RESULTS / f"trajectory_{rec}.json", "w") as fh:
            json.dump(summary, fh, indent=2)
        print(json.dumps(summary, indent=2))
        plot(rec, d, axes, summary, calib)          # detailed 4-panel figure
        plot_simple(rec, d, summary)                # simple figure for the report
