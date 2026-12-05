// config.h — cấu hình ESP-NOW cho bridge-node (docs/contracts.md §6, §7)
#pragma once

#include <stdint.h>

// Đặt thành 1 sau khi đọc MAC của actuator-node (YD-ESP32-C3) ở lab và điền vào ACTUATOR_PEER_MAC.
#define ESPNOW_PEER_CONFIGURED 1

// MAC của actuator-node (YD-ESP32-C3), đọc từ Serial lúc khởi động ở lab (Y1/Y4).
static const uint8_t ACTUATOR_PEER_MAC[6] = {0x48, 0xCA, 0x43, 0xE5, 0xC3, 0x68};

// Kênh Wi-Fi cố định (phải trùng với actuator-node)
#define WIFI_CHANNEL 1

// Độ tin cậy ESP-NOW: thử lại tối đa 3 lần, cách nhau 50 ms (docs/contracts.md §7)
#define ESPNOW_MAX_RETRIES    3
#define ESPNOW_RETRY_DELAY_MS 50UL

// Giới hạn độ dài 1 dòng Serial JSON / gói ESP-NOW (docs/contracts.md §6, §7)
#define SERIAL_MAX_LINE_BYTES 200

// Chu kỳ in log bộ đếm tx_ok / tx_fail lên gateway (ms)
#define STATS_LOG_INTERVAL_MS 30000UL
