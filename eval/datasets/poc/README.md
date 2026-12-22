# Dữ liệu POC — kiến trúc Hybrid

Kết quả cùng tên: [eval/results/poc](../../results/poc/report.md). Thiết kế: [docs/history/poc](../../../docs/history/poc/spec.md).

| Manifest | Phạm vi |
|---|---|
| [ride_booking_hybrid_text.jsonl](ride_booking_hybrid_text.jsonl) | 40 câu tự soạn, 20 development + 20 evaluation, nhãn proposed, không audio |
| [speech_massive_vi_reviewed.jsonl](speech_massive_vi_reviewed.jsonl) | Metadata/path/hash 20 clip public người thật; không tương đương gold audio đặt xe |

Evaluation text dùng manifest text; public audio không được dùng trong lượt text đó. Không dùng các kết quả này nghiệm thu Google + LLM. Raw environment/summary giữ đường dẫn manifest cũ `eval/datasets/slu/...`; mapping mới nằm trong [provenance](../../results/poc/provenance.json), hash manifest không đổi.

POC được gom dưới tên `poc` ở cả datasets/results và `docs/history/poc/`. Chỉ giữ hai manifest cần cho bằng chứng Hybrid; các manifest thử nghiệm trước Hybrid đã archive, không nhập chung vào tập đánh giá này.
