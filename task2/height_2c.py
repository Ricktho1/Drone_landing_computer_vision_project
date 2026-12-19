"""2c - Height of the AO's lowest point above the ground.

Bottom-view stereo recording (camera on the ground floor, looking up at the AO).

Method
  1. Stereo gives the AO centre C (left-camera frame) and its radius R:
       |C| from the disparity of the circle centres; R = |C| * sin(angular radius),
       angular radius = atan(r_px / f). Median over the whole recording (the AO swings by ~14 cm).
  2. The vertical direction ("up") in the camera frame. The brief states that the AO spins about
     its VERTICAL axis, so the rotation axis of the AO is the up direction:
       - track ~700 surface features (Shi-Tomasi corners + pyramidal Lucas-Kanade, forward-backward
         checked) over a few seconds,
       - back-project them onto the sphere (ray-sphere intersection), using the precise 2D centre of
         each frame so that the swing is followed,
       - fit the rotation about the sphere centre (Kabsch / SVD) -> rotation axis = up.
     Repeated in many windows over the 10 minutes; the spread gives the uncertainty.
     (The axis must be forced through the centre: allowing a free translation makes a tilted axis
     indistinguishable from an untilted one for the small visible cap, and the result jumped
     between 2 and 52 degrees.)
  3. Lowest point of the AO = C - R * up, so its height above the camera is  h = up . C - R.
     Height above the floor = h + height of the camera above the floor (measure it: --cam-height).

The same fit also gives the rotation rate of the AO (bonus for Task 3).

Why this method: it only needs the main sensor (the stereo Arducams), no building dimensions or
inclinometer, and it does not need the lowest point itself to be visible in the image. The height
is insensitive to the exact axis: a 5 degree error in "up" changes h by only ~0.1 m here.
The main error is the stereo SCALE (baseline from the ChArUco square size): it scales h directly,
so it must be checked against a second sensor (laser distance meter), see --laser.

Usage (from inside task2/):
  python height_2c.py --cam-height 0.10            # camera lens 10 cm above the floor
  python height_2c.py --cam-height 0.10 --laser 21.3   # compare with a laser measurement (m)
Outputs: results/height_2c.json, figures/height_2c.png
"""
import argparse
import json
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from centroid_2a import centre_circle
from segment_orange import segment_orange, overlay
from stereo_utils import (BOTTOM_LONG, load_calib, iter_frame_pairs, read_frame_pair,
                          read_timestamps, triangulate, pixel_rays, ray_sphere)

RESULTS = Path("results")
LK = dict(winSize=(31, 31), maxLevel=5)


def sphere_size(rec, calib, step=60):
    """Median distance to the AO centre |C| (m) and radius R (m) over the recording."""
    dist, rad = [], []
    for _, _, left, right in iter_frame_pairs(rec, step=step, calib=calib):
        (u, v), r = centre_circle(segment_orange(left))
        (ur, _), _ = centre_circle(segment_orange(right))
        C = triangulate(calib, u, v, ur)
        dist.append(np.linalg.norm(C))
        rad.append(np.linalg.norm(C) * np.sin(np.arctan(r / calib["f"])))
    return float(np.median(dist)), float(np.median(rad)), np.array(dist), np.array(rad)


def frame_sphere(rec, idx, calib, dist):
    """Left image, AO mask and the AO centre C at the median distance along the 2D centre's ray."""
    left, _ = read_frame_pair(rec, idx, calib)
    mask = segment_orange(left)
    (u, v), _ = centre_circle(mask)
    return left, mask, pixel_rays(calib, [u, v])[0] * dist


def track(img0, mask0, img1):
    g0, g1 = (cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in (img0, img1))
    inner = cv2.erode(mask0, np.ones((41, 41), np.uint8))          # keep away from the rim
    p0 = cv2.goodFeaturesToTrack(g0, 2000, 0.01, 7, mask=inner)
    p1, st, _ = cv2.calcOpticalFlowPyrLK(g0, g1, p0, None, **LK)
    pb, st2, _ = cv2.calcOpticalFlowPyrLK(g1, g0, p1, None, **LK)
    ok = (st[:, 0] == 1) & (st2[:, 0] == 1) & (np.linalg.norm(pb - p0, axis=2)[:, 0] < 0.5)
    return p0[ok, 0], p1[ok, 0]


def rotation_about_centre(A, B):
    """Rotation Rm with B ~ Rm A (both relative to the sphere centre): Kabsch without translation."""
    U, _, Vt = np.linalg.svd(A.T @ B)
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    Rm = Vt.T @ D @ U.T
    w, _ = cv2.Rodrigues(Rm)
    return Rm, w[:, 0]


def estimate_axis(rec, calib, dist, R, i0, gap):
    img0, m0, C0 = frame_sphere(rec, i0, calib, dist)
    img1, _, C1 = frame_sphere(rec, i0 + gap, calib, dist)
    a, b = track(img0, m0, img1)
    P, ok0 = ray_sphere(pixel_rays(calib, a), C0, R)
    Q, ok1 = ray_sphere(pixel_rays(calib, b), C1, R)
    ok = ok0 & ok1
    A, B = P[ok] - C0, Q[ok] - C1
    Rm, w = rotation_about_centre(A, B)
    angle = np.linalg.norm(w)
    axis = w / angle
    if axis @ C0 < 0:                       # "up" must point from the camera towards the AO side
        axis = -axis
    sense = float(np.sign(w @ axis))        # +1: counter-clockwise seen from above (right-hand rule)
    resid = np.linalg.norm(B - A @ Rm.T, axis=1)
    return dict(axis=axis, angle=angle, sense=sense, n=int(ok.sum()), resid_cm=100 * float(np.median(resid)),
                C=C0, pts=(a[ok], b[ok]))


def mean_axis(axes):
    """Mean direction and the angular spread (degrees) of unit vectors."""
    m = np.mean(axes, axis=0)
    m /= np.linalg.norm(m)
    ang = np.degrees(np.arccos(np.clip(axes @ m, -1, 1)))
    return m, ang


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rec", default=BOTTOM_LONG)
    ap.add_argument("--cam-height", type=float, default=None,
                    help="height of the camera lens above the floor (m), measured on site")
    ap.add_argument("--laser", type=float, default=None,
                    help="secondary-sensor height of the lowest point above the floor (m)")
    ap.add_argument("--gap", type=float, default=4.0, help="seconds between the two tracked frames")
    ap.add_argument("--windows", type=int, default=20, help="number of windows over the recording")
    args = ap.parse_args()

    calib = load_calib()
    times = read_timestamps(args.rec)
    print(f"{args.rec}: stereo size of the AO ...")
    dist, R, dists, rads = sphere_size(args.rec, calib)
    print(f"   distance to centre |C| = {dist:.2f} m (std {dists.std():.2f}),  R = {R:.3f} m "
          f"(std {rads.std():.3f}),  diameter = {2 * R:.2f} m")

    gap = int(round(args.gap / np.median(np.diff(times))))
    starts = np.linspace(0, len(times) - gap - 1, args.windows).astype(int)
    fits, heights, periods = [], [], []
    for i0 in starts:
        fit = estimate_axis(args.rec, calib, dist, R, i0, gap)
        dt = times[i0 + gap] - times[i0]
        h = fit["axis"] @ fit["C"] - R
        tilt = np.degrees(np.arccos(fit["axis"][2]))
        fits.append(fit); heights.append(h); periods.append(2 * np.pi / fit["angle"] * dt)
        print(f"   t={times[i0]:6.1f}s  tracks={fit['n']:3d}  residual={fit['resid_cm']:.1f} cm  "
              f"axis tilt from optical axis={tilt:4.1f} deg  h(lowest, above camera)={h:.2f} m  "
              f"rotation period={periods[-1]:.0f} s")

    up, spread = mean_axis(np.array([f["axis"] for f in fits]))
    heights = np.array(heights)
    C_med = pixel_rays(calib, [np.median([f["C"] @ calib["K"][0] / f["C"][2] for f in fits]),
                               np.median([f["C"] @ calib["K"][1] / f["C"][2] for f in fits])])[0] * dist
    h_cam = float(up @ C_med - R)

    # Uncertainty: spread over the windows + stereo scale (0.1 px disparity at the measured disparity)
    disparity = calib["f"] * calib["B"] / C_med[2]
    scale_err = 0.1 / disparity
    out = {
        "recording": args.rec,
        "distance_to_centre_m": dist, "radius_m": R, "diameter_m": 2 * R,
        "up_in_camera_frame": up.tolist(),
        "camera_tilt_from_vertical_deg": float(np.degrees(np.arccos(up[2]))),
        "axis_spread_rms_deg": float(np.sqrt(np.mean(spread ** 2))),   # per-window axis vs mean axis
        "height_lowest_point_above_camera_m": h_cam,
        "height_std_over_windows_m": float(np.std(heights)),
        "height_err_from_0.1px_disparity_m": float(h_cam * scale_err),
        "rotation_period_median_s": float(np.median(periods)),
        "rotation_sense": ("counter-clockwise" if np.mean([f["sense"] for f in fits]) > 0
                           else "clockwise") + " seen from above",
        "rotation_sense_agreement": float(abs(np.mean([f["sense"] for f in fits]))),
        "rotation_period_iqr_s": [float(np.percentile(periods, 25)), float(np.percentile(periods, 75))],
    }
    if args.cam_height is not None:
        out["camera_height_above_floor_m"] = args.cam_height
        out["height_lowest_point_above_floor_m"] = h_cam + args.cam_height
    if args.laser is not None and args.cam_height is not None:
        diff = out["height_lowest_point_above_floor_m"] - args.laser
        out["laser_height_m"] = args.laser
        out["difference_to_laser_m"] = diff
        out["implied_stereo_scale_factor"] = args.laser / out["height_lowest_point_above_floor_m"]
    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "height_2c.json", "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))
    if args.cam_height is None:
        print("\nNOTE: pass --cam-height <m> (camera lens above the floor) to get the height above the floor.")

    # ---- figure: tracked motion + lowest point in the image, and the per-window heights -------
    fit = fits[len(fits) // 2]
    img, mask = frame_sphere(args.rec, int(starts[len(fits) // 2]), calib, dist)[:2]
    vis = overlay(img, mask, (0, 165, 255))
    a, b = fit["pts"]
    for p, q in zip(a[::6], b[::6]):
        tip = p + 3 * (q - p)                                   # flow magnified 3x
        cv2.arrowedLine(vis, tuple(map(int, p)), tuple(map(int, tip)), (255, 255, 255), 1, tipLength=0.3)
    low = calib["K"] @ (fit["C"] - R * up)                       # lowest point of the AO
    low = low[:2] / low[2]
    cen = calib["K"] @ fit["C"]
    cen = cen[:2] / cen[2]
    cv2.drawMarker(vis, tuple(map(int, cen)), (0, 0, 255), cv2.MARKER_CROSS, 40, 3)
    cv2.drawMarker(vis, tuple(map(int, low)), (0, 255, 0), cv2.MARKER_TILTED_CROSS, 40, 4)

    fig, axs = plt.subplots(1, 2, figsize=(14, 5), gridspec_kw={"width_ratios": [1.4, 1]})
    axs[0].imshow(cv2.cvtColor(vis, cv2.COLOR_BGR2RGB))
    axs[0].set_title(f"Surface motion over {args.gap:.0f} s (x3); red = centre, "
                     f"green = lowest point (rotation axis)")
    axs[0].axis("off")
    # An error in a single window's axis tilts it away from vertical, which can only LOWER h
    # (h ~ |C| cos(error) - R), so the per-window values scatter below the result obtained with
    # the averaged axis, in which those errors cancel.
    axs[1].plot(times[starts], heights, "o-", label="per window (own axis; axis errors lower h)")
    axs[1].axhline(h_cam, color="k", ls="--", label=f"result with mean axis: {h_cam:.2f} m")
    axs[1].fill_between(times[starts], h_cam - np.std(heights), h_cam + np.std(heights),
                        color="k", alpha=0.1, label="+/- 1 std")
    axs[1].set(xlabel="time (s)", ylabel="lowest point above camera (m)",
               title="Height of the AO's lowest point above the camera")
    axs[1].legend(); axs[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig("figures/height_2c.png", dpi=130)
    print("saved figures/height_2c.png")
