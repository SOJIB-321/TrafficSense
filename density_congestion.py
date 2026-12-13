import cv2
from collections import deque
from ultralytics import YOLO

VIDEO_PATH = "videos/density.mp4"
FRAME_WIDTH = 960
IGNORE_LEFT_RATIO = 0.0                # left side of the frame is ignored
CONFIDENCE = 0.3
VEHICLE_CLASSES = [2, 3, 5, 7]          # car, motorcycle, bus, truck
ZONE_RATIO = (0.0, 0.30, 1.0, 1.0)      # density zone as fractions: x1, y1, x2, y2
LINE_Y_RATIO = 0.60                      # counting line
HIGH_TRAFFIC_AT = 10                     # zone count >= 10 -> HIGH TRAFFIC, below 10 -> LOW TRAFFIC
SMOOTHING_FRAMES = 10

GREEN = (0, 255, 0)
CYAN = (255, 255, 0)
YELLOW = (0, 255, 255)
RED = (0, 0, 255)
WHITE = (255, 255, 255)

model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")
fps = cap.get(cv2.CAP_PROP_FPS) or 25.0

det_hist = deque(maxlen=SMOOTHING_FRAMES)
zone_hist = deque(maxlen=SMOOTHING_FRAMES)
last_y = {}
counted = set()
crossed = {"down": 0, "up": 0}
level_frames = {"LOW TRAFFIC": 0, "HIGH TRAFFIC": 0}
peak_zone = 0
frame_idx = 0


def level_of(n):
    if n >= HIGH_TRAFFIC_AT:
        return "HIGH TRAFFIC", RED
    return "LOW TRAFFIC", GREEN


while True:
    ok, frame = cap.read()
    if not ok:
        break
    frame_idx += 1
    h0, w0 = frame.shape[:2]
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h0 * FRAME_WIDTH / w0)))
    H, W = frame.shape[:2]

    zx1 = max(int(ZONE_RATIO[0] * W), int(IGNORE_LEFT_RATIO * W))
    zy1 = int(ZONE_RATIO[1] * H)
    zx2, zy2 = int(ZONE_RATIO[2] * W), int(ZONE_RATIO[3] * H)
    line_y = int(H * LINE_Y_RATIO)

    res = model.track(frame, classes=VEHICLE_CLASSES, conf=CONFIDENCE, device="cpu",
                      persist=True, tracker="bytetrack.yaml", verbose=False)[0]

    detected = 0
    in_zone = 0
    if res.boxes.id is not None:
        for box, tid in zip(res.boxes, res.boxes.id):
            tid = int(tid)
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
            if cx < W * IGNORE_LEFT_RATIO:
                continue
            detected += 1
            if zx1 <= cx <= zx2 and zy1 <= cy <= zy2:
                in_zone += 1

            if tid in last_y and tid not in counted:
                if (last_y[tid] - line_y) * (cy - line_y) < 0:
                    counted.add(tid)
                    crossed["down" if cy > last_y[tid] else "up"] += 1
            last_y[tid] = cy

            cv2.rectangle(frame, (x1, y1), (x2, y2), GREEN, 2)
            cv2.putText(frame, f"#{tid}", (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, GREEN, 1)

    det_hist.append(detected)
    zone_hist.append(in_zone)
    det_show = round(sum(det_hist) / len(det_hist))
    zone_show = round(sum(zone_hist) / len(zone_hist))
    level, level_color = level_of(zone_show)
    level_frames[level] += 1
    peak_zone = max(peak_zone, zone_show)
    total_crossed = crossed["down"] + crossed["up"]

    cv2.rectangle(frame, (zx1, zy1), (zx2, zy2), CYAN, 2)
    cv2.line(frame, (0, line_y), (W, line_y), YELLOW, 2)

    cv2.rectangle(frame, (0, 0), (330, 105), (0, 0, 0), -1)
    rows = [
        (f"Detection now: {det_show}", WHITE),
        (f"Density: {zone_show}", CYAN),
        (f"Traffic: {level}", level_color),
        (f"Total vehicle passed: {total_crossed}", YELLOW),
    ]
    for i, (text, color) in enumerate(rows):
        cv2.putText(frame, text, (10, 25 + i * 23),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    cv2.imshow("TrafficSense - Detection + Density", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()

total_frames = max(sum(level_frames.values()), 1)
print("---- Summary ----")
print(f"Video time analysed: {frame_idx / fps:.0f} s")
print(f"Peak vehicles in zone: {peak_zone}")
print(f"Vehicles passed: {crossed['down'] + crossed['up']} (down {crossed['down']}, up {crossed['up']})")
for name, n in level_frames.items():
    print(f"{name}: {100 * n / total_frames:.0f}% of the time")


