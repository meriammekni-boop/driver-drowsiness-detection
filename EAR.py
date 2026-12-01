import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import numpy as np
import os
import time
import urllib.request
import socket  # Utilisation du Wi-Fi à la place de Serial

# ======= CONFIGURATION WI-FI =======
ESP32_IP = "172.20.10.8"  # Ton adresse IP Pingée
ESP32_PORT = 4210
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setblocking(0) # Ne bloque pas si on ne reçoit rien

def send_command(cmd):
    """Envoie les commandes au robot via Wi-Fi"""
    try:
        sock.sendto(cmd.encode(), (ESP32_IP, ESP32_PORT))
        print(f">>> Envoyé au Robot : {cmd}")
    except Exception as e:
        print(f"Erreur d'envoi Wi-Fi : {e}")

def receive_robot_feedback():
    """Écoute les messages (RESET ou BUTTON_HELD) venant du robot"""
    try:
        data, addr = sock.recvfrom(1024)
        return data.decode().strip()
    except:
        return None

# ======= MODÈLE MEDIAPIPE =======
model_path = "face_landmarker.task"
if not os.path.exists(model_path):
    print("Téléchargement du modèle...")
    url = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
    urllib.request.urlretrieve(url, model_path)

base_options = python.BaseOptions(model_asset_path=model_path)
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_faces=1,
)
detector = vision.FaceLandmarker.create_from_options(options)

# ======= CAMÉRA =======
os.environ["OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS"] = "0"
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

# ======= INDICES YEUX =======
LEFT_EYE  = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33,  160, 158, 133, 153, 144]

def calculate_EAR(landmarks, eye_indices, w, h):
    points = []
    for i in eye_indices:
        x = int(landmarks[i].x * w)
        y = int(landmarks[i].y * h)
        points.append((x, y))
    A = np.linalg.norm(np.array(points[1]) - np.array(points[5]))
    B = np.linalg.norm(np.array(points[2]) - np.array(points[4]))
    C = np.linalg.norm(np.array(points[0]) - np.array(points[3]))
    return (A + B) / (2.0 * C), points

# ======= FONCTION CALIBRATION (TON INTERFACE) =======
def run_calibration():
    print("\n>>> CALIBRATION — gardez les yeux OUVERTS <<<\n")
    ear_samples    = []
    calib_duration = 3.0
    calib_start    = time.time()

    while time.time() - calib_start < calib_duration:
        ret, frame = cap.read()
        if not ret: continue
        h, w, _ = frame.shape
        elapsed = time.time() - calib_start
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image  = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result    = detector.detect_for_video(mp_image, int(time.time() * 1000))

        if result.face_landmarks:
            landmarks = result.face_landmarks[0]
            ear_l, _ = calculate_EAR(landmarks, LEFT_EYE, w, h)
            ear_r, _ = calculate_EAR(landmarks, RIGHT_EYE, w, h)
            ear_samples.append((ear_l + ear_r) / 2.0)

            # --- DESSIN INTERFACE CALIBRATION ---
            progress = int((elapsed / calib_duration) * 400)
            cv2.rectangle(frame, (20, 130), (420, 155), (50, 50, 50), -1)
            cv2.rectangle(frame, (20, 130), (20 + progress, 155), (0, 165, 255), -1)
            cv2.putText(frame, "CALIBRATION - YEUX OUVERTS", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)
            cv2.putText(frame, f"EAR : {ear_samples[-1]:.3f}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        cv2.imshow("Smart Driver Detection", frame)
        cv2.waitKey(1)
    return np.mean(ear_samples) * 0.75 if ear_samples else 0.25

# ======= INITIALISATION ÉTATS =======
EAR_THRESHOLD = run_calibration()
MODE = "surveillance"
eyes_closed_start = None
current_level = 0
NIVEAU_1, NIVEAU_2, NIVEAU_3 = 3.0, 6.0, 9.0

# ======= BOUCLE PRINCIPALE =======
while True:
    ret, frame = cap.read()
    if not ret: break
    h, w, _ = frame.shape

    # 1. ÉCOUTE DU ROBOT (RETOUR WI-FI)
    msg = receive_robot_feedback()
    if msg == "RESET":
        send_command("OFF")
        current_level = 0
        eyes_closed_start = None
        if MODE == "suspendu": MODE = "surveillance"
    elif msg == "BUTTON_HELD":
        send_command("OFF")
        MODE = "suspendu"

    # 2. MODE SUSPENDU
    if MODE == "suspendu":
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, h), (50, 50, 50), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)
        cv2.putText(frame, "DETECTION SUSPENDUE", (w//2-160, h//2), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        cv2.imshow("Smart Driver Detection", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'): break
        continue

    # 3. SURVEILLANCE ACTIVE
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    result = detector.detect_for_video(mp_image, int(time.time() * 1000))

    if result.face_landmarks:
        landmarks = result.face_landmarks[0]
        eL, ptsL = calculate_EAR(landmarks, LEFT_EYE, w, h)
        eR, ptsR = calculate_EAR(landmarks, RIGHT_EYE, w, h)
        ear = (eL + eR) / 2.0

        # Dessin des points yeux (Jaune si ouvert, Rouge si fermé)
        color_pts = (0, 0, 255) if ear < EAR_THRESHOLD else (0, 255, 255)
        for pt in ptsL + ptsR: cv2.circle(frame, pt, 2, color_pts, -1)

        if ear < EAR_THRESHOLD:
            if eyes_closed_start is None: eyes_closed_start = time.time()
            duree = time.time() - eyes_closed_start
            
            # Détermination du niveau
            new_level = 0
            if duree >= NIVEAU_3: new_level = 3; msg_gui = "!!! DANGER - ARRET !!!"; color_bar = (0, 0, 180)
            elif duree >= NIVEAU_2: new_level = 2; msg_gui = "!! FEUX DE DETRESSE !!"; color_bar = (0, 0, 255)
            elif duree >= NIVEAU_1: new_level = 1; msg_gui = "! ALERTE SONORE !"; color_bar = (0, 165, 255)
            else: new_level = 0; msg_gui = f"Yeux fermes : {duree:.1f}s"; color_bar = (0, 200, 255)

            if new_level != current_level:
                current_level = new_level
                send_command(f"N{current_level}" if current_level > 0 else "OFF")

            # --- BARRE DE PROGRESSION SOMNOLENCE ---
            progress = min(int((duree / NIVEAU_3) * 400), 400)
            cv2.rectangle(frame, (20, 90), (420, 115), (50, 50, 50), -1)
            cv2.rectangle(frame, (20, 90), (20 + progress, 115), color_bar, -1)
            cv2.putText(frame, msg_gui, (20, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color_bar, 2)

            # Bordure clignotante rouge en N3
            if current_level == 3:
                if int(time.time() * 2) % 2 == 0: cv2.rectangle(frame, (0, 0), (w, h), (0, 0, 255), 12)
        else:
            if current_level > 0:
                send_command("OFF")
                current_level = 0
            eyes_closed_start = None

        # --- INFOS STATUT (HAUT DROITE) ---
        cv2.putText(frame, f"EAR G:{eL:.2f} D:{eR:.2f}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
        niveaux_couleurs = {0: (0, 255, 0), 1: (0, 165, 255), 2: (0, 0, 255), 3: (0, 0, 180)}
        niveaux_labels = {0: "OK", 1: "N1", 2: "N2", 3: "N3"}
        cv2.rectangle(frame, (w - 80, 20), (w - 10, 60), niveaux_couleurs[current_level], -1)
        cv2.putText(frame, niveaux_labels[current_level], (w - 68, 47), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

    cv2.putText(frame, "Court=reset | Long=suspension", (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)
    cv2.imshow("Smart Driver Detection", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'): break

cap.release()
cv2.destroyAllWindows()