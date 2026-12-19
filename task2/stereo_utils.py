"""Helpers for our own stereo recordings in ../Dataset (used by task2 and task4).

Dataset layout:
    Dataset/stereo_calibration.npz          OpenCV stereo calibration (ChArUco board, units: mm)
    Dataset/recordings/<name>/left.mp4      left camera
    Dataset/recordings/<name>/right.mp4     right camera
    Dataset/recordings/<name>/timestamps.csv  one row per frame pair: frame, time_s, ...

IMPORTANT: always take time from timestamps.csv. The fps stored in the .mp4 header is the
rate measured at the start of recording (32-41 fps) and is wrong; the real rate is ~29-30 fps,
and some recordings dropped frames.
"""
import csv
from pathlib import Path

import cv2
import numpy as np

DATA = Path(__file__).resolve().parent.parent / "Dataset"
REC = DATA / "recordings"

# Side view from the 6th floor (camera roughly level with the AO) and bottom view from the
# ground floor (camera looking up). The 10-minute recordings are the ones for 2b.
SIDE_LONG = "Floor6_20261207_170506"
BOTTOM_LONG = "FloorG_20261207_173418"
BOTTOM_CUT = "FloorG_20261207_175612"   # AO partly outside the image (failure case for 2a)


def load_calib():
    """Rectification maps and the rectified camera parameters (metres)."""
    c = np.load(DATA / "stereo_calibration.npz")
    size = tuple(int(v) for v in c["image_size"])
    maps_l = cv2.initUndistortRectifyMap(c["K1"], c["D1"], c["R1"], c["P1"], size, cv2.CV_16SC2)
    maps_r = cv2.initUndistortRectifyMap(c["K2"], c["D2"], c["R2"], c["P2"], size, cv2.CV_16SC2)
    f = float(c["P1"][0, 0])
    return {
        "maps_l": maps_l, "maps_r": maps_r,
        "f": f,                                    # focal length of the rectified images (px)
        "cx": float(c["P1"][0, 2]), "cy": float(c["P1"][1, 2]),
        "B": -float(c["P2"][0, 3]) / f / 1000.0,   # baseline (m); calibration is in mm
        "K": c["P1"][:, :3].copy(),                # intrinsics of the rectified left image
        "size": size,
    }


def rectify(calib, left, right):
    l = cv2.remap(left, *calib["maps_l"], cv2.INTER_LINEAR)
    r = cv2.remap(right, *calib["maps_r"], cv2.INTER_LINEAR)
    return l, r


def read_timestamps(rec):
    """time_s of every frame pair (seconds from the start of the recording)."""
    with open(REC / rec / "timestamps.csv") as fh:
        return np.array([float(row["time_s"]) for row in csv.DictReader(fh)])


def read_frame_pair(rec, idx, calib=None):
    """One rectified (left, right) pair; calib=None returns the raw frames."""
    out = []
    for side in ("left", "right"):
        cap = cv2.VideoCapture(str(REC / rec / f"{side}.mp4"))
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, img = cap.read()
        cap.release()
        if not ok:
            raise IndexError(f"{rec}: cannot read frame {idx}")
        out.append(img)
    return rectify(calib, *out) if calib is not None else tuple(out)


def iter_frame_pairs(rec, step=1, calib=None, start=0, stop=None):
    """Yield (idx, time_s, left, right) for every step-th frame, read sequentially (fast)."""
    times = read_timestamps(rec)
    stop = len(times) if stop is None else min(stop, len(times))
    caps = [cv2.VideoCapture(str(REC / rec / f"{s}.mp4")) for s in ("left", "right")]
    for cap in caps:
        cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    try:
        for idx in range(start, stop):
            if (idx - start) % step:
                for cap in caps:
                    cap.grab()             # skip without decoding into an array
                continue
            ok_l, l = caps[0].read()
            ok_r, r = caps[1].read()
            if not (ok_l and ok_r):
                break
            if calib is not None:
                l, r = rectify(calib, l, r)
            yield idx, times[idx], l, r
    finally:
        for cap in caps:
            cap.release()


def triangulate(calib, xl, yl, xr):
    """3D point in the rectified left-camera frame (m): x right, y down, z forward."""
    d = xl - xr                                   # disparity (px); same cx in both rectified images
    z = calib["f"] * calib["B"] / d
    return np.array([(xl - calib["cx"]) * z / calib["f"], (yl - calib["cy"]) * z / calib["f"], z])


def pixel_rays(calib, px):
    """Unit viewing rays (N x 3) of rectified left-image pixels (N x 2)."""
    px = np.atleast_2d(px)
    d = (np.linalg.inv(calib["K"]) @ np.c_[px, np.ones(len(px))].T).T
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def ray_sphere(rays, C, R):
    """First intersection of camera rays with the sphere (centre C, radius R); ok = ray hits it."""
    b = rays @ C
    disc = b * b - (C @ C - R * R)
    ok = disc > 0
    return rays * (b - np.sqrt(np.clip(disc, 0, None)))[:, None], ok
