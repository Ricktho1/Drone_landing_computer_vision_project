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
| Manual, one turn (3b) | **377.4 s** ⚠ (image check: 357.4 s) | **435.6 s** | **393.6, 496.7, 467.1 s** (3 turns in a row) |
| Appearance recurrence, same turn (3c) | 359.1 s | 438.0 s | 393.9, 496.1, 468.5 s |
| Feature flow, same turn (3c, from the 3e pipeline) | 339.9 s (−5.3 % vs recurrence) | 427.5 s (−1.9 %) | 379.5, 482.5, 459.1 s (−3.6 to −1.7 %) |
| Processing time per frame (3d/3e) | 14.0 ms (frame interval 53.5 ms) | 12.8 ms (frame interval 31.5 ms) | 12.9 ms (frame interval 32.1 ms) |

- **The cycle time varies.** Within one 30-min recording, consecutive turns took 393.6 → 496.7 →
  467.1 s (manual), i.e. up to about 25 %. Between recordings it ranged from about 359–490 s (Earth, 27/11) to 394–497 s
  (Sun, 03/12 and 08/12). The instantaneous spin rate varies much more, between about 0.35 and 1.3 deg/s
  within a single turn (figures below). The AO does not turn at a constant speed.
- **Appearance recurrence agrees with the manual marks to within 1.4 s on the three sun30 turns, 2.4 s
  on sun and 4.9 s on the Earth bottom view.** On the Earth side view the manual turn (377.4 s) is
  18 s longer than recurrence (359.1 s); a direct image-correlation check of the marked frames
  (`manual_timestamps.py check`, section 4) finds the same turn to be 357.4 s, so the side end mark is
  most likely late. Recurrence is the most accurate automatic method, but it needs a full turn of video
  before it can answer.
- **The real-time feature-flow method** gives an angular velocity for every frame from 1 s after
  start-up. Over a full turn it is 1.7–3.6 % short on the Sun views, 5 % short on the Earth side view (against
  recurrence) and 9 % short on the close bottom view
  (explained in 3c). It processes frames 2.5–5× faster than they arrive.
- **For Task 4 (Person B):** ω = 2π / T, per AO:

  | AO | Recording | Period T | ω | Source |
  |---|---|---|---|---|
  | **Sun** | 08/12, 30-min take, mean of 3 turns (393.6 / 496.7 / 467.1 s) | **452.5 s** | **0.0139 rad/s (0.80 deg/s)** | manual, confirmed by recurrence |
  | Sun | 03/12 | 435.6 s | 0.0144 rad/s | manual (recurrence 435.5 s) |
  | **Earth** | 27/11 19:01, `side` | 359 s | 0.0175 rad/s | recurrence (manual 377.4 s, end mark found 20 s late) |
  | Earth | 27/11 19:29, `above` | ≈ 394 s | ≈ 0.0160 rad/s | feature flow only (reads a few % fast) |
  | Earth | 27/11 19:43, `bottom` | 382.9 s | 0.0164 rad/s | manual (recurrence 377.7 s) |
  | Earth | 27/11 20:02, `bottom2` | 489.5 s | 0.0128 rad/s | recurrence |

  **Sun AO: ω ≈ 0.0139 rad/s** (latest data; per turn 0.0126–0.0160 rad/s). **Earth AO: typically
  ω ≈ 0.016 rad/s (T ≈ 380–390 s)**, but 0.0128–0.0175 rad/s across four recordings within one hour.
  On average the Sun AO turned more slowly, but the ranges overlap, and the two AOs were filmed on
  different days, so the difference cannot be attributed to the AO itself rather than to drift over
  time. As the speed is not constant, Task 4 should preferably use the live estimate of 3e.

---

## 1. Files and how to run

| File | What it does |
|---|---|
| `common.py` | Session list, video and timestamp reading, AO initialisation (Task 1 segmentation, imported read-only), circle tracker, image-to-sphere lifting, Kabsch rotation fit |
| `rotation_estimator.py` | **3e core**: `RotationEstimator.process(frame, t)` returns ω for the current frame. The CLI prints `FPS: x / Processing time: y` for every frame. Works on a file or a live camera |
| `analyse_session.py` | 3c/3d: runs the 3e estimator over a whole video, saves `results/rt_<session>_<side>.csv` and `summary_*.json` |
| `recurrence_period.py` | 3c, second method: period from appearance recurrence (self-similarity of the normalised AO image) |
| `manual_timestamps.py` | 3b: interactive annotator (keys to step through the video and mark a landmark), zoomed contact sheets, and an image-correlation cross-check of the marks |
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
python manual_timestamps.py annotate --session sun30          # 3b: make / redo the manual marks
python manual_timestamps.py check --session sun30             # 3b: cross-check the marks (--frac 0.8 for bottom)
python benchmark.py                                          # 3d: timing, visualisation off and on
python compare_views.py --pair sun                           # 3f: simultaneous stereo pair (also side, above, bottom, bottom2)
python make_figures.py                                       # figures + tables
```

Notes on this machine:

- Anaconda's NumPy crashes on matrix products here (exit code 127). Every script sets
  `MKL_THREADING_LAYER=SEQUENTIAL` before importing NumPy, which fixes it without changing the environment.
- **Data (Git LFS, about 10.4 GB).** The videos Task 3 uses are in the repository as Git LFS files, with
  their `timestamps.csv`, `cameras.txt`/`settings.json` and the two calibration files, at the paths the
  code expects (`../data/...` and the 30-min take `video.mp4`, `timestamps.csv`, `recording.json` in the
  repository root). Install Git LFS (`git lfs install`) before cloning, or run `git lfs pull` afterwards.
  To skip the videos: `GIT_LFS_SKIP_SMUDGE=1 git clone ...`. GitHub LFS refuses files over 2 GB, so the
  4 GB `video.mp4` is stored as two byte-exact parts (`video.mp4.part00`, `.part01`, made with `split`);
  `common.py` joins them into `video.mp4` on first use and checks the result against `video.mp4.sha256`. Only the data used are included: both
  cameras of the five stereo sessions (left for 3a–3e, both for 3f) and the 30-min take. The rest of
  the original zips (`recordings (1).zip`, `OneDrive_2026-12-04 1.zip`, `stereo_pairs-...zip`) is not.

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
| Perspective lifting with K, not orthographic | Unit test (analytic sphere, 3.00° rotation): perspective recovers **3.03°**, orthographic **3.70°** (+23 %). On real data (`sensitivity.py`, Sun): orthographic gives 359 s per turn against 421 s (−15 %); manual is 436 s. Full side video: orthographic 283 s per turn, perspective 360 s, recurrence 360 s |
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

All marks in `results/manual_*.csv` were made by a group member with `manual_timestamps.py annotate`
(`by = person`).

| Session | Landmark | Passages (s) | One turn (s) |
|---|---|---|---|
| Session | Landmark | Passages (s) | One turn (s) |
|---|---|---|---|
| side (Earth) | a surface feature crossing the meridian | 112.4 → 489.7 | **377.4** |
| bottom (Earth) | a surface feature crossing the radial line | 61.2 → 444.2 | **382.9** |
| sun (03/12) | a surface feature crossing the meridian | 25.2 → 460.8 | **435.6** |
| sun30 (08/12) | black dot crossing the meridian | 57.0 → 450.6 → 947.3 → 1414.4 | **393.6, 496.7, 467.1** |

Reading accuracy is about ±1.5–2 s per passage in the best case: at 0.8–1 deg/s a surface point near the
centre moves only 3–4 px per second.

**Cross-check of the marks** (`python manual_timestamps.py check --session <s>`, results in
`results/manual_check_<s>.csv`). The central part of the AO at the start mark is correlated with the same
region in every frame within ±30 s of the marked end (±20 px shift allowed for swing). The best match is
where the AO looks the same again, i.e. one full turn later. This is a check on the reading, independent
of both automatic methods of 3c.

| Session | Manual turn (s) | Correlation at the marked end | Best match: turn (s), correlation | Marked end − best (s) |
|---|---|---|---|---|
| side | 377.4 | 0.42 | 357.4, 0.92 | **+20.0** |
| bottom | 382.9 | 0.69 | 376.9, 0.86 | +6.0 |
| sun | 435.6 | 0.85 | 435.6, 0.85 | 0.0 |
| sun30 | 393.6 / 496.7 / 467.1 | 0.89 / 0.79 / 0.82 | 394.6 / 492.7 / 470.1, 0.90 / 0.84 / 0.84 | −1.0 / +4.0 / −3.0 |

The Sun marks agree within the ±4 s that the 1 s search step and the flat top of the correlation allow.
The bottom mark is 6 s (1.6 %) late, acceptable for a view where the AO is cut off by the frame. The
side end mark is 20 s late: the frames below show that at the marked end (489.7 s) the Arabian peninsula
has already moved into view, while at 468 s the image matches the start. The swinging, cloud-covered side
view is the hardest to read by eye. The manual value is reported as measured, and the side comparisons
in 3c are also given against recurrence.

| Side view: start, marked end, best match | Sun 30-min take, its three turns |
|---|---|
| ![](figures/manual_check_side.jpg) | ![](figures/manual_check_sun30.jpg) |

Bottom and sun: [bottom](figures/manual_check_bottom.jpg), [sun](figures/manual_check_sun.jpg).

**Does the cycle time vary? Yes.**

- **Within one recording:** the three consecutive turns of the 30-min take lasted 393.6, 496.7 and 467.1 s,
  a change of up to about 25 %, far larger than the ±3 s reading uncertainty. The recurrence method
  measures the same three turns independently as 393.9, 496.1 and 468.5 s, so the change is real and
  not a marking error. Because the speed also varies within a turn, a turn's duration depends on where
  it starts (by recurrence, a turn starting at 152.5 s lasts about 440 s, one starting at 57 s about 394 s).
- **Between recordings:** about 357–377 s (Earth, 27/11 19:01; 359 s by recurrence), ≈ 394 s (Earth,
  19:29, flow only), 383 s (Earth, 19:43), 490 s (Earth, 20:02, recurrence), 436 s (Sun, 03/12)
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
| side | side view, level with the AO | 601 | 18.5 | 377.4 | 359.9 | 352.3 [341-411] | 419.4 | 418.4 | 0.33-1.34 | +0.10, -0.99, -0.07 |
| above | oblique view from an upper floor | 521 | 22.7 | - | no reliable peak | 393.8 [383-406] | 404.9 | 438.1 | 0.38-1.48 | -0.13, -0.90, -0.41 |
| bottom | bottom view, close, looking up | 721 | 14.1 | 382.9 | 377.7 | 352.6 [346-424] | 418.7 | 372.9 | 0.43-1.46 | +0.05, -0.88, -0.47 |
| bottom2 | bottom view, tilted, looking up | 667 | 22.7 | - | 489.5 | 476.6 [441-497] | 497.6 | 437.7 | 0.35-1.21 | -0.04, +0.86, +0.51 |
| sun | side view, Sun AO | 618 | 31.2 | 435.6 | 435.5 | 421.4 [412-430] | 411.2 | 434.5 | 0.61-1.03 | +0.02, +0.99, -0.13 |
| sun30 | side view, Sun AO, 30-min take | 1800 | 31.3 | 393.6, 496.7, 467.1 | 492.4 | 454.2 [376-484] | 436.9 | 442.3 | 0.55-1.06 | +0.01, +1.00, +0.01 |

The columns are 3b manual, 3c method B, 3c method A (median, min and max over all start times), 3e's
causal "last full turn" at the end of the video, 2π / mean ω over the whole video, the 10–90 %
range of ω, and the spin-axis direction in camera coordinates (x right, y down, z forward).

### 5.2 Same turn, three methods

Comparing medians over different turns is misleading, because the turn length varies. This table
compares the **same turn**, starting at the manual mark (`results/same_turn_table.md`):

| Session | Landmark | Start (s) | Manual 3b (s) | Flow, same turn (s) | Recurrence, same turn (s) | Flow - manual |
|---|---|---|---|---|---|---|
| side | feature4_point | 112.4 | 377.4 | 339.9 | 359.1 | -9.9 % |
| bottom | feature3_point | 61.2 | 382.9 | 347.5 | 378.0 | -9.3 % |
| sun | feature4_point | 25.2 | 435.6 | 427.5 | 438.0 | -1.9 % |
| sun30 | black_dot | 57.0 | 393.6 | 379.5 | 393.9 | -3.6 % |
| sun30 | black_dot | 450.6 | 496.7 | 482.5 | 496.1 | -2.9 % |
| sun30 | black_dot | 947.3 | 467.1 | 459.1 | 468.5 | -1.7 % |

- **Method B agrees with the manual marks within 1.4 s on all three sun30 turns**, including the
  394 → 497 → 467 s change between turns on 08/12, within 2.4 s on sun and 4.9 s on bottom. Since the two
  are independent (one is a person's landmark reading, the other a whole-image correlation), this is
  strong mutual validation.
- **Side view: method B and the manual mark disagree by 18 s.** The image-correlation check of section 4
  (357.4 s) sides with method B (359.1 s), so the manual end mark is most likely late; for this session
  the methods are compared against method B as well.
- **Method A is consistently short**: 1.7–3.6 % on the Sun views, 5.3 % on the Earth side view (against
  method B; 9.9 % against the manual mark) and 9 % on the close bottom view. Both cameras of the rig show it equally, so it comes from the model, not from noise:
  - Side view: the AO swings with a period of about 15–20 s (visible as regular spikes in ω in the
    figure below). A horizontal error in the centre looks exactly like extra spin about the vertical
    axis. Following the centre faster (time constant 0.15 s instead of 0.5 s) moves the side result for
    the turn starting at 63.3 s from 346.5 s to 365.1 s, against 357.8 s by method B (−3.2 % / +2.0 %),
    so the truth lies between the two settings. It was not tuned further against the references that
    are used to judge it.
  - Bottom view: the AO subtends about 60° here. Under such strong perspective its outline is an
    ellipse, not a circle, and the top of the AO is cut off by the image. The circle model then
    misplaces the depth of the lifted points. Changing the centre time constant does not change this
    (352.4 vs 347.5 s), consistent with a geometric cause.
  - Sun (03/12): unchanged by the time constant (429.4 vs 429.3 s for the turn starting at 8 s). The
    remaining −2 % is most likely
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
- ⚠ **Close bottom view (`bottom`)**: the flow method is 9 % short (strong perspective, AO cut off by
  the frame). Recurrence still works (378.0 vs manual 382.9 s, image check 376.9 s).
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

### 8.3 Left vs right camera, simultaneous (`compare_views.py --pair side|above|bottom|bottom2|sun`)

| Pair | Overlap | ω median L / R (deg/s) | RMS difference of 10 s medians | Correlation of ω(t) | Residual lag | Turn L / R (median, s) | Axis L / R (camera frame) |
|---|---|---|---|---|---|---|---|
| Earth side | 601 s | 0.853 / 0.877 | 0.108 deg/s (12.7 %) | 0.944 | 0.0 s | 352.3 / 349.0 | (0.10, −0.99, −0.07) / (0.13, −0.99, −0.04) |
| Earth bottom | 721 s | 0.998 / 0.997 | 0.125 deg/s (12.6 %) | 0.939 | 2.1 s | 352.6 / 357.6 | ±(0.05, −0.88, −0.47) / ±(−0.03, 0.90, 0.44) |
| Earth above (oblique) | 521 s | 0.649 / 0.644 | 0.051 deg/s (7.8 %) | 0.992 | −0.4 s | 393.8 / 392.7 | (−0.13, −0.90, −0.41) / (−0.14, −0.92, −0.37) |
| Earth bottom2 (tilted) | 667 s | 0.872 / 0.867 | 0.043 deg/s (4.9 %) | 0.990 | 0.1 s | 476.6 / 478.5 | (−0.04, 0.86, 0.51) / (−0.04, 0.87, 0.49) |
| Sun side | 618 s | 0.838 / 0.834 | 0.010 deg/s (1.2 %) | 0.998 | 0.1 s | 421.4 / 424.5 | (0.02, 0.99, −0.13) / (0.02, 0.99, −0.12) |

| Earth, side, left vs right | Sun, left vs right |
|---|---|
| ![](figures/views_stereo_side.png) | ![](figures/views_stereo_sun.png) |

The other pairs: [above](figures/views_stereo_above.png), [bottom](figures/views_stereo_bottom.png),
[bottom2](figures/views_stereo_bottom2.png).

- In all five sessions the two cameras give the **same spin axis** (the bottom-view axes differ only in
  sign) and median turn durations within 0.3–1.4 %.
- The **Sun pair is almost identical** (1.2 %). The level Earth side pair and the close bottom pair differ
  by about 12.6 % RMS over 10 s, and the differences are spikes at the moments the AO swings: each
  camera's circle tracker reacts slightly differently to the swing. Over a full turn this averages out
  (0.9–1.4 %). The two more distant, inclined Earth views (`above`, `bottom2`) are steadier (4.9–7.8 % RMS,
  correlation 0.99), consistent with the swing appearing smaller there.
- A residual lag of 0–2 s confirms the shared-clock synchronisation.

### 8.4 Different perspectives (same AO, same evening, not simultaneous)

| View | Spin axis in the camera frame | Angle to the image vertical | ω jitter (median \|ω − 10 s median\|) | Method A vs manual |
|---|---|---|---|---|
| side (level) | (0.10, −0.99, −0.07) | 7° | 0.065 deg/s, plus swing spikes up to +1.5 deg/s | −5 % vs recurrence (−10 % vs manual) |
| above (from upper floor) | (−0.13, −0.90, −0.41) | 25° | 0.042 deg/s | (no manual) |
| bottom (looking up, close) | (0.05, −0.88, −0.47) | 28° | 0.070 deg/s (AO cut off by the frame) | −9 % |
| bottom2 (looking up, tilted) | (−0.04, 0.86, 0.51) | 31° | 0.042 deg/s | (no manual) |
| *for reference: Sun, level, 03/12 / 08/12* | (0.02, 0.99, −0.13) / (0.01, 1.00, 0.01) | 7° / 1° | 0.013 / 0.004 deg/s | −1.9 / −1.7 to −3.6 % |

- **The geometry is consistent.** The axis is near the image vertical for the level camera and tilts
  25–31° out of the image plane for the cameras looking down (above) or up (bottom, bottom2), as expected
  for a vertical axis seen from those angles. The estimator finds this without being told the viewpoint.
- **Different views have different error sources.** A level side view sees the swing as horizontal
  motion, which looks like spin about the vertical axis, so it is the most swing-sensitive. A close bottom
  view is insensitive to swing but suffers strong perspective and a cut-off outline. A distant level view
  of a high-contrast AO (Sun) is best.
- The periods differ between these sessions (377 vs 383 s manual; 359 vs 378 s by recurrence), but they were recorded 40 min apart.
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

This task was developed with an LLM, Claude (Anthropic), used as a coding assistant. 
(3b) was made by a group member with the annotation tool, and Claude only cross-checked them
(`manual_timestamps.py check`). The Task 1 segmentation
(`../task1/combined_segmentation.py`) is used unchanged for initialisation.

## References

- B. D. Lucas, T. Kanade, "An iterative image registration technique with an application to stereo
  vision", IJCAI 1981 (KLT tracking, `cv2.calcOpticalFlowPyrLK`).
- J. Shi, C. Tomasi, "Good features to track", CVPR 1994 (`cv2.goodFeaturesToTrack`).
- W. Kabsch, "A solution for the best rotation to relate two sets of vectors", Acta Cryst. A32, 1976.
- Z. Zhang, "A flexible new technique for camera calibration", IEEE TPAMI 22(11), 2000 (intrinsics used here).
