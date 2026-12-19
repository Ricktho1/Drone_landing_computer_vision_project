"""Segmentation of the AO in our own recordings, where the AO is a glowing orange Sun model.

The task1 method (segment_combined) was built for the blue Earth of the Task 1 images and uses ocean
blue as its anchor. On the Sun there is no blue, so it locks onto the bluish building instead. The Sun is the only bright, saturated orange object in
the scene, so a single HSV threshold is enough, followed by keeping the largest blob.

Same interface as task1: BGR image in -> uint8 mask out (0 = background, 255 = AO).

Run from inside task2/:  python segment_orange.py   -> figures/segment_sun.png
"""
import cv2
import numpy as np

H_LO, H_HI = 5, 35      # orange/yellow hue (OpenCV hue is 0-179)
S_MIN = 35              # rejects grey/white walls and lights. 80 missed the pale yellow rim on the
                        # lit side of the AO (S ~45-80) and shrank it by ~3 %; 35-25 change nothing more
V_MIN = 120             # rejects the dark building


def segment_orange(img, h_lo=H_LO, h_hi=H_HI, s_min=S_MIN, v_min=V_MIN):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = cv2.inRange(hsv, (h_lo, s_min, v_min), (h_hi, 255, 255))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))     # remove specks
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))  # join across dark streaks
    # Cut off thin strips: in the bottom view the AO's orange glow on the skylight beams joins the
    # blob (right camera). Without this the right-camera centre jittered by ~3 px (=> ~1.5 m of
    # stereo depth noise at 26 m); with it, 0.06 px. The 340-470 px wide disc is unaffected.
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
    contour = largest_contour(m)
    mask = np.zeros_like(m)
    if contour is not None:
        cv2.drawContours(mask, [contour], -1, 255, cv2.FILLED)            # fill holes (dark spots)
    return mask


def largest_contour(mask):
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return max(cs, key=cv2.contourArea) if cs else None


def overlay(img, mask, colour=(255, 0, 255)):
    out = img.copy()
    sel = mask > 0
    out[sel] = (0.5 * out[sel] + 0.5 * np.array(colour)).astype(np.uint8)
    return out


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "../task1")
    from combined_segmentation import segment_combined
    from stereo_utils import SIDE_LONG, BOTTOM_LONG, read_frame_pair

    rows = []
    for rec in (SIDE_LONG, BOTTOM_LONG):
        img, _ = read_frame_pair(rec, 150)
        old, new = segment_combined(img), segment_orange(img)
        print(f"{rec}: task1 combined covers {np.mean(old > 0):.1%} of the image, "
              f"segment_orange {np.mean(new > 0):.1%}")
        a, b = overlay(img, old, (0, 255, 0)), overlay(img, new)
        for im, text, col in ((a, "Earth method (Task 1)", (0, 0, 255)),
                              (b, "Sun method", (0, 200, 0))):
            cv2.rectangle(im, (0, 0), (im.shape[1], 70), (0, 0, 0), -1)
            cv2.putText(im, text, (15, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, col, 4)
            cv2.putText(im, rec, (15, im.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 3)
        row = np.hstack([a, np.full((img.shape[0], 20, 3), 255, np.uint8), b])
        rows.append(cv2.resize(row, None, fx=0.5, fy=0.5))
    cv2.imwrite("figures/segment_sun.png", np.vstack(rows))
    print("saved figures/segment_sun.png")
