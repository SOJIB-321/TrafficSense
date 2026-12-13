import re
import sys
import cv2
import numpy as np

video = sys.argv[1] if len(sys.argv) > 1 else "videos/traffic1.mp4"
target = sys.argv[2] if len(sys.argv) > 2 else "detection_flyover.py"

cap = cv2.VideoCapture(video)
ok, frame = cap.read()
cap.release()
if not ok:
    raise SystemExit(f"Could not read video: {video}")
h, w = frame.shape[:2]
frame = cv2.resize(frame, (960, int(h * 960 / w)))
H, W = frame.shape[:2]

pts = []


def on_mouse(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        pts.append((x, y))
    elif event == cv2.EVENT_RBUTTONDOWN and pts:
        pts.pop()


cv2.namedWindow("Pick area")
cv2.setMouseCallback("Pick area", on_mouse)
while True:
    view = frame.copy()
    for p in pts:
        cv2.circle(view, p, 5, (0, 0, 255), -1)
    if len(pts) > 1:
        cv2.polylines(view, [np.array(pts, np.int32)], len(pts) >= 3, (255, 255, 0), 2)
    cv2.putText(view, "Left-click corners | right-click = undo | Enter = save | q = quit",
                (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    cv2.imshow("Pick area", view)
    k = cv2.waitKey(30) & 0xFF
    if k in (13, 10) and len(pts) >= 3:
        break
    if k == ord("q"):
        cv2.destroyAllWindows()
        raise SystemExit("Cancelled, nothing changed.")
cv2.destroyAllWindows()

line = "ROI_RATIOS = [" + ", ".join(f"({x / W:.3f}, {y / H:.3f})" for x, y in pts) + \
       "]   # only this road area is counted"
text = open(target, encoding="utf-8").read()
if not re.search(r"(?m)^ROI_RATIOS = .*$", text):
    raise SystemExit(f"No ROI_RATIOS line found in {target}.")
text = re.sub(r"(?m)^ROI_RATIOS = .*$", lambda m: line, text)
open(target, "w", encoding="utf-8").write(text)
print("Saved to", target)
print(line)
