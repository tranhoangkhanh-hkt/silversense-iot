#include <Arduino.h>

#include "../../room-node/include/pins.h"

void setup() {
    Serial.begin(115200);
    pinMode(PIN_PIR, INPUT);
}

void loop() {
    const int level = digitalRead(PIN_PIR);
    Serial.printf("PIR GPIO %d: %s\n", PIN_PIR, level == HIGH ? "HIGH" : "LOW");
    delay(250);
}
