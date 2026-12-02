# AI phát hiện bất thường thói quen (K9, F11, T09)

> Ai đọc: cả nhóm, nhất là người trả lời câu hỏi T09 khi vấn đáp. Đọc kèm `ai/results/metrics.md`.

## 1. Mục đích trong một câu
Gateway **học xem một ngày bình thường của bà trông thế nào**, rồi báo khi hôm nay **khác xa bình thường**. Nó không cần ai đặt trước giờ cố định.

Ví dụ đời thường: hàng xóm để ý thấy bà thường mở cửa lúc 6 rưỡi. Hôm nay 7 giờ rồi mà cửa vẫn đóng, nên họ sang hỏi thăm. Họ không cần ai dặn "quá 8 giờ thì sang", vì họ **biết thói quen** của bà.

## 2. Khác gì luật cố định ở K7?
| | Luật cố định (K7) | AI (K9) |
|---|---|---|
| Ngưỡng | Người nhà đặt tay: `wakeup_limit = 08:00` | Học từ dữ liệu: trung bình ± độ lệch của **chính bà** |
| Bà A dậy 5h, bà B dậy 7h | Dùng chung một mốc 08:00 | Mỗi người một baseline riêng |
| Alarm | `Late wakeup` | `Routine anomaly (AI)` (kèm câu giải thích) |

Hai cái **bổ sung cho nhau**: AI báo sớm (khoảng 07:00) và cá nhân hóa; luật cố định là lưới an toàn dễ hiểu.

## 3. Keyword
- **Synthetic data** (dữ liệu tổng hợp): dữ liệu do script tạo ra theo một thói quen mẫu cộng nhiễu ngẫu nhiên, không thu từ người thật. Phải khai báo rõ trong báo cáo.
- **Baseline** (đường nền): mô tả "bình thường". Ở đây gồm *mean* (trung bình) và *std* (độ lệch chuẩn, tức mức dao động thường ngày) của giờ dậy, thời gian mỗi lần vào nhà tắm, và số lần cử động mỗi giờ.
- **z-score**: `z = (giá trị hôm nay − mean) / std`, nghĩa là hôm nay lệch khỏi bình thường **bao nhiêu lần độ dao động thường ngày**. Ví dụ bà thường dậy 06:27 ± 11 phút, hôm nay 07:10 thì z = 43/11 ≈ 3.9.
- **Threshold** (ngưỡng): z > 3 thì coi là bất thường. Đây là quy tắc "3 sigma": nếu dữ liệu phân phối chuẩn thì chỉ khoảng 0.1% ngày bình thường vượt mức này.
- **Train / test split** (chia tập học / tập kiểm tra): học trên 30 ngày đầu (giả định tháng đầu là "giai đoạn học", bình thường), chấm điểm trên 30 ngày sau. Tập test có 9 ngày bất thường đã được **gán nhãn** (label).
- **Confusion matrix** (ma trận nhầm lẫn), mỗi ngày rơi vào một ô:
  - **TP**: bất thường và AI báo đúng.
  - **FP**: báo nhầm ("sói đến" giả).
  - **FN**: bỏ sót.
  - **TN**: bình thường và AI im.
- **Precision** = TP / (TP + FP): trong những lần AI báo, bao nhiêu lần đúng.
- **Recall** = TP / (TP + FN): trong những ngày thật sự có chuyện, AI bắt được bao nhiêu.
- **F1**: trung bình điều hòa của precision và recall.

## 4. Ba phép kiểm tra
| Loại | Đo gì | Bất thường khi |
|---|---|---|
| `late_wakeup` | phút của lần cử động đầu tiên sau 04:00; nếu chưa dậy thì lấy "bây giờ" | z > 3 (chỉ tính muộn, dậy sớm không sao) |
| `long_bathroom` | lần vào nhà tắm lâu nhất hôm nay, **kể cả lần đang diễn ra** | z > 3 |
| `low_activity` | tổng số lần cử động trong **3 giờ liền** (08:00–21:00) so với tổng kỳ vọng của 3 giờ đó | ít hơn kỳ vọng quá 3 std |

`anomaly_score` là z lớn nhất trong ba cái; `anomaly_type` là loại có z lớn nhất nếu z > 3, ngược lại là `none`.

Vì sao `low_activity` xét 3 giờ chứ không phải 1 giờ? Một giờ yên tĩnh là bình thường (bà ngủ trưa). Ba giờ liền gần như không đi lại mới đáng lo.

## 5. Kết quả (synthetic, seed 261)
- Baseline: dậy 06:27 ± 11 phút; mỗi lần vào nhà tắm 6.9 ± 4.5 phút.
- Test 30 ngày: **TP 8, FP 2, FN 1, TN 19**, tức **Precision 0.80, Recall 0.89, F1 0.84**.
- Đổi ngưỡng thì sao: z > 2.5 cho Recall 1.00 nhưng Precision 0.75; z > 4 cho Precision 1.00 nhưng Recall 0.56. Chọn **3** vì cân bằng. Với người già thì **bỏ sót nguy hiểm hơn báo nhầm**, nên có thể hạ xuống 2.5.
- 2 lần báo nhầm đều là `long_bathroom` vào ngày tắm hơi lâu. Lý do: một phân phối chuẩn duy nhất đang trộn "đi vệ sinh 5 phút" với "tắm 15 phút". Hướng cải tiến: tách 2 loại, hoặc học theo giờ trong ngày.
- 1 lần bỏ sót: ngày "hơi mệt buổi sáng" (cử động còn 60%), z = 2.6. Ca này được cố ý làm khó.
- Hình cho báo cáo: `ai/results/scores_per_day.png`, `ai/results/confusion_matrix.png`.

## 6. Chạy ở gateway thế nào
1. `scheduler_service.check_routine()` chạy mỗi 10 giây thật. Nó lấy nhật ký hôm nay của scheduler (giờ dậy, các lần vào nhà tắm, cử động mỗi giờ) rồi gọi `Baseline.detect`.
2. Gửi `anomaly_score` lên `ss-gateway`. **Chỉ khi kết luận đổi** mới gửi thêm `anomaly_type` và `anomaly_info`, để rule chain không tạo alarm mỗi 10 giây.
3. Rule chain `SilverSense Gateway`: `anomaly_type ≠ none` thì tạo alarm **Routine anomaly (AI)** và gửi Telegram; về `none` thì clear alarm và gửi Telegram "đã hết".
4. Web UI (K8), thẻ "Hôm nay", có dòng **AI thói quen**.

Hai chỗ "công bằng" để không báo oan:
- **`since`**: gateway bắt đầu theo dõi lúc 14:00 thì không trách bà "chưa dậy". Mỗi ngày ghi lại phút gateway bắt đầu nhìn.
- **`low_activity` chỉ xét khi chạy ×1**. Ở ×120 một giờ ảo chỉ dài 30 giây thật, nên số lần PIR không so được với baseline. Demo `low_activity` dùng chính số liệu test (hình), demo trực tiếp thì dùng `late_wakeup` và `long_bathroom`.

## 7. Cách chạy
```powershell
pip install -r gateway/requirements.txt
python ai/synth.py          # -> ai/data/synthetic_days.json (60 ngày, seed cố định)
python ai/train_eval.py     # -> gateway/model/baseline.json + ai/results/
python -m pytest gateway -q # 29 test, có test_anomaly.py
```
Khởi động lại `gateway/main.py`; log có dòng `AI: none ...` hoặc `AI: late_wakeup ...`.

**Demo "bà không dậy":** trên web UI bấm ×120, nhảy 05:55, **không** gõ `motion` ở room sim. Khoảng 30 giây thật sau, giờ ảo khoảng 07:00, sẽ thấy AI báo `late_wakeup`: dòng AI đỏ, alarm Routine anomaly (AI), Telegram. Lúc 08:00 ảo, luật cố định Late wakeup mới kêu, cho thấy **AI báo sớm hơn luật cố định**. Gõ `motion` thì bà đã dậy, nhưng ngày đó vẫn muộn nên alarm còn tới khi sang ngày mới.

## 8. Câu hỏi vấn đáp tự kiểm tra
1. z-score là gì? Tính tay: bà thường dậy 06:27 ± 11 phút, hôm nay 07:05 thì z bằng bao nhiêu, có báo không?
2. Precision và recall khác nhau thế nào? Với hệ thống chăm sóc người già, cậu ưu tiên cái nào, và sẽ chỉnh ngưỡng ra sao?
3. Vì sao dùng synthetic data? Hạn chế của nó là gì, và sẽ kiểm chứng với dữ liệu thật thế nào?
4. Vì sao chọn z-score mà không chọn Isolation Forest hay neural network?
5. Vì sao gateway chỉ gửi `anomaly_type` khi nó đổi?
