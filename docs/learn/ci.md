# CI: GitHub Actions (K11)

> Ai đọc: cả nhóm. **Huy đọc mục 4** trước khi thêm firmware.

## 1. Mục đích
Mỗi lần ai đó `git push` lên `main` (hoặc mở pull request), máy chủ của GitHub tự tải code về và kiểm tra: test có qua không, firmware có build được không, có lỡ commit token hay mật khẩu không. Kết quả hiện thành **badge** trên README: xanh là ổn, đỏ là hỏng.

Ví dụ đời thường: giống bếp trưởng nếm món trước khi bưng ra. Món hỏng bị phát hiện ngay ở bếp, không phải lúc khách (thầy) đã ăn.

## 2. Keyword
- **CI** (Continuous Integration, tích hợp liên tục): tự động build và test mỗi khi code thay đổi.
- **Workflow / job / step**: một workflow (file `.github/workflows/ci.yml`) gồm nhiều job chạy song song. Mỗi job là một máy ảo Ubuntu mới tinh, chạy lần lượt từng step.
- **Runner**: máy ảo chạy job, miễn phí cho repo public.
- **Matrix**: chạy cùng một job với nhiều giá trị. Ở đây là 3 firmware `room-node`, `actuator-node`, `bridge-node`.
- **Artifact**: file do CI tạo ra rồi lưu lại để tải về (báo cáo test, hình kết quả AI).
- **Secret scanning** (quét bí mật): công cụ **gitleaks** tìm chuỗi giống token hay API key trong **toàn bộ lịch sử** git. Xóa token ở commit sau vẫn bị coi là lộ, vì lịch sử còn giữ nó.
- **Dependabot**: GitHub tự mở pull request khi thư viện có bản mới hoặc bản vá bảo mật.
- **Least privilege** (quyền tối thiểu): `permissions: contents: read`, CI chỉ được đọc code.

## 3. Ba job
| Job | Làm gì | Hỏng khi |
|---|---|---|
| **Gateway + AI (pytest)** | Cài `gateway/requirements.txt`, chạy toàn bộ test (scheduler, web UI, AI, bot), chạy lại `ai/synth.py` và `ai/train_eval.py` | Một test fail, hoặc pipeline AI lỗi |
| **Firmware build** (×3) | Có `firmware/<node>/platformio.ini` thì `pio run`; có `[env:native]` thì `pio test -e native` | Firmware không compile |
| **Secret scan (gitleaks)** | Quét toàn bộ lịch sử commit | Có chuỗi giống token |

CI **không cần `.env`, không gọi CoreIOT, không gọi Gemini**. Mọi test dùng đối tượng giả (fake), nên chạy được ở bất kỳ đâu.

## 4. Huy: khi thêm firmware
- Tạo `firmware/<node>/platformio.ini` thì CI **tự build**, không cần sửa `ci.yml`.
- CI chép `include/secrets.example.h` thành `secrets.h` trước khi build. Vì vậy **mọi `#define` trong `secrets.h` phải có trong `secrets.example.h`** (giá trị giả), nếu không CI báo lỗi thiếu macro.
- Logic thuần (bộ lọc, máy trạng thái, đóng/mở gói ESP-NOW) nên có `[env:native]` và test trong `test/`, để CI chạy `pio test -e native`.

## 5. Xem kết quả
- Tab **Actions** trên GitHub, chọn lần chạy mới nhất để xem log từng step.
- Badge trên README, ảnh chụp dùng cho báo cáo.
- Muốn chạy lại không cần push: tab Actions, chọn CI, bấm **Run workflow**.

## 6. Câu hỏi vấn đáp tự kiểm tra
1. CI khác chạy `pytest` trên máy mình ở điểm nào? (Gợi ý: máy sạch, không có `.env`, không có thư viện cài tay.)
2. Vì sao CI không gọi CoreIOT hay Gemini thật?
3. Vì sao gitleaks phải quét cả lịch sử, không chỉ code hiện tại?
4. `permissions: contents: read` bảo vệ được gì?
