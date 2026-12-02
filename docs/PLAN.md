# SilverSense: Kế hoạch theo task (v1, 02/12/2026)

> Không chia theo giờ: xong task nào thì sang task kế tiếp trong hàng của mình. Đánh dấu `[x]` khi xong rồi commit.
> 🏠 = làm ở nhà, 🔬 = cần thiết bị ở lab. **Mục tiêu: trước buổi lab thứ Sáu, mọi thứ 🏠 phải xong và build được.**

## 1. Mục tiêu điểm

`Điểm = min(8, kỹ thuật) + báo cáo (2) + min(1, bonus)` → 10 = 8 + 2 + 1

| Nhóm | Mã | Điểm | Ghi chú |
|---|---|---|---|
| **Lõi, bắt buộc xong** | T11, T12, T13, T08, T15, T10, T14 | 8.5 | Chỉ T14 cần thiết bị; phần còn lại làm xong ở nhà bằng simulator |
| **Đệm** | T07, T09, T06 | 3.5 | Bù cho mục nào bị chấm "partial" |
| **Bonus** | N01 | 1.0 | Dùng chung Telegram bot với T13 |

Tổng kế hoạch là 12 điểm kỹ thuật, chỉ cần 8: các mục lõi có bị chấm "partial" thì vẫn còn đệm.

## 2. Cắt bớt cho vừa sức

- Không làm TinyML (T04/T05), T01–T03, N02–N07.
- Gateway đọc dữ liệu room-node bằng cách **poll CoreIOT REST API** vài giây một lần. Không làm thêm đường local riêng (chỉ làm nếu REST bị chặn).
- T11 **không phụ thuộc** Solution template "Assisted living". Bằng chứng T11 = device profile + dashboard + widget điều khiển (RPC).
- Demo mode tối giản: `time_scale` + `demoJump`, chỉ 1 kịch bản dữ liệu.
- room-node dùng **ThingsBoard Arduino SDK** như branch `OTA_update` của thầy: một thư viện lo cả MQTT, RPC, attributes và OTA.
- Wokwi là tùy chọn. Ở nhà chỉ bắt buộc firmware `pio run` build được + simulator Python.
- **Fallback:** ESP-NOW hỏng ở lab → cắm actuator-node thẳng USB vào laptop, cùng giao thức serial JSON → vẫn giữ T08/T15.

## 3. Đường găng

`K0 contracts` → `H2–H4 firmware build được` → **Lab thứ Sáu** (bring-up → room-node lên CoreIOT → OTA → ESP-NOW/fallback) → quay video từng mã điểm → báo cáo Ch.3–4.

## 4. Việc chung (làm ngay)

- [ ] **0a** Kiểm tra LMS: nhóm đã đăng ký chưa, mã nhóm, mã lớp (CC01/CC02), lịch demo/vấn đáp. Ai rảnh làm.
- [ ] **0b** Huy: hỏi lịch lab thứ Sáu, xin mượn YoloUNO + kit OhStem, mạch YD-ESP32-C3, mạch QSZNTEC, adapter nguồn, cáp.
- [ ] **0c** Khánh: email thầy hỏi: (1) "Templates" trong T11 có bắt buộc Solution template không; (2) dùng 2 mạch relay của lab làm node phụ có hợp lệ không; (3) T15 tự viết gateway theo Gateway MQTT API có được không; (4) synthetic data cho T09 và demo mode tua giờ có được chấp nhận nếu khai báo rõ.

> **Trạng thái 03/12:** Khánh xong K0–K11 (chạy bằng simulator). Bàn giao firmware cho Huy: đọc [`HANDOVER.md`](HANDOVER.md).

## 5. Khánh (vai B: Cloud, Gateway, AI, DevOps)

| | ID | Việc | Xong khi | Bằng chứng báo cáo | Mã |
|---|---|---|---|---|---|
| [x] | K0 🏠 | Khung repo, `.gitignore`, `secrets.example.h`, `.env.example`, **`docs/contracts.md`** (F-code, telemetry key, RPC, serial JSON, `pins.h`) | 2 bạn pull về và code song song theo contracts | — | — |
| [x] | K1 🏠 | Khảo sát CoreIOT: tạo 3 device + profile, lấy token; thử REST login + đọc telemetry; kiểm tra notification, customer | Script Python đọc được telemetry | — | T11 |
| [x] | K2 🏠 | `sim/room_node_sim.py`: gửi telemetry/event giả, trả lời RPC | Thấy dữ liệu ở Latest telemetry | log | T11 |
| [x] | K3 🏠 | Dashboard: biểu đồ, đồng hồ, bảng alarm, nút RPC, customer cho người nhà; export JSON vào `coreiot/` | Điều khiển được simulator từ dashboard | screenshot | T11 |
| [x] | K4 🏠 | RuleChain: ấm → `setBedsideFan`; nóng → `setCeilingFan` (child qua gateway); tối + motion → `setNightLight`; sos / pill_missed / bathroom → alarm | Đổi giá trị simulator → RPC tới đúng thiết bị | screenshot RuleChain | T12 |
| [x] | K5 🏠 | Alarm → Telegram bot | Điện thoại nhận tin nhắn | screenshot | T13 |
| [x] | K6 🏠 | Gateway lõi: transport (serial/tcp), Gateway MQTT API, `sim/actuator_sim.py` | actuator là child device; bấm dashboard → relay giả đổi → trạng thái lên lại | log 2 chiều | T08, T15 |
| [x] | K7 🏠 | Scheduler + virtual clock: thuốc → `dispensePill`, quá hạn → `pill_missed`, nhà tắm lâu, dậy muộn | Với ×120, `pill_missed` hiện ra trong khoảng 1 phút | log | T08 |
| [x] | K8 🏠 | Web UI gateway (Flask): trạng thái, nút điều khiển, demo panel | Mở `localhost:5000` bấm được | screenshot | T10 |
| [x] | K9 🏠 | AI: sinh 30 ngày synthetic data có nhãn → z-score theo giờ → precision/recall → gửi `anomaly_*` | Có bảng metric + alarm `late_wakeup` | confusion matrix | T09 |
| [x] | K10 🏠 | N01: Telegram "How is Mom today?" → LLM tóm tắt `daily_summary` | Bot trả lời đúng ngữ cảnh | screenshot chat | N01 |
| [ ] | K11 🏠 | CI: GitHub Actions chạy `pio run` 3 firmware + `pytest` | Badge xanh | screenshot | — |
| [ ] | K12 🏠 | Script đo: log timestamp (sensor → dashboard, dashboard → relay, alarm → Telegram, thời gian OTA) | Ra file CSV | Ch.4 | — |

## 6. Huy (vai A: Firmware & phần cứng)

| | ID | Việc | Xong khi | Bằng chứng | Mã |
|---|---|---|---|---|---|
| [ ] | H0 🏠 | Cài VS Code + PlatformIO, clone repo mẫu, build branch `OTA_update` | `pio run` OK | — | — |
| [ ] | H1 🏠 | `firmware/lab-tests/`: i2c_scanner, gpio_finder, ir_dump, relay_test | Build OK | — | — |
| [ ] | H2 🏠 | room-node: `pins.h`, DHT20, ánh sáng, PIR, siêu âm, LCD, NeoPixel, servo, quạt PWM, IR; telemetry + RPC + shared attributes theo `contracts.md` | Build OK (+ Wokwi nếu kịp) | — | T11, T12 |
| [ ] | H3 🏠🔬 | OTA cho room-node (từ `OTA_update`, partition 2 app) | Ở lab: đổi 1.0 → 1.1 qua CoreIOT | log version trước/sau, video | T14 |
| [ ] | H4 🏠🔬 | actuator-node từ `ESP32-C3-Relay`: relay, 4 nút, web server SoftAP, nhận lệnh serial JSON | Build OK; ở lab bật/tắt được qua web | screenshot web | T07 |
| [ ] | H5 🏠🔬 | ESP-NOW actuator ↔ bridge (ACK + retry); bridge-node: ESP-NOW ↔ serial JSON | Build OK; ở lab có log ping-pong | log | T06 |
| [ ] | H6 🏠 | `docs/lab/bringup-checklist.md`: cắm dây từng cổng, thứ tự, output mong đợi | Ở lab dùng được ngay | ảnh đấu dây | — |

## 7. Như Ý (vai C: Báo cáo, video)

| | ID | Việc | Xong khi |
|---|---|---|---|
| [ ] | Y1 🏠 | Dựng khung báo cáo **tiếng Anh** từ template + bảng Submission / Task Assignment / Self-assessment | File có đủ heading |
| [ ] | Y2 🏠 | Ch.1: problem statement có số liệu, related solutions (2–4), objectives đo được, bảng F-code (lấy từ `contracts.md`), scope | ≥5 tài liệu IEEE, không lấy blog/forum |
| [ ] | Y3 🏠 | Ch.2: sơ đồ kiến trúc (draw.io), functional decomposition, các layer, bảng mapping F-code ↔ T-code, danh sách phần cứng | Đủ hình 2.1, 2.2, bảng 2.1, 2.2 |
| [ ] | Y4 🏠 | Kịch bản video (mỗi mã điểm 1 cảnh, có timestamp) + mô hình nhà carton | Kịch bản ≤10 phút |
| [ ] | Y5 🏠 | `docs/ai-usage.md` + Appendix khai báo dùng AI | — |
| [ ] | Y6 🔬 | Sau lab: Ch.3–6 từ screenshot/log/số đo, README khớp Ch.6, xuất PDF `[ClassCode]_[GroupCode]_IoTReport.pdf` | Nộp LMS |

## 8. Thứ Sáu ở lab (theo thứ tự)

1. YoloUNO: blink + Serial → I2C scanner (thấy `0x38`, `0x21`) → GPIO finder → sửa `pins.h` → IR dump → ghi mã nút.
2. room-node đầy đủ → CoreIOT (port 1883 bị chặn thì dùng hotspot).
3. **OTA 1.0 → 1.1, quay video ngay** (bằng chứng T14).
4. Mạch C3: chip, relay test (active-low?), web server.
5. QSZNTEC: chip → chọn platform → ESP-NOW ping-pong → bridge ↔ gateway. **Hỏng thì dùng fallback USB.**
6. Chạy end-to-end với RuleChain, quay clip từng mã điểm, chạy script đo K12.

**Mang theo:** laptop đã cài driver CH340/CP210x, cáp USB-C + USB-B, điện thoại phát hotspot, `secrets.h` / `.env` đã điền token.
