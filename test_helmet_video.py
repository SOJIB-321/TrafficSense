import cv2, os
from collections import Counter
from ultralytics import YOLO
model = YOLO("models/helmet_detector.pt")
cap = cv2.VideoCapture("videos/traffic_helmet.mp4")
os.makedirs("test_nohelmet", exist_ok=True)
counts, best, saved, n = Counter(), {}, 0, 0
while True:
    ok, frame = cap.read()
    if not ok:
        break
    n += 1
    if n % 3:
        continue
    r = model.predict(frame, conf=0.05, device="cpu", verbose=False)[0]
    for b in r.boxes:
        name = model.names[int(b.cls)]
        c = float(b.conf)
        counts[name] += 1
        best[name] = max(best.get(name, 0), c)
        if name in ("rider_no_helmet", "rider_helmet_invalid") and c >= 0.15 and saved < 12:
            cv2.rectangle(frame, tuple(int(v) for v in b.xyxy[0][:2]), tuple(int(v) for v in b.xyxy[0][2:]), (0, 0, 255), 2)
            cv2.putText(frame, f"{name} {c:.2f}", (int(b.xyxy[0][0]), max(15, int(b.xyxy[0][1]) - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            cv2.imwrite(f"test_nohelmet/frame_{n}_{name}_{c:.2f}.jpg", frame)
            saved += 1
print("Frames read:", n)
print("Detections per class (conf >= 0.05):", dict(counts))
print("Best score per class:", {k: round(v, 2) for k, v in best.items()})
print("Saved", saved, "frames into test_nohelmet")
