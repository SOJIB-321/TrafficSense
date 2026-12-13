import time
from collections import deque
import cv2
import numpy as np
from ultralytics import YOLO

VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}

VIDEO_PATH = "videos/traffic1.mp4"
FRAME_WIDTH = 960
ROI_RATIOS = [(0.58, 0.35), (0.76, 0.35), (1.00, 1.00), (0.28, 1.00)]
IGNORE_LEFT_RATIO = 0.35
CONFIDENCE = 0.4
SMOOTHING_FRAMES = 10   # how many recent frames to average over

model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

history = {name: deque(maxlen=SMOOTHING_FRAMES) for name in VEHICLE_CLASSES.values()}
prev_time = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    scale = FRAME_WIDTH / w
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * scale)))
    ROI = np.array([(int(x * frame.shape[1]), int(y * frame.shape[0])) for x, y in ROI_RATIOS], np.int32)

    results = model(
        frame, classes=list(VEHICLE_CLASSES), conf=CONFIDENCE,
        device="cpu", verbose=False,
    )[0]

    raw_counts = {name: 0 for name in VEHICLE_CLASSES.values()}

    for box in results.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        if cv2.pointPolygonTest(ROI, (float((x1 + x2) / 2), float(y2)), False) < 0:
            continue
        label = VEHICLE_CLASSES[int(box.cls[0])]
        conf = float(box.conf[0])
        raw_counts[label] += 1
        color = (0, 255, 0)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(frame, f"{label} {conf:.2f}", (x1, max(y1 - 6, 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    for name in VEHICLE_CLASSES.values():
        history[name].append(raw_counts[name])

    smoothed_counts = {
        name: round(sum(h) / len(h)) for name, h in history.items()
    }

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now

    y = 25
    for name, n in smoothed_counts.items():
        cv2.putText(frame, f"{name}: {n}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        y += 25
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

    cv2.polylines(frame, [ROI], True, (255, 255, 0), 2)
    cv2.imshow("TrafficSense - Vehicle Detection", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()


