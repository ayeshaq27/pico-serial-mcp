// ping_test: a tiny sketch for testing the MCP flashing tools.
// It blinks the LED and answers PING with PONG over USB serial.

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);
}

void loop() {
  // Blink so you can see the new program is running.
  digitalWrite(LED_BUILTIN, (millis() / 500) % 2);

  // Read one command line, like fake_pico.py does.
  if (Serial.available()) {
    String command = Serial.readStringUntil('\n');
    command.trim();
    command.toUpperCase();
    if (command == "PING") {
      Serial.println("PONG");
    } else if (command.length() > 0) {
      Serial.println("ERR unknown command: " + command);
    }
  }
}
