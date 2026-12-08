# SilverSense: Interface contracts

> Đây là **bản thỏa thuận chung** cho room-node (Huy), actuator-node và bridge-node (Như Ý), gateway và cloud (Khánh).
> Mọi tên key, tên lệnh, định dạng gói tin **phải khớp chính xác** (phân biệt hoa/thường).
> Muốn đổi gì thì sửa file này trước, báo cả nhóm, rồi mới sửa code.

---

## 1. Danh sách feature (F-code dùng xuyên suốt báo cáo, video, bảng tự đánh giá)

| F | Feature (mô tả kiểm chứng được) | Thiết bị | Mã điểm |
|---|---|---|---|
| F01 | Đo nhiệt độ, độ ẩm, ánh sáng mỗi 10 s; hiển thị trên dashboard CoreIOT | room-node | T11 |
| F02 | Phản ứng nóng 2 mức: `temperature > temp_warm` → bật quạt mini đầu giường; `> temp_hot` → bật relay "quạt trần" + alarm | room-node, actuator-node, RuleChain | T12, T13, T15 |
| F03 | Đèn ngủ tự động: `light < light_night` **và** có `motion` → bật relay "đèn ngủ" | room-node, actuator-node, RuleChain | T12, T15 |
| F04 | Nhắc thuốc: đến giờ (`pill_schedule`) → servo nhả thuốc + LCD + đèn vàng; bấm nút remote xác nhận → `pill_taken`; quá `pill_window_min` → `pill_missed` + alarm | room-node, gateway | T08, T12, T13 |
| F05 | An toàn nhà tắm: siêu âm phát hiện có người; ở lâu hơn `bathroom_limit_min` → `bathroom_alert` + alarm | room-node, gateway | T08, T13 |
| F06 | SOS: bấm nút SOS trên remote IR → alarm CRITICAL + Telegram | room-node, RuleChain | T12, T13 |
| F07 | Dashboard cho người nhà: xem trạng thái, lịch sử, alarm; điều khiển quạt/đèn từ xa | CoreIOT | T11 |
| F08 | Điều khiển tại chỗ không cần Internet: web trên actuator-node + 4 nút bấm trên mạch | actuator-node | T07 |
| F09 | Gateway cục bộ: chuyển dữ liệu/lệnh giữa actuator-node và CoreIOT; actuator-node là child device của gateway | gateway, bridge-node | T08, T15, T06 |
| F10 | Giao diện gateway cho người chăm sóc + demo panel (tua giờ, nhảy giờ) | gateway | T10 |
| F11 | AI phát hiện bất thường thói quen (`late_wakeup`, `low_activity`, `long_bathroom`) và gửi lên CoreIOT | gateway | T09 |
| F12 | Cập nhật firmware room-node từ xa qua CoreIOT | room-node | T14 |
| F13 | Trợ lý Telegram: "Hôm nay bà thế nào?" / "How is Grandma today?" → LLM trả lời từ dữ liệu trong ngày | gateway | N01 |

---

## 2. Device trên CoreIOT

| Tên device (chính xác) | Device profile | Loại | Kết nối |
|---|---|---|---|
| `ss-room-node` | `ss-room` | thường | MQTT trực tiếp, token riêng |
| `ss-gateway` | `ss-gateway` | tick **Is gateway** | MQTT, token riêng |
| `ss-actuator-node` | `ss-actuator` | child của `ss-gateway` | tạo tự động khi gateway gửi `v1/gateway/connect` `{"device":"ss-actuator-node","type":"ss-actuator"}` (`type` = tên device profile) |

MQTT topic chuẩn của ThingsBoard/CoreIOT:
- Telemetry: `v1/devices/me/telemetry`
- Attributes: `v1/devices/me/attributes` (nhận shared attribute ở cùng topic)
- RPC xuống: `v1/devices/me/rpc/request/{id}` → **bắt buộc trả lời** `v1/devices/me/rpc/response/{id}`
- Gateway API: `v1/gateway/connect`, `v1/gateway/telemetry`, `v1/gateway/attributes`, `v1/gateway/rpc`

---

## 3. `ss-room-node`

**Telemetry**: môi trường gửi mỗi 10 s; các key đánh dấu ⚡ gửi **ngay khi đổi**. Lúc khởi động, firmware gửi một lần trạng thái ban đầu `{"motion":false,"bathroom_occupied":false,"bedside_fan":0}` để mọi key đều có sẵn trên server.

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `temperature` | float °C | DHT20 (đã lọc) |
| `humidity` | float % | DHT20 |
| `light` | int 0–100 | % sáng (100 = sáng nhất) `[VERIFY chiều tăng/giảm ở lab]` |
| `motion` ⚡ | bool | PIR |
| `distance_cm` | float | siêu âm (đã lọc) |
| `bathroom_occupied` ⚡ | bool | `distance_cm < bathroom_presence_cm` |
| `bedside_fan` ⚡ | int 0–100 | tốc độ quạt mini |
| `pill_taken` ⚡ | int `1` | sự kiện: đã bấm xác nhận uống thuốc |
| `sos` ⚡ | int `1` | sự kiện: bấm SOS |

Firmware version: ThingsBoard SDK tự gửi `current_fw_title`, `current_fw_version`, `fw_state` khi làm OTA (T14).

**Shared attributes** (đặt trên CoreIOT, firmware/RuleChain đọc):

| Key | Mặc định | Dùng ở |
|---|---|---|
| `temp_warm` | 30 | RuleChain (F02) |
| `temp_hot` | 33 | RuleChain (F02) |
| `light_night` | 20 | RuleChain (F03) |
| `bathroom_presence_cm` | 50 | firmware (F05) |

**RPC nhận** (`method` → `params` → trả lời):

| method | params | Firmware làm gì | response |
|---|---|---|---|
| `dispensePill` | `{}` | servo quay nhả thuốc, LCD "Uong thuoc", LED vàng | `{"ok":true}` |
| `showMessage` | `{"l1":"...","l2":"..."}` | in 2 dòng LCD (≤16 ký tự, không dấu) | `{"ok":true}` |
| `setStatus` | `{"color":"green"\|"yellow"\|"red"\|"blue"}` | đổi màu NeoPixel | `{"ok":true}` |
| `setBedsideFan` | `{"speed":0..100}` **hoặc** chỉ một số `60` (widget slider gửi số trần) | PWM quạt mini | `{"speed":N}` |
| `setClock` | `{"epoch":1765000000,"scale":120}` | lưu giờ ảo để LCD hiển thị | `{"ok":true}` |

Màu NeoPixel: xanh lá = bình thường, vàng = tới giờ thuốc, đỏ = alarm/SOS, xanh dương = đang OTA.

---

## 4. `ss-gateway`

**Telemetry** (gateway tính ra, theo **giờ ảo**):

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `virtual_time` | string `"HH:MM"` | giờ ảo hiện tại |
| `pill_missed` | int `1` | sự kiện quên thuốc (F04), gửi kèm `pill_dose` |
| `pill_dose` | string `"07:00"` | cữ thuốc bị quên |
| `bathroom_duration_s` | int | thời gian ở nhà tắm lần gần nhất (F05) |
| `bathroom_alert` | int `1` | sự kiện ở quá lâu (F05), gửi kèm `bathroom_duration_s` lúc báo |
| `wakeup_time` | string `"06:32"` | lần đầu có motion sau 04:00 (giờ ảo) |
| `late_wakeup` | int `1` | qua `wakeup_limit` mà chưa có motion (luật cố định, khác với AI F11) |
| `activity_level` | int | số lần có motion trong giờ ảo vừa qua (gửi mỗi đầu giờ ảo) |
| `anomaly_score` | float | điểm bất thường = z-score lớn nhất, ≥ 0 (F11); gửi mỗi 10 s thật |
| `anomaly_type` | string | `late_wakeup` / `low_activity` / `long_bathroom` / `none`; **chỉ gửi khi đổi** (ngưỡng z > 3) |
| `anomaly_info` | string | câu giải thích đi kèm `anomaly_type`, ví dụ "Dậy muộn bất thường (bà thường dậy 06:27 ± 11 phút), z = 4.2" |
| `daily_summary` | string | tóm tắt ngày (bản template, không LLM), gửi mỗi giờ ảo; bot Telegram (N01) dùng cùng dữ liệu để Gemini trả lời |

**Shared attributes**: `demo_mode` (bool), `time_scale` (1/60/120), `pill_schedule` (`"07:00,12:00,19:00"`), `pill_window_min` (30), `bathroom_limit_min` (20), `wakeup_limit` (`"08:00"`).

**RPC nhận**: `demoJump {"hhmm":"05:55"}` (nhảy **tới** HH:MM kế tiếp, không lùi), `setTimeScale {"scale":120}` (bật demo với tốc độ đó), `demoReal {}` (về giờ thật ×1). Trả lời `{"virtual_time":"HH:MM","scale":120}`.
`loadScenario {"name":"normal_morning" | "grandma_not_up"}` (08/12): cảnh kịch bản, xem `gateway/scenario.py`. Gateway clear alarm cũ, nhảy tới 05:55 của một ngày mới, ×120, phát sự kiện motion / pill_taken / bathroom_occupied theo kịch bản (sự kiện thật của 3 key này bị bỏ qua trong lúc chạy), dừng đồng hồ ở cuối cảnh (`scale` = 0).
Mọi telemetry của `ss-gateway` từ 08/12 đều kèm `virtual_time` (để tin Telegram ghi đúng giờ ảo). `setClock` gửi room-node được tính lúc gửi đi, cộng trước 0,7 s × scale (bù độ trễ), và gửi lại mỗi 10 s khi đồng hồ chạy nhanh. Lúc đồng hồ dừng thì gửi scale 0.001, vì firmware không nhận scale 0.

`demo_mode = false` → gateway quay về giờ thật, ×1. Trạng thái demo chỉ nằm trong RAM của gateway; khởi động lại là về giờ thật.

**Alarm** (rule chain `SilverSense Gateway`, gắn vào profile `ss-gateway`): `pill_missed` → **Pill missed** (MAJOR), `bathroom_alert` → **Long bathroom stay** (CRITICAL), `late_wakeup` → **Late wakeup** (MAJOR); `anomaly_type` ≠ `none` → **Routine anomaly (AI)** (MAJOR), `anomaly_type = none` → clear alarm đó; mỗi alarm gửi Telegram (alarm AI chỉ gửi lúc Created/Cleared). Alarm nằm trên device `ss-gateway`.

---

## 5. `ss-actuator-node` (child của gateway)

| Telemetry | Kiểu | | RPC | params | response |
|---|---|---|---|---|---|
| `ceiling_fan` | bool | | `setCeilingFan` | `{"on":true}` **hoặc** `true` trần | `{"ceiling_fan":true}` |
| `night_light` | bool | | `setNightLight` | `{"on":true}` **hoặc** `true` trần | `{"night_light":true}` |
| `button` | int 1–4 | sự kiện nhấn nút tay | `getState` | `{}` | `{"ceiling_fan":..,"night_light":..}` |

> Firmware **phải nhận cả hai dạng params**: RuleChain gửi `{"on":true}`, còn widget công tắc / slider trên dashboard gửi giá trị trần (`true`, `60`). Một lệnh sai dạng không được làm treo hay khởi động lại mạch. Method lạ → trả `{"error":"unknown method <tên>"}`.

Gửi `{"ceiling_fan":..,"night_light":..}`: lúc khởi động, ngay khi relay đổi (do RPC, nút bấm hay web), và **mỗi 30 s** (heartbeat, giống `sim/actuator_sim.py`) để gateway biết mạch còn sống.

Relay: CH1 = quạt trần, CH2 = đèn ngủ, CH3/CH4 dự phòng.

---

## 6. Serial JSON (bridge-node ↔ gateway, hoặc actuator-node ↔ gateway khi fallback)

- 115200 baud, UTF-8, **mỗi gói là 1 dòng JSON, kết thúc bằng `\n`**, tối đa 200 byte.
- Trường `dev`: `"actuator"` (gateway ánh xạ sang tên CoreIOT `ss-actuator-node`) hoặc `"bridge"`.
- **Định dạng giống hệt nhau dù đi qua bridge hay cắm thẳng**: đó là điều kiện để fallback chạy được.

Thiết bị → gateway:
```json
{"dev":"actuator","type":"telemetry","data":{"ceiling_fan":true,"night_light":false}}
{"dev":"actuator","type":"rpc_resp","id":12,"data":{"ceiling_fan":true}}
{"dev":"bridge","type":"log","msg":"espnow tx_ok=120 tx_fail=2"}
```
Gateway → thiết bị:
```json
{"dev":"actuator","type":"rpc","id":12,"method":"setCeilingFan","params":{"on":true}}
```

Luồng RPC đầy đủ: dashboard/RuleChain → CoreIOT → `v1/gateway/rpc` `{"device":"ss-actuator-node","data":{"id":12,"method":"setCeilingFan","params":{"on":true}}}` → gateway → serial (dòng ở trên) → actuator bật relay → `rpc_resp` → gateway publish `v1/gateway/rpc` `{"device":"ss-actuator-node","id":12,"data":{"ceiling_fan":true}}`.

---

## 7. ESP-NOW (actuator-node ↔ bridge-node, T06)

- Kênh Wi-Fi cố định **1** cho cả hai (actuator phát SoftAP ở kênh 1; bridge đặt kênh 1).
- Gửi **unicast** tới MAC của bên kia. MAC đọc ở lab (in ra Serial lúc khởi động), ghi vào `include/config.h` của từng node.
- **Payload = nguyên văn dòng JSON ở §6** (không kèm `\n`, ≤200 byte < giới hạn 250 byte). Bridge chỉ chuyển tiếp nguyên văn, không dịch.
- Độ tin cậy: dùng ACK tầng MAC có sẵn của ESP-NOW (callback gửi báo SUCCESS/FAIL). FAIL thì gửi lại tối đa 3 lần, cách nhau 50 ms. Đếm `tx_ok`, `tx_fail` để đo packet loss cho Ch.4.

---

## 8. Chân GPIO

Mọi số chân chỉ nằm trong `firmware/<node>/include/pins.h`. **Không dùng macro `D3`, `A0`… trong code** (board file của repo mẫu dùng variant `m5stack_atoms3` nên các macro này sai với YoloUNO). Sửa ở lab thì chỉ sửa `pins.h`.
