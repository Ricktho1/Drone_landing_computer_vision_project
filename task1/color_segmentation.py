# Segmentation for earth
# blue H Min : 81, S Min : 75, V Min 95, H Max : 108, S Max : 255, V Max : 167
# white H Min : 49, S Min : 6, V Min 124, H Max : 101, S Max : 106, V Max : 218
# green H Min : 0, S Min : 7, V Min 64, H Max : 96, S Max : 66, V Max : 130
# Sun : H Min : 0, S Min : 45, V Min 114, H Max : 43, S Max : 255, V Max : 255
import cv2
import numpy as np

lower_blue = np.array([81,75,95])
upper_blue = np.array([120,255,255])

lower_white = np.array([49,6,124])
upper_white = np.array([101,106,218])

lower_green = np.array([0,7,64])
upper_green = np.array([96,66,130])

lower_sun = np.array([0,45,114])
upper_sun = np.array([43,255,255])

def segment_color(img, blue_s_min=75, roi_grow=20, show=False, name="image", ao="earth"):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    mask_blue = cv2.inRange(hsv, np.array([81, blue_s_min, 95]), upper_blue)
    mask_white = cv2.inRange(hsv, lower_white, upper_white)
    mask_green = cv2.inRange(hsv, lower_green, upper_green)
    mask_sun = cv2.inRange(hsv, lower_sun, upper_sun)

    small_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5))
    big_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(15,15))
    if ao == "earth":
        color = cv2.morphologyEx(mask_blue, cv2.MORPH_OPEN, small_kernel)
    elif ao == "sun":
        color = cv2.morphologyEx(mask_sun, cv2.MORPH_OPEN, small_kernel)
    color_closed = cv2.morphologyEx(color, cv2.MORPH_CLOSE, big_kernel)

    n, labels, stats, _ = cv2.connectedComponentsWithStats(color_closed)
    if n <= 1:
        return np.zeros_like(color_closed)
    areas = stats[1:, cv2.CC_STAT_AREA]
    ids = 1 + np.where(areas >= 0.1 * areas.max())[0] 
    blob = np.uint8(np.isin(labels, ids)) * 255
   
    contours, _ = cv2.findContours(blob, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    hull_pts = cv2.convexHull(np.vstack(contours))  
    hull = np.zeros_like(blob)
    cv2.drawContours(hull, [hull_pts], -1, 255, -1)

    k = 2*roi_grow+1
    roi = cv2.dilate(hull, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k,k)))
    if ao == "earth":
        extra = (mask_white | mask_green) & roi
    else:
        extra = np.zeros_like(roi)

    combined = hull | extra
    combined = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, big_kernel)
    contours, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    final_pts = cv2.convexHull(max(contours, key=cv2.contourArea)) 
    (x,y), radius = cv2.minEnclosingCircle(final_pts)
    center =(int(x),int(y))
    radius = int(radius)
    final = np.zeros_like(combined)
    cv2.drawContours(final, [final_pts], -1, 255, -1)        # mask (yang di-return)

    if show:
        vis = img.copy()  
        cv2.drawContours(vis, [final_pts], -1, (0, 255, 0), 3)
        isolated_ao = cv2.bitwise_and(img,img, mask=final)
        mask_bgr = cv2.cvtColor(final, cv2.COLOR_GRAY2BGR)
        combined = np.hstack([vis, mask_bgr, isolated_ao])
        cv2.namedWindow(name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(name, 1280,320)
        cv2.imwrite(f"figures/{name}_result.png", combined)
        cv2.imshow(name, combined)
        cv2.waitKey(0)

    return final

if __name__ == "__main__":
    from roc_1c import iou
    # img1 = cv2.imread('../Dataset_25/Easy/images/000016.png')
    # img2 = cv2.imread("figures/own_image.jpg")
    sun = cv2.imread( '../Dataset_25/gaia/gaia1.jpg') #sun
    # mask1 = segment_color(img1, show=True,name="dataset", ao="earth")
    # mask2 = segment_color(img2, show=True, name="own image", ao="earth")
    mask_sun = segment_color(sun, show=True, name="sun", ao="sun")
    # gt_dataset = cv2.imread('../Dataset_25/Easy/masks/000016.png', cv2.IMREAD_GRAYSCALE)
    # gt_own_image= cv2.imread('figures/own_image_mask.png', cv2.IMREAD_GRAYSCALE)
    gt_sun = cv2.imread('../Dataset_25/gaia/gaia1_mask.png', cv2.IMREAD_GRAYSCALE)
    # cv2.imshow("gt",gt)
    # print("IoU Dataset:", iou(mask1, gt_dataset))
    # print("IoU own images:", iou(mask2, gt_own_image))    
    print("IoU sun:", iou(mask_sun, gt_sun))
