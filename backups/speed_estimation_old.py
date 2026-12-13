import time
import cv2
from ultralytics import YOLO

VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}

GREEN = (0, 255, 0)      # OpenCV uses BGR, so this is pure green
ORANGE = (0, 165, 255)   # BGR value for orange

VIDEO_PATH = "videos/traffic1.mp4"
FRAME_WIDTH = 960
IGNORE_LEFT_RATIO = 0.35
CONFIDENCE = 0.4

# The single orange speed-detection box (fractions of frame height, 0.0-1.0).
# Speed is only displayed for vehicles whose center is inside this box.
ZONE_TOP_RATIO = 0.40
ZONE_BOTTOM_RATIO = 0.85

# Two invisible measuring lines INSIDE the box. A vehicle's speed is
# calculated from the time it takes to travel from LINE1 to LINE2.
# Adjust these and REAL_DISTANCE_METERS to match your video.
LINE1_Y_RATIO = 0.45
LINE2_Y_RATIO = 0.75
REAL_DISTANCE_METERS = 20.0   # real-world distance between the two lines

# Set to True only when you want to see the measuring lines while calibrating.
SHOW_MEASURE_LINES = False

SPEED_LIMIT_KMH = 60

model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

fps_video = cap.get(cv2.CAP_PROP_FPS) or 25  # frames per second of the video file itself

line1_cross_time = {}   # track_id -> time when it crossed line 1
speeds = {}              # track_id -> computed speed (km/h)
prev_time = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    scale = FRAME_WIDTH / w
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * scale)))
    fh, fw = frame.shape[:2]

    zone_top = int(fh * ZONE_TOP_RATIO)
    zone_bottom = int(fh * ZONE_BOTTOM_RATIO)
    line1_y = int(fh * LINE1_Y_RATIO)
    line2_y = int(fh * LINE2_Y_RATIO)

    # Current video timestamp in seconds (based on frame position, not wall clock)
    video_time_s = cap.get(cv2.CAP_PROP_POS_FRAMES) / fps_video

    results = model.track(
        frame,
        classes=list(VEHICLE_CLASSES),
        conf=CONFIDENCE,
        device="cpu",
        persist=True,
        tracker="bytetrack.yaml",
        verbose=False,
    )[0]

    # One clean orange box (no extra lines inside)
    cv2.rectangle(frame, (0, zone_top), (fw - 1, zone_bottom), ORANGE, 2)
    cv2.putText(frame, "SPEED ZONE", (10, zone_top - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, ORANGE, 2)

    # Optional: show the measuring lines for calibration only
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

            # Is the vehicle's center inside the orange box?
            in_zone = zone_top <= cy <= zone_bottom

            # Crossed line 1 (start timing)
            if tid not in line1_cross_time and abs(cy - line1_y) < 6:
                line1_cross_time[tid] = video_time_s

            # Crossed line 2 (finish timing, compute speed)
            if tid in line1_cross_time and tid not in speeds and abs(cy - line2_y) < 6:
                elapsed = video_time_s - line1_cross_time[tid]
                if elapsed > 0:
                    speed_kmh = (REAL_DISTANCE_METERS / elapsed) * 3.6
                    speeds[tid] = speed_kmh

            cv2.rectangle(frame, (x1, y1), (x2, y2), GREEN, 2)

            label_text = f"{label} #{tid}"
            # Show speed ONLY while the vehicle is inside the orange box
            if in_zone and tid in speeds:
                label_text += f" {speeds[tid]:.0f} km/h"
                if speeds[tid] > SPEED_LIMIT_KMH:
                    label_text += " OVER!"
            cv2.putText(frame, label_text, (x1, max(y1 - 6, 12)),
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

if speeds:
    avg_speed = sum(speeds.values()) / len(speeds)
    over_limit = sum(1 for s in speeds.values() if s > SPEED_LIMIT_KMH)
    print(f"Vehicles measured: {len(speeds)}")
    print(f"Average speed: {avg_speed:.1f} km/h")
    print(f"Over the {SPEED_LIMIT_KMH} km/h limit: {over_limit}")
else:
    print("No vehicles completed both lines.")
