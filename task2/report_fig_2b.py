"""2b figure for the REPORT, drawn at its printed size (so the text prints at ~7-8 pt).

Same data and methods as trajectory_2b.py (it reads that script's cached per-frame CSV);
only the picture is different:
  - no figure title (the caption says which recording it is),
  - only the two horizontal directions, in cm (the noisy per-frame stereo depth is left out,
    because it is not used for the result and its spikes look like a real movement),
  - left, the path of the centre drawn on the AO, magnified; right, the centre over time and
    the spectrum, plotted against the PERIOD in seconds so the 24 s peak can be read directly.

Run from inside task2/ (after trajectory_2b.py has made results/trajectory_<rec>.csv):
    python report_fig_2b.py            -> figures/report/trajectory_2b.png
"""
from pathlib import Path

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                    # noqa: E402

from stereo_utils import BOTTOM_LONG, load_calib, read_frame_pair  # noqa: E402
from trajectory_2b import compensate, dominant_period, load_or_measure  # noqa: E402

OUT = Path("figures/report")
WIDTH_CM, HEIGHT_CM = 12.6, 5.6          # printed size in the report (full text width)
COLOURS = {"image x": "#257de0", "image y": "#f47230"}   # categorical slots 1 and 2
plt.rcParams.update({"font.size": 7.5, "axes.titlesize": 7.5, "legend.fontsize": 7,
                     "axes.edgecolor": "#666666", "xtick.color": "#666666",
                     "ytick.color": "#666666", "axes.labelcolor": "#191919"})


def main(rec=BOTTOM_LONG):
    calib = load_calib()
    d = load_or_measure(rec, 3, calib)
    t_abs = d[:, 1]
    t = t_abs - t_abs[0]
    u, v = compensate(d)                                   # camera motion removed
    Z0 = float(np.median(d[:, 8]))
    k = Z0 / calib["f"]                                    # metres per pixel at the AO
    series = {"image x": 100 * k * (u - u.mean()), "image y": 100 * k * (v - v.mean())}

    cm = 1 / 2.54
    fig = plt.figure(figsize=(WIDTH_CM * cm, HEIGHT_CM * cm))
    # panel positions as fractions of the figure, set by hand so no labels overlap
    img_h = 0.80                                           # picture height
    img_w = img_h * HEIGHT_CM / WIDTH_CM                   # square picture
    rect_img = [0.005, 0.04, img_w, img_h]
    rect_cbar = [0.005 + img_w + 0.012, 0.04, 0.014, img_h]
    right_x0, right_w = 0.60, 0.375
    rect_time = [right_x0, 0.62, right_w, 0.27]
    rect_spec = [right_x0, 0.17, right_w, 0.25]

    # --- left: path of the centre on the AO, magnified about the middle of the path
    ax = fig.add_axes(rect_img)
    img, _ = read_frame_pair(rec, int(d[0, 0]), calib)
    uc, vc, rr = d[0, 2], d[0, 3], d[0, 4]
    half = int(rr * 1.12)
    y0, x0 = max(0, int(vc) - half), max(0, int(uc) - half)
    crop = cv2.cvtColor(img[y0:int(vc) + half, x0:int(uc) + half], cv2.COLOR_BGR2RGB)
    ax.imshow(crop, extent=(x0, x0 + crop.shape[1], y0 + crop.shape[0], y0))
    span = max(np.ptp(u), np.ptp(v))
    mag = max(1, int(round(0.8 * rr / span)))
    mu, mv = (u.min() + u.max()) / 2, (v.min() + v.max()) / 2
    sc = ax.scatter(uc + mag * (u - mu), vc + mag * (v - mv), c=t, s=0.6, cmap="viridis",
                    rasterized=True)
    ax.plot(uc, vc, "+", color="white", ms=8, mew=1.5)
    bar = mag * 0.10 / k                                   # 10 cm, magnified, in pixels
    bx, by = x0 + 0.07 * crop.shape[1], y0 + 0.93 * crop.shape[0]
    ax.plot([bx, bx + bar], [by, by], color="white", lw=2.5, solid_capstyle="butt")
    ax.text(bx + bar / 2, by - 0.035 * crop.shape[0], "10 cm", color="white", ha="center",
            va="bottom", fontsize=7)
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"Path of the centre, magnified {mag} times", loc="left")
    cax = fig.add_axes(rect_cbar)
    cb = fig.colorbar(sc, cax=cax, ticks=[0, 200, 400, 600])
    cb.set_label("time (s)", labelpad=2)
    cb.outline.set_edgecolor("#666666")

    # --- right top: centre over time
    ax = fig.add_axes(rect_time)
    for name, x in series.items():
        ax.plot(t, x, lw=0.6, color=COLOURS[name], label=name)
    ax.set_xlim(0, t[-1])
    ax.set_xlabel("time (s)", labelpad=1)
    ax.set_ylabel("offset (cm)")
    ax.set_title("Centre over time", loc="left")
    ax.grid(alpha=0.25, lw=0.5)

    # --- right bottom: spectrum against period
    ax = fig.add_axes(rect_spec)
    peak = None
    for name in ("image x", "image y"):
        p, freq, spec = dominant_period(t_abs, series[name] / 100)
        per, amp = 1 / freq[1:], spec[1:] / spec[1:].max()
        keep = (per >= 3) & (per <= 300)
        ax.semilogx(per[keep], amp[keep], lw=0.8, color=COLOURS[name], label=name)
        peak = p
    ax.set_xlim(300, 3)                                    # long periods on the left
    ax.set_xticks([200, 100, 50, 24, 10, 5])
    ax.set_xticklabels(["200", "100", "50", "24", "10", "5"])
    ax.minorticks_off()
    ax.set_ylim(0, 1.15)
    ax.annotate(f"swing {peak:.1f} s", xy=(peak * 1.06, 0.97), xytext=(75, 0.72),
                fontsize=7, color="#191919", ha="center", va="center",
                arrowprops=dict(arrowstyle="-", color="#666666", lw=0.6))
    ax.set_xlabel("period (s)", labelpad=1)
    ax.set_ylabel("strength")
    ax.set_title("Spectrum", loc="left")
    ax.legend(loc="upper right", frameon=False, handlelength=1.2, borderaxespad=0.3,
              labelspacing=0.3)                    # one key for both right-hand panels
    ax.grid(alpha=0.25, lw=0.5)

    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "trajectory_2b.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"magnified {mag} times, peak {peak:.1f} s, saved {out}")


if __name__ == "__main__":
    main()
