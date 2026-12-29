import cv2
import pandas as pd

from pathlib import Path

# ----------------------------------------
# CONFIGURATION
# ----------------------------------------

BASE = Path(__file__).parent

donnees = []

categories = {
    "autorise": 1,
    "non_autorise": 0
}

# ----------------------------------------
# TRAITEMENT DES IMAGES
# ----------------------------------------

for categorie, label in categories.items():

    for ensemble in ["train", "validation", "test"]:

        dossier = BASE / "dataset" / categorie / ensemble

        for fichier in dossier.glob("*.jpg"):

            image = cv2.imread(
                str(fichier),
                cv2.IMREAD_GRAYSCALE
            )

            if image is None:
                print("Image illisible :", fichier)
                continue

            # Redimensionnement
            image = cv2.resize(image, (32, 32))

            # Transformation en tableau de pixels
            pixels = image.flatten()

            ligne = pixels.tolist()

            # Ajout de la sortie attendue
            ligne.append(label)

            # Ajout du type d'ensemble
            ligne.append(ensemble)

            donnees.append(ligne)

# ----------------------------------------
# CREATION DU DATAFRAME
# ----------------------------------------

colonnes = [
    f"pixel_{i}" for i in range(1024)
]

colonnes += ["autorise", "ensemble"]

df = pd.DataFrame(
    donnees,
    columns=colonnes
)

# ----------------------------------------
# CREATION DU CSV
# ----------------------------------------

df.to_csv(
    BASE / "visages.csv",
    index=False
)

print("Nombre de photos :", len(df))
print("Nombre de colonnes :", len(df.columns))

print("\nRepartition des donnees :")

print(
    df.groupby(["ensemble", "autorise"]).size()
)

print("\nFichier visages.csv cree !")