# Task 3 — Rotation cycle of the AO

This folder estimates how long the AO takes to turn once about its vertical axis. It covers
**3a** (method), **3b** (manual timestamps), **3c** (automatic, offline), **3d** (faster than the
frame rate), **3e** (real time: an angular velocity for every frame, using no future frames) and
**3f** (two views).

As the brief allows, **3e was built first and reused for 3b–3d**. One causal pipeline
(`rotation_estimator.py`) produces every automatic per-frame number. A second, independent offline
method (`recurrence_period.py`) and manual timestamps check it.

## Summary of results

| | Earth AO, 27/11 (side view) | Sun AO, 03/12 | Sun AO, 08/12 (30-min take) |
|---|---|---|---|
| Manual, one turn (3b) | **357.7 s**, 356.6 s | **438.0 s**, 440.0 s | **393.6, 496.7, 467.1 s** (3 turns in a row) |
| Appearance recurrence, same turn (3c) | 357.8 s | 438.9 s | 393.9, 496.1, 468.5 s |
| Feature flow, same turn (3c, from the 3e pipeline) | 346.5 s (−3.1 %) | 429.3 s (−2.0 %) | 379.5, 482.5, 459.1 s (−3.6 to −1.7 %) |
| Processing time per frame (3d/3e) | 14.0 ms (frame interval 53.5 ms) | 12.8 ms (frame interval 31.5 ms) | 12.9 ms (frame interval 32.1 ms) |

- **The cycle time varies.** Within one 30-min recording, consecutive turns took 393.6 → 496.7 →
  467.1 s (manual), i.e. up to about 25 %. Between recordings it ranged from 357 s (Earth, 27/11) to 394–497 s
  (Sun, 03/12 and 08/12). The instantaneous spin rate varies much more, between about 0.35 and 1.3 deg/s
  within a single turn (figures below). The AO does not turn at a constant speed.
- **Appearance recurrence agrees with the manual marks to within 1.4 s on every manually measured
  turn.** It is the most accurate method, but it needs a full turn of video before it can answer.
- **The real-time feature-flow method** gives an angular velocity for every frame from 1 s after
  start-up. Over a full turn it is 1.7–3.6 % short on side views and 8–9 % short on the close bottom view
  (explained in 3c). It processes frames 2.5–5× faster than they arrive.
- **For Task 4 (Person B):** ω = 2π / T. With the latest data (Sun AO, 08/12, mean of the three
  manual turns, 452.5 s): **ω = 0.0139 rad/s = 0.796 deg/s**. Over 08/12 the turn varied from 393.6 to
  496.7 s, i.e. 0.0126–0.0160 rad/s. For the Earth AO (27/11): T ≈ 357–383 s, ω ≈ 0.0164–0.0176 rad/s.

---

## 1. Files and how to run

| File | What it does |
|---|---|
| `common.py` | Session list, video and timestamp reading, AO initialisation (Task 1 segmentation, imported read-only), circle tracker, image-to-sphere lifting, Kabsch rotation fit |
| `rotation_estimator.py` | **3e core**: `RotationEstimator.process(frame, t)` returns ω for the current frame. The CLI prints `FPS: x / Processing time: y` for every frame. Works on a file or a live camera |
| `analyse_session.py` | 3c/3d: runs the 3e estimator over a whole video, saves `results/rt_<session>_<side>.csv` and `summary_*.json` |
| `recurrence_period.py` | 3c, second method: period from appearance recurrence (self-similarity of the normalised AO image) |
| `manual_timestamps.py` | 3b: interactive annotator (keys to step through the video and mark a landmark) and zoomed contact sheets |
| `benchmark.py` | 3d/3e timing evidence, with visualisation off and on |
| `compare_views.py` | 3f: two cameras, four ways to synchronise them, comparison plots |
| `sensitivity.py` | How much the period depends on the camera intrinsics / projection model |
| `make_figures.py` | All figures and the `.md` tables in `results/` from the saved results |
| `results/` | Per-frame CSVs, summaries, manual marks, benchmark logs (`terminal_<session>.txt`: 3000 per-frame lines each) |
| `figures/` | Figures used below |

```bash
cd task3
python rotation_estimator.py --session sun30                 # 3d/3e: per-frame "FPS: x / Processing time: y"
python rotation_estimator.py --session side --show           # same with visualisation
python rotation_estimator.py --camera 0 --ao sun --show      # live camera (3e): only the current frame is used
python rotation_estimator.py --video any.mp4 --timestamps any_timestamps.csv --ao earth

python analyse_session.py --session side sun sun30           # 3c: whole videos (about 3-10 min each)
python recurrence_period.py --session side sun sun30          # 3c: second method
python manual_timestamps.py annotate --session sun30          # 3b: verify / redo the manual marks
python benchmark.py                                          # 3d: timing, visualisation off and on
python compare_views.py --pair sun                           # 3f: simultaneous stereo pair
python make_figures.py                                       # figures + tables
```

Notes on this machine:

- Anaconda's NumPy crashes on matrix products here (exit code 127). Every script sets
  `MKL_THREADING_LAYER=SEQUENTIAL` before importing NumPy, which fixes it without changing the environment.
- The data are not in git. Extract the zips into `../data/` (`recordings (1).zip`,
  `OneDrive_2026-12-04 1.zip`, `stereo_pairs-...zip`). The 30-min take (`video.mp4`, `timestamps.csv`,
  `recording.json`) stays in the repository root.

## 2. Data used

| Session | Folder | View | AO | Length | fps (measured) |
|---|---|---|---|---|---|
| `side` | `recordings/20261127_190136` | level with the AO | Earth | 601 s | 18.5 |
| `above` | `recordings/20261127_192908` | oblique, from an upper floor | Earth | 521 s | 22.7 |
| `bottom` | `recordings/20261127_194333` | from below, close, looking up | Earth | 721 s | 14.1 |
| `bottom2` | `recordings/20261127_200254` | from below, tilted | Earth | 667 s | 22.7 |
| `sun` | `Stereo Share/JV_20261203_203426` | level | Sun | 618 s | 31.2 |
| `sun30` | repository root `video.mp4` (08/12, "3b_30mins" take) | level | Sun | 1800 s | 31.3 |

- All 27/11 and 03/12 sessions are from **one stereo rig**: two Arducam OV9782 cameras, 15.6 cm apart,
  recorded by one program. Left and right therefore see the AO from almost the same viewpoint, at the same time.
- **The frame rate is not constant** (14–31 fps, with intervals between 8 and 285 ms). All times come
  from the per-frame `timestamps.csv`, never from the container's nominal fps. The 30-min take repeats
  some frames (`repeat = 1`, with the same capture time). These are skipped.
- **Intrinsics:** `stereo_pairs/stereo_calibration.npz` for the 27/11 rig (ChArUco, RMS 0.27 px) and
  `Stereo Share/stereo_calibration.npz` for the 03/12 rig (RMS 0.47 px). The 30-min take refers to its
  own `camera_calibration.npz`, which was not shared. It is the same camera model at the same
  resolution, so the 03/12 left-camera intrinsics are used. `sensitivity.py` shows this matters little
  (section 5.4).
- **No video shows two different viewpoints recorded at the same time.** See 3f for what was done instead.

---

## 3. Task 3a — Method

### 3.1 Pipeline (`rotation_estimator.py`, per frame, half resolution)

```
frame ─► grey 640x400 ─► (1) circle tracker ──► AO centre (cx, cy), radius r
                     └─► (2) KLT tracks ─────► feature positions inside the AO
 every 0.2 s:  (3) new keyframe: Shi-Tomasi corners inside 0.85 r, lifted to 3-D sphere points
 every frame:  (4) for the keyframe ~2 s old: lift its tracked points again, solve rotation R (Kabsch / SVD)
               (5) rotation vector -> project on the spin axis -> omega = angle / (t_now - t_key)
               (6) outputs: omega (this frame), 10 s causal median, period 2*pi/omega,
                   duration of the last full turn (integrated angle; causal)
```

1. **Initialisation (not timed, as the brief allows).** Task 1's `segment_combined` (colour + Hough +
   GrabCut) runs on 5 frames 0.5 s apart. The median circle gives the AO centre and radius. It works for
   both AOs with `ao="earth"` / `ao="sun"` (figure in 3.3).
2. **Circle tracker.** The AO swings, so its centre must be followed every frame. Along 180 rays the
   strongest radial gradient near the expected outline is located with sub-pixel accuracy. The centre is
   then fitted with the radius held fixed, with outliers rejected and a time constant of 0.5 s. Only the
   outline is used, never colours, so it works for any round AO.
3. **Features.** Shi-Tomasi corners inside 85 % of the radius (the limb is foreshortened and mixes with
   the background) are tracked with pyramidal Lucas-Kanade, using a forward-backward check (< 0.5 px).
4. **Lifting to the sphere.** With the camera intrinsics K, every pixel is a ray. The AO is a sphere seen
   under angular radius α, so its centre lies at distance 1/sin α along the ray through the disc centre.
   Each feature ray is intersected with the unit sphere (the visible, near intersection). Scale does not
   matter for angles.
5. **Rotation.** For a keyframe about 2 s old, the 3-D points at the keyframe and now are related by a
   pure rotation (both are centred on the sphere centre). R comes from the SVD (Kabsch). Points with
   residual > 3× the median are rejected and R is refitted.
6. **Spin axis and rate.** The spin axis is the dominant eigenvector of a decaying sum of rv·rvᵀ
   (rv = rotation vector, time constant 60 s). This is sign-free and weighted by rotation size, so small
   swing rotations about horizontal axes hardly move it. ω is the rotation vector's component along this
   axis divided by the time since the keyframe, keeping its sign (the AO always turns one way).
7. **Period.** `period_smooth` = 2π / (median ω of the last 10 s). `period_cycle` = time since the
   integrated angle was 360° smaller, i.e. **how long the last full turn took**. This is the brief's
   "time to return to the original position", computed causally.

**Why this approach.**

- It measures the actual 3-D rotation of the surface. It does not depend on where the axis appears in
  the image, so the same code works for side views (axis vertical in the image) and bottom views (axis
  tilted towards the camera).
- It does not depend on the AO's colours, only on texture and a round outline. It works unchanged on the
  Earth and the Sun AO (the brief warns the AO may be swapped).
- It produces a value for **every frame** from about 1 s after start-up, which a recurrence or "wait for
  the landmark" method cannot do.

### 3.2 Design decisions, each backed by a test on our data

| Decision | Evidence |
|---|---|
| Perspective lifting with K, not orthographic | Unit test (analytic sphere, 3.00° rotation): perspective recovers **3.03°**, orthographic **3.70°** (+23 %). On real data (`sensitivity.py`, Sun): orthographic gives 359 s per turn against 421 s (−15 %); manual is 438 s. Full side video: orthographic 283 s per turn, perspective 360 s, manual 357 s |
| Fixed radius in the circle tracker | With a free radius, the right camera's radius drifted from 203 to 180 px (Earth, side) while the left stayed at 210. Left and right periods differed by 8 % (360 vs 325 s) although they film the same moment. With a fixed radius they agree within 1 % (352.3 vs 349.0 s) |
| Sub-pixel edge fit + smoothing | The first grid-search tracker jittered by ±3–7 px. Since 3 px / 210 px ≈ 0.8°, that is as large as the true rotation in 1 s. Per-frame scatter of ω dropped from σ = 1.1 to 0.21 deg/s |
| Eigenvector spin axis instead of a running mean of axes | The running mean drifted to the optical axis (0.92 along z) in a side view. The eigenvector axis stays at (0.0, ±1.0, 0.0) for the whole video in both cameras (figure in 3.3) |
| 2 s keyframe window | At about 1 deg/s, a 1 s window moves central features only ~3.6 px, which is dominated by tracking noise. 2 s halves the relative noise and stays responsive |
| Times from `timestamps.csv` | Frame intervals vary from 8 to 285 ms (variable fps), so frame count × 1/fps would be wrong |
| Duplicated frames skipped | The 30-min take repeats 3763 frames with the same capture time. Processing them would add zero-motion samples |

### 3.3 What it looks like

![Tracking on all six sessions](figures/examples_tracking.jpg)

*Green: tracked AO outline. Yellow: KLT features. Magenta: estimated spin axis projected into the image
(vertical for side views, tilted for bottom views). Text: ω and period at that frame. Row 1: side, above,
bottom. Row 2: bottom2, Sun (03/12), Sun (08/12).*

---

## 4. Task 3b — Single rotation from manual inspection

**How.** A distinctive landmark is followed until it is back in the same place, relative to the AO's
central meridian (the vertical line through the tracked centre, drawn in yellow). Zoomed crops around
the landmark are compared side by side at 1–5 s steps (`manual_timestamps.py strip`). Matching the
position of the same coastline or crack gives the time of each passage. `manual_timestamps.py annotate`
is an interactive tool for the same job (`a`/`d` step ±1 frame, `j`/`l` ±1 s, `J`/`L` ±10 s,
space plays, `m` marks, `s` saves).

> **Who made the marks (the `by` column of `results/manual_*.csv`).** The `sun30` marks were made by a
> group member with `manual_timestamps.py annotate` (`by = person`). The `side`, `bottom` and `sun` marks
> are preliminary marks made by Claude (the LLM coding assistant) by viewing the zoomed frame strips as
> images, and are labelled so; they agree with the independent recurrence method to within 1.1 s.

| Session | Landmark | Passages (s) | One turn (s) |
|---|---|---|---|
| side (Earth) | west-coast tip of Australia at the same image position | 63.3 → 421.0; 66.0 → 422.6 | **357.7**, 356.6 |
| bottom (Earth) | Patagonia tip; Australia's east cape entering the crop | 8.5 → 392.0; 146.0 → 528.0 | **383.5**, 382.0 |
| sun (03/12) | black dot at the end of a long dark streak | 8.0 → 446.0; 16.0 → 456.0 | **438.0**, 440.0 |
| sun30 (08/12) | black dot crossing the meridian (marked by a group member) | 57.0 → 450.6 → 947.3 → 1414.4 | **393.6, 496.7, 467.1** |

Reading accuracy is about ±1.5–2 s per passage: at 0.8–1 deg/s a surface point near the centre moves
only 3–4 px per second.

| Side view, turn 1 (top) vs turn 2 (bottom), 1 s steps | Sun AO 03/12, the black dot at the start and end of a turn |
|---|---|
| ![](figures/manual_side_australia.jpg) | ![](figures/manual_sun_streak.jpg) |

**Does the cycle time vary? Yes.**

- **Within one recording:** the three consecutive turns of the 30-min take lasted 393.6, 496.7 and 467.1 s,
  a change of up to about 25 %, far larger than the ±3 s reading uncertainty. The recurrence method
  measures the same three turns independently as 393.9, 496.1 and 468.5 s, so the change is real and
  not a marking error. Because the speed also varies within a turn, a turn's duration depends on where
  it starts (e.g. a turn starting at 152.5 s lasts about 440 s, one starting at 57 s about 394 s).
- **Between recordings:** 357 s (Earth, 27/11 19:01), 383 s (Earth, 27/11 19:43), 438–440 s (Sun, 03/12)
  and 394–497 s (Sun, 08/12).
- **Within a turn**, the speed changes much more (section 5): the AO speeds up and slows down
  (0.35–1.3 deg/s). The period is an average over these variations.

---

## 5. Task 3c — Automatic estimation from the full video

Two independent automatic methods.

**Method A — feature flow (the 3e pipeline, run over the whole video).** ω(t) is integrated over time
into the total angle φ(t). For every start time t₀, the time until φ has grown by 360° is the duration of
the turn starting at t₀ (this uses future frames, which 3c allows).

**Method B — appearance recurrence (`recurrence_period.py`).** It measures "time to return to the
original position" literally, with no 3-D model:

1. Every 0.5 s, the AO is warped to a canonical 64×64 image using the tracked circle (which removes the
   swing). The inner 75 % of the disc is kept, blurred and normalised.
2. Self-similarity S(i, j) = correlation between samples i and j.
3. The mean correlation against lag A(τ) peaks at τ = T, 2T, ... **T is the first reliable peak**
   (correlation ≥ 0.3, prominence ≥ 0.1). On our data, true recurrences reach 0.39–0.52 and look-alike
   peaks ≤ 0.27.
4. For each sample, the best match 0.7–1.3 T later gives the duration of the turn starting there.

![Recurrence: self-similarity matrices (top) and A(tau) (bottom)](figures/recurrence_all.png)

*The diagonal stripes are repeated appearances one turn apart. For `above` there is no reliable
peak (section 5.3).*

### 5.1 Results per session

`results/periods_table.md` (left camera):

| Session | View | Video (s) | fps | Manual 3b (s) | Recurrence 3c (s) | Flow, offline per-turn median [min-max] (s) | Flow, causal last turn at end (s) | 2*pi/mean omega (s) | omega 10-90 % (deg/s) | spin axis (camera x,y,z) |
|---|---|---|---|---|---|---|---|---|---|---|
| side | side view, level with the AO | 601 | 18.5 | 357.7, 356.6 | 359.9 | 352.3 [341-411] | 419.4 | 418.4 | 0.33-1.34 | +0.10, -0.99, -0.07 |
| above | oblique view from an upper floor | 521 | 22.7 | - | no reliable peak | 393.8 [383-406] | 404.9 | 438.1 | 0.38-1.48 | -0.13, -0.90, -0.41 |
| bottom | bottom view, close, looking up | 721 | 14.1 | 382.0, 383.5 | 377.7 | 352.6 [346-424] | 418.7 | 372.9 | 0.43-1.46 | +0.05, -0.88, -0.47 |
| bottom2 | bottom view, tilted, looking up | 667 | 22.7 | - | 489.5 | 476.6 [441-497] | 497.6 | 437.7 | 0.35-1.21 | -0.04, +0.86, +0.51 |
| sun | side view, Sun AO | 618 | 31.2 | 438.0, 440.0 | 435.5 | 421.4 [412-430] | 411.2 | 434.5 | 0.61-1.03 | +0.02, +0.99, -0.13 |
| sun30 | side view, Sun AO, 30-min take | 1800 | 31.3 | 393.6, 496.7, 467.1 | 492.4 | 454.2 [376-484] | 436.9 | 442.3 | 0.55-1.06 | +0.01, +1.00, +0.01 |

The columns are 3b manual, 3c method B, 3c method A (median, min and max over all start times), 3e's
causal "last full turn" at the end of the video, 2π / mean ω over the whole video, the 10–90 %
range of ω, and the spin-axis direction in camera coordinates (x right, y down, z forward).

### 5.2 Same turn, three methods

Comparing medians over different turns is misleading, because the turn length varies. This table
compares the **same turn**, starting at the manual mark (`results/same_turn_table.md`):

| Session | Landmark | Start (s) | Manual 3b (s) | Flow, same turn (s) | Recurrence, same turn (s) | Flow - manual |
|---|---|---|---|---|---|---|
| side | australia_west_coast_at_x46 | 63.3 | 357.7 | 346.5 | 357.8 | -3.1 % |
| side | australia_west_coast_at_x70 | 66.0 | 356.6 | 346.1 | 357.0 | -3.0 % |
| bottom | australia_east_cape_enters_crop | 146.0 | 382.0 | 352.2 | 381.6 | -7.8 % |
| bottom | patagonia_tip_at_0.58_width | 8.5 | 383.5 | 347.5 | 384.6 | -9.4 % |
| sun | black_dot_left_of_streak_at_x183 | 8.0 | 438.0 | 429.3 | 438.9 | -2.0 % |
| sun | black_dot_left_of_streak_at_x220 | 16.0 | 440.0 | 428.6 | 439.5 | -2.6 % |
| sun30 | black_dot | 57.0 | 393.6 | 379.5 | 393.9 | -3.6 % |
| sun30 | black_dot | 450.6 | 496.7 | 482.5 | 496.1 | -2.9 % |
| sun30 | black_dot | 947.3 | 467.1 | 459.1 | 468.5 | -1.7 % |

- **Method B agrees with the manual marks within 1.4 s on every turn**, including the 394 → 497 → 467 s change
  between turns on 08/12. Since the two are independent (one is a person-style landmark reading, the
  other a whole-image correlation), this is strong mutual validation.
- **Method A is consistently short**: 1.7–3.6 % on the side and Sun views, 8–9 % on the close bottom
  view. Both cameras of the rig show it equally, so it comes from the model, not from noise:
  - Side view: the AO swings with a period of about 15–20 s (visible as regular spikes in ω in the
    figure below). A horizontal error in the centre looks exactly like extra spin about the vertical
    axis. Following the centre faster (time constant 0.15 s instead of 0.5 s) moves the side result from
    346.5 s (−3.1 %) to 365.1 s (+2.1 %), so the truth lies between the two settings. It was not tuned
    further against the same manual marks that are used to judge it.
  - Bottom view: the AO subtends about 60° here. Under such strong perspective its outline is an
    ellipse, not a circle, and the top of the AO is cut off by the image. The circle model then
    misplaces the depth of the lifted points. Changing the centre time constant does not change this
    (352.4 vs 347.5 s), consistent with a geometric cause.
  - Sun (03/12): unchanged by the time constant (429.4 vs 429.3 s). The remaining −2 % is most likely
    the radius from initialisation (a 2 % smaller radius gives a 2 % larger angle).

### 5.3 Speed and period over time, per session

| Sun, 30-min take | Earth, side view |
|---|---|
| ![](figures/omega_sun30.png) | ![](figures/omega_side.png) |

*Top: ω per frame (grey) and the causal 10 s median (green). Middle: integrated angle; dashed lines every
360°, red lines are the manual passages. Bottom: duration of the turn starting at t (black, method A
offline), of the last full turn (green, 3e causal), method B per sample (blue), manual turns (red
stars).*

Other sessions: [above](figures/omega_above.png), [bottom](figures/omega_bottom.png),
[bottom2](figures/omega_bottom2.png), [sun 03/12](figures/omega_sun.png).

**Where the methods succeed and fail**

- ✅ **Sun AO, level view (`sun`, `sun30`)**: smooth ω, left and right cameras within 1.2 %,
  recurrence correlation 0.43. The high-contrast outline on a dark background makes the circle tracker
  very stable.
- ✅ **Earth AO, side view**: works, but ω shows swing spikes (see above). Recurrence is very clean (0.41).
- ⚠ **Close bottom view (`bottom`)**: the flow method is 8–9 % short (strong perspective, AO cut off by
  the frame). Recurrence still works (381.6 vs manual 382.0 s).
- ❌ **Method B on `above`**: only 521 s of video, i.e. ~1.3 turns. A correlation peak needs enough frame
  pairs one turn apart, so there is no reliable peak (best 0.17). It returns "no reliable recurrence"
  instead of a wrong number. An earlier version that took the highest peak returned the edge of its
  search range (414.5 s).
- ❌ **"Highest peak" in method B**: on the 30-min take the peak at 3T (1360 s) was nearly as high as the
  one at T, so the first reliable peak is used instead (fixed, see method B, step 3).
- ⚠ **Method A needs a good centre.** Anything that shifts the centre estimate (swing lag, the outline
  leaving the image, an occluder such as a hand on the lens in `20261127_190015`) is read as rotation.

### 5.4 Sensitivity to the camera model (`results/sensitivity_sun.json`)

| Model | ω median (deg/s) | Turn, median (s) |
|---|---|---|
| f × 0.9 | 0.825 | 429.2 |
| **f (calibrated)** | 0.838 | 421.4 |
| f × 1.1 | 0.850 | 414.6 |
| Orthographic (no K) | 0.980 | 359.4 |

A ±10 % error in focal length changes the period by only ∓1.7 %, so borrowing the intrinsics of the
same camera model for `sun30` is safe. Ignoring perspective altogether costs 15 %.

---

## 6. Task 3d — Faster than the frame rate

`benchmark.py`, on an idle machine (AMD Ryzen laptop CPU (family 25, model 116), Python 3.10, OpenCV 4.10), visualisation off,
first 3000 frames of each session. Every frame prints the brief's line, for example (`results/terminal_sun30.txt`):

```
FPS: 32.7 / Processing time: 0.0143s / omega: 0.772 deg/s / T: 466.31 s
FPS: 31.9 / Processing time: 0.0140s / omega: 0.771 deg/s / T: 466.64 s
FPS: 29.3 / Processing time: 0.0126s / omega: 0.771 deg/s / T: 466.73 s
FPS: 15.4 / Processing time: 0.0170s / omega: 0.768 deg/s / T: 468.46 s
```

(`FPS` = 1 / time since the previous frame, from the capture timestamps. Processing time covers the
whole per-frame pipeline: resize, grey, circle tracker, KLT, keyframes, lifting, Kabsch, outputs.)

| Session | fps | 1/fps (ms) | Processing mean / median / p99 / max (ms) | Frames done before the next one arrives | + decoding (ms) | With visualisation (ms) |
|---|---|---|---|---|---|---|
| side | 18.7 | 53.5 | 14.0 / 13.0 / 20.5 / 40.0 | 100 % | 3.1 → 100 % | 30.2 |
| above | 23.2 | 43.1 | 13.2 / 12.4 / 19.1 / 38.7 | 100 % | 2.9 → 99.97 % | 28.5 |
| bottom | 14.2 | 70.2 | 14.2 / 13.0 / 20.3 / 28.7 | 100 % | 3.2 → 100 % | 30.1 |
| bottom2 | 22.8 | 43.8 | 12.9 / 12.1 / 18.8 / 24.1 | 100 % | 3.2 → 100 % | 28.3 |
| sun | 31.7 | 31.5 | 12.8 / 12.2 / 18.2 / 25.3 | 98.7 % | 3.1 → 98.3 % | 27.5 |
| sun30 | 31.2 | 32.1 | 12.9 / 12.2 / 18.3 / 26.4 | 99.7 % | 2.8 → 99.5 % | 27.1 |

![Timing](figures/timing.png)

- The **mean processing time is 2.5–5× shorter than the frame interval**, and even the slowest frame of
  every session is shorter than the nominal 1/fps.
- The rare "late" frames at 31 fps are frames whose capture timestamps are only 8–15 ms apart (camera
  jitter), not slow processing. Their neighbours arrive 50 ms apart, so the estimator never falls behind.
- Decoding the MP4 adds about 3 ms; with it the margin is still 2–4.4×.
- **With visualisation on** (drawing plus `cv2.imshow`), a frame costs 27–30 ms. That is still real time
  up to 23 fps, but only 75–79 % of frames at 31 fps, which is why visualisation is off for 3d/3e, as the
  brief suggests.
- Pre-processing included in the timing: resizing to half resolution and the grey conversion. Not
  included: the one-off Task 1 initialisation (~0.4–1.3 s per frame, 5 frames), which the brief excludes.

---

## 7. Task 3e — Real-time angular velocity

`RotationEstimator.process(frame, t)` sees **only the current frame and its own memory of past frames**
(tracks, keyframes, integrated angle). Nothing reads ahead. The same class runs on a live camera:

```bash
python rotation_estimator.py --camera 0 --ao sun --show    # times from the wall clock
```

Outputs for every frame (`results/rt_*.csv`):

| Field | Meaning | Available from |
|---|---|---|
| `omega` | spin rate about the estimated axis over the last ~2 s (rad/s) | ~1 s after start |
| `omega_smooth`, `period_smooth` | median of the last 10 s, and 2π / that | ~1 s |
| `period_cycle` | how long the **last full turn** took (causal) | after one full turn |
| `ax, ay, az` | spin axis in camera coordinates | ~1 s |
| `cx, cy, r`, `npts`, `proc` | tracked AO, number of features used, processing time | first frame |

The timing in section 6 is the timing of this real-time path. The figures in 5.3 show its output (green
curves). Because ω really changes during a turn, `period_smooth` is an **instantaneous** "if it kept this
speed" value (e.g. 466 s after 13 s in `sun30`). `period_cycle` is the true duration of the last turn and
needs one full turn of history.

---

## 8. Task 3f — Comparing two views

### 8.1 What data exists

There is **no recording of two different viewpoints taken at the same time.** Every 27/11 and 03/12
video is one stereo rig (two cameras 15.6 cm apart, same direction). The 08/12 take is a single camera
(`recording.json`: `"role": "standalone"`). So 3f is answered in two parts:

1. **Simultaneous, near-identical viewpoints:** left vs right camera of the rig (synchronised by a
   shared clock).
2. **Different viewpoints, not simultaneous:** side vs above vs bottom views of the same AO on the same
   evening (27/11, 19:01–20:14), compared by spin axis, noise and bias.

`compare_views.py` is written for the real two-camera case and accepts any two videos.

### 8.2 Synchronisation

| `--sync` | When to use | How |
|---|---|---|
| `shared` | one program records both cameras (our rig) | both cameras' frame times come from one `timestamps.csv`. The 03/12 file even has separate `left_s` / `right_s` columns per frame pair (mean gap 15 ms) |
| `wallclock` | two laptops with synchronised clocks | offset = difference of the start times (`recording.json` has `started` and `shared_s`) |
| `event` | independent cameras | one sharp event visible to **both** (torch flash, light switch, clap board): largest jump in mean brightness in each video gives the coarse offset, then cross-correlation of \|dB/dt\| within ±1 s refines it |
| `omega` | fallback, no event recorded | cross-correlate the two ω(t) curves; the speed changes by tens of % over minutes, which gives a ~1 s alignment |
| `offset` | known offset | `--offset` seconds |

After syncing, the script cross-correlates the two ω curves again and reports the **residual lag** as a
check. I tested `event` on the only clip with a sudden brightness change (`20261127_190015`). It turned
out that the hand covers only the **left** lens, so there is no shared event and the offset found
(20.4 s) is meaningless. The sync event must be visible to both cameras, and the residual-lag check is
what catches such a failure.

### 8.3 Left vs right camera, simultaneous (`compare_views.py --pair side|bottom|sun`)

| Pair | Overlap | ω median L / R (deg/s) | RMS difference of 10 s medians | Correlation of ω(t) | Residual lag | Turn L / R (median, s) | Axis L / R (camera frame) |
|---|---|---|---|---|---|---|---|
| Earth side | 601 s | 0.853 / 0.877 | 0.108 deg/s (12.7 %) | 0.944 | 0.0 s | 352.3 / 349.0 | (0.10, −0.99, −0.07) / (0.13, −0.99, −0.04) |
| Earth bottom | 721 s | 0.998 / 0.997 | 0.125 deg/s (12.6 %) | 0.939 | 2.1 s | 352.6 / 357.6 | ±(0.05, −0.88, −0.47) / ±(−0.03, 0.90, 0.44) |
| Sun side | 618 s | 0.838 / 0.834 | 0.010 deg/s (1.2 %) | 0.998 | 0.1 s | 421.4 / 424.5 | (0.02, 0.99, −0.13) / (0.02, 0.99, −0.12) |

| Earth, side, left vs right | Sun, left vs right |
|---|---|
| ![](figures/views_stereo_side.png) | ![](figures/views_stereo_sun.png) |

- The two cameras give the **same spin axis** (the bottom-view axes differ only in sign) and periods
  within 0.9–1.4 %.
- The **Sun pair is almost identical** (1.2 %). The Earth pairs differ by 12.6 % RMS over 10 s, and the
  differences are spikes at the moments the AO swings: each camera's circle tracker reacts slightly
  differently to the swing. Over a full turn this averages out (0.9–1.4 %).
- A residual lag of 0–2 s confirms the shared-clock synchronisation.

### 8.4 Different perspectives (same AO, same evening, not simultaneous)

| View | Spin axis in the camera frame | Angle to the image vertical | ω jitter (median \|ω − 10 s median\|) | Method A vs manual |
|---|---|---|---|---|
| side (level) | (0.10, −0.99, −0.07) | 7° | 0.065 deg/s, plus swing spikes up to +1.5 deg/s | −3 % |
| above (from upper floor) | (−0.13, −0.90, −0.41) | 25° | 0.042 deg/s | (no manual) |
| bottom (looking up, close) | (0.05, −0.88, −0.47) | 28° | 0.070 deg/s (AO cut off by the frame) | −8 to −9 % |
| bottom2 (looking up, tilted) | (−0.04, 0.86, 0.51) | 31° | 0.042 deg/s | (no manual) |
| *for reference: Sun, level, 03/12 / 08/12* | (0.02, 0.99, −0.13) / (0.01, 1.00, 0.01) | 7° / 1° | 0.013 / 0.004 deg/s | −2 / −1.7 to −3.6 % |

- **The geometry is consistent.** The axis is near the image vertical for the level camera and tilts
  25–31° out of the image plane for the cameras looking down (above) or up (bottom, bottom2), as expected
  for a vertical axis seen from those angles. The estimator finds this without being told the viewpoint.
- **Different views have different error sources.** A level side view sees the swing as horizontal
  motion, which looks like spin about the vertical axis, so it is the most swing-sensitive. A close bottom
  view is insensitive to swing but suffers strong perspective and a cut-off outline. A distant level view
  of a high-contrast AO (Sun) is best.
- The periods differ between these sessions (357 vs 383 s manual), but they were recorded 40 min apart.
  Since the speed varies by up to 25 % from turn to turn and much more within a turn, this cannot be blamed on
  the viewpoint. That is exactly why simultaneous recordings are needed. The rig's left/right pairs show
  that, simultaneously, the methods agree within 1–2 %.

**To run with a real two-view recording:**

```bash
python compare_views.py --a bottom.mp4 --a-ts bottom_timestamps.csv --a-cal calA.npz \
                        --b side.mp4   --b-ts side_timestamps.csv   --b-cal calB.npz \
                        --ao sun --sync event --event-window 30 --name bottom_vs_side \
                        --label-a "bottom view" --label-b "side view"
```

---

## 9. Limitations and possible improvements

- **Method A bias (1.7–9 %)**: it could be removed with an ellipse (proper perspective) silhouette model
  for close views, and by estimating the swing explicitly (a pendulum model) instead of low-pass
  filtering the centre. Alternatively, in real time, run method B causally next to method A: once one
  turn has been seen, the appearance match gives the exact turn duration, and method A fills in the
  per-frame rate.
- **Manual marks** were read from frame strips by the LLM and must be verified by a person (section 4).
- **3f** has no truly simultaneous different-viewpoint data (section 8.1).
- **`sun30` intrinsics** are borrowed from the same camera model (sensitivity: ±1.7 % per ±10 % in f).
- All timing was measured on one laptop. On a slower machine, the margin of 2.5–5× would shrink.

## 10. Acknowledgement of LLM use

This task was developed with an LLM, Claude (Anthropic), used as a coding assistant. Claude wrote the
code in this folder, ran the experiments, produced the figures and drafted this README. It also made
the **preliminary manual timestamps** (3b) for `side`, `bottom` and `sun` by viewing zoomed frame
strips; these are labelled in `results/manual_*.csv`. The `sun30` timestamps, from which the ω handed
to Task 4 is computed, were made by a group member with the annotation tool. The Task 1 segmentation
(`../task1/combined_segmentation.py`) is used unchanged for initialisation.

## References

- B. D. Lucas, T. Kanade, "An iterative image registration technique with an application to stereo
  vision", IJCAI 1981 (KLT tracking, `cv2.calcOpticalFlowPyrLK`).
- J. Shi, C. Tomasi, "Good features to track", CVPR 1994 (`cv2.goodFeaturesToTrack`).
- W. Kabsch, "A solution for the best rotation to relate two sets of vectors", Acta Cryst. A32, 1976.
- Z. Zhang, "A flexible new technique for camera calibration", IEEE TPAMI 22(11), 2000 (intrinsics used here).
