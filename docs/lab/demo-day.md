# Ngày quay demo: cắm dây, chạy, quay

> **Kịch bản quay chi tiết từng bước (thứ tự cảnh, thao tác, tên clip/ảnh): [demo-script.md](demo-script.md).**
> Mục tiêu: **không sửa code logic**. Ở lab chỉ được sửa **tham số kết nối** (cổng COM, MAC, ngưỡng trên CoreIOT).
> Mọi clip đặt tên theo mã điểm, lưu vào một thư mục chung (Drive) để Như Ý dựng video và chèn vào báo cáo.

## 0. Trước khi đi (tối hôm trước)

- [ ] `main` đã có đủ code: PR #9 (actuator + bridge) đã merge, `pins.h` và rule chain đã commit.
- [ ] Laptop: `git pull`, `pip install -r gateway/requirements.txt`, có PlatformIO (đã build được 3 firmware).
- [ ] `firmware/room-node/include/secrets.h`: SSID/mật khẩu hotspot **2.4 GHz, WPA2** (WPA3 không vào được) + token `ss-room-node`.
- [ ] `firmware/actuator-node/include/secrets.h`: tên và mật khẩu SoftAP (hỏi Như Ý, không commit).
- [ ] `gateway/.env` đầy đủ token, Telegram, Gemini key.
- [ ] Điện thoại: bật hotspot, cài sẵn Telegram có bot, sạc đầy để quay.

## 1. Đấu dây

**room-node (YoloUNO)** — cắm USB-C vào laptop:

| Cổng YoloUNO | Module |
|---|---|
| I2C (đỏ) ×2 | DHT20, LCD 16x2 |
| D4–D3 (trắng) | Siêu âm |
| D6–D5 (trắng) | Quạt mini |
| D8–D7 (trắng) | PIR |
| D10–D9 (trắng) | Mắt thu IR |
| A1–A0 (vàng) | Cảm biến ánh sáng |
| Header servo, chân S của D2 | Servo hộp thuốc |

**bridge-node (QSZNTEC, bảng tím)**: cắm USB-C vào laptop (đây là đường gateway ↔ bridge).
**actuator-node (YD-ESP32-C3, có ăng-ten)**: chỉ cấp nguồn như Như Ý đã làm, **không** cắm data vào laptop.
⚠️ Không giữ nút trên mạch C3 khi cấp nguồn (GPIO0/8/9 là chân strapping).

## 2. Thứ tự bật

1. Bật hotspot điện thoại (2.4 GHz, WPA2). Laptop cũng vào hotspot này (mạng trường hay chặn port 1883).
2. **Tắt mọi `sim/room_node_sim.py` và `sim/actuator_sim.py`**, kể cả trên máy bạn khác. Hai chương trình cùng token sẽ đá nhau ra khỏi MQTT liên tục.
3. room-node: bấm RST → NeoPixel xanh lá; trên CoreIOT `ss-room-node` → Latest telemetry cập nhật mỗi 10 s. (PIR cần 60 s khởi động.)
4. Tìm cổng COM của bridge: `pio device list` (cổng mới xuất hiện khi cắm bảng tím).
5. Sửa **một dòng** trong `gateway/.env`: `TRANSPORT=serial:COMx` (COM của bridge).
6. Chạy gateway (chỉ **một** bản): `python gateway/main.py`. Log mong đợi: kết nối CoreIOT, `[bridge] bridge ready ...`, rồi telemetry `actuator` mỗi 30 s.
7. Mở `http://localhost:5000` (web người chăm sóc) và dashboard CoreIOT.

**Nếu mượn phải mạch khác hôm trước** (MAC đổi): đọc MAC trong log khởi động, sửa `BRIDGE_PEER_MAC` (actuator) và `ACTUATOR_PEER_MAC` (bridge) trong `include/config.h`, nạp lại cả hai. MAC cũ: actuator `48:CA:43:E5:C3:68`, bridge `F0:F5:BD:0B:C5:48`.

## 3. Tham số chỉnh ở lab (trên CoreIOT, không đụng code)

**Public link cho người nhà** (dashboard chỉ xem, không cần đăng nhập): in lại bằng
`python coreiot/build_dashboard.py --public` (dòng `PUBLIC LINK:`). Không dán link này lên chỗ công khai.
Dashboard, rule chain và tin Telegram đều dựng lại được bằng code: `coreiot/build_dashboard.py`, `coreiot/update_alerts.py`.

`ss-room-node` → Attributes → **Shared attributes**:

| Key | Mặc định | Khi demo |
|---|---|---|
| `temp_warm` | 30 | nhiệt độ phòng đang đo **+ 1** |
| `temp_hot` | 33 | nhiệt độ phòng **+ 2** (nắm DHT20 trong tay khoảng 1 phút là vượt) |
| `light_night` | 20 | giữ 20 (lấy tay che cảm biến ánh sáng xuống gần 0) |
| `bathroom_presence_cm` | 50 | giữ 50 (đưa tay trước siêu âm < 50 cm = "đang trong nhà tắm") |

📸 Chụp lại bảng shared attributes trước và sau khi chỉnh, cho báo cáo (giải thích demo mode).
Quay xong thì trả `temp_warm`/`temp_hot` về 30/33.

## 4. Danh sách cảnh quay (≈ 1 clip / mã điểm)

| Clip | Mã | Làm gì trước camera | Phải thấy |
|---|---|---|---|
| `T11_dashboard.mp4` | T11 | Lướt dashboard **SilverSense - Family**: header giờ, 6 thẻ số đo, 2 biểu đồ, Home status, Daily insight (AI), khu điều khiển, bảng alarm của cả 3 thiết bị. Mở **public link** (người nhà xem không cần đăng nhập) trên điện thoại. Bấm nút *Dispense pill now* và *Send a hello to the LCD* | Số đo thật cập nhật 10 s; servo quay; LCD hiện "Hi Grandma!" |
| `T12_heat_fan.mp4` | T12, T15 | Nắm DHT20 | Vượt `temp_warm` → quạt mini quay; vượt `temp_hot` → relay CH1 "quạt trần" click + đèn kênh sáng + alarm |
| `T12_night_light.mp4` | T12, T15 | Che cảm biến ánh sáng + vẫy tay trước PIR | Relay CH2 "đèn ngủ" bật |
| `T12_rpc_actuators.mp4` | T11/T12 | ✅ **đã quay hôm 05/12** | — |
| `T13_sos.mp4` | T13 | Bấm nút **C** trên remote (nhắm vào mắt IR, 30 cm–1 m), bấm lại lần 2 | Alarm CRITICAL trên dashboard + Telegram "🆘 SOS: Grandma pressed the emergency button…"; lần 2: "🆘 SOS AGAIN…" |
| `T13_offline.mp4` | T13 | Rút điện room-node, chờ 1–2 phút (đồng hồ trên CoreIOT kiểm tra mỗi phút), cắm lại | Alarm *Room sensor offline* + Telegram "📡 The room sensor has been offline…"; cắm lại → "✅ back online" |
| `T14_ota.mp4` | T14 | Nạp bản **1.0** qua USB: `pio run -d firmware/room-node -e yolo_uno -t upload`. Gói 1.1 **đã gỡ khỏi device** (07/12), nên trước camera gán lại: `ss-room-node` → Details → Edit → ô Firmware chọn *SilverSense Room Node 1.1* → Save (chi tiết: [demo-script.md](demo-script.md) cảnh 9) | NeoPixel xanh dương khi tải → khởi động lại → CoreIOT `current_fw_version` 1.0 → **1.1**, `fw_state` UPDATED |
| `T15_child_device.mp4` | T15, T08 | CoreIOT: `ss-actuator-node` thuộc gateway `ss-gateway`; bật/tắt công tắc quạt trần, đèn ngủ trên dashboard | Relay click, Latest telemetry `ceiling_fan` đổi theo, log gateway in 2 chiều |
| `T06_espnow.mp4` | T06 | Quay cả 3 mạch (actuator không cắm laptop). Rút nguồn actuator vài giây rồi cắm lại | Log `[bridge] espnow tx_ok=... tx_fail=...`; khi rút nguồn `tx_fail` tăng, cắm lại thì chạy tiếp |
| `T07_local_web.mp4` | T07 | Điện thoại vào Wi-Fi SoftAP của actuator, mở `http://192.168.4.1`, bấm bật/tắt; bấm 4 nút trên mạch | Relay đổi; trang web và dashboard đồng bộ |
| `T10_caregiver_ui.mp4` | T10 | Mở `localhost:5000`; **tắt Wi-Fi laptop** rồi bấm quạt/đèn trên web | Relay vẫn đổi khi mất Internet (đi thẳng xuống USB/ESP-NOW) |
| `T08_T09_day.mp4` | T08, T09, T13, T10 | Kịch bản "một ngày của bà", xem mục 5 | Nhắc thuốc, AI báo dậy muộn, nhà tắm, quên thuốc, Telegram |
| `N01_assistant.mp4` | N01 | Nhắn bot Telegram: "How is Grandma today?" rồi "And the evening pills?" (sau kịch bản mục 5). Hỏi thêm 1 câu tiếng Việt để cho thấy bot trả lời theo ngôn ngữ người hỏi | Trả lời nhắc đúng chuyện dậy muộn, quên thuốc trưa, nhà tắm |

📸 Kèm ảnh chụp: toàn bộ mô hình + dây, rule chain, danh sách alarm, tin Telegram, trang web SoftAP, log gateway.

## 5. Kịch bản "một ngày của bà" (một lần quay, ×120: 1 s thật = 2 phút ảo)

Trên `localhost:5000` (demo panel) hoặc `python gateway/demo.py`:

1. **Che kín PIR** (bìa hoặc úp tay), chọn tốc độ **×120**, nhảy tới **05:55**.
2. Khoảng **07:00 ảo** (~30 s thật):
   - servo nhả thuốc, LCD "Uong thuoc", NeoPixel vàng → bấm nút **A** trên remote → NeoPixel xanh (đã uống).
   - **AI** báo `late_wakeup` → alarm *Routine anomaly (AI)* + Telegram (**AI báo sớm hơn luật cố định**).
3. **08:00 ảo**: luật cố định *Late wakeup* kêu → mở PIR ra, vẫy tay (bà đã dậy).
4. Đưa tay trước siêu âm < 50 cm và giữ **khoảng 15 s** (20 phút ảo) → *Long bathroom stay* (CRITICAL) + Telegram. Bỏ tay ra.
5. Nhảy tới **11:58** → 12:00 nhắc thuốc, **không bấm A** → khoảng 12:30 ảo (15 s thật): *Pill missed* + Telegram.
6. Hỏi bot Telegram (clip N01).
7. Bấm **giờ thật (×1)** để kết thúc demo.

Nhảy giờ chỉ đi **tới**, không lùi; làm lại từ đầu thì khởi động lại gateway (trạng thái demo chỉ nằm trong RAM).

## 6. Số đo cho Ch.4 (ghi tay vào bảng)

Đọc giờ trong log gateway, Serial room-node, giờ trên tin Telegram, hoặc tua video từng khung:

| Đo | Cách lấy | Kết quả |
|---|---|---|
| RPC dashboard → room-node → trả lời | đã đo 05/12 | 0,7–2,1 s |
| Dashboard bấm → relay click (qua gateway + ESP-NOW) | tua video | |
| Nóng vượt ngưỡng → relay quạt trần | tua video | |
| SOS bấm → Telegram tới | tua video | |
| Thời gian OTA (bắt đầu tải → báo 1.1) | log Serial / `fw_state` trên CoreIOT | |
| ESP-NOW packet loss | `tx_fail / (tx_ok + tx_fail)` trong log bridge | |

## 7. Lỗi hay gặp

| Triệu chứng | Xử lý |
|---|---|
| room-node không lên CoreIOT | Hotspot phải 2.4 GHz + **WPA2**; laptop/mạch cùng hotspot; tắt mọi room sim |
| Log "connected" lặp mỗi giây | Có 2 chương trình cùng token (sim hoặc 2 bản gateway) → tắt bớt |
| Serial Monitor trống sau RST | YoloUNO USB CDC rớt cổng khi reset → mở lại monitor |
| Công tắc dashboard báo lỗi/timeout | Gateway chưa chạy hoặc `TRANSPORT` sai COM |
| Bấm remote không ăn | Nhắm thẳng vào mắt IR, 30 cm–1 m |
| Relay không đổi, log `tx_fail` tăng | Actuator chưa có nguồn hoặc MAC sai → xem mục 2 |
| ESP-NOW hỏng hẳn | **Fallback**: cắm actuator USB thẳng laptop, `TRANSPORT=serial:<COM actuator>` (cùng giao thức) |
