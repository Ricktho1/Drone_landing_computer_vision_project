"""2b with ONE camera - the 30-minute side-view video (also used for Task 3).

Same method as trajectory_2b.py (segment the Sun, robust circle centre, camera-motion compensation
from background features), but without stereo. Pixels are converted to centimetres with the known
size of the AO instead of the stereo distance:

    metres per pixel = known diameter (9 m) / measured diameter in pixels (median over the video)

This is valid because the swing (~10 cm) is tiny compared with the distance (~17 m), so the scale
is the same in every frame. The brief only asks for a static camera, so one camera is enough for 2b.

Video: Dataset/Task3_video/ (6th floor, 8 Dec 2026, 18:44, 30 min). Its recorder repeated ~3,700
frames to keep a constant 30 fps; those are marked in timestamps.csv (repeat = 1) and skipped, and
time is taken from the t_s column (camera time).
No calibration file came with this camera; lens distortion is small (the centre moves only a few
pixels near the image centre), so the frames are used undistorted.

Run from inside task2/:  python trajectory_2b_mono.py      (~5 min; cached in results/)
Outputs: results/trajectory_mono_<name>.csv/.json, figures/swing_2b_<name>.png
"""
import argparse
import csv
import json
import time
from pathlib import Path

import cv2
import numpy as np

from centroid_2a import centre_circle
from segment_orange import segment_orange
from trajectory_2b import CameraMotion, dominant_period, noise_std, compensate, plot_simple

VIDEO_DIR = Path(__file__).resolve().parent.parent / "Dataset" / "Task3_video"
NAME = "Floor6_20261208_184439"          # 6th-floor view, started 18:44:39 on 8 Dec 2026
KNOWN_DIAMETER_M = 9.0                   # published size of the Sun model
RESULTS = Path("results")


def read_times(folder):
    """Camera time of every video frame, and which frames are repeats of the previous one."""
    t, rep = [], []
    with open(folder / "timestamps.csv") as fh:
        for row in csv.DictReader(fh):
            t.append(float(row["t_s"]))
            rep.append(int(row["repeat"]))
    return np.array(t), np.array(rep, bool)


def measure(folder, step):
    times, repeated = read_times(folder)
    cap = cv2.VideoCapture(str(folder / "video.mp4"))
    rows, cam, n_real, t0 = [], None, 0, time.time()
    for idx in range(len(times)):
        take = not repeated[idx] and n_real % step == 0
        if not repeated[idx]:
            n_real += 1
        if not take:
            cap.grab()
            continue
        ok, img = cap.read()
        if not ok:
            break
        mask = segment_orange(img)
        (u, v), r = centre_circle(mask)
        if u is None:
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        if cam is None:
            cam = CameraMotion(gray, mask)
        u_ref, v_ref, cdx, cdy = cam.to_reference(gray, u, v)
        # same 13 columns as trajectory_2b.py; the stereo columns are empty here
        rows.append([idx, times[idx], u, v, r, np.nan, np.nan, np.nan, np.nan, u_ref, v_ref, cdx, cdy])
        if len(rows) % 2000 == 0:
            print(f"   frame {idx}/{len(times)}  ({(time.time() - t0) / len(rows) * 1000:.0f} ms per frame)")
    cap.release()
    return np.array(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", type=int, default=3, help="use every N-th real frame (3 -> 10 Hz)")
    args = ap.parse_args()

    RESULTS.mkdir(exist_ok=True)
    cache = RESULTS / f"trajectory_mono_{NAME}.csv"
    if cache.exists():
        print(f"using cached {cache} (delete it to recompute)")
        d = np.loadtxt(cache, delimiter=",", skiprows=1)
    else:
        print(f"measuring {VIDEO_DIR / 'video.mp4'} ...")
        d = measure(VIDEO_DIR, args.step)
        np.savetxt(cache, d, delimiter=",", fmt="%.4f",
                   header="frame,t,u,v,r,u_right,v_right,r_right,Z,u_ref,v_ref,cam_dx,cam_dy", comments="")

    t = d[:, 1]
    u, v = compensate(d)
    k = KNOWN_DIAMETER_M / (2 * np.median(d[:, 4]))          # metres per pixel
    summary = {"recording": NAME, "frames_used": int(len(t)), "duration_s": float(t[-1] - t[0]),
               "scale_from": f"known diameter {KNOWN_DIAMETER_M} m / median diameter "
                             f"{2 * np.median(d[:, 4]):.1f} px",
               "metres_per_pixel": float(k), "axes": {},
               "camera_shift_px": {"max_abs_dx": float(np.nanmax(np.abs(d[:, 2] - u))),
                                   "max_abs_dy": float(np.nanmax(np.abs(d[:, 3] - v)))}}
    for name, x in (("X (image x)", u * k), ("Y (image y)", v * k)):
        x = x - x.mean()
        period, _, _ = dominant_period(t, x)
        summary["axes"][name] = {
            "std_cm": 100 * float(np.std(x)),
            "peak_to_peak_cm": 100 * float(np.percentile(x, 99.5) - np.percentile(x, 0.5)),
            "noise_cm": 100 * float(noise_std(x)),
            "dominant_period_s": float(period)}
    with open(RESULTS / f"trajectory_mono_{NAME}.json", "w") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))
    plot_simple(NAME, d, summary)
