import cv2
import torch
import time

from pathlib import Path
from modele import NeuralNetwork
from picamera2 import Picamera2

BASE = Path(__file__).parent

# ==========================================
# CHARGEMENT DU MODELE ENTRAINE
# ==========================================

model = NeuralNetwork()

model.load_state_dict(
    torch.load(
        BASE / "face_id.pth",
        map_location="cpu",
        weights_only=True
    )
)

model.eval()

print("[FACE ID] Modele charge !")

# ==========================================
# CONFIGURATION
# ==========================================

SEUIL = 0.90

detecteur = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

if detecteur.empty():
    raise RuntimeError("Detecteur de visage introuvable")

# ==========================================
# FONCTION DE PREDICTION
# ==========================================

def predire_visage(image):

    gris = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    visages = detecteur.detectMultiScale(
        gris,
        scaleFactor=1.05,
        minNeighbors=3,
        minSize=(30, 30)
    )

    # Refus si aucun visage ou plusieurs visages
    if len(visages) != 1:
        return False, None

    # Recuperation du visage
    x, y, w, h = visages[0]

    visage = gris[y:y+h, x:x+w]

    # Redimensionnement
    visage = cv2.resize(visage, (32, 32))

    # Normalisation des 1024 pixels
    pixels = visage.flatten() / 255.0

    # Conversion en tenseur PyTorch
    X = torch.tensor(
        pixels,
        dtype=torch.float32
    ).unsqueeze(0)

    # Prediction du reseau de neurones
    with torch.no_grad():

        prediction = model(X)

        score = torch.sigmoid(
            prediction
        ).item()

    autorise = score >= SEUIL

    return autorise, score


# ==========================================
# TEST INDEPENDANT DE L'IA
# ==========================================

if __name__ == "__main__":

    camera = Picamera2()

    camera.configure(
        camera.create_preview_configuration(
            main={
                "size": (640, 480),
                "format": "RGB888"
            }
        )
    )

    camera.start()
    time.sleep(2)

    try:

        while True:

            image = camera.capture_array()

            autorise, score = predire_visage(image)

            if score is None:
                print("Aucun visage unique detecte")

            elif autorise:
                print(f"ACCES AUTORISE : {score:.2%}")

            else:
                print(f"ACCES REFUSE : {score:.2%}")

            time.sleep(0.5)

    except KeyboardInterrupt:
        print("Arret du Face ID")

    finally:
        camera.stop()
        camera.close()