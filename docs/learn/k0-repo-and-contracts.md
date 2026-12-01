# K0: Khung repo & Interface contracts (ghi chú bàn giao)

## Đã làm gì
- Tạo khung thư mục (xem `README.md`): mỗi node firmware một thư mục, gateway, sim, ai, coreiot, docs, report.
- `.gitignore`: chặn file bí mật (`secrets.h`, `.env`), file build, và ghi chú nội bộ.
- File mẫu bí mật: `secrets.example.h` (firmware), `.env.example` (gateway).
- `docs/contracts.md`: F-code, tên device, telemetry, attribute, RPC, serial JSON, ESP-NOW.
- `pins.h` cho room-node và actuator-node.

## Lý thuyết cần nhớ (cho vấn đáp)
- **.gitignore**: danh sách file Git bỏ qua. Token/mật khẩu không bao giờ lên GitHub; chỉ commit bản `*.example` với giá trị giả. Ai clone repo thì copy bản example rồi điền giá trị của mình.
- **Interface contract**: bản thỏa thuận tên gọi và định dạng dữ liệu giữa các phần. Nhờ có nó, 3 người code song song mà khi ghép lại vẫn khớp.
- **Telemetry**: dữ liệu đo theo thời gian (nhiệt độ, chuyển động…), CoreIOT lưu thành chuỗi thời gian để vẽ biểu đồ.
- **Attributes**: thông số ít đổi. *Client attribute* do thiết bị tự báo (vd version firmware); *shared attribute* do server đặt và đẩy xuống thiết bị (vd ngưỡng nhiệt `temp_warm`); *server attribute* chỉ server thấy.
- **RPC (Remote Procedure Call)**: server gọi một "hàm" trên thiết bị từ xa, kèm `method` + `params`; thiết bị **phải trả lời** theo đúng `id`, nếu không dashboard báo timeout.
- **Newline-delimited JSON**: mỗi gói là một dòng JSON kết thúc bằng `\n`; bên nhận đọc từng dòng là được một gói hoàn chỉnh.
- **Tại sao payload ESP-NOW chính là dòng JSON**: bridge-node chỉ chuyển tiếp nguyên văn, không cần dịch → code bridge rất ngắn; và nếu ESP-NOW hỏng thì cắm actuator thẳng USB vào laptop vẫn chạy (fallback).
- **Tại sao số chân nằm trong `pins.h`**: chưa có thiết bị để kiểm chứng; ở lab chỉ sửa một file.

## Cách dùng
1. `git pull`
2. Copy `secrets.example.h` → `secrets.h` (firmware) và `.env.example` → `.env` (gateway), điền giá trị thật.
3. Trước khi đặt tên key/lệnh mới: sửa `docs/contracts.md` trước và báo cả nhóm.
