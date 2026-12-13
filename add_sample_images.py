import os
import cv2
import numpy as np
import db
from config import EVIDENCE_DIR

FONT = cv2.FONT_HERSHEY_SIMPLEX
os.makedirs(EVIDENCE_DIR, exist_ok=True)

conn = db.get_connection()
cur = conn.cursor(dictionary=True)
cur.execute("SELECT id, violation_type, speed_kmh, speed_limit, plate_number "
            "FROM violations WHERE location='SAMPLE DATA'")
rows = cur.fetchall()
upd = conn.cursor()

for r in rows:
    vtype = r["violation_type"] or "UNKNOWN"
    if vtype == "SPEED" and r["speed_kmh"] is not None:
        detail = f"{float(r['speed_kmh']):.0f} km/h (limit {float(r['speed_limit'] or 60):.0f})"
    elif vtype == "HELMET":
        detail = "Rider without helmet"
    else:
        detail = "Moving against lane direction"

    img = np.full((360, 640, 3), 60, dtype=np.uint8)
    cv2.putText(img, "SAMPLE DATA", (30, 80), FONT, 1.4, (0, 255, 255), 3)
    cv2.putText(img, vtype, (30, 150), FONT, 1.2, (255, 255, 255), 2)
    cv2.putText(img, detail, (30, 210), FONT, 0.9, (255, 255, 255), 2)
    cv2.putText(img, "Not real evidence", (30, 300), FONT, 0.8, (200, 200, 200), 2)
    frame_path = f"{EVIDENCE_DIR}/sample_{r['id']}.jpg"
    cv2.imwrite(frame_path, img)

    crop_path = None
    if r["plate_number"]:
        plate = np.full((80, 260, 3), 255, dtype=np.uint8)
        cv2.putText(plate, r["plate_number"], (10, 50), FONT, 0.9, (0, 0, 0), 2)
        cv2.putText(plate, "SAMPLE", (10, 74), FONT, 0.45, (0, 0, 255), 1)
        crop_path = f"{EVIDENCE_DIR}/sample_{r['id']}_plate.jpg"
        cv2.imwrite(crop_path, plate)

    upd.execute("UPDATE violations SET frame_path=%s, plate_crop_path=%s WHERE id=%s",
                (frame_path, crop_path, r["id"]))

conn.commit()
print(f"Added pictures to {len(rows)} sample violations.")
