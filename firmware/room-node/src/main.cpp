#include <Arduino.h>
#include <DHT20.h>
#include <Wire.h>

#include "pins.h"

DHT20 dht20(&Wire);

void setup() {
    Serial.begin(115200);
    Serial.println("SilverSense room-node is running");

    while (!Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL)) {
        Serial.println("I2C setup failed. Retrying...");
        delay(2000);
    }

    if (!dht20.begin()) {
        Serial.println("DHT20 did not respond at startup.");
    }
}

void loop() {
    delay(2000);

    const int status = dht20.read();
    if (status != DHT20_OK) {
        Serial.printf("DHT20 read failed (status %d)\n", status);
        return;
    }

    const float temperatureC = dht20.getTemperature();
    const float humidityPercent = dht20.getHumidity();
    Serial.printf("Temperature: %.2f C | Humidity: %.2f %%\n", temperatureC, humidityPercent);
}
