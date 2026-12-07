import cv2, numpy as np, matplotlib.pyplot as plt, os
from color_segmentation import segment_color
from hough_circles import segment_hough

root = "../Dataset_25/Dataset_25"

def load_dataset(every=5):
    data = []
    for level in ["Easy", "Medium", "Hard"]:
        files = sorted(os.listdir(f"{root}/{level}/images"))
        for file in files[::every]: #change this if you want to take the whole pic
            img = cv2.imread(f"{root}/{level}/images/{file}")
            gt = cv2.imread(f"{root}/{level}/masks/{file}", cv2.IMREAD_GRAYSCALE) > 127
            data.append((img,gt))

    return data

def rates(segment_fn, data):
    TP = FP = FN = TN = 0
    for (img,gt) in data:
        pred = segment_fn(img) > 0
        TP += np.sum(pred & gt)
        FP += np.sum(pred & ~gt)
        FN += np.sum(~pred & gt)
        TN += np.sum(~pred & ~gt)
    return TP/(TP+FN), FP/(FP+TN)

def roc_curve(make_fn, values, data):
    point = []
    for v in values:
        tpr,fpr = rates(make_fn(v),data)
        print(v,tpr,fpr,tpr-fpr)
        point.append((fpr,tpr,v))

    return point

def iou(pred, gt):
    pred, gt = pred > 0, gt > 0      
    union = np.sum(pred | gt)
    return 1.0 if union == 0 else np.sum(pred & gt) / union

def plot_curve(points, label):
    pts = [(0, 0)] + sorted((f, t) for f, t, v in points) + [(1, 1)]
    fprs = [p[0] for p in pts]
    tprs = [p[1] for p in pts]
    plt.plot(fprs, tprs, "-o", label=f"{label} (AUC={np.trapezoid(tprs, fprs):.3f})")

if __name__ == "__main__":
    data = load_dataset(every=1)
    colour_values = [0, 25, 50, 75, 100, 125, 150, 175, 200, 225, 250]
    hough_values = [5, 10, 20, 30, 40, 50, 60, 80, 100]
    colour_pts = roc_curve(lambda s: (lambda im: segment_color(im, blue_s_min=s)), colour_values,  data)
    hough_pts = roc_curve(lambda p: (lambda im:segment_hough(im, param2=p)), hough_values, data)
    np.save("roc_points.npy", {"colour": colour_pts, "hough": hough_pts})
    plot_curve(colour_pts, "Colour")
    plot_curve(hough_pts, "Hough")
    plt.plot([0, 1], [0, 1], "k--")
    plt.xlabel("FPR"); plt.ylabel("TPR"); plt.legend()
    plt.savefig("figures/roc_1c.png")
    plt.show()