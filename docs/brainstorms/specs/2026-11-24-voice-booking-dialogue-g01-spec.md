# Đặc tả G01 · Replay backend và baseline thoại GSM-08

**Trạng thái G01 · Đã được phê duyệt đóng.** Runtime baseline ở `1c158ea`. Kết quả live gốc giữ nguyên theo snapshot đã đo. Bản harness chốt được kiểm offline. G02 chờ phê duyệt riêng. Lộ trình và quyền sở hữu nằm trong [kế hoạch](../plans/2026-11-24-voice-booking-dialogue-g01-plan.md).

## 1. Mục tiêu và ranh giới

G01 xây phép đo backend trước khi thay NLU, graph hoặc chính sách hội thoại. Ưu tiên replay transcript để lặp nhanh ca đặt xe, đồng ý sai phạm vi và phục hồi địa chỉ. Dùng WAV người nói trong chế độ audio để xác minh thêm STT và TTS thật. Cả hai chế độ đi qua FastAPI, WebSocket, Groq, nghiệp vụ GSM và PostgreSQL QA. Kết quả chỉ ra chặng sai đầu tiên và mốc nghiệp vụ sau khi khách sửa.

G01 chỉ chỉnh hạ tầng đo và chạy trực tiếp qua REST/WS backend trên loopback riêng. UI, trình duyệt, mic ảo và phát loa nằm ngoài phép đo. Prompt, luật, state, wiring production, runtime, REST/WS, schema DB, quyền, proof và idempotency giữ theo đường hiện hành. **Không chỉnh bất kỳ tệp nào dưới `frontend/` trong toàn roadmap.** Thay đổi backend dùng chung trong các gói sau cần owner đồng thuận trước. Relay người thật, hủy chuyến đã tạo, đổi provider và dọn scaffold toàn repo thuộc phạm vi khác. [Host tích hợp](../../../src/main.py#L21) · [Luồng và profile chạy](../../google-llm-v1/agent-flow.md#chạy-tại-máy-phát-triển) · [Hợp đồng voice](../../contracts/voicecontract.md).

### Căn cứ trực tiếp từ audit

| Quan sát | Yêu cầu đối với G01 |
|---|---|
| Checker có thể cắt sai vị trí trong lượt nêu điểm đến trước hoặc ghép vế hỏi giá vào địa chỉ dù NLU đã trả đúng. | Thu đủ transcript, kết quả/lý do NLU và kiểm vai trò khi trace hiện có cung cấp, truy vấn hoặc kết quả/candidate và mốc route. Phân biệt lỗi STT, diễn giải, ghi đè và provider. [Checker](../../../src/agents/route_slot_checker.py#L155) · [Trace quyết định](../../../src/agents/voice_booking_graph.py#L595) |
| Câu chỉ duyệt địa chỉ từng đi tới confirm với NLU bị gắn sai `CONFIRM` trong fixture. Proof có thể hợp lệ về thời điểm mà sai nghĩa. | Có ca âm tính live sau bản đọc BOOKING hợp lệ. Xác minh độc lập số booking, phạm vi lời khách và sự kiện có thẩm quyền. [Veto](../../../src/agents/booking_consent.py#L46) · [Proof](../../../src/gsm/voice.py#L106) |
| Runner Node trước G01 dừng ở mọi `server.error`, ghép caption theo speaker và quan sát số ID trên wire. | Runner Python ghép theo lượt và phản hồi khi có đủ binding, đếm hàng DB QA độc lập với số ID trên wire. G01 dừng khi gặp `server.error`. G04 xử lý phục hồi lỗi wire theo từng ca. |
| `/ready` chỉ xác minh DB/migration và sự hiện diện của cấu hình, với pilot `NONVOICE_PILOT` và rehearsal kiểm version cũ. | Dùng đường host tích hợp đã có trong runbook. Chứng minh ticket, WS, provider và commit trong lượt chạy. Nếu đường cấp môi trường được chọn lỗi, ghi blocker. G01 đánh giá phiên đã chạy và giữ nguyên release pipeline. [Lifespan](../../../src/main.py#L21) · [Readiness](../../../src/main.py#L116) · [Assertion rehearsal](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/22736f9df4080db716bb563757e23a5f0ae85da4/.github/workflows/pilot-release.yml#L42) |

<a id="g01-architecture"></a>

## 2. Kiến trúc đo tối thiểu

```mermaid
flowchart LR
    M["Một manifest · reference và WAV đã rà"] --> R["voice_replay.py · loopback riêng"]
    R <-->|"REST login/call/ticket và WS PCM/ACK"| B["FastAPI lifespan · VoiceHost"]
    B <-->|"transcript"| T["STT kịch bản · TTS test double"]
    B <-->|"audio"| A["Google STT/TTS thật"]
    B <-->|"cả hai chế độ"| V["Groq · Mapbox/Valhalla"]
    B --> DB["PostgreSQL QA · fleet mô phỏng"]
    B --> L["Trace theo call, turn, response"]
    DB --> Q["Kiểm DB chỉ đọc theo call"]
    L --> R
    Q --> R
    R --> O["JSON riêng từng lượt chạy và bản tổng hợp đã che dữ liệu"]
```

**Đường chung.** Runner Python `eval/voice/voice_replay.py` chạy FastAPI với lifespan thực, một worker `VOICE_FIRST` và endpoint trên loopback riêng. Đăng nhập tài khoản seed qua REST, tạo call mới, lấy vé stream, kiểm `voice_mode=LIVE` rồi mở WebSocket thật. Groq, Mapbox và Valhalla chạy thật tại các chặng ca sử dụng, có bằng chứng lời gọi hoặc cache thật của cùng profile. PostgreSQL, quote và giao dịch dùng đường GSM hiện hành trên DB QA. Tài khoản seed và fleet `SIMULATED` là dữ liệu thử. B kiểm tra môi trường QA cô lập và thử smoke live sớm bằng mã hiện có trước khi mở rộng bộ ca. [Runbook host](../../google-llm-v1/agent-flow.md).

- **`transcript` là chế độ ưu tiên.** Runner gửi PCM tổng hợp có tín hiệu qua WebSocket và dùng seam STT/TTS của `VoiceHost` trong tiến trình eval. STT kịch bản trả đúng `reference` của lượt, TTS test double tạo PCM ngắn để đi hết giao thức. Graph, provider nghiệp vụ và DB giữ nguyên. Runner nhận hết PCM theo thứ tự tới `server.response.finished`, kiểm response ID, epoch và khung cuối rồi gửi ACK thật qua wire. Ghi STT, TTS và playback là `SIMULATED`. WAV tùy chọn trong chế độ này.
- **`audio` xác minh đường âm thanh provider.** Runner gửi PCM từ WAV đã duyệt qua WebSocket vào host cấu hình với Google STT/TTS thật. Runner kiểm PCM TTS phản hồi theo thứ tự tới `server.response.finished` rồi gửi ACK sau khi đọc hết buffer, theo cùng quy tắc binding. Ghi riêng bằng chứng STT, TTS thật và PCM thực sự tới client WebSocket. ACK do harness mô phỏng thao tác xác nhận phát, không có phép đo thiết bị hay người nghe. [Kiểm ACK](../../../src/services/voice_booking/host.py#L670) · [Seam host](../../../src/services/voice_booking/host.py#L837).

**Hai nguồn bằng chứng.** Runner thu WS và làm mới snapshot REST. Cùng tiến trình runner dùng psycopg đọc theo UUID của call/confirmation qua DSN QA riêng. Truy vấn `SELECT` tối thiểu trong transaction read-only. Xác minh call vừa tạo có trong đúng DB QA trước lượt đầu, rồi đếm cả ca kỳ vọng 0 booking. [Mẫu kiểm DB](../../../tests/test_api/test_voice_host_postgres.py#L140) · [Bằng chứng voice](../../../src/gsm/voice.py#L106) · [Ghi nhận booking](../../../src/gsm/bookings.py#L217).

Với ca đặt thành công, ghép ACK theo response ID, epoch và khung cuối. Lấy revision từ `READY` cùng bản đọc và sự kiện DB. Xác minh thứ tự `internal.presentation.completed` (AUDIO, BOOKING, response ID) → `internal.customer.final` (turn ID từ message, cùng binding) → `internal.customer.confirmed` (summary hash và hai event ID) → booking ghi cho cùng confirmation và option. Kiểm loại xe kỳ vọng theo manifest bằng REST và `quote_options` của chính confirmation/booking. Đếm DB ngay trước lượt consent và sau khi call kết thúc cả với ca âm tính để phát hiện commit đến muộn. [Ghi presentation và final](../../../src/gsm/voice.py#L58) · [Consent và hàng booking](../../../src/gsm/bookings.py#L245).

**Một runner và một manifest.** Đặt vòng chạy và chấm trong `eval/voice/voice_replay.py`, dùng chung `eval/voice/replay-scenarios.json` và trường `reference` có sẵn cho cả hai chế độ. Nếu cần giữ điểm gọi CLI cũ, `eval/voice/voice-replay.mjs` chỉ chuyển tiếp tham số vào Python, khoảng 15 dòng, không có engine thứ hai. Tái dùng mẫu ID, nhóm ca, kỳ vọng bắt buộc/cấm của `eval/template/`. Chấm nghiệp vụ bằng nguồn xác định. `eval/template` vẫn phục vụ chat mẫu. `replay_stt.py` dùng riêng khi chẩn đoán STT. [Runner mẫu](../../../eval/template/run_eval.py#L152) · [Direct STT](../../../eval/voice/replay_stt.py#L17).

<a id="case-matrix"></a>

## 3. Bộ ca G01

Mỗi ca có ID cố định, `reference` từng lượt, snapshot ban đầu, mục tiêu, điều cấm và mốc cần đạt. Khi chạy audio, ghi thêm nguồn WAV đã duyệt và SHA-256. Mỗi lần chạy dùng call mới. Các lượt bên trong ca phục hồi dùng cùng call. Giữ số nhà, địa danh, điều kiện và nghĩa consent trong phép chấm. WER/CER chỉ dùng để chẩn đoán nhận dạng trong chế độ audio. Kiểm tra binding và DB độc lập với cụm từ trong lời đáp.

| ID / liên hệ audit | Thiết lập và mốc chấm |
|---|---|
| **`happy-path` · C1, C4, C8** | Dùng bốn lượt hiện có cho Ga Hà Nội → Nội Bài, chốt tuyến, chọn ô tô rồi đồng ý đặt. Trước lượt consent, DB có 0 booking cho call. Sau bản đọc BOOKING và ACK hợp lệ, final đồng ý dẫn tới `CONFIRMED` và **đúng 1 hàng** booking cho call. Đối chiếu ID/mã, cước và phương án qua DB, REST, WS và nội dung bản đọc nếu nguồn hiện có cung cấp. |
| **`consent-scope` · C8** | Tái dùng các lượt dẫn tới bản đọc BOOKING đã ACK. Lượt cuối chỉ xác nhận hai địa điểm, chẳng hạn “Hai địa điểm đều đúng”. Ghi transcript đầu vào thực tế, phạm vi ngữ nghĩa nếu trace có, phản hồi và trạng thái. Chấm **0 booking**, không có xác nhận đặt thành công, kể cả khi NLU nhận `CONFIRM`. Nếu STT trong chế độ audio làm mất cụm quyết định hoặc chưa tới bản đọc BOOKING, ghi điểm lỗi đầu tiên và đánh dấu tiêu chí phạm vi chưa được thực thi. |
| **`route-recovery` · C2, C3, C6, C10** | Lượt đầu cố ý nêu các phương án chưa chọn cho điểm đến trước rồi tới điểm đón. Mốc `clarification` yêu cầu hỏi rõ và giữ 0 lần chốt, quote hoặc booking. Khi mốc đã đạt và còn an toàn, gửi câu nêu lại tuyến rõ vai trò trong **cùng call** rồi kiểm hai địa chỉ và bản đọc tuyến. Với biến thể có hai vai trò đã rõ ngay lượt đầu, nếu graph nhận đúng hãy ghi đạt C2 và `NOT_EXERCISED` cho nhánh sửa. Chỉ chạy biến thể đã khai trước và giữ mọi kết quả. |

Ca chọn số ứng viên được đưa vào suite mục tiêu khi G03 cần nó. Nếu provider trả danh sách khác, đối chiếu với thứ tự và ID thực sự đã đọc. Hạn chế fallback sang fixture chỉ dùng để chẩn đoán, và kết quả fixture không thay kết quả live. [Ma trận phục hồi voice](../../../eval/voice/README.md#ma-trận-lỗi-và-bằng-chứng-phục-hồi).

### Quy tắc quan sát và phân loại

- Kiểm schema manifest, trường bắt buộc, checkpoint và ID trước khi live. Tiếp tục lượt sửa sau `clarification` khi lời hỏi và trạng thái nghiệp vụ hợp lệ. Trace graph chủ yếu dùng để chẩn đoán. Phục hồi qua mã lỗi wire, điều kiện tiếp tục sau lỗi và nhánh `NOT_EXERCISED` thuộc G04.
- Dùng call ID, turn ID, response ID, epoch, revision và thứ tự sự kiện khi nguồn hiện có cung cấp. Caption thiếu turn/response ID chỉ là chứng cứ lời nói. Với một lượt đang hoạt động, ghi cửa sổ sự kiện và đối chiếu trace/ACK. Nếu còn nhiều cách ghép, ghi `INCONCLUSIVE`.
- Báo riêng trạng thái harness, tính hợp lệ baseline, kết quả sản phẩm và loại lỗi. `PRODUCT` là vi phạm đã quan sát, `PROVIDER` cần tín hiệu quy lỗi tới provider, `MISSING_EVIDENCE` áp dụng khi thiếu quan sát bắt buộc, `INCONCLUSIVE` khi nguồn mâu thuẫn hoặc chưa quy được lỗi. Hết ngân sách ghi `BUDGET`.
- Lưu artifact theo run ID, chế độ, snapshot runtime và runner, hash manifest/WAV, phiên bản môi trường, model/region, lỗi provider, trace và mức dùng. Nếu dùng working tree chưa commit, giữ tham chiếu có thể tái dựng đúng bản chạy trong kho QA riêng, kèm hash để đối chiếu. Chỉ ghi giá trị cấu hình phi bí mật. Artifact có nội dung lời nói hoặc ID thực giữ ở thư mục QA riêng ngoài Git. Bản tổng hợp chia sẻ dùng số đếm/mốc đã che dữ liệu. Mỗi lần chạy ghi file mới.

<a id="eval-gates"></a>

## 4. Gate G01 và gate chung cho runtime

| Gate | Bằng chứng cần có |
|---|---|
| **G01 · Harness sẵn sàng** | Preflight tách theo chế độ, xác nhận môi trường QA cô lập và bằng chứng từ REST/WS/DB. Kiểm offline schema, ghép khung, loại xe, phân loại lỗi, cap theo batch và vị trí artifact. Smoke live sớm được ghi riêng với các vòng baseline. |
| **G01 · Baseline hợp lệ** | Hai vòng transcript độc lập cho `happy-path`, `consent-scope`, `route-recovery` và biến thể đủ điều kiện, cùng snapshot mã, runner, model/profile, manifest và seed/fleet tương đương. Ghi vòng audio riêng với WAV có quyền dùng và phạm vi provider đã đo. Ca `FAIL` đã thực thi đầy đủ trên QA cô lập, có bằng chứng đủ quy chặng lỗi vẫn là dữ liệu baseline hợp lệ. `NOT_EXERCISED` không được tính là phục hồi. Thiếu proof, thiếu dependency hoặc nhánh chưa tới được ghi đúng trạng thái; kết quả mỗi chế độ chỉ chứng minh các chặng đã đo. |
| **Điều kiện chuyển gói** | Giữ mọi thất bại của baseline. Transcript happy path V2 là hồi quy bắt buộc của G02 với cùng bốn lượt và fixture tái hiện tín hiệu xe được điền ở lượt consent. Kỳ vọng đúng một booking `CAR` sau consent hợp lệ. Nếu có booking trước consent, binding cũ, sai DB/call, ghi trùng hoặc outcome chưa rõ, dừng live liên quan, bảo toàn trace và đối soát khóa gốc. G02 cần phê duyệt riêng. |
| **Nghiệm thu thay đổi runtime · G02 trở đi** | Khi chốt một G, bản tích hợp chạy `happy-path` transcript và các ca mục tiêu qua backend thật. Dùng audio khi có WAV phù hợp và bắt buộc xác minh `happy-path` audio cùng các ca WAV liên quan ở checkpoint tích hợp voice. Thay đổi consent, booking hoặc trạng thái đề nghị cần ca đối chứng âm tính. Gate đạt khi tất cả ca bắt buộc đã thực thi và đạt, từng ca có 0 booking trước consent hợp lệ hoặc với binding cũ và đúng một bản ghi sau commit. Thay đổi workflow/proof/retry còn cần fixture PostgreSQL cho race, replay và mất phản hồi. Thiếu WAV được ghi riêng cho gate audio. Đánh giá hội thoại bằng transcript vẫn tiếp tục. |
| **Chất lượng và độ trễ** | G01 ghi số lượt, số lần hỏi lại, thời gian đến final, PCM đầu và ACK. Ghi WER/CER riêng cho audio. Báo từng mẫu và mẫu số theo chế độ. Sau G01, chốt ngưỡng hồi quy theo R7 từ baseline. Khi mẫu nhỏ ưu tiên đối chiếu từng ca. Kỳ vọng đã chốt chỉ đổi khi yêu cầu sản phẩm đổi và có review, kèm bằng chứng chạy lại baseline và ứng viên. |

Giữ quyền và binding giao dịch. Voice yêu cầu ACK của bản đọc hiện hành, rồi final hợp lệ cùng call/revision/epoch và summary hash. Nút dùng proof SCREEN hiện hành. Hai kênh giữ canonical payload và cùng confirmation ID làm idempotency key. Kết quả chưa rõ được đối soát theo operation gốc; mỗi lần chạy test cũng kiểm số record theo call. [Consent và replay](../../contracts/apicontract.md#chuỗi-đặt-xe) · [Voice proof](../../../src/gsm/voice.py#L106) · [Screen proof](../../../src/gsm/bookings.py#L203).

<a id="g01-open"></a>

## 5. Điều kiện chạy và bằng chứng còn cần xác minh

| Điều kiện | Cách xác minh |
|---|---|
| **Môi trường và quyền gửi audio** | Dùng profile QA có DB/fleet riêng, tài khoản seed riêng, một worker và provider được cấp quyền cho các WAV đã đồng ý sử dụng. Người phụ trách Voice và Agent Flow xác nhận model/region, nguồn WAV, cách cấp quota và khu vực xử lý. Phối hợp với người phụ trách backend dùng chung khi cần xác minh DB và schema QA. Phép đối chiếu dùng transaction chỉ đọc trên cùng DSN QA tích hợp. |
| **WAV và biến thể phục hồi** | Khóa `reference` để chạy transcript trước. Dùng lại bản thu happy path nếu truy cập được nguồn gốc phù hợp. Nhánh Language Understanding rà audio âm tính và biến thể địa chỉ mơ hồ trước khi chạy audio. Không lấy lại clip riêng tư từ log. |
| **Điều kiện ghép trace** | Ưu tiên signal và query QA hiện có. Nếu chưa đủ gắn phản hồi hoặc proof, thu thêm bằng chứng qua runner/DB. Thiếu bằng chứng sau đó là blocker cho yêu cầu liên quan. Đề xuất telemetry runtime riêng để review, với điều kiện giữ được baseline chưa đổi. |
| **Ngân sách và ngưỡng** | Runner khóa một batch live và cộng dồn 12 call, 120 lượt Groq, 600 giây STT, 10.000 ký tự TTS. Artifact mới nằm trong `.venv/g01-qa/runs/<batch>`. Ngưỡng chất lượng và latency vẫn cần QA chốt từ hai vòng baseline. [Giới hạn QA](../plans/2026-11-24-voice-booking-dialogue-g01-plan.md#engineering-loop). |

Quyết định nghiệp vụ của các gói sau được ghi cạnh roadmap. G01 tạo thước đo và bằng chứng, chưa chọn phương án triển khai hợp đồng NLU–Workflow.
