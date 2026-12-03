# Bắt đầu làm firmware SilverSense (03/12/2026)

> Khánh đã xong toàn bộ phần **cloud + gateway + AI + CI**, chạy được hoàn toàn bằng simulator Python.
> Huy làm **room-node và OTA** trước. Sau khi Huy bàn giao, Như Ý làm **actuator-node và bridge-node**. Huy và Như Ý cùng viết báo cáo theo [kế hoạch](PLAN.md).

## 1. Đọc theo thứ tự này (khoảng 1 giờ)

| # | File | Vì sao |
|---|---|---|
| 1 | [`docs/contracts.md`](contracts.md) | **Luật chung**: tên telemetry, RPC, định dạng serial JSON, ESP-NOW. Firmware sai một chữ là cloud không hiểu |
| 2 | [`docs/hardware.md`](hardware.md) | Mạch nào làm gì, module cắm cổng nào, GPIO, cạm bẫy, việc phải kiểm chứng ở lab |
| 3 | [`docs/PLAN.md`](PLAN.md) §6–9 | Việc của mỗi người, điều kiện bàn giao và cách chia báo cáo |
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

- **Firmware ứng dụng**: code room-node H1–H6 đã build được. Telemetry, RPC và OTA còn chờ xác minh trên mạch. Actuator-node và bridge-node thuộc chặng của Như Ý.
- Ba chương trình H2 đã build được. Kiểm tra trên mạch thật theo [checklist chạy thử](lab/bringup-checklist.md).
- **Chưa lên lab lần nào**: mọi GPIO ngoài I2C/NeoPixel/LED, chip của QSZNTEC, mã IR, nguồn relay đều `[VERIFY]` (xem `hardware.md` §7).
- K12 (script đo độ trễ cho báo cáo Ch.4), Như Ý chưa bắt đầu báo cáo, `docs/ai-usage.md` chưa có.

## 4. Chặng 1 — Huy làm từng bước

Bạn đang viết chương trình chạy trên YoloUNO. Mạch gửi **telemetry** (số đo và sự kiện) lên CoreIOT, nhận **RPC** (lệnh điều khiển) và trả kết quả. Gateway Python dùng các sự kiện đó để xử lý lịch thuốc và cảnh báo. **OTA** là bài chứng minh bạn có thể cập nhật chương trình từ CoreIOT sau lần nạp USB đầu tiên.

### H1. Build mẫu rồi dựng project của nhóm

1. Cài extension **PlatformIO IDE** trong VS Code. Mở **PlatformIO Core CLI** từ PlatformIO và chạy `pio --version`. Nếu PowerShell thường báo không tìm thấy `pio`, dùng terminal của PlatformIO.
2. Từ thư mục gốc repo SilverSense, clone mẫu thành **thư mục ngang hàng** và build. Bước này có thể làm khi chưa có YoloUNO.

   ```powershell
   git clone --branch OTA_update --single-branch https://github.com/nhanksd85/YoloUNO_PlatformIO.git ../yolouno-ota-reference
   pio run -d ../yolouno-ota-reference
   ```

3. Khi mẫu build được, xem `platformio.ini` và `boards/yolo_uno.json`. Trong `firmware/room-node/`, dùng cấu hình board đó để dựng project tối thiểu. Giữ cấu hình USB CDC và tốc độ monitor 115200. Viết `src/main.cpp` tối thiểu để khởi tạo Serial và in dấu hiệu chương trình đang chạy. Giữ thông tin mạng và token trong `secrets.h` khi bước sau cần dùng.
4. Chạy `pio run -d firmware/room-node` từ repo. Khi có mạch, dùng `pio device list` để tìm cổng COM rồi nạp và mở monitor. Thay `COM5` bằng cổng thật.

   ```powershell
   pio run -d firmware/room-node -t upload --upload-port COM5
   pio device monitor --port COM5 --baud 115200
   ```

**Tự kiểm tra:** `[SUCCESS]` cho biết máy tính tạo được firmware. Log Serial sau khi nạp cho biết mạch đã chạy chương trình. Nếu build lỗi, giữ dòng lỗi đầu tiên và vài dòng ngay trước nó. Commit H1 sau khi project riêng build được, ghi rõ trạng thái nạp mạch trong ghi chú bàn giao.

### H2. Kiểm tra từng chân và module

Viết các chương trình nhỏ trong `firmware/lab-tests/` để thử riêng I2C, GPIO và IR. Khởi đầu với bus I2C trên SDA/SCL 11/12. Nối DHT20/LCD theo [hardware.md §3](hardware.md), chạy scanner và kiểm tra địa chỉ `0x38`/`0x21`. Dò từng cổng theo sơ đồ rồi cập nhật `pins.h` bằng kết quả thật. Dùng IR dump in mã từng nút dự định dùng cho xác nhận thuốc và SOS. Ghi lại module đã thử, cách chạy và đầu ra để lần sau nhóm tái hiện được.

**Tự kiểm tra:** bạn xác định được đường dây hay địa chỉ nào có vấn đề trước khi đưa Wi-Fi, MQTT hoặc logic ứng dụng vào cùng chương trình.

### H3. Đưa số đo đầu tiên lên CoreIOT

Đọc DHT20 và in nhiệt độ/độ ẩm qua Serial. Khi giá trị hợp lý, thêm Wi-Fi và ThingsBoard SDK dựa trên cấu trúc mẫu. Nhờ Khánh cấp riêng token `ss-room-node`, đặt trong `secrets.h` và tắt room simulator nếu dùng chung token. Gửi `temperature` và `humidity`, kiểm tra **Latest telemetry** rồi mới thêm `light` theo thang 0–100 và chu kỳ trong contract.

**Tự kiểm tra:** so một mẫu ở Serial với dashboard. Có số đo ở Serial mà CoreIOT chưa nhận thì kiểm tra lần lượt Wi-Fi, kết nối MQTT, token và tên key.

### H4. Gửi trạng thái và sự kiện

In giá trị PIR và khoảng cách ra Serial để thử bằng tay. Nhận ngưỡng `bathroom_presence_cm`, dùng thử các trường hợp gần/xa và gửi `bathroom_occupied` khi trạng thái đổi. Gửi trạng thái ban đầu theo contract. Dùng mã IR đã đo để gửi `pill_taken` và `sos`, xác minh từng sự kiện trên CoreIOT. Thử từng nhánh để biết nguồn gây lỗi nếu kết quả sai.

**Tự kiểm tra:** giải thích được tại sao mạch gửi trạng thái hiện diện khi đổi còn gateway theo dõi thời gian và quyết định khi nào cần cảnh báo.

### H5. Nhận lệnh từ CoreIOT và phản hồi

Thử riêng quạt PWM, LCD, NeoPixel và servo. Sau đó nối chúng vào handler cho `setBedsideFan`, `showMessage`, `setStatus` và `dispensePill`. Thêm `setClock` để hiển thị giờ do gateway gửi. Gửi từng RPC từ dashboard và kiểm tra cả thao tác trên mạch lẫn response. Thử `setBedsideFan` với số trần và dạng object, rồi thử lệnh lạ hoặc sai tham số.

**Tự kiểm tra:** bạn chỉ được đường đi dashboard → handler → thiết bị → response, và biết chỗ kiểm tra nếu mạch đã chạy nhưng dashboard báo timeout.

### H6. Cập nhật OTA và bàn giao

Build môi trường `yolo_uno` cho bản `1.0` và `yolo_uno_ota_1_1` cho bản `1.1`. Cả hai dùng `default_8MB.csv` với hai vùng app. Nạp bản `1.0` qua USB và gán file `firmware.bin` của bản `1.1` trong CoreIOT. Quay từ lúc dashboard hiển thị `1.0` đến khi mạch báo `1.1` và gửi lại telemetry. Xem [lệnh build và checklist OTA](lab/bringup-checklist.md#h6--cập-nhật-ota-10--11).

**Tự kiểm tra:** bạn giải thích được bản đầu vào mạch bằng cách nào, bản sau được cập nhật bằng cách nào và bằng chứng nào xác nhận cập nhật đã chạy. Gửi Như Ý mã commit, cách build, thiết lập đã xác minh và kết quả thử theo [PLAN.md §6](PLAN.md).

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
- Room-node, OTA: **Huy**. Actuator-node, bridge-node, tổng hợp video: **Như Ý**.
- Báo cáo và bằng chứng: **Huy và Như Ý** theo [PLAN.md §9](PLAN.md).
