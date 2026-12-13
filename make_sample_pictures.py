import os, cv2, db
from ultralytics import YOLO

NAMES = {2: "Car", 3: "Motorcycle", 5: "Bus", 7: "Truck"}
WANT = {"Car": 10, "Motorcycle": 4, "Bus": 3, "Truck": 3}
got = {k: [] for k in WANT}
model = YOLO("yolov8n.pt")
os.makedirs("evidence", exist_ok=True)
n = 0
for vp in ["videos/traffic1.mp4", "videos/density.mp4", "videos/traffic2.mp4", "videos/traffic_helmet.mp4"]:
    if not os.path.exists(vp):
        continue
    cap = cv2.VideoCapture(vp)
    i, last = 0, -999
    while True:
        ok, f = cap.read()
        if not ok:
            break
        i += 1
        if i % 15 or i - last < 30:
            continue
        r = model.predict(f, classes=[2, 3, 5, 7], conf=0.5, device="cpu", verbose=False)[0]
        for b in r.boxes:
            t = NAMES[int(b.cls)]
            if len(got[t]) >= WANT[t]:
                continue
            x1, y1, x2, y2 = [int(v) for v in b.xyxy[0]]
            if min(x2 - x1, y2 - y1) < 70:
                continue
            pad = int(0.1 * max(x2 - x1, y2 - y1))
            crop = f[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad]
            n += 1
            path = f"evidence/sample_veh_{n}.jpg"
            cv2.imwrite(path, crop)
            got[t].append(path)
            last = i
            break
    cap.release()
print("Pictures cut:", {k: len(v) for k, v in got.items()})

lists = [[(p, "Car") for p in got["Car"]], [(p, "Bus") for p in got["Bus"]], [(p, "Truck") for p in got["Truck"]]]
pool = []
while any(lists):
    for l in lists:
        if l:
            pool.append(l.pop(0))
moto = [(p, "Motorcycle") for p in got["Motorcycle"]]

conn = db.get_connection()
cur = conn.cursor()
cur.execute("SELECT id, violation_type FROM violations WHERE location = 'SAMPLE DATA' ORDER BY id")
rows = cur.fetchall()
a = b = 0
done = 0
for rid, vt in rows:
    if vt == "HELMET":
        src, k = moto, a
        a += 1
    else:
        src, k = pool, b
        b += 1
    if not src:
        print("No picture available for row", rid)
        continue
    path, vtype = src[k % len(src)]
    cur.execute("UPDATE violations SET frame_path=%s, plate_crop_path=NULL, vehicle_type=%s WHERE id=%s",
                (path, vtype, rid))
    done += 1
conn.commit()
cur.close()
conn.close()
print("Rows updated:", done, "of", len(rows))
