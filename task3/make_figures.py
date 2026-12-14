"""Make all Task 3 figures and the results table from the saved results (no video processing,
except for the example frames). Run after analyse_session.py, recurrence_period.py, compare_views.py.

    python make_figures.py
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import glob
import json
import warnings

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import common as C
import rotation_estimator as RE
from analyse_session import offline_cycles, integrated_angle
from manual_timestamps import manual_periods, load_manual

warnings.filterwarnings("ignore", category=RuntimeWarning)
RES = os.path.join(C.HERE, "results")
FIG = os.path.join(C.HERE, "figures")
ORDER = ["side", "above", "bottom", "bottom2", "sun", "sun30"]
COL = dict(manual="#d62728", recurrence="#1f77b4", flow="#2ca02c", meanw="#7f7f7f")


def rolling_median(t, x, win):
    out = np.full(len(t), np.nan)
    j0 = 0
    f = np.isfinite(x)
    for i in range(0, len(t), 5):
        while t[j0] < t[i] - win / 2:
            j0 += 1
        j1 = np.searchsorted(t, t[i] + win / 2)
        seg = x[j0:j1][f[j0:j1]]
        if len(seg) > 3:
            out[i:i + 5] = np.median(seg)
    return out


def fig_session(name, side="left"):
    d = RE.load_rows(os.path.join(RES, f"rt_{name}_{side}.csv"))
    t, w = d["t"], d["omega"]
    rec = np.load(os.path.join(RES, f"recurrence_{name}_{side}.npz"))
    cyc, phi = offline_cycles(t, w)
    man = load_manual(name)
    fig, ax = plt.subplots(3, 1, figsize=(10, 8.5), sharex=True)
    ax[0].plot(t, np.degrees(w), ",", color="0.6", label="per frame (window 2 s)")
    ax[0].plot(t, np.degrees(d["omega_smooth"]), color=COL["flow"], label="causal median of last 10 s (3e output)")
    ax[0].set_ylabel("omega (deg/s)")
    ax[0].set_ylim(0, np.nanpercentile(np.degrees(w), 99.5) * 1.3)
    ax[0].legend(loc="upper right", fontsize=8)
    ax[0].set_title(f"{name} ({C.SESSIONS[name][3]})")
    ax[1].plot(t, np.degrees(phi), color=COL["flow"])
    for k in range(1, int(np.degrees(phi[-1]) // 360) + 1):
        ax[1].axhline(360 * k, color="0.7", lw=0.6, ls="--")
    for r in man:
        ax[1].axvline(float(r["time_s"]), color=COL["manual"], lw=0.8, alpha=0.7)
    ax[1].set_ylabel("integrated angle (deg)")
    ax[1].text(0.01, 0.9, "red lines: manual landmark marks (3b)", transform=ax[1].transAxes, fontsize=8, color=COL["manual"])
    ax[2].plot(t, d["period_cycle"], color=COL["flow"], label="causal: duration of the last full turn (3e)")
    if len(cyc):
        ax[2].plot(cyc[:, 0], cyc[:, 1], "o", ms=3, color="k", label="offline: turn starting at t (3c)")
    if len(rec["cycles"]):
        ax[2].plot(rec["cycles"][:, 0], rec["cycles"][:, 1], ".", ms=2, color=COL["recurrence"], alpha=0.5,
                   label="appearance recurrence, per sample")
    ax[2].axhline(float(rec["period"]), color=COL["recurrence"], ls="--", lw=1, label=f"recurrence period {float(rec['period']):.0f} s")
    for lm, t0, p in manual_periods(name):
        ax[2].plot([t0], [p], "*", ms=12, color=COL["manual"])
    ax[2].set_ylabel("period (s / rotation)")
    ax[2].set_xlabel("time (s)")
    ax[2].legend(loc="lower left", fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f"omega_{name}.png"), dpi=100)
    plt.close(fig)


def fig_recurrence():
    fig, axs = plt.subplots(2, len(ORDER), figsize=(4 * len(ORDER), 7.5))
    for k, name in enumerate(ORDER):
        r = np.load(os.path.join(RES, f"recurrence_{name}_left.npz"))
        Ts = r["T_small"]
        axs[0, k].imshow(r["S_small"].astype(float), extent=[Ts[0], Ts[-1], Ts[-1], Ts[0]], cmap="viridis", vmin=-0.2, vmax=1)
        axs[0, k].set_title(f"{name}: self-similarity")
        axs[0, k].set_xlabel("time (s)")
        axs[1, k].plot(r["tau"], r["A"], color=COL["recurrence"])
        axs[1, k].axvline(float(r["period"]), color="k", ls="--")
        axs[1, k].set_title(f"T = {float(r['period']):.1f} s")
        axs[1, k].set_xlabel("lag (s)")
    axs[0, 0].set_ylabel("time (s)")
    axs[1, 0].set_ylabel("mean correlation")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "recurrence_all.png"), dpi=90)
    plt.close(fig)


def fig_timing():
    bench = os.path.join(RES, "benchmark.json")
    if not os.path.exists(bench):
        return
    b = json.load(open(bench))
    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    names = [x["session"] for x in b]
    y = np.arange(len(b))
    for i, x in enumerate(b):
        p = np.array(x["proc_samples"]) * 1e3
        ax[0].boxplot(p, positions=[i], vert=False, widths=0.5, showfliers=False)
        ax[0].plot(x["frame_interval_s"] * 1e3, i, "r|", ms=25, mew=2)
        if x.get("proc_vis_mean_s"):
            ax[0].plot(x["proc_vis_mean_s"] * 1e3, i, "s", color="orange", ms=7)
    ax[0].set_yticks(y, names)
    ax[0].set_xlabel("time per frame (ms)")
    ax[0].set_title("processing time (box) vs frame interval 1/fps (red);\norange = mean with visualisation on")
    x0 = b[0]
    p = np.array(x0["proc_trace"]) * 1e3
    ax[1].plot(p, lw=0.5, label="processing time")
    ax[1].plot(np.array(x0["interval_trace"]) * 1e3, lw=0.5, color="r", label="time to next frame")
    ax[1].set_xlabel("frame")
    ax[1].set_ylabel("ms")
    ax[1].set_title(f"{x0['session']}: per frame")
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "timing.png"), dpi=100)
    plt.close(fig)


def fig_summary():
    rows = []
    fig, ax = plt.subplots(figsize=(9, 4))
    for i, name in enumerate(ORDER):
        s = json.load(open(os.path.join(RES, f"summary_{name}_left.json")))
        mp = [p for _, _, p in manual_periods(name)]
        rows.append((name, s, mp))
        if mp:
            ax.plot([i - 0.2] * len(mp), mp, "*", ms=12, color=COL["manual"], label="manual (3b)" if i == 0 else None)
        ax.plot(i - 0.07, s["recurrence_period_s"], "s", color=COL["recurrence"], label="appearance recurrence (3c)" if i == 0 else None)
        if s["cycles_offline_median_s"]:
            ax.errorbar(i + 0.07, s["cycles_offline_median_s"],
                        yerr=[[s["cycles_offline_median_s"] - s["cycles_offline_min_s"]], [s["cycles_offline_max_s"] - s["cycles_offline_median_s"]]],
                        fmt="o", color=COL["flow"], capsize=4, label="feature flow, integrated (3c/3e), min-max" if i == 0 else None)
        ax.plot(i + 0.2, s["period_mean_omega_s"], "^", color=COL["meanw"], label="2*pi / mean omega (whole video)" if i == 0 else None)
    ax.set_xticks(range(len(ORDER)), [f"{n}\n({json.load(open(os.path.join(RES, f'summary_{n}_left.json')))['duration_s']:.0f} s video)" for n in ORDER])
    ax.set_ylabel("rotation period (s)")
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "periods_summary.png"), dpi=110)
    plt.close(fig)
    return rows


def fig_examples():
    """One annotated frame per view (the 3e visualisation)."""
    tiles = []
    for name in ORDER:
        s = C.session(name)
        cap = cv2.VideoCapture(s["video"])
        ok, f = cap.read()
        est = RE.RotationEstimator(C.init_circle(f, s["ao"]), s["K"], s["D"])
        e = None
        for i in range(int(4.0 * 1 / np.median(np.diff(s["ts"][:50])))):
            e = est.process(f, s["ts"][i])
            ok, f = cap.read()
        tiles.append(cv2.resize(est.draw(f, e), (640, 400)))
    tiles.append(np.zeros_like(tiles[0]))
    img = np.vstack([np.hstack(tiles[0:3]), np.hstack(tiles[3:6])])
    cv2.imwrite(os.path.join(FIG, "examples_tracking.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 85])


def table(rows):
    lines = ["| Session | View | Video (s) | fps | Manual 3b (s) | Recurrence 3c (s) | Flow, offline per-turn median [min-max] (s) | Flow, causal last turn at end (s) | 2*pi/mean omega (s) | omega 10-90 % (deg/s) | spin axis (camera x,y,z) |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, s, mp in rows:
        cyc = f"{s['cycles_offline_median_s']:.1f} [{s['cycles_offline_min_s']:.0f}-{s['cycles_offline_max_s']:.0f}]" if s["cycles_offline_median_s"] else "video < 1 turn after start"
        last = f"{s['period_cycle_last_s']:.1f}" if s["period_cycle_last_s"] else "-"
        man = ", ".join(f"{p:.1f}" for p in mp) if mp else "-"
        ax = ", ".join(f"{v:+.2f}" for v in s["axis_end"])
        lines.append(f"| {name} | {s['desc']} | {s['duration_s']:.0f} | {s['fps_median']:.1f} | {man} | {s['recurrence_period_s']:.1f} | {cyc} | {last} | "
                     f"{s['period_mean_omega_s']:.1f} | {s['omega_p10_deg_s']:.2f}-{s['omega_p90_deg_s']:.2f} | {ax} |")
    txt = "\n".join(lines)
    open(os.path.join(RES, "periods_table.md"), "w").write(txt + "\n")
    print(txt)


def same_turn_table():
    """For each manually measured turn (3b), the period of the SAME turn (same start time) from the
    flow method (integrated omega, 3c) and from appearance recurrence (best match one turn later)."""
    lines = ["| Session | Landmark | Start (s) | Manual 3b (s) | Flow, same turn (s) | Recurrence, same turn (s) | Flow - manual |",
             "|---|---|---|---|---|---|---|"]
    out = []
    for name in ORDER:
        mp = manual_periods(name)
        if not mp:
            continue
        d = RE.load_rows(os.path.join(RES, f"rt_{name}_left.csv"))
        phi = integrated_angle(d["t"], d["omega"])
        rec = np.load(os.path.join(RES, f"recurrence_{name}_left.npz"))
        rc = rec["cycles"]
        for lm, t0, p in mp:
            a0 = np.interp(t0, d["t"], phi)
            pf = np.interp(a0 + 2 * np.pi, phi, d["t"]) - t0 if phi[-1] - a0 >= 2 * np.pi else np.nan
            pr = rc[np.argmin(np.abs(rc[:, 0] - t0)), 1] if len(rc) and np.min(np.abs(rc[:, 0] - t0)) < 2 else np.nan
            out.append((name, p, pf, pr))
            lines.append(f"| {name} | {lm} | {t0:.1f} | {p:.1f} | {pf:.1f} | {pr:.1f} | {100 * (pf - p) / p:+.1f} % |")
    txt = "\n".join(lines)
    open(os.path.join(RES, "same_turn_table.md"), "w").write(txt + "\n")
    print(txt)
    return out


if __name__ == "__main__":
    for n in ORDER:
        fig_session(n)
    fig_recurrence()
    fig_timing()
    table(fig_summary())
    same_turn_table()
    fig_examples()
    print("figures written to", FIG)
