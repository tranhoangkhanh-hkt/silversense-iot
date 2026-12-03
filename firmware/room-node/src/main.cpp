#include <Arduino.h>

void setup() {
    Serial.begin(115200);
}

void loop() {
    Serial.println("SilverSense room-node is running");
    delay(1000);
}
