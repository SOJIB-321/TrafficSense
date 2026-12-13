import glob
import os
import random
from datetime import datetime, timedelta
import cv2
import yaml
from ultralytics import YOLO
import db
from fines import speed_fine
from config import SPEED_LIMIT_KMH, EVIDENCE_DIR

N_HELMET = 8
N_PLATE = 8
LOCATION = "DATASET SAMPLE"
ALLOWLIST = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"
random.seed(11)
os.makedirs(EVIDENCE_DIR, exist_ok=True)

conn = db.get_connection()
cur = conn.cursor()


def rand_time():
    return datetime.now() - timedelta(days=random.randint(0, 6),
                                      hours=random.randint(0, 23),
                                      minutes=random.randint(0, 59))


INSERT_V = ("INSERT INTO violations (track_id, violation_type, speed_kmh, speed_limit, plate_number, "
            "ocr_confidence, frame_path, plate_crop_path, detected_at, location) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")

# ---------- helmet rows: real photos of riders without helmets ----------
names = yaml.safe_load(open("datasets/helmet/data.yaml"))["names"]
if isinstance(names, dict):
    names = [names[k] for k in sorted(names)]
no_helmet_id = names.index("rider_no_helmet")

candidates = []
for lab in glob.glob("datasets/helmet/*/labels/*.txt"):
    with open(lab) as f:
        if any(line.split()[0] == str(no_helmet_id) for line in f if line.strip()):
            base = os.path.splitext(os.path.basename(lab))[0]
            img_dir = os.path.join(os.path.dirname(os.path.dirname(lab)), "images")
            for ext in (".jpg", ".jpeg", ".png"):
                p = os.path.join(img_dir, base + ext)
                if os.path.exists(p):
                    candidates.append(p)
                    break
random.shuffle(candidates)

hmodel = YOLO("models/helmet_detector.pt")
viol_ids = [i for i, n in hmodel.names.items() if n in ("rider_no_helmet", "rider_helmet_invalid")]
made_h = 0
for img_path in candidates:
    if made_h >= N_HELMET:
        break
    img = cv2.imread(img_path)
    if img is None:
        continue
    r = hmodel(img, conf=0.4, classes=viol_ids, device="cpu", verbose=False)[0]
    if len(r.boxes) == 0:
        continue
    made_h += 1
    path = f"{EVIDENCE_DIR}/dataset_helmet_{made_h}.jpg"
    cv2.imwrite(path, r.plot())
    cur.execute(INSERT_V, (random.randint(1, 500), "HELMET", None, None, None, None,
                           path, None, rand_time(), LOCATION))
print(f"Helmet rows added: {made_h}")

# ---------- speed rows: real photos with a readable plate ----------
pfiles = []
for ext in ("jpg", "jpeg", "png"):
    pfiles += glob.glob(f"datasets/plates/*/images/*.{ext}")
random.shuffle(pfiles)

import easyocr
reader = easyocr.Reader(["en"], gpu=False)
pmodel = YOLO("models/plate_detector.pt")
seen = set()
made_p = 0
for img_path in pfiles:
    if made_p >= N_PLATE:
        break
    img = cv2.imread(img_path)
    if img is None:
        continue
    r = pmodel(img, conf=0.4, device="cpu", verbose=False)[0]
    if len(r.boxes) == 0:
        continue
    best = max(r.boxes, key=lambda b: float(b.conf[0]))
    x1, y1, x2, y2 = map(int, best.xyxy[0])
    x1, y1 = max(x1, 0), max(y1, 0)
    crop = img[y1:y2, x1:x2]
    if crop.size == 0:
        continue
    res = reader.readtext(crop, allowlist=ALLOWLIST)
    if not res:
        continue
    text = "".join(t for _, t, _ in res).upper().replace(" ", "")[:20]
    conf = sum(c for _, _, c in res) / len(res)
    if not (5 <= len(text) <= 12) or sum(ch.isdigit() for ch in text) < 3 or conf < 0.5 or text in seen:
        continue
    seen.add(text)
    made_p += 1

    ev = img.copy()
    cv2.rectangle(ev, (x1, y1), (x2, y2), (0, 255, 0), 2)
    ev_path = f"{EVIDENCE_DIR}/dataset_plate_{made_p}.jpg"
    crop_path = f"{EVIDENCE_DIR}/dataset_plate_{made_p}_crop.jpg"
    cv2.imwrite(ev_path, ev)
    cv2.imwrite(crop_path, cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))

    speed = round(SPEED_LIMIT_KMH + random.uniform(2, 55), 1)
    fine = speed_fine(speed)
    when = rand_time()
    cur.execute("INSERT IGNORE INTO vehicle_registry (plate_number, owner_name, address, vehicle_type) "
                "VALUES (%s,%s,%s,%s)", (text, f"Sample Plate Owner {made_p}", "Sample Address, Dhaka", "Car"))
    cur.execute(INSERT_V, (random.randint(1, 500), "SPEED", speed, SPEED_LIMIT_KMH, text,
                           round(conf, 2), ev_path, crop_path, when, LOCATION))
    vid = cur.lastrowid
    if fine:
        cur.execute("INSERT INTO fines (violation_id, plate_number, amount, issued_at, due_date) "
                    "VALUES (%s,%s,%s,%s,%s)",
                    (vid, text, fine[1], when, (when + timedelta(days=14)).date()))
    print(f"  plate read: {text}  (confidence {conf:.2f})  speed {speed} km/h  fine {fine[1] if fine else '-'}")
print(f"Speed rows added: {made_p}")

conn.commit()
cur.close()
conn.close()
