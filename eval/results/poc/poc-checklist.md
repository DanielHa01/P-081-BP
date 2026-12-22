# Checklist POC Hybrid hiện hành

## Tóm tắt

**Người dùng đã chốt Hybrid và đánh giá STT đáp ứng kỳ vọng POC qua test UI ngày 2026-11-17.** Demo hoạt động; text evaluation đạt các ngưỡng NLU đề xuất. “Chưa đo” bên dưới không có nghĩa test đã thất bại. Chấp nhận thủ công không tự đổi nhãn proposed thành reviewed hoặc tạo số đo audio.

## Mục tiêu

Theo [PRD](../../../docs/product/GSM08_PRD.html) và [spec Hybrid](../../../docs/history/poc/spec.md), giữ POC-01–11 nhưng đánh giá theo kiến trúc provider đã chọn. Không dùng gate CPU-local cũ để phủ nhận chất lượng demo mới; các spec/raw cũ lưu archive ignored.

## Thiết lập

Deepgram STT → conservative rules/NLU → Groq fallback → validator. Bằng chứng chính là [báo cáo](report.md), [evaluation summary](hybrid_groq_v2_evaluation_summary.json), raw/hash/provenance và xác nhận test thủ công của người dùng. Không chạy benchmark mới khi cập nhật tài liệu.

## Kết quả

| ID | Ưu tiên | Trạng thái hiện tại | Giới hạn/việc tiếp theo |
|---|---|---|---|
| POC-01 — Thu micro | P0 | Đã có UI Start/Stop/file và xử lý lỗi; người dùng đã test | Không tự giữ audio làm benchmark |
| POC-02 — VAD | P0 | Có VAD tùy chọn, tests logic; chưa đo chất lượng định lượng trên audio Hybrid | Nhãn cắt từ/endpoint nếu cần kiểm chứng; VAD không khử nhiễu |
| POC-03 — STT tiếng Việt | P0 | **Được người dùng chấp nhận thủ công cho POC** | WER/EOS/tài nguyên toàn luồng mới chưa đo; không bịa số đo |
| POC-04 — Intent | P0 | Đạt quan sát trên text evaluation: 20/20 = 100% ≥90%, đủ bốn intent | Nhãn proposed; chưa chấm cả bốn intent trên audio Hybrid có gold |
| POC-05 — Slots | P0 | Present 35/39 = 89,74% ≥85%; address 27/27 ≥80%; số nhà 8/8 ≥90%; không bịa slot trên gold null | Còn 4 vehicle omissions; all-slot chỉ 16/20; chưa geocoding/audio gold |
| POC-06 — Chưa rõ | P0 | Recall thiếu/mơ hồ 6/6 ≥90%; false flags 0, địa chỉ sai không cảnh báo 0 trong text eval | Không bảo đảm rủi ro bằng 0 ngoài tập nhỏ; nhãn chưa duyệt |
| POC-07 — UI/debug | P0 | Đã có transcript/intent/slots/route/timing/lỗi và export JSON; Hybrid UI được test thật | Chỉ demo POC, không đặt xe thật |
| POC-08 — Tái lập | P0 | Có manifest/config/raw/source hashes, snapshot và path mapping; metrics giữ nguyên | Code hiện hành đã cleanup; muốn kiểm chứng phiên bản lúc đo dùng snapshot/provenance |
| POC-09 — Điều kiện âm thanh | P0 | Người dùng đã thử tiếng nền và đánh giá tốt; không có bộ đo định lượng Hybrid mới | Chưa đo theo cohort nhiễu/vùng giọng; báo chưa đo, không tự kết luận fail |
| POC-10 — Model đối chứng | P1 | Đã làm ở giai đoạn cũ, archive; không còn ưu tiên của kiến trúc hiện hành | Không chạy local thêm để đóng mục này |
| POC-11 — Hỏi làm rõ | P1 | Có cờ/lý do clarify | Chưa hội thoại hỏi đáp đầy đủ; không chặn POC hiện tại |

| Chỉ số bổ sung | Kết quả | Diễn giải |
|---|---:|---|
| Routing | 6 rules / 14 Groq, không cache | Coverage fast path 30%, exact 6/6, fast-address false accept 0 |
| NLU Groq p50 / p95 | 0,89 / 1,90 s | Đạt mục tiêu tham khảo p95 ≤2 s trong lượt nhỏ; chưa phải EOS-to-final |
| Toàn audio end-to-end ≤6 s | Chưa đo trực tiếp có nhãn speech-end | Không cộng các p95 riêng; test UI tốt là bằng chứng thủ công |
| RTF ≤0,7 và RAM CPU-local | Không áp dụng làm gate cho cloud STT | Nếu đo client thì ghi đúng phạm vi, không giả tài nguyên server |

## Phân tích

Pipeline mới giải quyết điểm yếu hiểu tuyến/câu tự nhiên của bản rules cũ trên các mẫu đã thử. Tất cả lỗi slot evaluation hiện quan sát là thiếu loại xe; các ngưỡng text tổng hợp không che tỷ lệ all-slot 80%. Không đổi prompt từ evaluation rồi tiếp tục gọi tập đó là giữ riêng chưa xem.

## Giới hạn

Quyết định chọn kiến trúc và xác nhận thủ công không tương đương nghiệm thu production hoặc benchmark chuẩn chung. Bộ 40 text không phải 40 audio; nhãn chưa duyệt. Cần phân biệt bằng chứng hiện có với kiểm chứng thêm khi muốn mở rộng mức bảo đảm.

## Kết luận

**Đủ để tiếp tục demo và phát triển POC theo kiến trúc Hybrid mà người dùng đã chọn.** Không còn giữ trạng thái “STT chưa đạt” chỉ vì thiếu phép đo của kiến trúc local cũ. Các mục chưa đo/nhãn chưa duyệt giữ rõ; bước thực dụng tiếp theo là xử lý vehicle omission và thu bằng chứng audio có mục đích khi cần.

## Phụ lục

[Runbook/test thủ công](../../../docs/google-llm-v1/runbook.md), [bảng nhãn](../../../docs/history/poc/label-review.md), [provenance](provenance.json). Archive local nằm trong `.archive/voice-poc-legacy/`, ignore; không phụ thuộc archive để chạy Hybrid.
