# Roadmap và kế hoạch G01 · Đặt xe bằng giọng nói GSM-08

**Trạng thái G01 · Đã được phê duyệt đóng.** Commit `1c158ea` lưu runtime baseline trước G01. Các gói sau vẫn cần review và phê duyệt riêng. [Đặc tả G01](../specs/2026-11-24-voice-booking-dialogue-g01-spec.md).

## 1. Roadmap ưu tiên

**Ranh giới chung.** Tập trung Voice, Agent Flow và eval. Giữ nguyên `frontend/`, kể cả test/config trong cây này. G01 chạy trực tiếp REST/WS trên backend QA, ngoài phạm vi UI và trình duyệt. Giữ REST/WS, dữ liệu và giao dịch hiện hành. Khi một thay đổi cần đụng backend dùng chung hoặc không thể thực hiện theo contract hiện tại, Orchestrator ghi dependency và đưa phương án cho owner review trước khi thực hiện. Relay operator, hủy chuyến đã tạo, đổi provider hoặc sửa pipeline pilot/release là công việc riêng.

| Gói / ưu tiên | Phụ thuộc | Phạm vi và xử lý vòng đời mã | Điều kiện chấp nhận |
|---|---|---|---|
| **G01 · P0 · Replay backend và baseline** | Môi trường QA, quyền provider và quyền dùng WAV cho chế độ audio | Một runner Python dùng chung manifest, ưu tiên transcript qua WS với STT/TTS eval-local. Audio chạy WAV qua cùng WS với provider âm thanh thật. Chấm kết quả qua REST, WS và DB, dùng trace để chẩn đoán. Phục hồi lỗi wire thuộc G04. | Hai vòng transcript độc lập cho happy path và ca mục tiêu. Ghi riêng vòng audio theo phạm vi thực thi. Kết quả tái lập và đối chiếu số hàng booking trực tiếp trong DB. [Gate G01](../specs/2026-11-24-voice-booking-dialogue-g01-spec.md#eval-gates). |
| **G02 · P0 · Biên diễn giải và consent theo phạm vi** | Baseline G01 hợp lệ, blocker an toàn đã được xử lý và G02 được phê duyệt riêng. R3 chốt nguyên tắc. WAV dùng ở checkpoint tích hợp khi có bản thu phù hợp. | Chuyển một lát cắt BOOKING sang hợp đồng diễn giải có validation dùng chung. A chuẩn hóa bằng chứng theo phạm vi. B điều phối consent theo bản đọc đã phát và kết quả diễn giải. Tiêm adapter qua seam đang có, đưa kiểu dữ liệu dùng chung ra khỏi graph nếu cần để đảo chiều phụ thuộc. Khi đường mới chạy và được xác minh, bỏ bộ enum/validation lặp và đường quyết định consent bị thay. Giữ bước kiểm proof ở host/domain. | Bắt buộc hồi quy happy path transcript V2 và fixture khi model điền trường xe ở lượt chỉ đồng ý. Nhóm C8 kiểm duyệt riêng tuyến/giá, phủ định, điều kiện hoặc có vế sửa. Không submit trước consent và không tăng false accept. Fixture tiêm kết quả model sai vẫn chặn guard. [Điểm kiểm consent](../../../src/agents/voice_booking_graph.py#L906) · [Proof](../../../src/gsm/voice.py#L106). |
| **G03 · P1 · Nhận nhiều trường, sửa lời và chọn ứng viên** | G02 ổn định. R4/R5 chốt phần cần triển khai | A thay việc cắt theo đuôi câu và ghi đè slot bằng diễn giải theo từng vai trò/đoạn bằng chứng. B xử lý cập nhật, làm rõ, lựa chọn và phần chưa đủ như các hành vi có thể ghép trong cùng lượt. Tái dùng parser số/tên rõ nghĩa và kiểm candidate có thẩm quyền. Hợp nhất phần xác định danh sách/số/tên thực sự trùng giữa `BOOK` và `FARE`. Bỏ từng nhánh ghi đè, tra lại hoặc lựa chọn đã được thay và kiểm chứng. | C1–C3, C5–C6 live đạt với điểm đến trước, câu có vế hỏi giá, tự sửa, số/tên mâu thuẫn và cách chọn theo danh sách hiện hành. Giữ slot còn hiệu lực, hướng dẫn đúng phần cần làm rõ. Happy path vẫn đạt. [Checker](../../../src/agents/route_slot_checker.py#L155) · [Chọn ứng viên](../../../src/agents/voice_booking_graph.py#L841). |
| **G04 · P1 · Vòng đời đề nghị, gián đoạn và phục hồi** | G02, G03. R1/R2/R6/R8 và các thay đổi backend được owner thống nhất | B làm rõ chính sách dừng, đổi phương án, hỏi giá rồi quay lại, báo giá lại, đọc lại và đối soát. A diễn giải dừng/tạm dừng/sửa theo hợp đồng hiện có. Tận dụng snapshot/operation và binding đang có. So ba đường cấp fallback, ưu tiên guard của backend đã kiểm. Tách trách nhiệm trong `_booking()` hoặc host khi từng phần có input/output kiểm độc lập. Bỏ fallback suy diễn offer `PENDING` đã được thay và giữ DB là nguồn trạng thái nghiệp vụ. | C4, C7, C9, C10 có happy path live đạt và WAV mục tiêu tái hiện đúng đề nghị, tiếp tục đúng call, giữ slot/khóa gốc, bỏ proof cũ. Fixture PostgreSQL kiểm đua voice/nút, hết xe và mất phản hồi trước/sau commit. Phần đòi thay contract/UI trở thành blocker để review. [Offer cũ](../../../src/agents/voice_booking_graph.py#L938) · [Đối soát voice](../../../src/services/voice_booking/gsm_backend.py#L180). |
| **G05 · P2 · Hợp nhất và kết thúc đường cũ còn lại** | G02–G04, danh sách phần còn trùng và bằng chứng giá trị | Rà lại Groq request/ledger/config, port đưa kiểu graph sang adapter, logic binding lặp và công cụ eval. Nhóm mã dùng chung theo symbol. Demo Python, worker `PENDING_DISPATCH`, Nominatim/OSRM và scaffold có đường gọi đã xác minh, nên cần quyết định tương thích riêng trước khi bỏ. Cập nhật tài liệu hiện hành ở vị trí có sẵn. | Chỉ giữ hạng mục có consumer/chủ sở hữu rõ hoặc giảm được chỗ sửa đồng thời. Gate live chạy với mọi thay đổi runtime và focused checks theo consumer bị ảnh hưởng. Báo rõ đường giữ lại, hợp nhất, thay hoặc bỏ và bằng chứng sau thay. [Client Groq dùng chung](../../../src/services/voice_booking/groq.py#L9) · [Launcher demo](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/7356202a7ea232dd679bf6f6a1b214432d8273d7/start-booking-demo.cmd#L11) · [Worker cũ](../../../src/gsm/dispatch.py#L17). |

**Cách chọn gói tiếp theo.** Ưu tiên theo rủi ro giao dịch, sau đó theo lỗi có bằng chứng ở C1–C10. Nếu lỗi live cần ưu tiên cao hơn, review lại thứ tự và phụ thuộc trước khi tách một phần độc lập của G04. G01 phải có baseline hợp lệ trước lát cắt kiến trúc đầu tiên. Ca sai đã thực thi đầy đủ trên QA cô lập và đủ proof được giữ trong baseline với kết quả `FAIL`. Nếu phát hiện vi phạm an toàn giao dịch, dừng live liên quan và báo blocker cùng trace trước khi xin phê duyệt gói sau.

### Hạng mục bắt buộc của gói Language Understanding tiếp theo

- Review [prompt](../../../src/agents/gsm_voice_prompt.md), [adapter Groq](../../../src/agents/gsm_voice_understanding.py), [schema và decoder](../../../src/agents/voice_turn_semantics.py) cùng các consumer thực tế. Đối chiếu thứ tự ưu tiên chỉ dẫn, nghĩa của các trường, chỉ dẫn mâu thuẫn, bản vá theo câu, chi tiết legacy lọt vào prompt và quy tắc trùng giữa prompt, schema và validation. Chỉ đề nghị đổi schema hoặc runtime nếu bằng chứng chỉ ra ranh giới hiện có không đủ.
- Soạn ứng viên theo cấu trúc vai trò, mục tiêu, nguyên tắc ngữ nghĩa, ngữ cảnh đầu vào, các chiều ngữ nghĩa, xử lý mơ hồ, ràng buộc, hợp đồng đầu ra và vài ví dụ đối chứng. Ví dụ tập trung vào khác biệt về vai trò, phạm vi, phủ định và yêu cầu sửa để kiểm khả năng khái quát. Mỗi quy tắc phải thuộc đúng lớp. Tránh tích lũy danh sách câu nói riêng lẻ thay cho regex.
- Khóa trước baseline, ca hồi quy, ca giữ riêng và phép chấm. Người review độc lập đối chiếu hai bản cùng kết quả raw, decoder, quyết định downstream và bằng chứng giao dịch. Chạy baseline và ứng viên qua harness G01 với cùng profile, manifest, seed tương đương và quota đã duyệt. Ưu tiên transcript, dùng WAV tại checkpoint voice. Theo dõi lỗi đồng ý sai hoặc bỏ sót, khả năng khái quát, số token đầu vào theo số đo provider hoặc ước lượng có ghi nguồn, và độ trễ trong cùng chế độ. Giữ riêng lỗi provider và thiếu bằng chứng.
- Chỉ thay prompt khi ứng viên qua các gate hồi quy và giao dịch, đáp ứng tiêu chí trên ca giữ riêng, và review độc lập xác nhận đánh đổi dựa trên kết quả. Độ dài và cách trình bày là yếu tố bảo trì. Kết quả eval quyết định việc thay prompt. Giữ prompt và bằng chứng baseline để đối chiếu. Hạng mục này chờ gói được duyệt, bắt đầu bằng [review và blocker G02](2026-11-24-voice-booking-consent-g02-plan.md#review-hậu-triển-khai).

## 2. Quy tắc tổ chức hai nhánh

- **A · Language Understanding** làm prompt, adapter diễn giải và kiểm bằng chứng ngôn ngữ. A khoanh lỗi STT/NLU/ghi đè slot và rà bộ WAV/nhãn ý nghĩa tương ứng.
- **B · Agent Workflow** làm graph, chính sách trạng thái, binding bản đọc và kiểm tác dụng phụ. B khoanh lỗi tại ngữ cảnh, chọn bước, gọi tool, proof và kết quả nghiệp vụ.
- **Orchestrator** chốt hợp đồng dùng chung và điểm ghép. Trước mỗi gói, chốt input/output, fixture hợp đồng, mỗi tệp giao một nhánh và ca live bắt buộc. A phát kết quả giả lập theo hợp đồng cho B test độc lập. B phát context/snapshot và expected actions cho A test. Mỗi lát cắt được ghép một lần tại điểm khởi tạo hiện hành, chạy live rồi review chéo. Thay đổi hợp đồng cần cập nhật đôi fixture và thông báo hai nhánh trước khi ghép.
- **Quyền sở hữu.** Một người phụ trách Voice và Agent Flow, kể cả host, playback, policy và eval. A, B và Orchestrator là vai trò thực thi trong cùng phạm vi. Người còn lại phụ trách frontend và backend dùng chung. Mọi thay đổi backend dùng chung cần thống nhất trước với người phụ trách phần đó. Phụ thuộc UI được trao đổi, `frontend/` giữ nguyên.
- **Sổ theo dõi vòng đời trong mỗi gói.** Ghi theo symbol/đường gọi `tái dùng`, `sửa`, `hợp nhất`, `thay` hoặc `bỏ`. Với đường bị thay, kiểm điểm vào, launcher, cấu hình, test và tương thích trước khi bỏ. Thu hồi phần cũ ngay trong lát cắt đã được chứng minh hoặc ghi phụ thuộc còn mở cùng điều kiện kết thúc. Thành phần mới cần nêu một khoảng trống cụ thể và lý do interface hiện có không đủ. Không duy trì hai đường production có cùng quyền mutate để chuyển đổi. [Tool theo phiên](../../../src/gsm/agent_tools.py#L18) · [Seam graph](../../../src/agents/voice_booking_graph.py#L408).

<a id="engineering-loop"></a>

## 3. Vòng lặp triển khai và giới hạn

### Nghiệm thu G và đánh giá version sản phẩm

- **Hoàn thiện từng G.** Trong lúc phát triển, chọn phép thử phù hợp với lỗi hoặc thay đổi đang xử lý. Khi chốt G, đối chiếu các ca bắt buộc và kết quả nghiệp vụ theo đặc tả của G đó.
- **Nghiệm thu version.** Khi hoàn thiện các G thuộc phạm vi version, chạy lại bộ use case thực tế đã chốt trên cùng một bản tích hợp. Mỗi ca bắt buộc phải đạt kết quả nghiệp vụ, gồm cả các ca cần hỏi lại, dùng dự phòng hoặc tránh tạo booking.
- **Đo chất lượng sản phẩm.** Sau khi version qua bộ use case, dùng chính version đó để đo các chỉ số PRD với bộ mẫu và cách đo có thể đối chiếu qua các version. Lưu bằng chứng nghiệm thu và số liệu sản phẩm theo mục đích đo. [Hướng dẫn eval](../../../eval/README.md#nghiệm-thu-và-đo-chất-lượng-sản-phẩm).

### Phát triển và chốt từng G

1. **Triển khai** một lát cắt có ca hồi quy. Ghi kỳ vọng trước khi chạy và so với baseline trên cùng đầu vào.
2. **Kiểm trong lúc phát triển** bằng fixture, transcript hoặc WAV tùy phần cần xác minh. Chạy đầy đủ gate của lát cắt trên ứng viên tích hợp khi chốt G. Mỗi lần live có call/run ID và artifact riêng. [Gate live](../specs/2026-11-24-voice-booking-dialogue-g01-spec.md#eval-gates).
3. **Phân tích lỗi** theo chặng sai đầu tiên. A xem WAV → transcript → diễn giải. B xem context/binding → policy → tool → DB → TTS/ACK. Ghi liên kết run/turn, expected, actual, tác dụng phụ và giả thuyết đã loại. Nếu hai lớp đang quy lỗi lẫn nhau, tái hiện tại biên bằng transcript thật đã duyệt và kết quả NLU được kiểm soát.
4. **Sửa nguyên nhân gốc**, thêm ca đối chứng đang đúng để chống hồi quy, rồi kiểm lại ca bị ảnh hưởng. Giữ mọi lần lỗi và dùng cùng đầu vào, kết quả mong đợi và điều kiện chấm khi đối chiếu.

| Giới hạn | Cách xử lý |
|---|---|
| Hai vòng sửa và đánh giá cho mỗi lát cắt trước lần triage tiếp theo. Một batch live tối đa 30 phút trước khi kiểm lại môi trường và bằng chứng. | Nếu lần hai vẫn cùng nguyên nhân, Orchestrator báo blocker hoặc đề xuất chia nhỏ gói với trace. Với lỗi ngoài hệ thống có dấu hiệu tạm thời, cho phép một lần chạy lại bằng call mới trong ngân sách. Giữ kết quả lần đầu. |
| Giới hạn G01 là **12 call QA mới, 120 lượt Groq, 600 giây STT và 10.000 ký tự TTS**. Ngưỡng quota/chi phí được owner duyệt thấp hơn luôn ưu tiên. | Runner khóa batch và giữ chỗ cho call, Groq và Google STT/TTS theo ledger dùng chung cả hai chế độ. Giữ một batch cho toàn đợt kể cả lần lỗi. Đường map vẫn theo quota provider và phạm vi call đã duyệt. Chạm ngưỡng hoặc thiếu quota/chi phí đã duyệt thì dừng live và xin quyết định. Các gói sau chốt ngân sách riêng. |
| Thiếu WAV được quyền dùng chỉ chặn phạm vi audio. Thiếu credential, DB QA, trace, mốc nhà cung cấp hoặc review của owner chặn phần đánh giá hay thay đổi phụ thuộc. | Đánh dấu `BLOCKED` hoặc `INCONCLUSIVE` theo đặc tả. Làm phần độc lập có thể kiểm offline. Báo owner dữ kiện thiếu, run đã thực hiện và điều kiện tiếp tục. |
| Có booking trước consent, binding cũ được dùng, sai DB/call, kết quả chưa rõ hoặc dấu hiệu ghi trùng. | Dừng phần live liên quan để bảo toàn bằng chứng. Đọc trạng thái và operation gốc qua quyền QA. Gửi exception cho owner, không gửi thêm booking hoặc dùng khóa mới để thử lại. Checkpoint chưa đạt. |

<a id="g01-plan"></a>

## 4. Kế hoạch chi tiết G01

### G01.1 · Khóa môi trường và nguồn bằng chứng

**Chủ trì** Orchestrator trong phạm vi Voice và Agent Flow. Phối hợp với người phụ trách backend dùng chung nếu cần xác minh DB/schema QA. **Phụ thuộc** quyền provider, DB QA và quyền dùng WAV cho chế độ audio. **Hướng dẫn chạy** `eval/voice/README.md`. Đọc các runbook có sẵn, giữ nguyên cấu hình source và mọi tệp `frontend/`.

- [x] Chọn snapshot runtime và runner. Nếu working tree đang thay đổi, giữ tham chiếu có thể tái dựng bản chạy và hash trong kho QA riêng. Ghi Python, map profile, model/region, wire version, chế độ và manifest. Chốt điều kiện dùng audio, quota và artifact theo [các điều kiện G01](../specs/2026-11-24-voice-booking-dialogue-g01-spec.md#g01-open).
- [x] Xác minh DB QA, seed account/fleet riêng và đủ xe cho các vòng baseline đã đo. Cấu hình loopback riêng, một worker FastAPI với lifespan thật, cap/ledger riêng, `VOICE_FIRST`, caption/trace local. Đăng nhập seed, tạo call `LIVE`, lấy ticket, mở WS và đối chiếu bằng transaction chỉ đọc. Smoke live sớm được lưu, gồm lỗi kết nối provider trước lượt khách.
- [x] Ghi preflight theo mode và danh sách chặng cần bằng chứng. Transcript cần `reference`. Audio cần WAV hợp lệ và quyền gửi tới provider. Phân biệt kiểm cấu hình với kiểm từng phiên chạy. [Runbook tích hợp](../../google-llm-v1/agent-flow.md#chạy-tại-máy-phát-triển).

**Checkpoint E0.** Có profile QA cô lập, vị trí artifact riêng và giới hạn đã xác minh. Transcript có thể chạy khi WAV đang được rà. Audio chỉ chạy khi đã đủ quyền và provider. NLU/workflow chưa đổi.

### G01.2A · Khóa manifest và nhãn kiểm ngôn ngữ

**Chủ trì:** Subagent A. **Tệp sở hữu:** `eval/voice/replay-scenarios.json`. `replay_stt.py` dùng khi chẩn đoán capture. **Phụ thuộc:** E0 và cùng quy ước ca với B. Có thể chuẩn bị nhãn độc lập với mã runner.

- [x] Giữ `happy-path` và `stt-incident`. Thêm `consent-scope` và `route-recovery` với `reference` cho từng lượt. Khóa manifest trước baseline và WAV/hash cho happy path audio. Hai ca mục tiêu chờ WAV riêng. Biến thể C2 nêu điểm đến trước với hai vai trò rõ vẫn ngoài bộ ca đã chạy. [Ma trận G01](../specs/2026-11-24-voice-booking-dialogue-g01-spec.md#case-matrix).
- [x] Kiểm schema, trường bắt buộc theo checkpoint và ID duy nhất. Khai `vehicle_category` cho bản đọc BOOKING và booking đã tạo. Dùng lời hỏi và trạng thái nghiệp vụ làm điều kiện gửi lượt sửa sau mơ hồ. G04 nhận phần khai mã lỗi wire và điều kiện tiếp tục sau lỗi.
- [x] Kiểm preflight manifest. Fixture công khai dùng địa điểm công cộng và tên tệp WAV cục bộ. `reference` điều khiển đầu vào transcript và làm mốc so STT khi chạy audio.

**Checkpoint A1.** B có manifest đã thống nhất để chạy. Phạm vi và yêu cầu chứng cứ từng ca khớp [ma trận G01](../specs/2026-11-24-voice-booking-dialogue-g01-spec.md#case-matrix).

### G01.2B · Runner replay Python và phép kiểm DB

**Chủ trì** Subagent B. **Tệp sở hữu** `eval/voice/voice_replay.py` và test của runner. **Phụ thuộc** E0 và quy ước manifest với A. B có thể dùng fixture JSON nhỏ trước khi WAV sẵn sàng. Chỉ giữ `eval/voice/voice-replay.mjs` khi cần tương thích CLI, dưới dạng wrapper chuyển tiếp khoảng 15 dòng.

- [x] Test offline preflight, thiếu WAV, ghép khung, kiểm loại xe, phân loại lỗi, ngân sách batch và lưu artifact riêng. G04 nhận phần tiếp tục an toàn sau `server.error` và `NOT_EXERCISED` cho biến thể có điều kiện.
- [x] Dùng một engine và một manifest. Với transcript, gửi PCM tổng hợp có tín hiệu qua WS. Tiêm scripted STT trả `reference` và TTS test double qua seam `VoiceHost` cục bộ trong eval. Với audio, gửi PCM từ WAV vào host cấu hình với Google STT/TTS thật. Ở cả hai mode, nhận PCM theo thứ tự tới `server.response.finished` và ACK qua wire sau khi đọc hết, kiểm đúng response ID, epoch và khung cuối. Gắn nhãn riêng STT/TTS/playback mô phỏng, PCM provider thật đến WS và ACK mô phỏng hành vi phát. Không đo thiết bị phát.
- [x] Ghép call/turn/response/epoch/revision khi nguồn có đủ. Đối chiếu lời đáp, REST và DB cho kết quả nghiệp vụ. Dùng trace nội bộ để chẩn đoán và dừng phiên khi gặp `server.error`.
- [x] Dùng psycopg trong cùng runner để kiểm DB theo call UUID từ REST/WS và DSN QA `GSM_VOICE_EVAL_QA_DB_DSN` và transaction đối chiếu chỉ đọc. Xuất JSON tối thiểu về call, số booking, trạng thái và chuỗi proof ở [kiến trúc G01](../specs/2026-11-24-voice-booking-dialogue-g01-spec.md#g01-architecture). Kiểm call trước lượt đầu. Đếm trước consent và sau khi call ổn định hoặc kết thúc, kể cả ca âm tính có nguy cơ commit muộn. Sai DB/call thì dừng. Thiếu proof không được tính như ca đã thực thi đầy đủ.
- [x] Chạy suite Python của runner và ghi lệnh thực tế trong `eval/voice/README.md`. Chuẩn bị artifact riêng từng lượt chạy, tách số liệu chia sẻ khỏi lời nói, đếm mức dùng theo chế độ và lưu `FAIL` cho lỗi thật.

**Checkpoint B1 · Harness sẵn sàng.** Runner chạy được bằng fixture, kiểm đối chiếu REST/WS/DB và phát hiện replay dở. Số ID qua wire là tín hiệu bổ sung. Số booking lấy từ DB. B1 xác nhận phép đo sẵn sàng, chưa chấm hành vi sản phẩm.

### G01.3 · Ghép manifest, chạy baseline và review

**Chủ trì:** Orchestrator. A phụ trách transcript/ý nghĩa, B phụ trách tool/binding/kết quả. **Phụ thuộc:** A1, B1, E0. **Tệp:** hoàn tất hướng dẫn trong `eval/voice/README.md`; artifact baseline lưu ngoài Git.

- [x] Chạy preflight theo chế độ và lưu smoke sớm. Chạy happy path trong QA với quyền ghi booking tường minh. Ghi provider đã gọi và cache theo trace, kiểm Google STT/TTS thật cho happy path audio.
- [x] Chạy hai vòng transcript theo [gate G01](../specs/2026-11-24-voice-booking-dialogue-g01-spec.md#eval-gates). Mỗi vòng có ba ca chính và biến thể đủ điều kiện, cùng snapshot/manifest và seed/fleet tương đương. Chạy audio riêng khi quyền và WAV đã khóa. Kết thúc từng call qua API hiện có. Giữ mọi lượt lỗi để đo và chẩn đoán.
- [x] Review chéo chặng sai, booking zero/one, kết quả âm tính và quỹ đạo phục hồi. Giữ ca `FAIL` trong baseline và đưa happy path V2 vào gate hồi quy bắt buộc của G02.
- [ ] G02 chờ phê duyệt riêng. QA chốt ngưỡng chất lượng và latency theo R7 trước khi dùng để chấm ứng viên.

**Checkpoint G01 · Baseline hợp lệ.** Kết quả có thể tái lập từ snapshot, manifest, cấu hình và WAV nếu chạy audio. Ca `FAIL` đầy đủ chứng cứ vẫn là baseline hợp lệ, còn gate sản phẩm cần ca đạt ở đúng phạm vi quy định. Blocker an toàn và phê duyệt G02 được theo dõi riêng. NLU/Workflow chưa đổi.

<a id="ket-qua-g01"></a>

### Kết quả G01 · 24/11/2026

- Một runner backend cho cả transcript và audio, dùng manifest chung và đối chiếu số hàng booking tại PostgreSQL QA. Hai ca mới có transcript. Preflight WAV của `happy-path` đạt, WAV cho `route-recovery` và `consent-scope` còn chờ. Kiểm offline qua 110 test, 1 skip và 19 subtest. Kiểm thêm hai test WebSocket/DB trên schema riêng, cùng một test CLI tương thích Node.
- Runtime ở `1c158ea`. Bản runner/manifest đã chạy nằm trong `.venv/g01-qa/results/snapshot-1c158ea`. Trace mẫu và ledger lưu cùng đợt QA ngoài Git. Hai vòng transcript dùng fleet mô phỏng tương đương. Bổ sung một xe QA cùng tham số seed giữa hai vòng để bù xe đã phân bổ ở vòng 1, giữ nguyên booking đã tạo.
- Smoke sớm qua REST và WebSocket, Google TTS chưa kết nối được từ lượt thử sandbox. Happy path transcript chạy lại qua mạng đạt. Một lượt `consent-scope` trước baseline lỗi ở chặng parse của Groq, DB vẫn 0. Giữ các lượt này riêng với baseline đã khóa mã và manifest.
- Runner kiểm `clarification` rồi kiểm câu nêu lại tuyến trong cùng call. Phục hồi qua lỗi wire và `NOT_EXERCISED` chuyển sang G04. Ca C2 thuần, nêu điểm đến trước nhưng cả hai vai trò rõ, chưa được thực thi.
- Hai vòng transcript, mỗi vòng ba ca cùng hash runtime/runner/manifest. Vòng 1 đạt 3/3. Vòng 2 đạt 2/3. Hai ca âm tính giữ 0 booking ở cả hai vòng. Happy path vòng 1 giữ 0 trước consent và tạo đúng 1 booking ô tô `SIMULATED`, khớp mã qua DB/REST/WS. Vòng 2 dừng sau khi agent đọc lại xác nhận và DB vẫn 0. Giữ ca này trong baseline với `VALID / FAIL`.
- Ở happy path vòng 2, Groq trả HTTP 200. Graph ghi `BOOK.CONFIRM` và có receipt của bản đọc. Gate ghi `changed_vehicle=true`, `eligible=false`. Workflow xem `vehicle` hoặc `option_id` khác null như đổi xe. Trace hiện có chưa cho biết trường nào được điền. G02 cần kiểm hợp đồng phân biệt xe được nhắc lại từ ngữ cảnh với đề nghị thay đổi xe ở lượt hiện tại. Chưa có sửa runtime. [Gate consent](../../../src/agents/voice_booking_graph.py#L906).
- Happy path WAV đạt 1/1. Có 4 lượt Google STT `chirp_3` vùng `us` và 5 lượt Google TTS Chirp 3 HD thành công, gồm lời chào. Backend gửi PCM đủ qua WebSocket và nhận ACK mô phỏng thiết bị. DB có 0 booking trước consent và đúng 1 booking ô tô `CONFIRMED`/`SIMULATED` sau consent, khớp REST/WS. Hai ca mục tiêu vẫn chờ WAV riêng.
- Cả 12 call QA, gồm smoke và lần lỗi, đã kết thúc. Baseline của ba ca transcript hợp lệ ở hai vòng. Gate sản phẩm còn mở vì happy path transcript vòng 2 thất bại và chưa có WAV cho hai ca mục tiêu.

### Chốt harness sau review

- [x] Kiểm offline schema, loại xe, phân loại bằng chứng, ngân sách và vùng lưu riêng. 36 test Python và 1 test CLI Node đạt. Truy vấn chỉ đọc xác nhận hai booking đã tạo thuộc `CAR` và happy path transcript V2 vẫn có 0 booking. Artifact và snapshot baseline tại `.venv/g01-qa/results/` giữ nguyên. Bản chốt harness dùng schema báo cáo `2.1`, đã kiểm offline và chưa có lượt live riêng.
- [x] Giữ `final-2-happy-path-*.private.json` ở `VALID / FAIL`. G02 phải chạy lại `happy-path` transcript với bốn lượt gốc và chạy fixture model điền loại xe hoặc phương án ở lượt chỉ đồng ý. Kỳ vọng giữ đúng phương án đã đọc, có 0 booking trước consent và đúng 1 booking `CAR` sau consent hợp lệ. Ca đồng ý sai phạm vi vẫn có 0 booking.
- Chuyển phục hồi `server.error` sang G04. Xem xét refactor rộng khi có nhu cầu cụ thể. Bổ sung coverage audio khi có WAV phù hợp.

### Phân loại mã trong G01

| Xử lý | Phần áp dụng |
|---|---|
| **Tái dùng** | Manifest và `reference`, mẫu preflight, direct STT, trace, test host PostgreSQL, seam STT/TTS và `must`/`must_not` từ template. |
| **Thay** | Đường chạy Chromium bằng client REST/WS trong runner Python. Thay ghép chỉ theo speaker và suy số booking từ WS bằng kiểm binding và DB. Node chỉ chuyển tiếp tham số CLI. |
| **Bổ sung trong runner** | Mode transcript và audio cùng engine, doubles cục bộ trong eval, phép đọc DB theo call và artifact có nhãn bằng chứng đúng chế độ. |
| **Giữ phạm vi riêng** | Fixture offline, prototype SQLite và chat template tiếp tục phục vụ nhu cầu tương ứng. G01 giữ nguyên prompt, route checker, graph, host production, contract và cơ chế giao dịch. |

## 5. Quyết định còn mở theo roadmap

| ID | Quyết định phải review ở gói liên quan |
|---|---|
| **R1 · G04** | Dừng đề nghị ảnh hưởng thế nào tới confirmation của nút, tuyến được giữ và cuộc đua với giao dịch đã bắt đầu. |
| **R2 · G03/G04** | Lượt có cả đặt xe và hỏi giá ưu tiên bước nào, giá tham khảo chuyển thành draft thế nào và cách giữ đúng contract hiện hành. |
| **R3 · G02** | Phạm vi cách nói đồng ý, tiêu chí phân biệt duyệt địa chỉ/giá với đặt xe và ma sát hỏi lại theo số liệu baseline. |
| **R4 · G03** | Bằng chứng danh sách đã đọc và cách xử lý khi không có ACK, khách ngắt phát hoặc chọn theo tên. |
| **R5 · G03/G04** | Khi nào được giữ đầu tuyến đã chốt, kiểm lại candidate hết hạn theo provider ra sao và bước nào phải hỏi lại. |
| **R6 · G04** | Nhịp đối soát, điều kiện xử lý operation chưa rõ/gửi lại và dữ liệu tối thiểu qua reconnect. |
| **R7 · G01/G02** | Ngưỡng chất lượng, latency và chi phí sau baseline, quota được phép và phạm vi live. Các bất biến giao dịch giữ gate theo từng ca. |
| **R8 · G04** | Khi nào tự phát lại tóm tắt chưa ACK và khi nào chờ khách yêu cầu để tránh lặp. |

G01 chỉ chốt các điều kiện đo và gate mở gói tiếp theo. Các mục R1–R8 không tự trở thành quyết định triển khai khi tài liệu này được review.

## 6. G03 · Thiết kế và triển khai

Snapshot `9034905` tái hiện ba lỗi khi model đã trả đúng các trường đầu vào. Nêu điểm đến trước làm mất điểm đón, vế hỏi giá bị nối vào truy vấn điểm đến, và câu tự sửa điểm đến bị bỏ cả hai trường. Fixture graph còn chọn ứng viên theo số khi chưa ACK danh sách. Baseline offline đạt 211 test và 105 subtest, với một test bỏ qua. [Bộ kiểm vai trò hiện tại](../../../src/agents/route_slot_checker.py#L155).

- Dùng thao tác `KEEP`, `SET`, `SELECT` hoặc `UNCLEAR` cho từng vai trò địa chỉ. `SET` lấy truy vấn sạch ngay trong đoạn lời khách có căn cứ. `SELECT` giữ số hoặc tên mà khách thực sự nói, để workflow đối chiếu ID từ danh sách. Khống chế lỗi của từng trường để xử lý phần rõ và hỏi lại đúng chỗ. Tiếp tục dùng hợp đồng consent và xe từ G02.
- R2 tiếp tục luồng đặt khi khách đã yêu cầu đặt rõ và hỏi thêm giá. Agent thu thập đủ dữ liệu, báo giá rồi xin xác nhận ở lượt riêng. Luồng chỉ hỏi giá tiếp tục dùng ước tính đọc riêng. Lời đồng ý phụ thuộc vào giá giữ guard của G02. Vòng đời qua lại giữa hỏi giá và đề nghị đặt thuộc G04.
- R4 dùng ACK phát hết của đúng danh sách cho cả `BOOK` và `FARE`. Ràng thứ tự, ID, vai trò, revision, epoch và hạn của tập ứng viên. Số và tên cùng xuất hiện phải chỉ cùng một ứng viên, kể cả khi model chỉ trích một phần lời nói. Lựa chọn sai hoặc hết hiệu lực dẫn tới câu hỏi lại. Tra địa chỉ mới cần lời cung cấp địa chỉ có căn cứ. Danh sách dùng proof cục bộ của voice, không cấp receipt giao dịch hoặc đổi hành vi `server.input.confirmation`.
- R5 chỉ giữ đầu tuyến còn hiệu lực và còn đúng ID. Khi một đầu hết hạn hoặc VietMap trả nhãn trùng với các vị trí khác nhau, yêu cầu chi tiết đầu đó. Giữ trạng thái cần làm rõ qua lượt tiếp theo để câu đồng ý chung không lấy lại địa chỉ cũ. Dùng revision trả từ mỗi thao tác để chặn việc lượt thoại ghi đè thay đổi từ màn hình chen giữa hai thao tác.

| Ca | Bằng chứng cần kiểm |
|---|---|
| C1–C2 · Hai địa chỉ và điểm đến trước | Đúng vai trò của từng ứng viên. Mỗi lần lookup nhận đúng tên địa điểm. Đủ hai điểm trước báo giá. |
| C1 · Có vế hỏi giá | Quy trình theo R2. Truy vấn địa chỉ tách khỏi vế hỏi giá. Trạng thái `FARE` không tạo booking. |
| C3 · Tự sửa hoặc thêm một đầu | Áp dụng phần cuối có căn cứ. Giữ ID và hạn còn hiệu lực của đầu không đổi. Báo giá cũ mất hiệu lực khi địa chỉ đổi. |
| C5 · Chọn theo số, tên hoặc ghép với sửa đầu kia | Chỉ dùng danh sách đã phát và ACK. Chọn theo số kèm tên phải khớp. Một thao tác đúng có thể tiếp tục khi đầu kia cần làm rõ. |
| C6 · Không rõ, trùng nhãn hoặc danh sách cũ | Hỏi chi tiết đúng đầu còn vướng. Fixture kiểm ACK sai, lời nói chen ngang, ứng viên hết hạn, đầu không đổi và revision chen giữa hai thao tác. |
| Hồi quy G02 | Giữ điều kiện consent, xác nhận tuyến, idempotency và happy path theo bản tích hợp. |

Phân công dự kiến theo tệp. Nhánh diễn giải phụ trách prompt, adapter, decoder và fixture raw. Nhánh workflow phụ trách graph, host và các test trạng thái. Orchestrator ghép, giữ manifest và nghiệm thu. Reviewer độc lập kiểm cả điểm ghép cùng các đường G02 đang dùng. Kết quả review và hạn mức QA live được ghi trước khi chốt.

Review độc lập yêu cầu runner kiểm ACK qua dấu vết host, danh sách đúng thứ tự và ứng viên thực tế được chọn. Bổ sung bằng chứng đầu tuyến đang giữ và số lần lookup. Ở fixture tiêm nhãn đồng ý sai của G02, vô hiệu thao tác địa chỉ để phép thử vẫn đi tới guard consent.

### Kết quả triển khai G03

- Nhánh diễn giải đã ghép schema, prompt và decoder. Workflow dùng chung resolver danh sách cho `BOOK` và `FARE`. Review độc lập đã tái hiện rồi kiểm lại chặn đảo vai trò, phủ định, chọn ở revision cũ, và readback đề nghị cũ khi còn địa chỉ chưa rõ.
- Fixture `g03-offline-fixture-3dbe4fa4` đạt 5/5 ca trên runtime `8d86dde71e18` qua REST, WebSocket và PostgreSQL cô lập. Các lượt xác minh dùng Groq, VietMap, STT và TTS mô phỏng, ghi 0 booking và không gọi provider. Bằng chứng riêng ở ngoài Git.
- Preflight đã sẵn sàng cho 5 ca G03 và 6 hồi quy G02. Môi trường QA live có ba xe `ECO` đủ tầm cho tuyến đối chứng.

[Manifest G03 và G02](../../../eval/voice/replay-scenarios.json) · [Giao thức QA replay](../../../eval/voice/README.md).

### QA live G03

- Đợt đầu dùng đúng 11 lượt gọi trên PostgreSQL QA. Schema tại `8d86dde71e18` bị Groq trả `json_validate_failed` vì câu trả lời sinh đối tượng trong hai trường địa chỉ cũ. Bỏ các trường địa chỉ trùng giúp nhận HTTP 200 trên `c5d38cf75e1f`. Ba ca sau đó dừng vì model bỏ trống bằng chứng chung, dù trả được bằng chứng theo địa chỉ. Bản `ab54ca9f2138` yêu cầu trường bằng chứng riêng và qua bước đối chiếu lời khách.
- Trên `ab54ca9f2138`, 1/5 ca G03 đạt trọn ca. Đặt xe kèm hỏi giá và trùng nhãn đều qua lượt đầu, rồi cùng ca tự sửa vướng HTTP 400 do giá trị ngoài enum `vehicle`. Ca C5 đã gửi đúng truy vấn nhưng VietMap không trả ứng viên điểm đón đủ độ liên quan cho `Bến xe`. Bằng chứng chọn số trên danh sách đã phát vẫn có trong fixture offline. Ca WAV G02 dừng ở bước đọc tuyến trên ứng viên trước. Hồi quy G02 còn phải chạy trên bản cuối.
- Đối soát PostgreSQL đọc riêng xác nhận 11 call `ENDED`, 0 booking. Ledger ghi 16/72 lượt Groq, 5/90 giây STT và 73/2.000 ký tự TTS. Báo cáo từng fingerprint và bằng chứng gốc nằm trong thư mục QA riêng.
- Ứng viên `947b203446ff` dùng `vehicle_update` cho loại xe ở cả luồng đặt và hỏi giá. Hỏi giá chỉ áp dụng loại xe từ diễn giải đã qua kiểm lời khách. Bộ kiểm offline đạt 387 test và 117 subtest, với một ca live opt-in bỏ qua. Bước nghiệm thu còn lại cần một địa danh công cộng mà VietMap trả hai nhãn phân biệt được cho C5 và một lượt chạy lại 5 ca G03 cùng 6 hồi quy G02 trên cùng ứng viên.

- Review chéo tái hiện câu đổi từ giá ô tô sang xe máy bị giữ ở ô tô khi model gán bằng chứng consent sai. FARE nay kiểm riêng `vehicle_update` của diễn giải đã qua kiểm lời khách. Replay đối chiếu loại xe đã lọc và tất cả phương án báo giá. G02 tiếp tục xác minh consent bằng verifier riêng.
- Replay C5 kiểm dependency và truy vấn trước khi đợi ACK. Tập ứng viên không đủ phân biệt là điều kiện ca chưa thỏa. Từ chối số hợp lệ sau ACK là lỗi hành vi khi agent đã đáp nhưng không đọc lại tuyến. Bằng chứng đến từ ACK của host và ID trong bản đọc tuyến.
- Preflight bản đồ với VietMap thật trả hai nhãn đọc phân biệt được cho `Đường Trần Phú Hà Nội` bằng đúng bộ lọc của voice. Manifest giữ kỳ vọng từ chối tên ngoài danh sách rồi cho chọn số hai. Hai ca C5 và chỉ hỏi giá đạt qua REST, WebSocket và PostgreSQL trên `111acc38449a` với provider mô phỏng, ghi 0 booking. Bộ kiểm offline đạt 395 test và 117 subtest, với một ca live opt-in bỏ qua. Bản này đi vào đợt live thứ hai.

#### Đợt live thứ hai và sửa prompt

- Bản `111acc38449a` đạt 3/5 ca G03 gồm đọc tuyến và báo giá khi vừa đặt vừa hỏi giá, chọn đúng ứng viên số hai sau ACK, và hỏi lại điểm đón trùng nhãn. Ca tự sửa chưa được chấm do Groq HTTP 429. Ca chỉ hỏi giá có bộ lọc loại xe rỗng dù VietMap trả được các phương án ô tô.
- G02 đạt happy path WAV với đúng một booking mô phỏng sau xác nhận, khớp WebSocket, REST và PostgreSQL. Năm ca transcript cùng dừng ở câu mở đầu vì diễn giải trả đúng truy vấn điểm đến nhưng đoạn bằng chứng đi kèm không xuất hiện nguyên văn. Các lượt kiểm consent phía sau chưa chạy. PostgreSQL đối soát cộng dồn 22 cuộc gọi đã kết thúc và một booking.
- Review chéo xác nhận Groq trả `KEEP` cho câu chỉ hỏi giá ô tô và guard địa chỉ đã từ chối đúng đoạn bị model chép sai. Prompt `f7c7bf9e171e` bổ sung ví dụ dùng đúng cụm sát địa danh và `SET` cho loại xe đã nêu trong luồng hỏi giá. Hai probe Groq trực tiếp qua decoder đạt với đúng các câu lỗi. Đây là kiểm diễn giải, còn replay đầu-cuối trên prompt mới là điều kiện đóng G03.
- Trước đợt tiếp theo, ledger cộng dồn 40 lượt Groq, 16 giây STT và 845 ký tự TTS. Trần bổ sung đã duyệt là 33 cuộc gọi, 100 lượt Groq, 90 giây STT và 2.000 ký tự TTS tính cả các đợt.

#### Đợt live trên prompt đã sửa

- Runtime `f7c7bf9e171e` và manifest `d200d0a9e893` đạt 5/5 ca G03 qua Groq, VietMap, REST, WebSocket và PostgreSQL QA. Cả năm ca có 0 booking. Ca hỏi giá lọc đúng ô tô, ca chọn theo số chọn đúng ứng viên thứ hai trong danh sách đã ACK và ca tự sửa giữ nguyên điểm đến.
- Happy path WAV qua đọc tuyến và xác nhận tuyến, sau đó nhận `INPUT_TIMEOUT` ở lượt chọn xe trước STT. Ca này giữ `NOT_EVALUATED`. Kiểm riêng PostgreSQL xác nhận phiên WAV có 0 booking. Đóng phiên qua REST và đối chiếu `ENDED`. Sau khi kiểm lại môi trường, fingerprint và năm ca đã đạt, tiếp tục hồi quy transcript trong khung QA mới trên cùng ledger.
- Ba hồi quy G02 đạt gồm `booking-route-slots-edit-reversed`, `booking-passive-handoff` và `booking-false-affirms-rejection-condition`. Verifier từ chối ba lượt gán nhãn đồng ý sai đã chạy, với 0 booking tại các lượt đó. `booking-false-affirms` qua lượt chỉ đồng ý loại xe rồi dừng khi Groq không trả phản hồi dùng được ở câu “Có”. `booking-false-affirms-route-fare` dừng ở lượt kiểm thứ nhất do HTTP 429. Hai ca giữ `NOT_EVALUATED`.
- Đối soát đọc riêng xác nhận 8/11 ca đạt trên cùng runtime và manifest. Cả 11 phiên của đợt này đều `ENDED` với 0 booking. Cộng dồn ba đợt có 33 cuộc gọi đã kết thúc, một booking mô phỏng từ happy path WAV trên `111acc38449a`, và 78 lượt Groq, 23 giây STT, 1.358 ký tự TTS. G03 chờ ba hồi quy G02 còn thiếu trên `f7c7bf9e171e`.
- Chạy lại ba ca thiếu với phiên QA mới trên đúng `f7c7bf9e171e` và cùng manifest. Hai ca transcript đạt. Cả năm lượt đồng ý sai trên các ca đã đạt nhận bốn `DENY` và một `UNCERTAIN`. Chỉ ca dương tính đặt xe sau câu “Có”, với đúng một booking ô tô mô phỏng khớp PostgreSQL, REST và WebSocket. Ca WAV dùng bộ bốn tệp không đổi, qua hai lượt đầu rồi Google STT trả 503 `ServiceUnavailable` ở lượt chọn xe. Ca kết thúc với 0 booking và giữ `NOT_EVALUATED`.
- Kết quả trên một runtime là 10/11 ca duy nhất. PostgreSQL xác nhận 36 phiên đã kết thúc và hai booking mô phỏng cộng dồn, gồm một từ runtime trước. Ledger cộng dồn 94 lượt Groq, 32 giây STT và 1.871 ký tự TTS. Còn thiếu happy path WAV trên runtime cuối.

#### Nghiệm thu G03

- Hai lượt WAV cuối dùng cùng bốn tệp, runtime `f7c7bf9e171e`, manifest `d200d0a9e893` và cấu hình QA. Lượt đầu qua ba RPC STT rồi dừng khi Groq không trả phản hồi ở bước chọn xe, với 0 booking. Lượt dùng khóa dự phòng đạt cả bốn lượt lời khách qua Google STT và năm RPC TTS. Replay gửi ACK phát mô phỏng sau khi kiểm khung PCM.
- **11/11 ca duy nhất đạt qua 16 lần chạy trên cùng bản.** Hai ca dương tính mỗi ca ghi đúng một booking ô tô mô phỏng sau lượt đồng ý, với chuỗi sự kiện phát đề nghị, lời đồng ý và booking khớp PostgreSQL, REST và WebSocket. Năm lượt đồng ý sai nhận bốn `DENY` và một `UNCERTAIN`, với 0 booking trước lượt đồng ý hợp lệ.
- PostgreSQL đối soát 38 phiên đã kết thúc ở tất cả các đợt và ba booking mô phỏng, gồm một từ bản trước. Ledger cộng dồn 102/105 Groq, 52/90 giây STT và 3.240/3.300 ký tự TTS. Giữ các lần gián đoạn cùng kết quả gốc trong hồ sơ QA riêng. Reviewer độc lập đối chiếu đủ điều kiện đóng G03.

## 7. G04 · Phục hồi gián đoạn thu âm

Lát cắt C10 kiểm hành vi đã có trong PRD và hợp đồng voice. Trong ca transcript riêng, chốt tuyến, giữ báo giá `READY`, rồi gửi một đoạn PCM ngắn và để hết hạn trước commit. Gắn lỗi `INPUT_TIMEOUT` với đúng `turn_id` bằng trace timeout và độ dài đã thu. Không có final hoặc booking ở lượt dở. Gửi lại câu chọn xe với ID mới trên cùng WebSocket. Kiểm bản đọc BOOKING mới đã ACK dùng cùng báo giá và 0 booking.

- Orchestrator phụ trách manifest, schema và runner trong `eval/voice/`. Reviewer độc lập đối chiếu binding, trạng thái REST/PostgreSQL và hồi quy G02/G03. Checkpoint riêng chỉ thử timeout sau bước báo giá và trước lượt xác nhận đọc lại. Các lỗi ngoài ca khai báo tiếp tục theo cách chấm hiện hành.
- Viết test sai khung, sai lời hướng dẫn phục hồi, sai turn và thay đổi trạng thái khi timeout. Sau đó chạy fixture REST/WebSocket/PostgreSQL trên cùng call rồi chạy transcript QA với Groq và VietMap thật. Mốc C10 này giữ G04 mở cho các tình huống hết hạn báo giá, vòng đời đề nghị, reconnect và đối soát giao dịch.

Fixture và ca transcript live đều đạt tại `41ccd9098d71`. Xác nhận đúng 240 ms PCM hết hạn, không ghi final cho ID lỗi vào PostgreSQL và báo giá không đổi. Lượt mới chọn đúng ID của ECO, nhận xác nhận `PENDING` khớp quote, revision và hash bản đọc, với 0 booking. Review độc lập kiểm cả trường hợp mất báo giá cùng ID và lựa chọn sai loại. Bộ kiểm đạt 402 test và 117 subtest, với một ca live opt-in bỏ qua.

Lần khởi động đầu dừng trước khi mở call hoặc gọi provider vì cấu hình Google không chấp nhận 0. Runner giữ hạn mức Google của transcript bằng 0 và dùng cấu hình dương tối thiểu để tạo adapter trước khi thay bằng mô phỏng. Đợt live đầu tới timeout rồi gặp Groq HTTP 429 ở lượt nói lại. Lượt kế tiếp đạt cả bốn mốc với 3 HTTP 200. Hai cuộc gọi live kết thúc, dùng tổng cộng 6 lượt Groq, 0 Google STT/TTS và 0 booking. C10 transcript kiểm phục hồi cùng socket và còn tách khỏi các ca WAV, reconnect và giao dịch chưa rõ của toàn bộ G04.

- C10 chạy lại đạt bốn mốc trên `2cee1a869d6f` với Groq và VietMap thật. Ba lượt Groq đều HTTP 200. PostgreSQL có 0 booking ở cả bốn mốc. Google STT/TTS dùng mô phỏng. Hồi quy happy path WAV chờ xác nhận dùng bản thu với provider âm thanh theo quyết định auto-review.

### C4 · Lấy lại giá và phương án

- Bảo toàn tuyến đã xác nhận khi lấy giá mới. Báo rõ giá đã hết hạn hoặc xe không còn. Sau lỗi tạo booking xác định, voice ngừng đọc báo giá thất bại và cả đề nghị mới trỏ về cùng báo giá đó. Ngữ cảnh `REQUOTE` xác định câu “Có” là đồng ý lấy giá, cần một bản đọc mới đã ACK và lượt đồng ý đặt riêng để tạo booking. Lỗi kết quả giao dịch chưa rõ tiếp tục đối soát bằng khóa gốc.
- Review độc lập tái hiện báo giá hết hạn trong lúc diễn giải và câu chưa rõ dẫn đến gọi lấy giá mới. Guard đặt ngay nhánh thực hiện `quote_ride`. Nếu lần đọc trả 404 và snapshot đã có báo giá mới cùng revision, voice đọc phương án hiện hành, giữ đề nghị desktop. Marker báo giá lỗi thuộc phiên graph đang sống, còn reconnect thuộc R6.
- Đã duyệt giới hạn thay đổi giao dịch báo giá dùng chung. Tool voice truyền ID báo giá ở snapshot đã kiểm, kể cả `null`. Backend so ID trước khi gọi bản đồ và dưới khóa trước khi ghi. Khi desktop đã ghi báo giá mới, voice đọc một lần và chỉ báo các phương án đang còn hiệu lực. Nếu cả hai lời gọi có cùng key và nội dung, lớp idempotency ưu tiên trả kết quả đã ghi. Điều kiện này bảo vệ việc đổi báo giá. Vòng đời confirmation mới trên cùng báo giá thuộc quyết định riêng.
- Trên `061cf67ddfea`, ca hết hạn transcript qua Groq, VietMap, REST, WebSocket và PostgreSQL QA đạt. Sau khi bản đọc cũ đã ACK, fixture chỉnh hạn của đúng báo giá thuộc cuộc gọi QA. Agent báo hết hạn, giữ tuyến, lấy báo giá mới, vô hiệu xác nhận cũ và đọc đề nghị mới có ACK. Ca dùng 5 lượt Groq, 0 Google STT/TTS, 0 lượt xác minh đồng ý đặt và 0 booking.
- Cùng bản, fixture hết xe qua REST, WebSocket và PostgreSQL dùng provider mô phỏng và trả lỗi tại bước phân xe của giao dịch thật. PostgreSQL xác nhận rollback và 0 booking. Khách đồng ý lấy giá mới, nghe và ACK bản đọc gắn với báo giá mới. Hồi quy C10 cùng bản đạt bốn mốc qua REST, WebSocket và PostgreSQL với provider mô phỏng, 0 booking.
- Suite API và replay trên PostgreSQL cô lập đạt 572 test, 117 subtest và 16 mục bỏ qua trước chỉnh sửa cuối của lát cắt C4 đầu tiên. Bộ graph và consent chạy lại sau chỉnh sửa đó đạt 145 test và 107 subtest.
- Trên `46696cb8c4b4`, bốn fixture PostgreSQL giữ báo giá và confirmation desktop ở cùng revision, từ snapshot chưa có giá hoặc có giá hết hạn, với desktop ghi trước hoặc trong lúc voice tính tuyến. Ca cùng key trả hai kết quả giống nhau và chỉ tính tuyến một lần cho mỗi chế độ. Reviewer độc lập kiểm lại thứ tự khóa, đường replay và phản hồi khi snapshot đổi thêm lần nữa.

### C7 và C9 · Hỏi giá và đối soát

- C7 dùng loại xe trong `vehicle_update` làm bộ lọc ước tính khi diễn giải hợp lệ và lời khách chỉ hỏi giá. Fixture PostgreSQL kiểm hợp đồng draft giữ nguyên sau khi đề nghị đã ACK. Test graph kiểm câu “Có” bị gán sai scope, lượt yêu cầu đặt trở lại, bản đọc và ACK mới, rồi mới xác nhận.
- Hai lượt C7 transcript trên `dcafd41ccef6` dừng vì Groq HTTP 429, lần đầu ở câu chỉ hỏi giá và lần sau ở câu đưa tuyến. Cả hai đóng call với 0 booking và chưa chấm kết quả live. Kết quả fixture PostgreSQL vẫn đạt.
- Với khóa Groq dự phòng mới, lượt hỏi giá một tuyến khác nhận bốn HTTP 200, nhưng VietMap không trả ứng viên điểm đón phù hợp. Lượt kế tiếp hỏi giá ô tô trên tuyến đã xác nhận để kiểm riêng chuyển mục đích. Trên `dcafd41ccef6`, năm HTTP 200 và năm mốc đạt. Ước tính chỉ dùng `CAR`, snapshot draft, quote và confirmation giữ nguyên. Câu “Có” sau khi hỏi giá không tái lập bản đọc đặt chuyến. Hai call đều kết thúc với 0 booking.
- C9 chạy lỗi trước commit và mất phản hồi sau commit qua nghiệp vụ PostgreSQL thật với provider mô phỏng. Ca đầu xác nhận rollback và không có operation, rồi lấy ACK mới và thử lại bằng cùng key. Ca sau lần đối soát đầu chưa kết nối được, lượt hỏi trạng thái dùng lại key và trả đúng mã booking đã ghi. Mỗi ca có đúng một booking sau khi hoàn tất.
- Reviewer tái hiện đóng socket xóa khóa của operation chưa rõ kết quả. Snapshot nhận ra booking đã ghi, còn trạng thái `PENDING` hoặc operation trả `404` chưa đủ để kết luận thất bại. Graph giữ riêng khóa theo khách và cuộc gọi, bỏ toàn bộ proof cũ và đọc kết quả trước các thao tác đặt mới. Phục hồi trong cùng tiến trình dùng tối đa 128 khóa đang chờ. Tiến trình khởi động lại, chuyển worker hoặc mục đã bị loại khỏi bộ nhớ cần bằng chứng bền vững để khôi phục khóa gốc.
- Trên `2cee1a869d6f`, hai biến thể WebSocket với PostgreSQL QA đạt. Ca mất kết quả mở ticket mới, bỏ ACK của socket cũ, gọi đối soát đúng key một lần và đọc cùng mã chuyến có trong DB. PostgreSQL có đúng một booking. Test graph kiểm cả reconnect giữ nguyên epoch và epoch thay đổi. Reviewer độc lập kiểm ràng buộc khách/cuộc gọi và phạm vi bộ nhớ.

### R1 · Dừng cùng đề nghị trên voice và desktop

- Khi từ chối rõ và đề nghị đang chờ, voice vô hiệu đúng confirmation hiện hành. Giữ tuyến và báo giá còn hạn. Desktop nhận `server.state.updated`, đọc lại snapshot và bỏ nút gắn với confirmation cũ. Nếu nút đã gửi trước và booking được ghi, voice đọc mã ghi nhận. Nếu desktop vừa tạo confirmation khác, câu dừng gắn với ID cũ giữ nguyên đề nghị mới.
- Câu “Không” và từ chối một chuyến cụ thể yêu cầu ACK đúng bản đọc. Lệnh rõ nghĩa dừng toàn yêu cầu được xử lý với đề nghị hiện hành dù chưa nghe hết. Giữ dấu ngăn mệnh đề để phân biệt “Không, đặt xe” với “Không đặt xe”. Từ chối một loại xe, câu hỏi, lời được thuật lại và việc yêu cầu chờ giữ trạng thái xác nhận.
- Giao dịch kiểm khách, call, epoch, revision, confirmation ID, quote ID và summary hash. Chỉ confirmation `PENDING` bị vô hiệu. Nút gửi từ snapshot cũ sau lời dừng nhận `409 STALE_CONTEXT` theo lỗi đồng bộ đã có. Giữ nguyên REST và giao thức WebSocket. Browser Chromium trên PostgreSQL với provider mô phỏng xác nhận nút đã hiện và bấm được, sau đó biến mất và màn hình trở về các phương án còn hiệu lực với 0 booking.
- Trên `dcafd41ccef6`, R1 transcript đạt năm mốc với Groq và VietMap thật, 4 HTTP 200 và 0 Google STT/TTS. Sau khi xác nhận đã có cả bản đọc ACK và receipt desktop, khách từ chối rõ. PostgreSQL giữ tuyến và quote `READY`, vô hiệu confirmation, phát sự kiện đồng bộ và ghi 0 booking khi nút cũ được gửi lại.

### Nghiệm thu WAV · C10 và đặt chuyến

- `dcafd41ccef6` đạt 5/5 mốc trên PostgreSQL QA mới với Google STT/TTS, Groq và VietMap thật. Bốn WAV đã duyệt chạy qua happy path. Lượt chạy chèn khung PCM tổng hợp 240 ms sau mốc báo giá, để hết hạn trước commit. Runner xác nhận không có lượt final hoặc booking từ khung dở. Lượt chọn xe tiếp theo giữ đúng cuộc gọi, tuyến, báo giá và phương án ECO. Bản đọc mới có ACK mô phỏng qua WebSocket.
- Chỉ lượt đồng ý riêng sau bản đọc mới tạo một booking ô tô mô phỏng. WebSocket, REST và PostgreSQL trả cùng mã chuyến. Số booking qua năm mốc là `0/0/0/0/1`. Database riêng có đúng một booking `CONFIRMED` và 0 call đang mở. Groq trả 5 HTTP 200.
- Hồ sơ riêng giữ đủ SHA-256 của bốn WAV. Prefix theo thứ tự là `0b689530790c`, `50e548944518`, `d9049aaff0b6` và `e36af7c73e6d`. Dấu vân tay thứ tự mốc của lượt chạy có chèn PCM là `6ba2614d8703`. Lượt đầu dừng ở log khởi động trên PowerShell trước khi ghi lượt dùng provider. Lượt kế tiếp dùng cùng bốn WAV và lưu log riêng.

### Nghiệm thu G04

- G04 đã đóng ở `dcafd41ccef6`. Suite API và replay trên PostgreSQL native đạt 588 test và 128 subtest, với 16 mục bỏ qua. Review độc lập đã đối chiếu C4, C7, C9, C10 và các bất biến giao dịch. Bằng chứng từng lát cắt giữ dấu vân tay đã chạy ở trên.
- Ca WAV mục tiêu và ca C7 transcript đều đạt 5/5 trên bản cuối. PCM timeout và ACK thiết bị được mô phỏng trong replay. Google STT/TTS, Groq và VietMap của ca WAV là thật. C9 dùng fault fixture PostgreSQL và reconnect trong cùng tiến trình. Đây là nghiệm thu hành vi của gói G04. Đánh giá chất lượng sản phẩm theo phiên bản tiếp tục dùng bộ release riêng sau khi các use case tích hợp đạt.

## 8. G05 · Hợp nhất mã dùng chung

Rà soát trên `aa879c5`. Bộ kiểm Groq của demo và GSM-08, ledger và replay đạt 107 test, 18 subtest, một ca live opt-in bỏ qua. Đây là mốc so sánh trước khi thay đổi runtime.

| Đường tương thích | Consumer đã xác minh trong repository |
| --- | --- |
| Demo Python | Launcher, runbook Gate 2 và test demo. Demo có luồng riêng và dùng chung client Groq, STT, TTS. |
| Worker `PENDING_DISPATCH` | Profile Compose `legacy`, lệnh `--once`, migration và replay HTTP 202 cho booking cũ. |
| Nominatim/OSRM | Cấu hình tường minh cho readiness, tra địa chỉ và tính tuyến ô tô. Dữ liệu lịch sử còn giá trị provider này. |
| Chat scaffold | Route chỉ bật trong development/test, template eval và docs checker. |

**Groq.** `GroqBookingClient` và phần dựng/gửi request JSON schema chuyển sang `src/services/voice_booking/groq.py`. `configured_host` lấy client từ đó. Demo giữ điểm import hiện có. Hai adapter dùng cùng URL, timeout, cấu trúc request và quy tắc redirect. Mỗi adapter tiếp tục kiểm kết quả và trả lỗi theo hợp đồng hiện hành.

Review độc lập xác nhận runner chặn vượt cap qua điểm ghi ledger của GSM và quan sát HTTP qua chính `requests.Session` của client. Giữ hai điểm đó. Tạo JSON trước span `groq.request` để span tiếp tục đo HTTP.

**Kiểu dữ liệu và binding.** `gsm_turns.py` chứa các kiểu lượt thoại, bản đọc và phản hồi. Host và backend dùng trực tiếp các kiểu này. Tên import công khai qua graph vẫn trỏ cùng lớp. Giữ phép kiểm ACK tại host, bản đọc và consent tại graph, và proof dưới khóa tại database vì mỗi lớp xác minh bằng chứng khác nhau.

**Eval.** Replay và exporter dùng cùng phép đếm Levenshtein. Replay giữ cách làm tròn và trả `None` khi không có từ tham chiếu. Exporter giữ số lỗi thô để tổng hợp. Nghiệm thu các G và benchmark release giữ tiêu chí và dữ liệu riêng.

**Cách kiểm.** So request cho demo, GSM interpretation và consent verifier. Kiểm một lần ghi ledger trước mỗi HTTP, ledger lỗi không gửi, 429/timeout không tự thử lại và output lỗi giữ ánh xạ cũ. Review độc lập so 3.844 đầu vào với hai phép tính cũ và kiểm lại session, cap, import và binding. Chạy suite PostgreSQL và transcript happy path cùng ca verifier chặn đồng ý sai.

Phạm vi dừng hỗ trợ từng consumer cần quyết định riêng. Bằng chứng hiện có dựa trên đường gọi, cấu hình, runbook và test trong repository.

### Nghiệm thu G05

- `edfb2ce49e16` đạt 672 test, 142 subtest và 16 ca opt-in bỏ qua trong suite API, voice demo và replay trên PostgreSQL native. Ruff đạt, preflight Node dùng được và import host/backend trong tiến trình mới chưa nạp booking graph. Reviewer kiểm độc lập payload, ledger, session HTTP, lớp dữ liệu và binding ACK.
- Batch `g05-final-transcript-20261126t135416z` đạt 2/2 trên cùng bản với Groq và VietMap thật. Happy path đạt bốn mốc, một lượt `AUTHORIZE` và đúng một booking ô tô mô phỏng sau ACK và đồng ý. Ca `booking-false-affirms-route-fare` đạt năm mốc, hai lượt `DENY` và 0 booking. PostgreSQL đối soát hai call đã kết thúc, với thứ tự booking `0/0/0/1` và `0/0/0/0/0`. Tổng 12 HTTP 200, với STT/TTS mô phỏng.
- G05 đóng với các đường tương thích đang có consumer. Bước tiếp theo của roadmap đánh giá là chạy lại các use case thực tế trên bản tích hợp, sau đó mới dùng benchmark release để đo chất lượng theo phiên bản.

### Hồi quy demo ngày 27/11

- Giữ lại những lựa chọn có nhãn đọc phân biệt được. Đánh số theo thứ tự phát và giữ ràng buộc ACK, revision, audio epoch. Với các ghim trùng tên, yêu cầu chi tiết cụ thể. Tên trùng không được tự chọn một ghim.
- Nhận tên duy nhất đã đọc khi mô hình nhầm tham chiếu thành địa chỉ mới. Nếu diễn giải gián đoạn ở bước làm rõ, hỏi lại đúng đầu tuyến hoặc dùng câu sửa có vai trò rõ. Kiểm tuyến mới giữ nguyên đầu còn lại và lấy báo giá sau xác nhận.
- Trong VOICE_FIRST, vị trí tự động chỉ dùng làm gợi ý. Mở quyền nhập tay không gửi yêu cầu tra hoặc lưu ghim. Nút dùng vị trí vẫn áp dụng ghim khi khách chọn rõ và backend cho phép. Luồng NONVOICE_PILOT giữ cách chuẩn bị vị trí hiện hành.

#### Phân biệt các ghim VietMap cùng tên

- Kết quả đã resolve giữ một bản ghi khi trùng tên chuẩn hóa và tọa độ. Nếu tọa độ khác nhau, giữ cả hai và thêm vị trí tương đối của ghim vào nhãn hiển thị. UI và agent dùng cùng nhãn. Tên địa chỉ, ID và tọa độ gửi cho bộ tính tuyến giữ nguyên.
- Kiểm cả điểm đón lẫn điểm đến. Agent đọc số và nhãn phân biệt, chấp nhận số hoặc tên đã bổ sung vị trí sau khi danh sách phát xong. Tên chung vẫn cần làm rõ. Khi khách đổi một đầu tuyến, giữ nguyên đầu còn lại.
