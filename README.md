# Drone landing on a hanging AO (COMP0241, Group 10)

Code for the four tasks of the COMP0241 final project
([brief](<COMP0241_Final Project_26-1.pdf>)). This page shows how to run each task. Every task
folder has its own README with the methods, results and more options. The data is described in
[Datasets.pdf](Datasets.pdf).

## 1. Setup (once)

The videos are stored with Git LFS, so install it before cloning.

```bash
git lfs install
git clone https://github.com/Ricktho1/Drone_landing_computer_vision_project.git
cd Drone_landing_computer_vision_project
git lfs pull                                   # downloads the videos
pip install numpy opencv-python matplotlib scipy
python task3/common.py                         # joins the 4 GB 30-min video from its two parts
```

The last step is needed once, before Tasks 2, 3 and 4.

## 2. Run

All paths are relative, so always `cd` into the task folder first. Scripts that show a window
continue when the window is closed (or a key is pressed).

### Task 1: Extracting the AO

```bash
cd task1
python combined_segmentation.py    # 1b: combined method on a Sun photo, prints its IoU
python color_segmentation.py       # 1a: colour method
python hough_circles.py            # 1a: Hough circles
python roc_1c.py                   # 1c: ROC curves      -> figures/roc_1c.png
python heatmap_1d.py               # 1d: parameter heatmap -> figures/heatmap_1d.png (about 2 h)
python compare1d.py                # 1d: hand-picked vs best parameters -> figures/compare_1d.png
```

### Task 2: Centre point and height

```bash
cd task2
python centroid_2a.py                                       # 2a: centre of the AO
python trajectory_2b.py                                     # 2b: centre over 10 min, stereo (~1.5 min)
python trajectory_2b_mono.py                                # 2b: centre over 30 min, one camera (~5 min)
python camera_bump_2b.py                                    # 2b: camera-motion failure case
python height_2c.py --cam-height 0.04                       # 2c: height of the lowest point, stereo
python lidar_2c.py --lidar-height 0.097 --cam-height 0.04   # 2c: same height from the LiDAR
```

### Task 3: Rotation cycle

```bash
cd task3
python rotation_estimator.py --session sun30            # 3d/3e: omega per frame, prints FPS and processing time
python manual_timestamps.py check --session sun30       # 3b: checks the manual marks
python analyse_session.py --session side sun sun30      # 3c: whole videos (3-10 min each)
python recurrence_period.py --session side sun sun30    # 3c: second method
python benchmark.py                                     # 3d: timing with visualisation off and on
python compare_views.py --views sync_floorG sync_floor6 # 3f: two viewpoints at the same time
python make_figures.py                                  # all Task 3 figures and tables
```

### Task 4: Diameter and landing speed

Run `task2/trajectory_2b.py` and `task2/height_2c.py` first, because Task 4 reads their results.

```bash
cd task4
python diameter_4a.py                                   # 4a: diameter and radius against direction
python rotation_period.py                               # check: period from the 30-min video (~1.5 min)
python surface_speed_check.py                           # check: surface speed from tracked features
python velocity_4b.py --period 452.5 --period-err 1.0   # 4b: surface speed and landing speed
```
