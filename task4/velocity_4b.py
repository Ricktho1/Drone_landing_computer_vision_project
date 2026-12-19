"""4b - Linear velocity of the AO's surface as a function of latitude, and the landing speed.

The AO turns as one rigid body about its vertical axis with angular speed  w = 2 pi / T.
A surface point at latitude lat is at distance R cos(lat) from the axis, so it moves along its
circle of latitude (east-west, horizontal) with speed

        v(lat) = w * R * cos(lat)          (maximum at the equator, zero at the poles)

(The real Sun rotates faster at its equator than near its poles; the model is rigid, so it does
not.) The AO is ~3 % flatter vertically than horizontally (4a); for an oblate spheroid the distance
from the axis at a given geocentric latitude differs from R cos(lat) by less than ~1.5 %,
which is below the uncertainty of R here, so a sphere is used.

Landing speed in the Earth (ground) frame: to touch down without sliding, the drone must match the
velocity of the landing point, i.e. the horizontal surface velocity v(lat) plus the swing velocity
of the whole AO (2b), which changes with time. Only the horizontal part is fixed by the AO; the
vertical descent speed is the drone's own choice.

Inputs (defaults read from the other scripts' results):
  R      task4/results/diameter_4a.json   (bottom view; uncertainty = difference to the 9 m reference)
  T      --period (from Task 3). Without it: our own estimate, results/rotation_period.json
         (rotation_period.py, 30-min video); if that is missing, the rough value from task2/height_2c.py.
         The AO does not spin at a constant speed (rotation_period.py): the fastest 30 s spin
         (period_at_fastest_spin_s) gives the worst-case surface speed. With --period the fastest
         spin is scaled by the same factor.
  sense  task2/results/height_2c.json     (direction of rotation seen from above)
  swing  task2/results/trajectory_<bottom view>.json  (95th percentile of the horizontal swing speed)

Run from inside task4/:  python velocity_4b.py [--period 455 --period-err 5]
Outputs: figures/velocity_4b.png, results/velocity_4b.json
"""
import argparse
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
from stereo_utils import SIDE_LONG, BOTTOM_LONG, load_calib, read_frame_pair, pixel_rays  # noqa: E402
from diameter_4a import measure_frame                                                     # noqa: E402

T2 = HERE.parent / "task2" / "results"
RESULTS = HERE / "results"


def load_inputs(args):
    d4a = json.load(open(RESULTS / "diameter_4a.json"))
    R, R_err = d4a["radius_m"], d4a["radius_err_m"]          # bottom view, checked against 9 m
    if args.radius is not None:
        R, R_err = args.radius, args.radius_err
    h2c = json.load(open(T2 / "height_2c.json"))
    own = RESULTS / "rotation_period.json"
    fast_ratio = None
    if own.exists():
        rp = json.load(open(own))
        fast_ratio = rp["period_at_fastest_spin_s"] / rp["period_s"]
    if args.period is not None:
        T, T_err, T_src = args.period, args.period_err, "Task 3 (--period)"
    elif own.exists():
        T, T_err, T_src = rp["period_s"], rp["period_err_s"], "own estimate (rotation_period.py, 30-min video)"
    else:
        T = h2c["rotation_period_median_s"]
        q1, q3 = h2c["rotation_period_iqr_s"]
        T_err, T_src = (q3 - q1) / 2, "PRELIMINARY: task2/height_2c.py axis fit (replace with Task 3)"
    T_fast = T * fast_ratio if fast_ratio else None
    sense = +1 if h2c["rotation_sense"].startswith("counter") else -1
    swing = json.load(open(T2 / f"trajectory_{BOTTOM_LONG}.json"))["image_plane_speed_m_s"]["p95"]
    return R, R_err, T, T_err, T_src, T_fast, sense, h2c["rotation_sense"], swing


def surface_speed(lat_deg, R, T):
    return 2 * np.pi / T * R * np.cos(np.radians(lat_deg))


def draw_grid(img, calib, C, R, up, sense, w, step=15, arrow_px_per_mps=1200):
    """Latitude/longitude grid and velocity arrows, projected exactly (perspective) into the image."""
    f = C / np.linalg.norm(C)
    e2 = -f - (-f @ up) * up                      # horizontal, pointing from the AO to the camera
    e2 /= np.linalg.norm(e2)
    e1 = np.cross(up, e2)                         # horizontal, completes the frame (e1, e2, up)

    def point(lat, lon):
        la, lo = np.radians(lat), np.radians(lon)
        return C + R * (np.cos(la) * (np.sin(lo) * e1 + np.cos(lo) * e2) + np.sin(la) * up)

    def visible(P):
        return (P - C) @ P < 0                    # surface normal faces the camera

    def proj(P):
        p = calib["K"] @ P
        return p[:2] / p[2]

    out = img.copy()
    for lat in range(-90 + step, 90, step):       # circles of latitude
        pts = [point(lat, lo) for lo in range(-180, 181, 3)]
        for a, b in zip(pts[:-1], pts[1:]):
            if visible(a) and visible(b):
                col = (0, 200, 255) if lat == 0 else (255, 255, 255)
                cv2.line(out, tuple(proj(a).astype(int)), tuple(proj(b).astype(int)), col, 4 if lat == 0 else 1)
    for lon in range(-180, 180, step):            # meridians
        pts = [point(la, lon) for la in range(-90, 91, 3)]
        for a, b in zip(pts[:-1], pts[1:]):
            if visible(a) and visible(b):
                cv2.line(out, tuple(proj(a).astype(int)), tuple(proj(b).astype(int)), (255, 255, 255), 1)
    for lat in range(-75, 76, 15):                # velocity arrows on the meridian facing the camera
        for lon in (-30, 0, 30):
            P = point(lat, lon)
            if not visible(P):
                continue
            vel = sense * w * np.cross(up, P - C)          # v = w x r  (m/s)
            speed = np.linalg.norm(vel)
            if speed < 1e-6:
                continue
            a = proj(P)
            b = proj(P + vel / speed * 0.05)               # 5 cm step along the velocity
            dirn = (b - a) / np.linalg.norm(b - a)
            tip = a + dirn * speed * arrow_px_per_mps
            cv2.arrowedLine(out, tuple(a.astype(int)), tuple(tip.astype(int)), (0, 0, 255), 3, tipLength=0.3)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", type=float, help="rotation period from Task 3 (s)")
    ap.add_argument("--period-err", type=float, default=0.0)
    ap.add_argument("--radius", type=float, help="override R (m), e.g. after a laser scale check")
    ap.add_argument("--radius-err", type=float, default=0.0)
    ap.add_argument("--pitch", type=float, default=0.0,
                    help="side camera pitch (deg, + = looking up); 0 = camera level")
    args = ap.parse_args()

    R, R_err, T, T_err, T_src, T_fast, sense, sense_txt, swing = load_inputs(args)
    w = 2 * np.pi / T
    lat = np.linspace(-90, 90, 181)
    v = surface_speed(lat, R, T)
    rel_err = np.hypot(R_err / R, T_err / T)

    print(f"R = {R:.3f} +/- {R_err:.3f} m,  T = {T:.1f} +/- {T_err:.1f} s  [{T_src}]")
    print(f"w = {w:.5f} rad/s = {np.degrees(w):.3f} deg/s, rotation {sense_txt}")
    print(f"swing speed of the whole AO (95th percentile, horizontal): {100 * swing:.1f} cm/s\n")
    if T_fast:
        print(f"fastest spin (30 s average): one turn would take {T_fast:.0f} s\n")
    print(" latitude | mean surface speed    | fastest spin | worst case (fastest spin + swing)")
    table = []
    for la in (0, 15, 30, 45, 60, 75, 90):
        s = surface_speed(la, R, T)
        sf = surface_speed(la, R, T_fast) if T_fast else s
        table.append({"latitude_deg": la, "v_m_s": float(s), "v_err_m_s": float(s * rel_err),
                      "v_plus_swing_p95_m_s": float(s + swing),
                      "v_fastest_spin_m_s": float(sf), "v_worst_case_m_s": float(sf + swing)})
        print(f"   {la:3d} deg | {100 * s:5.2f} +/- {100 * s * rel_err:4.2f} cm/s | {100 * sf:6.2f} cm/s"
              f"  | up to {100 * (sf + swing):5.2f} cm/s")

    out = {"R_m": R, "R_err_m": R_err, "T_s": T, "T_err_s": T_err, "T_source": T_src,
           "T_at_fastest_spin_s": T_fast,
           "omega_rad_s": w, "rotation_sense": sense_txt, "swing_speed_p95_m_s": swing,
           "formula": "v(lat) = 2*pi/T * R * cos(lat)", "table": table}
    RESULTS.mkdir(exist_ok=True)
    json.dump(out, open(RESULTS / "velocity_4b.json", "w"), indent=2)

    # ---- figure ----------------------------------------------------------------------------
    calib = load_calib()
    left, right = read_frame_pair(SIDE_LONG, 150, calib)
    m = measure_frame(calib, left, right)
    C = pixel_rays(calib, m["centre"])[0] * m["dist"]
    p = np.radians(args.pitch)
    up = np.array([0.0, -np.cos(p), np.sin(p)])       # camera frame: y down, z forward
    vis = draw_grid(left, calib, C, m["R"], up, sense, w)

    # drawn at its printed size (full text width, 8 pt text)
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7,
                         "axes.edgecolor": "#666666", "xtick.color": "#666666",
                         "ytick.color": "#666666"})
    cm = 1 / 2.54
    W, H = 11.9, 4.2                            # printed at 0.75 of the text width
    fig = plt.figure(figsize=(W * cm, H * cm))
    ph = 3.6 / H
    ax = fig.add_axes([0.004, 0.03, 3.6 / W, ph])
    c = m["centre"]
    half = 1.15 * np.ptp(m["pts"][:, 0]) / 2
    y0, y1 = int(max(0, c[1] - half)), int(min(vis.shape[0], c[1] + half))
    x0, x1 = int(max(0, c[0] - half)), int(min(vis.shape[1], c[0] + half))
    ax.imshow(cv2.cvtColor(vis[y0:y1, x0:x1], cv2.COLOR_BGR2RGB))
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_edgecolor("#666666")
    ax.set_title("Surface velocity, side view", loc="left", pad=3)

    ax = fig.add_axes([4.75 / W, 0.22, (11.55 - 4.75) / W, 0.67])
    blue, orange, red = "#257de0", "#f47230", "#c0392b"
    ax.fill_between(lat, 100 * v * (1 - rel_err), 100 * v * (1 + rel_err), color=blue, alpha=0.2, lw=0)
    ax.plot(lat, 100 * v, lw=1.4, color=blue)
    ax.text(0, 100 * surface_speed(0, R, T) - 1.0, f"mean spin, {T:g} s",
            color="#191919", ha="center", va="top", fontsize=7)
    if T_fast:
        v_fast = surface_speed(lat, R, T_fast)
        ax.plot(lat, 100 * v_fast, color=orange, lw=1.2)
        ax.plot(lat, 100 * (v_fast + swing), "--", color=red, lw=1.2)
        ax.text(0, 100 * surface_speed(0, R, T_fast) + 0.4, f"fastest spin seen, {T_fast:.0f} s",
                ha="center", va="bottom", fontsize=7)
        ax.text(0, 100 * (surface_speed(0, R, T_fast) + swing) + 0.4, "worst case, fastest spin + swing",
                ha="center", va="bottom", fontsize=7)
    else:
        ax.plot(lat, 100 * (v + swing), "--", color=red, lw=1.2)
    ax.set_xticks(range(-90, 91, 30))
    ax.set_xlim(-90, 90)
    ax.set_ylim(0, 16.5)
    ax.set_xlabel("latitude (deg)", labelpad=1)
    ax.set_ylabel("speed (cm/s)")
    ax.set_title(f"Surface speed for R = {R:.2f} m", loc="left", pad=3)
    ax.grid(alpha=0.25, lw=0.5)
    if T_src.startswith("PRELIMINARY"):
        ax.text(0.5, 0.96, "T is preliminary - replace with the Task 3 result (--period)",
                transform=ax.transAxes, ha="center", color=red, fontsize=7)
    fig.savefig(HERE / "figures" / "velocity_4b.png", dpi=300)
    print("\nsaved figures/velocity_4b.png and results/velocity_4b.json")
