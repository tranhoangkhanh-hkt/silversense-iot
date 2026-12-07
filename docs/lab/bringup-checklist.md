# Checklist chạy thử YoloUNO ở lab

Huy dùng checklist này để kiểm tra room-node từ lúc nạp qua USB đến lúc chạy OTA. Như Ý có thể bổ sung phần actuator-node và bridge-node khi nhận bàn giao. Đối chiếu cổng và chân với [hardware.md](../hardware.md#3-gán-cổng-cho-room-node-yolouno).

## Chuẩn bị

- [ ] YoloUNO, cáp USB truyền dữ liệu, DHT20, LCD I2C, PIR, mắt thu IR, remote và dây đi kèm.
- [ ] Mở terminal PlatformIO tại thư mục gốc `silversense-iot`. Chạy `pio device list` sau khi cắm mạch để tìm cổng COM.
- [ ] Ghi ngày thử, người thử, mã commit, phiên bản hoặc nhãn mạch và cổng COM.
- [ ] Ngắt nguồn USB trước khi đổi dây. Đối chiếu cổng và chiều đầu cắm theo nhãn mạch, thử từng module một và kiểm tra lại cách cắm trước khi cấp nguồn.

```powershell
pio run -d firmware/room-node
pio run -d firmware/lab-tests -e i2c_scanner -e gpio_finder -e ir_dump
```

## Nạp chương trình và xem log

Nạp lần lượt theo bảng bên dưới. Thay `COM5` bằng cổng thật. Đóng Serial Monitor bằng `Ctrl+C` trước khi nạp bài kế tiếp.

```powershell
pio run -d firmware/room-node -t upload --upload-port COM5
pio device monitor --port COM5 --baud 115200
```

Để nạp bài H2, thay `i2c_scanner` bằng `gpio_finder` hoặc `ir_dump` ở các lượt sau.

```powershell
pio run -d firmware/lab-tests -e i2c_scanner -t upload --upload-port COM5
pio device monitor --port COM5 --baud 115200
```

## Thứ tự thử và ghi kết quả

| Bài thử | Cắm và thao tác | Kết quả mong đợi | Kết quả thực tế / nơi lưu bằng chứng |
|---|---|---|---|
| H1 — Serial | Cắm YoloUNO qua USB, nạp bản H1 rồi mở monitor. Nếu nhánh đang dùng đã thay chương trình H1 bằng H3, dùng bản H1 ở commit `b4da8c8`. | Log `SilverSense room-node is running` hiện mỗi giây. | Chờ thử ở lab |
| H2 — DHT20 | Cắm riêng DHT20 ở I2C1 đỏ rồi nạp `i2c_scanner`. | Có thiết bị phản hồi ở `0x38`. | Chờ thử ở lab |
| H2 — LCD | Cắm riêng LCD ở I2C2 đỏ, chạy lại `i2c_scanner`. | Có thiết bị phản hồi ở `0x21`. | Chờ thử ở lab |
| H2 — PIR | Cắm PIR vào D8–D7, nạp `gpio_finder`. Đợi 30–60 giây, rồi đi qua trước cảm biến vài lần. | Log `PIR GPIO 10: ...` đổi mức theo chuyển động nếu GPIO 10 đúng. | Chờ thử ở lab |
| H2 — remote IR | Cắm mắt thu vào D10–D9, nạp `ir_dump`. Hướng remote về mắt thu và bấm ngắn từng nút vài lần. | Có log với `Protocol`, `Address` và `Command` lặp lại ổn định cho mỗi nút. | Chờ thử ở lab |

### Ghi lại hai nút remote

| Chức năng | Nút trên remote | Protocol | Address | Command |
|---|---|---|---|---|
| Đã uống thuốc | — | — | — | — |
| SOS | — | — | — | — |

## Khi kết quả khác dự kiến

- **Không thấy COM hoặc không nạp được:** thử cáp USB truyền dữ liệu, kiểm tra lại cổng bằng `pio device list` và đóng các cửa sổ đang mở cổng COM.
- **Nạp được nhưng màn hình trống:** kiểm tra đúng cổng, baud `115200` và reset mạch sau khi mở monitor.
- **I2C báo không có thiết bị:** kiểm tra đầu cắm và thử một module mỗi lượt. SDA/SCL của YoloUNO dùng GPIO 11/12 theo cấu hình hiện tại.
- **PIR hoặc IR không phản hồi:** kiểm tra cổng, nguồn module, thời gian ổn định của PIR hoặc pin remote. GPIO 10 và GPIO 18 vẫn là giá trị cần xác minh. Xem sơ đồ và xác nhận chân trước khi sửa `pins.h`.

Giữ log hoặc ảnh của từng bài. Ghi rõ thiết bị nào đã thử thành công, lỗi nào còn mở và GPIO nào đã xác nhận. Khi DHT20 phản hồi ở `0x38`, chuyển sang [H3](../HANDOVER.md#h3-đưa-số-đo-đầu-tiên-lên-coreiot) để đọc nhiệt độ và độ ẩm.

## H3–H5 — Kiểm tra firmware tích hợp

Điền Wi-Fi và token `ss-room-node` vào `firmware/room-node/include/secrets.h`. Dừng simulator nếu dùng chung token. Nạp bản `yolo_uno` và mở Serial Monitor. So sánh log Serial, thiết bị thật và **Latest telemetry** của `ss-room-node`.

| Bài thử | Thao tác | Kết quả mong đợi | Kết quả thực tế |
|---|---|---|---|
| H3 — Số đo môi trường | Che rồi chiếu sáng module, ghi hai giá trị ADC và cập nhật `LIGHT_ADC_DARK`, `LIGHT_ADC_BRIGHT` nếu cần. | `temperature`, `humidity`, `light` cập nhật khoảng 10 giây một lần. Ánh sáng mạnh hơn cho giá trị `light` cao hơn. | Chờ thử ở lab |
| H4 — PIR | Chờ PIR ổn định rồi đi ngang. | `motion` đổi theo tín hiệu PIR. | Chờ thử ở lab |
| H4 — Siêu âm | Đặt vật lần lượt gần và xa mốc 50 cm, sao cho cả hai vị trí đều có tiếng vọng. Đổi `bathroom_presence_cm` trên CoreIOT rồi thử lại. | `distance_cm` hợp lý và `bathroom_occupied` đổi theo ngưỡng mới. | Chờ thử ở lab |
| H4 — IR | Điền Address và Command đo ở H2 rồi bật `IR_REMOTE_CONFIGURED`. Bấm ngắn từng nút, sau đó thử giữ nút để kiểm tra tín hiệu lặp. | Có đúng sự kiện `pill_taken` hoặc `sos` cho mỗi lần thử. | Chờ thử ở lab |
| H5 — Quạt | Gửi `setBedsideFan` với `60`, `{"speed":100}`, `0` và `101`. | Quạt và `bedside_fan` đổi theo giá trị hợp lệ. Dashboard nhận `speed` hoặc lỗi khi giá trị vượt khoảng. | Chờ thử ở lab |
| H5 — LCD | Gửi `showMessage` với `{"l1":"SilverSense","l2":"Uong thuoc"}` rồi thử một dòng quá 16 ký tự. | Hai dòng hợp lệ hiển thị và trả `{"ok":true}`. Dòng quá dài trả lỗi. | Chờ thử ở lab |
| H5 — NeoPixel | Gửi `setStatus` lần lượt với `green`, `yellow`, `red`, `blue`. | LED đổi đúng màu và lệnh trả `{"ok":true}`. | Chờ thử ở lab |
| H5 — Servo | Hiệu chỉnh `SERVO_CLOSED_US` và `SERVO_OPEN_US` với hộp trống. Gửi `dispensePill {}` rồi gửi lặp ngay. | LCD báo uống thuốc, LED vàng, cửa mở rồi đóng. Lệnh lặp trong 2 giây trả lỗi bận. | Chờ thử ở lab |
| H5 — Đồng hồ | Gửi `setClock {"epoch":1765000000,"scale":120}` hoặc đổi tốc độ từ gateway. | LCD hiển thị giờ ảo UTC+7. Tin nhắn có thời gian đọc khoảng 5 giây trước khi màn hình quay về đồng hồ. | Chờ thử ở lab |

## H6 — Cập nhật OTA 1.0 → 1.1

1. Xác nhận `secrets.h` có cấu hình lab rồi build cả hai bản. File `default_8MB.csv` của nền tảng cấp hai phân vùng OTA. Giữ file `firmware.bin` trong khu vực lab vì nó chứa cấu hình đã biên dịch vào firmware.

   ```powershell
   pio run -d firmware/room-node -e yolo_uno -e yolo_uno_ota_1_1
   pio run -d firmware/room-node -e yolo_uno -t upload --upload-port COM5
   pio device monitor --port COM5 --baud 115200
   ```

2. Xác nhận Serial in `Firmware: SilverSense Room Node 1.0` và CoreIOT thấy `current_fw_version = 1.0`.
3. Trong CoreIOT, tạo gói **Firmware** có title `SilverSense Room Node`, version `1.1`. Dùng file `firmware/room-node/.pio/build/yolo_uno_ota_1_1/firmware.bin` và gán cho `ss-room-node`.
4. Quay màn hình từ lúc gán gói đến khi LED xanh dương, Serial có tiến độ, mạch tự khởi động lại và báo `1.1`. Xác nhận `fw_state` và `current_fw_version` trên CoreIOT, rồi đợi telemetry môi trường tiếp tục xuất hiện.
5. Ghi tên clip, thời lượng cập nhật và mã commit. Nếu OTA lỗi, lưu log và kiểm tra title, version, file `.bin` và MQTT trước khi khởi động lại để mạch kiểm tra gói đã gán.

## Chặng 2 — Kiểm tra actuator-node và bridge-node (Y1–Y6)

> Phần này do **Như Ý** kiểm chứng ở lab sau khi nhận bàn giao từ Huy. Đối chiếu chân và hợp đồng gói tin trong [hardware.md §4](../hardware.md#4-actuator-node-yd-esp32-c3) và [contracts.md §5–7](../contracts.md).

### Chuẩn bị và build

```powershell
# Tạo secrets.h từ mẫu (chỉ làm 1 lần trên máy)
Copy-Item firmware/actuator-node/include/secrets.example.h firmware/actuator-node/include/secrets.h

# Build cả hai firmware
pio run -d firmware/actuator-node
pio run -d firmware/bridge-node
```

> **Lưu ý chân strapping ESP32-C3:** nút bấm trên mạch dùng GPIO 0, 8, 9. **Không giữ nút khi cắm nguồn hoặc nhấn Reset**, nếu không mạch sẽ vào chế độ bootloader.

### Thứ tự thử ở lab

| Bài thử | Thao tác | Kết quả mong đợi | Kết quả thực tế |
|---|---|---|---|
| Y1 — Relay & MAC (YD-ESP32-C3) | Nạp `firmware/actuator-node` qua USB-B (`pio run -d firmware/actuator-node -t upload --upload-port COMx`). Mở Serial Monitor 115200. | Thấy log `{"dev":"actuator","type":"log","msg":"actuator ready mac=... ap=192.168.4.1"}` và telemetry khởi động. Ghi lại MAC. | Chờ thử ở lab |
| Y2 — 4 nút & Web SoftAP | Nhấn lần lượt 4 nút trên mạch. Kết nối Wi-Fi `SilverSense-Local` (mật khẩu trong `secrets.h`) và mở `http://192.168.4.1`. | LED relay CH1–CH4 đảo trạng thái, nghe tiếng click, telemetry in ra Serial; trang web hiển thị và bấm BẬT/TẮT đồng bộ với nút cơ. | Chờ thử ở lab |
| Y3 — USB Serial JSON (Fallback) | Tắt `sim/actuator_sim.py`, đặt `TRANSPORT=serial:COMx` trong `gateway/.env`, chạy `python gateway/main.py`. Bấm công tắc trên CoreIOT hoặc `localhost:5000`. | `ss-actuator-node` lên online; `setCeilingFan`, `setNightLight`, `getState` hoạt động 2 chiều; heartbeat lên mỗi 30 giây. | Chờ thử ở lab |
| Y4 — Xác định chip QSZNTEC | Cắm QSZNTEC qua USB-C, chạy `pio device list` hoặc `esptool.py chip_id`. Nạp `firmware/bridge-node` (nếu chip là ESP32-C6 thì đổi sang platform `pioarduino`). Nếu Serial trống, thử `ARDUINO_USB_CDC_ON_BOOT=0`. | Serial in `{"dev":"bridge","type":"log","msg":"bridge ready mac=... ch=1"}`. Ghi lại MAC. | Chờ thử ở lab |
| Y5 — ESP-NOW kênh 1 | Điền MAC của bridge vào `firmware/actuator-node/include/config.h` và MAC của actuator vào `firmware/bridge-node/include/config.h`, bật `ESPNOW_PEER_CONFIGURED 1` ở cả hai, nạp lại. Cắm bridge vào laptop chạy `gateway/main.py`, cấp nguồn riêng cho actuator. | RPC từ CoreIOT / `localhost:5000` điều khiển được relay qua ESP-NOW; log bridge in `espnow tx_ok=... tx_fail=...`. | Chờ thử ở lab |
| Y6 — Tích hợp toàn hệ thống | Chạy đồng thời `room-node` thật + `gateway/main.py` + `bridge-node` + `actuator-node`. Thử kịch bản nóng (`> temp_hot`) và tối + chuyển động (`light < light_night` & `motion`). | RuleChain kích hoạt đúng `setCeilingFan` và `setNightLight` tới relay thật. Chạy thử lại tuyến USB fallback (Y3) để xác nhận dự phòng. | Chờ thử ở lab |

### Ghi lại địa chỉ MAC đọc ở lab

| Thiết bị | Chip xác nhận | Cổng COM | Địa chỉ MAC |
|---|---|---|---|
| `actuator-node` (YD-ESP32-C3) | ESP32-C3 | `COM7` | `48:CA:43:E5:C3:68` |
| `bridge-node` (QSZNTEC) | ESP32-C6 ✅ | `COM8` | `F0:F5:BD:0B:C5:48` |

