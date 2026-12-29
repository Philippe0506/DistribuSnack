# DistribuSnack

## Présentation

DistribuSnack est un projet de distributeur automatique intelligent développé en Python. Il combine la reconnaissance faciale et la reconnaissance gestuelle afin de permettre l'interaction avec le distributeur.

Le projet utilise un modèle d'intelligence artificielle développé avec PyTorch pour identifier les utilisateurs autorisés, ainsi que MediaPipe pour la détection des gestes.

## Technologies utilisées

- **Python** – Langage principal.
- **OpenCV** – Traitement d'images et détection de visages.
- **MediaPipe** – Détection et reconnaissance des gestes.
- **PyTorch** – Création et utilisation du modèle de reconnaissance faciale.
- **Pandas** – Préparation et manipulation des données.
- **Scikit-learn** – Évaluation du modèle.
- **Matplotlib** – Visualisation des résultats.
- **PySerial** – Communication série.
- **ALIOT** – Communication avec la plateforme IoT ALIVEcode.

## Structure du projet

```text
IOT_aliot_project_Distributor/
│
├── config.ini
│
├── distributeur/
│   ├── distributeur.py
│   ├── distributeur_avant_face_id.py
│   ├── distributeur_avant_ia.py
│   ├── distributeur_backup.py
│   ├── test_connexion.py
│   └── test_projet.py
│
├── ia/
│   ├── capture.py
│   ├── preparation.py
│   ├── entrainement.py
│   ├── modele.py
│   ├── prediction.py
│   ├── face_id.pth
│   ├── visages.csv
│   └── dataset/
│
└── affichage_arduino_2/
    └── affichage_arduino_2.ino
```

## Prérequis

- Python 3.
- Un environnement compatible avec les bibliothèques utilisées, notamment `Picamera2`.
- Les dépendances Python du projet.

## Installation

1. **Cloner le dépôt :**

   ```bash
   git clone URL_DU_DEPOT
   ```

2. **Accéder au dossier du projet :**

   ```bash
   cd IOT_aliot_project_Distributor
   ```

3. **Créer un environnement virtuel :**

   ```bash
   python -m venv venv
   ```

4. **Activer l'environnement virtuel :**

   - **Windows :**
     ```bash
     venv\Scripts\activate
     ```
   - **Linux / macOS :**
     ```bash
     source venv/bin/activate
     ```

5. **Installer les dépendances :**

   ```bash
   pip install pyserial opencv-python mediapipe torch pandas scikit-learn matplotlib
   ```

> **Remarque :** `Picamera2` nécessite une installation compatible avec l'environnement Raspberry Pi. La bibliothèque `ALIOT` doit également être disponible pour utiliser les fonctionnalités de communication avec ALIVEcode.

## Exécution

Le programme principal se trouve dans le dossier `distributeur`.

Pour lancer le programme :

```bash
python distributeur/distributeur.py
```

Le modèle Face ID préalablement entraîné est chargé depuis `ia/face_id.pth`.
