import cv2
import numpy as np

def empty(a):
    pass

cv2.namedWindow("Trackbars")
cv2.resizeWindow("Trackbars", 640, 480)

# img = cv2.imread('../Dataset_25/Easy/images/000016.png')
img = cv2.imread('../Dataset_25/gaia/gaia1.jpg') #sun
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
cv2.createTrackbar("HUE MIN", "Trackbars", 0, 179, empty)
cv2.createTrackbar("HUE MAX", "Trackbars", 179, 179, empty)
cv2.createTrackbar("SAT MIN", "Trackbars", 0, 255, empty)
cv2.createTrackbar("SAT MAX", "Trackbars", 255, 255, empty)
cv2.createTrackbar("VAL MIN", "Trackbars", 0, 255, empty)
cv2.createTrackbar("VAL MAX", "Trackbars", 255, 255, empty)

while True:
    h_min = cv2.getTrackbarPos("HUE MIN", "Trackbars")
    h_max = cv2.getTrackbarPos("HUE MAX", "Trackbars")
    s_min = cv2.getTrackbarPos("SAT MIN", "Trackbars")
    s_max = cv2.getTrackbarPos("SAT MAX", "Trackbars")
    v_min = cv2.getTrackbarPos("VAL MIN", "Trackbars")
    v_max = cv2.getTrackbarPos("VAL MAX", "Trackbars")

    lower_hsv = np.array([h_min,s_min,v_min])
    upper_hsv = np.array([h_max,s_max,v_max])

    mask = cv2.inRange(hsv, lower_hsv, upper_hsv)
    result = cv2.bitwise_and(img, img, mask=mask)

    cv2.imshow("img",img)
    # cv2.imshow("mask", mask)
    cv2.imshow("result", result)
    
    if cv2.waitKey(1) & 0xFF == ord('q'):
        print(f"H Min : {h_min}, S Min : {s_min}, V Min {v_min}, H Max : {h_max}, S Max : {s_max}, V Max : {v_max}")
        break

cv2.destroyAllWindows