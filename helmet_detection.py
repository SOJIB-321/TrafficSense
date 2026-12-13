import os
import csv
import time
from datetime import datetime
import cv2
from ultralytics import YOLO
from evidence import record_violation
from fines import helmet_fine

VIDEO_PATH = "videos/traffic_helmet.mp4"   # needs motorcycles with visible riders
MODEL_PATH = "models/helmet_detector.pt"
FRAME_WIDTH = 960
CONF = 0.35
CONFIRM_FRAMES = 8     # a rider must be seen this many frames before a violation counts
RED_CONF = 0.60       # a red (no helmet) box needs at least this score

HELMET_NAMES = {"rider_full_face", "rider_half_face"}
VIOLATION_NAMES = {
    "rider_no_helmet": "NO HELMET",
    "rider_helmet_invalid": "INVALID HELMET",
}

if not os.path.exists(MODEL_PATH):
    raise SystemExit(f"Missing {MODEL_PATH}. Train the helmet model first.")

model = YOLO(MODEL_PATH)
print("Model classes:", model.names)

helmet_ids = [i for i, n in model.names.items() if n in HELMET_NAMES]
violation_ids = {i: VIOLATION_NAMES[n] for i, n in model.names.items() if n in VIOLATION_NAMES}
if not violation_ids:
    raise SystemExit("No violation classes found in the model. Check model.names above.")
use_classes = helmet_ids + list(violation_ids)

os.makedirs("evidence", exist_ok=True)

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

with_ids = set()
votes = {}
violations = {}      # track id -> (timestamp, violation type, evidence file)
prev_time = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * FRAME_WIDTH / w)))
    raw = frame.copy()

    res = model.track(
        frame, classes=use_classes, conf=CONF, device="cpu",
        persist=True, tracker="bytetrack.yaml", verbose=False,
    )[0]

    if res.boxes.id is not None:
        for box, tid in zip(res.boxes, res.boxes.id):
            cls = int(box.cls[0])
            tid = int(tid)
            x1, y1, x2, y2 = map(int, box.xyxy[0])

            if cls in violation_ids:
                vtype = violation_ids[cls]
                if float(box.conf[0]) < RED_CONF:
                    continue
                votes[tid] = votes.get(tid, 0) + 1
                if votes[tid] < CONFIRM_FRAMES:
                    continue
                color = (0, 0, 255)
                label = f"#{tid} {vtype}"
                if votes[tid] >= CONFIRM_FRAMES and tid not in violations:
                    path = f"evidence/helmet_violation_{tid}.jpg"
                    cv2.imwrite(path, raw)
                    violations[tid] = (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), vtype, path)
                    try:
                        record_violation(tid, "HELMET", frame_path=path, fine=helmet_fine())
                    except Exception as e:
                        print("Database error:", e)
            else:
                with_ids.add(tid)
                color = (0, 255, 0)
                label = f"#{tid} HELMET"

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, label, (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now
    cv2.putText(frame, f"Riders with helmet: {len(with_ids)}", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    cv2.putText(frame, f"Helmet violations: {len(violations)}", (10, 50),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 75),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)

    cv2.imshow("TrafficSense - Helmet Detection", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()

with open("helmet_log.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["track_id", "detected_at", "violation_type", "evidence_file"])
    for tid, (ts, vtype, path) in sorted(violations.items()):
        writer.writerow([tid, ts, vtype, path])

print(f"Riders with helmet: {len(with_ids)}")
print(f"Helmet violations: {len(violations)}")
print("Saved helmet_log.csv and evidence photos in evidence/")



