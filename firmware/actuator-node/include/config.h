// config.h — cấu hình ESP-NOW và chu kỳ cho actuator-node (docs/contracts.md §5, §7)
#pragma once

#include <stdint.h>

// Đặt thành 1 sau khi đọc MAC của bridge-node ở lab và điền vào BRIDGE_PEER_MAC bên dưới.
// Khi bằng 0, actuator-node vẫn chạy bình thường qua USB Serial (Y3 / fallback) và Web SoftAP (Y2).
#define ESPNOW_PEER_CONFIGURED 1

// MAC của bridge-node (QSZNTEC ESP32-C6), đọc ở lab (Y4).
static const uint8_t BRIDGE_PEER_MAC[6] = {0xF0, 0xF5, 0xBD, 0x0B, 0xC5, 0x48};

// Chu kỳ gửi heartbeat trạng thái lên gateway (docs/contracts.md §5)
#define HEARTBEAT_INTERVAL_MS 30000UL

// Độ tin cậy ESP-NOW: thử lại tối đa 3 lần, cách nhau 50 ms (docs/contracts.md §7)
#define ESPNOW_MAX_RETRIES    3
#define ESPNOW_RETRY_DELAY_MS 50UL

// Chống dội nút bấm cơ (ms)
#define BUTTON_DEBOUNCE_MS    50UL

// Giới hạn độ dài 1 dòng Serial JSON / gói ESP-NOW (docs/contracts.md §6, §7)
#define SERIAL_MAX_LINE_BYTES 200
