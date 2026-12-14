"""How much does the rotation period depend on the camera model used to lift points onto the sphere?

Re-runs the real-time estimator on one session with the focal length scaled by 0.9 / 1.1 and with the
orthographic model (no K), and compares the per-turn period with the nominal intrinsics.
Motivation: the 30-min take (session sun30) has no calibration file of its own, so the intrinsics of
the same camera model are borrowed; this measures the error that could cause.

    python sensitivity.py --session sun --frames 9000
Writes results/sensitivity_<session>.json
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import argparse
import json
import warnings

import numpy as np

import common as C
import rotation_estimator as RE
from analyse_session import offline_cycles

warnings.filterwarnings("ignore", category=RuntimeWarning)


def one(s, K, D, frames):
    rows = RE.run(s["video"], s["ts"], s["ao"], K, D, verbose=False, max_frames=frames)
    t = np.array([r["t"] for r in rows])
    w = np.array([r["omega"] for r in rows])
    cyc, phi = offline_cycles(t, w)
    return dict(omega_median_deg_s=float(np.degrees(np.nanmedian(w))),
                cycle_median_s=float(np.median(cyc[:, 1])) if len(cyc) else None,
                period_mean_omega_s=float(2 * np.pi / np.nanmean(w)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", default="sun")
    ap.add_argument("--frames", type=int, default=None)
    a = ap.parse_args()
    s = C.session(a.session)
    out = {}
    for lab, scale in [("f x 0.9", 0.9), ("nominal", 1.0), ("f x 1.1", 1.1), ("orthographic", None)]:
        if scale is None:
            K, D = None, None
        else:
            K = s["K"].copy()
            K[0, 0] *= scale
            K[1, 1] *= scale
            D = s["D"]
        out[lab] = one(s, K, D, a.frames)
        print(lab, out[lab])
    json.dump(out, open(os.path.join(C.HERE, "results", f"sensitivity_{a.session}.json"), "w"), indent=1)
