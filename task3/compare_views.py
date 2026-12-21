"""Task 3f - compare the rotation estimate from two cameras that record the AO at the same time.

Both videos are processed with the real-time estimator of 3e (rotation_estimator.py), each with its
own intrinsics and its own AO circle, then put on one common clock and compared.

Synchronisation (--sync):
  shared     both timestamp files are already on the same clock (e.g. one program recording two
             cameras, as with our stereo rig: timestamps.csv has one time per frame pair)
  wallclock  each video's start time on a wall clock: --a-start "2026-12-14 10:00:03.120" --b-start ...
  event      automatic: one sharp visible event (phone torch flash, light switch, clap board) seen by BOTH
             cameras in the first --event-window seconds. The largest jump of mean brightness in each
             video gives the coarse offset; cross-correlating |dB/dt| within +-1 s refines it (sub-frame).
  offset     give the offset directly: --offset (seconds, t_A = t_B + offset)
  omega      fallback without any sync event: cross-correlate the two omega(t) curves (the spin rate
             varies by tens of % over minutes, which gives a coarse, ~1 s, alignment)
After syncing, the omega(t) curves of the two views are cross-correlated as a check: if the sync
is right, their slow variations line up at lag ~ 0.

Examples
  # simultaneous stereo pair that we have (left/right of the rig, ~16 cm apart, same direction)
  python compare_views.py --pair side
  python compare_views.py --pair bottom
  python compare_views.py --pair sun

  # two cameras at different perspectives, filmed at the same time on one network-synced clock
  python compare_views.py --views sync_floorG sync_floor6                # shared clock
  python compare_views.py --views sync_floorG sync_floor6 --sync omega \\
                          --name sync_floorG_vs_floor6_omegasync         # independent check from video

  # two cameras with separate clocks: bottom + side, flash for sync
  python compare_views.py --a camA.mp4 --a-ts camA_timestamps.csv --a-cal calA.npz \\
                          --b camB.mp4 --b-ts camB_timestamps.csv --b-cal calB.npz \\
                          --ao earth --sync event --event-window 30 --name bottom_vs_side

Outputs: results/views_<name>.json, figures/views_<name>.png
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import argparse
import csv
import datetime as dtm
import json
import warnings

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import common as C
import rotation_estimator as RE
from analyse_session import offline_cycles

warnings.filterwarnings("ignore", category=RuntimeWarning)
RES = os.path.join(C.HERE, "results")
FIG = os.path.join(C.HERE, "figures")


# ----------------------------------------------------------------------------------------------
def read_ts_file(path, column=None):
    if not path:
        return None
    rows = list(csv.DictReader(open(path)))
    col = column or ("time_s" if "time_s" in rows[0] else [k for k in rows[0] if k.endswith("_s")][0])
    return np.array([float(r[col]) for r in rows])


def load_cal(path, side="left"):
    if not path:
        return None, None
    return C.load_calibration(path, side)


def brightness_signal(video, ts, window):
    """Mean grey level per frame over the first `window` seconds (cheap: 1/8 resolution)."""
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    b, t = [], []
    i = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        ti = ts[i] if ts is not None and i < len(ts) else i / fps
        if ti > window:
            break
        b.append(cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), None, fx=0.125, fy=0.125).mean())
        t.append(ti)
        i += 1
    return np.array(t), np.array(b)


def xcorr_offset(ta, sa, tb, sb, max_lag, rate=200.0):
    """Offset (s) with t_A = t_B + offset that best aligns signal b onto signal a."""
    t0, t1 = min(ta[0], tb[0]), max(ta[-1], tb[-1])
    g = np.arange(t0, t1, 1 / rate)
    A = np.interp(g, ta, sa, left=np.nan, right=np.nan)
    B = np.interp(g, tb, sb, left=np.nan, right=np.nan)
    best, best_lag = -np.inf, 0.0
    for lag in np.arange(-max_lag, max_lag + 1e-9, 1 / rate):
        k = int(round(lag * rate))
        if k >= 0:
            a, b = A[k:], B[:len(B) - k]
        else:
            a, b = A[:len(A) + k], B[-k:]
        m = np.isfinite(a) & np.isfinite(b)
        if m.sum() < rate:                   # need >= 1 s of overlap
            continue
        aa, bb = a[m] - a[m].mean(), b[m] - b[m].mean()
        c = (aa @ bb) / (np.linalg.norm(aa) * np.linalg.norm(bb) + 1e-12)
        if c > best:
            best, best_lag = c, lag
    return best_lag, best


def event_offset(va, tsa, vb, tsb, window):
    """Sync on one sharp visible event (torch flash, light switch, clap board) seen by BOTH cameras.
    1. Largest jump of mean brightness in each video -> coarse offset.
    2. Cross-correlation of the two |dB/dt| signals within +-1 s of the event -> sub-frame offset.
    A warning is printed if the event is not clearly the largest change in either video."""
    out = []
    for v, ts in ((va, tsa), (vb, tsb)):
        t, b = brightness_signal(v, ts, window)
        g = np.abs(np.gradient(b, t))
        k = int(np.argmax(g))
        prominence = g[k] / (np.median(g) + 1e-9)
        if prominence < 10:
            print(f"WARNING: no clear sync event in {os.path.basename(v)} (peak only {prominence:.1f}x the median change)")
        out.append((t, g, t[k]))
    (ta, ga, ea), (tb, gb, eb) = out
    coarse = ea - eb
    ma, mb = np.abs(ta - ea) < 1.0, np.abs(tb - eb) < 1.0
    fine, c = xcorr_offset(ta[ma], ga[ma], tb[mb] + coarse, gb[mb], max_lag=0.5)
    return coarse + fine, c


def wallclock(s):
    return dtm.datetime.fromisoformat(s).timestamp()


# ----------------------------------------------------------------------------------------------
def estimate(video, ts, ao, K, D, cache):
    if not os.path.exists(cache):
        RE.run(video, ts, ao, K, D, verbose=False, csv_out=cache)
    return RE.load_rows(cache)


def smooth_on_grid(t, w, grid, win=10.0):
    """Median of omega in a centred window - only for plotting/comparing the two views."""
    out = np.full(len(grid), np.nan)
    for k, g in enumerate(grid):
        m = (t > g - win / 2) & (t <= g + win / 2) & np.isfinite(w)
        if m.sum() > 3:
            out[k] = np.median(w[m])
    return out


def compare(name, A, B, offset, sync_desc):
    a = estimate(*A["args"], cache=os.path.join(RES, f"rt_{A['tag']}.csv"))
    b = estimate(*B["args"], cache=os.path.join(RES, f"rt_{B['tag']}.csv"))
    if offset is None:                                    # --sync omega: align the omega curves themselves
        g = np.arange(max(a["t"][0], b["t"][0]) + 5, min(a["t"][-1], b["t"][-1]) - 5, 1.0)
        wa0, wb0 = smooth_on_grid(a["t"], a["omega"], g), smooth_on_grid(b["t"], b["omega"], g)
        f = np.isfinite(wa0) & np.isfinite(wb0)
        offset, c = xcorr_offset(g[f], wa0[f], g[f], wb0[f], max_lag=120, rate=10)
        sync_desc = f"omega-curve cross-correlation (offset {offset:+.1f} s, corr {c:.2f})"
    ta, tb = a["t"], b["t"] + offset                      # common clock = clock of A
    t0, t1 = max(ta[0], tb[0]), min(ta[-1], tb[-1])
    grid = np.arange(t0 + 5, t1 - 5, 1.0)
    wa = smooth_on_grid(ta, a["omega"], grid)
    wb = smooth_on_grid(tb, b["omega"], grid)
    m = np.isfinite(wa) & np.isfinite(wb)
    diff = np.degrees(wa[m] - wb[m])
    # residual sync check: lag that best aligns the two omega curves
    lag, corr = xcorr_offset(grid[m], wa[m], grid[m], wb[m], max_lag=20, rate=10)
    ca, _ = offline_cycles(ta, a["omega"])
    cb, _ = offline_cycles(tb, b["omega"])
    axa = [float(a["ax"][-1]), float(a["ay"][-1]), float(a["az"][-1])]
    axb = [float(b["ax"][-1]), float(b["ay"][-1]), float(b["az"][-1])]
    res = dict(name=name, sync=sync_desc, offset_s=float(offset), overlap_s=float(t1 - t0),
               omega_A_median_deg_s=float(np.degrees(np.nanmedian(wa))),
               omega_B_median_deg_s=float(np.degrees(np.nanmedian(wb))),
               diff_mean_deg_s=float(diff.mean()), diff_rms_deg_s=float(np.sqrt(np.mean(diff ** 2))),
               diff_rel_rms=float(np.sqrt(np.mean(diff ** 2)) / np.degrees(np.nanmedian(wa))),
               omega_corr=float(np.corrcoef(wa[m], wb[m])[0, 1]),
               residual_lag_s=float(lag),
               cycle_A_median_s=float(np.median(ca[:, 1])) if len(ca) else None,
               cycle_B_median_s=float(np.median(cb[:, 1])) if len(cb) else None,
               period_last_A_s=float(a["period_cycle"][np.isfinite(a["period_cycle"])][-1]) if np.isfinite(a["period_cycle"]).any() else None,
               period_last_B_s=float(b["period_cycle"][np.isfinite(b["period_cycle"])][-1]) if np.isfinite(b["period_cycle"]).any() else None,
               axis_A_cam=axa, axis_B_cam=axb, labels=[A["label"], B["label"]])
    with open(os.path.join(RES, f"views_{name}.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))

    fig, ax = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    ax[0].plot(ta, np.degrees(a["omega"]), ",", color="C0", alpha=0.3)
    ax[0].plot(tb, np.degrees(b["omega"]), ",", color="C1", alpha=0.3)
    ax[0].plot(grid, np.degrees(wa), color="C0", label=f"A: {A['label']}")
    ax[0].plot(grid, np.degrees(wb), color="C1", label=f"B: {B['label']}")
    ax[0].set_ylabel("omega (deg/s)")
    ax[0].set_ylim(0, np.nanpercentile(np.degrees(np.r_[wa, wb]), 99) * 1.6)
    ax[0].legend(loc="upper right")
    ax[0].set_title(f"{A['label']} vs {B['label']}: per-frame (dots), 10 s median (lines)\n"
                    f"sync: {sync_desc}", fontsize=10)
    ax[1].plot(grid[m], diff, color="k")
    ax[1].axhline(0, color="grey", lw=0.5)
    ax[1].set_ylabel("A - B (deg/s)")
    pa = a["period_cycle"]
    pb = b["period_cycle"]
    ax[2].plot(ta, pa, color="C0", label="A: last full turn (causal)")
    ax[2].plot(tb, pb, color="C1", label="B: last full turn (causal)")
    ax[2].set_ylabel("period (s)")
    ax[2].set_xlabel("time on common clock (s)")
    ax[2].legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f"views_{name}.png"), dpi=110)
    plt.close(fig)
    return res


def stereo_pair(session):
    """Left and right camera of our rig: recorded by one program, one clock."""
    L, R = C.session(session, "left"), C.session(session, "right")
    A = dict(args=(L["video"], L["ts"], L["ao"], L["K"], L["D"]), tag=f"{session}_left", label=f"{session} left")
    B = dict(args=(R["video"], R["ts"], R["ao"], R["K"], R["D"]), tag=f"{session}_right", label=f"{session} right")
    return A, B


def session_view(session):
    """One camera of a registered session (C.SESSIONS)."""
    S = C.session(session)
    return dict(args=(S["video"], S["ts"], S["ao"], S["K"], S["D"]), tag=session, label=session)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", choices=list(C.SESSIONS), help="left/right of one of our stereo recordings")
    ap.add_argument("--views", nargs=2, choices=list(C.SESSIONS), metavar="SESSION",
                    help="two sessions filmed at the same time on one shared clock (e.g. sync_floorG sync_floor6)")
    ap.add_argument("--a"), ap.add_argument("--b")
    ap.add_argument("--a-ts"), ap.add_argument("--b-ts")
    ap.add_argument("--a-cal"), ap.add_argument("--b-cal")
    ap.add_argument("--a-cal-side", default="left"), ap.add_argument("--b-cal-side", default="left")
    ap.add_argument("--ao", default="earth", choices=["earth", "sun"])
    ap.add_argument("--sync", default="shared", choices=["shared", "wallclock", "event", "offset", "omega"])
    ap.add_argument("--offset", type=float, default=0.0)
    ap.add_argument("--a-start"), ap.add_argument("--b-start")
    ap.add_argument("--event-window", type=float, default=30.0)
    ap.add_argument("--name", default="two_views")
    ap.add_argument("--label-a", default="view A"), ap.add_argument("--label-b", default="view B")
    p = ap.parse_args()

    if p.pair:
        A, B = stereo_pair(p.pair)
        name = f"stereo_{p.pair}"
        offset, desc = 0.0, "shared clock (one capture program, timestamps.csv)"
    elif p.views:
        A, B = (session_view(s) for s in p.views)
        if p.label_a != "view A":
            A["label"] = p.label_a
        if p.label_b != "view B":
            B["label"] = p.label_b
        name = p.name if p.name != "two_views" else f"{p.views[0]}_vs_{p.views[1]}"
        if p.sync == "omega":
            offset, desc = None, "omega"
        else:
            offset, desc = 0.0, "shared network clock (t_s in both timestamps.csv)"
    else:
        tsa, tsb = read_ts_file(p.a_ts), read_ts_file(p.b_ts)
        Ka, Da = load_cal(p.a_cal, p.a_cal_side)
        Kb, Db = load_cal(p.b_cal, p.b_cal_side)
        A = dict(args=(p.a, tsa, p.ao, Ka, Da), tag=f"{p.name}_A", label=p.label_a)
        B = dict(args=(p.b, tsb, p.ao, Kb, Db), tag=f"{p.name}_B", label=p.label_b)
        name = p.name
        if p.sync == "shared":
            offset, desc = 0.0, "shared clock"
        elif p.sync == "omega":
            offset, desc = None, "omega"
        elif p.sync == "offset":
            offset, desc = p.offset, f"manual offset {p.offset:.3f} s"
        elif p.sync == "wallclock":
            offset = wallclock(p.b_start) - wallclock(p.a_start)
            desc = f"wall clock (B started {offset:+.3f} s after A)"
        else:
            offset, c = event_offset(p.a, tsa, p.b, tsb, p.event_window)
            desc = f"flash/event cross-correlation (offset {offset:+.3f} s, peak corr {c:.2f})"
    compare(name, A, B, offset, desc)
