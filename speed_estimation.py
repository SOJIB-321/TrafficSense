import time
from collections import deque
import cv2
from ultralytics import YOLO

VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}

GREEN = (0, 255, 0)
ORANGE = (0, 165, 255)

VIDEO_PATH = "videos/traffic1.mp4"
FRAME_WIDTH = 960
IGNORE_LEFT_RATIO = 0.35
CONFIDENCE = 0.4

# The orange speed zone (fractions of frame height). Every vehicle inside shows its speed.
ZONE_TOP_RATIO = 0.40
ZONE_BOTTOM_RATIO = 0.85

# Calibration: these two lines are only used to convert pixels to meters.
# REAL_DISTANCE_METERS is the real distance between them on the road: MEASURE IT for real accuracy.
LINE1_Y_RATIO = 0.45
LINE2_Y_RATIO = 0.75
REAL_DISTANCE_METERS = 20.0
SHOW_MEASURE_LINES = False

SPEED_LIMIT_KMH = 60
WINDOW_FRAMES = 8        # how many recent frames each speed is based on
SMOOTH = 0.3             # lower = calmer numbers

model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

fps_video = cap.get(cv2.CAP_PROP_FPS) or 25
pos_hist = {}      # track id -> recent (video time, center y)
live_speed = {}    # track id -> smoothed speed (km/h)
zone_speed = {}    # track id -> last speed measured inside the zone
prev_time = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * FRAME_WIDTH / w)))
    fh, fw = frame.shape[:2]

    zone_top = int(fh * ZONE_TOP_RATIO)
    zone_bottom = int(fh * ZONE_BOTTOM_RATIO)
    line1_y = int(fh * LINE1_Y_RATIO)
    line2_y = int(fh * LINE2_Y_RATIO)
    m_per_px = REAL_DISTANCE_METERS / max(line2_y - line1_y, 1)

    video_time_s = cap.get(cv2.CAP_PROP_POS_FRAMES) / fps_video

    results = model.track(
        frame, classes=list(VEHICLE_CLASSES), conf=CONFIDENCE, device="cpu",
        persist=True, tracker="bytetrack.yaml", verbose=False,
    )[0]

    cv2.rectangle(frame, (0, zone_top), (fw - 1, zone_bottom), ORANGE, 2)
    cv2.putText(frame, "SPEED ZONE", (10, zone_top - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, ORANGE, 2)
    if SHOW_MEASURE_LINES:
        cv2.line(frame, (0, line1_y), (fw, line1_y), ORANGE, 1)
        cv2.line(frame, (0, line2_y), (fw, line2_y), ORANGE, 1)

    if results.boxes.id is not None:
        for box, track_id in zip(results.boxes, results.boxes.id):
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            if (x1 + x2) / 2 < frame.shape[1] * IGNORE_LEFT_RATIO:
                continue
            label = VEHICLE_CLASSES[int(box.cls[0])]
            tid = int(track_id)
            cy = (y1 + y2) // 2
            in_zone = zone_top <= cy <= zone_bottom

            # speed from the last few frames of movement
            hist = pos_hist.setdefault(tid, deque(maxlen=WINDOW_FRAMES))
            hist.append((video_time_s, cy))
            if len(hist) >= 4:
                t0, y_old = hist[0]
                t1, y_new = hist[-1]
                dt = t1 - t0
                if dt > 0:
                    raw = abs(y_new - y_old) * m_per_px / dt * 3.6
                    prev = live_speed.get(tid)
                    live_speed[tid] = raw if prev is None else (1 - SMOOTH) * prev + SMOOTH * raw

            cv2.rectangle(frame, (x1, y1), (x2, y2), GREEN, 2)
            text = f"{label} #{tid}"
            if in_zone and tid in live_speed:
                zone_speed[tid] = live_speed[tid]
                text += f" {live_speed[tid]:.0f} km/h"
                if live_speed[tid] > SPEED_LIMIT_KMH:
                    text += " OVER!"
            cv2.putText(frame, text, (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, GREEN, 2)

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now
    cv2.putText(frame, f"Speed limit: {SPEED_LIMIT_KMH} km/h", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, GREEN, 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 50),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, GREEN, 2)

    cv2.imshow("TrafficSense - Speed Estimation", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()

if zone_speed:
    vals = list(zone_speed.values())
    over = sum(1 for s in vals if s > SPEED_LIMIT_KMH)
    print(f"Vehicles measured: {len(vals)}")
    print(f"Average speed: {sum(vals) / len(vals):.1f} km/h")
    print(f"Over the {SPEED_LIMIT_KMH} km/h limit: {over}")
else:
    print("No vehicles measured in the speed zone.")


