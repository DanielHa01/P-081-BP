# Đặc tả G02 · Diễn giải ý định và đồng ý đặt chuyến theo phạm vi

## Quyết định xác nhận thích ứng

- Giữ đường xác nhận tự nhiên bằng lời cho đồng ý rõ với đúng đề nghị đã phát. `AFFIRM` kèm thao tác `SET` là diễn giải mâu thuẫn. Hỏi làm rõ trước khi ghi booking hoặc đổi đề nghị. Xác nhận một chi tiết, điều kiện hoặc đối tượng không rõ chỉ dẫn tới làm rõ.
- Lần làm rõ đầu hỏi một câu xác nhận đơn nghĩa và gắn câu hỏi đã phát với đúng đề nghị. Lần thứ hai có thể chỉ nút xác nhận nếu khách thấy nút. Khách vẫn có thể xác nhận bằng lời. Sau hai lần vẫn chưa rõ, đề nghị kết nối tổng đài và đợi khách yêu cầu. Chuyển vào hàng hỗ trợ ngay khi khách chủ động yêu cầu, kể cả lượt đó còn có tham chiếu hoặc yêu cầu sửa chuyến. Socket hiện chưa xác nhận khả năng hiển thị màn hình hoặc phiên audio của nhân viên.
- Booking qua lời và nút dùng cơ chế hiện có, khóa theo confirmation ID, kiểm actor, đề nghị hiện hành, proof và hiệu lực trong giao dịch. Khi kết quả chưa rõ, graph Voice giữ khóa gốc để đối soát trước khi nhận yêu cầu chỉnh sửa hoặc đặt mới trong cùng phiên. Không mở endpoint hoặc sửa dữ liệu contract dùng chung.
- Giữ verifier như tín hiệu kiểm tra bổ sung trong nghiệm thu G02. Verifier nhận đúng câu hỏi, bản đọc và vai trò người đi, cùng lượt nói đầy đủ. Backend vẫn tự kiểm điều kiện ghi. Hai lần suy luận có thể cùng sai, nhất là khi STT mất vế hoặc sai phạm vi. Quyết định giữ hay rút verifier dựa trên chênh lệch false accept, false reject và chi phí trong ca thực tế, cùng các hồi quy đã ghi.

**G02 chưa đóng.** Ứng viên hậu review thêm verifier mù nhưng ca live tiêm nhãn sai vẫn ghi một booking khi khách chỉ duyệt loại xe. Bản gốc và ứng viên hậu review được giữ để đối chiếu. G01 đã đóng tại `361c7e0`, với runtime baseline `1c158ea`. [Kết quả batch hậu review](../plans/2026-11-24-voice-booking-consent-g02-plan.md#kết-quả-batch-hậu-review) · [Kết quả G01](../plans/2026-11-24-voice-booking-dialogue-g01-plan.md#ket-qua-g01).

## 1. Vấn đề và lát cắt G02

Happy path transcript G01 vòng hai nhận đúng câu “Ok, đặt cho tôi chuyến này.”. Groq trả HTTP 200, graph ghi `BOOK.CONFIRM` và receipt hợp lệ. Gate coi `vehicle` hoặc `option_id` khác null là thay đổi xe, nên không commit và tạo lại confirmation. Đối chiếu PostgreSQL cho thấy hai confirmation có cùng quote, option và summary hash. Confirmation cũ thành `INVALIDATED`, bản mới còn `PENDING`, số booking là 0. Trace chưa cho biết trường cụ thể nào được điền. Artifact `final-2-happy-path-*.private.json` giữ `VALID / FAIL`. Đường cũ nằm trong `voice_booking_graph.py` tại `361c7e0`. [Baseline G01](../plans/2026-11-24-voice-booking-dialogue-g01-plan.md#ket-qua-g01) · [Policy BOOKING của G02](../../../src/agents/voice_booking_graph.py#L869) · [Tạo confirmation](../../../src/gsm/bookings.py#L86).

Vấn đề nằm ở hợp đồng diễn giải. Một giá trị về xe có thể biểu đạt đề nghị đổi xe, nhắc lại xe đã chọn hoặc tham chiếu tới chuyến đang được đọc. Trước G02, workflow suy ra phép sửa từ sự có mặt của trường. Sửa riêng điều kiện `changed_vehicle` hoặc thêm danh sách câu đồng ý sẽ để lại sự mơ hồ tại ranh giới này.

- G02 xử lý **C8** và phần **C4/C9 cần thiết để bảo vệ consent** của đề nghị BOOKING đã có. Giữ xác nhận tuyến hiện tại để kiểm hồi quy. Sửa xe/phương án rõ nghĩa vẫn theo đường nghiệp vụ hiện có, yêu cầu bản đọc và consent mới cho nội dung đã đổi.
- G03 xử lý thu nhiều trường, vai trò địa chỉ, cập nhật từng trường, sửa lời và chọn ứng viên. G04 xử lý vòng đời đề nghị, ngắt, dừng, phục hồi `server.error` và đối soát chưa rõ. Các gói dùng cùng các khái niệm bên dưới khi được duyệt.
- Voice, Agent Flow và eval thoại do cùng một người phụ trách. Frontend, REST/WS, DB schema, giá, phân bổ, auth và idempotency giữ hiện trạng. Mọi thay đổi backend dùng chung cần thống nhất với người phụ trách frontend và backend dùng chung trước khi thực hiện. [Roadmap G01–G05](../plans/2026-11-24-voice-booking-dialogue-g01-plan.md#1-roadmap-ưu-tiên).

## 2. Hướng kiến trúc dùng chung

```mermaid
flowchart LR
    F["Host · lượt khách cuối"] --> A["A · diễn giải có bằng chứng"]
    C["Ngữ cảnh chỉ đọc"] --> A
    A --> V["Hợp đồng ngữ nghĩa · validate"]
    V --> B["B · giải tham chiếu và tính delta"]
    S["Snapshot, đề nghị, receipt hiện hành"] --> B
    B --> P["Chính sách · làm rõ / sửa / xác nhận / giữ"]
    P --> T["Tool và GsmVoiceBackend hiện có"]
    T --> DB["Domain PostgreSQL · proof và giao dịch"]
    P --> R["Bản đọc và lời đáp hiện có"]
    R --> H["Host · playback ACK"]
    H --> S
```

| Trách nhiệm | Quyết định thiết kế |
|---|---|
| Ngữ nghĩa | Adapter diễn giải lượt cuối và đưa bằng chứng từ lời khách. Ngữ cảnh giúp giải câu rút gọn và tham chiếu. Adapter không cấp quyền, tạo ID nghiệp vụ hay gọi tool. |
| Trạng thái | Workflow sở hữu draft hội thoại, câu hỏi thực tế và đề nghị đang chờ. Đọc trạng thái nghiệp vụ từ snapshot/quote/confirmation của backend. Tính thay đổi từ phương án đã chốt và yêu cầu mới đã giải được, dùng binding hiện hành thay cho cờ ngữ cảnh. |
| Chính sách | Kiểm đầu vào và lượt, giải tham chiếu, tính thay đổi, xét consent theo phạm vi rồi chọn bước tiếp theo. G02 giữ chỗ gọi tool và policy trong graph. Có thể tách thêm policy khi gói sau cần dùng chung hoặc có ranh giới độc lập kiểm được. |
| Giao dịch | Host xác minh ACK và epoch. Backend xác minh actor, revision, quote, confirmation, summary hash, lượt final và idempotency, rồi commit nguyên tử qua đường hiện có. |

Giữ seam tiêm adapter của graph, các tool đã bind theo phiên, và oracle nghiệp vụ của G01. Scaffold `e1a5ceed` tách bước graph, kiểu trạng thái và guard. G02 tái dùng ranh giới đó trong graph hiện hành. `eval/template` cung cấp quy ước ID ca và kỳ vọng, còn phép chấm giao dịch dựa vào REST/WS/DB của G01. G02 dùng một graph và một đường mutate. Tách dữ liệu ngữ nghĩa khỏi graph để adapter dùng kiểu chung, với một phép chiếu hẹp cho các nhánh cũ còn cần giữ. Thay toàn graph hoặc tạo engine rule riêng sẽ mở rộng phạm vi đồng thời lên state, tool, lỗi và các ca ngoài consent. [Seam graph](../../../src/agents/voice_booking_graph.py#L405) · [Tools](../../../src/gsm/agent_tools.py#L18) · [Eval template](../../../eval/template/run_eval.py) · [Harness](../../../eval/voice/README.md).

## 3. Hợp đồng ngữ nghĩa nội bộ

Callable của graph trả raw theo schema Groq. Graph gọi `decode_booking_meaning(raw, transcript)` để lấy kiểu `BookingMeaning` có thẩm quyền đối với phần đã di trú. Trả `None` khi hợp đồng không hợp lệ. REST/WS giữ hợp đồng công khai hiện hành.

| Kiểu hoặc trường | Ý nghĩa và kiểm tra |
|---|---|
| `interpret(transcript, context)` | `transcript` là câu final của lượt hiện tại. Context chỉ đọc chiếu từ backend và workflow, gồm mục đích câu hỏi, slot đang làm rõ, lựa chọn do backend cấp và phương án hiện hành nếu biết. Sau reconnect hoặc thiếu receipt, context vẫn có thể nhắc tới offer. Workflow dùng proof host để xét commit. |
| `intent`, `action` và các trường route cũ | Ý định và dữ liệu còn cần cho đường đọc ứng viên, tra giá, tra chuyến và chuyển người hỗ trợ. `action` chung chỉ còn hiệu lực cho mục đích chưa di trú. `vehicle` cũ còn phục vụ hỏi giá độc lập. Cả hai nằm ngoài quyền quyết BOOKING đã di trú. |
| `booking_consent` → `BookingMeaning.consent` | `AFFIRM / REJECT / CONDITIONAL / UNCLEAR / NONE` với target `BOOKING_OFFER / ROUTE / ROUTE_SLOTS / FARE / VEHICLE / UNKNOWN` và bằng chứng theo lượt. `NONE` biểu thị lượt không bàn về consent. Chỉ `AFFIRM(BOOKING_OFFER)` có thể cho phép commit. `ROUTE` và `ROUTE_SLOTS` vẫn dùng policy hiện hành trong G02. |
| `vehicle_update` → `BookingMeaning.vehicle` | `KEEP` là quyết định hợp lệ rằng lượt không đưa phép sửa. `REFERENCE` ghi tham chiếu phương án đang nói tới, không ghi đè. `SET` gồm category hoặc tham chiếu option và đoạn lời thể hiện yêu cầu chọn/đổi. `UNCLEAR` là cách hiểu hợp lệ nhưng chưa đủ để hành động. Thiếu dữ liệu, dạng sai hoặc evidence ngoài lượt là diễn giải không hợp lệ. Policy làm rõ khi cần, giữ riêng trường hợp này với `KEEP`. |
| `offer_context_edit` → `BookingMeaning.context_edit_evidence` | Trích đoạn có căn cứ thể hiện khách thực sự yêu cầu đổi địa chỉ hoặc người đi trong đề nghị BOOKING hiện hành. `null` khi không yêu cầu sửa. Chỉ tín hiệu đã kiểm này mới mở đường cập nhật các trường route/người đi. Thiếu payload cần thiết thì làm rõ. Cả khi giá trị sửa trùng, cần consent ở lượt sau. |
| `Evidence` | Trích dẫn phải khớp lượt final sau chuẩn hóa NFC, hoa/thường và bỏ khoảng trắng đầu cuối. Riêng `AFFIRM(BOOKING_OFFER)` cần toàn bộ câu cuối để adapter không trích riêng “đặt” khỏi một câu có điều kiện. Các kết quả khác dùng đoạn trích có căn cứ. Bằng chứng chọn xe phải thể hiện yêu cầu chọn. Policy xét target và xung đột với yêu cầu sửa đã diễn giải. |
| Đối chiếu option tại `_unique_option` và `_vehicle_matches` | Option phải thuộc quote hiện hành. Category chưa phân biệt được nhiều option thì làm rõ. Graph so option đã phân giải với option đang được đề nghị và giữ nguyên ID nếu khách chỉ nhắc lại. |
| Quyết định BOOKING tại `_respond_to_offer` | Graph xử lý sửa rõ nghĩa, làm rõ và từ chối. Chỉ ứng viên đã qua nhãn consent, xe, offer và ACK mới gọi xác minh mù một lần. Kết quả `AUTHORIZE` và snapshot còn hiệu lực mới đi tới port `confirm`. Các lượt khác giữ một lần diễn giải. Trace ghi mã quyết định, token và thời gian theo bước. |

Định nghĩa kiểu, enum, schema provider và decoder tại `src/agents/voice_turn_semantics.py`. Một đường từ raw output → kiểu đã kiểm → policy. BOOKING dùng ngữ nghĩa đã di trú để quyết định consent, yêu cầu sửa offer và xe. Giá trị route, người đi hay lựa chọn cũ chỉ được xử lý khi có `offer_context_edit` hợp lệ. Đã gỡ `option_id` cấp ngoài cùng. Giữ `action` và `vehicle` cho đường ROUTE/FARE hoặc mục đích còn consumer được chứng minh. Xóa từng trường sau khi gói tương ứng chuyển tất cả consumer sang hợp đồng đã kiểm và gate đi qua. Giữ fallback số ứng viên và retry địa chỉ trong phạm vi hiện hành. [Schema adapter](../../../src/agents/gsm_voice_understanding.py) · [Graph](../../../src/agents/voice_booking_graph.py).

### Thứ tự quyết định tại BOOKING

| Lượt / điều kiện | Quyết định và hiệu ứng |
|---|---|
| “Đúng rồi” hoặc “Có” sau câu hỏi đặt chuyến hiện hành | Được diễn giải là đồng ý BOOKING nếu ngữ cảnh và bằng chứng khớp. Cần receipt đúng call, epoch, revision, response và summary, cùng final sau bản đọc. “Ok, đặt cho tôi chuyến này” thực thi đúng một booking khi đủ các điều kiện đó. |
| Khách nhắc lại xe hiện hành kèm đồng ý đặt rõ ràng | `REFERENCE` khớp offer hoặc `KEEP` nếu không có phép sửa hay tham chiếu cụ thể. Tiếp tục xét consent và giữ confirmation ID, quote, option và hash. Nếu khách chỉ đọc tên xe, xử lý như tham chiếu hoặc câu chọn xe theo bước hiện hành. |
| Khách yêu cầu đổi xe, sửa địa chỉ/người đi, hoặc vừa đồng ý vừa yêu cầu sửa | Ưu tiên xử lý sửa hoặc làm rõ. Một yêu cầu sửa rõ ở cùng lượt chặn commit kể cả khi cuối cùng tham chiếu cùng option. Bản đọc mới chỉ cần khi nội dung hoặc binding cần đổi. Thay đổi thực sự dùng tool hiện có và cần consent mới. |
| Chỉ đồng ý địa chỉ/giá/loại xe, phủ định, điều kiện, trích lời hoặc câu hỏi | Adapter diễn giải scope/quyết định, policy giữ trạng thái hợp lệ hoặc hỏi lại đúng phạm vi. Kết quả sai scope, conditional, xung đột với cập nhật hoặc thiếu evidence đều chặn `confirm`. |
| ACK thiếu/cũ, quote hoặc offer hết hạn, định danh mâu thuẫn | Dừng commit, đọc lại hoặc quay về đường xử lý hiện có phù hợp. Playback chỉ chứng minh trình bày, consent cần lượt khách sau đó. Outcome chưa rõ được đọc theo key gốc. |

Graph giữ option từ `prepare_summary` cùng confirmation ID và đối chiếu quote hiện hành. Offer từ màn hình có một option trong quote thì giải được theo dữ liệu backend. Với nhiều option mà graph chưa có ID, câu đồng ý tham chiếu bản đọc đủ proof vẫn được xét, còn tham chiếu một xe cụ thể hoặc yêu cầu đổi cần làm rõ. G02 giữ seam backend dùng chung. Giữ việc giải riêng trường hợp này cho vòng đời offer ở G04.

Địa chỉ, loại xe và thủ tục “tạo lại đề nghị” là các hiệu ứng riêng. So candidate/option bằng ID có thẩm quyền. Thay đổi thực chất dẫn tới revision hoặc vô hiệu hóa qua invariant domain hiện có. Playback và epoch tiếp tục do host quản lý. G02 không thiết lập persistence hội thoại mới và không lặp policy chọn vị trí hay parsing tuyến. [Quy tắc voice](../../contracts/voicecontract.md) · [Kiểm ACK](../../../src/services/voice_booking/host.py#L670) · [Chuỗi đặt xe](../../contracts/apicontract.md#chuỗi-đặt-xe) · [Proof](../../../src/gsm/voice.py#L106).

### Ranh giới veto

Thu hẹp veto regex cũ về consumer ROUTE/ROUTE_SLOTS. Gỡ mẫu riêng BOOKING cùng đường gọi đã bị thay. Kiểm BOOKING dựa vào schema, evidence thuộc lượt final, proof và xác minh ngữ nghĩa độc lập với nhãn lần đầu. Verifier nhận toàn bộ lời mới nhất và vai trò người đi. Khi kết quả lỗi, không rõ hoặc từ chối, yêu cầu consent mới. Verifier giảm ảnh hưởng của nhãn sai, nhưng vẫn có thể mắc lỗi tương quan cùng model hoặc STT. Đối chiếu ca giữ riêng đo false accept và false reject, kể cả câu phủ định thao tác sửa nhưng đồng ý đặt.

Policy ưu tiên câu hỏi sửa tuyến đang hoạt động và ACK của chính câu hỏi đó. Offer BOOKING còn lưu ở backend không được thay quyền quyết định của `ROUTE_SLOTS` hay chen bản đọc từ màn hình. Tham chiếu thụ động đến chuyến không đổi intent dịch vụ rõ ràng. Consent thực sự hoặc yêu cầu sửa đi cùng intent dịch vụ vẫn cần xử lý xung đột an toàn.

## 4. Hướng cho C1–C10

Các mã dưới đây dùng theo nhóm năng lực trong audit hội thoại. Ma trận chỉ rõ phần được chấm ở G02 và phần dùng cùng hướng kiến trúc khi gói sau được duyệt.

| Năng lực | Cách dùng hợp đồng, trạng thái và policy | Phạm vi G02 |
|---|---|---|
| C1 · Cung cấp nhiều trường trong một lượt | Mỗi trường giữ vai trò, mảnh bằng chứng và phép cập nhật riêng. Ghép các thay đổi vào draft có thẩm quyền. | Hồi quy happy path G01. G03 mở rộng cập nhật từng trường. |
| C2 · Nêu điểm đến trước hoặc thông tin lệch thứ tự | Giải nghĩa vai trò theo lời khách rồi áp dụng policy trường còn thiếu. | G03. Ca mơ hồ G01 giữ làm đối chứng, biến thể C2 sạch cần ca riêng. |
| C3 · Điền thiếu, sửa thông tin | `KEEP` cho trường không nhắc; `SET` cho sửa có căn cứ. Chỉ dữ liệu phụ thuộc bị làm mới theo rule domain. | Giữ hồi quy, G03 triển khai policy. |
| C4 · Chọn hoặc đổi phương án, báo giá | Đối chiếu option hiện hành rồi tách nhắc lại, chọn cùng và đổi thực. Bản đọc mới ràng đúng quote và option. | Chỉ phần cần quyết định consent của offer hiện hành. Vòng đời quote đầy đủ ở G04. |
| C5 · Chọn ứng viên theo số hoặc tên | Tham chiếu giới hạn theo danh sách thực sự đã trình bày, slot và thời điểm. Workflow cấp ID, sau đó mới sửa. | G03. Giữ đường chọn cũ. |
| C6 · Mơ hồ, ứng viên không đủ tin cậy | `UNCLEAR` làm rõ đúng ô và giữ ô hợp lệ. Bằng chứng kết quả là snapshot và lời đáp. | Đối chứng `route-recovery`. Cải tiến lựa chọn ở G03. |
| C7 · Gián đoạn hoặc đổi chủ đề | Tách mục tiêu đang làm và đề nghị đang nghe. Epoch hoặc revoke thay quyền dùng proof, draft giữ theo quy tắc policy. | Giữ bảo vệ ACK cũ. G04 triển khai gián đoạn/chuyển ngữ cảnh. |
| C8 · Đồng ý theo phạm vi | Target rõ và evidence từ lượt mới. Chỉ xác nhận đúng offer đã ACK, giữ transaction safety. | Trọng tâm G02. |
| C9 · Từ chối, hủy đề nghị, giao dịch chưa rõ | Tách từ chối đề nghị, dừng phiên và trạng thái chuyến đã tạo. Đối soát bằng key gốc. | Giữ đường từ chối hiện hành và không commit khi sai phạm vi. Vòng đời đầy đủ ở G04. |
| C10 · Phục hồi khi nói lại hoặc lỗi wire | Giữ phần còn hiệu lực. Dùng checkpoint snap/DB trước khi đi tiếp và đo mốc nghiệp vụ ở lượt sau. | Hồi quy nói lại trong cùng call. G04 nhận `server.error` và nhánh điều kiện. |

## 5. Bất biến và tiêu chí review

1. Graph gọi cùng port `GsmVoiceBackend.confirm` với exact offer và receipt. Proof VOICE/SCREEN, actor/call, epoch/revision, current confirmation và summary hash giữ nguyên. Một confirmation dùng cùng idempotency key và canonical payload cho voice/nút. Giữ khóa phân bổ, transaction và đối soát hiện có. [Voice backend](../../../src/services/voice_booking/gsm_backend.py#L130) · [Giao dịch](../../../src/gsm/bookings.py#L217).
2. Ca V2 bắt buộc qua raw output → decoder → policy với lời gốc và một tham chiếu xe/option có căn cứ. Thử trường cũ xung đột để xác nhận nó không điều khiển BOOKING đã di trú. Một lời đồng ý đặt đúng offer giữ confirmation và tạo đúng 1 booking `CAR` sau consent. Ca âm tính về scope, phủ định, điều kiện, sửa và ACK sai có 0 booking trước consent mới, cộng kiểm side effect đổi/giữ offer tương ứng.
3. Giữ nguyên hiệu quả các đường ngoài G02. Vòng đánh giá trên runtime tích hợp dùng `happy-path`, `consent-scope` và `route-recovery`. Fixture kiểm model sai theo cả hai chiều. WAV happy path là checkpoint tích hợp khi được phép chạy, hai ca mục tiêu chờ WAV phù hợp. Bằng chứng thiết bị phát và phạm vi `server.error` giữ theo giới hạn G01.
4. R3 cần review về câu đồng ý rút gọn với ngữ cảnh hợp lệ và câu có vế sửa nhưng option trùng. Đề xuất an toàn ở mục 3 giữ hành vi hỏi lại với yêu cầu sửa rõ nghĩa. R7 cần QA chốt ngưỡng chất lượng, độ trễ và hạn mức live thực tế. Những điểm này không đòi đổi contract công khai.
5. Dùng trace đang có, artifact G01, Git và provider ledger để đối chiếu từng ca, latency và chi phí. Trace ưu tiên target, delta, mã thiếu evidence và cờ có trường, gắn ID mờ. Transcript, payload provider, địa chỉ và định danh thô giữ ngoài log chia sẻ. Scope hiện tại không cần nền tảng AgentOps riêng.
