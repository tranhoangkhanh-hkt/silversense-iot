// pins.h — actuator-node (YD-ESP32-C3-4IN4OUT)
// Theo repo mẫu branch ESP32-C3-Relay và Tasmota template của mạch này.
#pragma once

// ---- 4 relay, ACTIVE-LOW: ghi LOW = relay đóng (bật) [VERIFY ở lab] ----
#define PIN_RELAY_CEILING_FAN  4   // CH1 = "quạt trần"
#define PIN_RELAY_NIGHT_LIGHT  5   // CH2 = "đèn ngủ"
#define PIN_RELAY_CH3          6   // dự phòng
#define PIN_RELAY_CH4          7   // dự phòng
#define RELAY_ON   LOW
#define RELAY_OFF  HIGH

// ---- 4 nút bấm tay (nhấn ngắn = đảo relay tương ứng) ----
// GPIO0/8/9 là chân strapping: KHÔNG giữ nút khi cắm nguồn (mạch sẽ vào chế độ nạp).
#define PIN_BTN_1  0
#define PIN_BTN_2  1
#define PIN_BTN_3  8
#define PIN_BTN_4  9

// ---- ESP-NOW / SoftAP ----
#define WIFI_CHANNEL  1   // phải trùng với bridge-node (xem docs/contracts.md §7)
