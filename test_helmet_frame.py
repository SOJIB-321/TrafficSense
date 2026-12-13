from ultralytics import YOLO
model = YOLO("models/helmet_detector.pt")
print("Classes:", model.names)
r = model.predict("test_rider.png", conf=0.05, device="cpu", verbose=False)[0]
print("Detections found:", len(r.boxes))
for b in r.boxes:
    print(model.names[int(b.cls)], round(float(b.conf), 2), [int(v) for v in b.xyxy[0]])
r.save(filename="test_rider_result.png")
print("Saved test_rider_result.png")
