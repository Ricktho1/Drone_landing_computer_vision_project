import cv2
import numpy as np
from color_segmentation import segment_color
from hough_circles import segment_hough

def segment_combined(img, blue_s_min=75, param2=30, tol=0.3, band=0.08, show=False, name="Combined", ao="earth"):
    cmask = segment_color(img, blue_s_min=blue_s_min, ao=ao)
    if cmask.any() == False:
        return segment_hough(img, param2=param2)

    contours, _ = cv2.findContours(cmask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    (cx,cy), r = cv2.minEnclosingCircle(max(contours,key=cv2.contourArea))
    (cx,cy), r = (int(round(cx)), int(round(cy))), int(round(r))

    R = r * (1 + tol + 0.3)
    x0, y0 = int(max(0, cx - R)), int(max(0, cy - R))
    x1, y1 = int(min(img.shape[1],cx+R)), int(min(img.shape[0], cy+R))
    crop = img[y0:y1,x0:x1]
    mask_crop = segment_hough(crop, param2=param2, min_r=r*(1-tol), max_r=r*(1+tol))

    if not mask_crop.any():
        return cmask

    mask = np.zeros(img.shape[:2], dtype=np.uint8)
    mask[y0:y1,x0:x1] = mask_crop

    union = mask | cmask
    contours, _ = cv2.findContours(union, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(contours, key=cv2.contourArea)
    mask = np.zeros_like(union)
    if len(c) >= 5:                              
        cv2.ellipse(mask, cv2.fitEllipse(c), 255, -1)
    else:
        mask = union
    mask = grabcut_refine(img, mask, band=band) 

    if show:
        vis = img.copy()
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        isolated_ao = cv2.bitwise_and(img,img, mask=mask)
        cv2.drawContours(vis, contours, -1, (0, 255, 0), 3)
        mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
        combined = np.hstack([vis, mask_bgr, isolated_ao])
        cv2.namedWindow(name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(name, 1280,320)
        cv2.imwrite(f"figures/{name}_result.png", combined)
        cv2.imshow(name, combined)
        cv2.waitKey(0)

    return mask

def grabcut_refine(img, mask, band=0.08, iters=3):
    #refine color segmenatation and hough circle with grabcut for its sides error
    if not mask.any():
        return mask
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    (_, _), r = cv2.minEnclosingCircle(max(contours, key=cv2.contourArea))
    s = int(band * r)                                    # uncertainty band ~8% of radius
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * s + 1, 2 * s + 1))

    # 4 zones: sure background / probably background / probably AO / sure AO
    gc = np.full(mask.shape, cv2.GC_BGD, np.uint8)
    gc[cv2.dilate(mask, k) > 0] = cv2.GC_PR_BGD
    gc[mask > 0] = cv2.GC_PR_FGD
    gc[cv2.erode(mask, k) > 0] = cv2.GC_FGD

    # run at half size for speed
    scale = 0.5
    small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gc_small = cv2.resize(gc, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(small, gc_small, None, bgd, fgd, iters, cv2.GC_INIT_WITH_MASK)

    out = np.uint8((gc_small == cv2.GC_FGD) | (gc_small == cv2.GC_PR_FGD)) * 255
    out = cv2.resize(out, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)

    # keep the round shape: ellipse fit to the GrabCut result
    contours, _ = cv2.findContours(out, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return mask
    c = max(contours, key=cv2.contourArea)
    if len(c) < 5:
        return mask
    refined = np.zeros_like(mask)
    cv2.ellipse(refined, cv2.fitEllipse(c), 255, -1)
    return refined

if __name__ == "__main__":
    from roc_1c import iou
    # img1 = cv2.imread('../Dataset_25/Easy/images/000016.png')
    # img2 = cv2.imread("figures/own_image.jpg")
    sun = cv2.imread( '../Dataset_25/gaia/gaia1.jpg') #sun
    # mask1 = segment_combined(img1, show=True,name="dataset", ao="earth")
    # mask2 = segment_combined(img2, show=True, name="own image", ao="earth")
    sun_mask = segment_combined(cv2.imread('../Dataset_25/gaia/gaia1.jpg'), show=True, name="sun", ao="sun")
    # gt_dataset = cv2.imread('../Dataset_25/Easy/masks/000016.png', cv2.IMREAD_GRAYSCALE)
    # gt_own_image= cv2.imread('figures/own_image_mask.png', cv2.IMREAD_GRAYSCALE)
    gt_sun = cv2.imread('../Dataset_25/gaia/gaia1_mask.png', cv2.IMREAD_GRAYSCALE)
    # cv2.imshow("gt",gt)
    # print("IoU Dataset:", iou(mask1, gt_dataset))
    # print("IoU own images:", iou(mask2, gt_own_image))    
    print("IoU sun:", iou(sun_mask, gt_sun))
    