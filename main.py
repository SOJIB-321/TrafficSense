import cv2
import torch
from ultralytics import YOLO

print("OpenCV:", cv2.__version__)
print("PyTorch:", torch.__version__, "| CUDA available:", torch.cuda.is_available())

model = YOLO("yolov8n.pt")   # downloads automatically on first run
print("YOLOv8 model loaded. Classes:", len(model.names))

cap = cv2.VideoCapture("videos/traffic1.mp4")
print("Video opened:", cap.isOpened())
cap.release()