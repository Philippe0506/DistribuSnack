import cv2
import time

from pathlib import Path
from datetime import datetime
from picamera2 import Picamera2

# ----------------------------------------
# CONFIGURATION DES DONNEES
# ----------------------------------------

categorie = input("autorise ou non_autorise : ")

if categorie not in ["autorise", "non_autorise"]:
    raise ValueError("Categorie invalide")

ensemble = input("train, validation ou test : ")

if ensemble not in ["train", "validation", "test"]:
    raise ValueError("Ensemble invalide")

nombre_photos = int(input("Nombre de photos : "))

dossier = Path(__file__).parent / "dataset"
dossier = dossier / categorie / ensemble

dossier.mkdir(parents=True, exist_ok=True)

# ----------------------------------------
# DETECTION DU VISAGE
# ----------------------------------------

detecteur = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

if detecteur.empty():
    raise RuntimeError("Detecteur introuvable")

# ----------------------------------------
# CONFIGURATION DE LA CAMERA
# ----------------------------------------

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

compteur = 0

# ----------------------------------------
# CAPTURE DES PHOTOS
# ----------------------------------------

try:
    while compteur < nombre_photos:

        image = camera.capture_array()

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

        print(f"Nombres de visages detectes : {len(visages)}")

        if len(visages) == 1:

            x, y, w, h = visages[0]

            visage = gris[y:y+h, x:x+w]

            identifiant = datetime.now().strftime(
                "%Y%m%d_%H%M%S_%f"
            )

            chemin = dossier / f"{identifiant}.jpg"

            if cv2.imwrite(str(chemin), visage):

                compteur += 1

                print(
                    f"Photo {compteur}/{nombre_photos}"
                )

        else:
            print("Un seul visage doit etre visible")

        time.sleep(1)

finally:
    camera.stop()
    camera.close()

print("Capture terminee !")