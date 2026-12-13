import os
import csv
import time
from datetime import datetime
import cv2
import easyocr
from ultralytics import YOLO

VIDEO_PATH = "videos/density.mp4"
PLATE_MODEL_PATH = "models/plate_detector.pt"
FRAME_WIDTH = 960
PLATE_CONF = 0.25
OCR_EVERY_N_FRAMES = 5     # run OCR on a plate only every Nth frame (CPU is slow)
MAX_ATTEMPTS = 8           # stop re-reading a plate after this many tries
MIN_OCR_CONF = 0.4         # ignore readings below this confidence
MIN_TEXT_LEN = 4
LANGS = ["en"]             # add "bn" for Bangla plates, e.g. ["bn", "en"]
ALLOWLIST = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

if not os.path.exists(PLATE_MODEL_PATH):
    raise SystemExit(f"Missing {PLATE_MODEL_PATH}. Train the plate model first.")

plate_model = YOLO(PLATE_MODEL_PATH)
plate_class_ids = [i for i, n in plate_model.names.items() if "plate" in n.lower()]
reader = easyocr.Reader(LANGS, gpu=False)   # first run downloads OCR models

os.makedirs("evidence", exist_ok=True)

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")


def read_plate(crop):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    kwargs = {"allowlist": ALLOWLIST} if LANGS == ["en"] else {}
    results = reader.readtext(gray, detail=1, **kwargs)
    if not results:
        return "", 0.0
    results.sort(key=lambda r: r[0][0][0])          # left to right
    text = "".join(r[1] for r in results).replace(" ", "").upper()
    conf = sum(r[2] for r in results) / len(results)
    return text, conf


seen = set()
attempts = {}
best = {}            # plate id -> (text, confidence)
first_seen = {}      # plate id -> timestamp
frame_no = 0
prev_time = time.time()

while True:
    ok, orig = cap.read()
    if not ok:
        break
    frame_no += 1

    h, w = orig.shape[:2]
    scale = FRAME_WIDTH / w
    frame = cv2.resize(orig, (FRAME_WIDTH, int(h * scale)))

    res = plate_model.track(
        frame, classes=plate_class_ids, conf=PLATE_CONF, device="cpu",
        persist=True, tracker="bytetrack.yaml", verbose=False,
    )[0]

    if res.boxes.id is not None:
        for box, pid in zip(res.boxes, res.boxes.id):
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            pid = int(pid)
            if pid not in seen:
                seen.add(pid)
                first_seen[pid] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            if attempts.get(pid, 0) < MAX_ATTEMPTS and frame_no % OCR_EVERY_N_FRAMES == 0:
                # crop from the ORIGINAL frame for sharper text
                pad = 4
                ox1 = max(int(x1 / scale) - pad, 0)
                oy1 = max(int(y1 / scale) - pad, 0)
                ox2 = min(int(x2 / scale) + pad, w)
                oy2 = min(int(y2 / scale) + pad, h)
                crop = orig[oy1:oy2, ox1:ox2]
                if crop.shape[1] >= 30 and crop.shape[0] >= 10:
                    text, conf = read_plate(crop)
                    attempts[pid] = attempts.get(pid, 0) + 1
                    if len(text) >= MIN_TEXT_LEN and conf >= MIN_OCR_CONF \
                            and conf > best.get(pid, ("", 0.0))[1]:
                        best[pid] = (text, conf)
                        cv2.imwrite(f"evidence/plate_{pid}.jpg", crop)

            label = best[pid][0] if pid in best else "reading..."
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
            cv2.putText(frame, label, (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now
    cv2.putText(frame, f"Plates tracked: {len(seen)}", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.putText(frame, f"Plates read: {len(best)}", (10, 50),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 75),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)

    cv2.imshow("TrafficSense - Plate OCR", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()

with open("plates_log.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["plate_id", "plate_text", "ocr_confidence", "first_seen", "crop_file"])
    for pid, (text, conf) in sorted(best.items()):
        writer.writerow([pid, text, f"{conf:.2f}", first_seen[pid], f"evidence/plate_{pid}.jpg"])

print(f"Plates tracked: {len(seen)}")
print(f"Plates read: {len(best)}")
for pid, (text, conf) in sorted(best.items()):
    print(f"  #{pid}: {text}  (confidence {conf:.2f})")
print("Saved plates_log.csv and crops in evidence/")





