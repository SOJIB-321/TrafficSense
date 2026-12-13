import time
from collections import deque
import cv2
from ultralytics import YOLO

VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}

VIDEO_PATH = "videos/traffic_wrongway.mp4"
FRAME_WIDTH = 960
CONFIDENCE = 0.4

HISTORY_FRAMES = 10       # movement is measured over this many recent frames
MIN_FRAMES_TO_JUDGE = 6   # a car must be tracked this long before it is judged
MIN_MOVE_PX = 5           # total vertical movement needed to decide the direction
WRONG_FRAMES_TO_FLAG = 4  # wrong readings needed before the car turns red

GREEN = (0, 255, 0)
RED = (0, 0, 255)
GRAY = (0, 255, 0)

# (left edge, right edge, expected direction): "up" = away from camera, "down" = toward camera
LANES = [
    (0.0, 0.5, "up"),
    (0.5, 1.0, "down"),
]


def get_lane(cx, frame_width):
    for (x1r, x2r, direction) in LANES:
        if x1r * frame_width <= cx <= x2r * frame_width:
            return direction
    return None


model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

history = {}
wrong_votes = {}
judged_ids = set()
wrong_way_ids = set()
prev_time = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * FRAME_WIDTH / w)))
    fh, fw = frame.shape[:2]

    for (x1r, x2r, direction) in LANES:
        lx = int(x1r * fw)
        cv2.line(frame, (lx, 0), (lx, fh), (100, 100, 100), 1)
        cv2.putText(frame, f"Lane: {'DOWN' if direction == 'down' else 'UP'}", (lx + 10, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

    results = model.track(
        frame, classes=list(VEHICLE_CLASSES), conf=CONFIDENCE, device="cpu",
        persist=True, tracker="bytetrack.yaml", verbose=False,
    )[0]

    if results.boxes.id is not None:
        for box, track_id in zip(results.boxes, results.boxes.id):
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            label = VEHICLE_CLASSES[int(box.cls[0])]
            tid = int(track_id)
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

            hist = history.setdefault(tid, deque(maxlen=HISTORY_FRAMES))
            hist.append(cy)
            expected = get_lane(cx, fw)

            if expected is not None and len(hist) >= MIN_FRAMES_TO_JUDGE:
                total = hist[-1] - hist[0]
                if abs(total) >= MIN_MOVE_PX:
                    judged_ids.add(tid)
                    moving_down = total > 0
                    wrong = (expected == "down" and not moving_down) or \
                            (expected == "up" and moving_down)
                    if wrong:
                        wrong_votes[tid] = wrong_votes.get(tid, 0) + 1
                    else:
                        wrong_votes[tid] = max(0, wrong_votes.get(tid, 0) - 1)
                    if wrong_votes[tid] >= WRONG_FRAMES_TO_FLAG:
                        wrong_way_ids.add(tid)

            if tid in wrong_way_ids:
                color, text = RED, f"{label} #{tid} WRONG-WAY"
            elif tid in judged_ids:
                color, text = GREEN, f"{label} #{tid}"
            else:
                color, text = GRAY, f"{label} #{tid}"
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, text, (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now
    cv2.putText(frame, f"Wrong-way flags: {len(wrong_way_ids)}", (10, fh - 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, RED, 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, fh - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, GREEN, 2)

    cv2.imshow("TrafficSense - Wrong-Way Detection (Per-Lane)", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
print(f"Total wrong-way vehicles flagged: {len(wrong_way_ids)}")
