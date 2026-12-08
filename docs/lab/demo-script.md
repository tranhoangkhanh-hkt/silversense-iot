# Kịch bản quay demo SilverSense: từ lúc nhận thiết bị tới lúc quay xong

> Làm **đúng thứ tự** từ trên xuống. Mỗi cảnh ghi rõ: ai làm gì, bấm nút nào, camera quay cái gì, phải thấy gì, tên file clip/ảnh.
> File này dùng cùng [demo-day.md](demo-day.md): demo-day là bảng tra nhanh và mục đo số liệu (§6); file này là kịch bản chi tiết.
> Video nộp **≤ 10 phút**: quay từng cảnh thành clip riêng, Như Ý cắt ghép theo thứ tự câu chuyện, lồng lời thoại tiếng Anh (cột *Narration*).

> **Đổi cách quay từ 08/12** (sau buổi lab 07/12 quay mãi không xong cảnh 1):
> - **Cảnh 1 và 2 (hai buổi sáng, giờ ảo ×120) không diễn tay nữa.** Bấm một nút trên `localhost:5000`, gateway tự phát 3 loại sự kiện của bà (cử động, nút uống thuốc, nhà tắm) theo **kịch bản** (scripted scene). Đồng hồ ảo, LCD, đèn, AI, alarm, Telegram đều chạy **thật**. Lần nào chạy cũng ra y hệt, nên mỗi cảnh quay **một lần**.
> - Trong lúc kịch bản chạy, PIR/remote/siêu âm thật **bị bỏ qua**: người đi ngang qua không phá được cảnh. Web UI hiện khung vàng ghi rõ cảnh này là kịch bản, nên video tự khai báo đúng sự thật.
> - Để chứng minh cảm biến là thật: thêm **cảnh 0b "Live sensors"** quay ở giờ thật (vẫy tay, bấm remote, đưa bìa trước siêu âm → thấy sự kiện hiện ngay).
> - Mọi cảnh còn lại là giờ thật, mỗi clip 20–60 s; hỏng clip nào quay lại clip đó.
> - Gateway mới: LCD được gửi lại giờ mỗi 10 s (hết đứng ở 05:55 hay lệch giờ), tin Telegram ghi đúng giờ ảo, có nút **Clear all alarms** và nút đặt ngưỡng nóng tự động.
> - **Máy chạy gateway phải `git pull` bản mới** (A5) rồi mới chạy `python gateway/main.py`. Kiểm tra: khung *Demo* trên `localhost:5000` có nút **▶ A normal morning**.

## 0. Phân vai trong buổi quay

| Người | Việc |
|---|---|
| **Khánh** (laptop) | Chạy lệnh, bấm trên web người chăm sóc (`localhost:5000`) và CoreIOT, **quay màn hình**. "Laptop" trong file này = **máy đang chạy `gateway/main.py`** và cắm bridge (07/12 là máy Như Ý) |
| **Huy** (tay) | Thao tác vật lý: che/mở PIR, cầm DHT20, đưa bìa trước siêu âm, bấm remote, rút/cắm điện |
| **Như Ý** (camera) | Quay mô hình bằng **điện thoại 2**, chụp ảnh cho báo cáo, ghi giờ ra giấy |

**Điện thoại 1** (của Khánh): phát hotspot + mở Telegram (group) + public link. **Điện thoại 2** (của Như Ý): camera + vào Wi-Fi SoftAP ở cảnh 7.
Điện thoại đang phát hotspot thường **không** vào được Wi-Fi khác cùng lúc, nên cảnh SoftAP phải dùng điện thoại 2.

**Quay màn hình**: OBS Studio (khuyên dùng) hoặc `Win + Alt + R` (Xbox Game Bar, chỉ quay một cửa sổ).
**Mẹo ghép hình**: đầu mỗi lần quay, **vỗ tay một cái** trước camera và để micro laptop nghe thấy. Như Ý dùng tiếng vỗ tay để khớp clip camera với clip màn hình.

**Thư mục chung** (Drive): `SilverSense_demo/clips/` (video) và `SilverSense_demo/figures/` (ảnh báo cáo).
Tên clip: `Sxx_<mã điểm>_<nội dung>_cam.mp4` (điện thoại quay mô hình) và `..._scr.mp4` (quay màn hình laptop).

---

## PHẦN A. Nhận thiết bị và dựng hệ thống (~45 phút, không quay video, chỉ chụp ảnh)

### A1. Kiểm đồ khi mượn (tick từng món)

- [ ] **YoloUNO** (vỏ xanh) + cáp **USB-C có truyền dữ liệu**
- [ ] DHT20, LCD 16x2, PIR, siêu âm, cảm biến ánh sáng, mắt thu IR + **remote (có pin)**, quạt mini (servo hộp thuốc: **bỏ từ 08/12**, hỏng)
- [ ] **7 dây 4 chân** OhStem (cho 7 module cắm cổng) (servo đã bỏ)
- [ ] **YD-ESP32-C3** (vỏ nhựa trong, có ăng-ten) + cáp **USB-B** + cục sạc USB 5 V (hoặc cổng USB thứ 2 của laptop)
- [ ] **QSZNTEC** (bảng mạch tím) + cáp **USB-C**
- [ ] Mô hình nhà carton, băng keo, **1 tấm bìa nhỏ** (làm "người trong nhà tắm" trước siêu âm), 1 cốc giấy (úp che PIR khi cần yên tĩnh, ví dụ cảnh 5)

### A2. Đấu dây room-node (YoloUNO), **rút USB trước khi cắm dây**

Quy tắc: **màu viền module = màu cổng**. Dây 4 chân có khóa, chỉ cắm được một chiều, không cần để ý màu từng sợi trong cáp.

| # | Module | Cắm vào cổng | Màu cổng | Đặt ở đâu trong mô hình nhà |
|---|---|---|---|---|
| 1 | DHT20 (nhiệt độ, độ ẩm) | I2C (cổng thứ nhất) | **đỏ** | Phòng ngủ, chỗ tay với tới được (để cầm làm nóng) |
| 2 | LCD 16x2 | I2C (cổng thứ hai) | **đỏ** | Tường phòng ngủ, quay ra camera |
| 3 | Siêu âm | **D4–D3** | trắng | Cửa nhà tắm, mặt cảm biến hướng ra **khoảng trống > 1 m** |
| 4 | Quạt mini | **D6–D5** | trắng | Cạnh giường (= "quạt đầu giường") |
| 5 | PIR | **D8–D7** | trắng | Phòng ngủ, hướng vào giường |
| 6 | Mắt thu IR | **D10–D9** | trắng | Chỗ thoáng, bấm remote dễ trúng |
| 7 | Cảm biến ánh sáng | **A1–A0** | **vàng** | Phòng ngủ, chỗ lấy tay che được |
| 8 | ~~Servo (hộp thuốc)~~ | — | — | **Bỏ từ 08/12 (servo hỏng).** Nhắc thuốc chỉ bằng LCD + NeoPixel vàng, xác nhận bằng nút A remote. Firmware không cần sửa |

NeoPixel và LED trên mạch dùng luôn, không cắm gì. Ảnh: `fig02_wiring_room_node.jpg` (chụp từ trên xuống, thấy rõ cổng nào cắm module nào).

### A3. Hai mạch relay

- **bridge-node (QSZNTEC, tím)**: cắm USB-C vào laptop. Đây là đường gateway ↔ bridge (USB serial).
- **actuator-node (YD-ESP32-C3)**: cắm USB-B vào **cục sạc 5 V**, không cắm vào laptop. Như vậy relay chỉ nhận lệnh qua ESP-NOW.
  ⚠️ **Không giữ nút nào trên mạch C3 khi cấp nguồn** (GPIO0/8/9 là chân strapping, giữ nút thì mạch vào chế độ nạp).
- Dán nhãn giấy cạnh relay: **CH1 = "Ceiling fan"**, **CH2 = "Night light"** (camera đọc được).

Ảnh: `fig03_wiring_relays.jpg` (actuator + bridge + nhãn CH1/CH2).

### A4. Mạng

1. Điện thoại 1 → bật hotspot: băng tần **2.4 GHz**, bảo mật **WPA2** (WPA3 thì mạch không vào được). Tên/mật khẩu phải trùng `firmware/room-node/include/secrets.h`.
2. Laptop vào **cùng hotspot đó**. Không dùng Wi-Fi trường, vì mạng trường hay chặn port 1883.

### A5. Nạp firmware (mở PowerShell ở thư mục gốc `silversense-iot`)

Cắm **từng mạch một** để biết COM nào là mạch nào:

```powershell
git pull
```

```powershell
pio device list
```

Ghi lại COM: room-node = `COM__`, bridge = `COM__`. Actuator cắm tạm vào laptop để nạp rồi chuyển sang sạc (COM `__`).

1. **room-node, bản 1.0** (bắt buộc là 1.0, để cảnh OTA nâng lên 1.1):

```powershell
pio run -d firmware/room-node -e yolo_uno -t upload --upload-port COM5
```

2. **actuator-node** (cắm USB-B vào laptop để nạp xong thì chuyển sang cục sạc):

```powershell
pio run -d firmware/actuator-node -e esp32c3 -t upload --upload-port COM6
```

3. **bridge-node**:

```powershell
pio run -d firmware/bridge-node -e esp32c6 -t upload --upload-port COM7
```

Nạp lỗi "Failed to connect": giữ **BOOT**, bấm **RST**, thả **BOOT**, nạp lại.

### A6. Kiểm tra từng mạch (mỗi bước có output mong đợi)

1. **room-node**: bấm RST → LCD sáng, NeoPixel **xanh lá**. Xem log:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor --port COM18 --baud 115200
```

   Mong đợi: `SilverSense room-node is running` → `CoreIOT MQTT connected.` Thoát bằng `Ctrl+C`.
   CoreIOT → Devices → `ss-room-node` → *Latest telemetry*: `temperature`, `light`, `distance_cm` cập nhật mỗi ~10 s.
   Ảnh: `fig07_latest_telemetry.png`. **PIR cần 60 s khởi động**, trong lúc đó đừng vẫy tay test.
2. **Tắt mọi simulator** (`sim/room_node_sim.py`, `sim/actuator_sim.py`), kể cả trên máy người khác. Cùng token mà 2 chương trình chạy thì đá nhau khỏi MQTT.
3. Mở `gateway/.env`, sửa **một dòng**: `TRANSPORT=serial:COM7` (COM của bridge).
4. Chạy gateway trong **một** cửa sổ PowerShell riêng (để nguyên suốt buổi):

```powershell
python gateway/main.py
```

   Mong đợi trong log: kết nối CoreIOT → `local link open: serial:COM7` → `[bridge] bridge ready mac=... ch=1` → telemetry của `actuator` mỗi 30 s → `[bridge] espnow tx_ok=... tx_fail=...`.
5. Trình duyệt laptop mở 2 tab: `http://localhost:5000` (web người chăm sóc) và dashboard **SilverSense - Family** (đăng nhập tenant). Khung *Demo* phải có nút **▶ A normal morning**; không có thì gateway đang chạy bản cũ (chưa `git pull`).
   ⚠️ **Mỗi lúc chỉ mở MỘT dashboard CoreIOT** trên tất cả máy và điện thoại (kể cả trang *Latest telemetry*, trang Alarms, public link). Mở nhiều chỗ thì CoreIOT giới hạn số kênh realtime (WebSocket subscription) và widget thay phiên nhau đứng hình (lỗi 07/12). Cần xem alarm thì cuộn xuống bảng Alarms ngay trên dashboard.
6. Thử nhanh: trên `localhost:5000` bấm **Ceiling fan** → relay CH1 click + đèn kênh sáng; bấm lại → tắt. Tương tự **Night light**.

### A7. Chỉnh tham số trên CoreIOT (không đụng code)

Chụp `fig11_shared_attrs_before.png` (`ss-room-node` → Attributes → **Shared attributes**) **trước khi sửa** gì:

| Key | Đặt thành | Vì sao |
|---|---|---|
| `temp_warm` / `temp_hot` | **Không sửa tay.** Ngay trước cảnh 3 bấm nút **Heat scene: limits = now +1 / +2 °C** trên `localhost:5000` | Nút đọc nhiệt độ đang đo rồi đặt ngưỡng = +1 / +2 °C. Cầm DHT20 khoảng 20 s là vượt mức 1 (quạt đầu giường), thêm khoảng 30 s là vượt mức 2 (relay quạt trần + alarm) |
| `light_night` | giữ **20**, nhưng kiểm tra trước: đèn phòng bình thường phải đo `light` > 40, che tay phải < 20 | Nếu phòng lab tối, `light` lúc thường < 20 thì đèn ngủ tự bật khi có người đi qua |
| `bathroom_presence_cm` | giữ **50** | Tấm bìa cách siêu âm 20–30 cm = "bà đang trong nhà tắm" (cảnh 0b) |

Kiểm tra `ss-gateway` → Shared attributes (không sửa): `pill_schedule` = `07:00,12:00,19:00`, `pill_window_min` = 30, `bathroom_limit_min` = 20, `wakeup_limit` = `08:00`.
Chụp `fig12_shared_attrs_demo.png` sau khi sửa.

### A8. Dọn trước khi quay

Trên `localhost:5000` bấm **Clear all alarms** (hoặc chạy `python coreiot/clear_alarms.py`). Mong đợi: dòng `Sent ✓`, bảng alarm trên dashboard trống.
Hai nút cảnh kịch bản tự clear alarm. Các cảnh giờ thật (3, 6, 8) thì **bấm Clear all alarms trước mỗi lần quay lại**, vì chỉ alarm *mới* mới gửi Telegram.
Telegram group: kiểm tra bot đã tắt **privacy mode** (BotFather → `/setprivacy` → Disable, rồi xóa bot khỏi group và thêm lại). Nếu chưa tắt kịp, ở cảnh 4 hỏi bot bằng cách **reply (vuốt trả lời) một tin của bot**.

### A9. Ảnh tĩnh chụp ngay lúc này (ánh sáng tốt, nền gọn)

| File | Chụp gì |
|---|---|
| `fig01_hardware_overview.jpg` | Toàn cảnh: mô hình nhà + 3 mạch + laptop |
| `fig02_wiring_room_node.jpg` | (đã chụp ở A2) |
| `fig03_wiring_relays.jpg` | (đã chụp ở A3) |
| `fig05_house_model.jpg` | Mô hình nhà, góc chính diện, thấy LCD, quạt, PIR |
| `fig08_gateway_log.png` | Cửa sổ gateway đang chạy (có dòng `bridge ready` và `espnow tx_ok`) |

---

## PHẦN B. Quay theo câu chuyện "Bà Tư sống một mình"

Câu chuyện: bà sống một mình, con cháu ở xa. Ta xem **2 buổi sáng** (một bình thường, một có chuyện), rồi một **buổi chiều nóng**, người nhà **hỏi thăm từ xa**, **buổi tối**, **nửa đêm bấm SOS**, **mất Internet**, **mất điện**, và **cập nhật phần mềm ban đêm**.

Ba loại cảnh:
- **Cảnh kịch bản, giờ ảo ×120** (1 giây thật = 2 phút ảo): cảnh 1 và 2 (thuốc, dậy muộn, nhà tắm, AI). Bấm một nút, **không ai thao tác tay**. Chỉ 3 đầu vào của bà (cử động, nút A, nhà tắm) đến từ kịch bản; đồng hồ, LCD, đèn, AI, alarm, Telegram là thật.
- **Cảm biến thật, giờ thật**: cảnh 0b chứng minh PIR, remote, siêu âm hoạt động thật.
- **Giờ thật**: các cảnh còn lại (nóng, đèn ngủ, SOS, điều khiển, mất mạng, OTA) phản ứng ngay.

> **Bố cục khung hình gợi ý cho Như Ý**: camera điện thoại quay mô hình, **thấy được LCD + NeoPixel** trong khung; nếu được, đặt laptop phía sau để thấy màn hình mờ mờ. Telegram thì quay cận màn hình điện thoại 1.

---

### Cảnh 0. Giới thiệu (giờ thật, ~40 s) → `S00_intro_cam.mp4`

| Bước | Huy / Như Ý làm | Camera |
|---|---|---|
| 1 | Như Ý lia chậm từ trái sang phải: mô hình nhà → room-node → actuator (relay) → bridge → laptop | Toàn cảnh, rồi cận từng mạch 2–3 s |
| 2 | Huy chỉ tay vào từng cảm biến khi lia qua: PIR, siêu âm "cửa nhà tắm", LCD, NeoPixel | Cận |

**Narration**: *"Meet Grandma Tu. She lives alone, and her family lives far away. SilverSense watches over her home with simple sensors — no camera, no microphone, nothing she has to wear. A room sensor node talks to the CoreIOT cloud, and a gateway on the laptop runs the schedule, the AI and a local control panel."*

---

### Cảnh 0b. Cảm biến chạy thật (giờ thật, ~40 s) → `S00b_live_sensors_cam.mp4` + `_scr.mp4`

**Quay cảnh này TRƯỚC cảnh 1** (lúc gateway còn ở giờ thật, chưa bấm kịch bản nào). Khánh quay màn hình `localhost:5000`, khung **Recent events** (bên phải khung *Demo*). Như Ý quay tay Huy và cảm biến.

| Bước | Huy làm | Phải thấy trong *Recent events* (1–3 s sau) |
|---|---|---|
| 1 | Vẫy tay trước PIR. PIR mới cắm điện thì đợi đủ 60 s khởi động trước | `movement = true` · nhãn **sensor**. Khung *Grandma's room*: Movement = *someone moving* |
| 2 | Nhắm remote vào mắt IR (30 cm–1 m), bấm **A** một lần, không giữ | `pill button = 1` · **sensor** |
| 3 | Đưa tấm bìa trước siêu âm (20–30 cm), giữ 3 s, rồi bỏ ra | `bathroom = true`, rồi `bathroom = false` |

Không bấm **C** ở cảnh này (C là SOS, để dành cho cảnh 6).
Một bước không ăn thì làm lại đúng bước đó, không cần quay lại từ đầu: ở giờ thật không có gì bị trễ.
**Narration**: *"Every sensor is real. A wave in front of the motion sensor, a button on the remote, someone at the bathroom door: each one shows up at the gateway within a second or two."*

---

### Cảnh 1. Buổi sáng bình thường (cảnh kịch bản, ~55 s thật) → `S01_T09_morning_normal_cam.mp4` + `_scr.mp4`

**Chuẩn bị**: Khánh bật quay màn hình `localhost:5000` (thấy đồng hồ, khung vàng kịch bản, khung *Today*). Như Ý quay mô hình (LCD + NeoPixel).
**Không ai đụng vào cảm biến.** Có đi ngang PIR cũng không sao: trong cảnh kịch bản, sự kiện thật hiện nhãn xám *not used* và không làm sai câu chuyện.

| Giờ ảo | Giây thật | Chuyện gì xảy ra | Phải thấy |
|---|---|---|---|
| — | 0 | **Khánh** bấm **▶ A normal morning** | Đồng hồ 05:55, nhãn `DEMO ×120`, **khung vàng** *A normal morning* hiện danh sách bước. LCD `Gio ao 05:55` trong vòng 1–2 s |
| 06:20 | ~12 s | (kịch bản) bà dậy | *Today* → Woke up **06:20**; bước 1 bị gạch |
| 07:00 | ~32 s | (thật) đến giờ thuốc | LCD `Uong thuoc / 07:00` + NeoPixel **vàng**, giữ ~10 s thật (gateway gửi lại tin mỗi 4 s). Huy giơ remote bấm A khoảng giây 40 cho đẹp (không bắt buộc) |
| 07:20 | ~42 s | (kịch bản) bà bấm A | NeoPixel **xanh lá**, LCD `Da uong thuoc`; *Today* → `07:00 ✓` |
| 07:25–07:37 | ~45–51 s | (kịch bản) nhà tắm 12 phút | *Today* → Bathroom visits `07:25 (12′)`, **không có alarm** |
| 07:45 | ~55 s | Hết cảnh | Đồng hồ **dừng** ở 07:45, nhãn `DEMO paused`; AI: *Normal routine…* |

**Không có tin Telegram nào**: đây chính là ý của cảnh này ("ngày bình thường thì im lặng").
**Narration**: *"A normal morning, replayed 120 times faster from a script of Grandma's sensor events; the clock, the screen, the AI and the alerts are all live. She gets up around six twenty. At seven, the screen and the yellow light remind her to take her pills. She confirms with the remote, and the light turns green. A short bathroom visit. The AI compares her day with her usual days: everything is normal, so the family is not disturbed."*

📸 `fig14_caregiver_ui_day1.png`: chụp `localhost:5000` lúc đồng hồ dừng ở 07:45.

---

### Cảnh 2. Buổi sáng có chuyện: bà không dậy (cảnh kịch bản, ~90 s thật) → `S02_T09_T13_morning_alarm_cam.mp4` + `_scr.mp4` + `S02_T13_telegram_phone.mp4`

**Chuẩn bị**: Như Ý cầm điện thoại 1 (Telegram group) sẵn sàng quay. Không ai đụng cảm biến.

| Giờ ảo | Giây thật | Chuyện gì xảy ra | Phải thấy |
|---|---|---|---|
| — | 0 | **Khánh** bấm **▶ Grandma does not get up** (nút tự clear alarm cũ, nhảy sang **05:55 sáng hôm sau**) | Đồng hồ 05:55; *Today* trống; khung vàng *Grandma does not get up* |
| 07:00 | ~32 s | (thật) đến giờ thuốc, không ai bấm A | LCD `Uong thuoc`, NeoPixel vàng |
| ~07:01–07:20 | ~33–43 s | (thật) **AI** thấy bà dậy trễ bất thường | Alarm **Routine anomaly (AI)**; Telegram 🧠 *"…Unusually late wake-up (she usually gets up at 06:27 ± 11 min)…"* |
| ~07:31 | ~48 s | (thật) quá 30 phút chưa uống thuốc | NeoPixel **đỏ**, LCD `Quen uong thuoc`; alarm **Pill missed**; Telegram 💊 |
| ~08:01 | ~63 s | (thật) luật cố định 08:00 | Alarm **Late wakeup**; Telegram ⏰ |
| 08:10 | ~68 s | (kịch bản) bà dậy muộn | *Today* → Woke up **08:10** |
| 08:15 | ~70 s | (kịch bản) vào nhà tắm | *Bathroom*: `occupied (… min)`, số phút tăng dần |
| ~08:36 | ~81 s | (thật) quá giới hạn 20 phút | NeoPixel **đỏ**, alarm **Long bathroom stay** (CRITICAL), Telegram 🚿 *"…She may have fallen. Please call her now."* |
| 08:45 | ~85 s | (kịch bản) ra khỏi nhà tắm | NeoPixel xanh lá; Bathroom visits `08:15 (30′)` |
| 08:50 | ~88 s | Hết cảnh | Đồng hồ **dừng** ở 08:50 (`DEMO paused`). "Hôm nay" giữ nguyên là ngày thứ 2 cho cảnh 4 hỏi bot |

**Như Ý**: từ giây ~30, quay cận **điện thoại 1** nhận 4 tin Telegram liên tiếp (🧠 → 💊 → ⏰ → 🚿).
**Khánh**: sau khi dừng, mở dashboard, cuộn xuống bảng **Alarms** cho thấy 4 alarm; mở *Daily insight (AI)* thấy `late_wakeup`.
**Không bấm** *Back to real time* hay nút nhảy giờ cho tới cảnh 11 (bấm thì ngày 2 mất, bot ở cảnh 4 không còn gì để kể).

**Narration**: *"Next morning, something is wrong. No movement at all. At seven the pills come out, but nobody takes them. The AI notices first: Grandma usually gets up at about six thirty, so a quiet seven o'clock is already unusual, and the family gets a message. Half an hour later the pills are marked as missed. At eight the fixed wake-up rule fires too. Grandma finally gets up, but then stays in the bathroom too long, a possible fall, and the family is told to call her right away."*

📸 `fig09_telegram_alerts.png` (chụp màn hình điện thoại 1, thấy cả 4 tin) · `fig10_alarms_table.png` (bảng Alarms) · `fig15_ai_insight_card.png` (*Daily insight*) · `fig16_caregiver_ui_day2.png`.

---

### Cảnh 3. Buổi chiều nóng (giờ thật, ~70 s) → `S03_T12_T15_heat_cam.mp4` + `_scr.mp4`

**Chuẩn bị**:
- Khánh trên `localhost:5000` bấm **Clear all alarms**, rồi **Heat scene: limits = now +1 / +2 °C**. Dòng dưới nút báo ngưỡng vừa đặt, ví dụ `temp_warm 29.4, temp_hot 30.4`. DHT20 phải đang ở nhiệt độ phòng (không ai vừa cầm).
- Khánh mở dashboard (chỉ tab này), thấy thẻ **Temperature** và công tắc **Ceiling fan · relay 1** trong cùng màn hình.
- Như Ý quay khung thấy **DHT20, quạt mini và relay CH1**.

| Bước | Ai / làm gì | Phải thấy |
|---|---|---|
| 1 | **Huy** nắm DHT20 trong lòng bàn tay (có thể hà hơi vào) | Thẻ Temperature tăng dần (cập nhật ~10 s) |
| 2 | (tự động) vượt `temp_warm` | **Quạt mini quay** (quạt đầu giường), slider *Bedside fan* trên dashboard nhảy lên |
| 3 | (tự động) vượt `temp_hot` | Relay **CH1 click** + đèn kênh sáng; công tắc *Ceiling fan* trên dashboard bật; alarm **High temperature**; Telegram 🌡️ *"Grandma's room is too hot: … The ceiling fan was switched on automatically."* |
| 4 | **Huy** thả DHT20, quạt bằng tờ giấy cho nguội nhanh | Vài phút sau: relay CH1 tắt, quạt mini dừng, Telegram ✅ *"Grandma's room has cooled down…"* |

Không cần đứng chờ bước 4: **làm tiếp cảnh 4**, khi tin ✅ tới thì Như Ý quay nhanh điện thoại 1 (`S03_T13_cooldown_phone.mp4`).
**Narration**: *"Afternoon, and the room heats up. Above the first limit the bedside fan starts. Above the second limit the cloud rule chain switches on the ceiling fan relay, on a different board that only talks through the gateway, and the family is informed. When the room cools down, everything switches off again."*

📸 `fig17_heat_reaction.jpg`: ảnh chụp lúc quạt quay + đèn CH1 sáng.

---

### Cảnh 4. Người nhà hỏi thăm từ xa (giờ thật, ~80 s) → `S04_T11_N01_family_phone.mp4` + `S04_T11_lcd_cam.mp4`

Quay **màn hình điện thoại 1** (dùng tính năng quay màn hình của điện thoại) hoặc Như Ý quay cận.
Trước bước 1 **đóng tab dashboard trên laptop** (chỉ một dashboard mở một lúc, xem A6). Quay xong bước 1 thì đóng public link trên điện thoại, rồi mới mở lại dashboard trên laptop cho bước 5–7.

| Bước | Ai / làm gì | Phải thấy |
|---|---|---|
| 1 | **Khánh** mở **public link** trên điện thoại 1 (đã lưu trong Notes; in lại bằng `python coreiot/build_dashboard.py --public`) | Dashboard không cần đăng nhập: số đo, *Home status*, *Daily insight*, bảng alarm |
| 2 | **Khánh** mở Telegram group, gõ: `How is Grandma today?` | Bot trả lời (tiếng Anh): dậy muộn ~08:10, quên thuốc 07:00, ở nhà tắm lâu, AI báo bất thường |
| 3 | Gõ tiếp: `And did she take her pills?` | Bot nhớ ngữ cảnh, trả lời về các cữ thuốc |
| 4 | Gõ tiếng Việt: `Hôm nay bà có ổn không?` | Bot trả lời **tiếng Việt** |
| 5 | **Khánh** trên dashboard (laptop) bấm **💬 Send a hello to the LCD** | Như Ý quay LCD: `Hi Grandma!` / `Love, family <3` |
| 6 | Bấm **🟢 Status light: all good** | NeoPixel xanh lá |
| 7 | Kéo slider **🌬️ Bedside fan** lên ~70 % rồi về 0 | Quạt mini quay rồi dừng |

**Narration**: *"Her family can check on her from anywhere: a public dashboard link, no login. They can simply ask the Telegram assistant, powered by an LLM that only sees today's anonymous summary, in English or in Vietnamese. And they can send her a little hello on the screen in her room."*

📸 `fig04_dashboard_overview.png` (dashboard trên laptop, toàn trang, zoom trình duyệt 67 % cho vừa) · `fig19_public_link_phone.png` · `fig21_llm_assistant.png` (đoạn chat bot).

---

### Cảnh 5. Buổi tối: đèn ngủ (giờ thật, ~30 s) → `S05_T12_night_light_cam.mp4`

| Bước | Ai / làm gì | Phải thấy |
|---|---|---|
| 1 | **Huy** lấy tay che kín cảm biến ánh sáng (trời tối) và **giữ nguyên ít nhất 12 s** (room-node gửi `light` 10 s một lần) | `localhost:5000` → Light level < 20 % |
| 2 | Tay kia vẫy trước PIR (bà đi lại trong đêm) | Relay **CH2 click** + đèn kênh sáng (đèn ngủ bật) trong vòng ~2 s. Nếu PIR đang báo *someone moving* sẵn thì đèn bật ngay ở lần gửi `light` kế tiếp, không cần vẫy |
| 3 | Bỏ tay che ánh sáng (trời sáng) | Trong vòng ~10 s (lần gửi `light` kế tiếp): CH2 tắt |

Lần thử đầu không ăn thì xem `localhost:5000`: Light level có thật sự < 20 không. Phòng lab quá sáng, che tay không xuống dưới 20 thì úp cốc giấy lên cảm biến ánh sáng.

**Narration**: *"At night, when it is dark and Grandma gets up, the night light turns on by itself, so she does not have to search for a switch."*

---

### Cảnh 6. Nửa đêm bấm SOS (giờ thật, ~40 s) → `S06_T13_sos_cam.mp4` + `S06_T13_sos_phone.mp4`

| Bước | Ai / làm gì | Phải thấy |
|---|---|---|
| 1 | **Huy** nhắm remote vào mắt IR, bấm **C** một lần | Alarm **SOS** (CRITICAL) trên dashboard; Telegram 🆘 *"SOS: Grandma pressed the emergency button…"* |
| 2 | Chờ ~10 s, bấm **C** lần nữa | Telegram 🆘 *"SOS AGAIN… Grandma is still asking for help!"* |
| 3 | **Khánh** trên bảng alarm bấm dấu ✓ (clear) cho SOS (người nhà đã xử lý) | Alarm SOS hết active |

Như Ý quay **cả remote lẫn điện thoại 1 trong cùng khung** nếu được (thấy độ trễ bấm → tin tới, dùng để đo ở demo-day §6).
**Narration**: *"If she needs help, one button on the remote is enough. The family gets an SOS within seconds, and a second press tells them she is still waiting."*

📸 `fig20_sos_telegram.png`.

---

### Cảnh 7. Mất Internet: người chăm sóc vẫn điều khiển tại chỗ (giờ thật, ~70 s) → `S07_T07_softap_phone.mp4` + `S07_T07_buttons_cam.mp4` + `S07_T10_offline_ui_scr.mp4`

| Bước | Ai / làm gì | Phải thấy |
|---|---|---|
| 1 | **Như Ý** trên **điện thoại 2**: Wi-Fi → vào `SilverSense-Local` (mật khẩu: Khánh đọc trong `firmware/actuator-node/include/secrets.h`, không quay màn hình lúc gõ) → trình duyệt mở `http://192.168.4.1` | Trang **SilverSense — Local control**, 4 kênh |
| 2 | Bấm **Turn ON** ở *Ceiling fan (CH1)*, rồi **Turn OFF** | Relay CH1 click theo; trạng thái trên dashboard CoreIOT cũng đổi |
| 3 | **Huy** bấm **nút 1** rồi **nút 2** trên mạch C3 (nhấn ngắn) | CH1, CH2 đổi trạng thái; trang SoftAP cập nhật |
| 4 | **Khánh** tắt **Wi-Fi laptop** (biểu tượng mạng góc phải → Wi-Fi Off) | Gateway log báo mất kết nối CoreIOT |
| 5 | Trên `localhost:5000`, khung *Local control*, bấm **Ceiling fan** bật rồi tắt, **Night light** bật rồi tắt | **Relay vẫn click** (lệnh đi USB → bridge → ESP-NOW, không qua Internet) |
| 6 | Bật lại Wi-Fi laptop, chờ ~30 s | Gateway log kết nối lại CoreIOT |

Nếu gateway không tự nối lại sau 1 phút: `Ctrl+C` cửa sổ gateway, chạy lại `python gateway/main.py` (lúc này mất trạng thái demo cũng không sao, cảnh 4 đã xong).
**Narration**: *"What if the Internet goes down? The relay board has its own Wi-Fi page for the caregiver, physical buttons, and the caregiver panel on the gateway still controls the fan and the light, because local commands never leave the house."*

📸 `fig22_softap_page.png` (chụp màn hình điện thoại 2) · `fig23_caregiver_ui_offline.png`.

---

### Cảnh 8. Mất điện mạch phòng (giờ thật, ~2–3 phút, cắt còn 20 s) → `S08_T13_offline_cam.mp4` + `S08_T13_offline_phone.mp4`

| Bước | Ai / làm gì | Phải thấy |
|---|---|---|
| 1 | **Huy** rút cáp USB-C của **room-node** (LCD tắt) | — |
| 2 | Chờ 1–2 phút (CoreIOT kiểm tra mỗi phút) | Alarm **Room sensor offline**; Telegram 📡 *"The room sensor has been offline since…"* |
| 3 | **Huy** cắm lại USB-C | ~30 s sau: Telegram ✅ *"The room sensor is back online"*; alarm tự clear |

Trong lúc chờ ở bước 2, Khánh có thể chụp luôn các ảnh của cảnh 10.
**Narration**: *"If the sensor itself loses power or Wi-Fi, silence must not look like 'all good'. CoreIOT notices within about a minute and tells the family."*

---

### Cảnh 9. Cập nhật firmware ban đêm qua OTA (giờ thật, ~60 s) → `S09_T14_ota_scr.mp4` + `S09_T14_ota_cam.mp4`

**Chuẩn bị**: room-node đã chạy lại sau cảnh 8 (online, đang là bản **1.0**). Khánh mở Serial Monitor trong một cửa sổ riêng (gateway vẫn chạy ở cửa sổ kia):

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor --port COM18 --baud 115200
```

| Bước | Ai / làm gì | Phải thấy |
|---|---|---|
| 1 | **Khánh** CoreIOT → *OTA updates*: cho camera thấy gói **SilverSense Room Node 1.1** | Gói đã upload sẵn |
| 2 | Devices → `ss-room-node` → tab **Latest telemetry** (không phải *Attributes*: thư viện ThingsBoard gửi phiên bản dưới dạng telemetry) → gõ `fw` vào ô tìm: chỉ vào `current_fw_version` = **1.0** | 📸 `fig24_fw_before.png` |
| 3 | Mở *Details* của `ss-room-node` → bấm bút chì (Edit) → ô **Firmware** chọn **SilverSense Room Node 1.1** → bấm ✓ (Save) | — |
| 4 | (tự động) | NeoPixel **xanh dương**; Serial `Firmware OTA download started.` → `Firmware OTA: 10 %` … `100 %` → `Firmware OTA written. Restarting into the new version.` |
| 5 | (tự động) mạch khởi động lại | Tab **Latest telemetry**: `current_fw_version` = **1.1**, `fw_state` = **UPDATED** (📸 `fig25_fw_after.png`). Trong lúc tải còn thấy `fw_state` đổi DOWNLOADING → DOWNLOADED → VERIFIED → UPDATING |

Ghi lại giờ bắt đầu tải và giờ UPDATED (đo cho demo-day §6).
Muốn quay lại cảnh này: trên *Details* xóa ô Firmware → Save → nạp lại 1.0 bằng USB (lệnh A5) → làm lại bước 3.
**Narration**: *"Finally, a firmware update, delivered overnight from the cloud. We assign version 1.1 on CoreIOT; the room node downloads it in chunks, verifies it, restarts, and reports the new version. Nobody has to visit Grandma with a laptop."*

📸 `fig13_ota_package.png` (trang OTA updates).

---

### Cảnh 10. Phía sau hậu trường → **chỉ chụp ảnh cho báo cáo, không quay** (quyết định 08/12)

Bằng chứng cho T15 và T06 nằm trong báo cáo (Ch.4): mục 2 (thiết bị con) và mục 5–6 (chụp **2 ảnh** log: trước khi rút actuator `tx_fail` đứng yên, sau khi rút `tx_fail` tăng). Video kết thúc ở cảnh 9 rồi cảnh 11. Narration bên dưới dùng làm đoạn văn báo cáo.

| # | Mở gì | Nói gì / chỉ vào đâu | Ảnh |
|---|---|---|---|
| 1 | Sơ đồ kiến trúc (ảnh trong báo cáo) | 3 node, gateway, CoreIOT | `fig06_architecture.png` (Như Ý vẽ) |
| 2 | CoreIOT → Devices → `ss-actuator-node` → Relations / Details | Thiết bị **con** do `ss-gateway` tạo qua Gateway API (T15) | `fig26_child_device.png` |
| 3 | Rule chain **SilverSense Room** | Nhánh nóng → quạt, tối + cử động → đèn ngủ, SOS, offline | `fig27_rulechain_room.png` |
| 4 | Rule chain **SilverSense Gateway** | Pill missed, bathroom, late wakeup, AI → alarm → Telegram | `fig28_rulechain_gateway.png` |
| 5 | Cửa sổ gateway log | Dòng `[bridge] espnow tx_ok=… tx_fail=…` (T06), `local RPC …` (T08) | `fig08_gateway_log.png` |
| 6 | Huy **rút nguồn mạch C3 (actuator)**. Trong lúc đang rút, Khánh bấm **Ceiling fan** trên `localhost:5000` 2–3 lần, chờ dòng `[bridge] espnow …` kế tiếp (tối đa 30 s). Cắm lại, bấm thêm 1 lần, chờ dòng kế tiếp | Lúc rút: `tx_fail` tăng 1 mỗi lần bấm (bridge thử 4 lần rồi bỏ). Cắm lại: `tx_ok` tăng, relay click. **Rút mà không bấm gì thì số không đổi**, vì chỉ lệnh bridge → actuator mới được đếm | `fig29_espnow_stats.png` (2 ảnh: lúc rút / sau khi cắm) |
| 7 | `ai/results/confusion_matrix.png`, `ai/results/metrics.md` | P 0.80 / R 0.89 / F1 0.84 trên 30 ngày test | `fig30_ai_confusion_matrix.png`, `fig31_ai_scores_per_day.png` (copy thẳng từ `ai/results/`) |
| 8 | GitHub → tab *Actions* | CI xanh: test, build 3 firmware, gitleaks | `fig18_ci_green.png` |

**Narration**: *"Under the hood: the relay board is a child device of our Python gateway through the ThingsBoard Gateway API; the gateway reaches it over USB and ESP-NOW. Two rule chains turn events into actions and alarms. The anomaly model is a simple statistical baseline trained on synthetic data, so every alert can be explained. CI tests, builds and scans every commit for leaked secrets."*

---

### Cảnh 11. Kết (~20 s) → `S11_outro_cam.mp4`

Như Ý quay lại toàn cảnh mô hình, NeoPixel xanh lá. Khánh bấm **Back to real time** trên `localhost:5000` (kết thúc demo).
**Narration**: *"SilverSense: privacy-first care for elders living alone. A prototype for learning, not a medical device. Thank you for watching."*

---

## PHẦN C. Danh sách clip (tick khi xong, upload Drive)

| ✓ | File | Cảnh | Mã điểm | Dài (thô) |
|---|---|---|---|---|
| ☐ | `S00_intro_cam.mp4` | 0 | — | 40 s |
| ☐ | `S00b_live_sensors_cam.mp4` / `_scr.mp4` | 0b | (T11, T08) | 40 s |
| ☐ | `S01_T09_morning_normal_cam.mp4` / `_scr.mp4` | 1 | T09, T10, T08 | 60 s |
| ☐ | `S02_T09_T13_morning_alarm_cam.mp4` / `_scr.mp4` | 2 | T09, T13, T12, T08 | 90 s |
| ☐ | `S02_T13_telegram_phone.mp4` | 2 | T13 | 60 s |
| ☐ | `S03_T12_T15_heat_cam.mp4` / `_scr.mp4` | 3 | T12, T15, T06 | 70 s |
| ☐ | `S03_T13_cooldown_phone.mp4` | 3 | T13 | 10 s |
| ☐ | `S04_T11_N01_family_phone.mp4` | 4 | T11, N01 | 60 s |
| ☐ | `S04_T11_lcd_cam.mp4` | 4 | T11 | 20 s |
| ☐ | `S05_T12_night_light_cam.mp4` | 5 | T12, T15 | 30 s |
| ☐ | `S06_T13_sos_cam.mp4` / `_phone.mp4` | 6 | T13 | 40 s |
| ☐ | `S07_T07_softap_phone.mp4` | 7 | T07 | 30 s |
| ☐ | `S07_T07_buttons_cam.mp4` | 7 | T07, T06 | 15 s |
| ☐ | `S07_T10_offline_ui_scr.mp4` | 7 | T10, T08 | 30 s |
| ☐ | `S08_T13_offline_cam.mp4` / `_phone.mp4` | 8 | T13 | 2–3 phút |
| ☐ | `S09_T14_ota_scr.mp4` / `_cam.mp4` | 9 | T14 | 60 s |
| — | ~~`S10_under_the_hood_scr.mp4`~~ | 10 | Bỏ 08/12: chỉ chụp ảnh fig06, fig08, fig18, fig26–fig31 | — |
| ☐ | `S11_outro_cam.mp4` | 11 | — | 20 s |

Ngân sách sau khi cắt: 0 (0:30) · 0b (0:25) · 1 (0:50) · 2 (1:30) · 3 (0:50) · 4 (1:00) · 5 (0:20) · 6 (0:30) · 7 (0:50) · 8 (0:25) · 9 (0:45) · 11 (0:15) ≈ **8 phút** (cảnh 10 chỉ còn ảnh trong báo cáo).
Cảnh dài (chờ offline, chờ OTA) thì tua nhanh ×4–×8 và ghi chữ "fast-forwarded" lên hình.

## PHẦN D. Ảnh cho báo cáo (đặt đúng tên, bỏ vào `figures/`)

| File | Nội dung | Chương báo cáo |
|---|---|---|
| `fig01_hardware_overview.jpg` | Toàn cảnh phần cứng | Ch.3 Implementation |
| `fig02_wiring_room_node.jpg` | Đấu dây YoloUNO | Ch.3 |
| `fig03_wiring_relays.jpg` | Actuator + bridge, nhãn CH1/CH2 | Ch.3 |
| `fig04_dashboard_overview.png` | Dashboard SilverSense - Family | Ch.3 / Ch.4 (T11) |
| `fig05_house_model.jpg` | Mô hình nhà | Ch.3 |
| `fig06_architecture.png` | Sơ đồ kiến trúc (vẽ) | Ch.2 Design |
| `fig07_latest_telemetry.png` | Latest telemetry của room-node | Ch.4 |
| `fig08_gateway_log.png` | Log gateway | Ch.4 (T08) |
| `fig09_telegram_alerts.png` | 4 tin Telegram buổi sáng ngày 2 | Ch.4 (T13) |
| `fig10_alarms_table.png` | Bảng Alarms | Ch.4 (T13) |
| `fig11_shared_attrs_before.png` / `fig12_shared_attrs_demo.png` | Ngưỡng trước/khi demo | Ch.4 (demo mode) |
| `fig13_ota_package.png` | Gói OTA trên CoreIOT | Ch.4 (T14) |
| `fig14_caregiver_ui_day1.png` / `fig16_caregiver_ui_day2.png` | Web người chăm sóc ngày 1 / 2 | Ch.4 (T10) |
| `fig15_ai_insight_card.png` | Thẻ Daily insight (AI) | Ch.4 (T09) |
| `fig17_heat_reaction.jpg` | Quạt quay + CH1 sáng | Ch.4 (T12) |
| `fig18_ci_green.png` | GitHub Actions xanh | Ch.3 |
| `fig19_public_link_phone.png` | Public link trên điện thoại | Ch.4 (T11) |
| `fig20_sos_telegram.png` | Tin SOS + SOS AGAIN | Ch.4 (T13) |
| `fig21_llm_assistant.png` | Chat với bot | Ch.4 (N01) |
| `fig22_softap_page.png` | Trang SoftAP | Ch.4 (T07) |
| `fig23_caregiver_ui_offline.png` | Web người chăm sóc khi tắt Wi-Fi | Ch.4 (T10) |
| `fig24_fw_before.png` / `fig25_fw_after.png` | `current_fw_version` 1.0 → 1.1 | Ch.4 (T14) |
| `fig26_child_device.png` | actuator là con của gateway | Ch.4 (T15) |
| `fig27_rulechain_room.png` / `fig28_rulechain_gateway.png` | 2 rule chain | Ch.3 (T12) |
| `fig29_espnow_stats.png` | `tx_ok` / `tx_fail` | Ch.4 (T06) |
| `fig30_ai_confusion_matrix.png` / `fig31_ai_scores_per_day.png` | Kết quả AI (copy từ `ai/results/`) | Ch.4 (T09) |

Chụp màn hình laptop: `Win + Shift + S` → chọn vùng → dán vào Paint → lưu PNG đúng tên. **Che/cắt** mọi chỗ có token, mật khẩu, chat id, email.

## PHẦN E. Làm lại một cảnh, dọn dẹp, lỗi hay gặp

**Làm lại cảnh 1 hoặc 2**: bấm lại đúng nút **▶** của cảnh đó. Nút tự clear alarm cũ và chạy trên một ngày mới, kết quả giống hệt lần trước. Làm lại cảnh 2 thì **không cần** quay lại cảnh 1.
**Làm lại cảnh 3, 6, 8 (giờ thật)**: bấm **Clear all alarms** trước, nếu không thì alarm cũ vẫn active và **không có tin Telegram mới** (chỉ alarm *mới* mới gửi tin).
**Làm lại từ đầu sạch sẽ**: `Ctrl+C` gateway → `python gateway/main.py` → bấm **Clear all alarms** (trạng thái demo nằm trong RAM, khởi động lại là về giờ thật). Khởi động lại sau cảnh 2 thì cảnh 4 hỏi bot không còn "ngày 2": bấm lại **▶ Grandma does not get up** trước cảnh 4.
**Clear alarm bằng tay** trên dashboard có thể không gửi tin Telegram: đó là bình thường.

| Triệu chứng | Xử lý |
|---|---|
| room-node không lên CoreIOT | Hotspot 2.4 GHz + WPA2; tắt mọi room sim |
| Log gateway "connected" lặp liên tục | Có 2 chương trình cùng token (sim hoặc 2 gateway) |
| LCD không đổi khi tới 07:00 | room-node có online không (Light level trên `localhost:5000` có số)? Log gateway có dòng `RPC dispensePill failed` không? |
| LCD lệch giờ so với `localhost:5000` | Gateway gửi lại giờ mỗi 10 s: chờ tối đa 10 s là khớp (lệch 1–2 phút ảo ở ×120 là do độ trễ mạng, bình thường) |
| Không có nút ▶ A normal morning | Máy chạy gateway chưa `git pull` bản mới: `Ctrl+C`, `git pull`, chạy lại |
| Cảnh 0b: vẫy tay mà không có `movement = true` | PIR vừa cắm điện thì chờ đủ 60 s; PIR đang kẹt *someone moving* (có người ấm đứng gần) thì mọi người lùi ra 2 m, chờ nó về *quiet* rồi vẫy lại |
| Bấm remote không ăn | Nhắm thẳng mắt IR, 30 cm–1 m, bấm **nhả nhanh** (giữ lâu bị coi là lặp, bị bỏ qua), tránh đèn chiếu thẳng vào mắt IR, kiểm tra pin |
| Đèn ngủ tự bật khi không che | Phòng lab tối: `light` lúc thường < 20 → hạ `light_night` xuống (vd. 10) |
| Nóng mà quạt trần không bật | `temp_hot` đặt quá cao; xem thẻ Temperature |
| Công tắc dashboard báo timeout | Gateway chưa chạy hoặc `TRANSPORT` sai COM |
| Relay không đổi, `tx_fail` tăng | Actuator chưa có nguồn; MAC đổi (xem demo-day §2) |
| ESP-NOW hỏng hẳn | **Fallback**: cắm actuator USB thẳng laptop, `TRANSPORT=serial:<COM actuator>` |
| OTA không chạy khi gán gói | room-node có online không; Serial báo gì; rút cắm lại room-node (nó kiểm tra gói lúc kết nối) |
| Bot không trả lời trong group | Tắt privacy mode (A8) hoặc reply vào một tin của bot |

## PHẦN F. Khai báo cảnh kịch bản (bắt buộc, để trung thực)

**Chữ trên video** (Như Ý chèn ở góc dưới cảnh 1 và 2, suốt cảnh):
> *Demo mode: virtual clock ×120. Grandma's sensor events are replayed from a script; the clock, screen, AI, alarms and Telegram are live.*

**Đoạn cho báo cáo** (Ch.4, mục demo/testing; Như Ý dán và sửa câu chữ nếu cần):
> *Time-based features (pill reminders, late wake-up, long bathroom stays, the AI routine check) depend on hours of a day, which cannot be shown in real time in a short video. The gateway therefore has a demo mode with a virtual clock (up to ×120). For the two morning scenes we additionally used scripted scenarios: the three inputs that would come from Grandma (motion, the pill-taken button and bathroom occupancy) are replayed at fixed virtual times and enter the scheduler exactly where real room-node events enter. Everything downstream (scheduler, pill dispenser, LCD, status light, anomaly detection, rule chains, alarms and Telegram notifications) ran live. The real sensors are demonstrated separately in real time (scene 0b), and the caregiver page shows on screen whenever a scene is scripted. We chose this after our first filming session, where a single missed sensor event at ×120 invalidated a whole take.*

---

## PHẦN G. Sau khi quay xong

1. Bấm **Limits back to 30 / 33 °C** và **Back to real time** trên `localhost:5000`.
2. Bấm **Clear all alarms**.
3. Upload mọi clip + ảnh lên Drive, báo Như Ý.
4. Điền số đo vào [demo-day.md §6](demo-day.md#6-số-đo-cho-ch4-ghi-tay-vào-bảng).
5. Trả thiết bị, kiểm lại đủ món theo A1.
