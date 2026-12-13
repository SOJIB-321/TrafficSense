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

VIDEO_PATH = "videos/traffic_wrongway.mp4"
FRAME_WIDTH = 960
CONFIDENCE = 0.4
WRONG_WAY_MIN_DELTA = 4   # pixels of vertical movement per frame needed to judge direction

# Define lanes as (x1_ratio, x2_ratio, expected_direction).
# x1_ratio/x2_ratio: left/right edges of the lane, as fractions of frame width (0.0-1.0)
# expected_direction: "down" (normal flow = top -> bottom) or "up" (bottom -> top)
#
# Default: left half of frame = one lane, right half = the other.
# ADJUST these after seeing your video so each lane box actually
# covers one real lane/direction of traffic.
LANES = [
    (0.0, 0.5, "up"),     # left lane: traffic normally moves up (away from camera)
    (0.5, 1.0, "down"),   # right lane: traffic normally moves down (toward camera)
]

def get_lane(cx, frame_width):
    for (x1r, x2r, direction) in LANES:
        if x1r * frame_width <= cx <= x2r * frame_width:
            return direction
    return None  # outside all defined lanes

model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

last_y = {}
wrong_way_ids = set()
prev_time = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    scale = FRAME_WIDTH / w
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * scale)))
    fh, fw = frame.shape[:2]

    # Draw lane boundaries for visual reference
    for (x1r, x2r, direction) in LANES:
        x1, x2 = int(x1r * fw), int(x2r * fw)
        cv2.line(frame, (x1, 0), (x1, fh), (100, 100, 100), 1)
        arrow = "DOWN" if direction == "down" else "UP"
        cv2.putText(frame, f"Lane: {arrow}", (x1 + 10, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

    results = model.track(
        frame,
        classes=list(VEHICLE_CLASSES),
        conf=CONFIDENCE,
        device="cpu",
        persist=True,
        tracker="bytetrack.yaml",
        verbose=False,
    )[0]

    if results.boxes.id is not None:
        for box, track_id in zip(results.boxes, results.boxes.id):
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            label = VEHICLE_CLASSES[int(box.cls[0])]
            tid = int(track_id)
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

            expected = get_lane(cx, fw)
            is_wrong_way = False

            if tid in last_y and expected is not None:
                delta = cy - last_y[tid]
                if abs(delta) >= WRONG_WAY_MIN_DELTA:
                    moving_down = delta > 0
                    if expected == "down" and not moving_down:
                        is_wrong_way = True
                    elif expected == "up" and moving_down:
                        is_wrong_way = True
                    if is_wrong_way:
                        wrong_way_ids.add(tid)
            last_y[tid] = cy

            flagged = tid in wrong_way_ids
            color = (0, 0, 255) if flagged else COLORS[label]
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            text = f"{label} #{tid}"
            if flagged:
                text += " WRONG-WAY"
            cv2.putText(frame, text, (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now
    cv2.putText(frame, f"Wrong-way flags: {len(wrong_way_ids)}", (10, fh - 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, fh - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

    cv2.imshow("TrafficSense - Wrong-Way Detection (Per-Lane)", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
print(f"Total wrong-way vehicles flagged: {len(wrong_way_ids)}")
