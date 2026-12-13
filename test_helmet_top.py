import cv2, os
from ultralytics import YOLO
model = YOLO("models/helmet_detector.pt")
cap = cv2.VideoCapture("videos/traffic_helmet.mp4")
fps = cap.get(cv2.CAP_PROP_FPS) or 25
os.makedirs("test_nohelmet", exist_ok=True)
found, n = [], 0
while True:
    ok, frame = cap.read()
    if not ok:
        break
    n += 1
    if n % 2:
        continue
    r = model.predict(frame, conf=0.10, device="cpu", verbose=False)[0]
    for b in r.boxes:
        if model.names[int(b.cls)] != "rider_no_helmet":
            continue
        x1, y1, x2, y2 = [int(v) for v in b.xyxy[0]]
        pad = 30
        crop = frame[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad].copy()
        found.append((float(b.conf), n, crop))
found.sort(key=lambda t: -t[0])
for i, (c, n, crop) in enumerate(found[:15]):
    crop = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(f"test_nohelmet/top{i+1:02d}_score{c:.2f}_t{n/fps:.1f}s.jpg", crop)
print("Total no-helmet detections:", len(found))
print("Top scores:", [round(f[0], 2) for f in found[:15]])
