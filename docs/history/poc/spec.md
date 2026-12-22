# Đặc tả POC voice Hybrid

> **Tài liệu lịch sử:** runtime POC/Hybrid đã xóa ngày 2026-11-19 theo yêu cầu người dùng. Các lệnh/code path bên dưới là lịch sử, không còn chạy trên cây hiện tại. Luồng hiện hành dùng Google STT/TTS + LLM; kết quả eval cũ không thay thế nghiệm thu luồng mới.

Trạng thái: **kiến trúc đã được người dùng chốt ngày 2026-11-17**, sau test thủ công trên UI. Người dùng đánh giá STT đủ tốt cho kỳ vọng POC. Xem [PRD](../../product/GSM08_PRD.html), [plan](plan.md), [runbook](../../google-llm-v1/runbook.md), [checklist](../../../eval/results/poc/poc-checklist.md).

## POC hiện tại là gì?

POC là bản thử nghiệm **nhận diện và hiểu một yêu cầu dịch vụ gọi xe bằng tiếng Việt**, trước khi xây quy trình đặt xe hoàn chỉnh. Nó kiểm chứng hai phần nối tiếp: STT chuyển lời nói thành transcript; NLU xác định ý định và lấy thông tin có trong transcript. “Hybrid” ở đây là **rules/NLU kết hợp LLM fallback**, không phải phối hợp hai STT model hoặc tự chuyển giữa local và cloud.

Ví dụ, khách nói “Tôi muốn đi từ Nha Trang đến Đà Lạt”, demo cần trả transcript, intent `booking`, điểm đón “Nha Trang”, điểm đến “Đà Lạt” và cờ thiếu loại xe. Kết quả này mới là hiểu yêu cầu; chưa xác minh địa chỉ hoặc tạo đơn đặt xe. Câu không bắt buộc mở đầu bằng “Đặt xe”; nhánh luật chỉ bao phủ cấu trúc hẹp, câu chưa hiểu được chuyển sang Groq theo điều kiện router.

POC xử lý **từng lượt độc lập**. Việc giữ bản ghi gần nhất trên tab để nhận diện lại không phải bộ nhớ hội thoại; nói riêng “Bảy chỗ” ở lượt sau không có nghĩa POC đã biết ghép với hai địa điểm của lượt trước. Cờ `clarify` thông báo còn thiếu/chưa rõ, chưa phải Dialogue Manager hỏi đáp và cập nhật cùng session.

## Mục tiêu kiểm chứng

Hoàn thiện nhanh POC nhận audio tiếng Việt, xác định intent và thông tin chuyến đi, ưu tiên chất lượng thực dụng, latency và ngân sách free tier/trial. Kiến trúc chính là provider; CPU-local không còn là gate của nhánh này. Các POC-01–11 và yêu cầu sản phẩm giữ nguyên; bằng chứng local cũ lưu archive ignored, không bị sửa số đo.

Ba câu hỏi kỹ thuật cần trả lời:

1. Audio thử nghiệm có tạo được transcript tiếng Việt đủ dùng cho bài toán không?
2. Từ transcript, pipeline có lấy đúng intent/địa điểm/loại xe và nhận biết thông tin chưa rõ không?
3. Luồng thử nghiệm có latency, chẩn đoán lỗi và mức sử dụng provider đủ thực dụng để tiếp tục xây MVP không?

## Phạm vi chức năng POC

Bảng sau mô tả trách nhiệm của POC theo PRD, không tự đánh dấu mọi tiêu chí đã nghiệm thu. Trạng thái bằng chứng chi tiết nằm ở checklist.

| ID / ưu tiên | Nội dung trong phạm vi | Sản phẩm đầu ra / giới hạn |
|---|---|---|
| POC-01 / P0 | Thu micro Start/Stop, tiếp nhận file hoặc clip công khai đã có | Audio một lượt tối đa 30 giây/6 MiB trên demo; báo lỗi micro/upload |
| POC-02 / P0 | Decode mono 16 kHz và VAD Silero tùy chọn | Khoảng lời nói, thời lượng trước/sau lọc, VAD compute; chưa có benchmark cắt từ/endpoint cho Hybrid |
| POC-03 / P0 | Deepgram Nova-3 nhận diện tiếng Việt | Transcript và thời gian API; không coi VAD là denoiser |
| POC-04 / P0 | Phân loại `booking`, `fare_inquiry`, `trip_lookup`, `out_of_scope` | Nhận diện ý định hỏi giá/tra cứu; chưa thực sự tính giá hoặc tra chuyến |
| POC-05 / P0 | Lấy `pickup`, `destination`, `vehicle_type` | Giá trị và evidence/span trong transcript; `vehicle_type` chỉ `motorbike`, `car` hoặc null, chưa phân biệt 4/7 chỗ |
| POC-06 / P0 | Đánh dấu thiếu, mơ hồ, cần xác nhận hoặc lỗi hiểu | Cờ/lý do uncertainty và decision; không tự suy ra địa chỉ/loại xe bị thiếu |
| POC-07 / P0 | UI thử nghiệm và chẩn đoán | Transcript, intent, slots, nhánh rules/Groq, timing/lỗi; tab text thử riêng NLU |
| POC-08 / P0 | Evaluation và khả năng đối chiếu kết quả | Manifest/config/raw/hashes/provenance và export JSON; audio người dùng không tự thành dataset |
| POC-09 / P0 | Kiểm tra âm thanh có tiếng nền | Có phản hồi test thủ công; chưa đo định lượng Hybrid theo cohort yên tĩnh/nhiễu/vùng giọng |
| POC-10 / P1 | Đối chứng phương án STT | Local Whisper/PhoWhisper thuộc giai đoạn trước, giữ evidence archive; không là runtime hiện hành |
| POC-11 / P1 | Thử cơ chế nhận biết cần làm rõ | Đã có cờ/lý do clarify; chưa có hội thoại hỏi lại bằng voice hoàn chỉnh |

### Ngoài phạm vi của POC này

| Chức năng | Ranh giới với POC |
|---|---|
| Xác minh địa chỉ, bản đồ/geocoding | POC chỉ lấy chuỗi địa điểm; không chứng minh địa chỉ tồn tại hoặc thuộc khu vực phục vụ |
| Dialogue Manager nhiều lượt | POC không tích lũy slot, chọn địa điểm hoặc quản lý xác nhận chuyến qua nhiều lượt |
| Booking API/persistence/dispatch | Không lưu đơn, phát mã booking, gọi GSM hoặc điều phối tài xế |
| Tính giá và tra cứu chuyến | Chỉ nhận diện intent tương ứng; không gọi các tool nghiệp vụ |
| Response generation/TTS | Chỉ hiển thị kết quả và cờ trên UI, chưa đọc câu trả lời thành tiếng |
| Realtime/production | Chưa streaming STT, WSS/WebRTC, barge-in hoặc triển khai public |

Không training/fine-tuning, tải corpus/model mới hoặc đổi framework trong phạm vi hiện tại. [Đợt MVP booking cơ bản](../../brainstorms/specs/2026-11-20-google-llm-v1-spec.md) có spec/plan riêng, bật bằng mode riêng; code MVP mới xuất hiện trên cùng nhánh không làm các tính năng đó trở thành phạm vi POC mặc định.

## Pipeline đã chọn

```mermaid
flowchart TB
    A["Micro Start/Stop / file / audio công khai có sẵn"]
    B["Decode mono 16 kHz — VAD tùy chọn"]
    C["Deepgram Nova-3 — transcript"]
    D["Router: rules/NLU cho cấu trúc rõ"]
    E["Groq fallback tối đa một request khi cần"]
    F["Validator: schema và evidence"]
    G["UI: transcript, intent, slots, cờ chưa rõ, timing/lỗi"]
    A --> B --> C --> D
    D -->|Đã xử lý được| F
    D -->|Chưa đủ để hiểu bằng luật| E --> F
    F --> G
```

Tab **Văn bản** đi thẳng vào router/NLU, bỏ qua audio/VAD/Deepgram; vì vậy không dùng kết quả tab này để kết luận chất lượng STT.

1. Micro Start/Stop, upload hoặc public audio → decode mono 16 kHz; VAD Silero tùy chọn.
2. Deepgram Nova-3 chuyển audio thành transcript. VAD lọc khoảng lặng, không phải thuật toán khử nhiễu.
3. Fast path rules/NLU chỉ nhận cấu trúc rõ đã kiểm thử; câu thiếu thông tin thật có thể clarify mà không gọi LLM.
4. Cấu trúc khó, sửa lời, phủ định hoặc tuyến chưa phân giải → tối đa một request Groq `openai/gpt-oss-20b`.
5. Strict JSON + validator: địa điểm phải có substring evidence trong transcript NFC; vehicle chỉ chuẩn hóa từ synonym rõ. Không đoán địa chỉ hoặc tự sửa STT.
6. UI hiển thị transcript, intent, slots, cờ chưa rõ, route, timing và lỗi. Lỗi không được giữ slots từ lượt trước.

Intent: `booking|fare_inquiry|trip_lookup|out_of_scope`. Slots: `pickup`, `destination`, `vehicle_type` (`motorbike|car|null`). Decision: `answer|clarify|error`; routing nội bộ có fallback. `out_of_scope` không đồng nghĩa mọi lỗi/chưa hiểu đều chắc chắn ngoài phạm vi.

`answer` ở đây nghĩa là pipeline đã có kết quả hiểu để trả UI, không có nghĩa đã trả lời nghiệp vụ hoặc đã đặt xe. Nếu STT làm sai địa danh nhưng tạo ra một câu hợp lý, NLU có thể tiếp tục hiểu sai; validator chỉ kiểm tra evidence trong transcript, không đối chiếu trực tiếp với điều khách thực sự nói hoặc Google Maps.

## Cấu hình và hợp đồng

- Groq prompt `ride-slot-extraction-v2`, temperature 0, reasoning effort low, output cap 512 token, input tối đa 2.000 ký tự, connect/read timeout 2/3 giây.
- Output gồm intent, slots, evidence, ambiguous_slots, needs_confirmation; API trả JSON đúng schema chưa chứng minh ngữ nghĩa đúng. Vehicle evidence phải là từ gốc, không phải enum tiếng Anh nếu không có trong câu.
- Kết quả gồm source_spans, uncertainty/reasons, route/reason, fallback_status, router/LLM/validation/NLU timing và model/prompt provenance.
- Không automatic retry, đổi provider/model hoặc paid fallback khi lỗi. Không gọi NLU cho audio rỗng/STT lỗi.
- Key đọc server-side từ environment/ignored `.env`; không vào JavaScript/log/Git. Deepgram $200 trial và Groq Free plan do người dùng xác nhận, không giả số dư từ API bị chặn billing.
- Dùng chung ledger ignored: tối đa 600 reserved audio seconds Deepgram và 100 request Groq; reserve trước request, lỗi vẫn tính, không reset hoặc tự nạp tiền.

## Dữ liệu và cách đánh giá

| Nguồn | Dùng kiểm tra phần nào? | Giới hạn bằng chứng |
|---|---|---|
| [Hybrid text](../../../eval/datasets/poc/ride_booking_hybrid_text.jsonl) | Router, intent, slots và uncertainty từ text | Tự tạo theo domain; không có audio, nhãn proposed |
| [Speech-MASSIVE đã rà](../../../eval/datasets/poc/speech_massive_vi_reviewed.jsonl) | Clip công khai đã có cho thử audio/STT/intent mapping | Không phải bộ audio có đủ gold slot/endpoint của luồng đặt xe; không thay benchmark end-to-end |
| Micro/file do người dùng thử | Quan sát transcript, tốc độ phản hồi và lỗi thực tế | Không tự lưu audio/gold; test thủ công không tạo số đo WER/EOS |
| Evidence local giai đoạn trước | Đối chứng lịch sử và tái lập quyết định kiến trúc | Archive ignored; không dùng số đo local như kết quả của Deepgram Hybrid |

40 text chia 20 development/20 evaluation; mỗi split 12 booking, 3 fare, 3 lookup, 2 out of scope; có số nhà, thiếu/mơ hồ, sửa lời và đảo thứ tự. Không audio trong bộ này. Nhãn vẫn proposed; chốt kiến trúc/test thủ công không tự biến nhãn thành gold đã duyệt.

Ngưỡng tham khảo giữ nguyên: intent ≥90%, present-slot ≥85%, Address EM ≥80%, số nhà ≥90%, recall thiếu/mơ hồ ≥90%; không bịa slot trên gold null, báo địa chỉ sai không cảnh báo. Báo all-slot và mẫu số để không che lỗi bằng null. Routing tham khảo coverage ≥30%, không fast-path chấp nhận sai địa chỉ. Timing tham khảo p95 rules ≤50 ms, LLM ≤2 s; latency cuối sau lời nói mục tiêu ≤6 s cần đo trực tiếp, không cộng các p95 riêng.

## Trạng thái hiện tại và điều kiện công bố

| Mức kết luận | Có thể nói gì? |
|---|---|
| Đã có implementation/demo | Luồng một lượt audio → transcript → Hybrid NLU → UI đã chạy; có công cụ chẩn đoán và evidence text |
| Đã được chọn thủ công | Người dùng đánh giá STT tốt qua UI và chọn kiến trúc Hybrid để tiếp tục MVP |
| Đã đo diagnostic | Evaluation 20 text: intent 20/20, present-slot 35/39, address 27/27, toàn bộ slots đúng 16/20; còn 4 lỗi thiếu loại xe |
| Chưa đủ để tuyên bố | Chưa nghiệm thu định lượng đầy đủ POC theo PRD; chưa benchmark audio Hybrid có gold, WER/EOS/noise/accent; chưa production hoặc booking end-to-end |

Người dùng đã chấp nhận chất lượng STT theo test thủ công và chọn Hybrid cho POC. Kết quả text evaluation vẫn được báo diagnostic, tách khỏi xác nhận thủ công và khỏi benchmark audio. Các kiểm chứng chưa đo ghi “chưa đo”, không tự coi là thất bại. RTF ≤0,7/budget CPU-local không áp vào cloud server; nếu đo tài nguyên phải ghi rõ client/server.

UI diagnostic được mở rõ trạng thái chưa có gold nghiệm thu. Gate tự động bằng summary reviewed vẫn tồn tại cho bước nghiệm thu định lượng sau này. Không dùng tập evaluation đã xem để tune rồi tuyên bố là tập giữ riêng mới.

[Báo cáo Hybrid](../../../eval/results/poc/report.md) giữ đầy đủ số đo, latency và provenance; [checklist](../../../eval/results/poc/poc-checklist.md) là nơi đối chiếu POC-01–11. Việc làm rõ phạm vi trong tài liệu này không rerun benchmark, đổi nhãn, nới ngưỡng hoặc bổ sung kết quả mới.
