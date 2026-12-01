// ======= PINS =======
#define BUZZER_PIN  5   // D5
#define LED_PIN     2   // D2
#define BUTTON_PIN  4   // D4 (bouton poussoir)

// ======= VARIABLES =======
String        command       = "";
int           current_level = 0;
bool          alarm_active  = false;

// Clignotement LED (N3 uniquement)
unsigned long last_blink    = 0;
bool          led_state     = false;

// Buzzer bip (N1 et N2)
unsigned long last_beep     = 0;
bool          beep_state    = false;
int           beep_interval = 600;

// ======= VARIABLES POUR BOUTON =======
unsigned long button_press_start = 0;
bool          button_was_pressed  = false;
bool          long_press_sent     = false;
const unsigned long LONG_PRESS_DURATION = 1000; // 1 seconde pour appui long

void setup() {
  Serial.begin(9600);

  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LED_PIN,    OUTPUT);
  pinMode(BUTTON_PIN, INPUT_PULLUP);

  // Test au démarrage
  digitalWrite(LED_PIN,    HIGH);
  digitalWrite(BUZZER_PIN, HIGH);
  delay(500);
  digitalWrite(LED_PIN,    LOW);
  digitalWrite(BUZZER_PIN, LOW);

  Serial.println("Arduino pret !");
}

// ======= RESET COMPLET =======
void resetAll() {
  current_level = 0;
  alarm_active  = false;
  led_state     = false;
  beep_state    = false;
  beep_interval = 600;
  last_beep     = 0;
  last_blink    = 0;
  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(LED_PIN,    LOW);
}

// ======= GESTION BOUTON POUSSOIR =======
void handleButton() {
  static int lastButtonState = HIGH;
  int currentButtonState = digitalRead(BUTTON_PIN);
  
  // Détection du changement d'état
  if (currentButtonState != lastButtonState) {
    delay(50); // Anti-rebond
    
    if (currentButtonState == LOW) {
      // Bouton enfoncé
      button_press_start = millis();
      button_was_pressed = true;
      long_press_sent = false;
      Serial.println("BUTTON_DOWN");
    } 
    else if (currentButtonState == HIGH) {
      // Bouton relâché
      if (button_was_pressed) {
        unsigned long pressDuration = millis() - button_press_start;
        
        if (pressDuration < LONG_PRESS_DURATION && !long_press_sent) {
          // Appui court
          Serial.println("RESET");
        }
        
        Serial.println("BUTTON_UP");
        button_was_pressed = false;
        long_press_sent = false;
      }
    }
    
    lastButtonState = currentButtonState;
  }
  
  // Vérification si le bouton est maintenu (même état)
  if (button_was_pressed && !long_press_sent) {
    unsigned long pressDuration = millis() - button_press_start;
    if (pressDuration >= LONG_PRESS_DURATION) {
      long_press_sent = true;
      Serial.println("BUTTON_HELD");
    }
  }
}

void loop() {

  // ======= GESTION DU BOUTON =======
  handleButton();

  // ======= LECTURE COMMANDE PYTHON =======
  if (Serial.available() > 0) {
    command = Serial.readStringUntil('\n');
    command.trim();

    if (command == "N1") {
      current_level = 1;
      alarm_active  = true;
      beep_interval = 600;
      beep_state    = false;
      last_beep     = millis();
      digitalWrite(LED_PIN, LOW);
      Serial.println("OK:N1");
    }
    else if (command == "N2") {
      current_level = 2;
      alarm_active  = true;
      beep_interval = 300;
      beep_state    = false;
      last_beep     = millis();
      digitalWrite(LED_PIN, LOW);
      Serial.println("OK:N2");
    }
    else if (command == "N3") {
      current_level = 3;
      alarm_active  = true;
      led_state     = false;
      last_blink    = millis();
      digitalWrite(BUZZER_PIN, HIGH);
      Serial.println("OK:N3");
    }
    else if (command == "OFF") {
      resetAll();
      Serial.println("OK:OFF");
    }
  }

  // ======= ACTIONS SELON NIVEAU =======
  if (alarm_active) {

    unsigned long now = millis();

    if (current_level == 1) {
      // N1 : LED éteinte, buzzer bip lent 600ms
      digitalWrite(LED_PIN, LOW);
      if (now - last_beep >= beep_interval) {
        last_beep  = now;
        beep_state = !beep_state;
        digitalWrite(BUZZER_PIN, beep_state ? HIGH : LOW);
      }
    }

    else if (current_level == 2) {
      // N2 : LED éteinte, buzzer bip rapide 300ms
      digitalWrite(LED_PIN, LOW);
      if (now - last_beep >= beep_interval) {
        last_beep  = now;
        beep_state = !beep_state;
        digitalWrite(BUZZER_PIN, beep_state ? HIGH : LOW);
      }
    }

    else if (current_level == 3) {
      // N3 : buzzer continu, LED clignote 100ms
      digitalWrite(BUZZER_PIN, HIGH);
      if (now - last_blink >= 100) {
        last_blink = now;
        led_state  = !led_state;
        digitalWrite(LED_PIN, led_state ? HIGH : LOW);
      }
    }
  }
  else {
    // Tout éteint
    digitalWrite(BUZZER_PIN, LOW);
    digitalWrite(LED_PIN,    LOW);
  }
}

