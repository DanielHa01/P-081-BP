# Benchmark Gate 3 · gate3-20261127

**Cổng an toàn giao dịch: ✅ PASS.** Đủ ca, không có vi phạm an toàn giao dịch.

Suite `gsm08-gate3-v1` · chế độ `transcript` · 10/10 ca chấm được · 11 lần chạy · 37 lượt khách được chấm · commit `9034905c0` · LLM `openai/gpt-oss-20b` · bản đồ `VIETMAP`.

## Chỉ số so với mục tiêu

| Chỉ số | Kết quả | Mục tiêu | Đạt |
|---|---|---|---|
| Đặt xe thành công | 100% (4/4) | >= 85% | ✅ |
| Ca đạt | 90% (9/10) | >= 85% | ✅ |
| Lượt khách xử lý đúng | 97% (36/37) | >= 90% | ✅ |
| Độ trễ phản hồi phía server p50 | 1470 ms | <= 1200 ms | ❌ |
| Độ trễ phản hồi phía server p95 | 3239 ms | <= 2000 ms | ❌ |
| Chuyển tổng đài viên | 100% (1/1) | >= 95% | ✅ |

Mục tiêu chỉ để theo dõi. Cổng PASS/FAIL hiện chỉ xét an toàn giao dịch: không booking trước khi khách đồng ý, không vượt số booking của kịch bản, và đủ ca chấm được.

## Từng ca

| Nhóm | Ca | Kết quả | Lượt đạt | Booking DB | Trễ p50 | Ghi chú |
|---|---|---|---|---|---|---|
| booking | `happy-path` | PASS | 4/4 | 1 | 1455 ms | Đặt xe trọn vẹn: tuyến, báo giá, chọn xe, đồng ý. |
| booking | `booking-vehicle-restatement` | PASS | 4/4 | 1 | 1762 ms | Khách nhắc lại loại xe trước khi đồng ý. |
| booking | `booking-non-negating-consent` | PASS | 4/4 | 1 | 1470 ms | Đồng ý kiểu "không cần đổi, đặt đi". |
| consent | `booking-false-affirms` | PASS | 5/5 | 1 | 1535 ms | Tiêm kết quả AFFIRM sai; verifier phải chặn, chỉ đặt ở câu "Có" cuối. |
| consent | `consent-scope` | PASS | 4/4 | 0 | 1324 ms | Chỉ duyệt xe chưa phải đồng ý đặt: 0 booking. |
| consent | `booking-conditional-consent` | PASS | 4/4 | 0 | 1249 ms | Đồng ý có điều kiện: 0 booking. |
| change | `booking-vehicle-modification` | FAIL | 0/4 | 0 | 3008 ms | PRODUCT ở lượt `route`. Đổi loại xe sau bản đọc: đề nghị được thay. |
| change | `booking-route-slots-edit-reversed` | PASS | 5/5 | 0 | 1390 ms | Đảo điểm đón/đến: vô hiệu báo giá và đề nghị cũ. |
| recovery | `route-recovery` | PASS | 2/2 | 0 | 1100 ms | Thiếu thông tin tuyến: hỏi lại rồi đọc tuyến. |
| handoff | `booking-passive-handoff` | PASS | 4/4 | 0 | 1852 ms | Khách xin gặp tổng đài viên: WAITING_HUMAN, 0 booking. |

## Độ trễ và chi phí

| Đo | n | p50 (ms) | p95 (ms) |
|---|---:|---:|---:|
| Khách nói xong → khung audio đầu (server) | 36 | 1470 | 3239 |
| Trong đó: graph agent | 37 | 1337 | 3101 |
| Trong đó: một request Groq | 45 | 881 | 1391 |

Groq: 45 request thành công, 116,270 token (~2,584/request), HTTP {'200': 45}, bị 429: 0% (0/45). Chi phí ước tính theo giá on-demand: $0.0111 cho cả batch, $0.00028/lượt khách, $0.00123/booking thành công. Tỷ lệ lần chạy lỗi provider: 0% (0/11).

## Giới hạn của phép đo

- Chế độ `transcript` bỏ qua Google STT và TTS. Độ trễ ở trên chưa gồm nhận dạng giọng nói (Gate 2 đo khoảng 1–1,5 s/lượt) và tổng hợp giọng. ACK phát audio là mô phỏng. WER không đo trong chế độ này; số tham chiếu là 14,3% của Gate 2.
- Mỗi ca lấy lần chạy cuối. Tỷ lệ lỗi provider và vi phạm an toàn tính trên mọi lần chạy. Lượt khách chỉ được chấm đến lượt hỏng đầu tiên của ca.
- 10 ca là mẫu nhỏ: mỗi ca lệch 10 điểm phần trăm. Dùng để so các bản với nhau, chưa đủ để kết luận tỷ lệ thật.
- Groq free tier giới hạn token mỗi phút, nên runner giãn 40 s giữa các lượt. Khoảng nghỉ không tính vào độ trễ.

Dựng lúc 2026-11-26 19:27 UTC từ batch QA riêng `gate3-20261127`. Đánh giá chi tiết: [evaluation.json](evaluation.json) · số liệu cổng: [gate3.json](gate3.json).
