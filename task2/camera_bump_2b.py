"""2b failure case - the camera was nudged during the 6th-floor recording of 7 Dec.

At t = 288 s the whole picture (walls, windows and the AO) shifted by 10 px (about 0.6 deg of camera
rotation). Without a correction this looks like a sudden jump of the AO. The shift is measured from
the static background (trajectory_2b.py, CameraMotion) and subtracted.

Left:  the whole 10 minutes - measured position (with the fake jump), camera shift, corrected position.
Right: zoom on the moment of the bump.
Positions in cm, scale from the known 9 m diameter (one camera, no stereo needed).

Run from inside task2/ after trajectory_2b.py:  python camera_bump_2b.py  -> figures/camera_bump_2b.png
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from trajectory_2b import compensate
from stereo_utils import SIDE_LONG

KNOWN_DIAMETER_M = 9.0

d = np.loadtxt(f"results/trajectory_{SIDE_LONG}.csv", delimiter=",", skiprows=1)
t = d[:, 1] - d[0, 1]
u_corr, _ = compensate(d)
k = 100 * KNOWN_DIAMETER_M / (2 * np.median(d[:, 4]))        # cm per pixel
ref = u_corr.mean()
raw = k * (d[:, 2] - ref)                                     # as measured
corr = k * (u_corr - ref)                                     # after removing the camera shift
shift = k * (d[:, 2] - u_corr)                                # camera shift (from the background)
t_bump = t[np.argmax(np.abs(np.diff(shift)))]

plt.rcParams.update({"font.size": 13})
fig, axs = plt.subplots(1, 2, figsize=(14, 4.8), gridspec_kw={"width_ratios": [1.6, 1]},
                        layout="constrained")
for ax, (lo, hi) in zip(axs, ((0, t[-1]), (t_bump - 40, t_bump + 40))):
    ax.plot(t, raw, color="0.6", lw=1.2, label="measured (camera shift included)")
    ax.plot(t, shift, "k--", lw=2, label="camera shift, measured from the background")
    ax.plot(t, corr, color="C0", lw=1.5, label="corrected = measured - camera shift")
    ax.axvline(t_bump, color="C3", lw=1, alpha=0.6)
    ax.set(xlim=(lo, hi), xlabel="time (s)", ylabel="sideways position (cm)")
    ax.grid(alpha=0.3)
axs[0].set_title(f"Camera nudged at t = {t_bump:.0f} s: the AO seems to jump by "
                 f"{np.nanmax(shift) - np.nanmin(shift):.0f} cm")
axs[1].set_title("Zoom on the moment of the shift")
axs[0].legend(loc="upper left", fontsize=10)
fig.savefig("figures/camera_bump_2b.png", dpi=150)
print(f"camera shift at t = {t_bump:.1f} s, size {np.nanmax(shift) - np.nanmin(shift):.1f} cm "
      f"({(np.nanmax(shift) - np.nanmin(shift)) / k:.1f} px); saved figures/camera_bump_2b.png")
