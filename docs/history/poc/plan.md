# Kế hoạch hiện hành — POC voice Hybrid

> **Tài liệu lịch sử:** runtime POC/Hybrid đã xóa ngày 2026-11-19 theo yêu cầu người dùng. Các lệnh/code path bên dưới là lịch sử, không còn chạy trên cây hiện tại. Luồng hiện hành dùng Google STT/TTS + LLM; kết quả eval cũ không thay thế nghiệm thu luồng mới.

Kiến trúc đã chốt bởi người dùng ngày 2026-11-17: Deepgram → rules/NLU → Groq fallback → validator. [Spec](spec.md), [runbook](../../google-llm-v1/runbook.md), [kết quả](../../../eval/results/poc/report.md), [checklist](../../../eval/results/poc/poc-checklist.md).

## Mục tiêu và phạm vi kế hoạch

Kế hoạch này quản lý **POC nhận diện/hiểu một lượt yêu cầu**, không phải kế hoạch xây agent đặt xe hoàn chỉnh. Đầu ra cần kiểm chứng là transcript, intent, `pickup`/`destination`/`vehicle_type`, cờ thiếu/mơ hồ và timing/lỗi trên UI. “Hybrid” là rules/NLU trước, Groq cho câu khó, rồi validator; STT hiện hành là Deepgram.

Phạm vi POC-01–11 và các giới hạn được mô tả trong spec. Kế hoạch giữ lại các phần đã triển khai để người đọc biết POC hiện có gì, đồng thời tách công việc bổ sung bằng chứng khỏi phát triển MVP. Không coi tất cả checklist PRD đã đạt chỉ vì demo chạy tốt.

## Các phần POC đã triển khai

| Nhóm | Công việc / đầu ra | Đường dẫn chính | Trạng thái |
|---|---|---|---|
| Audio và VAD — POC-01/02 | Micro Start/Stop, file/clip có sẵn, decode mono 16 kHz; bật/tắt VAD để đối chiếu cùng audio | `scripts/voice_demo.py`, `scripts/voice_demo.html`, `scripts/voice_poc.py` | Đã có; chưa định lượng chất lượng VAD Hybrid |
| STT provider — POC-03 | Deepgram Nova-3, cấu hình tiếng Việt, latency API và quota trial dùng chung | `eval/voice/deepgram_stt.py` | Đã có; người dùng đánh giá tốt bằng test UI |
| NLU Hybrid — POC-04/05 | Router bảo thủ, luật cho câu rõ, tối đa một Groq fallback khi cần | `eval/voice/voice_understanding.py`, `eval/voice/llm_understanding.py` | Đã có; chỉ suy luận thông tin từ lượt hiện tại |
| Kiểm tra/chưa rõ — POC-06/11 | Validate schema/evidence, null cho trường chưa xác định, uncertainty/decision | Cùng module NLU; prompt `ride-slot-extraction-v2` | Đã có cờ clarify; chưa phải hỏi đáp voice nhiều lượt |
| Demo/chẩn đoán — POC-07 | Transcript/intent/slots, route/timing/lỗi, tab text và export JSON | UI demo và `docs/google-llm-v1/runbook.md` | Đã có diagnostic UI; không tạo booking |
| Evaluation/tái lập — POC-08 | 20 development + 20 evaluation text, report/raw/config/source hashes/provenance | `eval/voice/evaluate_voice_understanding.py`, `eval/datasets/slu/`, `eval/results/legacy-architectures/hybrid/` | Đã chạy; nhãn proposed, chưa nghiệm thu audio |
| Âm thanh/đối chứng — POC-09/10 | Test tiếng nền thủ công; bảo toàn số đo local trước khi chọn Hybrid | Checklist Hybrid và archive ignored | Có xác nhận thủ công; đối chứng local là lịch sử, không cần chạy lại |

## Trình tự sử dụng và kiểm chứng

1. **Khởi động POC:** dùng lệnh Hybrid trong runbook hoặc `start-demo.cmd`; không bật `--booking-prototype`. Giữ key server-side và ledger đã có, không gửi API khi chỉ mở trang.
2. **Kiểm tra NLU riêng:** nhập một câu ở tab Văn bản, xem intent/slots/evidence và nhánh rules/Groq. Bước này không đo STT.
3. **Kiểm tra audio:** nói qua micro, upload file hoặc chọn clip công khai đã có. Đối chiếu câu thực sự nói với transcript trước, sau đó mới xem NLU; không gộp lỗi STT và lỗi hiểu câu.
4. **Kiểm tra cờ/lỗi:** với câu thiếu/chưa rõ, quan sát null/uncertainty; với lỗi provider/validation, không có slot bịa hoặc kết quả cũ. Một câu trả lời ngắn ở lượt sau không được xem là bằng chứng nhớ hội thoại.
5. **Đối chiếu bằng chứng:** xem report/checklist/raw hiện có; tách quan sát UI, diagnostic text và phép đo audio có gold. Chỉ chạy thêm provider khi có mục đích và quota được phép.

## Trạng thái bằng chứng và quyết định

| Hạng mục | Trạng thái |
|---|---|
| STT/UI thủ công | Người dùng đánh giá tốt, đủ kỳ vọng POC và chốt kiến trúc |
| Router/validator/adapter | Đã triển khai; bounded requests, lỗi an toàn, evidence/spans và route/timing |
| Development/evaluation text | Đã chạy 20+20 cùng prompt v2; evaluation chưa dùng để chỉnh prompt trước lượt đo; nhãn proposed |
| Demo Hybrid | Đã mở diagnostic theo yêu cầu; key server-side, ledger dùng chung |
| Cleanup kiến trúc cũ | Chuyển docs/results/runner local và Deepgram chưa LLM sang archive ignored; giữ shared audio/VAD/rules/scorer |
| Lịch sử tích hợp POC | Commit `ec22db6`, đã merge vào develop qua PR #5 tại `5a6e7e3`; không còn là thay đổi đang chờ commit của POC |

Evaluation text hiện có: intent 20/20, present-slot 35/39, address 27/27, toàn bộ slots 16/20; 6 rules/14 Groq. Kết quả này giải thích năng lực NLU trên tập nhỏ, không chứng minh WER hoặc chất lượng toàn luồng audio. [Report](../../../eval/results/poc/report.md) chứa mẫu số, latency và lỗi; không sao chép raw hoặc tái tạo số đo trong plan.

## Những phần không thực hiện trong plan POC

- Không geocoding/xác minh địa chỉ hoặc giới hạn địa bàn bằng bản đồ; địa điểm POC là chuỗi được trích xuất.
- Không tích lũy context qua nhiều lượt, hỏi bổ sung bằng TTS, xác nhận chuyến hoặc phân biệt số chỗ 4/7 để tạo đơn.
- Không gọi tool báo giá/tra cứu/booking/dispatch, không lưu yêu cầu hoặc hiển thị mã booking thật.
- Không streaming/WebRTC/WebSocket, production auth/HITL/RAG/cache hoặc training/fine-tuning/download mới.

Các phần cần cho vòng voice → xác nhận → lưu yêu cầu → UI/TTS thuộc [spec MVP đợt 1](../../brainstorms/specs/2026-11-20-google-llm-v1-spec.md) và [plan riêng](../../brainstorms/plans/2026-11-20-google-llm-v1-plan.md). Người dùng đang ưu tiên luồng đó; không đưa lại toàn bộ MVP vào plan POC hoặc coi MVP đã hoàn tất vì STT demo tốt.

## Việc còn lại nếu cần tăng mức bảo đảm của POC

| Việc còn thiếu / cần bổ sung | Đầu ra cần có | Điều kiện thực hiện |
|---|---|---|
| Rà nhãn text và xử lý vehicle omissions | Nhãn được người dùng duyệt; case lỗi được phân loại đúng; nếu sửa thì báo config/kết quả mới riêng | Không tự gán reviewed; không dùng evaluation đã xem như blind test mới |
| Audio sát domain có gold | Audio/transcript chuẩn, intent/slots và nhãn điều kiện thu phù hợp phạm vi kiểm tra | Chưa có đủ bộ audio này; không tự download/thu âm/gọi provider ngoài quyền đã có |
| Đo WER, VAD/endpoint và audio end-to-end | Số đo có reference, điểm kết thúc lời nói và cách tính/timing scope rõ | Không suy ra từ text, screenshot hoặc cộng p95 từng thành phần |
| Kiểm tra nhiễu/vùng giọng có hệ thống | Kết quả riêng theo điều kiện đã công bố và lỗi quan sát | Test tiếng nền thủ công hiện tại không đại diện mọi điều kiện |

Đây là danh sách khoảng trống bằng chứng, **không phải yêu cầu tự động mở một đợt benchmark mới trước MVP**. Với quyết định hiện tại của người dùng, tiếp tục giữ POC để demo và phát triển luồng booking ở plan riêng. Khi cần nghiệm thu định lượng theo PRD, quay lại checklist và bổ sung bằng chứng có mục đích.

## Tiêu chí bàn giao và cách mô tả POC

- [x] Có demo một lượt audio → STT → Hybrid NLU → UI, báo thiếu/chưa rõ và lỗi.
- [x] Có evidence text, cấu hình và provenance; ghi lỗi còn tồn tại thay vì chỉ báo intent accuracy.
- [x] Người dùng đã chọn kiến trúc và đánh giá STT tích cực qua test thủ công.
- [ ] Có đầy đủ gold/đo audio Hybrid để kết luận mọi P0 POC đã được nghiệm thu định lượng.

Cách mô tả phù hợp: “POC nhận diện và hiểu yêu cầu đã demo được; kiến trúc Hybrid được chọn để tiếp tục MVP, còn giới hạn đánh giá định lượng.” Không mô tả POC là hệ thống đã tạo đơn đặt xe hoặc benchmark đã đạt đầy đủ mọi điều kiện.

## Ràng buộc và tái lập

Không thay PRD/IDs/ngưỡng để hợp thức hóa kết quả; phân biệt quyết định kiến trúc với phép đo. Không training/download/framework mới. Giữ ledger 600 audio seconds/100 NLU requests, không retry/top-up/paid fallback. Code không phụ thuộc archive. JSONL/hashes cũ được lưu nguyên byte, source snapshot và ánh xạ trong provenance; đổi bố cục không phải rerun.

Chạy các standalone tests của Hybrid, scoped Ruff, Markdown link checks và kiểm tra secrets trước trình diff. Archive không được force-add. Không commit/push khi chưa có xác nhận của người dùng.
