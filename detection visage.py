import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import os
import urllib.request

# Télécharger le modèle si absent
model_path = "face_landmarker.task"
if not os.path.exists(model_path):
    print("Téléchargement du modèle...")
    url = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
    urllib.request.urlretrieve(url, model_path)
    print("Modèle téléchargé !")

# Configuration en mode VIDEO (stable pour webcam)
base_options = python.BaseOptions(model_asset_path=model_path)
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,   # <-- clé du fix
    output_face_blendshapes=True,
    num_faces=1,
    min_face_detection_confidence=0.5,
    min_face_presence_confidence=0.5,
    min_tracking_confidence=0.5,
)

detector = vision.FaceLandmarker.create_from_options(options)

cap = cv2.VideoCapture(0)

# Vérifier que la caméra s'ouvre bien
if not cap.isOpened():
    print("Erreur : impossible d'ouvrir la caméra")
    exit()

print("Caméra démarrée — appuyez sur Q pour quitter")

frame_timestamp = 0

while True:
    ret, frame = cap.read()
    if not ret:
        print("Erreur lecture frame")
        break

    # Timestamp en millisecondes (obligatoire en mode VIDEO)
    frame_timestamp += 1

    # Conversion pour MediaPipe
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

    # Détection avec timestamp
    result = detector.detect_for_video(mp_image, frame_timestamp)

    if result.face_landmarks:
        h, w, _ = frame.shape

        # Dessiner tous les landmarks
        for landmark in result.face_landmarks[0]:
            x = int(landmark.x * w)
            y = int(landmark.y * h)
            cv2.circle(frame, (x, y), 1, (0, 255, 0), -1)

        cv2.putText(frame, "Visage detecte :)", (30, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
    else:
        cv2.putText(frame, "Aucun visage detecte", (30, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)

    cv2.imshow('Detection Fatigue - Phase 1', frame)

    # Quitter avec Q ou ESC
    key = cv2.waitKey(1) & 0xFF
    if key == ord('q') or key == 27:
        break

cap.release()
cv2.destroyAllWindows()
print("Programme terminé proprement")