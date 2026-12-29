
import serial
import serial.tools.list_ports
import time
import threading
import sys
import math
import cv2
import mediapipe as mp
from pathlib import Path

DOSSIER_IA = Path(__file__).resolve().parent.parent / "ia"

sys.path.insert(0, str(DOSSIER_IA))

from prediction import predire_visage

from collections import deque
from picamera2 import Picamera2
from aliot.aliot_obj import AliotObj


# ==========================================
# CONFIGURATION
# ==========================================

SERIAL_PORT = "/dev/ttyACM0"
BAUDRATE = 9600

# Nombre de detections positives dans une fenetre
FENETRE_GESTES = 7
CONFIRMATIONS = 5

# Delai minimum entre deux commandes gestuelles
DELAI_COMMANDES = 0.8

distributeur = AliotObj("distributeur")

stop_event = threading.Event()
serial_lock = threading.Lock()
etat_lock = threading.Lock()

# Etat reel confirme par Arduino
etat_distributeur = None

# Configuration Face ID
face_id_autorise = False

CONFIRMATIONS_VISAGE = 3
DUREE_AUTORISATION = 15.0

derniere_detection_autorisee = 0.0

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils


# ==========================================
# COMMUNICATION ARDUINO
# ==========================================

def envoyer_commande(ser, commande, origine):
    """Envoie une commande a l'Arduino."""

    try:
        with serial_lock:

            # Les commandes d'ouverture exigent le Face ID
            if commande in ["O", "1", "2", "3", "4"]:

                autorisation_valide = (
                    face_id_autorise
                    and time.monotonic()
                    - derniere_detection_autorisee
                    < DUREE_AUTORISATION
                )

                if not autorisation_valide:
                    print("[FACE ID] Ouverture interdite")
                    return False

            ser.write(commande.encode("ascii"))
            ser.flush()

        print(
            f"[{origine}] Commande envoyee : {commande}",
            flush=True
        )

        return True

    except (serial.SerialException, OSError) as e:
        print(f"[ERREUR] Envoi Arduino : {e}")
        return False


def read_from_serial(ser):
    """Lit les messages de l'Arduino et actualise ALIVEcode."""

    global etat_distributeur

    print(f"[PYTHON] Ecoute serie : {SERIAL_PORT}")

    minimum = 1023
    maximum = 0
    total = 0
    nombre_mesures = 0

    while not stop_event.is_set():

        try:
            if ser.in_waiting > 0:

                ligne = (
                    ser.readline()
                    .decode("utf-8", errors="replace")
                    .strip()
                )

                if not ligne:
                    continue

                # Eviter de surcharger le terminal
                if not ligne.startswith("LUMIERE:"):
                    print(f"[ARDUINO] {ligne}")

                # Confirmation de l'etat du distributeur
                if ligne.startswith("ACK:"):
                    val = ligne.split(":", 1)[1].strip()
                    if val.isdigit():
                        niveau = int(val)
                        ouvert = niveau > 0

                        with etat_lock:
                            etat_distributeur = ouvert

                        distributeur.update_doc({
                            "/doc/distributeur_ouvert": ouvert,
                            "/doc/niveau_ouverture": niveau,
                            "/doc/led_verte": ouvert,
                            "/doc/led_rouge": not ouvert,
                            "/doc/buzzer": ouvert
                        })

                # Mesures de luminosite
                elif ligne.startswith("LUMIERE:"):

                    valeur_brute = ligne.split(":", 1)[1].strip()

                    if valeur_brute.isdigit():

                        luminosite = int(valeur_brute)

                        if not 0 <= luminosite <= 1023:
                            continue

                        minimum = min(minimum, luminosite)
                        maximum = max(maximum, luminosite)

                        total += luminosite
                        nombre_mesures += 1

                        distributeur.update_doc({
                            "/doc/luminosite_pct":
                                round(luminosite * 100 / 1023),

                            "/doc/led_blanche":
                                luminosite < 750,

                            "/doc/luminosite_min_pct":
                                round(minimum * 100 / 1023),

                            "/doc/luminosite_max_pct":
                                round(maximum * 100 / 1023),

                            "/doc/luminosite_moy_pct":
                                round(
                                    total * 100 /
                                    (nombre_mesures * 1023)
                                ),

                            "/doc/luminosite_pres_du_seuil":
                                abs(luminosite - 750) <= 50
                        })

            time.sleep(0.01)

        except (serial.SerialException, OSError) as e:
            print(f"[ERREUR] Communication serie : {e}")
            stop_event.set()
            break

        except Exception as e:
            print(f"[ERREUR] Lecture/ALIOT : {e}")
            time.sleep(0.2)


# ==========================================
# RECONNAISSANCE DES GESTES
# ==========================================

def distance(points, a, b):
    return math.hypot(
        points[a].x - points[b].x,
        points[a].y - points[b].y
    )


def reconnaitre_geste(points):
    """Classe le geste selon le nombre de doigts levés (0 à 4+)."""

    doigts_ouverts = 0

    doigts = [
        (8, 6),    # Index
        (12, 10),  # Majeur
        (16, 14),  # Annulaire
        (20, 18)   # Auriculaire
    ]

    for bout, articulation in doigts:
        distance_bout = distance(points, 0, bout)
        distance_articulation = distance(points, 0, articulation)

        if distance_bout > distance_articulation * 1.15:
            doigts_ouverts += 1

    etats = {
        0: "POING FERME",
        1: "1 DOIGT",
        2: "2 DOIGTS",
        3: "3 DOIGTS",
        4: "PAUME OUVERTE"
    }

    return etats.get(doigts_ouverts, "GESTE INTERMEDIAIRE")


# ==========================================
# PROGRAMME PRINCIPAL
# ==========================================

def main():

    global face_id_autorise
    global derniere_detection_autorisee

    face_id_autorise = False
    derniere_detection_autorisee = 0.0

    ser = None
    camera = None
    ser = None
    camera = None
    thread_ecoute = None
    thread_aliot = None

    stop_event.clear()

    try:
        # Connexion Arduino
        ser = serial.Serial(
            SERIAL_PORT,
            BAUDRATE,
            timeout=1
        )

        time.sleep(2)

        print("[PYTHON] Arduino connecte.")

        envoyer_commande(ser, "F", "INITIALISATION")

        # Actions ALIVEcode
        def open_distributor(data):
            envoyer_commande(ser, "O", "ALIVECODE")

        def close_distributor(data):
            envoyer_commande(ser, "F", "ALIVECODE")

        def set_distributor(data):
            if data is True:
                open_distributor(data)
            elif data is False:
                close_distributor(data)

        distributeur.on_action_recv(
            action_id="open_distributor",
            callback=open_distributor
        )

        distributeur.on_action_recv(
            action_id="close_distributor",
            callback=close_distributor
        )

        distributeur.on_action_recv(
            action_id="set_distributor",
            callback=set_distributor
        )

        # Thread de lecture Arduino
        thread_ecoute = threading.Thread(
            target=read_from_serial,
            args=(ser,),
            daemon=True
        )
        thread_ecoute.start()

        # Thread ALIOT
        thread_aliot = threading.Thread(
            target=distributeur.run,
            daemon=True
        )
        thread_aliot.start()

        # Camera Raspberry Pi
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

        print("[PYTHON] Camera active.")
        print("[PYTHON] MediaPipe actif.")
        print("[PYTHON] Appuyez sur q pour quitter.")

        historique_gestes = deque(
            maxlen=FENETRE_GESTES
        )

        dernier_geste_affiche = None
        derniere_commande_geste = None
        temps_derniere_commande = 0

        # Variables Face ID
        compteur_visage = 0
        dernier_etat_face_id = None

        with mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            model_complexity=0,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.5
        ) as hands:

            while not stop_event.is_set():

                frame = camera.capture_array()

                # ==========================================
                # RECONNAISSANCE FACIALE
                # ==========================================

                autorise, score = predire_visage(frame)

                maintenant = time.monotonic()

                with serial_lock:

                    ancien_etat = face_id_autorise

                    # Visage reconnu
                    if autorise:

                        compteur_visage += 1

                        if compteur_visage >= CONFIRMATIONS_VISAGE:

                            face_id_autorise = True

                            derniere_detection_autorisee = maintenant

                    # Visage detecte mais non autorise
                    elif score is not None:

                        compteur_visage = 0
                        face_id_autorise = False

                    # Aucun visage unique detecte
                    else:

                        compteur_visage = 0

                    # Verification de l'expiration
                    if face_id_autorise:

                        if (
                            maintenant - derniere_detection_autorisee
                            >= DUREE_AUTORISATION
                        ):

                            face_id_autorise = False

                # Fermeture automatique si l'autorisation est perdue
                if ancien_etat and not face_id_autorise:

                    envoyer_commande(ser, "F", "FACE ID")

                # Reinitialiser les gestes lors d'un changement
                if ancien_etat != face_id_autorise:

                    historique_gestes.clear()
                    derniere_commande_geste = None

                # Affichage dans le terminal
                if face_id_autorise:
                    etat_face_id = "AUTORISE"

                elif score is None:
                    etat_face_id = "AUCUN VISAGE UNIQUE"

                elif autorise:
                    etat_face_id = "VERIFICATION"

                else:
                    etat_face_id = "REFUSE"

                if etat_face_id != dernier_etat_face_id:

                    print(f"[FACE ID] {etat_face_id}")

                    dernier_etat_face_id = etat_face_id

                # Conversion pour MediaPipe
                image_rgb = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                if face_id_autorise:
                    resultat = hands.process(image_rgb)
                else:
                    resultat = None
                    historique_gestes.clear()
                    derniere_commande_geste = None

                geste = "AUCUNE MAIN"

                # Detection de la main
                if resultat and resultat.multi_hand_landmarks:

                    hand_landmarks = (
                        resultat.multi_hand_landmarks[0]
                    )

                    geste = reconnaitre_geste(
                        hand_landmarks.landmark
                    )

                    # Dessiner uniquement si une main existe
                    mp_draw.draw_landmarks(
                        frame,
                        hand_landmarks,
                        mp_hands.HAND_CONNECTIONS
                    )

                # Affichage dans le terminal
                if geste != dernier_geste_affiche:

                    print(
                        f"[MEDIAPIPE] Geste detecte : {geste}",
                        flush=True
                    )

                    distributeur.update_doc({
                        "/doc/geste_detecte": geste
                    })

                    dernier_geste_affiche = geste

                # Historique des gestes
                historique_gestes.append(geste)

                geste_confirme = None

                commandes_gestes = {
                    "POING FERME": "0",
                    "1 DOIGT": "1",
                    "2 DOIGTS": "2",
                    "3 DOIGTS": "3",
                    "PAUME OUVERTE": "4"
                }

                if len(historique_gestes) == FENETRE_GESTES:
                    for nom_geste in commandes_gestes:
                        if historique_gestes.count(nom_geste) >= CONFIRMATIONS:
                            geste_confirme = nom_geste
                            break

                # Transformer le geste en commande
                commande = commandes_gestes.get(geste_confirme)

                # Envoi avec protection contre les repetitions
                if commande is not None:

                    maintenant = time.monotonic()

                    avec_delai = (
                        maintenant - temps_derniere_commande
                        >= DELAI_COMMANDES
                    )

                    if (
                        commande != derniere_commande_geste
                        and avec_delai
                    ):

                        if envoyer_commande(
                            ser,
                            commande,
                            "GESTE"
                        ):

                            derniere_commande_geste = commande
                            temps_derniere_commande = maintenant

                # Affichage du geste
                cv2.putText(
                    frame,
                    geste,
                    (20, 45),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2
                )

                # Affichage du geste confirme
                if geste_confirme is not None:

                    cv2.putText(
                        frame,
                        f"CONFIRME : {geste_confirme}",
                        (20, 85),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        (255, 255, 0),
                        2
                    )

                # Affichage du Face ID

                couleur = (
                    (0, 255, 0)
                 if face_id_autorise
                    else (0, 0, 255)
                )

                texte_face_id = f"FACE ID : {etat_face_id}"

                if score is not None:
                    texte_face_id += f" ({score:.1%})"

                cv2.putText(
                    frame,
                    texte_face_id,
                    (20, 125),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    couleur,
                    2
                )

                cv2.imshow(
                    "Distributeur - Face ID et MediaPipe",
                    frame
                )

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    except serial.SerialException as e:

        print(f"[ERREUR] Arduino : {e}")

        print("Ports disponibles :")

        for p in serial.tools.list_ports.comports():
            print(f" - {p.device} : {p.description}")

    except KeyboardInterrupt:
        print("[PYTHON] Arret demande.")

    except Exception as e:
        print(f"[ERREUR] Programme : {e}")
        raise

    finally:

        stop_event.set()

        with serial_lock:
            face_id_autorise = False

        if ser is not None and ser.is_open:
            envoyer_commande(ser, "F", "ARRET")

        try:
            distributeur.stop()
        except Exception:
            pass

        if thread_aliot is not None:
            thread_aliot.join(timeout=2)

        if thread_ecoute is not None:
            thread_ecoute.join(timeout=1)

        if camera is not None:
            try:
                camera.stop()
                camera.close()
            except Exception:
                pass

        cv2.destroyAllWindows()

        if ser is not None and ser.is_open:
            ser.close()

        print("[PYTHON] Programme termine.")


if __name__ == "__main__":
    main()
