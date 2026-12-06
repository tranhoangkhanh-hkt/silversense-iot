// main.cpp — SilverSense actuator-node (YD-ESP32-C3-4IN4OUT)
// Hỗ trợ đồng thời: 4 relay, 4 nút bấm cơ, Web Server SoftAP (T07),
// USB Serial JSON (Y3 / fallback) và ESP-NOW kênh 1 (Y5 / T06).

#include <Arduino.h>
#include <WebServer.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

#include "actuator_logic.h"
#include "config.h"
#include "pins.h"
#include "secrets.h"

namespace { 

ActuatorState g_state;
WebServer g_server(80);

// ---- Trạng thái nút bấm (active-low với INPUT_PULLUP) ----
const uint8_t BTN_PINS[4] = {PIN_BTN_1, PIN_BTN_2, PIN_BTN_3, PIN_BTN_4};
bool g_btn_last_raw[4] = {true, true, true, true};
bool g_btn_stable[4] = {true, true, true, true};
unsigned long g_btn_last_change_ms[4] = {0, 0, 0, 0};

// ---- Bộ đệm đọc Serial từng dòng ----
char g_serial_buf[SERIAL_MAX_LINE_BYTES + 2];
size_t g_serial_len = 0;

// ---- Hàng đợi gói ESP-NOW nhận được (từ callback sang loop) ----
volatile bool g_espnow_rx_pending = false;
char g_espnow_rx_buf[SERIAL_MAX_LINE_BYTES + 2];

// ---- Trạng thái ACK gửi ESP-NOW ----
volatile bool g_espnow_tx_done = false;
volatile bool g_espnow_tx_ok = false;
uint32_t g_tx_ok_count = 0;
uint32_t g_tx_fail_count = 0;

unsigned long g_last_heartbeat_ms = 0;

void applyRelays() {
    digitalWrite(PIN_RELAY_CEILING_FAN, g_state.ceiling_fan ? RELAY_ON : RELAY_OFF);
    digitalWrite(PIN_RELAY_NIGHT_LIGHT, g_state.night_light ? RELAY_ON : RELAY_OFF);
    digitalWrite(PIN_RELAY_CH3, g_state.ch3 ? RELAY_ON : RELAY_OFF);
    digitalWrite(PIN_RELAY_CH4, g_state.ch4 ? RELAY_ON : RELAY_OFF);
}

void logJson(const char *msg) {
    JsonDocument doc;
    doc["dev"] = "actuator";
    doc["type"] = "log";
    doc["msg"] = msg;
    char out[220];
    serializeJson(doc, out, sizeof(out));
    Serial.println(out);
}

bool sendEspNowWithRetry(const char *payload) {
#if !ESPNOW_PEER_CONFIGURED
    (void)payload;
    return false;
#else
    size_t len = strlen(payload);
    if (len == 0 || len > SERIAL_MAX_LINE_BYTES) {
        return false;
    }
    for (int attempt = 0; attempt <= ESPNOW_MAX_RETRIES; ++attempt) {
        g_espnow_tx_done = false;
        g_espnow_tx_ok = false;
        esp_err_t rc = esp_now_send(BRIDGE_PEER_MAC, reinterpret_cast<const uint8_t *>(payload), len);
        if (rc == ESP_OK) {
            unsigned long start = millis();
            while (!g_espnow_tx_done && (millis() - start) < 30) {
                delay(1);
            }
            if (g_espnow_tx_done && g_espnow_tx_ok) {
                ++g_tx_ok_count;
                return true;
            }
        }
        if (attempt < ESPNOW_MAX_RETRIES) {
            delay(ESPNOW_RETRY_DELAY_MS);
        }
    }
    ++g_tx_fail_count;
    return false;
#endif
}

enum class LinkSource { SERIAL_USB, ESP_NOW };

void sendTelemetry(int button_pressed = 0) {
    char json_buf[220];
    buildTelemetryJson(g_state, button_pressed, json_buf, sizeof(json_buf));
    Serial.println(json_buf);
    sendEspNowWithRetry(json_buf);
}

void handleJsonLine(const char *line, LinkSource source) {
    RpcProcessResult res = processIncomingJson(line, g_state);
    if (!res.valid_rpc) {
        return;
    }
    applyRelays();

    if (source == LinkSource::ESP_NOW) {
        sendEspNowWithRetry(res.response_json);
    } else {
        Serial.println(res.response_json);
    }

    // Gửi lại telemetry ngay sau RPC (giống sim/actuator_sim.py)
    sendTelemetry(0);
}

// ---- ESP-NOW callbacks ----
void onEspNowSent(const uint8_t *mac_addr, esp_now_send_status_t status) {
    (void)mac_addr;
    g_espnow_tx_ok = (status == ESP_NOW_SEND_SUCCESS);
    g_espnow_tx_done = true;
}

void onEspNowRecv(const uint8_t *mac_addr, const uint8_t *incoming_data, int len) {
    (void)mac_addr;
    if (len <= 0 || len > SERIAL_MAX_LINE_BYTES || g_espnow_rx_pending) {
        return;
    }
    memcpy(g_espnow_rx_buf, incoming_data, static_cast<size_t>(len));
    g_espnow_rx_buf[len] = '\0';
    g_espnow_rx_pending = true;
}

void initEspNow() {
    esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE);
    if (esp_now_init() != ESP_OK) {
        logJson("esp_now_init failed");
        return;
    }
    esp_now_register_send_cb(onEspNowSent);
    esp_now_register_recv_cb(onEspNowRecv);

#if ESPNOW_PEER_CONFIGURED
    esp_now_peer_info_t peer = {};
    memcpy(peer.peer_addr, BRIDGE_PEER_MAC, 6);
    peer.channel = WIFI_CHANNEL;
    peer.encrypt = false;
    if (esp_now_add_peer(&peer) != ESP_OK) {
        logJson("esp_now_add_peer failed");
    }
#endif
}

// ---- Web Server SoftAP (T07) ----
const char INDEX_HTML[] PROGMEM = R"rawliteral(<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SilverSense Local Control</title>
<style>
  body{font-family:system-ui,sans-serif;max-width:440px;margin:24px auto;padding:0 16px;background:#f5f7fa;color:#1e293b}
  h1{font-size:1.3rem;margin-bottom:4px}
  .sub{color:#64748b;font-size:.9rem;margin-bottom:16px}
  .card{background:#fff;border-radius:12px;padding:16px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.08);display:flex;justify-content:space-between;align-items:center}
  .name{font-weight:600}
  .state{font-size:.85rem;color:#64748b;margin-top:2px}
  button{border:0;border-radius:8px;padding:10px 18px;font-weight:600;cursor:pointer;font-size:.95rem}
  .on{background:#16a34a;color:#fff}
  .off{background:#e2e8f0;color:#334155}
</style>
</head>
<body>
  <h1>SilverSense — Local control</h1>
  <div class="sub">Private Wi-Fi of the relay board (works without Internet)</div>
  <div class="card"><div><div class="name">Ceiling fan (CH1)</div><div class="state" id="s1">...</div></div><button id="b1" onclick="tog(1)">...</button></div>
  <div class="card"><div><div class="name">Night light (CH2)</div><div class="state" id="s2">...</div></div><button id="b2" onclick="tog(2)">...</button></div>
  <div class="card"><div><div class="name">Channel 3 (CH3)</div><div class="state" id="s3">...</div></div><button id="b3" onclick="tog(3)">...</button></div>
  <div class="card"><div><div class="name">Channel 4 (CH4)</div><div class="state" id="s4">...</div></div><button id="b4" onclick="tog(4)">...</button></div>
<script>
function render(d){
  const vals=[d.ceiling_fan,d.night_light,d.ch3,d.ch4];
  vals.forEach((v,i)=>{
    const idx=i+1;
    document.getElementById('s'+idx).textContent=v?'Currently ON':'Currently OFF';
    const b=document.getElementById('b'+idx);
    b.textContent=v?'Turn OFF':'Turn ON';
    b.className=v?'on':'off';
  });
}
async function refresh(){const r=await fetch('/api/state');render(await r.json());}
async function tog(ch){const r=await fetch('/api/toggle?ch='+ch,{method:'POST'});render(await r.json());}
refresh();
setInterval(refresh,2000);
</script>
</body>
</html>)rawliteral";

void sendWebState() {
    JsonDocument doc;
    doc["ceiling_fan"] = g_state.ceiling_fan;
    doc["night_light"] = g_state.night_light;
    doc["ch3"] = g_state.ch3;
    doc["ch4"] = g_state.ch4;
    String body;
    serializeJson(doc, body);
    g_server.send(200, "application/json", body);
}

void initWebServer() {
    WiFi.mode(WIFI_AP_STA);
    WiFi.softAP(SOFTAP_SSID, SOFTAP_PASSWORD, WIFI_CHANNEL);

    g_server.on("/", HTTP_GET, []() {
        g_server.send_P(200, "text/html; charset=utf-8", INDEX_HTML);
    });
    g_server.on("/api/state", HTTP_GET, sendWebState);
    g_server.on("/api/toggle", HTTP_ANY, []() {
        int ch = g_server.hasArg("ch") ? g_server.arg("ch").toInt() : 0;
        if (g_state.toggleChannel(ch)) {
            applyRelays();
            sendTelemetry(0);
            sendWebState();
        } else {
            g_server.send(400, "application/json", "{\"error\":\"invalid ch\"}");
        }
    });
    g_server.begin();
}

void pollButtons() {
    unsigned long now = millis();
    for (int i = 0; i < 4; ++i) {
        bool raw = digitalRead(BTN_PINS[i]);
        if (raw != g_btn_last_raw[i]) {
            g_btn_last_change_ms[i] = now;
            g_btn_last_raw[i] = raw;
        }
        if ((now - g_btn_last_change_ms[i]) >= BUTTON_DEBOUNCE_MS && raw != g_btn_stable[i]) {
            g_btn_stable[i] = raw;
            if (!g_btn_stable[i]) { // Nhấn xuống (falling edge)
                int ch = i + 1;
                g_state.toggleChannel(ch);
                applyRelays();
                sendTelemetry(ch);
            }
        }
    }
}

void pollSerial() {
    while (Serial.available() > 0) {
        char c = static_cast<char>(Serial.read());
        if (c == '\r') {
            continue;
        }
        if (c == '\n') {
            g_serial_buf[g_serial_len] = '\0';
            if (g_serial_len > 0) {
                handleJsonLine(g_serial_buf, LinkSource::SERIAL_USB);
            }
            g_serial_len = 0;
        } else if (g_serial_len < SERIAL_MAX_LINE_BYTES) {
            g_serial_buf[g_serial_len++] = c;
        }
    }
}

} // namespace

void setup() {
    Serial.begin(115200);
    delay(500);

    // Ghi mức tắt trước khi cấu hình OUTPUT để tránh relay nháy lúc khởi động
    digitalWrite(PIN_RELAY_CEILING_FAN, RELAY_OFF);
    digitalWrite(PIN_RELAY_NIGHT_LIGHT, RELAY_OFF);
    digitalWrite(PIN_RELAY_CH3, RELAY_OFF);
    digitalWrite(PIN_RELAY_CH4, RELAY_OFF);
    pinMode(PIN_RELAY_CEILING_FAN, OUTPUT);
    pinMode(PIN_RELAY_NIGHT_LIGHT, OUTPUT);
    pinMode(PIN_RELAY_CH3, OUTPUT);
    pinMode(PIN_RELAY_CH4, OUTPUT);

    for (int i = 0; i < 4; ++i) {
        pinMode(BTN_PINS[i], INPUT_PULLUP);
    }

    initWebServer();
    initEspNow();

    char msg[128];
    snprintf(msg, sizeof(msg), "actuator ready mac=%s ap=%s",
             WiFi.macAddress().c_str(), WiFi.softAPIP().toString().c_str());
    logJson(msg);

    // Gửi trạng thái ban đầu khi khởi động (docs/contracts.md §5)
    sendTelemetry(0);
    g_last_heartbeat_ms = millis();
}

void loop() {
    g_server.handleClient();
    pollButtons();
    pollSerial();

    if (g_espnow_rx_pending) {
        char local_copy[SERIAL_MAX_LINE_BYTES + 2];
        strncpy(local_copy, g_espnow_rx_buf, sizeof(local_copy));
        local_copy[sizeof(local_copy) - 1] = '\0';
        g_espnow_rx_pending = false;
        handleJsonLine(local_copy, LinkSource::ESP_NOW);
    }

    unsigned long now = millis();
    if ((now - g_last_heartbeat_ms) >= HEARTBEAT_INTERVAL_MS) {
        g_last_heartbeat_ms = now;
        sendTelemetry(0);
    }
}
