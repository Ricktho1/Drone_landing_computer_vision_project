"""Task 3c - automatic rotation period from appearance recurrence (offline, full video available).

Definition used by the brief: "how long it takes for the AO to return to its original position".
This method measures exactly that, without any 3-D model:

  1. Follow the AO outline through the video (common.CircleTracker, so the swing is removed).
  2. Every `step` seconds, warp the AO to a canonical 64x64 image (circle -> fixed square), keep the
     inner 75 % of the disc (the limb is foreshortened and mixes with the background), blur, and
     z-normalise -> one descriptor per sample.
  3. Self-similarity S(i, j) = Pearson correlation of descriptors i and j.
  4. Mean similarity vs time lag A(tau): its first reliable peak (correlation >= 0.3, prominence
     >= 0.1) is the period T, refined with a parabola (later peaks are 2T, 3T, ...).
  5. Cycle-by-cycle: for every sample i, the best match j in [i + 0.7T, i + 1.3T] gives one
     individual period t_j - t_i -> shows whether the cycle time varies.

Run:  python recurrence_period.py --session side         (writes results/recurrence_<session>.npz + a figure)
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import argparse
import time

import cv2
import numpy as np

import common as C

SIZE = 64


def descriptor(frame, circle, inner=0.75):
    cx, cy, r = circle
    s = SIZE / (2 * r)
    M = np.float32([[s, 0, SIZE / 2 - s * cx], [0, s, SIZE / 2 - s * cy]])
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    crop = cv2.warpAffine(g, M, (SIZE, SIZE), flags=cv2.INTER_AREA, borderValue=0).astype(np.float32)
    valid = cv2.warpAffine(np.full(g.shape, 255, np.uint8), M, (SIZE, SIZE), flags=cv2.INTER_NEAREST) > 0
    crop = cv2.GaussianBlur(crop, (3, 3), 0)
    yy, xx = np.mgrid[:SIZE, :SIZE]
    disc = np.hypot(xx - SIZE / 2 + 0.5, yy - SIZE / 2 + 0.5) < inner * SIZE / 2
    return crop, disc & valid


def collect(src, ts, ao, step=0.5, scale=0.5):
    """Run through the whole video, tracking the circle every frame and taking a descriptor
    every `step` seconds."""
    from rotation_estimator import init_from_video
    tracker = C.CircleTracker(init_from_video(src, ts, ao), scale=scale)
    vs = C.VideoSource(src, ts)
    i, t, frame = vs.read()
    T, D, V, CIRC = [], [], [], []
    next_t = t
    t0 = time.perf_counter()
    while frame is not None:
        small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        circ = tracker.update(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), t)
        CIRC.append((t, *circ, *(tracker.raw / scale)))
        if t >= next_t:
            d, v = descriptor(frame, circ)
            T.append(t), D.append(d), V.append(v)
            next_t += step
        i, t, frame = vs.read()
    print(f"  collected {len(T)} descriptors from {len(CIRC)} frames in {time.perf_counter() - t0:.0f} s")
    return np.array(T), np.array(D), np.array(V), np.array(CIRC)


def similarity(D, V):
    """Pearson correlation between all pairs, over the pixels valid in both."""
    N = len(D)
    common_mask = V.all(0)                                 # pixels valid in every sample
    X = D[:, common_mask].astype(np.float64)
    X -= X.mean(1, keepdims=True)
    X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
    return X @ X.T


def period_from_similarity(S, T, step, t_min=30.0, min_corr=0.3, min_prom=0.1):
    """Period = FIRST peak of the mean similarity A(tau) that is a reliable recurrence: correlation
    >= min_corr and prominence >= min_prom. (A long video also has peaks at 2T, 3T, ..., which can be
    slightly higher, so "highest peak" is wrong.) On our data true recurrences give 0.39-0.52 with
    prominence > 0.17; partial look-alikes give <= 0.27. NaN if there is no reliable peak, e.g. when
    the video is shorter than ~1.3 turns."""
    from scipy.signal import find_peaks
    N = len(T)
    lags = np.arange(1, N)
    A = np.array([np.mean(np.diag(S, k)) for k in lags])
    tau = lags * step
    hi = int(0.8 * N)                                      # enough overlapping pairs
    peaks, _ = find_peaks(A[:hi], distance=max(1, int(60 / step)), prominence=min_prom)
    peaks = peaks[(tau[peaks] >= t_min) & (A[peaks] >= min_corr)]
    if not len(peaks):
        return np.nan, tau, A
    k = int(peaks[0])
    if 0 < k < len(A) - 1:
        y0, y1, y2 = A[k - 1], A[k], A[k + 1]
        off = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0
    else:
        off = 0
    return (k + off + 1) * step, tau, A


def per_cycle(S, T, period, step, band=0.3):
    """For each sample, the lag of its best match about one period later (parabolic refinement)."""
    out = []
    for i in range(len(T)):
        lo = np.searchsorted(T, T[i] + (1 - band) * period)
        hi = np.searchsorted(T, T[i] + (1 + band) * period)
        if hi >= len(T) or hi - lo < 3:
            continue
        row = S[i, lo:hi]
        k = int(np.argmax(row))
        if 0 < k < len(row) - 1:
            y0, y1, y2 = row[k - 1], row[k], row[k + 1]
            off = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0
        else:
            off = 0
        out.append((T[i], T[lo + k] - T[i] + off * step, row[k]))
    return np.array(out)


def analyse(name, side="left", step=0.5, out_dir=None):
    s = C.session(name, side)
    out_dir = out_dir or os.path.join(C.HERE, "results")
    T, D, V, CIRC = collect(s["video"], s["ts"], s["ao"], step)
    S = similarity(D, V)
    P, tau, A = period_from_similarity(S, T, step)
    cyc = per_cycle(S, T, P, step) if np.isfinite(P) else np.zeros((0, 3))
    k = max(1, int(round(2.0 / step)))                      # keep a 2 s-resolution copy of S for the figure
    np.savez_compressed(os.path.join(out_dir, f"recurrence_{name}_{side}.npz"), T=T, S_small=S[::k, ::k].astype(np.float16),
                        T_small=T[::k], tau=tau, A=A, period=P, cycles=cyc, circ=CIRC[::2].astype(np.float32), step=step)
    print(f"  {name}/{side}: period {P:.1f} s; per-cycle median {np.median(cyc[:, 1]) if len(cyc) else np.nan:.1f} s "
          f"(IQR {np.percentile(cyc[:, 1], 25) if len(cyc) else np.nan:.1f}-{np.percentile(cyc[:, 1], 75) if len(cyc) else np.nan:.1f})")
    return P


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", nargs="+", default=list(C.SESSIONS))
    ap.add_argument("--side", default="left")
    ap.add_argument("--step", type=float, default=0.5)
    a = ap.parse_args()
    for n in a.session:
        analyse(n, a.side, a.step)
