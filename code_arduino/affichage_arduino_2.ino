#include <Servo.h>

Servo monServo; // Crée un objet servo pour contrôler un servomoteur
const int buzzer = 13;
const int pinBouton = 8;       // Le bouton est branché sur le pin 8
int dernierEtatBouton = LOW;   // État précédent (LOW au repos avec une résistance pull-down)
const int pinledRouge = 4;
const int pinledVert = 2;
const int thermo = A0;
const int pinledBlanche = 7;
bool etatLedBlanche = false;   // Suivi de l'état de la LED blanche

// Remplace : bool etatServo = false;
int niveauServo = 0; // 0 = 120° (fermé), 1 = 130°, 2 = 140°, 3 = 150°, 4 = 160° (ouvert)

void reglerDistributeur(int niveau)
{
  niveau = constrain(niveau, 0, 4);

  if (niveau != niveauServo)
  {
    int depart = 120 + (niveauServo * 10);
    int arrivee = 120 + (niveau * 10);
    int pas = (arrivee > depart) ? 1 : -1;

    for (int angle = depart; angle != arrivee; angle += pas)
    {
      monServo.write(angle);
      delay(2);
    }
    monServo.write(arrivee);
    niveauServo = niveau;

    bool estOuvert = (niveauServo > 0);
    digitalWrite(buzzer, estOuvert ? HIGH : LOW);
    digitalWrite(pinledRouge, estOuvert ? LOW : HIGH);
    digitalWrite(pinledVert, estOuvert ? HIGH : LOW);
  }

  Serial.print("ACK:");
  Serial.println(niveauServo);
}

void setup()
{
  Serial.begin(9600);
  pinMode(buzzer, OUTPUT);
  pinMode(pinledRouge, OUTPUT);
  pinMode(pinledVert, OUTPUT);
  pinMode(pinledBlanche, OUTPUT);
  monServo.attach(9);           // Attache le servomoteur au pin 9
  monServo.write(120);           // Positionne le servomoteur à 12 degrés
  pinMode(pinBouton, INPUT);
  digitalWrite(buzzer, LOW);
  digitalWrite(pinledRouge, HIGH);
  digitalWrite(pinledVert, LOW);    

  // Lecture de la lumière au démarrage (seuil à 750)
  int valueLumiere = analogRead(thermo);
  if (valueLumiere < 750) 
  {
    digitalWrite(pinledBlanche, HIGH);
    etatLedBlanche = true;
  }
  else 
  {
    digitalWrite(pinledBlanche, LOW);
    etatLedBlanche = false;
  }

  delay(1000);  
  
  // Affichage initial avec la valeur de la lumière
  Serial.print("Distributeur: Fermé | LED verte: off | LED rouge: on | Buzzer: off | LED blanche: ");
  Serial.print(etatLedBlanche ? "on" : "off");
  Serial.print(" (Valeur lumière: ");
  Serial.print(valueLumiere);
  Serial.println(")");
}

void loop()
{
  int etatBouton = digitalRead(pinBouton);
  int valueLumiere = analogRead(thermo);

  // La LED blanche s'allume quand il fait sombre.
  bool allumerLedBlanche = valueLumiere < 750;

  if (allumerLedBlanche != etatLedBlanche)
  {
    etatLedBlanche = allumerLedBlanche;
    digitalWrite(pinledBlanche, etatLedBlanche ? HIGH : LOW);
    Serial.print(etatLedBlanche ? "LED blanche: on" : "LED blanche: off");
    Serial.print(" | Valeur lumière: ");
    Serial.println(valueLumiere);
  }

    static unsigned long dernierEnvoiLumiere = 0;
  unsigned long maintenant = millis();

  if (maintenant - dernierEnvoiLumiere >= 1000)
  {
    dernierEnvoiLumiere = maintenant;
    Serial.print("LUMIERE:");
    Serial.println(valueLumiere);
  }

  // Le bouton physique ouvre complètement (4) ou ferme (0) la trappe.
  if (etatBouton == HIGH && dernierEtatBouton == LOW)
  {
    delay(50);
    reglerDistributeur(niveauServo == 0 ? 4 : 0);
  }
  dernierEtatBouton = etatBouton;

  // Python envoie '0'..'4' (ou 'O'/'F' pour ALIVEcode).
  while (Serial.available() > 0)
  {
    char commande = Serial.read();

    if (commande >= '0' && commande <= '4')
    {
      reglerDistributeur(commande - '0');
    }
    else if (commande == 'O')
    {
      reglerDistributeur(4);
    }
    else if (commande == 'F')
    {
      reglerDistributeur(0);
    }
  }
}