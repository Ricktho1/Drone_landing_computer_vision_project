import cv2, numpy as np
from combined_segmentation import segment_combined
from roc_1c import iou

images = [("figures/own_image.jpg", "figures/own_image_mask.png"),
          ("../Dataset_25/Easy/images/000036.png", "../Dataset_25/Easy/masks/000036.png")]
params = [("Manual", 75, 30), ("Best", 100, 20)]

rows = []
for img_path, gt_path in images:
    img = cv2.imread(img_path)
    gt = np.uint8(cv2.imread(gt_path, cv2.IMREAD_GRAYSCALE) > 127) * 255
    panels = []
    for name, s, p in params:
        mask = segment_combined(img, blue_s_min=s, param2=p)
        vis = img.copy()
        for m, colour in [(gt, (0, 0, 255)), (mask, (0, 255, 0))]:   # red = GT, green = prediction
            contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(vis, contours, -1, colour, 4)
        label = f"{name} (s={s}, p={p}): IoU {iou(mask, gt):.3f}"
        cv2.rectangle(vis, (0, 0), (vis.shape[1], 70), (0, 0, 0), -1)
        cv2.putText(vis, label, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (255, 255, 255), 3)
        panels.append(cv2.resize(vis, (960, 600)))
        print(img_path, label)
    rows.append(np.hstack(panels))

cv2.imwrite("figures/compare_1d.png", np.vstack(rows))