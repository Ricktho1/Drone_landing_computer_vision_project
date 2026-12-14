"""Task 3b - manual inspection of the rotation cycle.

Three tools:

1. Interactive annotator (for a person at the screen):
       python manual_timestamps.py annotate --session side
   Keys:  space play/pause | d / a  +-1 frame | l / j  +-1 s | L / J  +-10 s
          m  mark "landmark on the central meridian" at this frame | u undo last mark
          s  save to results/manual_<session>.csv | q / Esc quit (also saves)
   A yellow vertical line is drawn through the tracked AO centre (the central meridian; for a bottom
   view use the radial line instead, toggle with r). Mark the same landmark (e.g. the centre of
   Australia) each time it crosses the line. The time printed is the capture time from timestamps.csv.

2. Contact sheets (what was used for the preliminary marks, viewing frames as images):
       python manual_timestamps.py strip --session side --t0 400 --t1 420 --step 1 --region lower
   Saves figures/manual_strip_<session>_<t0>-<t1>.jpg: zoomed AO crops with the meridian drawn.

3. Cross-check of the marks by image correlation (start frame vs frames around the marked end):
       python manual_timestamps.py check --session side             (--frac 0.8 for the bottom view)
   Saves results/manual_check_<session>.csv and figures/manual_check_<session>.jpg.

Periods are the differences between consecutive marks of the same landmark (column `landmark`).
"""
import os
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")  # this Anaconda MKL crashes in matmul otherwise

import argparse
import csv

import cv2
import numpy as np

import common as C


def circle_track(name, side="left"):
    """(t, cx, cy, r) for every frame, saved by recurrence_period.py; else None."""
    p = os.path.join(C.HERE, "results", f"recurrence_{name}_{side}.npz")
    if os.path.exists(p):
        return np.load(p)["circ"][:, :4].astype(float)
    return None


def circle_at(track, t, fallback):
    if track is None:
        return fallback
    return tuple(np.interp(t, track[:, 0], track[:, k]) for k in (1, 2, 3))


def strip(name, t0, t1, step, cols=6, region="full", side="left", size=260):
    s = C.session(name, side)
    ts = s["ts"]
    cap = cv2.VideoCapture(s["video"])
    ok, f = cap.read()
    init = C.init_circle(f, s["ao"])
    track = circle_track(name, side)
    tiles = []
    for t in np.arange(t0, t1 + 1e-6, step):
        i = int(np.argmin(abs(ts - t)))
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = cap.read()
        if not ok:
            break
        cx, cy, r = circle_at(track, ts[i], init)
        R = int(r * 1.02)
        pad = cv2.copyMakeBorder(f, 2 * R, 2 * R, 2 * R, 2 * R, cv2.BORDER_CONSTANT)
        x0, y0 = int(cx) + 2 * R - R, int(cy) + 2 * R - R
        crop = pad[y0:y0 + 2 * R, x0:x0 + 2 * R].copy()
        mx = int(round(cx - (x0 - 2 * R)))                       # meridian column in the crop
        if region == "lower":
            crop, h0 = crop[R:], R
        elif region == "upper":
            crop, h0 = crop[:R], 0
        cv2.line(crop, (mx, 0), (mx, crop.shape[0]), (0, 255, 255), 1)
        sc = size / crop.shape[1]
        crop = cv2.resize(crop, None, fx=sc, fy=sc)
        cv2.putText(crop, f"{ts[i]:.2f}s", (4, crop.shape[0] - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        tiles.append(crop)
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    img = np.vstack([np.hstack(tiles[k:k + cols]) for k in range(0, len(tiles), cols)])
    out = os.path.join(C.HERE, "figures", f"manual_strip_{name}_{t0:g}-{t1:g}.jpg")
    cv2.imwrite(out, img)
    print("saved", out)
    return out


def annotate(name, side="left"):
    s = C.session(name, side)
    ts = s["ts"]
    cap = cv2.VideoCapture(s["video"])
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    ok, f = cap.read()
    init = C.init_circle(f, s["ao"])
    track = circle_track(name, side)
    out = os.path.join(C.HERE, "results", f"manual_{name}.csv")
    marks = []
    if os.path.exists(out):
        marks = [r for r in csv.DictReader(open(out))]
    i, play, radial = 0, False, False
    landmark = input("Landmark name (e.g. australia_centre): ").strip() or "landmark"
    while True:
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = cap.read()
        if not ok:
            i = max(0, i - 1)
            play = False
            continue
        cx, cy, r = circle_at(track, ts[i], init)
        vis = f.copy()
        cv2.circle(vis, (int(cx), int(cy)), int(r), (0, 255, 0), 1)
        if radial:
            cv2.line(vis, (int(cx), int(cy)), (int(cx), int(cy - r)), (0, 255, 255), 1)
        else:
            cv2.line(vis, (int(cx), int(cy - r)), (int(cx), int(cy + r)), (0, 255, 255), 1)
        cv2.putText(vis, f"frame {i}  t={ts[i]:.2f}s  marks={len(marks)}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        cv2.imshow("manual", vis)
        k = cv2.waitKey(30 if play else 0) & 0xFF
        fps = 1 / np.median(np.diff(ts))
        step = {ord("d"): 1, ord("a"): -1, ord("l"): int(fps), ord("j"): -int(fps),
                ord("L"): int(10 * fps), ord("J"): -int(10 * fps)}
        if k in step:
            i = int(np.clip(i + step[k], 0, n - 1))
        elif k == ord(" "):
            play = not play
        elif k == ord("r"):
            radial = not radial
        elif k == ord("m"):
            marks.append(dict(session=name, landmark=landmark, frame=i, time_s=f"{ts[i]:.3f}", by="person"))
            print(f"mark {len(marks)}: frame {i}, t={ts[i]:.3f}s")
        elif k == ord("u") and marks:
            marks.pop()
        elif k in (ord("s"), ord("q"), 27):
            save(marks, out)
            if k != ord("s"):
                break
        if play:
            i = min(i + 1, n - 1)
    cv2.destroyAllWindows()


def save(marks, out):
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, ["session", "landmark", "frame", "time_s", "by"])
        w.writeheader()
        w.writerows(marks)
    print("saved", out)


def load_manual(name):
    p = os.path.join(C.HERE, "results", f"manual_{name}.csv")
    if not os.path.exists(p):
        return []
    return list(csv.DictReader(open(p)))


def manual_periods(name):
    """Consecutive differences of marks of the same landmark."""
    rows = load_manual(name)
    out = []
    for lm in sorted(set(r["landmark"] for r in rows)):
        t = sorted(float(r["time_s"]) for r in rows if r["landmark"] == lm)
        out += [(lm, a, b - a) for a, b in zip(t[:-1], t[1:])]
    return out


def check(name, win=30.0, step=1.0, frac=0.6, side="left"):
    """Cross-check each manual turn (start mark -> next mark of the same landmark) by image correlation.

    The central part of the AO (radius frac*r around the tracked centre) at the start mark is compared
    with the same region in frames within +-win s of the marked end (normalised cross-correlation, a
    +-20 px shift allowed for swing). The frame with the highest correlation is where the AO looks the
    same as at the start, i.e. one full turn later. Writes results/manual_check_<session>.csv and
    figures/manual_check_<session>.jpg (per turn: start | marked end | best-correlation frame)."""
    s = C.session(name, side)
    ts = s["ts"]
    cap = cv2.VideoCapture(s["video"])
    ok, f = cap.read()
    init = C.init_circle(f, s["ao"])
    track = circle_track(name, side)

    def crop(t):
        i = int(np.argmin(abs(ts - t)))
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = cap.read()
        cx, cy, r = circle_at(track, ts[i], init)
        R = int(r * frac)
        pad = cv2.copyMakeBorder(f, 2 * R, 2 * R, 2 * R, 2 * R, cv2.BORDER_CONSTANT)
        return pad[int(cy) + R:int(cy) + 3 * R, int(cx) + R:int(cx) + 3 * R].copy(), ts[i]

    def tile(img, label):
        img = cv2.resize(img, (360, 360))
        cv2.line(img, (180, 0), (180, 360), (0, 255, 255), 1)
        cv2.putText(img, label, (5, 350), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        return img

    rows, strips = [], []
    marks = load_manual(name)
    for lm in sorted(set(r["landmark"] for r in marks)):
        t = sorted(float(r["time_s"]) for r in marks if r["landmark"] == lm)
        for ta, tb in zip(t[:-1], t[1:]):
            ref, _ = crop(ta)
            g0 = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY).astype(np.float32)
            scores = []
            for tq in np.arange(tb - win, tb + win + 1e-6, step):
                c, tt = crop(tq)
                g = cv2.resize(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY).astype(np.float32), g0.shape[::-1])
                scores.append((tt, float(cv2.matchTemplate(g, g0[20:-20, 20:-20], cv2.TM_CCOEFF_NORMED).max())))
            sc = np.array(scores)
            k = int(sc[:, 1].argmax())
            at_mark = float(sc[np.argmin(abs(sc[:, 0] - tb)), 1])
            rows.append(dict(session=name, landmark=lm, start_s=f"{ta:.3f}", marked_end_s=f"{tb:.3f}",
                             manual_period_s=f"{tb - ta:.1f}", corr_at_marked_end=f"{at_mark:.3f}",
                             best_end_s=f"{sc[k, 0]:.3f}", corr_best=f"{sc[k, 1]:.3f}",
                             corr_period_s=f"{sc[k, 0] - ta:.1f}", diff_s=f"{tb - sc[k, 0]:+.1f}"))
            cb, _ = crop(sc[k, 0])
            ce, _ = crop(tb)
            strips.append(np.hstack([tile(ref, f"start {ta:.1f}s"),
                                     tile(ce, f"marked end {tb:.1f}s c={at_mark:.2f}"),
                                     tile(cb, f"best {sc[k, 0]:.1f}s c={sc[k, 1]:.2f}")]))
            print(f"{name} {lm}: manual {tb - ta:.1f} s (corr {at_mark:.2f}), "
                  f"image correlation {sc[k, 0] - ta:.1f} s (corr {sc[k, 1]:.2f}), diff {tb - sc[k, 0]:+.1f} s")
    out = os.path.join(C.HERE, "results", f"manual_check_{name}.csv")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    cv2.imwrite(os.path.join(C.HERE, "figures", f"manual_check_{name}.jpg"), np.vstack(strips))
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["annotate", "strip", "check"])
    ap.add_argument("--frac", type=float, default=0.6, help="check: fraction of the radius compared")
    ap.add_argument("--session", required=True, choices=list(C.SESSIONS))
    ap.add_argument("--t0", type=float, default=0)
    ap.add_argument("--t1", type=float, default=60)
    ap.add_argument("--step", type=float, default=2)
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--region", default="full", choices=["full", "lower", "upper"])
    a = ap.parse_args()
    if a.mode == "annotate":
        annotate(a.session)
    elif a.mode == "check":
        check(a.session, frac=a.frac)
    else:
        strip(a.session, a.t0, a.t1, a.step, a.cols, a.region)
