import argparse
import os

import cv2
import numpy as np

MAX_W, MAX_H = 1600, 900          # shrink the display window if the image is bigger


def build_mask(shape, pts, mode):
    """Filled mask (0/255) from the clicked points, in full-resolution coordinates."""
    mask = np.zeros(shape[:2], dtype=np.uint8)
    if mode == "ellipse" and len(pts) >= 5:
        ellipse = cv2.fitEllipse(np.array(pts, dtype=np.float32))
        cv2.ellipse(mask, ellipse, 255, -1)
    elif mode == "polygon" and len(pts) >= 3:
        cv2.fillPoly(mask, [np.array(pts, dtype=np.int32)], 255)
    return mask


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("-o", "--out", help="output mask path (default: <image>_mask.png)")
    args = parser.parse_args()

    img = cv2.imread(args.image)
    if img is None:
        raise FileNotFoundError(args.image)
    out = args.out or os.path.splitext(args.image)[0] + "_mask.png"

    h, w = img.shape[:2]
    s = min(1.0, MAX_W / w, MAX_H / h)            # display scale
    disp_base = cv2.resize(img, None, fx=s, fy=s) if s < 1 else img.copy()

    pts = []                                       # clicked points in FULL-res coordinates
    state = {"mode": "ellipse"}

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            pts.append((x / s, y / s))             # display -> full resolution

    win = "make_gt  (click edge | u undo | p shape | s save | q quit)"
    cv2.namedWindow(win)
    cv2.setMouseCallback(win, on_mouse)

    while True:
        vis = disp_base.copy()
        mask = build_mask(img.shape, pts, state["mode"])
        if mask.any():
            small = cv2.resize(mask, (vis.shape[1], vis.shape[0]), interpolation=cv2.INTER_NEAREST)
            overlay = vis.copy()
            overlay[small > 0] = (0, 255, 0)
            vis = cv2.addWeighted(vis, 0.7, overlay, 0.3, 0)
            contours, _ = cv2.findContours(small, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(vis, contours, -1, (0, 255, 0), 2)
        for px, py in pts:
            cv2.circle(vis, (int(px * s), int(py * s)), 4, (0, 0, 255), -1)
        need = 5 if state["mode"] == "ellipse" else 3
        cv2.putText(vis, f"{state['mode']}  points: {len(pts)} (need >= {need})",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        cv2.imshow(win, vis)

        key = cv2.waitKey(20) & 0xFF
        if key == ord("u") and pts:
            pts.pop()
        elif key == ord("p"):
            state["mode"] = "polygon" if state["mode"] == "ellipse" else "ellipse"
        elif key == ord("s"):
            if not mask.any():
                print(f"not enough points for {state['mode']} mode (need >= {need})")
                continue
            cv2.imwrite(out, mask)
            print(f"saved {out}  ({state['mode']}, {len(pts)} points)")
            break
        elif key in (ord("q"), 27):
            print("quit without saving")
            break

    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
