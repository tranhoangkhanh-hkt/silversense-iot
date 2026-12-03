#include <algorithm>
#include <array>
#include <atomic>
#include <cstring>

#include <Adafruit_NeoPixel.h>
#include <Arduino.h>
#include <Arduino_MQTT_Client.h>
#include <Attribute_Request.h>
#include <DHT20.h>
#include <Espressif_Updater.h>
#define DECODE_NEC
#include <IRremote.hpp>
#include <LiquidCrystal_PCF8574.h>
#include <OTA_Firmware_Update.h>
#include <Server_Side_RPC.h>
#include <Shared_Attribute_Update.h>
#include <ThingsBoard.h>
#include <WiFi.h>
#include <Wire.h>
#include <esp_timer.h>

#include "pins.h"
#include "secrets.h"

#define ROOM_STRINGIFY_IMPL(value) #value
#define ROOM_STRINGIFY(value) ROOM_STRINGIFY_IMPL(value)

constexpr char FIRMWARE_TITLE[] = "SilverSense Room Node";
constexpr char FIRMWARE_VERSION[] = ROOM_STRINGIFY(ROOM_FW_VERSION);
constexpr uint16_t OTA_CHUNK_BYTES = 4096;
constexpr uint8_t OTA_CHUNK_RETRIES = 3;
constexpr unsigned long TELEMETRY_INTERVAL_MS = 10000;
constexpr unsigned long MQTT_RETRY_INTERVAL_MS = 5000;
constexpr unsigned long PIR_WARMUP_MS = 60000;
constexpr unsigned long PIR_DEBOUNCE_MS = 100;
constexpr unsigned long DISTANCE_INTERVAL_MS = 250;
constexpr unsigned long ECHO_TIMEOUT_US = 25000;
constexpr float TEMPERATURE_ALPHA = 0.3f;
constexpr float DISTANCE_ALPHA = 0.4f;
constexpr char BATHROOM_THRESHOLD_KEY[] = "bathroom_presence_cm";
constexpr char BEDSIDE_FAN_METHOD[] = "setBedsideFan";
constexpr char SHOW_MESSAGE_METHOD[] = "showMessage";
constexpr char SET_STATUS_METHOD[] = "setStatus";
constexpr char DISPENSE_PILL_METHOD[] = "dispensePill";
constexpr char SET_CLOCK_METHOD[] = "setClock";
constexpr size_t ROOM_RPC_COUNT = 5;
constexpr uint8_t LCD_COLUMNS = 16;
constexpr uint8_t LCD_ROWS = 2;
constexpr unsigned long LCD_MESSAGE_HOLD_MS = 5000;
constexpr unsigned long CLOCK_REFRESH_INTERVAL_MS = 250;
constexpr unsigned int CLOCK_UTC_OFFSET_SECONDS = 7 * 60 * 60;
constexpr double CLOCK_MAX_SCALE = 120.0;
constexpr unsigned int FAN_PWM_FREQUENCY_HZ = 1000;
constexpr unsigned int FAN_PWM_RESOLUTION_BITS = 8;
constexpr int FAN_MAX_SPEED = 100;
constexpr int FAN_MAX_DUTY = (1 << FAN_PWM_RESOLUTION_BITS) - 1;
constexpr unsigned int SERVO_PWM_HZ = 50;
constexpr unsigned int SERVO_PWM_BITS = 14;
constexpr unsigned long SERVO_OPEN_MS = 700;
constexpr unsigned long DISPENSE_COOLDOWN_MS = 2000;
constexpr uint32_t STATUS_GREEN = 0x00FF00;
constexpr uint32_t STATUS_YELLOW = 0xFFFF00;
constexpr uint32_t STATUS_RED = 0xFF0000;
constexpr uint32_t STATUS_BLUE = 0x0000FF;

static_assert(LIGHT_ADC_DARK != LIGHT_ADC_BRIGHT, "Light ADC calibration endpoints must differ");
static_assert(!IR_REMOTE_CONFIGURED || IR_BTN_PILL_OK != IR_BTN_SOS, "Choose two distinct IR commands");
static_assert(SERVO_CLOSED_US != SERVO_OPEN_US, "Servo open and closed positions must differ");

DHT20 dht20(&Wire);
LiquidCrystal_PCF8574 lcd(I2C_ADDR_LCD);
Adafruit_NeoPixel statusPixel(NEOPIXEL_COUNT, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
WiFiClient wifiClient;
Arduino_MQTT_Client mqttClient(wifiClient);
Shared_Attribute_Update<1U, 1U> sharedAttributes;
Attribute_Request<1U, 1U> attributeRequest;
OTA_Firmware_Update<> firmwareUpdate;
Espressif_Updater<> firmwareUpdater;

class RoomRpc : public Server_Side_RPC<ROOM_RPC_COUNT, 1U> {
public:
    void Process_Json_Response(const char* topic, const JsonDocument& request) override;
};

RoomRpc roomRpc;
const std::array<IAPI_Implementation*, 4U> coreIotApis = {
    &sharedAttributes, &attributeRequest, &roomRpc, &firmwareUpdate
};
ThingsBoardSized<16U> tb(mqttClient, 256, 256, Default_Max_Stack_Size, coreIotApis);

enum class FirmwareUpdateResult : uint8_t { None, Failed, ReadyToRestart };
std::atomic<FirmwareUpdateResult> firmwareUpdateResult{FirmwareUpdateResult::None};
std::atomic<bool> thresholdRequestPending{false};
bool firmwareCheckPending = false;
bool firmwareUpdating = false;
int lastLoggedOtaProgress = -1;
uint32_t requestedStatusColor = STATUS_GREEN;

unsigned long pirStartedMs = 0;
bool motion = false;
bool bathroomOccupied = false;
bool motionPending = true;
bool bathroomPending = true;
bool fanStatePending = true;
bool fanPwmReady = false;
int bedsideFanSpeed = 0;
bool servoReady = false;
bool pillGateOpen = false;
unsigned long pillGateOpenedMs = 0;
float bathroomThresholdCm = 50.0f;
float distanceCm = 0.0f;
bool distanceValid = false;
bool clockConfigured = false;
uint32_t clockEpochSeconds = 0;
double clockScale = 1.0;
int64_t clockSyncedUs = 0;
int displayedClockMinute = -1;
bool lcdMessageVisible = false;
unsigned long lcdMessageShownMs = 0;

void setBedsideFan(const JsonVariantConst& params, JsonDocument& response) {
    const JsonVariantConst requestedSpeed = params.is<JsonObjectConst>() ? params["speed"] : params;
    if (!requestedSpeed.is<int>()) {
        response["error"] = "speed must be an integer from 0 to 100";
        return;
    }

    const int speed = requestedSpeed.as<int>();
    if (speed < 0 || speed > FAN_MAX_SPEED) {
        response["error"] = "speed is outside 0 to 100";
        return;
    }

    const int duty = (speed * FAN_MAX_DUTY + FAN_MAX_SPEED / 2) / FAN_MAX_SPEED;
    if (!fanPwmReady || !ledcWrite(PIN_FAN_PWM, duty)) {
        response["error"] = "fan PWM unavailable";
        return;
    }

    if (bedsideFanSpeed != speed) {
        bedsideFanSpeed = speed;
        fanStatePending = true;
    }
    response["speed"] = bedsideFanSpeed;
    Serial.printf("Bedside fan: %d %% (PWM %d)\n", bedsideFanSpeed, duty);
}

bool isLcdLine(JsonString text) {
    if (text.isNull() || text.size() > LCD_COLUMNS) {
        return false;
    }
    for (size_t index = 0; index < text.size(); ++index) {
        const unsigned char character = text.c_str()[index];
        if (character < ' ' || character > '~') {
            return false;
        }
    }
    return true;
}

bool displayLcdMessage(const char* line1, const char* line2) {
    static bool lcdInitialized = false;
    Wire.beginTransmission(I2C_ADDR_LCD);
    if (Wire.endTransmission() != 0) {
        lcdInitialized = false;
        return false;
    }
    if (!lcdInitialized) {
        lcd.begin(LCD_COLUMNS, LCD_ROWS, Wire);
        lcd.setBacklight(255);
        lcdInitialized = true;
    }

    lcd.clear();
    lcd.setCursor(0, 0);
    lcd.print(line1);
    lcd.setCursor(0, 1);
    lcd.print(line2);
    return true;
}

bool showTemporaryMessage(const char* line1, const char* line2) {
    if (!displayLcdMessage(line1, line2)) {
        return false;
    }
    lcdMessageVisible = true;
    lcdMessageShownMs = millis();
    displayedClockMinute = -1;
    return true;
}

void showMessage(const JsonVariantConst& params, JsonDocument& response) {
    const JsonString line1 = params["l1"].as<JsonString>();
    const JsonString line2 = params["l2"].as<JsonString>();
    if (!isLcdLine(line1) || !isLcdLine(line2)) {
        response["error"] = "l1 and l2 must be printable ASCII strings of up to 16 characters";
        return;
    }
    if (!showTemporaryMessage(line1.c_str(), line2.c_str())) {
        response["error"] = "LCD unavailable";
        return;
    }
    response["ok"] = true;
}

void displayStatusColor(uint32_t color) {
    requestedStatusColor = color;
    statusPixel.setPixelColor(0, firmwareUpdating ? STATUS_BLUE : color);
    statusPixel.show();
}

void setStatus(const JsonVariantConst& params, JsonDocument& response) {
    const JsonString color = params["color"].as<JsonString>();
    if (color == "green") {
        displayStatusColor(STATUS_GREEN);
    } else if (color == "yellow") {
        displayStatusColor(STATUS_YELLOW);
    } else if (color == "red") {
        displayStatusColor(STATUS_RED);
    } else if (color == "blue") {
        displayStatusColor(STATUS_BLUE);
    } else {
        response["error"] = "color must be green, yellow, red, or blue";
        return;
    }
    response["ok"] = true;
}

bool writePillServo(unsigned int pulseUs) {
    constexpr uint32_t periodUs = 1000000U / SERVO_PWM_HZ;
    constexpr uint32_t dutySteps = 1U << SERVO_PWM_BITS;
    return ledcWrite(PIN_SERVO, (pulseUs * dutySteps + periodUs / 2) / periodUs);
}

void dispensePill(const JsonVariantConst& params, JsonDocument& response) {
    if (!params.is<JsonObjectConst>() || params.size() != 0) {
        response["error"] = "dispensePill requires an empty object";
        return;
    }
    if (firmwareUpdating) {
        response["error"] = "firmware update in progress";
        return;
    }
    static bool dispensedBefore = false;
    if (pillGateOpen || (dispensedBefore && millis() - pillGateOpenedMs < DISPENSE_COOLDOWN_MS)) {
        response["error"] = "pill dispenser busy";
        return;
    }
    if (!servoReady) {
        response["error"] = "pill servo unavailable";
        return;
    }
    if (!showTemporaryMessage("Uong thuoc", "")) {
        response["error"] = "LCD unavailable";
        return;
    }
    if (!writePillServo(SERVO_OPEN_US)) {
        response["error"] = "pill servo unavailable";
        return;
    }

    pillGateOpen = true;
    dispensedBefore = true;
    pillGateOpenedMs = millis();
    displayStatusColor(STATUS_YELLOW);
    response["ok"] = true;
}

void servicePillServo(unsigned long now) {
    if (pillGateOpen && now - pillGateOpenedMs >= SERVO_OPEN_MS) {
        pillGateOpen = false;
        servoReady = writePillServo(SERVO_CLOSED_US);
        if (!servoReady) {
            Serial.println("Pill servo failed to close.");
        }
    }
}

void setClock(const JsonVariantConst& params, JsonDocument& response) {
    const JsonVariantConst epochParam = params["epoch"];
    const JsonVariantConst scaleParam = params["scale"];
    const double requestedScale = scaleParam.as<double>();
    if (!epochParam.is<uint32_t>() || !scaleParam.is<double>()
        || !(requestedScale > 0.0 && requestedScale <= CLOCK_MAX_SCALE)) {
        response["error"] = "epoch must be Unix seconds and scale must be greater than 0 and at most 120";
        return;
    }

    clockEpochSeconds = epochParam.as<uint32_t>();
    clockScale = requestedScale;
    clockSyncedUs = esp_timer_get_time();
    clockConfigured = true;
    displayedClockMinute = -1;
    response["ok"] = true;
}

void serviceClockDisplay(unsigned long now) {
    static unsigned long lastRefreshMs = 0;
    if (!clockConfigured || now - lastRefreshMs < CLOCK_REFRESH_INTERVAL_MS
        || (lcdMessageVisible && now - lcdMessageShownMs < LCD_MESSAGE_HOLD_MS)) {
        return;
    }
    lastRefreshMs = now;

    const double elapsedSeconds = (esp_timer_get_time() - clockSyncedUs) / 1000000.0;
    const uint64_t localSeconds = static_cast<uint64_t>(clockEpochSeconds) + CLOCK_UTC_OFFSET_SECONDS
        + static_cast<uint64_t>(elapsedSeconds * clockScale);
    const int minuteOfDay = (localSeconds % 86400) / 60;
    if (minuteOfDay == displayedClockMinute) {
        return;
    }

    char line[LCD_COLUMNS + 1];
    snprintf(line, sizeof(line), "Gio ao %02d:%02d", minuteOfDay / 60, minuteOfDay % 60);
    if (displayLcdMessage("SilverSense", line)) {
        displayedClockMinute = minuteOfDay;
        lcdMessageVisible = false;
    }
}

const std::array<RPC_Callback, ROOM_RPC_COUNT> roomRpcCallbacks = {
    RPC_Callback(BEDSIDE_FAN_METHOD, &setBedsideFan),
    RPC_Callback(SHOW_MESSAGE_METHOD, &showMessage),
    RPC_Callback(SET_STATUS_METHOD, &setStatus),
    RPC_Callback(DISPENSE_PILL_METHOD, &dispensePill),
    RPC_Callback(SET_CLOCK_METHOD, &setClock),
};

void RoomRpc::Process_Json_Response(const char* topic, const JsonDocument& request) {
    // ThingsBoard SDK 0.15.0 matches by prefix. Require the complete command name.
    const char* method = request["method"].as<const char*>();
    const bool knownMethod = method != nullptr && std::any_of(
        roomRpcCallbacks.begin(), roomRpcCallbacks.end(), [method](const RPC_Callback& callback) {
            return std::strcmp(method, callback.Get_Name()) == 0;
        });
    if (knownMethod) {
        Server_Side_RPC<ROOM_RPC_COUNT, 1U>::Process_Json_Response(topic, request);
        return;
    }

    StaticJsonDocument<JSON_OBJECT_SIZE(1)> response;
    response["error"] = "unknown method";
    const unsigned int requestId = Helper::parseRequestId(RPC_REQUEST_TOPIC, topic);
    char responseTopic[64];
    snprintf(responseTopic, sizeof(responseTopic), RPC_SEND_RESPONSE_TOPIC, requestId);
    tb.Send_Json(responseTopic, response, Helper::Measure_Json(response));
}

void applySharedAttributes(const JsonObjectConst& attributes) {
    const JsonVariantConst threshold = attributes[BATHROOM_THRESHOLD_KEY];
    if (threshold.is<float>() && threshold.as<float>() > 0.0f) {
        bathroomThresholdCm = threshold.as<float>();
        Serial.printf("Bathroom presence threshold: %.1f cm\n", bathroomThresholdCm);
    }
}

void onBathroomThresholdResponse(const JsonObjectConst& attributes) {
    applySharedAttributes(attributes);
    thresholdRequestPending.store(false);
}

void onBathroomThresholdTimeout() {
    thresholdRequestPending.store(false);
}

void onFirmwareUpdateStarting() {
    firmwareUpdating = true;
    lastLoggedOtaProgress = -1;
    if (pillGateOpen) {
        pillGateOpen = false;
        servoReady = writePillServo(SERVO_CLOSED_US);
        if (!servoReady) {
            Serial.println("Pill servo failed to close before update.");
        }
    }
    displayStatusColor(requestedStatusColor);
    Serial.println("Firmware OTA download started.");
}

void onFirmwareUpdateProgress(const size_t& receivedChunks, const size_t& totalChunks) {
    if (totalChunks == 0) {
        return;
    }
    const int progressBucket = (receivedChunks * 10) / totalChunks;
    if (progressBucket != lastLoggedOtaProgress) {
        lastLoggedOtaProgress = progressBucket;
        Serial.printf("Firmware OTA: %d %%\n", progressBucket * 10);
    }
}

void onFirmwareUpdateFinished(const bool& success) {
    firmwareUpdateResult.store(success ? FirmwareUpdateResult::ReadyToRestart : FirmwareUpdateResult::Failed);
}

void serviceFirmwareUpdateResult() {
    const FirmwareUpdateResult result = firmwareUpdateResult.exchange(FirmwareUpdateResult::None);
    if (result == FirmwareUpdateResult::ReadyToRestart) {
        Serial.println("Firmware OTA written. Restarting into the new version.");
        Serial.flush();
        ESP.restart();
    } else if (result == FirmwareUpdateResult::Failed) {
        firmwareUpdating = false;
        displayStatusColor(requestedStatusColor);
        Serial.println("Firmware OTA failed. Restart the room-node to check the assigned package again.");
    }
}

void checkCoreIotFirmware() {
    static bool subscribedToFirmwareUpdates = false;
    // Both SDK requests share one MQTT topic. Start OTA's request after the threshold request finishes.
    if (!firmwareCheckPending || thresholdRequestPending.load() || firmwareUpdating
        || WiFi.status() != WL_CONNECTED || !tb.connected()) {
        return;
    }
    firmwareCheckPending = false;
    const OTA_Update_Callback callback(
        FIRMWARE_TITLE, FIRMWARE_VERSION, &firmwareUpdater, &onFirmwareUpdateFinished,
        &onFirmwareUpdateProgress, &onFirmwareUpdateStarting, OTA_CHUNK_RETRIES, OTA_CHUNK_BYTES);
    if (!subscribedToFirmwareUpdates) {
        subscribedToFirmwareUpdates = firmwareUpdate.Subscribe_Firmware_Update(callback);
        if (!subscribedToFirmwareUpdates) {
            Serial.println("Firmware OTA subscription failed.");
        }
    }
    if (!firmwareUpdate.Start_Firmware_Update(callback)) {
        Serial.println("Could not check for an assigned firmware package.");
    }
}

void setup() {
    Serial.begin(115200);
    Serial.println("SilverSense room-node is running");
    Serial.printf("Firmware: %s %s\n", FIRMWARE_TITLE, FIRMWARE_VERSION);

    while (!Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL)) {
        Serial.println("I2C setup failed. Retrying...");
        delay(2000);
    }

    if (!dht20.begin()) {
        Serial.println("DHT20 did not respond at startup.");
    }

    analogReadResolution(12);
    pinMode(PIN_PIR, INPUT);
    pirStartedMs = millis();
    pinMode(PIN_US_TRIG, OUTPUT);
    digitalWrite(PIN_US_TRIG, LOW);
    pinMode(PIN_US_ECHO, INPUT);
    IrReceiver.begin(PIN_IR_RECV);

    pinMode(PIN_FAN_PWM, OUTPUT);
    digitalWrite(PIN_FAN_PWM, LOW);
    fanPwmReady = ledcAttach(PIN_FAN_PWM, FAN_PWM_FREQUENCY_HZ, FAN_PWM_RESOLUTION_BITS)
        && ledcWrite(PIN_FAN_PWM, 0);
    if (!fanPwmReady) {
        Serial.println("Bedside fan PWM setup failed.");
    }
    statusPixel.begin();
    statusPixel.setBrightness(32);
    displayStatusColor(STATUS_GREEN);
    servoReady = ledcAttach(PIN_SERVO, SERVO_PWM_HZ, SERVO_PWM_BITS) && writePillServo(SERVO_CLOSED_US);
    if (!servoReady) {
        Serial.println("Pill servo PWM setup failed.");
    }
    if (!roomRpc.RPC_Subscribe(roomRpcCallbacks.begin(), roomRpcCallbacks.end())) {
        Serial.println("Room RPC registration failed.");
    }

    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial.println("Connecting to Wi-Fi...");
}

void serviceCoreIot() {
    static unsigned long lastMqttAttemptMs = 0;
    static bool subscribedToThreshold = false;
    static constexpr std::array<const char*, 1U> sharedKeys = {BATHROOM_THRESHOLD_KEY};

    if (WiFi.status() != WL_CONNECTED) {
        return;
    }

    if (tb.connected()) {
        tb.loop();
        return;
    }
    if (pillGateOpen) {
        return;
    }

    const unsigned long now = millis();
    if (now - lastMqttAttemptMs >= MQTT_RETRY_INTERVAL_MS) {
        if (tb.connect(COREIOT_HOST, ROOM_NODE_TOKEN, COREIOT_PORT)) {
            Serial.println("CoreIOT MQTT connected.");
            motionPending = true;
            bathroomPending = true;
            fanStatePending = true;

            if (!subscribedToThreshold) {
                const Shared_Attribute_Callback<1U> updates(&applySharedAttributes, sharedKeys);
                subscribedToThreshold = sharedAttributes.Shared_Attributes_Subscribe(updates);
                if (!subscribedToThreshold) {
                    Serial.println("Bathroom threshold subscription failed.");
                }
            }
            thresholdRequestPending.store(true);
            const Attribute_Request_Callback<1U> request(
                &onBathroomThresholdResponse, 10000000ULL, &onBathroomThresholdTimeout, sharedKeys);
            if (!attributeRequest.Shared_Attributes_Request(request)) {
                thresholdRequestPending.store(false);
                Serial.println("Bathroom threshold request failed.");
            }
            firmwareCheckPending = true;
        } else {
            Serial.println("CoreIOT MQTT connection failed.");
        }
        lastMqttAttemptMs = millis();
    }
}

void sampleMotion(unsigned long now) {
    static bool previousReading = false;
    static unsigned long lastChangeMs = 0;

    if (now - pirStartedMs < PIR_WARMUP_MS) {
        return;
    }

    const bool reading = digitalRead(PIN_PIR) == HIGH;
    if (reading != previousReading) {
        previousReading = reading;
        lastChangeMs = now;
    }
    if (reading != motion && now - lastChangeMs >= PIR_DEBOUNCE_MS) {
        motion = reading;
        motionPending = true;
        Serial.printf("Motion: %s\n", motion ? "true" : "false");
    }
}

void sampleBathroom(unsigned long now) {
    static unsigned long lastSampleMs = 0;
    static unsigned int changedSamples = 0;
    if (now - lastSampleMs < DISTANCE_INTERVAL_MS) {
        return;
    }
    lastSampleMs = now;

    digitalWrite(PIN_US_TRIG, HIGH);
    delayMicroseconds(10);
    digitalWrite(PIN_US_TRIG, LOW);
    const unsigned long echoUs = pulseIn(PIN_US_ECHO, HIGH, ECHO_TIMEOUT_US);
    if (echoUs == 0) {
        distanceValid = false;
        changedSamples = 0;
        return;
    }

    // The echo travels to the target and back. Sound moves about 0.0343 cm per microsecond.
    const float measuredCm = echoUs * 0.0343f / 2.0f;
    distanceCm = distanceValid ? distanceCm + DISTANCE_ALPHA * (measuredCm - distanceCm) : measuredCm;
    distanceValid = true;

    const bool occupied = distanceCm < bathroomThresholdCm;
    if (occupied == bathroomOccupied) {
        changedSamples = 0;
    } else if (++changedSamples >= 2) {
        bathroomOccupied = occupied;
        bathroomPending = true;
        changedSamples = 0;
        Serial.printf("Bathroom occupied: %s (%.1f cm)\n", occupied ? "true" : "false", distanceCm);
    }
}

void pollRemote() {
    if (!IrReceiver.decode()) {
        return;
    }
    const auto& received = IrReceiver.decodedIRData;
    const bool fromConfiguredRemote = IR_REMOTE_CONFIGURED
        && (received.protocol == NEC || received.protocol == NEC2)
        && received.address == IR_REMOTE_ADDRESS
        && !(received.flags & (IRDATA_FLAGS_IS_REPEAT | IRDATA_FLAGS_PARITY_FAILED));

    const char* event = nullptr;
    if (fromConfiguredRemote && received.command == IR_BTN_PILL_OK) {
        event = "pill_taken";
    } else if (fromConfiguredRemote && received.command == IR_BTN_SOS) {
        event = "sos";
    }
    IrReceiver.resume();

    if (event != nullptr) {
        const bool published = WiFi.status() == WL_CONNECTED && tb.connected() && tb.sendTelemetryData(event, 1);
        Serial.printf("IR event %s: %s\n", event, published ? "published" : "not sent");
    }
}

void publishPresenceChanges() {
    if (WiFi.status() != WL_CONNECTED || !tb.connected()) {
        return;
    }
    if (motionPending) {
        motionPending = !tb.sendTelemetryData("motion", motion);
    }
    if (bathroomPending) {
        bathroomPending = !tb.sendTelemetryData("bathroom_occupied", bathroomOccupied);
    }
    if (fanStatePending) {
        fanStatePending = !tb.sendTelemetryData("bedside_fan", bedsideFanSpeed);
    }
}

void publishEnvironment() {
    const int lightRaw = analogRead(PIN_LIGHT_ADC);
    const long lightScaled = map(lightRaw, LIGHT_ADC_DARK, LIGHT_ADC_BRIGHT, 0, 100);
    const int lightPercent = constrain(lightScaled, 0L, 100L);
    Serial.printf("Light ADC: %d | Light: %d %%\n", lightRaw, lightPercent);

    StaticJsonDocument<JSON_OBJECT_SIZE(4)> telemetry;
    telemetry["light"] = lightPercent;
    if (distanceValid) {
        telemetry["distance_cm"] = distanceCm;
        Serial.printf("Distance: %.1f cm\n", distanceCm);
    }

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

    servicePillServo(millis());
    serviceCoreIot();
    serviceFirmwareUpdateResult();
    checkCoreIotFirmware();

    const unsigned long now = millis();
    sampleMotion(now);
    sampleBathroom(now);
    pollRemote();
    publishPresenceChanges();
    serviceClockDisplay(now);

    if (!pillGateOpen && !firmwareUpdating && now - lastTelemetryMs >= TELEMETRY_INTERVAL_MS) {
        lastTelemetryMs = now;
        publishEnvironment();
    }
}
