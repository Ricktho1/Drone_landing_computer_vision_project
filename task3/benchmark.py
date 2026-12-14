"""Tasks 3d / 3e - timing evidence. Run on an otherwise idle machine.

For every session: process the first --frames frames with visualisation OFF, printing the brief's
"FPS: x / Processing time: y" line per frame (saved to results/terminal_<session>.txt), then a shorter
run with visualisation ON (cv2.imshow) for comparison. Also measures the video decoding time per frame
separately, since in a live system it is spent by the camera driver and in a file replay by the decoder.

    python benchmark.py                   (all sessions, 3000 frames each)
    python benchmark.py --session side --frames 1000
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import argparse
import contextlib
import io
import json
import platform
import time

import cv2
import numpy as np

import common as C
import rotation_estimator as RE

RES = os.path.join(C.HERE, "results")


def decode_time(video, n):
    cap = cv2.VideoCapture(video)
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        ok, _ = cap.read()
        if not ok:
            break
        ts.append(time.perf_counter() - t0)
    return float(np.mean(ts))


def bench(name, frames, vis_frames):
    s = C.session(name)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rows = RE.run(s["video"], s["ts"], s["ao"], s["K"], s["D"], verbose=True, max_frames=frames)
    log = buf.getvalue()
    open(os.path.join(RES, f"terminal_{name}.txt"), "w").write(log)
    proc = np.array([r["proc"] for r in rows])
    t = np.array([r["t"] for r in rows])
    interval = np.r_[np.diff(t), np.median(np.diff(t))]       # time until the next frame arrives
    vis = RE.run(s["video"], s["ts"], s["ao"], s["K"], s["D"], verbose=False, max_frames=vis_frames, show=True) if vis_frames else []
    pv = np.array([r["proc_vis"] for r in vis if "proc_vis" in r])
    dec = decode_time(s["video"], 300)
    out = dict(session=name, frames=len(rows), frame_interval_s=float(np.median(np.diff(t))), fps=float(1 / np.median(np.diff(t))),
               proc_mean_s=float(proc.mean()), proc_median_s=float(np.median(proc)), proc_p99_s=float(np.percentile(proc, 99)),
               proc_max_s=float(proc.max()), frac_proc_lt_interval=float(np.mean(proc < interval)),
               frac_proc_plus_decode_lt_interval=float(np.mean(proc + dec < interval)),
               decode_mean_s=dec, proc_vis_mean_s=float(pv.mean()) if len(pv) else None,
               frac_vis_lt_interval=float(np.mean(pv < np.median(np.diff(t)))) if len(pv) else None,
               proc_samples=proc[::3].round(5).tolist(), proc_trace=proc[:600].round(5).tolist(),
               interval_trace=interval[:600].round(5).tolist(), first_lines=log.splitlines()[200:210])
    print(f"{name}: fps {out['fps']:.1f} (budget {1e3 * out['frame_interval_s']:.1f} ms) | proc mean {1e3 * out['proc_mean_s']:.1f} ms, "
          f"p99 {1e3 * out['proc_p99_s']:.1f}, max {1e3 * out['proc_max_s']:.1f} | faster than next frame: {100 * out['frac_proc_lt_interval']:.2f} % "
          f"| + decode {1e3 * dec:.1f} ms: {100 * out['frac_proc_plus_decode_lt_interval']:.2f} % | with vis {1e3 * (out['proc_vis_mean_s'] or 0):.1f} ms")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", nargs="+", default=["side", "above", "bottom", "bottom2", "sun", "sun30"])
    ap.add_argument("--frames", type=int, default=3000)
    ap.add_argument("--vis-frames", type=int, default=300)
    a = ap.parse_args()
    cv2.setNumThreads(cv2.getNumberOfCPUs())
    allr = [bench(n, a.frames, a.vis_frames) for n in a.session]
    json.dump(allr, open(os.path.join(RES, "benchmark.json"), "w"))
    json.dump(dict(cpu=platform.processor(), python=platform.python_version(), opencv=cv2.__version__),
              open(os.path.join(RES, "benchmark_machine.json"), "w"), indent=1)
