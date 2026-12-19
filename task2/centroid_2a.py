"""2a - Geometric centre of the AO in an image.

Three estimates from the segment_orange mask:
  1. moments  - centroid of the mask pixels: cx = m10/m00, cy = m01/m00
  2. ellipse  - cv2.fitEllipse on the whole outline
  3. robust   - least-squares circle fit (Kasa) only on outline points that are NOT on the image border

All three agree when the whole AO is visible. When the AO is cut off by the image edge, the mask
is only part of the disc: its centroid moves into the visible part, and the plain ellipse fit is
distorted by the straight cut along the border. The robust fit uses only the real outline of the
sphere, so it still finds the centre, even outside the image.
A circle (3 unknowns) is used rather than an ellipse (5 unknowns): an ellipse fitted to a partial
arc is badly constrained (on FloorG_175612 it put the centre 110-280 px off and its axes grew to
900 px), while the circle radius stays at 173-175 px in every frame.

The AO spins about a vertical axis through its centre, so the disc centre is also where the
rotation axis projects into the image (exactly so only near the image centre: under perspective a
sphere off the optical axis images as a slightly elongated ellipse whose centre is shifted outwards).

Run from inside task2/:  python centroid_2a.py   -> figures/centroid_2a.png
"""
import cv2
import numpy as np

from segment_orange import segment_orange, largest_contour, overlay
from stereo_utils import SIDE_LONG, BOTTOM_CUT, load_calib, read_frame_pair

BORDER = 3  # px; outline points this close to the image edge are the cut, not the sphere


def centre_moments(mask):
    m = cv2.moments(mask, binaryImage=True)
    return (m["m10"] / m["m00"], m["m01"] / m["m00"]) if m["m00"] else None


def outline_points(mask, drop_border=True):
    """Outline of the AO (N x 2 float); optionally without the points on the image border."""
    c = largest_contour(mask)
    if c is None:
        return np.empty((0, 2))
    pts = c.reshape(-1, 2).astype(float)
    if drop_border:
        h, w = mask.shape
        keep = ((pts[:, 0] > BORDER) & (pts[:, 0] < w - 1 - BORDER) &
                (pts[:, 1] > BORDER) & (pts[:, 1] < h - 1 - BORDER))
        pts = pts[keep]
    return pts


def _lsq_circle(pts):
    """Algebraic least-squares circle: x^2 + y^2 = 2ax + 2by + c  ->  centre (a, b), r."""
    A = np.c_[2 * pts, np.ones(len(pts))]
    a, b, c = np.linalg.lstsq(A, (pts ** 2).sum(1), rcond=None)[0]
    return np.array([a, b]), np.sqrt(c + a * a + b * b)


def fit_circle(pts, iters=4, min_tol=2.0):
    """Circle fit that ignores outline points that do not belong to the sphere.

    Fit, drop points further than max(min_tol, 3 * robust std) from the circle, refit. Needed for
    the right camera of the bottom view, where the AO's orange glow on the skylight beams joins
    the mask as thin strips and pulled the plain fit off by up to ~20 px.
    """
    keep = np.ones(len(pts), bool)
    for _ in range(iters):
        centre, r = _lsq_circle(pts[keep])
        dist = np.abs(np.linalg.norm(pts - centre, axis=1) - r)
        tol = max(min_tol, 3 * 1.4826 * np.median(dist[keep]))
        new = dist < tol
        if new.sum() < 10 or np.array_equal(new, keep):
            break
        keep = new
    return tuple(centre), r


def centre_ellipse(mask):
    pts = outline_points(mask, drop_border=False)
    if len(pts) < 5:
        return None, None
    ell = cv2.fitEllipse(pts.astype(np.float32))
    return ell[0], ell


def centre_circle(mask):
    pts = outline_points(mask, drop_border=True)
    if len(pts) < 3:
        return None, None
    return fit_circle(pts)


def all_centres(mask):
    return {
        "moments": centre_moments(mask),
        "ellipse": centre_ellipse(mask)[0],
        "robust": centre_circle(mask)[0],
    }


COLOURS = {"moments": (0, 0, 255), "ellipse": (0, 255, 255), "robust": (0, 255, 0)}


def draw(img, mask, title, pad=0):
    """pad: grey margin (px) so that a centre outside the image is still visible."""
    out = cv2.copyMakeBorder(overlay(img, mask), pad, pad, pad, pad, cv2.BORDER_CONSTANT,
                             value=(90, 90, 90))
    if pad:
        cv2.rectangle(out, (pad, pad), (pad + img.shape[1], pad + img.shape[0]), (255, 255, 255), 2)
    centre, r = centre_circle(mask)
    if centre is not None:
        cv2.circle(out, (int(centre[0]) + pad, int(centre[1]) + pad), int(r), (0, 255, 0), 3)
    for name, c in all_centres(mask).items():
        if c is not None:
            p = (int(round(c[0])) + pad, int(round(c[1])) + pad)
            cv2.drawMarker(out, p, COLOURS[name], cv2.MARKER_CROSS, 40, 4)
    y = 40
    cv2.putText(out, title, (15, y), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 3)
    for name, col in COLOURS.items():
        y += 40
        cv2.putText(out, name, (15, y), cv2.FONT_HERSHEY_SIMPLEX, 1.1, col, 3)
    return out


if __name__ == "__main__":
    calib = load_calib()
    panels = []
    for rec, idx, title in ((SIDE_LONG, 150, "Success: whole AO visible"),
                            (BOTTOM_CUT, 150, "AO cut by image edge")):
        img, _ = read_frame_pair(rec, idx, calib)
        mask = segment_orange(img)
        print(f"{rec} frame {idx}:")
        for name, c in all_centres(mask).items():
            print(f"   {name:8s} centre = ({c[0]:7.1f}, {c[1]:7.1f})")
        print(f"   circle radius = {centre_circle(mask)[1]:.1f} px")
        panels.append(cv2.resize(draw(img, mask, title, pad=200), None, fx=0.5, fy=0.5))
    cv2.imwrite("figures/centroid_2a.png", np.hstack(panels))
    print("saved figures/centroid_2a.png")
