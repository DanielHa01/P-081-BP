# Đặc tả MVP — Đợt 1: Luồng voice đặt xe cơ bản — Google + LLM v1

Trạng thái: **đã triển khai Google STT/TTS + LLM, live smoke tổng hợp đạt; người dùng xác nhận luồng seed thành công. Người dùng xác nhận các nhánh A/B/C trong seed demo; metadata thu và độ ổn định chưa được chứng minh đầy đủ**. Cập nhật 2026-11-19. [Plan đợt 1](../plans/2026-11-20-google-llm-v1-plan.md), [báo cáo kiểm tra](../../../eval/results/google-llm-v1/report.md), [PRD](../../product/GSM08_PRD.html), [POC Hybrid](../../history/poc/spec.md), [kết quả POC](../../../eval/results/poc/report.md).

## 1. Mục tiêu và phạm vi đợt đầu

Tạo được **một yêu cầu đặt xe thử nghiệm từ hội thoại voice**, trong điều kiện xác định trước:

1. Khách nói điểm đón, điểm đến, loại xe; hệ thống hỏi phần thiếu.
2. Đối chiếu địa điểm trong danh mục seed và hỏi khách xác nhận lựa chọn.
3. Đọc lại thông tin chuyến và hỏi khách có đồng ý tạo yêu cầu không.
4. Khách đồng ý → lưu yêu cầu thật vào kho dữ liệu prototype → hiển thị kết quả booking trên UI và trả mã yêu cầu bằng TTS.

Đây là phần đầu của quá trình hoàn thiện MVP, **không triển khai toàn bộ P0 hoặc tuyên bố đã hoàn thành MVP theo PRD**. Giữ nguyên IDs, priorities và acceptance criteria của PRD; các mục ngoài đợt này là hoãn, không phải bỏ khỏi sản phẩm.

Điều kiện: một người dùng, một phiên hoạt động, xử lý tuần tự trên localhost; nói tiếng Việt rõ bằng micro/browser đã chọn; địa bàn demo và danh mục 4/7 chỗ được cấu hình trước. Dùng địa điểm công khai hoặc bản ghi consented. Không kiểm thử tải, mạng gián đoạn, gửi trùng hoặc mọi điều kiện nhiễu/vùng giọng trong đợt đầu. Không kết nối điều phối/đặt xe GSM thật, không khẳng định đã có tài xế.

**Hoãn:** cache/Redis, idempotency/chống giao dịch trùng, khóa/race/đối soát tự động, auth/JWT/ticket/phân quyền, bảo mật hệ thống mở public, reconnect, streaming WebSocket/WebRTC, barge-in, RAG, operator HITL, pricing/routing/dispatch và lịch sử chuyến đầy đủ. Nếu backend có sẵn giá/quote hợp lệ có thể tái sử dụng; không xây module báo giá trong tiêu chí đợt 1, không tự bịa giá.

Bảo mật/idempotency hoãn nghĩa là prototype **không được mở public hoặc dùng giao dịch thật**. Vẫn giữ quy tắc có sẵn về key server-side, `.env`/audio/archive ignored, không lộ secrets và không tự retry/top-up/paid fallback. Không sửa/bỏ cơ chế an toàn sẵn có chỉ vì đợt này chưa triển khai cơ chế mới.

## 2. Hiện trạng và tích hợp sau này

**Thay provider hiện hành theo yêu cầu người dùng:** MVP dùng Google Cloud Speech-to-Text **V2** (`vi-VN`, `chirp_2`, `asia-southeast1`) và Google Cloud Text-to-Speech (`vi-VN-Chirp3-HD-Aoede`). ADC qua Google client libraries, không API key. Model/voice/region/timeout/cap đọc environment hoặc `.env` server; ADC credentials theo chain chuẩn của SDK. Chi tiết setup và usage: [runbook](../../google-llm-v1/runbook.md). POC Hybrid cũ đã xóa runtime theo yêu cầu cleanup; các mô tả seed + VieNeu bên dưới ghi lại cấu hình trước thay provider, không là default MVP mới.

Không sửa contract hoặc business logic: audio vẫn Start/Stop → normalizer/VAD độc lập → `AudioInput` WAV PCM16 mono 16 kHz → `SttResult`; TTS LINEAR16 trả WAV PCM16 mono 24 kHz mặc định qua `AudioReply(audio/wav)`. Google SDK inference dùng `retry=None`, không tự fallback; câu trả lời, confirmation và booking vẫn do workflow cũ kiểm soát, mọi lượt hiểu bằng LLM trực tiếp.

Usage Google có ledger riêng: reserve giây audio/ký tự trước RPC, log latency/success/error và billed duration nếu provider trả. Không ghi nội dung nói/credentials; không suy từ quota local thành credit hoặc hóa đơn. Google STT/TTS live và micro A/B/C phải kiểm tra lại, không kế thừa các số đo Deepgram/VieNeu.


**Điều chỉnh được người dùng duyệt ngày 2026-11-19:** demo đợt 1 dùng `SeededAddressResolver` và `VieneuTtsAdapter`. Danh mục sáu địa điểm công khai ở TP.HCM nằm trong `src/services/voice_booking/places.json`, có ID `seed:*`, nhãn và alias; không có tọa độ hoặc Google place ID giả. Khớp chính xác nhãn, tên hiển thị trước phần thành phố hoặc alias sau chuẩn hóa hoa/thường, dấu tiếng Việt và dấu câu. Có thể bỏ khung câu lễ phép/di chuyển đã biết và hậu tố TP.HCM rõ ràng; không fuzzy, tìm substring tùy ý, bỏ phủ định/lựa chọn hoặc bỏ thành phố khác để ép khớp. Alias “Vincom” trả hai candidate để hỏi khách chọn. Ngoài danh mục thì hướng dẫn chọn tên trong catalog trên UI, không khẳng định địa chỉ không tồn tại.

Đây là thay đổi phạm vi demo: **xác nhận địa điểm trong catalog, chưa xác minh địa chỉ tồn tại bằng Google Maps**. PRD/MVP-08 giữ nguyên; Google resolver vẫn là adapter tùy chọn cho giai đoạn sau. UI và record phải ghi `source=seed` để không nhầm dữ liệu seed với kết quả tra cứu online. `start-booking-demo.cmd` chạy booking Google + LLM ở cổng 8768; launcher `start-demo.cmd` của POC cũ đã xóa.

POC `ec22db6` đã có audio Start/Stop → Deepgram → rules/Groq fallback → validator và UI debug. Nó chưa có hội thoại nhiều lượt, tạo yêu cầu đặt xe hoặc TTS. Giữ benchmark/nhãn POC nguyên trạng; đợt này không quay lại mở rộng bộ eval POC.

Mốc đọc remote khi lập tài liệu: `develop=5a6e7e3` có POC, `main=d621f01` có frontend/contracts chưa nằm trong develop. Xem [voice contract trên main](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/d621f01/docs/contracts/voicecontract.md) và [backend placement](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/d621f01/docs/project/backend.md) để giữ khả năng tích hợp, không coi chúng là dependency phải triển khai hết ngay.

Không sửa `frontend/` hoặc tự merge main. **Đợt 1 tái sử dụng Start/Stop của demo POC**, thêm chế độ booking prototype riêng; không chờ realtime/auth/wire contract FE để làm luồng cơ bản. HTTP nội bộ của demo không được gọi là đã thực hiện API contract sản phẩm. Adapter với FE chính và streaming là đợt sau. Nếu backend nghiệp vụ đã có thì tái sử dụng qua port, không ghi đè code đồng đội.

## 3. Kiến trúc được đề xuất

Workflow có trạng thái điều khiển các bước xác định; LLM hiểu mọi lượt đang hoạt động qua đúng một request Groq `openai/gpt-oss-20b`. Không còn nhánh regex/rules phân loại câu nói trong MVP. LLM trả intent, dialogue act, cập nhật slot có evidence và candidate ID đang được đề xuất; validator kiểm tra cấu trúc/evidence/ID. LLM không tự tạo booking ID/giá hoặc quyết định đã đặt thành công. Không cần planner/critic hoặc vòng ReAct nhiều lượt để hoàn thành luồng này.

### Hợp đồng hiểu hội thoại hiện hành

Người dùng duyệt chuyển NLU MVP sang LLM ngày 2026-11-19 sau khi gặp lỗi câu tự nhiên bị rules chặn trước fallback. Runtime POC Hybrid đã xóa, giữ kết quả benchmark cũ; kết quả cũ không tự trở thành bằng chứng cho NLU mới.

| Trường / context | Ý nghĩa và ràng buộc |
|---|---|
| `intent` | `booking` hoặc `out_of_scope`; câu hỏi giá/trạng thái ngoài phạm vi đợt này không tự sinh booking. |
| `dialogue_act` | `provide`, `correct`, `select`, `confirm`, `deny`, `cancel`, `unclear`. Phân biệt từ chối địa điểm với hủy cả phiên. |
| `pickup`, `destination` | Cập nhật chỉ bằng substring có trong câu hiện tại; null giữ nguyên. LLM bỏ từ đệm/động từ, không tự đổi thành địa chỉ chưa được nói. Resolver vẫn đối chiếu catalog; không phải LLM tự xác minh Google Maps. |
| `vehicle_seats`, `vehicle_evidence` | 4/7 cùng bằng chứng trong câu; số rời chỉ hợp lệ khi đang hỏi số chỗ. |
| `selected_candidate_id`, `act_evidence` | ID thuộc candidates không partial của đúng slot đang chờ, kèm evidence lời khách. ID lạ/sai phase bị chặn. Alias nhiều chi nhánh phải hỏi chọn; không đoán. |
| Context gửi LLM | Phase, `waiting_for`, câu hỏi gần nhất, raw/candidates/confirmed của hai địa điểm, số chỗ và alias catalog seed nhỏ (không gửi nhãn đầy đủ để tránh tự mở rộng evidence). Không gửi toàn bộ log hoặc key. |

Workflow áp cập nhật trước, đọc lại và xin xác nhận mới. “Đúng rồi, nhưng đổi sang xe bốn chỗ” không được tạo yêu cầu ở lượt sửa. Chỉ `confirm` ở phase xác nhận toàn chuyến, hai địa điểm đã xác nhận và có số chỗ hợp lệ mới được lưu. “Ừ” ở bước thu thập không tạo yêu cầu; xác nhận một candidate chỉ xác nhận địa điểm đó. Session đã kết thúc hoặc transcript rỗng không gọi NLU thêm.

Trên wire JSON, ba trường cập nhật có tên `pickup_update`, `destination_update`, `vehicle_seats_update` để tránh model nhầm với snapshot context; adapter chuyển về `SlotPatch`. Không chép lại slot cũ khi khách chỉ đồng ý; nếu model làm vậy, validator chặn thay vì tự bỏ evidence.

Câu trả lời vẫn dùng template, không có LLM response-generation thứ hai. Một lượt tối đa một request, strict JSON schema, temperature 0, reasoning effort low, tối đa 768 completion tokens, timeout connect/read 2/3 giây; không retry, không provider/model fallback. Strict schema và evidence không chứng minh ngữ nghĩa luôn đúng: phải kiểm tra hội thoại tự nhiên và micro trong điều kiện demo. Mỗi lượt giờ đều tiêu Groq quota và thêm latency mạng; ưu tiên tính hoàn chỉnh luồng trước tối ưu fast path.

Session giữ trong memory cho một phiên prototype. Yêu cầu đặt xe phải được lưu bền vững: ưu tiên repository backend có sẵn; nếu chưa có, dùng SQLite local riêng cho prototype qua `BookingRepository`, không mở rộng PostgreSQL/schema/auth toàn MVP trong đợt đầu. Đây là lựa chọn tạm có ranh giới rõ, thay repository khi tích hợp sản phẩm.

### Interface và adapter provider

Các lớp xử lý phụ thuộc vào interface (Python `Protocol`), nhận implementation qua constructor. Chỉ nơi khởi tạo demo chọn adapter và đọc cấu hình/credentials. Không để SDK, response hoặc exception riêng của provider đi vào workflow hay UI. Đợt 1 triển khai một adapter thật cho mỗi dịch vụ cần dùng, không xây framework plugin hoặc fallback tự động.

| Interface | Hợp đồng chung | Adapter đợt 1 / ranh giới |
|---|---|---|
| `SttProvider` | `async transcribe(audio: AudioInput) -> SttResult` | `GoogleCloudSttAdapter` dùng STT V2 qua ADC; Deepgram runtime đã xóa. |
| `Understanding` | `async parse(text: str, session: BookingSession) -> SlotPatch` | `LlmBookingUnderstanding`: một LLM call/lượt với context, chỉ trả interpretation đã validate, không trả response SDK. |
| `AddressResolver` | `async search(query: str) -> list[AddressCandidate]` | Seed adapter trong demo hiện tại; Google adapter tùy chọn. Candidate có `source`; tọa độ nullable với seed. |
| `BookingRepository` | `async create(request: ConfirmedTrip) -> BookingRequest` | Backend có sẵn hoặc SQLite prototype; trả record đã lưu. |
| `TtsAdapter` | `async synthesize(text: str) -> AudioReply` | `GoogleCloudTtsAdapter` qua ADC, voice vi-VN cấu hình bằng environment, WAV PCM16 mono 24 kHz mặc định `audio/wav`. |

`AudioInput` chứa WAV bytes PCM16 mono 16 kHz sau bước chuẩn hóa audio chung. Adapter chịu trách nhiệm ánh xạ định dạng/cấu hình sang API provider, giữ nguyên nội dung và thời lượng audio; bước VAD vẫn độc lập, không bật thêm VAD provider ngầm. Interface này xử lý bản ghi trọn lượt Start/Stop, chưa áp đặt hợp đồng streaming tương lai.

`SttResult` gồm `transcript: str`, `language: str | None`, `audio_duration_s: float`, `latency_ms: float`, `provider: str`, `model: str`. Duration là thời lượng audio thực sự gửi STT, latency đo từ lúc gọi adapter đến khi có kết quả hoặc lỗi; thời gian VAD/toàn lượt ghi riêng. Chuỗi transcript rỗng được xử lý như chưa nghe được lời nói, không chuyển thành booking. Các điểm confidence riêng của provider chỉ là diagnostic tùy chọn, không coi là điểm đã hiệu chuẩn hoặc dùng làm điều kiện nghiệp vụ chung.

Lỗi STT được ánh xạ thành `SttError` với `code` thuộc `timeout`, `connection`, `authentication`, `quota`, `invalid_audio`, `provider_error`, kèm `outcome_unknown: bool` khi chưa xác định request đã tới provider hay chưa. UI nhận thông báo an toàn từ mã lỗi, không nhận key/raw response. Adapter không tự retry hoặc đổi provider; vẫn dùng ledger/quota hiện có của provider đang chọn.

Khi đổi STT sau này: thêm adapter và cấu hình server-side tại nơi khởi tạo, chạy contract tests và smoke A/B/C bằng audio thật. NLU/workflow/UI giữ nguyên hợp đồng; chất lượng/latency/usage cần đo lại, không kế thừa kết quả benchmark provider cũ. Thiết kế này chưa chứng minh Google Cloud STT đã tích hợp hoặc có chất lượng tương đương.

## 4. Diagram kiến trúc tối thiểu

```mermaid
flowchart TB
    Input["Micro Start/Stop — UI demo POC"] --> STT["SttProvider interface<br/>GoogleCloudSttAdapter V2"]
    STT --> NLU["LLM mọi lượt → validator"]
    NLU --> Flow["Booking workflow + session memory"]
    Flow --> Places["SeededAddressResolver: candidate trong catalog"]
    Places --> Flow
    Flow --> Store["BookingRepository: lưu yêu cầu thử nghiệm"]
    Store --> Result["UI: thông tin booking đã lưu"]
    Flow --> Reply["Câu hỏi / đọc lại / mã yêu cầu"]
    Reply --> TTS["Google Cloud TTS qua ADC"]
    TTS --> Output["Phát audio trên UI demo"]
```

```mermaid

sequenceDiagram
    participant U as Khách hàng
    participant V as Audio + STT
    participant W as Workflow + NLU
    participant G as AddressResolver seed
    participant B as BookingRepository

    U->>V: Nói và bấm Stop
    V->>W: Bản ghi lời nói và phiên hiện tại

    alt Thiếu hoặc chưa rõ thông tin
        W-->>U: Hỏi bổ sung bằng TTS
    else Đã đủ địa điểm và loại xe
        W->>G: Tìm địa điểm phù hợp
        G-->>W: Danh sách địa điểm hoặc không tìm thấy
        W-->>U: Hỏi chọn hoặc xác nhận địa điểm
    end

    W-->>U: Đọc lại thông tin chuyến và hỏi đồng ý
    U->>V: Đồng ý hoặc không đồng ý
    V->>W: Nội dung lời nói đã nhận diện

    alt Khách đồng ý tại bước xác nhận
        W->>B: Lưu yêu cầu thử nghiệm
        B-->>W: Mã yêu cầu đã lưu
        W-->>U: Thông báo đã ghi nhận, chưa xác nhận có xe
    else Khách không đồng ý
        W-->>U: Không tạo yêu cầu
        W-->>U: Hỏi phần cần sửa hoặc kết thúc
    end

```

## 5. Luồng hội thoại — bố cục tuyến tính

Diagram dưới chỉ giữ trục xử lý chính theo chiều dọc, không kéo nhiều nhánh quay ngược làm lệch các block. Hỏi lại nằm trong chính bước đang thực hiện; bảng bên dưới mô tả điều kiện lặp và dừng.

```mermaid
flowchart TB
    A["1. Nhận yêu cầu voice"]
    B["2. Thu thập thông tin<br/>Thiếu gì thì hỏi phần đó"]
    C["3. Làm rõ và xác nhận địa điểm<br/>Seed candidates + khách chọn"]
    D["4. Đọc lại chuyến<br/>Điểm đón + điểm đến + loại xe"]
    E["5. Chờ khách đồng ý"]
    F["6. Lưu yêu cầu thử nghiệm"]
    G["7. Hiển thị kết quả booking trên UI<br/>và đọc mã yêu cầu bằng TTS"]
    A --> B --> C --> D --> E --> F --> G
```

| Bước | Khi chưa đủ điều kiện | Khi đủ / kết thúc |
|---|---|---|
| Thu thập | Hỏi phần thiếu, giữ thông tin đã có | Có điểm đón/đến và loại xe thì xác minh |
| Xác minh | Hỏi thêm hoặc chọn candidate; chưa có kết quả thì chưa tiếp tục | Hai địa điểm đã được khách xác nhận |
| Chờ đồng ý | Câu trả lời mơ hồ thì hỏi lại; từ chối thì không lưu | Đồng ý rõ ở đúng bước hiện tại mới lưu |
| Lưu yêu cầu | Lỗi thì báo chưa xác định/không hoàn tất; không tự gửi lại | Có ID từ repository mới thông báo đã ghi nhận |

Các tình huống hội thoại cơ bản dưới đây là hành vi dự kiến của đợt 1, chưa phải kết quả đã kiểm chứng. Câu ví dụ dùng để minh họa, không phải khuôn mẫu bắt buộc.

| Tình huống / ngữ cảnh | Lời hệ thống hoặc câu người dùng | Cách xử lý mong đợi |
|---|---|---|
| Bắt đầu phiên, chưa có thông tin | Hệ thống: “Bạn muốn đón ở đâu và đến đâu? Bạn có thể nói tên địa điểm kèm quận hoặc thành phố.” | Hướng dẫn ngắn về thông tin cần cung cấp; chờ yêu cầu tự nhiên của khách. |
| Khách cung cấp nhiều thông tin cùng lượt | Khách: “Đón tôi ở nhà thờ Đức Bà đến chợ Bến Thành, xe bảy chỗ.” | Cập nhật đồng thời điểm đón, điểm đến và loại xe 7 chỗ; chuyển sang xác minh địa điểm, không hỏi lại thông tin đã nhận được. |
| Khách diễn đạt tự nhiên, không nói “đặt xe” | Khách: “Tôi muốn đi từ nhà thờ Đức Bà đến chợ Bến Thành.” | Hiểu yêu cầu di chuyển trong ngữ cảnh đặt xe; lấy hai địa điểm và hỏi loại xe còn thiếu. |
| Chỉ cung cấp một phần thông tin | Khách: “Cho tôi đến chợ Bến Thành.” | Ghi nhận điểm đến, hỏi điểm đón; giữ dữ liệu đã có cho các lượt tiếp theo. |
| Đang hỏi loại xe, khách trả lời ngắn | Hệ thống: “Bạn chọn xe 4 chỗ hay 7 chỗ?” Khách: “Bảy chỗ.” | Dựa vào câu hỏi đang chờ để cập nhật loại xe 7 chỗ; giữ nguyên điểm đón/đến. Phân biệt rõ 4 và 7 chỗ. |
| Trả lời số chỗ chỉ bằng số | Khi đang hỏi loại xe, khách: “Bảy” hoặc “7”. | Cập nhật 7 chỗ theo câu hỏi đang chờ; không suy luận số chỗ từ số rời rạc ở bước khác. |
| Xác nhận có từ lễ phép | Đang xác nhận một địa điểm, khách: “Dạ, đúng rồi ạ”, “Vâng ạ”. | Xác nhận candidate đang chờ, giữ nguyên địa chỉ và chuyển bước; không coi câu đáp là địa chỉ mới. Ở bước xác nhận toàn chuyến, đồng ý rõ mới lưu yêu cầu. |
| Phủ định địa điểm đang được hỏi | Hệ thống hỏi đúng điểm đón chưa; khách: “Không”. | Hỏi sửa điểm đón, giữ điểm đến/loại xe và cùng session; không hủy toàn bộ yêu cầu. “Không đặt nữa” vẫn hủy ở mọi bước; “Không” tại xác nhận toàn chuyến thì chưa tạo yêu cầu và kết thúc. |
| Khách chỉ nói loại xe chung chung | Khách: “Cho tôi xe ô tô.” | Chưa coi là đủ loại xe; hỏi lại 4 hay 7 chỗ. Enum `car` của POC không thay thế lựa chọn này. |
| Khách nói “Ừ” khi chưa đến bước xác nhận chuyến | Đang hỏi điểm đón hoặc loại xe; khách: “Ừ.” | Chưa bổ sung được thông tin đang thiếu; hỏi lại ngắn gọn, không tạo yêu cầu. |
| Khách đồng ý sau khi hệ thống đọc lại chuyến | Hai địa điểm đã được xác nhận, có loại xe; hệ thống đọc đủ điểm đón/đến/loại xe và hỏi xác nhận. Khách: “Ừ, đúng rồi.” | Chỉ ở bước này mới chuyển sang lưu yêu cầu thử nghiệm; nhận được ID từ repository rồi mới thông báo đã ghi nhận. |
| Câu trả lời xác nhận chưa rõ hoặc khách từ chối | Khách: “Để xem đã” hoặc “Không đặt nữa.” | Nếu chưa rõ thì hỏi lại, chưa lưu; nếu từ chối thì kết thúc mà không tạo yêu cầu. |

## 6. Địa điểm, tạo yêu cầu và TTS

Trong demo seed, “xác minh” ở các bước dưới chỉ là khớp catalog và khách xác nhận, không phải chứng minh tồn tại địa lý. Khởi tạo `--address-provider seed` không cần key/credit Maps và không gọi Google. UI hiển thị danh sách địa điểm/alias được hỗ trợ.

Google Places/geocoding adapter là tùy chọn sau này, trả candidate có ID/địa chỉ đủ cụ thể trong địa bàn demo. Nhiều candidate/partial match/chỉ có tên đường → hỏi lại; không có kết quả → chưa xác minh được, không khẳng định địa chỉ không tồn tại. Có tọa độ hoặc `ROOFTOP` không tự chứng minh địa chỉ tồn tại; khách vẫn phải xác nhận candidate. Không scrape Google Maps, không tự tạo tọa độ. **Chưa implement cache** trong đợt này.

Yêu cầu đã lưu tối thiểu có ID, thời gian, pickup/destination đã xác nhận, loại xe và trạng thái `RECEIVED` của prototype. SQLite insert thông thường hoặc service có sẵn là đủ cho phạm vi một phiên tuần tự; chưa có key idempotency, xử lý race hoặc dispatch worker. ID phải đến từ repository, không từ LLM. Không đọc “đã có xe” hoặc “đã đặt thành công với GSM”.

Sau khi repository xác nhận lưu thành công, UI phải hiển thị khối kết quả booking gồm **mã yêu cầu, thời gian tạo, điểm đón, điểm đến, loại xe 4/7 chỗ và trạng thái “Đã ghi nhận yêu cầu thử nghiệm” (`RECEIVED`)**. Nội dung lấy từ record đã lưu. Hiển thị ngay khi có record, không chờ TTS hoàn tất; nếu TTS lỗi thì vẫn giữ kết quả booking và báo lỗi audio riêng. Trước khi lưu thành công chỉ hiển thị thông tin chờ xác nhận hoặc trạng thái lỗi. Khách từ chối thì hiển thị “Chưa tạo yêu cầu”, không có mã booking mới.

Trong lúc thu thập, UI hiển thị riêng điểm đón/đến và số chỗ mà hệ thống đang hiểu, bên cạnh transcript; ghi rõ đây chưa phải booking đã xác nhận. Cách này giúp phân biệt STT sai với slot chưa khớp catalog, không hiển thị nhầm thành công.

Lịch sử TTS trước Google (code/setup đã archive, không cần để chạy): VieNeu-TTS v3 Turbo, `vieneu==3.8.4`, backend ONNX, device CPU, FP32 và 4 threads. Runtime cài riêng trong `.venv/vieneu`; worker đọc JSON-lines, trả WAV PCM16 mono 48 kHz qua `TtsAdapter`, không thay hợp đồng UI/workflow. Chỉ dùng giọng preset có sẵn; không clone giọng, train/fine-tune, GPU hoặc paid fallback. `babble_retries=0` tắt sinh lại ngầm. Model được nạp một lần trong worker và tái sử dụng qua các lượt; không triển khai cache response.

Setup tải chọn lọc 13 artifact model/codec, tổng 565.973.151 bytes (~540 MiB), ngoài Git trong `.venv/voice-booking/vieneu-cache`; giới hạn tải 1 GiB và giữ tối thiểu 5 GiB dự phòng. Runtime đặt `HF_HUB_OFFLINE=1`, không tải model khi mở trang hay synthesize. Manifest ignored ghi revision/file/hash. Mỗi lượt tối đa 1.500 ký tự, 60 giây audio/6 MiB WAV, timeout 120 giây gồm lần nạp đầu; timeout/lỗi thì dừng worker, báo lỗi và không tự gửi lại. Cap TTS local 10.000 ký tự qua ledger giữ nguyên để giới hạn thử nghiệm CPU, không phải billing. Câu hỏi/summary dùng template; UI giữ booking khi lỗi TTS và không giả có audio.

## 7. Dependencies và giới hạn

Giữ cap đã cho phép: 600 reserved audio seconds Deepgram, 100 request Groq dùng chung ledger cũ/UI/evaluator; không reset hoặc automatic retry. Seed không gọi Maps; VieNeu TTS dùng cap 10.000 ký tự local qua mọi lần chạy. Nếu bật Google adapter tùy chọn thì cần quyền/key/budget riêng; credit Deepgram không áp sang provider khác. Thiếu key thì vẫn phát triển bằng doubles nhưng phải báo phần live chưa kiểm chứng.

Không cần auth/JWT, stream tickets, phân quyền operator, audit giao dịch đầy đủ, Redis, PostgreSQL concurrency hoặc tối ưu p95 để hoàn thành plan đầu. Giữ loopback, key server-side và chế độ thử nghiệm minh bạch. Không mở prototype ra Internet, không test giao dịch thật hoặc claim đáp ứng các yêu cầu bảo mật/chống trùng của PRD.

## 8. Kiểm chứng đủ cho đợt 1

Ba kịch bản bắt buộc dưới đây kiểm chứng luồng cơ bản, chưa bao phủ mọi nhánh MVP. Các câu nói và địa điểm là ví dụ; trước khi chạy phải chọn địa điểm có trong catalog seed trong địa bàn demo. ID yêu cầu lấy từ repository thực tế, không dùng một mã mẫu làm kết quả.

Điều kiện chung: mỗi kịch bản bắt đầu bằng một session mới; các lượt trong cùng kịch bản giữ nguyên session. Ghi nhận số yêu cầu trước/sau để đối chiếu. Với A/B, khách phải xác nhận các địa điểm resolver gợi ý trước khi hệ thống đọc lại toàn bộ chuyến. Câu trả lời của hệ thống có thể khác ví dụ nhưng phải giữ đúng nội dung và thứ tự nghiệp vụ.

### A. Đủ thông tin → xác nhận → lưu yêu cầu → TTS

**Mục tiêu:** chứng minh luồng voice đi hết từ đầu vào đến một record bền vững và phản hồi audio có đúng mã yêu cầu.

| Bước | Thao tác / hội thoại ví dụ | Kết quả cần kiểm tra |
|---|---|---|
| 1. Nhận yêu cầu | Khách: “Đón tôi ở nhà thờ Đức Bà đến chợ Bến Thành, xe bảy chỗ.” | Transcript đủ để hiểu đúng hai địa điểm và loại xe 7 chỗ; chưa có record mới. |
| 2. Xác minh địa điểm | Hệ thống đọc địa điểm resolver trả về cho từng điểm; khách xác nhận hoặc chọn candidate phù hợp. | Lưu candidate đã chọn vào session, giữ nguyên loại xe; chưa tạo yêu cầu. |
| 3. Đọc lại chuyến | Hệ thống: “Đón tại [điểm đón đã xác nhận], đến [điểm đến đã xác nhận], xe 7 chỗ. Bạn đồng ý tạo yêu cầu chứ?” | Nội dung đọc lại khớp dữ liệu session; vẫn chưa có record mới trước khi khách đồng ý. |
| 4. Khách đồng ý | Khách: “Đúng rồi, đặt giúp tôi.” | Workflow gọi repository tạo yêu cầu từ dữ liệu đã xác nhận. |
| 5. Phản hồi | UI hiển thị khối kết quả booking; hệ thống thông báo đã ghi nhận yêu cầu thử nghiệm và đọc mã yêu cầu bằng TTS. | Có đúng một record mới, trạng thái `RECEIVED`; toàn bộ thông tin trên khối kết quả UI khớp record, ID trong audio khớp ID repository. Không nói đã có tài xế. |

**Đạt khi:** mở lại repository vẫn đọc được record đúng hai địa điểm/loại xe; audio TTS phát được và người kiểm thử nghe được mã tương ứng. Có text nhưng không có audio chưa đủ để đạt kịch bản A.

### B. Thiếu thông tin / địa điểm chưa rõ → hỏi bổ sung trong cùng session → tạo yêu cầu

**Mục tiêu:** chứng minh hội thoại nhiều lượt giữ được thông tin cũ, hiểu câu trả lời ngắn và chưa tạo yêu cầu khi địa điểm chưa được làm rõ.

| Bước | Thao tác / hội thoại ví dụ | Kết quả cần kiểm tra |
|---|---|---|
| 1. Yêu cầu chưa đủ | Khách: “Cho tôi tới chợ Bến Thành.” | Ghi nhận điểm đến; hỏi điểm đón, chưa tạo record. |
| 2. Bổ sung điểm đón chưa rõ | Khách: “Đón ở Vincom.” | Giữ điểm đến cũ. Nếu có nhiều địa điểm phù hợp, hỏi chi nhánh/quận hoặc cho chọn candidate; không tự chọn tùy ý. |
| 3. Làm rõ | Khách cung cấp chi nhánh/khu vực, rồi xác nhận địa điểm resolver trả về. | Cập nhật điểm đón trong cùng session; xác minh cả điểm đến nếu chưa xác nhận. Nếu resolver chưa trả candidate phù hợp thì tiếp tục hỏi, chưa chuyển sang tạo yêu cầu. |
| 4. Bổ sung loại xe | Hệ thống hỏi 4 hay 7 chỗ; khách: “Bảy chỗ.” | Hiểu câu trả lời theo câu hỏi đang chờ, cập nhật 7 chỗ; không mất hai địa điểm đã có. |
| 5. Xác nhận và lưu | Hệ thống đọc lại đầy đủ chuyến; khách đồng ý. | Tạo đúng một record mới với thông tin cuối cùng, rồi hiển thị khối kết quả booking và phát TTS mã yêu cầu như A. |

**Đạt khi:** session không bị khởi tạo lại giữa các lượt; không hỏi lại dữ liệu đã rõ; không có record trong giai đoạn thiếu/chưa rõ thông tin; record cuối và TTS khớp dữ liệu đã xác nhận. Nhánh nhiều candidate dùng alias “Vincom” trong catalog seed thật; phải chọn được chi nhánh và giữ đúng session. Không dùng kết quả seed làm bằng chứng Google live.

### C. Khách không đồng ý → không tạo yêu cầu

**Mục tiêu:** chứng minh đã thu thập đủ thông tin vẫn chưa đồng nghĩa với cho phép lưu yêu cầu.

| Bước | Thao tác / hội thoại ví dụ | Kết quả cần kiểm tra |
|---|---|---|
| 1. Chuẩn bị chuyến | Khách cung cấp đủ thông tin và xác nhận các candidate địa điểm như A. | Session đủ dữ liệu, repository chưa có record mới. |
| 2. Hỏi xác nhận | Hệ thống đọc lại điểm đón/đến/loại xe và hỏi đồng ý tạo yêu cầu. | Workflow đang chờ quyết định của khách; chưa gọi thao tác tạo. |
| 3. Từ chối | Khách: “Không đặt nữa.” | Kết thúc luồng, phản hồi “Chưa tạo yêu cầu đặt xe” bằng text/TTS; không cấp hoặc đọc mã yêu cầu. |

**Đạt khi:** số record không tăng; controller test xác nhận repository không được gọi để tạo; UI/audio không thông báo đã ghi nhận chuyến. Câu mơ hồ như “Để xem đã” phải hỏi lại và chưa lưu, không coi là đồng ý hoặc từ chối rõ.

### Kiểm tra kỹ thuật tối thiểu khi có lỗi

Các lỗi sau được mô phỏng bằng test doubles, không cố tạo lỗi trên provider thật hoặc tiêu quota để kiểm tra retry. Đây là kiểm tra bảo đảm phản hồi trung thực, không mở rộng thành bộ đánh giá mọi nhánh lỗi MVP.

| Điểm lỗi | Hành vi cần kiểm tra | Trạng thái yêu cầu |
|---|---|---|
| STT hoặc Groq lỗi/timeout | Báo chưa nhận diện/hiểu được lượt hiện tại; không dùng kết quả tự bịa để tiếp tục, không tự gửi lại request. | Không tạo yêu cầu từ lượt xử lý lỗi. |
| Google lỗi/timeout | Báo chưa xác minh được địa điểm; giữ thông tin đã thu thập để khách có thể tiếp tục sau. Không giả candidate hoặc tự retry. | Chưa tạo yêu cầu khi địa điểm chưa xác minh. |
| Repository báo ghi thất bại hoặc kết quả ghi chưa xác định | Báo không lưu được hoặc chưa xác định trạng thái theo lỗi thực tế; không trả mã do LLM tạo, không tự gọi lại thao tác tạo. | Đối chiếu repository; không khẳng định chắc chắn chưa có record nếu thao tác có thể đã ghi rồi mới mất phản hồi. Chưa triển khai đối soát tự động. |
| TTS lỗi sau khi đã lưu | Hiển thị ID đã lưu và lỗi phát audio; không báo toàn bộ giao dịch thất bại hoặc tạo thêm yêu cầu để thử lại. | Record đã lưu vẫn giữ nguyên; phần kiểm chứng audio của kịch bản chưa đạt. |

Chạy text/controller tests trước bằng doubles, sau đó smoke bằng micro thật theo đúng điều kiện demo. Kiểm tra transcript, thông tin cuối, nội dung xác nhận, record trong repository và audio TTS thực sự phát được. Ghi thời gian cơ bản và usage để biết luồng có chạy; không tối ưu cache/latency hoặc mở rộng dataset lúc này. Test doubles không thay nghiệm thu audio live; không coi kết quả POC text là bằng chứng booking end-to-end.

Mốc hoàn thành: **BASIC_VOICE_BOOKING_VERIFIED** trong điều kiện công bố. Đây là bước đầu cho MVP, không phải MVP_END_TO_END_VERIFIED theo toàn PRD hoặc tích hợp frontend main. MVP-01–07/09/12/13/17 được triển khai ở mức prototype; MVP-08 mới đối chiếu catalog và xác nhận lựa chọn, chưa đáp ứng xác minh địa chỉ qua dữ liệu bản đồ. Những yêu cầu còn lại hoặc mức bảo đảm chưa làm được giữ là deferred, không đánh dấu đã đạt.

## 9. Đợt tiếp theo, ngoài plan này

Sau khi luồng cơ bản chạy: tích hợp FE chính/transport đã thống nhất; bổ sung quote/pricing và persistence sản phẩm; idempotency/đối soát; auth/ownership/bảo mật; các nhánh lỗi theo PRD; sau cùng mới tối ưu cache/latency và mở rộng phạm vi nếu cần. Không có công việc nào trong danh sách này là task ngầm của đợt 1.

Nguồn giới hạn Google: [Geocoding không chứng minh địa chỉ tồn tại](https://developers.google.com/maps/architecture/geocoding-address-validation). [Plan đợt 1](../plans/2026-11-20-google-llm-v1-plan.md) chỉ triển khai nội dung đã chọn ở trên.
