// main.cpp — SilverSense bridge-node (QSZNTEC)
// Chuyển tiếp nguyên văn từng dòng JSON (<= 200 byte) giữa USB Serial (gateway)
// và ESP-NOW kênh 1 (actuator-node) theo docs/contracts.md §6, §7.

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <stdio.h>
#include <string.h>

#include "config.h"

namespace {

char g_serial_buf[SERIAL_MAX_LINE_BYTES + 2];
size_t g_serial_len = 0;

volatile bool g_espnow_rx_pending = false;
char g_espnow_rx_buf[SERIAL_MAX_LINE_BYTES + 2];

volatile bool g_espnow_tx_done = false;
volatile bool g_espnow_tx_ok = false;

uint32_t g_tx_ok = 0;
uint32_t g_tx_fail = 0;
unsigned long g_last_stats_ms = 0;

void logBridge(const char *msg) {
    char out[220];
    snprintf(out, sizeof(out), "{\"dev\":\"bridge\",\"type\":\"log\",\"msg\":\"%s\"}", msg);
    Serial.println(out);
}

void onEspNowSent(const uint8_t *mac_addr, esp_now_send_status_t status) {
    (void)mac_addr;
    g_espnow_tx_ok = (status == ESP_NOW_SEND_SUCCESS);
    g_espnow_tx_done = true;
}

void onEspNowRecv(const esp_now_recv_info_t *recv_info, const uint8_t *incoming_data, int len) {
    (void)recv_info;
    if (len <= 0 || len > SERIAL_MAX_LINE_BYTES || g_espnow_rx_pending) {
        return;
    }
    memcpy(g_espnow_rx_buf, incoming_data, static_cast<size_t>(len));
    g_espnow_rx_buf[len] = '\0';
    g_espnow_rx_pending = true;
}

bool forwardToActuator(const char *line, size_t len) {
#if !ESPNOW_PEER_CONFIGURED
    (void)line;
    (void)len;
    logBridge("peer mac not configured yet");
    return false;
#else
    if (len == 0 || len > SERIAL_MAX_LINE_BYTES) {
        return false;
    }
    for (int attempt = 0; attempt <= ESPNOW_MAX_RETRIES; ++attempt) {
        g_espnow_tx_done = false;
        g_espnow_tx_ok = false;
        esp_err_t rc = esp_now_send(ACTUATOR_PEER_MAC, reinterpret_cast<const uint8_t *>(line), len);
        if (rc == ESP_OK) {
            unsigned long start = millis();
            while (!g_espnow_tx_done && (millis() - start) < 30) {
                delay(1);
            }
            if (g_espnow_tx_done && g_espnow_tx_ok) {
                ++g_tx_ok;
                return true;
            }
        }
        if (attempt < ESPNOW_MAX_RETRIES) {
            delay(ESPNOW_RETRY_DELAY_MS);
        }
    }
    ++g_tx_fail;
    return false;
#endif
}

void pollSerialFromGateway() {
    while (Serial.available() > 0) {
        char c = static_cast<char>(Serial.read());
        if (c == '\r') {
            continue;
        }
        if (c == '\n') {
            g_serial_buf[g_serial_len] = '\0';
            if (g_serial_len > 0) {
                forwardToActuator(g_serial_buf, g_serial_len);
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
    delay(300);

    WiFi.mode(WIFI_STA);
    WiFi.disconnect();
    // Modem sleep (mặc định ở STA) làm bridge xác nhận gói ESP-NOW chậm > 30 ms,
    // actuator tưởng gửi lỗi nên gửi lại 2-4 bản trùng. Bridge cắm USB nên luôn thức.
    WiFi.setSleep(false);
    esp_wifi_set_ps(WIFI_PS_NONE);
    esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE);

    if (esp_now_init() != ESP_OK) {
        logBridge("esp_now_init failed");
    } else {
        esp_now_register_send_cb(onEspNowSent);
        esp_now_register_recv_cb(onEspNowRecv);

#if ESPNOW_PEER_CONFIGURED
        esp_now_peer_info_t peer = {};
        memcpy(peer.peer_addr, ACTUATOR_PEER_MAC, 6);
        peer.channel = WIFI_CHANNEL;
        peer.encrypt = false;
        if (esp_now_add_peer(&peer) != ESP_OK) {
            logBridge("esp_now_add_peer failed");
        }
#endif
    }

    char msg[128];
    snprintf(msg, sizeof(msg), "bridge ready mac=%s ch=%d", WiFi.macAddress().c_str(), WIFI_CHANNEL);
    logBridge(msg);
    g_last_stats_ms = millis();
}

void loop() {
    pollSerialFromGateway();

    if (g_espnow_rx_pending) {
        char local_copy[SERIAL_MAX_LINE_BYTES + 2];
        strncpy(local_copy, g_espnow_rx_buf, sizeof(local_copy));
        local_copy[sizeof(local_copy) - 1] = '\0';
        g_espnow_rx_pending = false;
        // Chuyển tiếp nguyên văn gói JSON từ actuator-node lên gateway
        Serial.println(local_copy);
    }

    unsigned long now = millis();
    if ((now - g_last_stats_ms) >= STATS_LOG_INTERVAL_MS) {
        g_last_stats_ms = now;
        char stats_msg[80];
        snprintf(stats_msg, sizeof(stats_msg), "espnow tx_ok=%lu tx_fail=%lu",
                 static_cast<unsigned long>(g_tx_ok),
                 static_cast<unsigned long>(g_tx_fail));
        logBridge(stats_msg);
    }
}
