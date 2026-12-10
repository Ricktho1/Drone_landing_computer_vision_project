import cv2
import numpy as np

def segment_hough(img, param2=30, min_r=None, max_r = None, show=False, name="dataset"):
    scale = 0.5
    resized_img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(resized_img, cv2.COLOR_BGR2GRAY)
    blur = cv2.medianBlur(gray, 5)
    h = resized_img.shape[0]
    if min_r is None:
        min_r = 0.1 * h/scale

    if max_r is None:
        max_r = 0.9 * h/scale

    circles = cv2.HoughCircles(
    blur, cv2.HOUGH_GRADIENT,
    dp=1,
    minDist=h,
    param1=100,
    param2=param2,
    minRadius=int(min_r*scale),          
    maxRadius=int(max_r*scale),
    )

    mask = np.zeros(img.shape[:2], dtype=np.uint8)

    if circles is not None:
        x, y, r = circles[0][0]/scale
        x, y, r = int(round(x)), int(round(y)), int(round(r))
        cv2.circle(mask, (x, y), r, 255, -1)

        if show:
            vis = img.copy()
            cv2.circle(vis, (x, y), r, (0, 255, 0), 3)
            isolated_ao = cv2.bitwise_and(img,img, mask=mask)
            mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
            combined = np.hstack([vis, mask_bgr, isolated_ao])
            cv2.namedWindow(name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(name, 1280,320)
            cv2.imwrite(f"figures/{name}_result.png", combined)
            cv2.imshow(name, combined)
            cv2.waitKey(0)

    return mask

if __name__ == "__main__":
    from roc_1c import iou
    # img1 = cv2.imread('../Dataset_25/Easy/images/000016.png')
    # img2 = cv2.imread("figures/own_image.jpg")
    sun = cv2.imread( '../Dataset_25/gaia/gaia1.jpg') #sun
    # mask1 = segment_hough(img1, show=True,name="dataset")
    # mask2 = segment_hough(img2, show=True, name="own image")
    mask_sun = segment_hough(sun, show=True, name="sun")
    # gt_dataset = cv2.imread('../Dataset_25/Easy/masks/000016.png', cv2.IMREAD_GRAYSCALE)
    # gt_own_image= cv2.imread('figures/own_image_mask.png', cv2.IMREAD_GRAYSCALE)
    gt_sun = cv2.imread('../Dataset_25/gaia/gaia1_mask.png', cv2.IMREAD_GRAYSCALE)
    # cv2.imshow("gt",gt)
    # print("IoU Dataset:", iou(mask1, gt_dataset))
    # print("IoU own images:", iou(mask2, gt_own_image))  
    print("IoU sun:", iou(mask_sun, gt_sun))  



