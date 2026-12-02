# Simulators: ghi chú bàn giao

Mục đích: làm cloud/gateway **khi chưa có thiết bị**. Simulator dùng **đúng token và đúng contracts** của thiết bị thật, nên CoreIOT không phân biệt được sim với mạch thật. Khi có mạch thật thì tắt sim, mọi thứ trên cloud giữ nguyên.

## `sim/room_node_sim.py`: giả làm YoloUNO (`ss-room-node`)

```powershell
python sim/room_node_sim.py
```

| Hàm | Làm gì |
|---|---|
| `on_connect` | Broker chấp nhận đăng nhập → subscribe topic RPC + attributes, xin giá trị shared attributes hiện tại |
| `on_message` | Phân loại tin đến: RPC (trả lời vào `rpc/response/{id}`) hay cập nhật shared attribute |
| `handle_rpc` | Làm đúng việc mạch thật sẽ làm với 5 RPC trong contracts §3 rồi trả kết quả |
| `send` | Publish 1 gói telemetry |
| `periodic_loop` | Luồng nền: mỗi 10 s làm nhiễu nhẹ giá trị cảm biến rồi gửi |
| `command` | Lệnh gõ trên console để giả hành động vật lý, event gửi ngay lập tức |

Lệnh console: `hot`, `warm`, `cool`, `dark`, `bright`, `motion`, `bath`, `pill`, `sos`, `status`, `quit`.

Điểm cần nhớ khi vấn đáp:
- **RPC phải được trả lời** đúng `id` lấy từ cuối topic `v1/devices/me/rpc/request/{id}`, nếu không widget báo timeout.
- Shared attribute đến theo 2 kiểu: trả lời yêu cầu (`{"shared": {...}}` trên `attributes/response/1`) và đẩy xuống khi có người sửa trên server (`{...}` trên `v1/devices/me/attributes`).
- `loop_start()` chạy mạng ở luồng nền, nên luồng chính rảnh để đọc lệnh `input()`.
