import os
import time
import cv2
from ultralytics import YOLO

VIDEO_PATH = "videos/density.mp4"
PLATE_MODEL_PATH = "models/plate_detector.pt"
FRAME_WIDTH = 960
VEHICLE_CONF = 0.4
PLATE_CONF = 0.25
VEHICLE_CLASSES = [2, 3, 5, 7]   # car, motorcycle, bus, truck

if not os.path.exists(PLATE_MODEL_PATH):
    raise SystemExit(f"Missing {PLATE_MODEL_PATH}. Train/download the plate model first.")

vehicle_model = YOLO("yolov8n.pt")
plate_model = YOLO(PLATE_MODEL_PATH)

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise SystemExit(f"Could not open video: {VIDEO_PATH}")

seen_ids = set()     # every vehicle ID tracked
plated_ids = set()   # vehicle IDs that had a plate detected inside their box
prev_time = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break

    h, w = frame.shape[:2]
    frame = cv2.resize(frame, (FRAME_WIDTH, int(h * FRAME_WIDTH / w)))

    veh = vehicle_model.track(
        frame, classes=VEHICLE_CLASSES, conf=VEHICLE_CONF, device="cpu",
        persist=True, tracker="bytetrack.yaml", verbose=False,
    )[0]
    plates = plate_model(frame, conf=PLATE_CONF, device="cpu", verbose=False)[0]

    plate_boxes = [tuple(map(int, b.xyxy[0])) for b in plates.boxes if "plate" in plate_model.names[int(b.cls[0])].lower()]

    # Draw detected plates in yellow
    for (px1, py1, px2, py2) in plate_boxes:
        cv2.rectangle(frame, (px1, py1), (px2, py2), (0, 255, 255), 2)

    if veh.boxes.id is not None:
        for box, track_id in zip(veh.boxes, veh.boxes.id):
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            tid = int(track_id)
            seen_ids.add(tid)

            # A plate belongs to this vehicle if the plate center is inside its box
            for (px1, py1, px2, py2) in plate_boxes:
                pcx, pcy = (px1 + px2) // 2, (py1 + py2) // 2
                if x1 <= pcx <= x2 and y1 <= pcy <= y2:
                    plated_ids.add(tid)
                    break

            has_plate = tid in plated_ids
            color = (0, 255, 0) if has_plate else (0, 0, 255)
            text = f"#{tid} PLATE" if has_plate else f"#{tid} NO PLATE"
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, text, (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    now = time.time()
    fps = 1 / (now - prev_time)
    prev_time = now
    without = len(seen_ids) - len(plated_ids)
    cv2.putText(frame, f"Vehicles seen: {len(seen_ids)}", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.putText(frame, f"With plate: {len(plated_ids)}", (10, 50),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    cv2.putText(frame, f"No plate detected: {without}", (10, 75),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 100),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)

    cv2.imshow("TrafficSense - Plate Detection", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
print(f"Vehicles tracked: {len(seen_ids)}")
print(f"With plate detected: {len(plated_ids)}")
print(f"No plate detected: {len(seen_ids) - len(plated_ids)}")



