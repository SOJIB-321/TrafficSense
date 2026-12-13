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

VIDEO_PATH = "videos/traffic_heavy2.mp4"
FRAME_WIDTH = 960
CONFIDENCE = 0.15

# Same zone as Week 5 — keep these matching
ZONE_RATIO = (0.55, 0.0, 1.0, 0.65)

# Congestion thresholds: vehicles in zone -> label
# Tune these after seeing typical counts for your video.
LIGHT_MAX = 5      # 0-5 vehicles in zone  = Light
MODERATE_MAX = 12  # 6-12 vehicles in zone = Moderate
                   # 13+ vehicles in zone  = Heavy

STATUS_COLORS = {
    "LIGHT": (0, 255, 0),
    "MODERATE": (0, 165, 255),
    "HEAVY": (0, 0, 255),
}

def classify(count):
    if count <= LIGHT_MAX:
        return "LIGHT"
    elif count <= MODERATE_MAX:
        return "MODERATE"
    else:
        return "HEAVY"

model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

prev_time = time.time()
status_log = []  # (timestamp_seconds, count, status)

def center_in_zone(cx, cy, zone):
    zx1, zy1, zx2, zy2 = zone
    return zx1 <= cx <= zx2 and zy1 <= cy <= zy2

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    scale = FRAME_WIDTH / w
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * scale)))
    fh, fw = frame.shape[:2]

    zx1, zy1, zx2, zy2 = ZONE_RATIO
    zone_px = (int(zx1 * fw), int(zy1 * fh), int(zx2 * fw), int(zy2 * fh))

    results = model(
        frame,
        classes=list(VEHICLE_CLASSES),
        conf=CONFIDENCE,
        device="cpu",
        verbose=False,
    )[0]

    zone_count = 0
    for box in results.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        label = VEHICLE_CLASSES[int(box.cls[0])]
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        in_zone = center_in_zone(cx, cy, zone_px)
        color = COLORS[label] if in_zone else (120, 120, 120)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        if in_zone:
            zone_count += 1

    status = classify(zone_count)
    status_color = STATUS_COLORS[status]

    cv2.rectangle(frame, (zone_px[0], zone_px[1]), (zone_px[2], zone_px[3]),
                  status_color, 2)

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now
    status_log.append((cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0, zone_count, status))

    cv2.putText(frame, f"Vehicles in zone: {zone_count}", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
    cv2.putText(frame, f"Congestion: {status}", (10, 55),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, status_color, 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 85),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

    cv2.imshow("TrafficSense - Congestion", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()

if status_log:
    from collections import Counter
    tally = Counter(s for _, _, s in status_log)
    total = len(status_log)
    print("Congestion breakdown (share of frames):")
    for level in ("LIGHT", "MODERATE", "HEAVY"):
        pct = 100 * tally.get(level, 0) / total
        print(f"  {level}: {pct:.1f}%")
