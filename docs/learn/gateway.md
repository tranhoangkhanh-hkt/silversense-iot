# Gateway Python: ghi chú bàn giao (K6 → K8)

## K6: Gateway lõi (T08 + T15)

```
actuator-node ──ESP-NOW──> bridge-node ──USB serial──┐
                                                     ├─ JSON lines ─> gateway/main.py ──MQTT Gateway API──> CoreIOT
sim/actuator_sim.py ──────────── TCP localhost:7000 ─┘                 (token ss-gateway)        child: ss-actuator-node
```

**T08** (gateway trên PC: gom dữ liệu, gửi lên CoreIOT, nhận lệnh và phân phối xuống thiết bị local): `main.py` đọc dòng JSON từ thiết bị, đẩy lên CoreIOT; nhận RPC từ CoreIOT, chuyển xuống đúng thiết bị.
**T15** (gateway trên CoreIOT đồng bộ với gateway local): `ss-gateway` có tick *Is gateway*; khi gateway gửi `v1/gateway/connect`, CoreIOT **tự tạo** `ss-actuator-node` (profile `ss-actuator`) làm con của gateway; telemetry, RPC và trạng thái online/offline của con đồng bộ hai chiều.

| File | Hàm / lớp | Làm gì |
|---|---|---|
| `transport.py` | `open_transport(spec)` | `serial:COM5` → `SerialTransport`, `tcp:localhost:7000` → `TcpTransport`; cùng giao diện `read_line()` / `send_line()`, nên phần còn lại không cần biết đang nói với mạch thật hay sim |
| | `TcpTransport.read_line` | TCP là dòng byte liên tục: gom byte tới khi đủ một dòng `\n` |
| `coreiot_gateway.py` | `CoreIOTGateway.start` | Đăng nhập MQTT bằng token `ss-gateway`, subscribe `v1/gateway/rpc` |
| | `connect_device` / `disconnect_device` | Báo con online/offline (`v1/gateway/connect` / `disconnect`) |
| | `send_telemetry` | `v1/gateway/telemetry` `{"ss-actuator-node": [{"ts":…, "values":{…}}]}` |
| | `_on_message` → `on_device_rpc` | RPC cho con đến trên `v1/gateway/rpc` → chuyển cho `main.py` |
| | `reply_rpc` | Trả lời RPC đúng `id`, nếu không widget/RuleChain chờ tới timeout |
| `main.py` | `Gateway.handle_line` | Dòng JSON từ thiết bị → telemetry hoặc trả lời RPC lên CoreIOT |
| | `Gateway.on_device_rpc` | RPC từ CoreIOT → dòng JSON `{"dev":"actuator","type":"rpc",…}` xuống thiết bị; mất kết nối local thì trả `{"error":"device offline"}` |
| | `Gateway.run` | Mở link, đọc liên tục; rút cáp/tắt sim → báo con offline, 3 s thử lại |
| `sim/actuator_sim.py` | `ActuatorSim` | Giả bridge + actuator qua TCP, nói đúng giao thức serial; gõ `1`/`2` = bấm nút tay |

**Đã kiểm chứng (02/12)**: CoreIOT tự tạo `ss-actuator-node` (profile `ss-actuator`); RPC `setCeilingFan` gửi từ REST API đi qua gateway xuống sim và trả lời về trong ~2 s; telemetry `ceiling_fan` cập nhật.

### Chạy
```powershell
python sim/actuator_sim.py      # cửa sổ 1 (khi chưa có thiết bị)
python gateway/main.py          # cửa sổ 2
```
Ở lab: đổi `TRANSPORT=serial:COMx` trong `gateway/.env` (xem cổng COM trong Device Manager), không sửa code.

## K7: Scheduler + virtual clock (F04, F05, dậy muộn; T08 + demo mode)

**Vì sao logic thời gian nằm ở gateway?** Một chỗ duy nhất biết "bây giờ là mấy giờ" → tua nhanh được khi demo, firmware chỉ báo sự kiện thô (`motion`, `bathroom_occupied`, `pill_taken`) nên đơn giản.

```
room-node ──MQTT──> CoreIOT ──REST (đọc lịch sử 1 s/lần)──> scheduler_service ──> scheduler (logic thuần)
    ▲                  ▲                                          │ hành động
    └── RPC (REST one-way): dispensePill, showMessage, setStatus, setClock
                       └── telemetry ss-gateway: pill_missed, bathroom_alert, late_wakeup... → rule chain "SilverSense Gateway" → alarm + Telegram
```

| File | Hàm / lớp | Làm gì |
|---|---|---|
| `virtual_clock.py` | `VirtualClock.now` | `virtual = virtual_start + (real − real_start) × scale` |
| | `set_scale` / `jump` / `reset_to_real` | Đổi tốc độ, nhảy **tới** HH:MM kế tiếp, quay về giờ thật; mỗi lần đổi thì "đặt lại mốc" (`_rebase`) để quá khứ không bị xê dịch |
| `scheduler.py` | `Settings.update` | Shared attributes của `ss-gateway` → cấu hình (lịch thuốc, ngưỡng) |
| | `crossings` | Các thời điểm "07:00" nằm trong khoảng (lần tick trước, bây giờ]; xử lý qua nửa đêm. Dùng **vượt mốc** thay vì "bằng đúng 07:00" vì ×120 thì mỗi tick nhảy 2 phút ảo |
| | `Scheduler.tick` | Gọi mỗi giây với giờ ảo: tới cữ thuốc → `dispensePill`; quá `pill_window_min` → `pill_missed`; ở nhà tắm quá `bathroom_limit_min` → `bathroom_alert`; qua `wakeup_limit` mà chưa có motion → `late_wakeup`; mỗi đầu giờ → `activity_level` |
| | `Scheduler.on_event` | Sự kiện từ room-node: `pill_taken` xác nhận cữ đang chờ; `bathroom_occupied` bắt đầu/kết thúc đo; `motion` đầu tiên sau 04:00 = giờ dậy |
| | `Scheduler.reset` | Sau `demoJump`: không bắn bù những gì bị nhảy qua |
| | `Scheduler.log` | Nhật ký từng ngày (thuốc, giờ dậy, nhà tắm, hoạt động) cho web UI (K8), AI (K9), bot LLM (K10) |
| `room_client.py` | `events_since` | Đọc **lịch sử** (không chỉ giá trị mới nhất) để không mất xung motion true→false giữa 2 lần đọc |
| | `rpc` | Gửi lệnh one-way tới room-node |
| `scheduler_service.py` | `run` | Vòng lặp 1 s: đọc sự kiện, tick, gửi `virtual_time` mỗi 10 s |
| | `on_attributes` / `on_rpc` | Shared attribute thay đổi; RPC `demoJump`, `setTimeScale` từ dashboard |
| `coreiot_gateway.py` | `send_own_telemetry`, `_on_message` | Cùng 1 kết nối MQTT vừa làm gateway cho con, vừa là device `ss-gateway` (attributes, RPC của chính nó) |
| `demo.py` | | Điều khiển demo từ dòng lệnh: `python gateway/demo.py speed 120`, `python gateway/demo.py jump 06:55` (gửi RPC tới `ss-gateway` qua CoreIOT) |
| `coreiot/setup_gateway.py` | `main` | Tạo shared attributes mặc định, chép Telegram settings, tạo rule chain `SilverSense Gateway`, gắn vào profile `ss-gateway` |

**Thời điểm của sự kiện** = giờ ảo lúc gateway **nhìn thấy** nó (trễ ≤ 1 s thật ≈ 2 phút ảo ở ×120), không dùng timestamp của server: đồng hồ server lệch laptop vài giây, nhân 120 thành vài phút.

**Đã kiểm chứng (03/12, ×120)**: `demoJump 06:55` → 07:00 `dispensePill` + LCD + đèn vàng → 07:30 `pill_missed` → 08:00 `late_wakeup` → vào nhà tắm 08:03, 08:23 `bathroom_alert` → 3 alarm trên `ss-gateway` + Telegram. `demoJump 11:58` → 12:00 nhắc thuốc → bấm `pill` → đèn xanh, không báo quên. Unit test: `python -m pytest gateway/tests -q` (11 test, thay cả ngày bằng vài mili-giây).

**Lỗi đã gặp**: chạy 2 bản `gateway/main.py` (hoặc 2 room sim) cùng lúc → cùng client id/token → server đá nhau ra liên tục, log "connected" lặp mỗi giây. Chỉ chạy **một** bản mỗi chương trình.
