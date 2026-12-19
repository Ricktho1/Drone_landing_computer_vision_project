# Task 4 — Diameter, radius consistency and landing speed

These scripts reuse the helpers in `../task2/` and our stereo recordings in `../Dataset/`.

| File | What it does |
|---|---|
| `diameter_4a.py` | **4a** — diameter from stereo plus a cone fit to the outline; radius against direction; 3 views |
| `rotation_period.py` | **T for 4b (our own estimate)** — rotation period from the 30-min video: when does the AO look the same again, and how fast is it turning |
| `surface_speed_check.py` | **Check of 4b** — surface speed measured directly by tracking surface features in the 30-min video (perspective-corrected, swing removed) |
| `velocity_4b.py` | **4b** — v(latitude) = (2π/T)·R·cos(latitude), a latitude/longitude grid with velocity arrows, and the landing speed |

```bash
cd task4
python diameter_4a.py
python rotation_period.py                   # ~1.5 min the first time (needs ../task2/trajectory_2b_mono.py)
python surface_speed_check.py               # ~1 min; independent check of the spin speed
python velocity_4b.py --period 452.5 --period-err 1.0   # T from Task 3 (used in the report)
python velocity_4b.py --period <T from Task 3> --period-err <s>   # if Task 3 gives a different T
```

Run `../task2/trajectory_2b.py` and `../task2/height_2c.py` first, because 4b reads their results.

## 4a — Diameter and radius consistency

**Why a cone fit:** a sphere's outline is a cone of viewing rays around the direction to its
centre. Fitting that cone gives the angular radius exactly, wherever the AO is in the image.
Stereo gives the distance, and R = distance · sin(angular radius).

| View | Distance | Diameter | vs. reference (≈ 9 m) | Vertical ÷ horizontal |
|---|---|---|---|---|
| Side (camera level) | 17.3 m | 8.53 m | −5.2 % | 0.971 |
| Side, camera turned 90° | 16.7 m | 8.19 m | −9.0 % | 0.969 |
| **Bottom (looking up)** | 25.9 m | **9.24 m** | **+2.7 %** | horizontal cross-section round (1.004) |

**The AO is about 3% flatter vertically than horizontally.** In the side view the radius is
largest left and right (+6 cm) and smallest at the top and bottom (−7 cm). With the camera turned
90° the pattern turns by exactly 90° too, so it belongs to the AO, not to the camera or lens. From
below, the cross-section is round to within ±2 cm. This is consistent with an inflatable sagging
slightly under its own weight.

**Which view to trust for the size.** The Sun model is about 9 m across (known reference; cite the
source in the report). The bottom view agrees with that to within 3%, and its height result (2c)
also agrees with the known hanging height of about 21 m. So **D = 9.24 m (R = 4.62 ± 0.12 m) from
the bottom view** is used for 4b. The side views read 5–9% small. Their stereo scale is off, probably
because of how the camera rail was supported. The two cameras were screwed tightly to a metal
rail. On the 6th floor the rail rested on the railing; for the 90° recording it was turned and held
by hand. Resting or holding a 1.4 m rail like this can flex or twist it slightly, and it springs back
when laid flat: on the ground floor (recorded after the side views) the rail lay flat on the floor,
and the LiDAR confirms that scale. The cameras only need to turn by about 0.2–0.5° relative to each
other to cause these errors. The error is largest when the rail was held by hand (−9 % against −5 %
on the railing), which fits this explanation. We did not measure the flexing itself. The **shape** results (vertical ÷ horizontal, radius against
direction) do not depend on the scale, so they remain valid for every view.

## Rotation period (our own estimate; the report uses Task 3's 452.5 s)

From the 30-min side-view video (8 Dec), every second a cut-out of the middle of the AO's disc:
1. **"When does it look the same again?"** The likeness between snapshots peaks after 1, 2 and 3
   full turns; the same yellow patches and dark lines come back (`figures/rotation_period.png`).
2. **"How far has it turned?"** The sideways drift of the surface from second to second.

The drift needed for one full turn is the same every time (spread 1 %), but the **time** per turn is
not (10–90 %: 426–494 s): **the AO speeds up and slows down.** The top and bottom halves of the
cut-out show exactly the same speed changes (correlation 0.99), so this is real, not a measuring
effect. Nothing drives it at a constant speed (air currents and the twisting cable are the likely causes;
we have not checked this).

| | |
|---|---|
| Turns in 30 min | 3.95 |
| **Mean period** | **455 ± 1 s (7.6 min)**, 0.79 °/s |
| Spin speed (30 s averages) | 0.44–1.18 °/s, i.e. one turn in 820 s at the slowest, **305 s at the fastest** |
| Check: 2c axis fit (bottom view, 7 Dec) | median 459 s, range 402–531 s, consistent |

## 4b — Surface speed and landing speed

v(lat) = ωR·cos(lat), where ω = 2π/T. The rotation is counter-clockwise seen from above. As an independent
check, `surface_speed_check.py` tracks surface features in the middle of the disc in the 30-min
video, removes the swing and corrects for perspective (the middle of the disc is the point nearest
the camera, so it looks about 28 % faster). Result: one turn in **455 s**, 6.39 cm/s at the equator
(10–90 %: 4.4–8.3 cm/s), the same as the formula. (An earlier, unrecorded check gave 5.6 cm/s;
it is replaced by this one.)

| Latitude | Mean surface speed (T = 452.5 s) | Fastest spin seen (303 s) | Worst case: fastest spin + swing (95th pct., 3.9 cm/s) |
|---|---|---|---|
| 0° | 6.4 ± 0.2 cm/s | 9.6 cm/s | up to 13.5 cm/s |
| 30° | 5.6 ± 0.1 cm/s | 8.3 cm/s | up to 12.2 cm/s |
| 60° | 3.2 ± 0.1 cm/s | 4.8 cm/s | up to 8.7 cm/s |
| 90° | 0 | 0 | up to 3.9 cm/s |

(R = 4.62 ± 0.12 m from 4a; **T = 452.5 ± 1 s from Task 3** (`../task3/README.md`, Sun AO, mean of
three manually timed turns of the 30-min video), run as
`python velocity_4b.py --period 452.5 --period-err 1.0`. Our own estimate from `rotation_period.py`,
455 ± 1 s, agrees to 0.6 %. The fastest spin is scaled by the same factor.)

**Landing speed in the Earth frame:** the drone has to match the horizontal velocity of the landing
point. That is the east-west surface velocity v(lat) plus the time-varying swing velocity of the
whole AO. Because the spin speed itself changes (by up to ±50 % around the mean within minutes),
the drone should measure the surface speed just before touching down rather than rely on the mean.
Landing near a pole removes the rotation part. The swing, about 3–4 cm/s with a 24 s
period, remains everywhere.

## Acknowledgement of LLM use
The code and this README were drafted with Claude (Anthropic) as a coding assistant. The results
were checked by the group.
