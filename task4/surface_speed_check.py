"""Independent check of 4b: surface speed measured directly by tracking surface features.

30-min side-view video (one camera, roughly level with the AO's centre). Every 30 s:
  1. segment the AO in two frames ~2 s apart and fit the circle (task2 helpers),
  2. track ~300 surface features near the middle of the disc (Shi-Tomasi corners + pyramidal
     Lucas-Kanade, forward-backward checked) and take the median sideways motion,
  3. subtract the motion of the disc centre (the swing), leaving the spin,
  4. angular speed  w = (image speed) / (disc radius in px) / k.
     k corrects for perspective: the middle of the disc is the point NEAREST the camera
     (distance Z - R instead of Z), so it appears to move faster by
         k = sqrt((Z + R) / (Z - R)) = sqrt((1 + s) / (1 - s)),   s = sin(angular radius) = R / Z,
     with the angular radius from the disc size: tan(rho) = r_px / f.
No stereo scale is needed: w comes out in rad/s, and v = w * R with R from 4a.

Compare with rotation_period.py, which measures T in a different way (when the AO looks the same
again). Run from inside task4/:  python surface_speed_check.py  -> results/surface_speed_check.json
"""
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "task2"))
from centroid_2a import centre_circle          # noqa: E402
from segment_orange import segment_orange      # noqa: E402
from stereo_utils import DATA, load_calib      # noqa: E402

VIDEO = DATA / "Task3_video"
RESULTS = HERE / "results"
EVERY_S = 30          # one sample every 30 s
GAP = 60              # frames between the two images of a sample (~2 s at 30 fps)
INNER = 0.3           # features within 0.3 r of the disc centre


def sample(ga, gb, ma, mb, f):
    (c1, r1), (c2, r2) = centre_circle(ma), centre_circle(mb)
    c1, c2, r = np.array(c1), np.array(c2), (r1 + r2) / 2
    m = np.zeros_like(ga)
    cv2.circle(m, tuple(int(v) for v in c1), int(INNER * r), 255, -1)
    p0 = cv2.goodFeaturesToTrack(ga, 300, 0.01, 5, mask=m)
    if p0 is None or len(p0) < 20:
        return None
    lk = dict(winSize=(21, 21), maxLevel=3)
    p1, st, _ = cv2.calcOpticalFlowPyrLK(ga, gb, p0, None, **lk)
    pb, st2, _ = cv2.calcOpticalFlowPyrLK(gb, ga, p1, None, **lk)
    ok = (st[:, 0] == 1) & (st2[:, 0] == 1) & (np.linalg.norm(pb - p0, axis=2)[:, 0] < 0.5)
    if ok.sum() < 20:
        return None
    d = np.median((p1 - p0)[ok, 0], axis=0) - (c2 - c1)        # spin only (swing removed)
    s = np.sin(np.arctan(r / f))
    k = np.sqrt((1 + s) / (1 - s))
    return d / r / k, int(ok.sum()), k                          # rad per frame gap, x and y


def main():
    f = load_calib()["f"]
    ts = np.array([float(r["t_s"]) for r in csv.DictReader(open(VIDEO / "timestamps.csv"))])
    cap = cv2.VideoCapture(str(VIDEO / "video.mp4"))

    def frame(i):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, im = cap.read()
        return im

    rows = []
    for t0 in np.arange(5, ts[-1] - 10, EVERY_S):
        i = int(np.searchsorted(ts, t0))
        j = i + GAP
        a, b = frame(i), frame(j)
        out = sample(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.cvtColor(b, cv2.COLOR_BGR2GRAY),
                     segment_orange(a), segment_orange(b), f)
        if out is not None:
            (wx, wy), n, k = out
            dt = ts[j] - ts[i]
            rows.append((t0, wx / dt, wy / dt, n, k))
    rows = np.array(rows)
    w = rows[:, 1]                                              # + = surface moves right

    R = json.load(open(RESULTS / "diameter_4a.json"))["radius_m"]
    T_own = json.load(open(RESULTS / "rotation_period.json"))["period_s"]
    res = {
        "samples": len(rows),
        "features_per_sample_median": float(np.median(rows[:, 3])),
        "perspective_factor": float(rows[:, 4].mean()),
        "fraction_moving_right": float(np.mean(w > 0)),
        "omega_mean_rad_s": float(w.mean()),
        "omega_percentiles_10_50_90_rad_s": [float(v) for v in np.percentile(w, [10, 50, 90])],
        "period_from_mean_omega_s": float(2 * np.pi / w.mean()),
        "vertical_motion_median_cm_s": float(np.median(rows[:, 2]) * R * 100),
        "R_m": R,
        "v_equator_mean_cm_s": float(w.mean() * R * 100),
        "v_equator_10_90_cm_s": [float(v * R * 100) for v in np.percentile(w, [10, 90])],
        "period_rotation_period_py_s": T_own,
        "v_equator_formula_cm_s": float(2 * np.pi / T_own * R * 100),
    }
    print(f"{res['samples']} samples, ~{res['features_per_sample_median']:.0f} features each, "
          f"perspective factor {res['perspective_factor']:.3f}")
    print(f"moving right (counter-clockwise from above): {res['fraction_moving_right']:.0%} of samples")
    print(f"one turn in {res['period_from_mean_omega_s']:.0f} s "
          f"(rotation_period.py: {T_own:.0f} s)")
    print(f"equator speed: {res['v_equator_mean_cm_s']:.2f} cm/s "
          f"(10-90 %: {res['v_equator_10_90_cm_s'][0]:.1f}-{res['v_equator_10_90_cm_s'][1]:.1f}); "
          f"formula: {res['v_equator_formula_cm_s']:.2f} cm/s")
    json.dump(res, open(RESULTS / "surface_speed_check.json", "w"), indent=2)
    print("saved results/surface_speed_check.json")


if __name__ == "__main__":
    main()
