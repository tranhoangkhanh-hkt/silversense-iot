# Phần cứng SilverSense: mạch, module, cổng cắm, cạm bẫy

> Ai đọc: **Huy (bắt buộc trước khi viết firmware và lên lab)**, Như Ý (Ch.2 danh sách phần cứng).
> `[VERIFY]` = giả định chưa kiểm chứng trên mạch thật. Ở lab kiểm chứng xong thì sửa file này + `pins.h` và bỏ nhãn.
> Số chân trong code chỉ lấy từ `firmware/<node>/include/pins.h`. Tên key/RPC lấy từ `docs/contracts.md`.

## 1. Ba mạch điều khiển và vai trò

| Mạch | Chip | Đặc điểm | Vai trò |
|---|---|---|---|
| **YoloUNO** (OhStem, khuôn Arduino UNO, vỏ xanh) | ESP32-S3-WROOM-1 **N16R8** (16 MB flash, 8 MB PSRAM) | USB-C; `VIN` 6–12 V; nút BOOT/RST; LED D13 (GPIO48); NeoPixel "Neo" (GPIO45); 4 cổng vàng (analog), 4 cổng trắng (digital), 4 cổng đỏ (I2C); header servo `G 5V S` (S = D2, D13, D12, D11) | **room-node**: cảm biến, LCD, servo, quạt mini, IR, OTA. Nối **thẳng** CoreIOT qua Wi-Fi |
| **YD-ESP32-C3-4IN4OUT** (vỏ nhựa trong, ăng-ten ngoài) | **ESP32-C3** | 4 relay **GPIO4/5/6/7** (**active-high ✅** xác minh trên mạch lab 07/12); 4 nút **GPIO0/1/8/9**; USB-B (USB-to-Serial); jack DC + cổng XT60. Repo mẫu của thầy có branch `ESP32-C3-Relay` viết cho chính mạch này | **actuator-node**: relay quạt trần (CH1), đèn ngủ (CH2), 4 nút tay, web server SoftAP (T07), ESP-NOW (T06) |
| **QSZNTEC** (bảng mạch tím, vỏ trần) | ESP32-C6 ✅ | 4 relay Songle 5 V (COM/NO/NC, 10 A); 4 ngõ vào cách ly quang; nguồn jack DC + cầu đấu V+; USB-C; BOOT/RESET; header UEXT1/UEXT2 | **bridge-node**: chỉ chuyển ESP-NOW ↔ USB serial, không dùng relay (nên không phụ thuộc pinout relay chưa biết) |

- Biết chip chính xác: lúc upload, PlatformIO/esptool in dòng `Chip is ESP32-C3...`, hoặc chạy `esptool.py chip_id`.
- Nếu QSZNTEC là **ESP32-C6**: platform `espressif32` chính thức (Arduino core 2.x) **không hỗ trợ C6**, phải dùng platform **pioarduino** (Arduino core 3.x). API ESP-NOW giữa core 2.x và 3.x khác nhau một chút.
- **Relay**: COM (chân chung), NO (bình thường hở, đóng khi relay bật), NC (bình thường đóng). Đấu tải DC: nguồn(+) → COM, NO → tải(+), tải(−) → nguồn(−). **Chỉ dùng điện áp thấp DC trong lab, không đấu 220 V.**

## 2. Module OhStem (cắm thẳng bằng dây 4 chân)

Màu viền module = màu cổng: **đỏ = I2C**, **vàng = analog**, **trắng/xanh dương = digital**.

| Module | Tín hiệu | Ghi chú |
|---|---|---|
| DHT20 (nhiệt độ/độ ẩm) | I2C `0x38` | |
| LCD 16x2 | I2C `0x21` (33 thập phân) | chỉ in chữ không dấu |
| Cảm biến ánh sáng | analog | chiều tăng/giảm `[VERIFY]` (contracts: 100 = sáng nhất) |
| PIR (chuyển động) | digital | cần khởi động 30–60 s |
| Siêu âm (khoảng cách) | digital, **2 tín hiệu** (trig/echo) | thư viện `HCSR04.h` |
| Mắt thu IR + remote | digital | mã nút NEC phải đọc ở lab (IR dump) |
| **Quạt mini** | digital **PWM**, chạy trực tiếp bằng `analogWrite`, không cần relay | |
| Servo | header `G 5V S` | hộp thuốc |
| LED RGB 4 bóng, độ ẩm đất, relay mini, công tắc USB, bơm | — | không dùng (relay mini, công tắc USB để dự phòng) |

**Quy ước cổng OhStem:** cổng ghi "X–Y" có 2 dây tín hiệu; module **một tín hiệu dùng chân Y** (nhãn thứ hai). Ví dụ: ánh sáng ở cổng A1–A0 đọc `A0`; quạt ở cổng D6–D5 dùng `D5`; siêu âm ở cổng D4–D3 dùng D3 (trig) và D4 (echo).

## 3. Gán cổng cho room-node (YoloUNO)

| Cổng YoloUNO | Module | Chân Arduino | GPIO |
|---|---|---|---|
| I2C1 (đỏ) | DHT20 | SDA/SCL | 11 / 12 ✅ |
| I2C2 (đỏ) | LCD 16x2 | SDA/SCL | 11 / 12 ✅ |
| D4–D3 (trắng) | Siêu âm | trig D3, echo D4 | 6, 7 `[VERIFY]` |
| D6–D5 (trắng) | Quạt mini | D5 (PWM) | 8 `[VERIFY]` |
| D8–D7 (trắng) | PIR | D7 | 10 `[VERIFY]` |
| D10–D9 (trắng) | Mắt IR | D9 | 18 `[VERIFY]` |
| A1–A0 (vàng) | Ánh sáng | A0 | 1 (ADC1, an toàn khi bật Wi-Fi) `[VERIFY]` |
| Servo `S` D2 | Servo hộp thuốc | D2 | 5 `[VERIFY]` |
| Onboard | NeoPixel / LED | — | 45 ✅ / 48 ✅ |

- ✅ = đã xác nhận ở lab 2–3. Các GPIO còn lại là **giả thuyết**: YoloUNO có vẻ dùng **cùng bảng chân với Arduino Nano ESP32** (D13 = GPIO48 và SDA/SCL = 11/12 đều khớp). Theo bảng đó: D2=5, D3=6, D4=7, D5=8, D6=9, D7=10, D8=17, D9=18, D10=21, D11=38, D12=47, D13=48; A0..A3 = GPIO1..4.
- File `boards/yolo_uno.json` trong repo mẫu dùng variant `m5stack_atoms3`, nên macro `D3`, `A0`… **sai với YoloUNO**. Code phải dùng **số GPIO thô** trong `pins.h`.

## 4. actuator-node (YD-ESP32-C3)

- Relay CH1 = "quạt trần", CH2 = "đèn ngủ", CH3/CH4 dự phòng. Trạng thái nhìn bằng **LED của từng kênh + tiếng click**. Nếu lab có nguồn 12 V và đèn/LED DC thì đấu thêm qua COM/NO.
- 4 nút trên mạch = điều khiển tay (nhấn ngắn đảo relay tương ứng), dựa trên `relay_toggle_task` trong code mẫu.
- Phản ứng nóng 2 mức: > `temp_warm` → **quạt mini trên room-node** (RPC trực tiếp); > `temp_hot` → thêm **relay "quạt trần"** trên actuator-node (đi qua gateway, chứng minh T15).

## 5. Repo mẫu của môn (dùng lại, phải ghi nguồn trong báo cáo)

https://github.com/nhanksd85/YoloUNO_PlatformIO, mỗi branch một dự án:

| Branch | Dùng cho |
|---|---|
| `OTA_update` | **room-node**: ThingsBoard Arduino SDK (`thingsboard/ThingsBoard@^0.15.0`) lo MQTT + RPC + attributes + OTA trong một thư viện; partition 2 vùng app (T14) |
| `ESP32-C3-Relay` | **actuator-node**: relay + nút + web server cho chính mạch YD-ESP32-C3 (T07) |
| `Webserver` | ESPAsyncWebServer + LittleFS + WebSocket (tham khảo cho T07) |
| `DHT20_LCD`, `LED_NEO_Blinky`, `Thingsboard` | Mẫu đọc DHT20 + LCD, NeoPixel, MQTT cơ bản |

Code lab 3 của nhóm dùng lại được: cấu trúc task FreeRTOS, binary semaphore `xSemNewReading`, **average filter** (5 mẫu, cách 100 ms) + **EMA** (α = 0.3) cho DHT20.
Tài liệu OhStem cho YoloUNO (Arduino): https://docs.ohstem.vn/en/latest/yolo_uno/arduino_yolo_uno.html

**Không học theo** việc repo mẫu (và AFES) hardcode Wi-Fi, token, khóa: repo này dùng `secrets.h` (gitignore) + `secrets.example.h`.

## 6. Cạm bẫy

1. ESP-NOW và Wi-Fi trên cùng board phải **chung kênh**. actuator-node phát SoftAP ở kênh cố định **1**, bridge cũng kênh 1.
2. ADC2 đọc không ổn khi Wi-Fi bật → cảm biến ánh sáng phải ở chân ADC1.
3. Relay **active-low**; relay, servo, quạt không kéo hết nguồn từ USB laptop được; đấu COM/NO cho đúng.
4. Thiếu USB CDC build flags (ESP32-S3) thì Serial Monitor trống trơn.
5. OTA cần partition table có **2 vùng app**; firmware quá lớn thì OTA hỏng.
6. Siêu âm và PIR nhiễu, có độ trễ → lọc + debounce; PIR cần khởi động 30–60 s.
7. RPC **phải trả lời** response topic, nếu không dashboard báo timeout.
8. Port 1883 bị chặn ở mạng trường → phát hotspot điện thoại.
9. Không commit token/mật khẩu. CI có gitleaks quét toàn bộ lịch sử.
10. Không dùng macro `D3`/`A0` (xem §3).
11. ESP32-C3 ít GPIO; tránh chân flash/strapping khi dò chân.
12. Nút trên mạch C3 dùng GPIO0/8/9 là chân strapping: **không giữ nút khi cắm nguồn**, nếu không mạch vào chế độ nạp.
13. Chạy room-node thật thì **tắt `sim/room_node_sim.py`**: hai bên dùng chung token sẽ đá nhau khỏi broker liên tục.

## 7. Phải kiểm chứng ở lab

1. Chip của QSZNTEC (C3/C6) và cách nạp.
2. GPIO thật của các cổng YoloUNO (sketch GPIO finder) → sửa `pins.h`.
3. Mã NEC của nút remote IR dùng cho "đã uống thuốc" và "SOS" (sketch IR dump) → `IR_BTN_*` trong `pins.h`.
4. Nguồn cho 2 mạch relay (adapter bao nhiêu V, cắm cổng nào); relay active-low hay active-high.
5. Driver USB-serial cho mạch C3 (CH340/CP210x) trên laptop.
6. Port 1883 ở mạng trường.
7. Chiều của cảm biến ánh sáng (sáng thì giá trị tăng hay giảm).

## 8. Thứ tự bring-up ở lab

- **Huy:** YoloUNO blink/Serial → I2C scanner (`0x38`, `0x21`) → GPIO finder → thử từng module và đọc mã IR → room-node lên CoreIOT → **OTA 1.0 → 1.1 và quay video** → bàn giao.
- **Như Ý:** xác minh mạch C3, relay và nút → web SoftAP → thử qua USB với gateway → xác định chip QSZNTEC, nạp bridge → ESP-NOW ping-pong → kiểm thử toàn hệ thống qua bridge. Nếu cần, chạy lại qua USB và ghi rõ tuyến đã thử.
- **Cả nhóm:** lưu video và số đo theo mã điểm. Xem [PLAN.md](PLAN.md) để đối chiếu đầu ra của từng mốc.
