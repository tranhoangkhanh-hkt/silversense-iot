#include <Arduino.h>
#include <Wire.h>

#include "../../room-node/include/pins.h"

void setup() {
    Serial.begin(115200);

    while (!Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL)) {
        Serial.println("I2C setup failed. Retrying...");
        delay(2000);
    }
}

void loop() {
    Serial.println("Scanning I2C bus...");
    bool foundDevice = false;

    for (unsigned int address = 0x08; address <= 0x77; ++address) {
        Wire.beginTransmission(address);
        if (Wire.endTransmission() == 0) {
            Serial.printf("I2C device found at 0x%02X\n", address);
            foundDevice = true;
        }
    }

    if (!foundDevice) {
        Serial.println("No I2C device responded.");
    }

    delay(2000);
}
