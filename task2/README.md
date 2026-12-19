# Task 2 — Centre point and height of the AO

All scripts use our own stereo recordings in `../Dataset/` (two Arducams, baseline 1.41 m,
calibrated with a ChArUco board). In these recordings the AO is a glowing orange **Sun** model.

**Data.** The stereo recordings (7th Dec, 3.5 GB) are too large for GitHub. They are in the team's
shared folder. Put them in `Dataset/recordings/` before running the scripts. The 30-minute video
(8th Dec) is already in this repository, as `video.mp4.part00` and `video.mp4.part01` in the top
folder. Join the two parts into `video.mp4` and put it in `Dataset/Task3_video/`, together with
`timestamps.csv` from the top folder.

| File | What it does |
|---|---|
| `stereo_utils.py` | Loads the calibration, rectifies frame pairs, reads `timestamps.csv`, triangulates |
| `segment_orange.py` | Segments the Sun (HSV threshold). The task1 method fails here because it looks for ocean blue |
| `centroid_2a.py` | **2a** — centre by image moments, ellipse fit and robust circle fit |
| `trajectory_2b.py` | **2b** — centre over 10 min (stereo recordings), in pixels and metres, with camera-motion compensation |
| `trajectory_2b_mono.py` | **2b** — the same with ONE camera on the 30-min Task 3 video; cm from the known 9 m size |
| `camera_bump_2b.py` | **2b failure case** — figure of the camera being nudged at t = 288 s and how it is corrected |
| `height_2c.py` | **2c** — height of the lowest point, using stereo and the AO's rotation axis as "up" |
| `lidar_2c.py` | **2c check** — the same height from the secondary sensor (LiDAR point clouds, 9 Dec) |

Run everything from inside `task2/` with the `comp0241` conda environment:

```bash
cd task2
python segment_orange.py
python centroid_2a.py
python trajectory_2b.py          # ~1.5 min; caches results/trajectory_*.csv (delete to recompute)
python trajectory_2b_mono.py     # ~5 min; 30-min video in ../Dataset/Task3_video/
python camera_bump_2b.py         # seconds; run after trajectory_2b.py
python height_2c.py --cam-height <camera lens height above the floor, m> [--laser <m>]
python lidar_2c.py [--lidar-height <m>] [--cam-height <m>]   # ~1 min; after height_2c.py
```

**Use `timestamps.csv` for time, never the fps in the .mp4 files.** The files claim 32–41 fps,
but the real rate is about 29–30 fps, and some frames were dropped.

## Results so far

**2a.** When the whole AO is visible, all three centre estimates agree to within 0.1 px. When the
AO is cut off by the image edge (`FloorG_..._175612`), the moment centroid and the ellipse centre
move about 90 px into the visible part. A circle fitted only to the real outline (border points
removed) still finds the centre outside the image, with a radius that stays at 173–175 px in every
frame. An ellipse fitted to the same partial outline is badly constrained: its centre ended up
110–280 px off.

**2b.** The AO swings with a period of **24.0 s**, the same in both views.

| View | Swing | Detection noise |
|---|---|---|
| Bottom view (looking up) | Looping elliptical orbits, peak-to-peak about 28 cm along both horizontal axes | about 1 mm |
| Side view | ±11 cm sideways, but only about ±1.2 cm vertically, as expected for a pendulum | about 1 mm |

- **30-minute video, one camera** (`swing_2b_Floor6_20261208_184439.png`, filmed the next day):
  the same **24.0 s** period, ±12 cm sideways and ±1 cm vertically, and a perfectly still camera.
  The sideways swing grows and shrinks over the 30 minutes. That is expected if the AO moves in
  slowly turning ovals (as seen from below), because from the side only one direction is visible.
  Scale: 9 m ÷ 460 px = 1.96 cm per pixel.
- **The side-view camera was knocked at t = 288 s.** The whole background shifted by 10 px, which
  at first looked like a jump of the AO. Tracking background features fixes this.
- A simple pendulum with a 24 s period would need a 143 m cable, so the swing is not a simple
  pendulum. One possible reason: inside an inflatable, the large mass of air adds inertia but
  almost no weight. This is a hypothesis we have not checked.

**2c.** The lowest point is **21.21 m above the camera** (±0.17 m over 20 windows, ±0.04 m from
stereo noise). The camera was pointing almost straight up (0.7° from vertical). Add the camera's
height above the floor, using `--cam-height`. This agrees with the known hanging height of about
21 m. The same set-up also measures the diameter as 9.24 m, against a known size of about 9 m
(see `../task4/README.md`).

**2c check with the LiDAR (secondary sensor).** Five LiDAR captures from the ground floor
(9 Dec, `Dataset/Lidar_captures_of_Helios_form_the_ground_floor/`). In each one a sphere is
fitted to the AO (2 cm rms), "up" is found from the building (walls vertical, floor slabs
horizontal), and the lowest point is measured directly from the points under the AO.
Result: **21.15 m above the LiDAR**, spread only 2 mm over the 5 captures. The cameras give
21.21 ± 0.17 m, so the two sensors **agree within 6 cm** (0.3%), well inside the camera
uncertainty. Centre distance: LiDAR 25.84 m, cameras 25.86 m. LiDAR diameter: 9.41 m.
Both numbers are above each sensor; add each sensor's height above the floor
(`--lidar-height`, `--cam-height`). Figure: `figures/lidar_2c.png`.

The same fit gives a rotation period of about 459 s (interquartile range 402–531 s),
counter-clockwise seen from above. This is preliminary, for Task 3.

## Open issues

1. ~~Secondary sensor for 2c~~ — done with the LiDAR (`lidar_2c.py`).
2. Both sensors were placed directly on the floor, pointing up. LiDAR: 97 × 64 × 62.7 mm, standing on
   its back, so its window is 9.7 cm above the floor (`--lidar-height 0.097`). Camera lens 4 cm above the floor (`--cam-height 0.04`). **Height of the lowest point above the
   ground: LiDAR 21.25 m, cameras 21.25 ± 0.17 m (within 3 mm of each other).**
3. The side-view stereo scale reads about 5% small (task4), so the side-view swing amplitudes in cm
   are probably about 5% too small too. The bottom-view values, and every period, are not affected.

## Acknowledgement of LLM use
The code and this README were drafted with Claude (Anthropic) as a coding assistant. The results
were checked by the group.
