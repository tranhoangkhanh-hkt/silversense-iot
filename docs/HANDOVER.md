# BẮT ĐẦU Ở ĐÂY: bàn giao cho Huy (03/12/2026)

> Khánh đã xong toàn bộ phần **cloud + gateway + AI + CI**, chạy được hoàn toàn bằng simulator Python.
> Việc còn lại chủ yếu là **firmware cho 3 mạch** và **lên lab**. File này nói: cái gì đã có, cái gì chưa, làm gì tiếp theo thứ tự nào, xong khi nào.
> Huy chưa rảnh thì Khánh làm tiếp theo đúng file này.

## 1. Đọc theo thứ tự này (khoảng 1 giờ)

| # | File | Vì sao |
|---|---|---|
| 1 | [`docs/contracts.md`](contracts.md) | **Luật chung**: tên telemetry, RPC, định dạng serial JSON, ESP-NOW. Firmware sai một chữ là cloud không hiểu |
| 2 | [`docs/hardware.md`](hardware.md) | Mạch nào làm gì, module cắm cổng nào, GPIO, cạm bẫy, việc phải kiểm chứng ở lab |
| 3 | [`docs/PLAN.md`](PLAN.md) §6, §8 | Danh sách task H0–H6 và thứ tự ở lab |
| 4 | [`sim/room_node_sim.py`](../sim/room_node_sim.py), [`sim/actuator_sim.py`](../sim/actuator_sim.py) | **Hành vi mẫu**: firmware thật phải làm y hệt hai file này (cùng key, cùng RPC, cùng cách trả lời) |
| 5 | [`docs/learn/simulators.md`](learn/simulators.md), [`gateway.md`](learn/gateway.md), [`coreiot.md`](learn/coreiot.md) | Hiểu phía bên kia của dây: gateway và CoreIOT xử lý dữ liệu của mạch thế nào |
| 6 | [`docs/learn/ci.md`](learn/ci.md) §4 | Quy tắc khi thêm firmware để CI không đỏ |

## 2. Đã xong và đã kiểm chứng (bằng simulator, chưa có mạch thật)

| Task | Kết quả | Mã điểm | Ghi chú bàn giao |
|---|---|---|---|
| K0 | Khung repo, `contracts.md`, `pins.h` nháp cho room-node và actuator-node, `secrets.example.h` | — | `learn/k0-repo-and-contracts.md` |
| K1–K3 | 3 device + 3 profile trên CoreIOT; `sim/room_node_sim.py`; dashboard cho người nhà (biểu đồ, nút RPC, bảng alarm) | T11 | `learn/coreiot.md`, `coreiot/*.json` |
| K4–K5 | Rule chain `SilverSense Room`: ấm → quạt mini, nóng → quạt trần (qua gateway), tối + motion → đèn ngủ, SOS → alarm; alarm → Telegram | T12, T13 | `learn/coreiot.md` |
| K6 | Gateway Python: actuator-node là child device, RPC 2 chiều, `sim/actuator_sim.py` | T08, T15 | `learn/gateway.md` |
| K7 | Scheduler + virtual clock: nhắc thuốc (`dispensePill`), `pill_missed`, nhà tắm lâu, dậy muộn, demo ×120 | T08 | `learn/gateway.md` |
| K8 | Web UI người chăm sóc `localhost:5000` + demo panel | T10 | `learn/gateway.md` |
| K9 | AI z-score: P 0.80, R 0.89, F1 0.84 trên 30 ngày synthetic; alarm `Routine anomaly (AI)` | T09 | `learn/ai.md` |
| K10 | Bot Telegram hỏi "Hôm nay bà thế nào?" trả lời bằng Gemini | N01 | `learn/assistant.md` |
| K11 | CI GitHub Actions: pytest, build firmware, gitleaks | — | `learn/ci.md` |

Chạy thử toàn bộ hệ thống trên máy (cần `gateway/.env`, xem §5):
```powershell
python sim/actuator_sim.py
python gateway/main.py
python sim/room_node_sim.py
```
Mỗi lệnh một cửa sổ. Trong cửa sổ room_node_sim gõ `hot`, `dark`, `motion`, `pill`, `sos`… để giả cảm biến; mở `http://localhost:5000` và dashboard CoreIOT để xem.

## 3. Chưa làm

- **Toàn bộ firmware**: `firmware/*/src/` đang trống. Chỉ có `pins.h` (giả thuyết, chưa kiểm chứng) và `secrets.example.h`. bridge-node chưa có `pins.h` (không cần chân nào ngoài USB).
- `firmware/lab-tests/` trống; `docs/lab/bringup-checklist.md` chưa có.
- **Chưa lên lab lần nào**: mọi GPIO ngoài I2C/NeoPixel/LED, chip của QSZNTEC, mã IR, nguồn relay đều `[VERIFY]` (xem `hardware.md` §7).
- K12 (script đo độ trễ cho báo cáo Ch.4), Như Ý chưa bắt đầu báo cáo, `docs/ai-usage.md` chưa có.

## 4. Việc tiếp theo cho Huy (theo thứ tự)

Mỗi task: build được (`pio run`) là xong phần 🏠; phần 🔬 xong khi chạy được ở lab và có bằng chứng (log/ảnh/video).

| # | Task | Làm gì | Xong khi |
|---|---|---|---|
| 1 | **H0** 🏠 | Cài VS Code + PlatformIO; clone repo mẫu `nhanksd85/YoloUNO_PlatformIO`, build branch `OTA_update` và `ESP32-C3-Relay` | Cả hai `pio run` thành công |
| 2 | **H1 + H6** 🏠 | `firmware/lab-tests/`: `i2c_scanner`, `gpio_finder`, `ir_dump`, `relay_test` (mỗi cái một env PlatformIO). Viết `docs/lab/bringup-checklist.md` theo `hardware.md` §8: mỗi bước cắm gì, chạy gì, output mong đợi, lỗi thường gặp | Build OK; checklist đủ để cầm lên lab làm theo |
| 3 | **H2** 🏠 | room-node: copy cấu trúc từ `OTA_update` (ThingsBoard SDK). Đọc cảm biến → telemetry; nhận 5 RPC và shared attribute `bathroom_presence_cm` theo `contracts.md` §3 | Build OK. Nếu kịp: chạy Wokwi lên CoreIOT thật |
| 4 | **H4** 🏠 | actuator-node từ `ESP32-C3-Relay`: relay CH1/CH2, 4 nút, web SoftAP, nhận/gửi serial JSON theo `contracts.md` §5–6 | Build OK |
| 5 | **H5** 🏠 | bridge-node: ESP-NOW ↔ Serial, payload = nguyên dòng JSON, retry 3 lần (`contracts.md` §7); thêm ESP-NOW vào actuator-node | Build OK |
| 6 | **Lab** 🔬 | Theo `hardware.md` §8. **Ưu tiên quay video OTA 1.0 → 1.1 (H3, T14 = 2 điểm)** ngay khi room-node lên CoreIOT | Video + log từng mã điểm |

Nếu thời gian gấp: H2 + H3 (room-node + OTA) quan trọng nhất, vì T14 là 2 điểm lõi duy nhất cần mạch thật. ESP-NOW (H5) hỏng thì dùng **fallback**: cắm actuator-node thẳng USB vào laptop, gateway không phải sửa gì.

## 5. Các quyết định firmware phải theo (đã chốt, đừng đổi nếu chưa báo nhóm)

1. **room-node nối thẳng CoreIOT** bằng ThingsBoard Arduino SDK (như `OTA_update`): một thư viện lo MQTT, RPC, attributes, OTA.
2. **Firmware không có logic thời gian.** Không tự tính giờ uống thuốc, thời gian nhà tắm hay dậy muộn: gateway lo hết theo giờ ảo. room-node chỉ gửi dữ liệu thô (`temperature`, `light`, `motion`, `distance_cm`…) và sự kiện tức thời (`bathroom_occupied`, `pill_taken`, `sos`).
3. **Trả lời mọi RPC**, kể cả lệnh lạ (trả `{"error":"unknown method"}`), nếu không dashboard báo timeout.
4. **Nhận cả hai dạng params**: `{"on":true}` (RuleChain) và `true` / `60` trần (widget dashboard). Lệnh sai dạng không được làm treo mạch.
5. **Gửi trạng thái ban đầu khi khởi động** (room-node: `motion`, `bathroom_occupied`, `bedside_fan`; actuator-node: `ceiling_fan`, `night_light`).
6. **actuator-node gửi lại trạng thái mỗi 30 s** (heartbeat), và gửi ngay khi relay đổi (do RPC, nút bấm hay web).
7. Mọi số chân ở **`pins.h`**, dùng số GPIO thô, không dùng macro `D3`/`A0`.
8. **Serial JSON** 115200 baud, mỗi gói một dòng ≤200 byte. Gói lạ hoặc hỏng thì bỏ qua, không crash. Gateway bỏ qua dòng không phải JSON, nên in debug lên cùng cổng vẫn được, nhưng phải in **trọn một dòng**, không chen vào giữa một gói JSON. Tốt nhất là dùng `{"dev":"bridge","type":"log","msg":"..."}`.
9. **ESP-NOW**: kênh 1, unicast, MAC đọc ở lab ghi vào `include/config.h`.

## 6. Thử firmware với gateway có sẵn

- **room-node thật**: tắt `sim/room_node_sim.py` (chung token sẽ đá nhau khỏi broker). Gateway và dashboard giữ nguyên, không cần biết đó là mạch thật hay sim.
- **actuator-node / bridge thật**: tắt `sim/actuator_sim.py`, sửa `gateway/.env` thành `TRANSPORT=serial:COM5` (số COM xem trong Device Manager), chạy lại `python gateway/main.py`. Log gateway in từng dòng JSON nhận/gửi.
- Gửi lệnh thử: nút trên dashboard CoreIOT, web `localhost:5000`, hoặc demo: `python gateway/demo.py jump 06:55` (tới 07:00 gateway gửi `dispensePill` xuống room-node).

## 7. Bí mật, Git, CI

- **Token, mật khẩu không có trên GitHub.** Khánh gửi riêng cho Huy (Zalo/Messenger): Wi-Fi lab, token `ss-room-node`, tài khoản CoreIOT (nếu cần xem dashboard). Huy tự tạo `firmware/<node>/include/secrets.h` từ `secrets.example.h`. Không commit `secrets.h`, `.env`.
- Mỗi người **tự commit, tự push** phần mình (đề chấm điểm cá nhân theo commit history). Commit nhỏ, message rõ: `feat(room-node): read DHT20 with average + EMA filter`.
- CI tự build khi có `firmware/<node>/platformio.ini`. **Thêm `#define` nào vào `secrets.h` thì thêm vào `secrets.example.h`** (giá trị giả), nếu không CI đỏ.
- Dùng AI hỗ trợ phần nào thì ghi lại để khai báo trong báo cáo (`docs/ai-usage.md`).
- Đổi tên key/RPC: sửa `contracts.md` trước, báo nhóm, rồi mới sửa code.

## 8. Hỏi ai

- Cloud, gateway, AI, contracts: **Khánh**.
- Báo cáo, video, ảnh bằng chứng cần chụp: **Như Ý** (bằng chứng ghi ở cột "Bằng chứng" của `PLAN.md`).
