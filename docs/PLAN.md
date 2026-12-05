https://github.com/tranhoangkhanh-hkt/silversense-iot.git# SilverSense: Kế hoạch theo task (v2, 03/12/2026)

> Không chia theo giờ: xong task nào thì sang task kế tiếp trong hàng của mình. Đánh dấu `[x]` khi xong rồi commit.
> 🏠 = làm ở nhà, 🔬 = cần thiết bị ở lab. Chốt lịch thiết bị cho cả hai chặng. Huy chuẩn bị bản build room-node trước lượt lab của mình.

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

`K0 contracts` → **Chặng 1, Huy** (room-node → CoreIOT → OTA → bàn giao) → **Chặng 2, Như Ý** (actuator → USB → ESP-NOW/bridge → kiểm thử toàn hệ thống). Hai bạn có thể cùng chuẩn bị báo cáo từ đầu và điền kết quả sau từng lượt lab.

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

## 6. Chặng 1 — Huy phụ trách room-node (YoloUNO)

Huy làm lần lượt H1 → H6. Xem [hướng dẫn từng bước](HANDOVER.md#4-chặng-1--huy-làm-từng-bước) và dùng [contracts.md §3](contracts.md) để đối chiếu dữ liệu và lệnh.

| Tiến độ | ID | Việc | Xong khi | Bằng chứng và mã điểm |
|---|---|---|---|---|
| ✅ Build qua · ⬜ Chờ lab | H1 🏠🔬 | Build mẫu `OTA_update`, dựng project riêng cho `room-node` | `pio run -d firmware/room-node` qua. Khi có mạch, nạp được và thấy log khởi động | Log build/Serial |
| ✅ Build qua · ⬜ Chờ lab | H2 🏠🔬 | Viết I2C scanner, GPIO finder và IR dump. Ghi cách chạy YoloUNO trong [checklist lab](lab/bringup-checklist.md) | Công cụ build được. Ở lab thấy DHT20/LCD, xác minh GPIO và đọc mã remote | Ảnh đấu dây và kết quả dò |
| ✅ Build qua · ⬜ Chờ lab | H3 🏠🔬 | Đọc DHT20 và ánh sáng, gửi telemetry qua ThingsBoard SDK | `temperature`, `humidity` và `light` xuất hiện trên `ss-room-node` với giá trị hợp lý | Latest telemetry, F01/T11 |
| ✅ Build qua · ⬜ Chờ lab | H4 🏠🔬 | Thêm PIR, siêu âm, ngưỡng `bathroom_presence_cm` và remote IR | Dashboard thấy lần lượt thay đổi hiện diện, xác nhận uống thuốc và SOS | Log sự kiện, F04–F06 |
| ✅ Build qua · ⬜ Chờ lab | H5 🏠🔬 | Thêm quạt PWM, LCD, NeoPixel, servo và các RPC theo contract | Lệnh từ CoreIOT chạy đúng trên thiết bị và trả kết quả. Lệnh sai được xử lý | Video điều khiển, F02/F04, T11/T12 |
| ✅ Build 1.0 và 1.1 qua · ⬜ Chờ OTA ở lab | H6 🏠🔬 | Xác minh phân vùng app cho OTA. Thực hiện cập nhật `1.0 → 1.1` từ CoreIOT | Phiên bản báo về đổi sang `1.1` và telemetry tiếp tục sau khi khởi động lại | Log trước/sau và video, F12/T14 |

**Bàn giao để Như Ý bắt đầu Y1.** Huy gửi mã commit của bản build, cấu hình GPIO đã xác minh, cách tái hiện một luồng (thử nóng hoặc tối + chuyển động), log OTA và vị trí bằng chứng. Chạy thử luồng từ room-node qua CoreIOT đến gateway bằng `actuator_sim.py` nếu actuator thật chưa có. Các ca còn chờ thiết bị ghi rõ trạng thái và hẹn lượt kiểm tra.

## 7. Chặng 2 — Như Ý phụ trách actuator-node và bridge-node

Sau bàn giao, Như Ý làm lần lượt Y1 → Y6. Dùng `ESP32-C3-Relay` làm mẫu cho actuator-node và đối chiếu [contracts.md §5–7](contracts.md).

| | ID | Việc | Xong khi | Bằng chứng và mã điểm |
|---|---|---|---|---|
| [ ] | Y1 🏠🔬 | Dựng project cho YD-ESP32-C3 và bài thử relay | Build qua. Ở lab xác nhận active-low/high và điều khiển được CH1, CH2 | Log và ảnh relay |
| [ ] | Y2 🏠🔬 | Thêm bốn nút và web SoftAP | Nút và web đổi đúng relay khi thử trên mạng cục bộ | Video và ảnh web, F08/T07 |
| [ ] | Y3 🏠🔬 | Kết nối actuator trực tiếp với gateway qua USB Serial JSON | `setCeilingFan`, `setNightLight`, `getState` trả đúng. Trạng thái lên khi khởi động, khi đổi và mỗi 30 giây | Log RPC hai chiều, F09/T08/T15 |
| [ ] | Y4 🏠🔬 | Xác định chip QSZNTEC, dựng project cho bridge và thêm log Serial/MAC | Nạp được, Serial đọc được và có MAC hai mạch để cấu hình peer | Log khởi động và MAC lab |
| [ ] | Y5 🏠🔬 | Thêm ESP-NOW kênh 1 và bridge chuyển nguyên JSON giữa ESP-NOW và USB Serial | Thấy yêu cầu và phản hồi hai chiều, có bộ đếm gửi thành công/thất bại và thử lại theo contract | Log ping-pong, F09/T06 |
| [ ] | Y6 🔬 | Kiểm thử từ room-node qua CoreIOT/gateway đến relay thật và thử lại phương án USB. Bổ sung cách thử actuator/bridge và kết quả vào checklist lab | Kịch bản nóng và tối + chuyển động tác động đúng relay. Ghi rõ tuyến nào đã kiểm chứng | Kết quả tích hợp, T12/T15 và T06 nếu tuyến ESP-NOW đạt |

## 8. Thứ tự ở lab

1. YoloUNO: blink + Serial → I2C scanner (thấy `0x38`, `0x21`) → GPIO finder → sửa `pins.h` → IR dump → ghi mã nút.
2. room-node đầy đủ → CoreIOT (port 1883 bị chặn thì dùng hotspot).
3. **OTA 1.0 → 1.1, quay video ngay** (bằng chứng T14).
4. Mạch C3: chip, relay test (active-low?), web server.
5. QSZNTEC: chip → chọn platform → ESP-NOW ping-pong → bridge ↔ gateway. **Hỏng thì dùng fallback USB.**
6. Chạy end-to-end với RuleChain, quay clip từng mã điểm, chạy script đo K12.

**Mang theo:** laptop đã cài driver CH340/CP210x, cáp USB-C + USB-B, điện thoại phát hotspot, `secrets.h` / `.env` đã điền token.

## 9. Báo cáo chung và kế hoạch commit

Dùng chung bản nguồn **tiếng Anh** trong `report/`, dựa trên template LMS. Chốt trước người chỉnh từng phần để tránh ghi đè khi cùng làm. Như Ý tổng hợp và xuất PDF sau khi hai bạn duyệt. Khánh cung cấp nội dung cloud/gateway/AI và số đo K12 cho Ch.4.

| | ID | Người phụ trách | Đầu ra |
|---|---|---|---|
| [ ] | HR1 | Huy | Ch.2 và phần room-node trong Ch.3. Gồm sơ đồ, phần cứng, luồng telemetry/RPC, bảng F-code ↔ T-code và kết quả OTA |
| [ ] | HR2 | Huy | Ch.4–5 từ các ca kiểm thử và số đo của nhóm. Đối chiếu kết quả room-node/relay với mục tiêu và mô tả hạn chế đã quan sát |
| [ ] | YR1 | Như Ý | Khung báo cáo, bảng Submission/Task Assignment/Self-assessment và Ch.1 với ≥5 tài liệu IEEE. Chuẩn bị kịch bản video ≤10 phút theo mã điểm và mô hình demo |
| [ ] | YR2 | Như Ý | Phần actuator/bridge trong Ch.3, Ch.6 và README tương ứng. Hai bạn ghi phần mình dùng AI vào `docs/ai-usage.md`, Như Ý tổng hợp Appendix, dựng video và xuất `[ClassCode]_[GroupCode]_IoTReport.pdf` |

Mục tiêu **8 commit đầu ra mỗi người**. Huy có H1–H6 + HR1–HR2, Như Ý có Y1–Y6 + YR1–YR2. Mỗi người commit công việc mình thực hiện bằng danh tính Git của mình. Kiểm tra lịch sử sau khi merge bằng `git shortlog -sne main` và đối chiếu cách tính chính thức trên LMS.
