"""Tasks 3c / 3d - run the real-time estimator (3e) over a whole recorded video and summarise it.

    python analyse_session.py --session side bottom ...      (default: all sessions, left camera)
    python analyse_session.py --session side --side right

Writes  results/rt_<session>_<side>.csv   per-frame output of RotationEstimator (+ timing)
        results/summary_<session>_<side>.json

Period estimates reported (all in seconds per rotation):
  * period_mean_omega   2*pi / mean(omega) over the whole video (one number, 3d style)
  * cycles_offline      from the integrated angle phi(t): for every start time t0, the time
                        needed to turn a further 360 deg (uses future frames -> 3c)
  * period_cycle_last   the causal "last full turn" value at the end of the video (3e)
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import argparse
import json
import warnings

import numpy as np

import common as C
import rotation_estimator as RE

warnings.filterwarnings("ignore", category=RuntimeWarning)
RES = os.path.join(C.HERE, "results")


def integrated_angle(t, w):
    f = np.isfinite(w)
    wi = np.interp(t, t[f], w[f])
    return np.concatenate([[0], np.cumsum(0.5 * (wi[1:] + wi[:-1]) * np.diff(t))])


def offline_cycles(t, w, step=5.0):
    """(t0, period) for every start time t0 (every `step` s) that has a full turn after it."""
    phi = integrated_angle(t, w)
    out = []
    for t0 in np.arange(t[0], t[-1], step):
        a0 = np.interp(t0, t, phi)
        if phi[-1] - a0 < 2 * np.pi:
            break
        out.append((t0, np.interp(a0 + 2 * np.pi, phi, t) - t0))
    return np.array(out).reshape(-1, 2), phi


def summarise(d, name, side):
    t, w = d["t"], d["omega"]
    proc = d["proc"]
    dt = np.diff(t)
    budget = np.r_[np.median(dt), dt]                  # time until the next frame arrives
    cyc, phi = offline_cycles(t, w)
    rec = os.path.join(RES, f"recurrence_{name}_{side}.npz")
    s = dict(
        session=name, side=side, desc=C.SESSIONS[name][3], frames=int(len(t)), duration_s=float(t[-1] - t[0]),
        fps_median=float(1 / np.median(dt)), frame_interval_median_s=float(np.median(dt)),
        proc_mean_s=float(np.mean(proc)), proc_p50_s=float(np.median(proc)), proc_p99_s=float(np.percentile(proc, 99)),
        proc_max_s=float(np.max(proc)), frac_faster_than_next_frame=float(np.mean(proc < budget)),
        valid_frac=float(np.mean(np.isfinite(w))), npts_median=float(np.nanmedian(d["npts"])),
        omega_median_deg_s=float(np.degrees(np.nanmedian(w))), omega_mean_deg_s=float(np.degrees(np.nanmean(w))),
        omega_p10_deg_s=float(np.degrees(np.nanpercentile(w, 10))), omega_p90_deg_s=float(np.degrees(np.nanpercentile(w, 90))),
        total_angle_deg=float(np.degrees(phi[-1])),
        period_mean_omega_s=float(2 * np.pi / np.nanmean(w)),
        cycles_offline_median_s=float(np.median(cyc[:, 1])) if len(cyc) else None,
        cycles_offline_min_s=float(np.min(cyc[:, 1])) if len(cyc) else None,
        cycles_offline_max_s=float(np.max(cyc[:, 1])) if len(cyc) else None,
        period_cycle_last_s=float(d["period_cycle"][np.isfinite(d["period_cycle"])][-1])
        if np.isfinite(d["period_cycle"]).any() else None,
        axis_end=[float(d["ax"][-1]), float(d["ay"][-1]), float(d["az"][-1])],
        recurrence_period_s=float(np.load(rec)["period"]) if os.path.exists(rec) else None,
    )
    with open(os.path.join(RES, f"summary_{name}_{side}.json"), "w") as f:
        json.dump(s, f, indent=1)
    return s


def analyse(name, side="left", rerun=True):
    csv = os.path.join(RES, f"rt_{name}_{side}.csv")
    if rerun or not os.path.exists(csv):
        s = C.session(name, side)
        RE.run(s["video"], s["ts"], s["ao"], s["K"], s["D"], verbose=False, csv_out=csv)
    d = RE.load_rows(csv)
    s = summarise(d, name, side)
    print(json.dumps(s, indent=1))
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", nargs="+", default=list(C.SESSIONS))
    ap.add_argument("--side", default="left")
    ap.add_argument("--no-rerun", action="store_true", help="only re-summarise the saved CSV")
    a = ap.parse_args()
    for n in a.session:
        analyse(n, a.side, rerun=not a.no_rerun)
