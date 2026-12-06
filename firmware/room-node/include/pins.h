// pins.h — room-node (YoloUNO, ESP32-S3)
// NƠI DUY NHẤT chứa số chân. Ở lab chạy "gpio_finder" rồi chỉ sửa file này.
// ✅ = đã xác nhận ở lab 2–3. Còn lại là giả thuyết [VERIFY]: YoloUNO có vẻ dùng
// cùng bảng chân với Arduino Nano ESP32 (D2=5, D3=6, D4=7, D5=8, D7=10, D9=18, A0=1).
#pragma once

// ---- I2C (cổng đỏ): DHT20 @0x38, LCD 16x2 @0x21 ----
#define PIN_I2C_SDA        11   // ✅
#define PIN_I2C_SCL        12   // ✅
#define I2C_ADDR_DHT20     0x38
#define I2C_ADDR_LCD       0x21

// ---- Cổng trắng (digital) ----
#define PIN_US_TRIG         6   // cổng D4–D3: siêu âm trig = D3  ✅ lab 04/12
#define PIN_US_ECHO         7   //               siêu âm echo = D4 ✅ lab 04/12
#define PIN_FAN_PWM         8   // cổng D6–D5: quạt mini = D5      ✅ lab 04/12
#define PIN_PIR            10   // cổng D8–D7: PIR = D7            ✅ lab 04/12
#define PIN_IR_RECV        18   // cổng D10–D9: mắt thu IR = D9    ✅ lab 04/12

// ---- Cổng vàng (analog) — dùng ADC1, an toàn khi bật Wi-Fi ----
#define PIN_LIGHT_ADC       1   // cổng A1–A0: cảm biến ánh sáng = A0 ✅ lab 04/12
#define LIGHT_ADC_DARK    474   // ✅ lab 04/12: lấy tay che kín cảm biến
#define LIGHT_ADC_BRIGHT 4095   // ✅ lab 04/12: rọi đèn flash điện thoại (bão hòa); đèn phòng ≈ 3200–3400

// ---- Servo hộp thuốc (header G 5V S) ----
#define PIN_SERVO           5   // chân S của D2 ✅ lab 04/12
#define SERVO_CLOSED_US  1000   // ✅ lab 04/12: mở rồi đóng đúng khi gửi dispensePill
#define SERVO_OPEN_US    1600

// ---- Onboard ----
#define PIN_NEOPIXEL       45   // ✅
#define NEOPIXEL_COUNT      1
#define PIN_LED            48   // ✅ LED D13

// ---- Mã nút remote IR (NEC) — điền sau khi chạy "ir_dump" ở lab ----
// ✅ lab 04/12 (ir_dump): remote của kit OhStem, Protocol=NEC, Address=0x0
#define IR_REMOTE_CONFIGURED true
#define IR_REMOTE_ADDRESS 0x0000
#define IR_BTN_PILL_OK   0x45    // nút "A": đã uống thuốc
#define IR_BTN_SOS       0x47    // nút "C": SOS (C = Cứu)
