# Drone landing on a hanging AO: computer vision project (COMP0241, Group 10)

This project measures a large hanging sphere, the AO (Astronomical Object), with cameras so that a
drone could land on it. We tested two AOs: an Earth globe and a glowing Sun model. Each task has its
own folder and README. This page shows where everything is and how to run it.

**Project brief:** [`COMP0241_Final Project_26-1.pdf`](<COMP0241_Final Project_26-1.pdf>), the original task description this solution follows.

**Report:** [Overleaf project](https://www.overleaf.com/project/6b131b13ffdc7b68bb595894/share#a30ea07c6183141c9d4508c2bd511444fcfdd3b2f2695711)

---

## Contents

| Task | Question | Folder | Main result |
|---|---|---|---|
| **1** | Extracting the AO: separate it from the background | [`task1/`](task1/README.md) | Colour + Hough + GrabCut mask; mean IoU 0.709 on 355 images (0.733 with the best grid parameters); ROC AUC colour 0.909, Hough 0.873 |
| **2** | Centre point and height of the AO | [`task2/`](task2/README.md) | Swing period 24.0 s; lowest point 21.25 m above the ground (stereo and LiDAR agree within 3 mm) |
| **3** | Rotation cycle of the AO | [`task3/`](task3/README.md) | Sun AO: T = 452.5 s (ω = 0.0139 rad/s); real-time ω for every frame at 12–14 ms per frame |
| **4** | Diameter, radius consistency and landing speed | [`task4/`](task4/README.md) | D = 9.24 m (R = 4.62 m), 3 % flatter vertically; surface speed at the equator 6.4 cm/s |

Each task README has the methods, the figures, the failure cases, the commands to reproduce every
number, and an acknowledgement of LLM use.

### Inside each task

- **[Task 1](task1/README.md)** covers how to use the methods, picking the colours, colour
  segmentation (1a), Hough circles (1a), the combined method and GrabCut (1b), failure cases,
  ROC curves (1c), the parameter heatmap (1d) and a test on the Sun AO.
- **[Task 2](task2/README.md)** covers the centre by moments, ellipse and circle fit (2a); the
  centre over time, in pixels and metres, with camera-motion compensation (2b); and the height of
  the lowest point by stereo, checked with the LiDAR (2c).
- **[Task 3](task3/README.md)** covers the methodology (3a), manual timestamps (3b), automatic
  estimation from the full video (3c), faster than the frame rate (3d), real-time angular velocity
  (3e) and the comparison of two views filmed at the same time (3f).
- **[Task 4](task4/README.md)** covers the diameter by a cone fit to the outline plus stereo, and the
  radius against direction (4a); and the surface speed against latitude and the landing speed (4b).

### How the tasks connect

```
Task 1 segmentation ──► Task 3 (finds the AO in the first frame)
Task 2 helpers (stereo_utils, segment_orange, trajectories) ──► Task 4
Task 3 period T = 452.5 s ──► Task 4b surface speed
Task 4a radius R = 4.62 m ──► Task 4b surface speed
```

---

## Repository layout

```
├── task1/                 Task 1 code, figures, README
├── task2/                 Task 2 code, figures, results, README
├── task3/                 Task 3 code, figures, results, README
├── task4/                 Task 4 code, figures, results, README
├── Dataset_25/            course dataset (Easy / Medium / Hard) and our own Sun photos (gaia/)
├── Dataset/               our recordings for Tasks 2–4 (stereo, LiDAR, 30-min video)
├── data/                  our recordings for Task 3 (27/11, 03/12, 07/12 two-view take)
└── COMP0241_Final Project_26-1.pdf   the project brief
```

---

## Getting started

**1. Clone with the data.** The recordings are stored with Git LFS. Install it before cloning:

```bash
git lfs install
git clone <this repository>
git lfs pull                     # only if the videos show up as small text files
```

**2. Install the Python packages:**

```bash
pip install numpy opencv-python matplotlib scipy
```

**3. Rebuild the 30-minute video once.** GitHub LFS does not accept files over 2 GB, so the 4 GB
`Dataset/Task3_video/video.mp4` is stored as two byte-exact parts. This joins them and checks the
result against `video.mp4.sha256`:

```bash
python task3/common.py
```

Task 3 does this by itself; Tasks 2 and 4 need it done first.

**4. Run a task.** All paths are relative, so `cd` into the task folder first. One example per task:

| Folder | Example command | What it does |
|---|---|---|
| `task1/` | `python combined_segmentation.py` | segments a Sun photo and prints its IoU |
| `task2/` | `python trajectory_2b.py` | centre of the AO over 10 min (stereo) |
| `task3/` | `python rotation_estimator.py --session sun30` | per-frame ω, FPS and processing time |
| `task4/` | `python velocity_4b.py --period 452.5 --period-err 1.0` | surface speed and landing speed |

The full list of commands, with run times, is in each task's README.

---

## Data

**[Datasets.pdf](Datasets.pdf)** describes every dataset in more detail, with a sample frame and a
link to each folder.

| Folder | Contents | Used by |
|---|---|---|
| `Dataset_25/` | course dataset (images and masks), plus our own Sun photos and masks in `gaia/` | Task 1 |
| `Dataset/recordings/` | 07/12 stereo recordings of the Sun AO (6th floor, ground floor) | Tasks 2, 4 |
| `Dataset/stereo_calibration.npz` | calibration of that stereo rig | Tasks 2, 4 |
| `Dataset/Lidar_captures_of_Helios_form_the_ground_floor/` | LiDAR scans, 09/12 | Task 2 |
| `Dataset/Task3_video/` | 30-min single-camera take, 08/12 | Tasks 2, 3, 4 |
| `data/recordings/` | 27/11 stereo recordings of the Earth AO (side, above, two from below) | Task 3 |
| `data/Stereo Share/` | 03/12 stereo recording of the Sun AO | Task 3 |
| `data/stereo_pairs/` | calibration of the 27/11 rig | Task 3 |
| `data/Synced/` | 07/12 two-view take: ground floor and 6th floor at the same time, on a network-synced clock | Task 3 (3f) |

All recordings were made by the group on group members' laptops, with borrowed cameras and a
borrowed LiDAR. Every video comes with a
`timestamps.csv` that gives the capture time of each frame.
