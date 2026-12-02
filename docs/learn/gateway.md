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
