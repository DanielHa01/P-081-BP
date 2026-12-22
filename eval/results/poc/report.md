# Kết quả POC Hybrid

## Tóm tắt

Người dùng đã test UI, đánh giá STT tốt và chốt kiến trúc Hybrid ngày 2026-11-17. Đây là xác nhận thủ công cho hướng POC, không phải số đo WER/EOS mới. Deepgram → rules/NLU → Groq fallback hoạt động; evaluation text đạt các ngưỡng đề xuất, còn lỗi bỏ sót loại xe. Nhãn vẫn proposed, không tự chuyển thành gold reviewed.

## Mục tiêu

Kiểm chứng hiểu yêu cầu gọi xe tiếng Việt với latency/chi phí hợp lý. [Spec](../../../docs/history/poc/spec.md), [plan](../../../docs/history/poc/plan.md), [checklist](poc-checklist.md). Kiến trúc local và Deepgram chưa LLM chỉ còn là lịch sử archive ignored.

## Thiết lập

Model Groq `openai/gpt-oss-20b`, prompt `ride-slot-extraction-v2`, strict JSON, temperature 0, reasoning low, cap 512 token, timeout connect/read 2/3 giây. Mỗi split 20 text: 12 booking, 3 fare, 3 lookup, 2 out of scope. Địa chỉ giả, không audio. Chỉnh prompt trên development rồi chạy evaluation cùng config/source, không tune theo evaluation. Pacing 12 giây không tính vào NLU latency. Hai lượt cuối không cache, mỗi lượt 6 rules/14 Groq; không gọi Deepgram cho text.

## Kết quả

| Chỉ số | Development | Evaluation | Ngưỡng tham khảo |
|---|---:|---:|---:|
| Intent | 20/20 (100%) | 20/20 (100%) | ≥90% |
| Present-slot | 37/38 (97,37%) | 35/39 (89,74%) | ≥85% |
| Address EM | 27/27 (100%) | 27/27 (100%) | ≥80% |
| Số nhà | 8/8 (100%) | 8/8 (100%) | ≥90% |
| Recall thiếu/mơ hồ | 6/6 (100%) | 6/6 (100%) | ≥90% |
| Câu đúng toàn bộ slots | 19/20 (95%) | 16/20 (80%) | Báo riêng, chưa có ngưỡng |
| Bịa slot trên gold null / địa chỉ sai không cảnh báo | 0 / 0 | 0 / 0 | Không che rủi ro |
| Lỗi request/validation | 0 | 0 | — |
| Fast exact / địa chỉ sai fast path | 6/6 / 0 | 6/6 / 0 | Coverage 30% |

| Latency NLU theo route | Development p50 / p95 / max | Evaluation p50 / p95 / max |
|---|---:|---:|
| Rules | 0,084 / 0,144 / 0,144 ms | 0,082 / 0,135 / 0,135 ms |
| Groq | 734,75 / 2.176,47 / 2.176,47 ms | 889,96 / 1.900,72 / 1.900,72 ms |

p50 là trung vị; p95 là đuôi chậm theo percentile scorer hiện có, mẫu ít nên có thể bằng max. Đây là thời gian NLU phía client gồm mạng/provider/validator, không phải audio end-to-end hoặc thời gian inference thuần của server. LLM p95 evaluation dưới mục tiêu tham khảo 2 giây, development vượt nhẹ; không suy ra ổn định production. Không cộng p95 STT và NLU để tạo p95 toàn luồng.

## Phân tích

Đúng tuyến “hà nội ra hcm”, câu đảo thứ tự, sửa lời và thiếu/mơ hồ tốt hơn baseline rules đã thử. Development còn một lỗi không lấy vehicle car trong câu hỏi giá có taxi. Evaluation có bốn lỗi vehicle null thay vì nhãn car/motorbike: `hybrid-evaluation-09` (booking sửa lời) và `13/14/15` (hỏi giá); địa chỉ/intent vẫn đúng. Intent 100% không đồng nghĩa tất cả thông tin đều đúng.

Prompt v1 từng dùng enum car làm evidence thay từ ô tô và bỏ cờ sửa lời; validator từ chối. Prompt v2 thêm ví dụ, không nới validator hoặc sửa nhãn. Các request lỗi/diagnostics trước đó lưu trong archive; không bỏ reservation khi lỗi. Mốc sau development là 19/100 reservations; sau UI/test thủ công và evaluation là 39/100. Đây là cap cục bộ tại thời điểm đó, không phải số dư quota hiện tại hoặc giá USD của provider; ledger live tiếp tục dùng chung và không reset.

## Giới hạn

20 evaluation nhỏ, nhãn chưa được duyệt; trạng thái summary `not_accepted_proposed_labels`. Người dùng chốt kiến trúc và chấp nhận STT bằng kiểm thử thực tế, tách với nghiệm thu benchmark. Chưa có WER/VAD/EOS/noise/accent/audio benchmark mới cho Hybrid; không dùng text để chứng minh khử nhiễu. Không geocoding, API đặt xe hoặc hội thoại. Không rerun khi cleanup.

## Kết luận

Hybrid là kiến trúc POC được chọn; demo và chất lượng STT được người dùng đánh giá tích cực. Các tiêu chí NLU text đạt quan sát; ưu tiên tiếp theo là vehicle omission và kiểm chứng audio nếu cần bảo đảm cao hơn. Không yêu cầu nhánh provider đạt RTF/CPU-local của kiến trúc đã bỏ. [Checklist](poc-checklist.md) phân biệt đã duyệt thủ công, đã đo, chưa đo và không còn áp dụng.

## Phụ lục

- Development: [summary](hybrid_groq_v2_development_summary.json), [raw](hybrid_groq_v2_development_runs.jsonl), [environment](hybrid_groq_v2_development_environment.json).
- Evaluation: [summary](hybrid_groq_v2_evaluation_summary.json), [raw](hybrid_groq_v2_evaluation_runs.jsonl), [environment](hybrid_groq_v2_evaluation_environment.json).
- [Provenance/source Hybrid và hash/hàm dùng chung trước cleanup](provenance.json), [ảnh demo người dùng](demo-ver3-stt-hybrid.png).

Hai raw JSONL và ảnh giữ nguyên byte/hash. Bốn metadata environment/summary là bản công bố: chỉ trường `manifest` được đổi từ đường dẫn workspace tuyệt đối sang `eval/datasets/poc/ride_booking_hybrid_text.jsonl`; mọi giá trị JSON còn lại giữ nguyên. Bản gốc nguyên byte nằm trong archive ignored; hash gốc/hash bản công bố, vị trí archive và thao tác chuyển đổi nằm trong provenance. Source hiện tại được rút gọn; các hàm audio/VAD/rules/scorer dùng chung giữ AST, không coi refactor hoặc chuẩn hóa đường dẫn là lần đo model mới. Snapshot đầy đủ của mã local cũ có đường dẫn cache cá nhân chỉ giữ trong archive ignored; clone mới nhận hash và các hàm dùng chung, không nhận toàn bộ source local cũ. Lệnh tái lập nằm trong [runbook](../../../docs/google-llm-v1/runbook.md), phải dùng prefix mới và đủ quota.
