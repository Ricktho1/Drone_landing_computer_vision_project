# Drone_landing_computer_vision_project

Link to report : https://www.overleaf.com/project/6b131b13ffdc7b68bb595894/share#a30ea07c6183141c9d4508c2bd511444fcfdd3b2f2695711
## Data

The recordings are stored with Git LFS: install it (`git lfs install`) before cloning, or run
`git lfs pull` afterwards.

| Folder | Contents | Used by |
|---|---|---|
| `Dataset_25/` | course dataset (images and masks) | Task 1 |
| `Dataset/recordings/` | 07/12 stereo recordings of the Sun AO (6th floor, ground floor) | Tasks 2, 4 |
| `Dataset/stereo_calibration.npz` | calibration of that stereo rig | Tasks 2, 4 |
| `Dataset/Lidar_captures_of_Helios_form_the_ground_floor/` | LiDAR scans, 09/12 | Task 2 |
| `Dataset/Task3_video/` | 30-min single-camera take, 08/12 | Tasks 2, 3, 4 |
| `data/` | 27/11 and 03/12 stereo recordings, 07/12 two-view take (`data/Synced/`) | Task 3 |

GitHub LFS does not accept files over 2 GB, so the 4 GB `Dataset/Task3_video/video.mp4` is stored as
two byte-exact parts. Rebuild it once with `python task3/common.py` (checked against
`video.mp4.sha256`) before running the Task 2 and 4 scripts; Task 3 does this automatically.
