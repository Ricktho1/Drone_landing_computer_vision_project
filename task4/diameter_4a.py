"""4a - Diameter of the AO and whether its radius is the same in all directions.

Method (stereo Arducams, rectified left image):
  1. Outline of the AO from task2's segment_orange, distance |C| to its centre from stereo
     (disparity of the circle centres in the left and right image).
  2. Cone fit. A sphere is seen as a circular cone of viewing rays around the direction d to its
     centre, with half-angle rho:  d . r_i = cos(rho)  for every outline ray r_i. Solved linearly
     (r_i . x = 1, x = d / cos rho). This is exact under perspective, so it does not matter where
     in the image the AO is (a plain pixel radius would be stretched near the image edge).
  3. Radius R = |C| sin(rho), diameter D = 2R. Per outline point: R_i = |C| sin(acos(d . r_i)),
     plotted against the direction theta_i around the centre in the image -> radius consistency.
Repeated over many frames of each recording (the AO rotates, so a lump on the surface would move
round, while a real flattening of the shape stays at the same theta).

Views:
  side      Floor6_20261207_170506  camera roughly level  -> image up = world up
  side 90   Floor6_20261207_172153  camera turned 90 deg  -> world up is along the image x axis
  bottom    FloorG_20261207_173418  camera looking up     -> sees the horizontal cross-section

Run from inside task4/:  python diameter_4a.py   -> figures/diameter_4a.png, results/diameter_4a.json
"""
import json
import sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "task2"))
from centroid_2a import centre_circle, outline_points           # noqa: E402
from segment_orange import segment_orange, overlay               # noqa: E402
from stereo_utils import (SIDE_LONG, BOTTOM_LONG, load_calib, iter_frame_pairs,  # noqa: E402
                          read_timestamps, triangulate, pixel_rays)

RESULTS = Path("results")
# Known reference: size of the Sun model as given to the group (about 9 m across). Used only to
# check each view's stereo scale; cite its source in the report.
REFERENCE_DIAMETER_M = 9.0
BEST_VIEW = "bottom"   # agrees with the reference (+3 %); the side views read 5-9 % small
VIEWS = [("side", SIDE_LONG, 300), ("side 90", "Floor6_20261207_172153", 30),
         ("bottom", BOTTOM_LONG, 300)]
BINS = np.arange(-180, 181, 10)


def fit_cone(rays):
    """Axis d (unit) and half-angle rho of the cone through the rays: r_i . x = 1, x = d / cos(rho)."""
    x = np.linalg.lstsq(rays, np.ones(len(rays)), rcond=None)[0]
    return x / np.linalg.norm(x), np.arccos(1 / np.linalg.norm(x))


def measure_frame(calib, left, right):
    mask = segment_orange(left)
    (u, v), _ = centre_circle(mask)
    (ur, _), _ = centre_circle(segment_orange(right))
    dist = np.linalg.norm(triangulate(calib, u, v, ur))
    pts = outline_points(mask, drop_border=True)
    rays = pixel_rays(calib, pts)
    d, rho = fit_cone(rays)
    rho_i = np.arccos(np.clip(rays @ d, -1, 1))
    c = calib["K"] @ d
    c = c[:2] / c[:2 + 1][-1]
    theta = np.degrees(np.arctan2(-(pts[:, 1] - c[1]), pts[:, 0] - c[0]))   # 0 = image right, 90 = image up
    return dict(dist=dist, R=dist * np.sin(rho), R_i=dist * np.sin(rho_i), theta=theta,
                mask=mask, pts=pts, centre=c)


def radius_profile(theta, R_i):
    idx = np.digitize(theta, BINS) - 1
    return np.array([np.median(R_i[idx == k]) if np.any(idx == k) else np.nan
                     for k in range(len(BINS) - 1)])


def axis_radius(theta, R_i, angle, half_width=10):
    """Mean radius within +/- half_width degrees of the direction angle (and its opposite)."""
    dth = np.abs((theta - angle + 180) % 360 - 180)
    dth2 = np.abs((theta - angle) % 360 - 180)
    return np.mean(R_i[(dth < half_width) | (dth2 < half_width)])


if __name__ == "__main__":
    calib = load_calib()
    results, profiles, examples = {}, {}, {}
    for name, rec, step in VIEWS:
        frames = []
        for idx, t, left, right in iter_frame_pairs(rec, step=step, calib=calib):
            frames.append(measure_frame(calib, left, right))
            if name not in examples:
                examples[name] = (left, frames[-1])
        R = np.array([f["R"] for f in frames])
        prof = np.array([radius_profile(f["theta"], f["R_i"]) for f in frames])
        horiz = np.array([axis_radius(f["theta"], f["R_i"], 0) for f in frames])
        vert = np.array([axis_radius(f["theta"], f["R_i"], 90) for f in frames])
        profiles[name] = prof
        results[name] = {
            "recording": rec, "frames": len(frames),
            "distance_m": float(np.median([f["dist"] for f in frames])),
            "diameter_m": float(2 * np.median(R)), "diameter_std_m": float(2 * np.std(R)),
            "diameter_along_image_x_m": float(2 * np.median(horiz)),
            "diameter_along_image_y_m": float(2 * np.median(vert)),
            "ratio_y_over_x": float(np.median(vert / horiz)),
            "radius_min_max_over_directions_m": [float(np.nanmin(np.nanmedian(prof, 0))),
                                                 float(np.nanmax(np.nanmedian(prof, 0)))],
        }
        r = results[name]
        print(f"{name:8s} ({rec}, {len(frames)} frames, {r['distance_m']:.1f} m away): "
              f"D = {r['diameter_m']:.3f} +/- {r['diameter_std_m']:.3f} m | "
              f"along image x {r['diameter_along_image_x_m']:.3f} m, along image y "
              f"{r['diameter_along_image_y_m']:.3f} m, y/x = {r['ratio_y_over_x']:.3f}")

    # Check each view's absolute scale against the known size. The SHAPE results (ratios, radius
    # against direction) do not depend on the scale, so they hold for every view.
    print(f"\nagainst the reference diameter of {REFERENCE_DIAMETER_M:.1f} m:")
    for name, r in results.items():
        r["error_vs_reference_pct"] = 100 * (r["diameter_m"] / REFERENCE_DIAMETER_M - 1)
        print(f"   {name:8s} {r['diameter_m']:.2f} m  ({r['error_vs_reference_pct']:+.1f} %)")
    best = results[BEST_VIEW]
    summary = {
        "views": results,
        "reference_diameter_m": REFERENCE_DIAMETER_M,
        "best_view": BEST_VIEW,
        "diameter_m": best["diameter_m"],
        "radius_m": best["diameter_m"] / 2,
        # uncertainty: disagreement with the reference, at least the frame-to-frame spread
        "radius_err_m": max(abs(best["diameter_m"] - REFERENCE_DIAMETER_M), best["diameter_std_m"]) / 2,
        "note": "image y = world vertical in 'side'; image x = world vertical in 'side 90'. "
                "Side-view stereo distances read 5-9 % small (scale of those set-ups); "
                "shape ratios are scale-free and valid.",
    }
    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "diameter_4a.json", "w") as fh:
        json.dump(summary, fh, indent=2)
    print(f"\nused for 4b: {BEST_VIEW} view, D = {summary['diameter_m']:.2f} m, "
          f"R = {summary['radius_m']:.3f} +/- {summary['radius_err_m']:.3f} m -> results/diameter_4a.json")

    # ---- figure, drawn at its printed size (full text width, 8 pt text) -------------------
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7,
                         "axes.edgecolor": "#666666", "xtick.color": "#666666",
                         "ytick.color": "#666666"})
    cm = 1 / 2.54
    W, H = 13.5, 3.3                            # printed at 0.85 of the text width
    fig = plt.figure(figsize=(W * cm, H * cm))
    LABEL = {"side": "side", "side 90": "turned 90\N{DEGREE SIGN}", "bottom": "bottom"}
    TITLE = {"side": "Side", "side 90": "Turned 90\N{DEGREE SIGN}", "bottom": "Bottom"}
    COLOUR = {"side": "#257de0", "side 90": "#f47230", "bottom": "#00b894"}   # slots 1-3
    pw, ph = 2.2 / W, 2.2 / H                   # square photos, 2.2 cm
    for k, (name, (img, f)) in enumerate(examples.items()):
        ax = fig.add_axes([0.004 + k * (pw + 0.1 / W), 0.04, pw, ph])
        vis = img.copy()
        dev = f["R_i"] - f["R"]
        col = plt.cm.coolwarm(np.clip(dev / 0.15, -1, 1) / 2 + 0.5)[:, :3] * 255
        for p_, cl in zip(f["pts"].astype(int), col):
            cv2.circle(vis, tuple(p_), 4, tuple(int(x) for x in cl[::-1]), -1)
        c = f["centre"]
        half = 1.12 * np.ptp(f["pts"][:, 0]) / 2
        L = 1.06 * half
        cv2.line(vis, (int(c[0] - L), int(c[1])), (int(c[0] + L), int(c[1])), (255, 255, 255), 1)
        cv2.line(vis, (int(c[0]), int(c[1] - L)), (int(c[0]), int(c[1] + L)), (255, 255, 255), 1)
        y0, y1 = int(max(0, c[1] - half)), int(min(vis.shape[0], c[1] + half))
        x0, x1 = int(max(0, c[0] - half)), int(min(vis.shape[1], c[0] + half))
        ax.imshow(cv2.cvtColor(vis[y0:y1, x0:x1], cv2.COLOR_BGR2RGB))
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor(COLOUR[name]); sp.set_linewidth(1.5)   # frame colour = line colour
        ax.set_title(TITLE[name], pad=3)          # diameters are in the table
    cx = 0.004 + 3 * (pw + 0.1 / W) + 0.02 / W
    cax = fig.add_axes([cx, 0.04, 0.13 / W, ph])
    sm = plt.cm.ScalarMappable(cmap="coolwarm", norm=plt.Normalize(-15, 15))
    cb = fig.colorbar(sm, cax=cax, ticks=[-15, 0, 15])
    cax.set_title("cm", fontsize=7, pad=3)
    cb.outline.set_edgecolor("#666666")

    centres = (BINS[:-1] + BINS[1:]) / 2
    ax = fig.add_axes([9.05 / W, 0.25, (13.15 - 9.05) / W, 0.61])
    for name, prof in profiles.items():
        med = np.nanmedian(prof, 0)
        q1, q3 = np.nanpercentile(prof, [25, 75], axis=0)
        ax.fill_between(centres, 100 * (q1 - np.nanmean(med)), 100 * (q3 - np.nanmean(med)),
                        color=COLOUR[name], alpha=0.15, lw=0)
        ax.plot(centres, 100 * (med - np.nanmean(med)), lw=1.2, color=COLOUR[name], label=LABEL[name])
    ax.axhline(0, color="#666666", lw=0.6)
    ax.set_xticks([-180, -90, 0, 90, 180], ["left", "down", "right", "up", "left"])
    ax.set_xlim(-180, 180)
    ax.set_ylim(-10, 15)
    ax.set_yticks([-10, -5, 0, 5, 10])
    ax.set_xlabel("direction in the image", labelpad=1)
    ax.set_ylabel("deviation (cm)", labelpad=1)
    ax.set_title("Radius against direction", loc="left", pad=3)
    ax.legend(loc="upper center", ncol=3, frameon=False, handlelength=0.9, columnspacing=0.6,
              handletextpad=0.3, borderaxespad=0.15, fontsize=6.5)
    ax.grid(alpha=0.25, lw=0.5)
    fig.savefig("figures/diameter_4a.png", dpi=300)
    print("saved figures/diameter_4a.png")
