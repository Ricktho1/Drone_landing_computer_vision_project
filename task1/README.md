# Task 1 — Extracting the AO

This folder segments the Astronomical Object (AO, the hanging Earth globe) into a binary mask.
It covers **1a** (two separate methods: colour thresholding and Hough circles), **1b**
(combining them, plus GrabCut refinement), **1c** (ROC curves of the 1a methods) and **1d**
(2-parameter heatmap of the combined method). Section 10 tests the method on a different AO (the Sun).

| File | What it does |
|---|---|
| `combined_segmentation.py` | **Final method** — `segment_combined(img)` (colour + Hough + GrabCut) |
| `color_segmentation.py` | 1a method 1 — `segment_color(img)` (HSV colour thresholding) |
| `hough_circles.py` | 1a method 2 — `segment_hough(img)` (Hough circle transform) |
| `colour_picker.py` | Trackbar tool used to pick the HSV ranges |
| `roc_1c.py` | 1c — ROC curves (colour vs Hough); also holds `load_dataset` and `iou` |
| `heatmap_1d.py` | 1d — mean-IoU heatmap of the combined method over two parameters |
| `compare1d.py` | 1d — side-by-side figure of the hand-picked vs best parameters |
| `make_gt.py` | Click-to-annotate tool used to make the ground truth for our own photos |
| `figures/own_image.jpg`, `figures/own_image_mask.png` | Our own captured photo and its hand-made ground truth |
| `../Dataset_25/gaia/` | Our three photos of the Sun AO (`gaia1`–`gaia3`) and their hand-made masks |
| `figures/` | Result figures used below |

---

## 1. How to use

All three methods share the same interface: **BGR image in → `uint8` mask out**
(same height/width as the input, `0` = background, `255` = AO).

```python
import cv2
from combined_segmentation import segment_combined

img  = cv2.imread("frame.png")
mask = segment_combined(img)                 # final method (recommended), Earth AO
mask = segment_combined(img, ao="sun")       # same method, Sun AO

ao_only = cv2.bitwise_and(img, img, mask=mask)
```

Using it from another task folder (e.g. `task2/`):

```python
import sys
sys.path.append("../task1")                  # the task1 modules import each other, keep them together
from combined_segmentation import segment_combined
```

Main parameters of `segment_combined`:

| Parameter | Default | Meaning |
|---|---|---|
| `ao` | `"earth"` | Which AO is in the image: `"earth"` or `"sun"` (selects the HSV ranges) |
| `blue_s_min` | 75 | Minimum HSV saturation for "ocean blue" (colour stage; only used when `ao="earth"`) |
| `param2` | 30 | Hough accumulator threshold |
| `tol` | 0.3 | Hough may search radii within ±30 % of the colour estimate |
| `band` | 0.08 | Width of the band GrabCut may relabel, as a fraction of the radius |
| `show`, `name` | `False` | `show=True` opens a window (overlay \| mask \| isolated AO), saves it as `figures/<name>_result.png` and waits for a key press |

The 1a methods are called the same way: `segment_color(img, ao=...)` and `segment_hough(img)`
(Hough uses no colour, so it has no `ao` parameter).

> `segment_combined` only includes GrabCut while the line
> `mask = grabcut_refine(img, mask, band=band)` inside it is active (not commented out).

**Running the scripts.** All paths are relative, so run everything from inside `task1/`, with the
dataset placed next to it as `../Dataset_25/{Easy,Medium,Hard}/{images,masks}/`:

```bash
cd task1
python combined_segmentation.py   # shows the Sun photo gaia1, prints its IoU (same for colour / hough files)
python roc_1c.py                  # 1c: sweeps both methods, saves figures/roc_1c.png
python heatmap_1d.py              # 1d: 6x6 grid, saves figures/heatmap_1d.png (~2 h on all images)
python compare1d.py               # 1d: hand-picked vs best parameters, saves figures/compare_1d.png
```

The Easy/000016 and own-image lines in those three scripts are commented out; uncomment them to rerun
the Earth results. All three scripts save the Sun result as `figures/sun_result.png`, so each run
overwrites the previous one.

`load_dataset(every=N)` in `roc_1c.py` uses every N-th image; the figures below use `every=1` (all 355).
`heatmap_1d.py` caches its grid in `heatmap_grid.npy` — delete that file after changing the grid or `every`.

---

## 2. Picking the colours (`colour_picker.py`)

The Earth texture has three main colours: **blue** (ocean), **white** (clouds) and **green/brown** (land).
Their HSV ranges were picked by hand with an OpenCV trackbar tool: six sliders (H/S/V min and max)
update an `inRange` mask live, and the range is tuned until only that colour of the globe survives.

![Colour picker with HSV trackbars](figures/colour_picker.png)

| Colour | H | S | V | Notes |
|---|---|---|---|---|
| Blue (ocean) | 81 – **120** | 75 – 255 | 95 – **255** | Originally H ≤ 108, V ≤ 167 (picked on Easy/000016 only) |
| White (clouds) | 49 – 101 | 6 – 106 | 124 – 218 | |
| Green/brown (land) | 0 – 96 | 7 – 66 | 64 – 130 | Very wide — overlaps the beige walls |
| Orange/yellow (Sun AO) | 0 – 43 | 45 – 255 | 114 – 255 | Picked on gaia1 only (section 10) |

The blue range had to be **widened after testing on our own photo**: its ocean is brighter
(V up to ≈ 231) and slightly more violet (H ≈ 106–112) than in Easy/000016, so almost no blue survived
the first range. Lesson: a threshold tuned on a single image overfits to that image's lighting.

---

## 3. Method 1 (1a) — Colour segmentation (`segment_color`)

**Idea:** blue is the one colour that is almost never in the background, so it is used as an *anchor*.
White and green are only accepted *close to* the blue region.

1. `inRange` masks for blue, white and green.
2. Clean the blue mask: `MORPH_OPEN` 5×5 (remove specks) → `MORPH_CLOSE` 15×15 (join ocean split by clouds).
3. Keep every blue blob with ≥ 10 % of the largest blob's area (oceans are often split by a continent,
   e.g. Africa in our own photo).
4. Convex hull of those blobs → filled seed region (fills holes left by clouds/land).
5. Dilate the hull by `roi_grow` = 20 px → a "safe zone" around the globe.
6. Add white/green pixels **only inside that zone** (white/green elsewhere = walls, lights, floor).
7. Close + convex hull again → final mask.

| Easy/000016 (IoU 0.879) | Own image (IoU 0.862) |
|---|---|
| ![](figures/colour_easy016.png) | ![](figures/colour_own.png) |

*Panels: overlay (red = ground truth, green = prediction) | mask | isolated AO.*

**Why it is not enough on its own**

- **The top cap is cut off.** That part of the globe is clouds and land with no blue, and its colour
  is close to the walls, so the safe zone never reaches it. Growing the zone further lets the walls
  in before the cap is recovered (Easy/000016: `roi_grow` 20 → IoU 0.879, 60 → 0.792, 120 → 0.610).
- **White and green are not distinctive.** On Easy/000016 the green range alone covers only 2.6 % of
  the globe but 36 % of the background (FPR 0.36); white/green are only usable *because* of the blue anchor.
- **The outline is a polygon**, not a circle (convex hull).
- **All-or-nothing failures.** If the largest blue region is not the globe, the result is completely
  wrong (see section 7).
- **Misses a lot of the globe on the test set:** TPR 0.720 over all 355 images (section 8).

On the positive side it has a very **low false-positive rate** (FPR 0.020) and is very
fast (≈ 0.04 s per image).

---

## 4. Method 2 (1a) — Hough circles (`segment_hough`)

**Idea:** the AO is a sphere, so its outline in the image is (close to) a circle. Use geometry, not colour.

1. Downscale to half size (Hough at full resolution took ≈ 10 s per image; at half size ≈ 0.5 s).
2. Grayscale → median blur 5 (removes cloud texture, keeps the outline).
3. `cv2.HoughCircles` (`HOUGH_GRADIENT`, `param1=100`, `param2=30`) with the radius limited to
   0.1–0.9 × image height.
4. Take the strongest circle, scale back to full resolution, draw it **filled** → mask.

Note: `HoughCircles` runs Canny internally, so it must be given the blurred grayscale image,
not a Canny edge map (feeding edges was the reason the first version found nothing).

| Easy/000016 (IoU 0.949) | Own image (IoU 0.898) |
|---|---|
| ![](figures/hough_easy016.png) | ![](figures/hough_own.png) |

**Why it looks better than colour on these images**

- A circle is a **strong shape prior**: the mask is always a complete, smooth disc, including the
  cloudy top cap that colour misses.
- It does not depend on the AO's colours, so it would still work if the AO were replaced or on a
  monochrome camera.

**Why it is still not enough on its own**

- **The weak side of the outline pulls the circle inwards.** Where the bright globe meets a bright
  wall (left side of both images) the edge is weak, so the circle sticks to the strong right edge and to
  cloud edges inside the globe. It ends up **too small and shifted right**:

  | | Ground truth (x, y, r) | Hough (x, y, r) |
  |---|---|---|
  | Easy/000016 | (619, 390, 334) | (631, 389, 320) |
  | Own image | (557, 435, 213) | (573, 431, 197) |

- **Wrong circles.** `param2` is an *absolute* vote threshold, and larger circles collect more votes from
  random edges (window frames, ceiling lights). On the full test set Hough has a false-positive
  rate 8× higher than colour (FPR 0.158 vs 0.020, section 8).

---

## 5. Combined method (1b) — `segment_combined`

The two methods fail in **different, complementary ways**:

| | Strength | Weakness |
|---|---|---|
| Colour | Knows *where* the globe is (FPR 0.020) | Misses non-blue parts; polygon shape |
| Hough | Knows the globe's *shape* (complete disc) | Locks onto wrong circles; weak edge pulls it inwards |

Pipeline:

1. **Colour locates.** Run `segment_color`; its enclosing circle gives a centre `(cx, cy)` and radius `r0`.
2. **Hough shapes, only where colour says.** Crop the image around the colour estimate and run
   `segment_hough` on the crop with the radius limited to `r0 × (1 ± tol)`. Hough can no longer pick a
   circle on a window or a light.
3. **Union.** Hough misses the weak left side, colour misses the non-blue top cap → take `hough | colour`.
4. **Ellipse fit.** `cv2.fitEllipse` on the union's outline gives a smooth, round result.
   A convex hull was tried first, but it follows the most extreme points, so any small colour overshoot
   made the outline polygonal and too large; an ellipse fit averages over all edge points.
5. Fallbacks: no colour region → plain Hough; Hough finds nothing in the crop → colour mask.

| Easy/000016 (IoU 0.951) | Own image (IoU 0.915) |
|---|---|
| ![](figures/combined_easy016.png) | ![](figures/combined_own.png) |

*Combined method **without** GrabCut (union → ellipse fit).*

**Why it still needed improving:** the ellipse inherits colour's overshoot — bright floor/railing pixels
near the bottom of the globe fall inside the safe zone, so the ellipse extends below the globe.
The boundary is still ≈ 5 % off (Easy/000016 IoU 0.951).

---

## 6. GrabCut refinement (1b) — `grabcut_refine`

GrabCut [1] is a classical (non-learning) segmentation method. It needs an initial guess, which is
exactly what the colour + Hough combination provides, so it is used as the final step that merges
the two estimates rather than as a separate method.

How it is used here:

1. From the combined ellipse, build four zones (band `s = band × radius`, default 8 %):
   - eroded by `s` → **sure AO** (`GC_FGD`)
   - inside the ellipse → **probably AO** (`GC_PR_FGD`)
   - within `s` outside it → **probably background** (`GC_PR_BGD`)
   - everything else → **sure background** (`GC_BGD`)
2. `cv2.grabCut` (3 iterations, half resolution) learns a colour model (Gaussian mixture) of the AO and
   of the background **from this image**, then relabels the "probably" band with a graph cut that
   balances colour fit against keeping neighbouring similar pixels together.
3. Fit an ellipse to the GrabCut result again, to keep the known spherical shape.

**Why it works**

- **Per-image colour model instead of fixed thresholds.** It compares the *distribution* of globe vs.
  background colours, so the weak left edge (where the gradient is small) is still separated, and the
  floor pixels below the globe are rejected because they match the background model.
- **It cannot run away.** Only the narrow band can change; the sure zones stop it from leaking into
  walls with similar colours.
- Increasing `iters` beyond 3–5 does not help: the colour models stop changing, it only costs time.

| Easy/000016 (IoU **0.994**) | Own image (IoU **0.945**) |
|---|---|
| ![](figures/combined_grabcut_easy016.png) | ![](figures/combined_grabcut_own.png) |

---

## 7. Failure cases

![Easy/000035: prediction (green) lands on the skylight instead of the globe (red)](figures/failure_easy035.png)

**Easy/000035 (and similar Easy/000040): the method locks onto the wrong place.**

*This is with the hand-picked parameters. The best parameters from 1d (section 9) fix Easy/000035
(IoU 0.000 → 0.991) but not Easy/000040 (0.000 → 0.086).*

- The globe is small (3.4 % of the image) and seen from below, so mostly the white south pole is visible;
  only ≈ 11 % of its pixels are blue, as small scattered specks.
- The skylight glass and window frames are also bluish. The 5×5 opening removes most of the globe's
  blue specks, so the largest blue blob is a **window frame** (0 % overlap with the ground truth);
  the globe's blob is only the 4th largest.
- Hough's vote count favours large circles, so on its own it also picks a large false circle.
- Because the combined method trusts colour for the location, Hough and GrabCut are run around the
  window. GrabCut can only move the boundary by a few percent of the radius, so it cannot recover from
  a wrong location.

Fixes that were tried and rejected (they fixed Easy/000035 but made the rest of the test set worse):

| Attempt | Easy/000035 | Effect on the test set |
|---|---|---|
| Pick the Hough circle whose outline is most complete (edge fraction) | 0.00 → 0.97 (Hough only) | Mean IoU 0.55 → 0.40: prefers small circles on cloud texture |
| Pick the most compact/round blue blob instead of the largest | 0.00 → 0.98 | Easy improves, Medium/Hard and own image get worse (oceans split by land are not round) |
| Seed from the colour with the largest blob (blue/white/green) | 0.00 → 0.12 | Mean IoU 0.74 → 0.51: walls/ceiling are always larger than the globe |
| Seed from where blue and white occur densely together | up to 0.65 | No setting worked on all images; window frames next to bright sky also score high |

The underlying cause is that, in these images, the globe and the skylight genuinely share the
blue/white colour signature, so no colour-based seed separates them reliably.

**Other failures (mostly Hard):**

- **Washed-out images** (e.g. Hard/000135–000153): the globe is greyish and low-contrast behind
  reflections, so there is almost no blue and only weak edges — both methods find nothing usable and
  the mask is empty (IoU 0.000):

  ![Hard/000144: washed-out globe, empty mask](figures/failure_hard144.png)

- **Same wrong-seed problem as Easy/000035** (Hard/000036, IoU 0.000): the image is warped and the globe
  shows mostly white clouds, so the bluish skylight frame again wins as the colour seed:

  ![Hard/000036: prediction (green) on the skylight frame instead of the globe (red)](figures/failure_hard036.png)

- **Hard images in general:** rotation/warping with black padding, occluding black
  boxes and objects in front of the globe break both the colour seed and the circle assumption.

---

## 8. ROC curves of the 1a methods (1c) — `roc_1c.py`

Each method is run on **all 355 test images** while sweeping its main threshold; one parameter value
gives one point (TPR, FPR), with TP/FP/FN/TN summed over all images:

- **Colour:** `blue_s_min` (minimum saturation of "ocean blue") = 0, 25, …, 250
- **Hough:** `param2` (accumulator vote threshold) = 5, 10, 20, 30, 40, 50, 60, 80, 100

The curve is closed with (0, 0) and (1, 1) and the AUC is computed with the trapezoidal rule.

![ROC of colour vs Hough](figures/roc_1c.png)

| Method | AUC | Default setting: TPR / FPR / J | Best Youden J = TPR − FPR |
|---|---|---|---|
| Colour | **0.909** | `blue_s_min=75`: 0.720 / 0.020 / 0.699 | 0.751 at `blue_s_min=0` (TPR 0.850, FPR 0.100) |
| Hough | 0.873 | `param2=30`: 0.791 / 0.158 / 0.633 | 0.680 at `param2=60` (TPR 0.768, FPR 0.089) |

**Reading the curves**

- **Colour lies above Hough almost everywhere:** at the same FPR it finds more of the globe, and even
  at its loosest setting it keeps FPR at 0.10. Raising `blue_s_min` trades TPR for FPR smoothly.
- **Hough cannot reach a low FPR with a high TPR.** Between `param2` 5 and 60, TPR stays at ≈ 0.77–0.83
  while FPR drops from 0.19 to 0.09 (fewer false circles). Above that it increasingly finds no circle at
  all and TPR collapses (0.37 at 100).
- This reverses the single-image result (on Easy/000016 Hough beat colour, 0.949 vs 0.879 IoU):
  one image is not representative. Colour is the more reliable **locator**, Hough gives the better
  **shape** — the motivation for combining them in 1b.
- **Choice of `blue_s_min=75`:** the best J is at 0, but there the FPR is 5× higher (0.100 vs 0.020)
  for only +0.05 J. Since the colour mask is used to *locate* the globe in the combined method, a low
  FPR matters more than a few % of TPR.

Caveat: these ROCs come from sweeping a parameter, not from a per-pixel score, so the points do not
span the whole FPR axis; most of the area comes from the straight segment to (1, 1). The AUCs are
used only to compare the two methods, not as absolute values.

---

## 9. Parameter heatmap of the combined method (1d) — `heatmap_1d.py`

A quantitative search over the two parameters of `segment_combined` that were studied in 1c,
`blue_s_min` ∈ {0, 25, 50, 75, 100, 125} × `param2` ∈ {10, 20, 30, 45, 60, 80} (the ranges cover the
useful region of the ROCs and include the hand-picked defaults). Each cell is the **mean IoU over all
355 test images** (IoU = TP / (TP + FP + FN), computed per image, then averaged).

![Mean-IoU heatmap of the combined method](figures/heatmap_1d.png)

| Setting | Mean IoU (355 images) | Easy/000016 | Own image |
|---|---|---|---|
| Hand-picked (`blue_s_min=75`, `param2=30`) | 0.709 | 0.994 | 0.945 |
| **Best grid cell** (`blue_s_min=100`, `param2=20`) | **0.733** | 0.994 | **0.973** |

**Observations**

- **`blue_s_min` matters most.** Too low (0–25) lets bluish background (skylight, windows) into the
  colour mask, so the globe is often located in the wrong place (0.60–0.68). Too high (125) keeps too
  little of the ocean, especially at high `param2` (0.54). The best band is 75–100.
- **`param2` hardly matters for `param2` ≤ 30** (columns are almost constant, e.g. 0.732 / 0.733 / 0.729
  at `blue_s_min=100`). Inside the combined method Hough only searches a small crop with a narrow
  radius range, so false circles are rare and a low threshold is safe. High values (60–80) hurt because
  Hough then often finds no circle and the method falls back to the colour mask alone.
- **The hand-picked setting is close to optimal** (−0.024 mean IoU), and it lies in the flat, robust
  region of the map. The best cell also improves our own image (0.945 → 0.973), which was not part of the
  search, and does not change Easy/000016.

### Hand-picked vs best parameters (`compare1d.py`)

![Hand-picked (left) vs best (right) parameters](figures/compare_1d.png)

*Left: hand-picked (`blue_s_min=75`, `param2=30`). Right: best (`blue_s_min=100`, `param2=20`).
Top: own image. Bottom: Easy/000036. Red = ground truth, green = prediction.*

| Image | Hand-picked | Best |
|---|---|---|
| Own image | 0.946 | **0.973** |
| Easy/000036 | 0.027 | **0.945** |

IoU can differ by about 0.001 between runs.

- **Own image:** both settings find the globe. The hand-picked mask extends below it onto the bright
  floor; the best one follows the bottom edge more closely.
- **Easy/000036:** the hand-picked setting puts the circle in the wrong place, while the best one finds
  the globe. The likely reason is that the higher `blue_s_min` rejects the pale blue of the skylight.

**The best pair is only best on average:**

| Level | Images | Hand-picked | Best |
|---|---|---|---|
| Easy | 85 | 0.807 | **0.883** |
| Medium | 115 | **0.806** | 0.779 |
| Hard | 155 | 0.582 | **0.617** |

- **Easy gains the most**, almost entirely from Easy/000035–000049 (globe seen from below, against the
  skylight). All 15 fail with the hand-picked setting; 8 reach IoU ≥ 0.86 with the best one, 7 still fail.
- **Medium gets worse**, so Easy/000036 is an extreme example and not the typical gain.

---
## 10. Testing on a different AO: the Sun

The AO may be replaced by one that looks different, and the colour stage was built for the Earth's blue.
We tested this on three of our own photos of a Sun AO (`Dataset_25/gaia/`).

**What changed:** only the colour stage, through `ao="sun"`. The orange/yellow range replaces blue as
the anchor, and the white/green step is skipped. Hough, GrabCut and all other parameters are unchanged.
The Sun range was picked on gaia1, so gaia2 and gaia3 were not used for tuning.

![Sun AO: red = ground truth, green = prediction](figures/sun_comparison.png)

*Rows: gaia1, gaia2, gaia3. Red = ground truth, green = prediction; the number is the IoU.*

| Method | gaia1 | gaia2 | gaia3 | Mean IoU |
|---|---|---|---|---|
| Combined, Earth colours (no change) | 0.194 | 0.181 | 0.279 | 0.218 |
| Hough only | 0.939 | 0.968 | 0.969 | 0.959 |
| Colour only, Sun range | 0.989 | 0.985 | 0.989 | 0.988 |
| **Combined, Sun range** | **0.991** | **0.992** | **0.987** | **0.990** |

**Observations**

- **The Earth colours fail on the Sun.** There is no blue on it, so the bluish background becomes the
  anchor and the combined method segments the wrong region.
- **Changing the colour range is enough.** The mean IoU rises from 0.218 to 0.990, and the two photos
  not used for picking the range score as well as gaia1.
- **The Earth's white/green step must be skipped.** With it on, grey walls around the Sun were added and
  colour-only IoU dropped to 0.854; the combined method still reached 0.989 because GrabCut removed them.
- **Hough needs no change**, as it only uses shape. It is slightly lower because the globe is not a
  perfect circle in the image (on gaia1 the circle misses the bottom edge).
- **Colour alone is almost as good as the combined method here.** The Sun is one orange colour on a dark
  grey background, which is an easier case than the Earth.

**Limitations:** only three photos, all with a dark, contrasting background. The AO type must also be
selected by hand, and any other AO would need its own HSV range.

---
## References

[1] C. Rother, V. Kolmogorov, A. Blake, "GrabCut: Interactive Foreground Extraction using Iterated
Graph Cuts", *ACM Transactions on Graphics (SIGGRAPH)*, 2004.

## Acknowledgement of LLM use

This task was developed with the help of an LLM, Claude (Anthropic), used as coding assistant.

**Made by the help of LLM**
- `make_gt.py` (click-to-annotate tool used to make the ground truth of our own images).
- overlay strips with ground truth in red and prediction in green, and the Sun comparison figure and IoU values (section 10).
- The failure-case analysis and the drafting of this README.

All results were run and checked by the group members, and the final design decisions were ours.
---
