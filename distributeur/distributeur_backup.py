import serial
import serial.tools.list_ports
import time
import threading
import sys
import cv2  # Importation d'OpenCV pour la webcam

from aliot.aliot_obj import AliotObj
distributeur = AliotObj("distributeur")

# --- Configuration du port série ---
SERIAL_PORT = '/dev/ttyACM0'
BAUDRATE = 9600

# Variable de contrôle pour arrêter proprement les threads
stop_event = threading.Event()

def read_from_serial(ser):
    """Boucle exécutée en tâche de fond pour lire et afficher le flux série de l'Arduino."""
    print(f"[PYTHON] Écoute active sur {SERIAL_PORT} à {BAUDRATE} bauds...")
    print("-" * 50)
    
    ser.reset_input_buffer()

    minimum = 1023
    maximum = 0
    total = 0
    nombre_mesures = 0
    
    while not stop_event.is_set():
        try:
            if ser.in_waiting > 0:
                ligne_brute = ser.readline().decode('utf-8', errors='replace').strip()
                if ligne_brute:
                    print(f"[ARDUINO] {ligne_brute}")

                    if ligne_brute in ("ACK:OUVERT", "ACK:FERME"):
                        ouvert = ligne_brute == "ACK:OUVERT"
                        distributeur.update_doc({
                            "/doc/distributeur_ouvert": ouvert,
                            "/doc/led_verte": ouvert,
                            "/doc/led_rouge": not ouvert,
                            "/doc/buzzer": ouvert
                        })

                    elif ligne_brute.startswith("LUMIERE:"):
                        valeur_brute = ligne_brute.split(":", 1)[1].strip()

                        if valeur_brute.isdigit():
                            luminosite = int(valeur_brute)
                            minimum = min(minimum, luminosite)
                            maximum = max(maximum, luminosite)
                            total += luminosite
                            nombre_mesures += 1

                            distributeur.update_doc({
                                "/doc/luminosite_pct": round(luminosite * 100 / 1023),
                                "/doc/led_blanche": luminosite < 750,
                                "/doc/luminosite_min_pct": round(minimum * 100 / 1023),
                                "/doc/luminosite_max_pct": round(maximum * 100 / 1023),
                                "/doc/luminosite_moy_pct": round(
                                    total * 100 / (nombre_mesures * 1023)
                                ),
                                "/doc/luminosite_pres_du_seuil": abs(luminosite - 750) <= 50,
                            })
                        
            time.sleep(0.01)
        except (serial.SerialException, OSError) as e:
            print(f"\n[ERREUR] Problème de communication série : {e}")
            break


def main():
    try:
        ser = serial.Serial(SERIAL_PORT, BAUDRATE, timeout=1)
        time.sleep(2) 

        def open_distributor(data):
            print("Action reçue : ouvrir le distributeur")
            ser.write(b"O")


        def close_distributor(data):
            print("Action reçue : fermer le distributeur")
            ser.write(b"F")
        
         # Délai indispensable : l'ouverture du port série redémarre l'Arduino
    except serial.SerialException:
        print(f"[ERREUR] Impossible d'ouvrir le port {SERIAL_PORT}.")
        print("Ports COM actuellement disponibles :")
        for p in serial.tools.list_ports.comports():
            print(f" - {p.device} : {p.description}")
        sys.exit(1)

    # Lancement du thread d'écoute de l'Arduino en arrière-plan
    thread_ecoute = threading.Thread(target=read_from_serial, args=(ser,), daemon=True)
    thread_ecoute.start()

    # --- Initialisation de la Webcam ---
    # 0 correspond généralement à la webcam intégrée par défaut
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        
        print("[ERREUR] Impossible d'accéder à la webcam.")
        ser.close()
        sys.exit(1)

    distributeur.on_action_recv(
            action_id="open_distributor",
            callback= open_distributor,
        )

    distributeur.on_action_recv(
            action_id="close_distributor",
            callback= close_distributor,
        )

    def set_distributor(data):
        if data is True:
            open_distributor(data)
        elif data is False:
            close_distributor(data)

    distributeur.on_action_recv(
        action_id="set_distributor",
        callback=set_distributor,
    )

    thread_aliot = threading.Thread(target=distributeur.run, daemon=True)
    thread_aliot.start()

    print("\n[PYTHON] Webcam active. Cliquez sur la fenêtre vidéo et appuyez sur la touche 'q' pour quitter.\n")

    try:
        while True:
            # 1. Capture d'une image depuis la webcam
            ret, frame = cap.read()
            if not ret:
                print("[ERREUR] Échec de la capture vidéo.")
                break

            # --- Zone de traitement d'image (Optionnel pour plus tard) ---
            # C'est ici que vous pourrez analyser 'frame' (détection de visage, mouvement, etc.)
            # et utiliser par exemple : ser.write(b'1') pour envoyer un ordre à l'Arduino.

            # 2. Affichage du flux de la webcam en temps réel
            cv2.imshow("Webcam - Projet Arduino", frame)

            # Quitter la boucle si l'utilisateur appuie sur la touche 'q'
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    except KeyboardInterrupt:
        print("\n[PYTHON] Arrêt demandé par l'utilisateur")
    finally:
        # Nettoyage et fermeture propre des ressources
        stop_event.set()
        distributeur.stop()
        thread_aliot.join(timeout= 2.0)
        thread_ecoute.join(timeout=1.0)
        cap.release()
        cv2.destroyAllWindows()
        if ser.is_open:
            ser.close()
            print("[PYTHON] Port série et webcam fermés.")


if __name__ == '__main__':
    main()