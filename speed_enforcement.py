import os
import cv2
from ultralytics import YOLO
from config import SPEED_LIMIT_KMH, EVIDENCE_DIR
from fines import speed_fine
from evidence import record_violation

VIDEO_PATH = "videos/traffic1.mp4"
FRAME_WIDTH = 960
IGNORE_LEFT_RATIO = 0.35        # left side of the frame is ignored
LINE1_Y_RATIO = 0.45
LINE2_Y_RATIO = 0.75
REAL_DISTANCE_METERS = 20.0     # distance between the two lines: MUST be measured for real accuracy
VEHICLE_CLASSES = [2, 3, 5, 7]  # car, motorcycle, bus, truck
PLATE_MODEL = "models/plate_detector.pt"
ALLOWLIST = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"
GREEN, RED, YELLOW = (0, 255, 0), (0, 0, 255), (0, 255, 255)

os.makedirs(EVIDENCE_DIR, exist_ok=True)
model = YOLO("yolov8n.pt")
reader = None
plate_model = None


def read_plate(vehicle_crop):
    """Find the plate inside the vehicle crop and OCR it. Returns (text, confidence, region)."""
    global reader, plate_model
    if reader is None:
        import easyocr
        reader = easyocr.Reader(["en"], gpu=False)
    h = vehicle_crop.shape[0]
    region = vehicle_crop[h // 2:, :]          # fallback: lower half of the vehicle
    if os.path.exists(PLATE_MODEL):
        if plate_model is None:
            plate_model = YOLO(PLATE_MODEL)
        r = plate_model(vehicle_crop, conf=0.25, device="cpu", verbose=False)[0]
        if len(r.boxes):
            best = max(r.boxes, key=lambda b: float(b.conf[0]))
            x1, y1, x2, y2 = map(int, best.xyxy[0])
            region = vehicle_crop[y1:y2, x1:x2]
    if region.size == 0:
        return None, 0.0, None
    results = reader.readtext(region, allowlist=ALLOWLIST)
    if not results:
        return None, 0.0, region
    text = "".join(t for _, t, _ in results).upper().replace(" ", "")
    conf = sum(c for _, _, c in results) / len(results)
    return text, float(conf), region


cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")
fps = cap.get(cv2.CAP_PROP_FPS) or 25.0

last_y, first_cross, speeds, done = {}, {}, {}, set()
violators = set()
frame_idx = 0

while True:
    ok, orig = cap.read()
    if not ok:
        break
    frame_idx += 1
    oh, ow = orig.shape[:2]
    frame = cv2.resize(orig, (FRAME_WIDTH, int(oh * FRAME_WIDTH / ow)))
    scale = ow / FRAME_WIDTH
    H, W = frame.shape[:2]
    lines = {1: int(H * LINE1_Y_RATIO), 2: int(H * LINE2_Y_RATIO)}

    res = model.track(frame, classes=VEHICLE_CLASSES, conf=0.3, device="cpu",
                      persist=True, tracker="bytetrack.yaml", verbose=False)[0]

    if res.boxes.id is not None:
        for box, tid in zip(res.boxes, res.boxes.id):
            tid = int(tid)
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            if (x1 + x2) / 2 < W * IGNORE_LEFT_RATIO:
                continue
            cy = (y1 + y2) // 2

            if tid in last_y:
                for line_no, ly in lines.items():
                    if (last_y[tid] - ly) * (cy - ly) < 0:
                        if tid not in first_cross:
                            first_cross[tid] = (line_no, frame_idx)
                        elif first_cross[tid][0] != line_no and tid not in done:
                            dt = (frame_idx - first_cross[tid][1]) / fps
                            done.add(tid)
                            if dt > 0:
                                speed = REAL_DISTANCE_METERS / dt * 3.6
                                if 5 <= speed <= 250:
                                    speeds[tid] = speed
                                    fine = speed_fine(speed)
                                    if fine:
                                        violators.add(tid)
                                        ox1, oy1 = max(int(x1 * scale), 0), max(int(y1 * scale), 0)
                                        ox2, oy2 = min(int(x2 * scale), ow), min(int(y2 * scale), oh)
                                        ev = orig.copy()
                                        cv2.rectangle(ev, (ox1, oy1), (ox2, oy2), RED, 3)
                                        cv2.putText(ev, f"{speed:.0f} km/h (limit {SPEED_LIMIT_KMH})",
                                                    (ox1, max(oy1 - 10, 20)), cv2.FONT_HERSHEY_SIMPLEX,
                                                    1.0, RED, 3)
                                        frame_path = f"{EVIDENCE_DIR}/speed_{tid}.jpg"
                                        cv2.imwrite(frame_path, ev)
                                        plate, pconf, region = read_plate(orig[oy1:oy2, ox1:ox2])
                                        crop_path = None
                                        if region is not None and region.size:
                                            crop_path = f"{EVIDENCE_DIR}/speed_{tid}_plate.jpg"
                                            cv2.imwrite(crop_path, region)
                                        try:
                                            vid = record_violation(
                                                tid, "SPEED", plate=plate, ocr_conf=pconf,
                                                frame_path=frame_path, crop_path=crop_path,
                                                speed=round(speed, 1), limit=SPEED_LIMIT_KMH, fine=fine)
                                        except Exception as e:
                                            vid = f"DB error: {e}"
                                        print(f"VIOLATION track {tid}: {speed:.0f} km/h | plate={plate} "
                                              f"| fine={fine[1]} ({fine[0]}) | saved: {vid}")
            last_y[tid] = cy

            color = RED if tid in violators else GREEN
            label = f"#{tid}"
            if tid in speeds:
                label += f" {speeds[tid]:.0f} km/h"
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, label, (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    for ly in lines.values():
        cv2.line(frame, (0, ly), (W, ly), YELLOW, 2)
    cv2.putText(frame, f"Limit: {SPEED_LIMIT_KMH} km/h", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, YELLOW, 2)
    cv2.putText(frame, f"Measured: {len(speeds)}", (10, 50),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, GREEN, 2)
    cv2.putText(frame, f"Violations: {len(violators)}", (10, 75),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, RED, 2)

    cv2.imshow("TrafficSense - Speed Enforcement", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
print(f"Measured {len(speeds)} vehicles, {len(violators)} violations saved.")


