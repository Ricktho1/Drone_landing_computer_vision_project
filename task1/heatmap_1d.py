from roc_1c import load_dataset,iou
import cv2, numpy as np, matplotlib.pyplot as plt, os
from combined_segmentation import segment_combined

def mean_iou(s,p,data):
    scores = []
    for (img,gt) in data:
        pred = segment_combined(img, blue_s_min=s,param2=p)
        scores.append(iou(pred,gt))
    return np.mean(scores)

if __name__ == "__main__":
    data = load_dataset(every=1)
    s_values = [0,25,50,75,100,125]
    p_values = [10,20,30,45,60,80]

    if os.path.exists("heatmap_grid.npy"):
        grid = np.load("heatmap_grid.npy")
    else:
        grid = np.zeros((len(p_values), len(s_values)))
        for i,p in enumerate(p_values):
            for j,s in enumerate(s_values):
                grid[i,j] = mean_iou(s,p,data)
                print(s,p,grid[i,j])

    np.save("heatmap_grid.npy",grid)

    i_best, j_best = np.unravel_index(np.argmax(grid), grid.shape)
    best_s, best_p = s_values[j_best], p_values[i_best]
    print("best:", best_s, best_p, grid[i_best, j_best])
    print("manual (75, 30):", grid[p_values.index(30), s_values.index(75)])

    plt.imshow(grid, cmap="viridis", origin="lower")
    plt.colorbar(label="mean IoU")
    plt.xticks(range(len(s_values)), s_values); plt.xlabel("blue_s_min")
    plt.yticks(range(len(p_values)), p_values); plt.ylabel("param2")

    for i in range(len(p_values)):
        for j in range(len(s_values)):
            plt.text(j, i, f"{grid[i, j]:.2f}", ha="center", va="center", color="white")
    plt.title("Combined method – mean IoU")
    plt.savefig("figures/heatmap_1d.png")
    plt.show()

    for(name,img_path,gt_path) in [("Easy16", "../Dataset_25/Dataset_25/Easy/images/000016.png", "../Dataset_25/Dataset_25/Easy/masks/000016.png"), ("Own","own_image.jpg","own_image_mask.png")]:
        img = cv2.imread(img_path)
        gt  = cv2.imread(gt_path, cv2.IMREAD_GRAYSCALE) > 127
        print(name, "manual:", iou(segment_combined(img, blue_s_min=75, param2=30), gt), "best:", iou(segment_combined(img, blue_s_min=best_s, param2=best_p), gt))