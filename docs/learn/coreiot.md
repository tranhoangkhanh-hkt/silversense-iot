# CoreIOT: ghi chú bàn giao (K1 → K5)

## K1: Device, device profile, token, REST API

**CoreIOT** là nền tảng dựng trên ThingsBoard 4.x. Tài khoản nhóm là *Tenant administrator* (toàn quyền).
Có: Solution templates (chỉ có template của trường, **không có "Assisted living"**), Customers, Rule chains, OTA updates, Notification center, Gateways.

| Khái niệm | Là gì | Trong SilverSense |
|---|---|---|
| **Entity** | Mọi đối tượng có hồ sơ trên server | device, dashboard, customer… |
| **Device** | Bản đại diện (digital twin) của một mạch thật: chứa telemetry, attributes, alarm, token | `ss-room-node` (YoloUNO), `ss-gateway` (Python trên laptop) |
| **Device profile** | Khuôn cấu hình chung cho một loại device: rule chain mặc định, alarm rules, firmware OTA | `ss-room`, `ss-gateway`, `ss-actuator`, tách riêng để OTA không đẩy nhầm firmware S3 xuống C3 |
| **Is gateway** | Cho phép device nói thay cho child device (topic `v1/gateway/...`) | Bắt buộc cho T15 |
| **Access token** | Chìa khóa bí mật của device; dùng làm *username* MQTT | `secrets.h`, `gateway/.env` |
| **Device ID** | UUID công khai của device; REST API dùng để chỉ định device | `.env`: `ROOM_NODE_DEVICE_ID` |
| **Tenant / Customer** | Chủ không gian / người được cấp quyền xem một phần | Người nhà dùng tài khoản Customer |

`ss-actuator-node` **không tạo tay**: gateway gửi `v1/gateway/connect` thì CoreIOT tự tạo. Đây là bằng chứng T15.

**MQTT**: giao thức publish/subscribe. CoreIOT là broker; device publish vào topic `v1/devices/me/telemetry`, port 1883, đăng nhập bằng token. QoS 1 = broker phải xác nhận đã nhận.

**REST API**: gọi chức năng server bằng HTTP. `POST /api/auth/login` → nhận **JWT** (vé tạm thời) → gửi kèm header `X-Authorization: Bearer <JWT>`; `GET /api/plugins/telemetry/DEVICE/{id}/values/timeseries?keys=...` đọc giá trị mới nhất.

**Kiểm tra**: `python gateway/check_coreiot.py` → gửi 1 telemetry giả bằng MQTT rồi đọc lại bằng REST, in `OK` (đã chạy thành công 02/12).

### Cách cài lại từ đầu
1. Tạo 3 device profile: `ss-room`, `ss-gateway`, `ss-actuator`.
2. Tạo device `ss-room-node` (profile `ss-room`) và `ss-gateway` (profile `ss-gateway`, tick *Is gateway*).
3. Copy token/ID vào `firmware/room-node/include/secrets.h` và `gateway/.env` (từ file `*.example`).
4. `pip install -r gateway/requirements.txt` → `python gateway/check_coreiot.py`.

## K3: Dashboard (T11)

T11 = "templates + design dashboards + monitor + control remotely":
- **Template**: device profile `ss-room` + dashboard dùng **entity alias** `Room` (widget trỏ tới alias, alias trỏ tới device → nhân dashboard cho người khác chỉ cần đổi alias).
- **Monitor**: Time series chart (`temperature`, `humidity`, realtime 1 h), Value card (`temperature`, `humidity`, `light`), Entities table (`motion`, `bathroom_occupied`, `bedside_fan`).
- **Control remotely**: Slider → *Execute RPC* `setBedsideFan` → room-node trả lời và báo lại `bedside_fan`.
- **Shared attributes** trên `ss-room-node`: `temp_warm`, `temp_hot` (Double), `light_night`, `bathroom_presence_cm` (Integer). Đổi trên web là thiết bị nhận ngay, không cần nạp lại firmware.

Lưu ý: ô chọn key của widget chỉ hiện key **đã từng được gửi lên**. Vì vậy thiết bị gửi trạng thái ban đầu lúc khởi động.

**Bản v2 (07/12): dashboard dựng bằng code** `python coreiot/build_dashboard.py [--public]` (19 widget, tiếng Anh):
header có giờ nhà (giờ ảo của gateway) → 6 value card (nhiệt độ, độ ẩm, ánh sáng, cảm biến nhà tắm, số lần cử động/giờ,
điểm AI) → 2 biểu đồ → *Home status* và *Daily insight (AI)* (Markdown/HTML card, đọc nhiều device cùng lúc) →
điều khiển (slider quạt đầu giường, 2 công tắc relay, nút `dispensePill`, `showMessage`, `setStatus`) → bảng alarm của
**cả 3 device** (alias kiểu *entity list*) + biểu đồ cột hoạt động theo giờ.
- **Public link**: dashboard gán cho customer *Public* và 3 device cũng phải gán cho *Public* thì người xem không
  đăng nhập mới đọc được dữ liệu. Ai có link đều xem được → chỉ dùng cho demo, ghi rõ trong báo cáo (privacy trade-off).
- Vì sao dựng bằng code: dựng lại giống hệt bất kỳ lúc nào, review được trong git (Infrastructure as Code).

**Tin Telegram v2** (`python coreiot/update_alerts.py`, test script trên server trước rồi mới lưu): mỗi loại alarm
một câu tiếng Anh có số đo, ngưỡng, giờ (giờ nhà khi là sự kiện theo giờ ảo) và việc người nhà nên làm; SOS bấm lại
báo "SOS AGAIN". Thêm alarm **Room sensor offline**: rule chain bắt sự kiện *Inactivity Event* / *Activity Event*
của `ss-room-node` (server attribute `inactivityTimeout` = 60 s) → alarm MAJOR + Telegram, tự clear khi mạch có mạng lại.

## K4: RuleChain (T12) + alarm

Chain `SilverSense Room` = bản sao của Root Rule Chain (giữ các node lưu telemetry/attribute) + logic gắn **sau `Save Timeseries`**. Gắn vào chain bằng device profile `ss-room` → *Default rule chain*. File export: `coreiot/rulechain_silversense_room.json` (`python coreiot/export_config.py`).

```
Save Timeseries ─Success→ ① Get thresholds (originator attributes: shared temp_warm/temp_hot/light_night, latest bedside_fan → metadata)
   ├─Success→ ② Fan needs change? (filter) ─True→ ③ Build fan RPC (transform) ─Success→ ④ RPC call request → room-node
   ├─Success→ ⑤ Temperature level (switch) ─Hot→ ⑥ Create alarm "High temperature" (MAJOR)
   │                                        └─Normal→ ⑦ Clear alarm "High temperature"
   └─Success→ ⑧ Is SOS? (filter) ─True→ ⑨ Create alarm "SOS" (CRITICAL, người nhà tự clear)
```

- **Node**: khối xử lý; tin nhắn đi theo nhãn mũi tên (Success/True/False/tên tự đặt).
- **Metadata**: thông tin kèm tin nhắn; shared attribute vào metadata với tiền tố `shared_`, server attribute `ss_`, client `cs_`. Giá trị luôn là **chuỗi** → `parseFloat`/`parseInt`.
- **Filter** trả true/false; **Switch** trả tên nhánh (cần 3 kết quả: Hot / Normal / bỏ qua tin không có nhiệt độ); **Transformation** đổi nội dung tin (biến telemetry thành lệnh `{method, params}`).
- Chỉ gửi RPC khi trạng thái quạt **cần đổi** (tránh gửi lệnh mỗi 10 s).
- Create alarm khi alarm cùng type đang active → chỉ *cập nhật*, không tạo dòng mới.

**Lỗi đã gặp**: tên key / alarm type / nhãn **phân biệt hoa thường và sai thì không báo lỗi** (`beside_fan`, `High Temperature` vs `High temperature`). Luôn copy từ `docs/contracts.md`. Sửa node xong phải bấm **✓ Apply changes** ở góc dưới phải. Kẹt thì bật **Debug** trên node → tab **Events**.

## K5: Alarm → Telegram (T13)

- Bot tạo bằng **@BotFather**; token để trong `gateway/.env` (`TELEGRAM_BOT_TOKEN`). Người dùng phải bấm **Start** với bot trước thì bot mới có **chat id** để nhắn lại.
- `python gateway/telegram_setup.py`: kiểm tra bot, lấy chat id, gửi tin thử, lưu `telegram_token` + `telegram_chat_id` thành **server attribute** của `ss-room-node`.
- RuleChain: node ① lấy thêm server attributes (vào metadata thành `ss_telegram_token`, `ss_telegram_chat_id`) → Create alarm **Created** / Clear alarm **Cleared** → `Build Telegram message` (transform thành `{chat_id, text}`) → `Send Telegram` (REST API call `POST https://api.telegram.org/bot${ss_telegram_token}/sendMessage`).
- Vì sao dùng nhãn **Created**: chỉ bật khi alarm *mới*, nên mỗi sự cố chỉ 1 tin (chống spam).
- Vì sao token để ở server attribute: file RuleChain export lên GitHub chỉ có `${ss_telegram_token}`, không có token thật.
- Notification center của CoreIOT không có kênh Telegram, nên dùng REST API call.

## K6b: RuleChain điều khiển thiết bị con qua gateway (F02 mức 2, F03, T12 + T15)

- **Relation** `ss-room-node` —**Controls**→ `ss-actuator-node`: khai báo "phòng này điều khiển thiết bị kia". RuleChain đi theo quan hệ này để tìm thiết bị nhận lệnh, không ghi cứng tên thiết bị (nhiều phòng thì mỗi phòng một relation).
- Quạt trần bám theo **chuyển trạng thái của alarm**: High temperature **Created** → `setCeilingFan {on:true}`, **Cleared** → `{on:false}`. Mỗi lần đổi chỉ gửi 1 lệnh.
- Đèn ngủ: mỗi tin có `light` hoặc `motion` → tối + có chuyển động thì bật, sáng thì tắt, tối mà không ai đi thì giữ nguyên.
- **Change originator** (Related entity, From, Controls): đổi "người gửi" của tin nhắn từ room-node sang actuator, để node RPC gửi lệnh tới actuator. CoreIOT tự chuyển RPC qua `ss-gateway` vì actuator là con của gateway.
- Trước khi gửi, lấy trạng thái hiện tại của actuator (`ceiling_fan`, `night_light`), chỉ gửi khi **cần đổi** (cùng ý tưởng với quạt đầu giường ở K4).

```
⑥ Created / ⑦ Cleared → ⑩ Ceiling fan command ─┐
① Success → ⑪ Night light command ─────────────┤
                                                └→ ⑫ To actuator (change originator) → ⑬ Actuator state → ⑭ Actuator needs change? ─True→ ⑮ RPC call request
```

**Lỗi đã gặp (03/12)**: script ⑪ viết gọn bằng toán tử 3 ngôi (`a != null ? a : b == "true"`) bị TBEL báo lỗi lúc chạy `expecting java.lang.Boolean but found java.lang.String`, nên **không lệnh đèn ngủ nào đi ra** và CoreIOT không hiện lỗi nếu chưa bật Debug. Cách tránh: trong TBEL viết `if { } else { }` đầy đủ, ép kiểu rõ (`parseFloat`, so sánh với `"true"`), và **bấm "Test script function"** trong cửa sổ sửa node (nhập msg/metadata mẫu) trước khi Apply. Metadata từ node *Originator attributes* luôn là **chuỗi** (`"5"`, `"false"`), còn `msg` giữ đúng kiểu JSON (số, bool).
