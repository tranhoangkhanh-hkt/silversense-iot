# Trợ lý Telegram "How is Mom today?" (K10, N01, F13)

> Ai đọc: cả nhóm. Người trả lời N01 khi vấn đáp đọc kỹ mục 3 và 6.

## 1. Mục đích
Người nhà ở xa nhắn bot Telegram một câu tự nhiên, ví dụ "Hôm nay bà thế nào?", "Bà uống thuốc trưa chưa?", "How is Grandma today?". Bot trả lời ngắn gọn, ấm áp, **chỉ dựa trên dữ liệu hôm nay** của SilverSense.

Người hỏi có thể là con ("mẹ", "Mom") hoặc cháu ("bà", "Grandma"). Bot **gọi theo đúng cách người hỏi gọi**; nếu người hỏi không gọi gì thì mặc định là "bà" như trong toàn bộ dự án. Tên "How is Mom today?" chỉ là tên gọi tính năng trong kế hoạch ban đầu.

Bot **nhớ 3 cặp hỏi–đáp gần nhất trong 30 phút**, nên hỏi tiếp được: "Còn thuốc tối thì sao?".

Ví dụ đời thường: giống gọi cho người giúp việc hỏi thăm. Họ nhìn sổ tay (scheduler log, cảm biến, alarm) rồi kể lại bằng lời. Ở đây Gemini là "người kể lại", còn sổ tay là dữ liệu của gateway.

## 2. Luồng chạy
```
Telegram ──getUpdates (long polling)──► gateway/telegram_bot.py
                                          │ chỉ trả lời TELEGRAM_CHAT_ID
                                          ▼
           daily_summary.facts(): scheduler.status() + room.latest() + alarm đang mở (REST CoreIOT)
                                          ▼
           assistant.py: Gemini (system prompt + SỰ KIỆN HÔM NAY + câu hỏi)
                                          │ lỗi / không có key → template cố định
                                          ▼
                                 sendMessage về Telegram
```
Mỗi giờ ảo gateway cũng gửi `daily_summary` (bản template, không LLM) lên `ss-gateway` cho dashboard.

## 3. Keyword
- **LLM** (Large Language Model, mô hình ngôn ngữ lớn): mô hình AI sinh văn bản. Ở đây dùng Google Gemini qua SDK `google-genai`.
- **System prompt / system instruction** (lời dặn hệ thống): luật cho LLM, ví dụ "chỉ dùng dữ liệu được cung cấp, không chẩn đoán bệnh, có cảnh báo thì nói trước".
- **Grounding** (neo vào dữ liệu): đưa sự kiện thật vào prompt và cấm bịa, để giảm **hallucination** (LLM bịa ra điều không có).
- **Tính sẵn điều quan trọng bằng code**: dòng đầu của dữ liệu gửi LLM là `CẦN CHÚ Ý: ...` (quên thuốc, chưa dậy, nhà tắm quá lâu, AI bất thường, alarm đang mở), do `daily_summary.concerns()` tính. Lúc thử, nếu chỉ đưa danh sách thô thì LLM từng trả lời "không có cảnh báo nào" dù liều 12:00 đã quên. Bài học: **việc gì quan trọng về an toàn thì code quyết định, LLM chỉ diễn đạt.**
- **Long polling**: bot hỏi Telegram "có tin mới không?" và chờ tối đa 30 giây. Không cần IP công khai hay webhook, nên chạy được trong mạng trường.
- **Data minimisation** (tối thiểu hóa dữ liệu): LLM chỉ nhận vài dòng tóm tắt, không có tên, không có dữ liệu thô. Đây là nguyên tắc privacy-first của đề tài.
- **Fallback**: không có key, hết quota hoặc mất mạng thì bot vẫn trả lời bằng bản tóm tắt cố định.

## 4. File
| File | Vai |
|---|---|
| `gateway/daily_summary.py` | Gom "sự kiện hôm nay" thành dict, text cho prompt, và câu trả lời mẫu |
| `gateway/assistant.py` | Gọi Gemini; lỗi gì cũng quay về template. Chạy riêng để thử key |
| `gateway/telegram_bot.py` | Long polling, lọc chat lạ, `/start`, `/today`, câu hỏi tự do |
| `gateway/main.py` → `start_bot()` | Bật bot nếu `.env` có token và chat id |

## 5. Cách chạy
1. Lấy key miễn phí ở https://aistudio.google.com/apikey (đăng nhập Google, bấm "Create API key").
2. Mở `gateway/.env` và điền `LLM_API_KEY=...`. `LLM_MODEL` là danh sách model **thử lần lượt**, mặc định `gemini-3.5-flash-lite,gemini-3.5-flash,gemini-3.1-flash-lite`: model đầu bị quá tải (503) hay hết quota (429) thì bot tự dùng model sau.
3. `pip install -r gateway/requirements.txt`
4. Thử key, không cần Telegram: `python gateway/assistant.py "Hôm nay bà thế nào?" "Còn thuốc tối thì sao?"`. Kết quả mong đợi: log `answered by gemini-...` và mỗi câu một đoạn văn khác nhau do Gemini viết. Nếu thấy các gạch đầu dòng • kèm dòng "(trợ lý AI tạm không trả lời được...)" thì đó là **template dự phòng**, nghĩa là mọi model đều lỗi; đọc dòng WARNING phía trên để biết lý do.
5. Khởi động lại `python gateway/main.py`. Log có dòng `Telegram assistant listening`.
6. Nhắn bot: `/start`, `/today`, "Hôm nay mẹ thế nào?", "Did she take her noon pill?".

Lỗi hay gặp:
- `... refused: 404 NOT_FOUND` → Google đã ngừng model đó (ngày 03/12 `gemini-2.5-flash` bị ngừng với key mới). Đổi `LLM_MODEL`; xem model đang có bằng `client.models.list()`.
- `429` → hết quota miễn phí trong phút đó, đợi một chút.
- `getUpdates: Conflict` → có chương trình khác cũng đang đọc bot (2 gateway chạy cùng lúc).

## 6. Giới hạn (ghi vào báo cáo)
- Free tier của Gemini **có thể dùng dữ liệu gửi lên để cải thiện sản phẩm**. Vì vậy prompt chỉ chứa tóm tắt không tên. Bản thật nên dùng gói trả phí (không dùng dữ liệu để train) hoặc LLM chạy local.
- LLM có thể diễn đạt sai. Câu trả lời luôn dựa trên dữ liệu đưa vào, và cảnh báo khẩn vẫn đi bằng alarm, **không phụ thuộc LLM**.
- Không phải thiết bị y tế: prompt cấm chẩn đoán và khuyên dùng thuốc.

## 7. Câu hỏi vấn đáp tự kiểm tra
1. Vì sao không gửi toàn bộ telemetry thô cho LLM?
2. Làm sao để bot không bịa ("bà đã uống thuốc" khi thật ra chưa)?
3. Người lạ tìm thấy bot và nhắn hỏi thì chuyện gì xảy ra?
4. Mất Internet hoặc hết quota Gemini thì người nhà nhận được gì?
5. Long polling khác webhook thế nào, và vì sao chọn long polling?
6. Bot nhớ câu hỏi trước bằng cách nào? Vì sao chỉ gắn "sự kiện hôm nay" vào câu hỏi mới nhất?
