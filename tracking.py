import time
import cv2
from ultralytics import YOLO

VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
COLORS = {
    "car": (0, 255, 0),
    "motorcycle": (0, 165, 255),
    "bus": (255, 0, 0),
    "truck": (0, 0, 255),
}

VIDEO_PATH = "videos/traffic1.mp4"
FRAME_WIDTH = 960
IGNORE_LEFT_RATIO = 0.35
CONFIDENCE = 0.4

# Counting line: a horizontal line at this fraction of the frame height.
# 0.6 means 60% of the way down the frame. Adjust after seeing your video.
LINE_Y_RATIO = 0.6

model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

counts = {name: 0 for name in VEHICLE_CLASSES.values()}
counted_ids = set()          # track IDs already counted
last_y = {}                  # track ID -> previous center-y position
prev_time = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    scale = FRAME_WIDTH / w
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * scale)))
    line_y = int(frame.shape[0] * LINE_Y_RATIO)

    results = model.track(
        frame,
        classes=list(VEHICLE_CLASSES),
        conf=CONFIDENCE,
        device="cpu",
        persist=True,             # keep IDs consistent across frames
        tracker="bytetrack.yaml",
        verbose=False,
    )[0]

    cv2.line(frame, (0, line_y), (frame.shape[1], line_y), (0, 255, 255), 2)

    if results.boxes.id is not None:
        for box, track_id in zip(results.boxes, results.boxes.id):
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            if (x1 + x2) / 2 < frame.shape[1] * IGNORE_LEFT_RATIO:
                continue
            label = VEHICLE_CLASSES[int(box.cls[0])]
            tid = int(track_id)
            cy = (y1 + y2) // 2

            color = (0, 255, 0)  # single color for all vehicles
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, f"{label} #{tid}", (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

            # Count when the center crosses the line going downward,
            # and only once per track ID.
            if tid in last_y:
                crossed = last_y[tid] < line_y <= cy
                if crossed and tid not in counted_ids:
                    counts[label] += 1
                    counted_ids.add(tid)
            last_y[tid] = cy

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now

    y = 25
    for name, n in counts.items():
        cv2.putText(frame, f"{name}: {n}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        y += 25
    cv2.putText(frame, f"Total: {sum(counts.values())}", (10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    y += 25
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

    cv2.imshow("TrafficSense - Counting", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
print("Final counts:", counts)

