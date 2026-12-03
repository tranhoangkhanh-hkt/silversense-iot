#include <Arduino.h>
#include <Arduino_MQTT_Client.h>
#include <DHT20.h>
#include <ThingsBoard.h>
#include <WiFi.h>
#include <Wire.h>

#include "pins.h"
#include "secrets.h"

constexpr unsigned long TELEMETRY_INTERVAL_MS = 10000;
constexpr unsigned long MQTT_RETRY_INTERVAL_MS = 5000;
constexpr float TEMPERATURE_ALPHA = 0.3f;

static_assert(LIGHT_ADC_DARK != LIGHT_ADC_BRIGHT, "Light ADC calibration endpoints must differ");

DHT20 dht20(&Wire);
WiFiClient wifiClient;
Arduino_MQTT_Client mqttClient(wifiClient);
ThingsBoard tb(mqttClient, 256, 256);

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

    analogReadResolution(12);
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial.println("Connecting to Wi-Fi...");
}

void serviceCoreIot() {
    static unsigned long lastMqttAttemptMs = 0;

    if (WiFi.status() != WL_CONNECTED) {
        return;
    }

    if (tb.connected()) {
        tb.loop();
        return;
    }

    const unsigned long now = millis();
    if (now - lastMqttAttemptMs >= MQTT_RETRY_INTERVAL_MS) {
        lastMqttAttemptMs = now;
        if (tb.connect(COREIOT_HOST, ROOM_NODE_TOKEN, COREIOT_PORT)) {
            Serial.println("CoreIOT MQTT connected.");
        } else {
            Serial.println("CoreIOT MQTT connection failed.");
        }
    }
}

void publishEnvironment() {
    const int lightRaw = analogRead(PIN_LIGHT_ADC);
    const long lightScaled = map(lightRaw, LIGHT_ADC_DARK, LIGHT_ADC_BRIGHT, 0, 100);
    const int lightPercent = constrain(lightScaled, 0L, 100L);
    Serial.printf("Light ADC: %d | Light: %d %%\n", lightRaw, lightPercent);

    StaticJsonDocument<JSON_OBJECT_SIZE(3)> telemetry;
    telemetry["light"] = lightPercent;

    static bool hasTemperature = false;
    static float filteredTemperatureC = 0.0f;
    const int status = dht20.read();
    if (status == DHT20_OK) {
        const float temperatureC = dht20.getTemperature();
        const float humidityPercent = dht20.getHumidity();
        filteredTemperatureC = hasTemperature
            ? filteredTemperatureC + TEMPERATURE_ALPHA * (temperatureC - filteredTemperatureC)
            : temperatureC;
        hasTemperature = true;

        telemetry["temperature"] = filteredTemperatureC;
        telemetry["humidity"] = humidityPercent;
        Serial.printf("Temperature: %.2f C | Humidity: %.2f %%\n", filteredTemperatureC, humidityPercent);
    } else {
        Serial.printf("DHT20 read failed (status %d)\n", status);
    }

    if (WiFi.status() != WL_CONNECTED || !tb.connected()) {
        Serial.println("Telemetry skipped: Wi-Fi or MQTT disconnected.");
    } else if (tb.sendTelemetryJson(telemetry, measureJson(telemetry) + 1)) {
        Serial.println("Telemetry published.");
    } else {
        Serial.println("Telemetry publish failed.");
    }
}

void loop() {
    static unsigned long lastTelemetryMs = 0;

    serviceCoreIot();

    const unsigned long now = millis();
    if (now - lastTelemetryMs >= TELEMETRY_INTERVAL_MS) {
        lastTelemetryMs = now;
        publishEnvironment();
    }
}
