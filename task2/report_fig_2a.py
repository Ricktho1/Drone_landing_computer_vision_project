"""2a figure for the REPORT, drawn at its printed size (so the text prints at ~8 pt).

Same frames and methods as centroid_2a.py; only the picture is different:
  - both photos cropped to a square around the AO (grey where the crop leaves the image),
  - no text burned into the photos: panel titles and ONE shared key,
  - bigger centre markers.

Run from inside task2/:  python report_fig_2a.py [--rotate]
  -> figures/report/centroid_2a.png        (same orientation as the recording)
  -> figures/report/centroid_2a_rot.png    (--rotate: the bottom-view photo turned 90 deg clockwise,
                                            so the image edge that cuts the AO is at the top)
"""
import argparse
from pathlib import Path

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                    # noqa: E402
from matplotlib.lines import Line2D                                # noqa: E402

from centroid_2a import all_centres, centre_circle                # noqa: E402
from segment_orange import segment_orange                         # noqa: E402
from stereo_utils import SIDE_LONG, BOTTOM_CUT, load_calib, read_frame_pair  # noqa: E402

OUT = Path("figures/report")
WIDTH_CM = 11.0            # printed width in the report (cm)
GREY = 0.55
# different shapes, so that markers on top of each other stay visible
STYLE = {"moments": dict(color="red", marker="x", ms=8, mew=2.0, mfc="none", label="image moments"),
         "ellipse": dict(color="gold", marker="+", ms=12, mew=2.0, mfc="none", label="ellipse fit"),
         "robust": dict(color="lime", marker="o", ms=14, mew=1.8, mfc="none",
                        label="robust circle fit")}
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 8})


def square_crop(img, centre, r, scale=1.35):
    """Square of side 2*scale*r around centre; parts outside the image are grey.
    Returns the crop (RGB float) and the offset (x0, y0) of the crop in image coordinates."""
    h = int(round(scale * r))
    x0, y0 = int(round(centre[0])) - h, int(round(centre[1])) - h
    out = np.full((2 * h, 2 * h, 3), GREY)
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB) / 255.0
    sx0, sy0 = max(x0, 0), max(y0, 0)
    sx1, sy1 = min(x0 + 2 * h, img.shape[1]), min(y0 + 2 * h, img.shape[0])
    out[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = rgb[sy0:sy1, sx0:sx1]
    return out, (x0, y0), (sx0 - x0, sy0 - y0, sx1 - x0, sy1 - y0)


def panel(ax, img, title):
    mask = segment_orange(img)
    (cx, cy), r = centre_circle(mask)
    crop, (x0, y0), (ix0, iy0, ix1, iy1) = square_crop(img, (cx, cy), r)
    m = np.zeros(crop.shape[:2], bool)
    sub = mask[max(y0, 0):max(y0, 0) + (iy1 - iy0), max(x0, 0):max(x0, 0) + (ix1 - ix0)] > 0
    m[iy0:iy1, ix0:ix1] = sub
    crop[m] = 0.55 * crop[m] + 0.45 * np.array([1.0, 0.0, 1.0])      # mask in magenta
    ax.imshow(crop, interpolation="antialiased")
    ax.set_xlim(-0.5, crop.shape[1] - 0.5), ax.set_ylim(crop.shape[0] - 0.5, -0.5)
    n = crop.shape[0]                                    # image edges that lie inside the crop
    for inside, xs, ys in ((ix0 > 0, [ix0, ix0], [iy0, iy1]), (ix1 < n, [ix1, ix1], [iy0, iy1]),
                           (iy0 > 0, [ix0, ix1], [iy0, iy0]), (iy1 < n, [ix0, ix1], [iy1, iy1])):
        if inside:
            ax.plot(np.array(xs) - 0.5, np.array(ys) - 0.5, "--", color="white", lw=1.0)
    ax.add_patch(plt.Circle((cx - x0, cy - y0), r, fill=False, ec="lime", lw=1.2))
    for name, c in all_centres(mask).items():
        if c is not None:
            s = {k: v for k, v in STYLE[name].items() if k != "label"}
            ax.plot(c[0] - x0, c[1] - y0, ls="", zorder={"robust": 3, "ellipse": 4, "moments": 5}[name], **s)
    ax.set_title(title)
    ax.set_xticks([]), ax.set_yticks([])
    return {k: v for k, v in all_centres(mask).items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rotate", action="store_true")
    args = ap.parse_args()
    calib = load_calib()
    side, _ = read_frame_pair(SIDE_LONG, 150, calib)
    cut, _ = read_frame_pair(BOTTOM_CUT, 150, calib)
    if args.rotate:
        cut = cv2.rotate(cut, cv2.ROTATE_90_CLOCKWISE)

    w = WIDTH_CM / 2.54
    fig, axs = plt.subplots(1, 2, figsize=(w, w * 0.56))
    panel(axs[0], side, "(a) Whole AO visible")
    panel(axs[1], cut, "(b) AO cut off by the image edge")
    # smaller symbols in the key than in the picture
    key = {"moments": dict(ms=5, mew=1.5), "ellipse": dict(ms=7, mew=1.5), "robust": dict(ms=6, mew=1.3)}
    handles = [Line2D([], [], ls="", **{**STYLE[k], **key[k]}) for k in STYLE]
    handles.append(Line2D([], [], color="white", ls="--", lw=1, label="edge of the image"))
    leg = fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=7,
                     handlelength=1.2, handletextpad=0.3, columnspacing=1.2)
    for t in leg.get_texts():
        t.set_color("black")
    leg.legend_handles[-1].set_color("0.4")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.93, bottom=0.10, wspace=0.04)
    OUT.mkdir(parents=True, exist_ok=True)
    name = OUT / ("centroid_2a_rot.png" if args.rotate else "centroid_2a.png")
    fig.savefig(name, dpi=300)
    print("saved", name)


if __name__ == "__main__":
    main()
