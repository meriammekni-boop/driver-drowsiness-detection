import os, sys
import cv2
import yaml
from ultralytics.utils.checks import check_yaml
from ultralytics import YOLO

VIDEO = sys.argv[1]
START = float(sys.argv[2]) if len(sys.argv) > 2 else 0  # start time in seconds

# BoT-SORT settings: keep lost players 3 s and compare their appearance
with open(check_yaml("botsort.yaml")) as f:
    cfg = yaml.safe_load(f)
cfg.update(track_buffer=90, with_reid=True)
with open("botsort_reid.yaml", "w") as f:
    yaml.safe_dump(cfg, f)

model = YOLO("yolov8m.pt")
cap = cv2.VideoCapture(VIDEO)
assert cap.isOpened(), "Cannot open video"
fps = cap.get(cv2.CAP_PROP_FPS) or 25
cap.set(cv2.CAP_PROP_POS_FRAMES, int(START * fps))
os.makedirs("frames_v2", exist_ok=True)
out = None

for i in range(int(10 * fps)):  # 10 seconds
    ok, frame = cap.read()
    if not ok:
        break
    r = model.track(frame, persist=True, classes=[0], imgsz=1280,
                    tracker="botsort_reid.yaml", verbose=False)[0]
    img = r.plot(conf=False)  # boxes and track IDs
    cv2.putText(img, f"frame {i}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
    if out is None:
        h, w = img.shape[:2]
        out = cv2.VideoWriter("tracked_v2.mp4", cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    out.write(img)
    cv2.imwrite(f"frames_v2/{i:04d}.jpg", img)

assert out is not None, "No frames read: check the start time"
out.release()
print("Done: tracked_v2.mp4 and the frames_v2 folder")