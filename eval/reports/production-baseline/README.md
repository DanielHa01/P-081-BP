# GSM-08 Production Baseline

Baseline lịch sử của GSM-08. Bài đo này giữ cấu hình được ghi trong báo cáo, tách khỏi Native LiveKit, ChunkFormer và VieNeu-TTS hiện chạy trên production.

- [Báo cáo HTML tiếng Việt](GSM08-PRODUCTION-BASELINE.vi.html)
- [Danh mục chỉ số](baseline-metrics.json) và [bảng nguồn theo chỉ số](METRIC-SOURCES.csv)
- [Biểu đồ SVG, PDF và PNG](figures/)

Mở tệp HTML trong trình duyệt để xem báo cáo và phụ lục. Các biểu đồ SVG mới đã được nhúng trong HTML.

Báo cáo giữ riêng kết quả đánh giá thành phần, hội thoại văn bản và thử tải giọng nói. Trong phụ lục, `repo:` chỉ đường dẫn từ gốc repo và `archive:` chỉ bằng chứng trong kho nội bộ. [Báo cáo hiệu năng và chi phí](../performance-cost-baseline/README.md)

## Bằng chứng bổ sung cho baseline `8a5658a`

- **Voice Interaction Evaluation** ghi kết quả 30 lượt QA WebSocket cô lập. Endpointing có hai ranh giới đo riêng là trục mẫu PCM và đồng hồ replay. Phép thử chen lời giữ cấu hình production tắt tự ngắt và xác nhận khung audio ở client. [Tổng hợp](evidence/voice-interaction-summary.json) · [30 lượt](evidence/voice-interaction-turns.csv)
- **Speech Synthesis Evaluation** dùng Google `vi-VN-Chirp3-HD-Aoede` unary. TTFA tính đến khi adapter trả WAV dùng được. RTF chia thời gian adapter trong usage ledger cho thời lượng WAV cùng lượt. Tỷ lệ thành công dùng tất cả yêu cầu tổng hợp từ host. Tập replay một phiên và tập năm phiên được báo riêng. Tập một phiên ban đầu giữ trong bảng bằng chứng để đối chiếu. [Tổng hợp và hash nguồn](evidence/speech-synthesis-summary.json) · [Trace và usage theo mẫu](evidence/speech-synthesis-samples.csv)
- **Reliability Evaluation** giữ mẫu số riêng cho yêu cầu provider, hội thoại văn bản và lượt voice QA. Kết quả VietMap và Agent Error dùng lại hai mục hiện có của bộ 100 hội thoại. STT, LLM, TTS và timeout lấy từ replay một phiên và phép thử năm phiên. [Số đếm, phân loại lỗi và hash nguồn](evidence/reliability-summary.json)
- **Guardrails & Safety Evaluation** tập hợp bốn chỉ số Phase 4B đã có, với mẫu số và giới hạn riêng cho từng phép đối chiếu. Audit hồi quy khác phiên bản được giữ làm tham chiếu lịch sử. [Kết quả và phạm vi](evidence/guardrails-safety.md)

HTML tích hợp cả bốn phần trong Core KPI, kết quả chi tiết và phụ lục. Các nhóm chỉ số tương ứng nằm ở `supplemental_sections` trong danh mục JSON.
