"""2c - check of the AO height with a SECOND SENSOR: a LiDAR on the ground floor looking up.

Data: 5 LiDAR captures (Livox, ~70 deg round field of view), 9 Dec 2026, from the ground floor,
in Dataset/Lidar_captures_of_Helios_form_the_ground_floor/  (binary .pcd, fields x y z intensity,
metres, LiDAR frame, x = viewing direction).

Method (per capture)
  1. Sphere: RANSAC sphere fit (4 random points, radius 3-6 m, 5 cm inlier band) on the points
     straight ahead (within 20 deg of the viewing direction, 10-30 m away), then least-squares
     refit on the inliers, iteratively trimmed at 3 x robust std. Gives centre C and radius R.
  2. Vertical: the building is "Manhattan" - walls are vertical, floor slabs are horizontal.
     Normals of all flat patches (PCA of 20 neighbours, sphere removed) are computed; "up" is the
     direction that is perpendicular to the wall normals and parallel to the slab normals
     (grid search, then least-squares refinement).
  3. Lowest point, measured DIRECTLY: the LiDAR sees the underside of the AO, so the points within
     25 cm (horizontally) of the bottom are taken, each corrected for the small curvature of the
     sphere, and the median height is the height of the lowest point above the LiDAR.
     (The sphere model, up.C - R, is also reported; it is ~4 cm lower because the AO is slightly
     flattened, see Task 4a.)
  Height above the floor = height above the LiDAR + height of the LiDAR above the floor
  (--lidar-height). The camera result of height_2c.py is compared in the same way (--cam-height).

Usage (from inside task2/, after height_2c.py):
  python lidar_2c.py                                   # heights above each sensor
  python lidar_2c.py --lidar-height 0.10 --cam-height 0.10
Outputs: results/lidar_2c.json, figures/lidar_2c.png
"""
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.spatial import cKDTree

from stereo_utils import DATA

LIDAR_DIR = DATA / "Lidar_captures_of_Helios_form_the_ground_floor"
BOTTOM_RADIUS_M = 0.25


def load_pcd(path):
    b = path.read_bytes()
    head, sep, body = b.partition(b"DATA binary\n")
    assert sep and b"FIELDS x y z intensity" in head, f"unexpected PCD format: {path}"
    return np.frombuffer(body, dtype=np.float32).reshape(-1, 4).astype(float)


def _sphere_lsq(P):
    A = np.c_[2 * P, np.ones(len(P))]
    s = np.linalg.lstsq(A, (P ** 2).sum(1), rcond=None)[0]
    return s[:3], np.sqrt(s[3] + s[:3] @ s[:3])


def fit_sphere(P, iters=2000, tol=0.05, seed=0):
    rng = np.random.default_rng(seed)
    best = (-1, None, None)
    for _ in range(iters):
        C, R = _sphere_lsq(P[rng.choice(len(P), 4, replace=False)])
        if not 3 < R < 6:
            continue
        n = (np.abs(np.linalg.norm(P - C, axis=1) - R) < tol).sum()
        if n > best[0]:
            best = (n, C, R)
    _, C, R = best
    for _ in range(5):
        res = np.linalg.norm(P - C, axis=1) - R
        inl = np.abs(res) < max(3 * 1.4826 * np.median(np.abs(res)), 0.02)
        C, R = _sphere_lsq(P[inl])
    res = np.linalg.norm(P[inl] - C, axis=1) - R
    return C, R, res.std()


def _normals(P, k=20):
    _, nb = cKDTree(P).query(P, k)
    Q = P[nb] - P[nb].mean(1, keepdims=True)
    w, v = np.linalg.eigh(np.einsum("nki,nkj->nij", Q, Q))
    return v[:, :, 0], w[:, 0] / w.sum(1)


def _directions_near_x(max_deg=40, n=200000):
    i = np.arange(n) + 0.5
    phi, th = np.arccos(1 - 2 * i / n), np.pi * (1 + 5 ** 0.5) * i
    d = np.c_[np.cos(phi), np.sin(phi) * np.cos(th), np.sin(phi) * np.sin(th)]
    return d[d[:, 0] > np.cos(np.radians(max_deg))]


def estimate_up(P, C, R):
    """Vertical from the building: wall normals are horizontal, slab normals are vertical."""
    keep = np.abs(np.linalg.norm(P - C, axis=1) - R) > 0.3
    n, flatness = _normals(P[keep][::2])
    n = n[flatness < 0.005]

    def votes(u, deg=3):
        c = np.abs(n @ u)
        return ((c < np.sin(np.radians(deg))) | (c > np.cos(np.radians(deg)))).sum()

    cands = _directions_near_x()
    u = cands[np.argmax([votes(c) for c in cands])]
    for _ in range(5):
        c = n @ u
        walls = n[np.abs(c) < np.sin(np.radians(5))]
        slabs = n[np.abs(c) > np.cos(np.radians(5))]
        w, v = np.linalg.eigh(walls.T @ walls - slabs.T @ slabs)
        u = v[:, 0] * np.sign(v[0, 0])
    return u, len(walls), len(slabs)


def measure(path):
    a = load_pcd(path)
    P = a[:, :3]
    r = np.linalg.norm(P, axis=1)
    ahead = (P[:, 0] / r > np.cos(np.radians(20))) & (r > 10) & (r < 30)
    C, R, rms = fit_sphere(P[ahead])
    up, n_walls, n_slabs = estimate_up(P, C, R)
    h = P @ up
    rho = np.linalg.norm((P - np.outer(h, up)) - (C - (C @ up) * up), axis=1)   # horizontal dist.
    on = (np.abs(np.linalg.norm(P - C, axis=1) - R) < 0.1) & (rho < BOTTOM_RADIUS_M)
    h_bottom = h[on] + (R - np.sqrt(R ** 2 - rho[on] ** 2))      # curvature correction (< 7 mm)
    return dict(
        capture=path.stem, points=len(a), centre=C.tolist(), distance_m=float(np.linalg.norm(C)),
        radius_m=float(R), diameter_m=float(2 * R), sphere_fit_rms_cm=float(100 * rms),
        up=up.tolist(), tilt_deg=float(np.degrees(np.arccos(up[0]))),
        wall_patches=int(n_walls), slab_patches=int(n_slabs),
        bottom_points=int(on.sum()),
        height_lowest_point_above_lidar_m=float(np.median(h_bottom)),
        height_lowest_point_std_m=float(h_bottom.std()),
        height_sphere_model_m=float(C @ up - R),
    ), (P, a[:, 3], C, R, up)


def plot(rows, cloud, cam, out_png, lidar_h=None, cam_h=None):
    """Figure for the report, drawn at its printed size (full text width, 8 pt text).
    Panel c shows the heights above the GROUND when both sensor heights are given (then the two
    sensors are compared on the same footing), otherwise above each sensor."""
    P, inten, C, R, up = cloud
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7,
                         "axes.edgecolor": "#666666", "xtick.color": "#666666",
                         "ytick.color": "#666666"})
    cm = 1 / 2.54
    fig = plt.figure(figsize=(15.9 * cm, 5.9 * cm))
    # panel positions as fractions of the figure, set by hand so nothing overlaps
    ax_a = fig.add_axes([0.085, 0.17, 0.225, 0.70])
    cax = fig.add_axes([0.32, 0.17, 0.010, 0.70])
    ax_b = fig.add_axes([0.445, 0.17, 0.20, 0.70])
    ax_c = fig.add_axes([0.775, 0.17, 0.20, 0.70])
    orange, blue, red = "#f47230", "#257de0", "#c0392b"

    # a - what the LiDAR sees, looking up
    r = np.linalg.norm(P, axis=1)
    az, el = np.degrees(np.arctan2(P[:, 1], P[:, 0])), np.degrees(np.arcsin(P[:, 2] / r))
    s = ax_a.scatter(-az, el, c=r, s=0.15, cmap="turbo", vmin=0, vmax=45, rasterized=True)
    ax_a.set(aspect="equal", xlabel="angle (deg)", ylabel="angle (deg)", xticks=[-30, 0, 30],
             yticks=[-30, 0, 30])
    ax_a.set_title(r"$\bf{a}$  LiDAR, looking up", loc="left")
    cb = fig.colorbar(s, cax=cax, ticks=[0, 15, 30, 45])
    cb.set_label("distance (m)", labelpad=2)
    cb.outline.set_edgecolor("#666666")
    ax_a.annotate("the AO", (6, 6), (27, 33), fontsize=7, ha="center", va="center",
                  bbox=dict(fc="white", ec="#666666", lw=0.6, boxstyle="round,pad=0.25"),
                  arrowprops=dict(arrowstyle="->", color="k", lw=0.8))

    # b - vertical slice through the AO centre AND the LiDAR: height against horizontal position
    h = P @ up
    e1 = -(C - (C @ up) * up); e1 /= np.linalg.norm(e1)      # horizontal: from the AO axis to the LiDAR
    e2 = np.cross(up, e1)
    x, y = P @ e1 - C @ e1, P @ e2 - C @ e2
    x_lidar = -C @ e1                                         # LiDAR's sideways offset (~1 m)
    sl = np.abs(y) < 0.15
    on = sl & (np.abs(np.linalg.norm(P - C, axis=1) - R) < 0.1)
    ax_b.scatter(x[on], h[on], s=1.5, c=orange, rasterized=True)
    t = np.linspace(0, 2 * np.pi, 400)
    ax_b.plot(R * np.cos(t), C @ up + R * np.sin(t), "k--", lw=0.7)
    hb = rows[-1]["height_lowest_point_above_lidar_m"]
    ax_b.plot(x_lidar, 0, "k^", ms=5)
    ax_b.axhline(0, color="#666666", lw=0.6, ls=":")
    ax_b.plot(0, hb, "o", mfc="none", mec=red, ms=5, mew=1.2)
    ax_b.annotate("", (0, hb), (0, 0), arrowprops=dict(arrowstyle="<->", color=red, lw=1))
    ax_b.text(0, hb / 2, f"{hb:.2f} m", color=red, va="center", ha="center", fontsize=7,
              bbox=dict(fc="white", ec="none", pad=1.0))            # sits on the arrow, inside the panel
    # direct labels instead of a legend
    ax_b.text(0, C @ up + 0.5, "fitted\nsphere", ha="center", va="center", fontsize=7)
    ax_b.text(-1.0, C @ up - R - 1.0, "LiDAR\npoints", color=orange, ha="right", va="top", fontsize=7)
    ax_b.text(x_lidar + 0.8, 0.9, "LiDAR", ha="left", va="bottom", fontsize=7)
    ax_b.set(aspect="equal", xlim=(-9, 9), ylim=(-1.5, 33), xlabel="horizontal (m)",
             ylabel="height above the LiDAR (m)", xticks=[-5, 0, 5])
    ax_b.set_title(r"$\bf{b}$  Side cut", loc="left")
    ax_b.grid(alpha=0.25, lw=0.5)

    # c - all measurements of the lowest point, above the ground if both sensor heights are known
    ground = lidar_h is not None and cam is not None and cam_h is not None
    off_l = lidar_h if ground else 0.0
    off_c = cam_h if ground else 0.0
    hs = np.array([r_["height_lowest_point_above_lidar_m"] for r_ in rows]) + off_l
    ax_c.errorbar(range(1, len(hs) + 1), hs, yerr=[r_["height_lowest_point_std_m"] for r_ in rows],
                  fmt="o", color=orange, ms=4, capsize=2, lw=0.8, label="LiDAR, 9th Dec")
    m = hs.mean()
    ax_c.axhline(m, color=orange, lw=0.6)
    xs = len(hs) + 2.2
    ticks, labels = list(range(1, len(hs) + 1)), [str(i) for i in range(1, len(hs) + 1)]
    if cam is not None:
        hc = cam["h"] + off_c
        ax_c.errorbar(xs, hc, yerr=cam["err"], fmt="s", color=blue, ms=4, capsize=2, lw=0.8,
                      label="cameras, 7th Dec")
        ticks.append(xs); labels.append("cameras")
    ax_c.set_xticks(ticks, labels)
    ax_c.set_xlim(0.4, xs + 1.0)
    ax_c.set_xlabel("LiDAR capture", labelpad=1, x=0.35)
    ax_c.set(ylabel="height above the " + ("ground (m)" if ground else "sensor (m)"),
             ylim=(m - 0.25, m + 0.3))
    ax_c.set_title(r"$\bf{c}$  Lowest point of the AO", loc="left")
    ax_c.legend(loc="upper left", frameon=False, handlelength=1.0, borderaxespad=0.2)
    ax_c.grid(alpha=0.25, lw=0.5)
    fig.savefig(out_png, dpi=300)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lidar-height", type=float, default=None, help="LiDAR above the floor (m)")
    ap.add_argument("--cam-height", type=float, default=None, help="camera above the floor (m)")
    args = ap.parse_args()

    rows, cloud = [], None
    for p in sorted(LIDAR_DIR.glob("*.pcd")):
        row, cloud = measure(p)
        rows.append(row)
        print(f"{row['capture']}: distance {row['distance_m']:.3f} m, R {row['radius_m']:.3f} m "
              f"(rms {row['sphere_fit_rms_cm']:.1f} cm), tilt {row['tilt_deg']:.2f} deg, "
              f"lowest point {row['height_lowest_point_above_lidar_m']:.3f} m above the LiDAR")

    hs = np.array([r["height_lowest_point_above_lidar_m"] for r in rows])
    out = dict(captures=rows, n_captures=len(rows),
               height_lowest_point_above_lidar_m=float(hs.mean()),
               height_spread_between_captures_m=float(hs.std(ddof=1)),
               diameter_m=float(np.mean([r["diameter_m"] for r in rows])),
               distance_to_centre_m=float(np.mean([r["distance_m"] for r in rows])))
    cam = None
    try:
        c = json.load(open("results/height_2c.json"))
        cam = dict(h=c["height_lowest_point_above_camera_m"], err=c["height_std_over_windows_m"])
        out["camera_height_lowest_point_above_camera_m"] = cam["h"]
        out["camera_minus_lidar_m"] = cam["h"] - out["height_lowest_point_above_lidar_m"]
    except FileNotFoundError:
        print("results/height_2c.json not found - run height_2c.py for the comparison")
    if args.lidar_height is not None:
        out["lidar_height_above_floor_m"] = args.lidar_height
        out["height_lowest_point_above_floor_lidar_m"] = hs.mean() + args.lidar_height
    if cam is not None and args.cam_height is not None:
        out["camera_height_above_floor_m"] = args.cam_height
        out["height_lowest_point_above_floor_camera_m"] = cam["h"] + args.cam_height
    if "height_lowest_point_above_floor_lidar_m" in out and "height_lowest_point_above_floor_camera_m" in out:
        out["camera_minus_lidar_above_floor_m"] = (out["height_lowest_point_above_floor_camera_m"]
                                                   - out["height_lowest_point_above_floor_lidar_m"])

    json.dump(out, open("results/lidar_2c.json", "w"), indent=2)
    plot(rows, cloud, cam, "figures/lidar_2c.png", args.lidar_height, args.cam_height)
    print(f"\nLiDAR: lowest point {hs.mean():.3f} +- {hs.std(ddof=1):.3f} m above the LiDAR "
          f"({len(rows)} captures), diameter {out['diameter_m']:.2f} m")
    if cam is not None:
        print(f"cameras: {cam['h']:.3f} +- {cam['err']:.3f} m above the camera "
              f"-> difference {100 * out['camera_minus_lidar_m']:+.1f} cm")
    for k in ("height_lowest_point_above_floor_lidar_m", "height_lowest_point_above_floor_camera_m"):
        if k in out:
            print(f"{k}: {out[k]:.3f} m")
    print("saved results/lidar_2c.json, figures/lidar_2c.png")


if __name__ == "__main__":
    main()
