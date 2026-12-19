"""Our own estimate of the AO's rotation period T (for 4b), until the Task 3 result is available.

Data: the 30-min single-camera side view (Dataset/Task3_video, 8 Dec 2026), about 4 full turns.

Method
  1. Snapshots: every ~1 s, cut out the middle of the AO's disc (a square of +-0.6 r around the
     centre that task2/trajectory_2b_mono.py measured in every frame, so the swing is removed),
     96 x 96 px. Band-pass (blur 1-2 px minus blur 12 px) keeps the large surface features (yellow
     patches, dark lines) and drops the fine grain and the camera noise.
  2. "When does it look the same again?" - normalised correlation ("likeness", 1 = identical)
     between every pair of snapshots. Averaged over all pairs the same time apart, it peaks after
     1, 2 and 3 full turns. For every start time, the best match 350-600 s later marks one turn.
  3. "How far has it turned?" - the sideways drift of the surface between consecutive snapshots
     (phase correlation, px of the snapshot). The top and bottom halves of the cut-out give the
     same drift (correlation 0.99), so the changes in drift are real changes in the spin speed,
     not an effect of which features are in view.
  4. Combine: the drift accumulated over one turn (from 2) is nearly constant (spread ~1 %),
     while the TIME per turn is not (~7 %): the AO speeds up and slows down. So the turned angle
     is  angle(t) = 360 deg * drift(t) / drift_per_turn, and
        mean period  T = duration / number of turns,
        spin speed   w(t) = 360 deg * drift rate / drift_per_turn   (30 s running mean).
     Uncertainty of T: spread of drift_per_turn over start times, divided by the square root of the
     number of independent starts (one per minute).

Run from inside task4/ after task2/trajectory_2b_mono.py:  python rotation_period.py
Outputs: results/rotation_period.json, figures/rotation_period.png
(~1.5 min the first time; the snapshots are cached in results/rotation_snapshots.npz)
"""
import json
import sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "task2"))
from stereo_utils import DATA  # noqa: E402

NAME = "Floor6_20261208_184439"
VIDEO = DATA / "Task3_video" / "video.mp4"
CENTRES = HERE.parent / "task2" / "results" / f"trajectory_mono_{NAME}.csv"
CACHE = HERE / "results" / "rotation_snapshots.npz"
EVERY_S = 1.0                 # one snapshot per second
HALF = 0.6                    # half-size of the cut-out, in AO radii
SIZE = 96                     # snapshot size (px)
FINE, COARSE = 2.0, 12.0      # band-pass for matching (px of the snapshot)
TURN_WINDOW_S = (350, 600)    # where to look for "one turn later"
SMOOTH_S = 30                 # running mean for the spin speed


# ---------------------------------------------------------------- snapshots
def snapshot(img, u, v, r):
    """Colour cut-out of the middle of the disc (SIZE x SIZE x 3)."""
    h = HALF * r
    src = np.float32([[u - h, v - h], [u + h, v - h], [u - h, v + h]])
    dst = np.float32([[0, 0], [SIZE, 0], [0, SIZE]])
    return cv2.warpAffine(img, cv2.getAffineTransform(src, dst), (SIZE, SIZE), flags=cv2.INTER_AREA)


def collect():
    if CACHE.exists():
        z = np.load(CACHE)
        return z["t"], z["snaps"]
    c = np.loadtxt(CENTRES, delimiter=",", skiprows=1)        # frame, t, u, v, r, ...
    keep, last = [], -1e9
    for i, t in enumerate(c[:, 1]):
        if t - last >= EVERY_S - 1e-6:
            keep.append(i)
            last = t
    want = {int(c[i, 0]): i for i in keep}
    cap = cv2.VideoCapture(str(VIDEO))
    t_out, snaps = [], []
    for f in range(max(want) + 1):
        if f in want:
            ok, img = cap.read()
            if not ok:
                break
            i = want[f]
            snaps.append(snapshot(img, c[i, 2], c[i, 3], c[i, 4]))
            t_out.append(c[i, 1])
        elif not cap.grab():
            break
    t_out, snaps = np.array(t_out), np.array(snaps, np.uint8)
    np.savez_compressed(CACHE, t=t_out, snaps=snaps)
    return t_out, snaps


def _bandpass(ch, fine, coarse):
    return cv2.GaussianBlur(ch, (0, 0), fine) - cv2.GaussianBlur(ch, (0, 0), coarse)


def features(raw):
    """Matching vector: band-passed grey + 'yellowness' (green - red), each normalised."""
    out = []
    for p in raw.astype(np.float32):
        f = []
        for ch in (cv2.cvtColor(p, cv2.COLOR_BGR2GRAY), p[..., 1] - p[..., 2]):
            b = _bandpass(ch, FINE, COARSE)
            b -= b.mean()
            f.append((b / (np.linalg.norm(b) + 1e-9)).ravel())
        out.append(np.concatenate(f) / np.sqrt(2))
    return np.array(out, np.float32)


def drift(raw):
    """Sideways drift of the surface between consecutive snapshots (snapshot px)."""
    g = [_bandpass(cv2.cvtColor(p, cv2.COLOR_BGR2GRAY), 1.0, COARSE) for p in raw.astype(np.float32)]
    win = cv2.createHanningWindow((SIZE, SIZE), cv2.CV_32F)
    return np.array([cv2.phaseCorrelate(a * win, b * win)[0][0] for a, b in zip(g[:-1], g[1:])])


# ---------------------------------------------------------------- analysis
def main():
    t, raw = collect()
    t = t - t[0]
    duration = t[-1]
    print(f"{len(t)} snapshots over {duration:.0f} s")
    X = features(raw)
    S = X @ X.T                                               # likeness of every pair

    # likeness against time apart (1 s grid)
    lag = np.rint((t[None, :] - t[:, None]) / EVERY_S).astype(int)
    n_lag = int(duration / EVERY_S) - 60
    ok = (lag >= 0) & (lag < n_lag)
    curve = (np.bincount(lag[ok], weights=S[ok], minlength=n_lag)
             / np.maximum(np.bincount(lag[ok], minlength=n_lag), 1))
    lag_s = np.arange(n_lag) * EVERY_S

    # drift, and drift per turn from the best match one turn later
    D = np.r_[0, np.cumsum(drift(raw))]
    d_turn, t_turn = [], []
    for a in range(len(t)):
        w = (t - t[a] > TURN_WINDOW_S[0]) & (t - t[a] < TURN_WINDOW_S[1])
        if w.sum() < 50:
            continue
        j = np.flatnonzero(w)[np.argmax(S[a, w])]
        if S[a, j] > 0.3:
            d_turn.append(D[j] - D[a])
            t_turn.append(t[j] - t[a])
    d_turn, t_turn = np.array(d_turn), np.array(t_turn)
    per_turn = np.median(d_turn)
    rel_sigma = np.subtract(*np.percentile(d_turn, [75, 25])) / 1.349 / per_turn
    n_indep = max(len(d_turn) * EVERY_S / 60.0, 1)            # about one independent start / min

    turns = D[-1] / per_turn
    T = duration / turns
    T_err = T * rel_sigma / np.sqrt(n_indep)
    angle = 360.0 * D / per_turn                              # degrees turned since t = 0

    # spin speed (deg/s), 30 s running mean, on a 1 s grid
    grid = np.arange(0, duration, 1.0)
    a_grid = np.interp(grid, t, angle)
    w = np.gradient(a_grid, grid)
    k = SMOOTH_S
    w_s = np.convolve(w, np.ones(k) / k, mode="valid")
    g_s = grid[k // 2: k // 2 + len(w_s)]
    T_fast, T_slow = 360 / w_s.max(), 360 / w_s.min()

    out = dict(video=str(VIDEO.relative_to(DATA.parent)), snapshots=int(len(t)),
               duration_s=float(duration), turns=float(turns),
               period_s=float(T), period_err_s=float(T_err),
               spin_deg_per_s_mean=float(360 / T),
               spin_deg_per_s_min_30s=float(w_s.min()), spin_deg_per_s_max_30s=float(w_s.max()),
               period_at_fastest_spin_s=float(T_fast), period_at_slowest_spin_s=float(T_slow),
               time_per_turn_s_percentiles_10_50_90=[float(q) for q in np.percentile(t_turn, [10, 50, 90])],
               drift_per_turn_px=float(per_turn), drift_per_turn_rel_spread=float(rel_sigma),
               starts_matched=int(len(d_turn)))
    json.dump(out, open(HERE / "results" / "rotation_period.json", "w"), indent=2)
    print(json.dumps(out, indent=2))
    plot(t, raw, S, angle, lag_s, curve, g_s, w_s, T, T_err, turns)


def plot(t, raw, S, angle, lag_s, curve, g_s, w_s, T, T_err, turns):
    plt.rcParams.update({"font.size": 12})
    fig = plt.figure(figsize=(16, 10), layout="constrained")
    gs = fig.add_gridspec(2, 4, height_ratios=[1, 1.15])
    fig.suptitle(f"Rotation of the AO (30-min side view): one turn takes {T:.0f} ± {T_err:.0f} s "
                 f"({T / 60:.1f} min) on average, {turns:.2f} turns in {t[-1] / 60:.0f} min",
                 fontsize=15)

    # (a) the same face again after each full turn (times from the turned angle)
    for k, n in enumerate(range(4)):
        j = int(np.argmin(np.abs(angle - 360 * n))) if n else 0
        ax = fig.add_subplot(gs[0, k])
        ax.imshow(raw[j][..., ::-1])
        lab = "start" if n == 0 else f"{n} turn{'s' if n > 1 else ''} later"
        ax.set_title(f"(a) {lab}: t = {t[j]:.0f} s\nlikeness to start {S[0, j]:.2f}", fontsize=12)
        ax.axis("off")

    # (b) likeness against time apart
    ax = fig.add_subplot(gs[1, :2])
    ax.plot(lag_s, curve, color="C0")
    for n in (1, 2, 3):
        ax.axvline(n * T, color="C3", ls="--", lw=1)
        ax.text(n * T + 8, 0.9, f"{n} turn{'s' if n > 1 else ''}", color="C3")
    ax.set(xlabel="time apart (s)", ylabel="how alike the AO looks (1 = identical)",
           title="(b) The AO looks the same again after each full turn", ylim=(-0.05, 1.02))
    ax.grid(alpha=0.3)

    # (c) spin speed over time
    ax = fig.add_subplot(gs[1, 2:])
    ax.plot(g_s, w_s, color="C0", label=f"spin speed ({SMOOTH_S} s average)")
    ax.axhline(360 / T, color="C3", ls="--", label=f"mean: {360 / T:.2f} deg/s (T = {T:.0f} s)")
    ax.set(xlabel="time (s)", ylabel="spin speed (deg/s)", ylim=(0, None),
           title=f"(c) It speeds up and slows down: {w_s.min():.2f}-{w_s.max():.2f} deg/s")
    sec = ax.secondary_yaxis("right", functions=(lambda x: 360 / np.maximum(x, 1e-3),
                                                 lambda x: 360 / np.maximum(x, 1e-3)))
    sec.set_ylabel("time per turn at that speed (s)")
    sec.set_yticks([300, 400, 500, 700, 1000])
    ax.legend(loc="lower right", fontsize=10)
    ax.grid(alpha=0.3)
    fig.savefig(HERE / "figures" / "rotation_period.png", dpi=130)
    print("saved figures/rotation_period.png")


if __name__ == "__main__":
    main()
