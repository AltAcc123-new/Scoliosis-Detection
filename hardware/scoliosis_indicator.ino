/*
  Scoliosis Detect indicator
  Board: Arduino Uno
  LED: built-in LED on pin 13
  Link: USB serial at 9600 baud

  The backend sends a single byte:
    '1' -> LED ON  (real classifier result is Scoliosis)
    '0' -> LED OFF (normal result, startup, failed analysis, or shutdown)

  Other bytes, including newlines from the Serial Monitor, are ignored.
*/

const int LED_PIN = 13;

void setup() {
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  Serial.begin(9600);
}

void loop() {
  if (Serial.available() > 0) {
    char command = Serial.read();
    if (command == '1') {
      digitalWrite(LED_PIN, HIGH);
    } else if (command == '0') {
      digitalWrite(LED_PIN, LOW);
    }
  }
}
