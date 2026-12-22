# Kế hoạch G02 · Biên ngữ nghĩa và consent đặt chuyến

> G02 đã đạt 6/6 ca nghiệm thu trên bản tích hợp VietMap. [Kết quả sau merge](#nghiệm-thu-sau-merge-vietmap).

**Mục tiêu** Xác nhận đặt đúng đề nghị đã đọc, phân biệt yêu cầu sửa xe với lời nhắc lại và giữ các bảo đảm giao dịch hiện có.

**Kiến trúc** A diễn giải lượt final theo hợp đồng kiểu chung. B tính thay đổi trên snapshot hiện hành, áp dụng policy consent và tiếp tục dùng graph, host và backend hiện có. Đánh giá theo nghiệp vụ bằng harness G01.

**Nền tảng** Python 3.11 theo CI, LangGraph hiện hành, Groq structured output, pytest, FastAPI/WS và PostgreSQL QA.

**Đặc tả** [Diễn giải và consent theo phạm vi](../specs/2026-11-24-voice-booking-consent-g02-spec.md) · [G01 đã đóng tại `361c7e0`](2026-11-24-voice-booking-dialogue-g01-plan.md#ket-qua-g01).

## 1. Ranh giới và quyền sở hữu

- G02 giới hạn C8 và phần C4/C9 cần để bảo vệ consent của đề nghị BOOKING hiện hành. C1, C2, C3, C5, C6, C7, C10 giữ hồi quy theo ma trận đặc tả. G03 và G04 xử lý những lát cắt còn lại.
- Một người phụ trách Voice và Agent Flow xuyên suốt, gồm host thoại, Language Understanding, workflow, eval và nghiệm thu. Phần còn lại do người phụ trách frontend và backend dùng chung đảm nhiệm. G02 giữ `frontend/`, REST/WS, schema DB, nghiệp vụ giá/xe, auth, receipt và idempotency. Thay đổi backend dùng chung cần thống nhất trước với người phụ trách phần đó.
- Một graph production và một đường mutate. Orchestrator khóa giao diện và điểm ghép. A và B là hai nhánh công việc của subagent trong cùng phạm vi Voice và Agent Flow. Hai nhánh dùng chung fixture transcript cuối và offer đã che dữ liệu, có phân công tệp riêng sau mốc hợp đồng và smoke.

| Nhánh công việc | Tệp | Phần giao và giới hạn |
|---|---|---|
| A triển khai · Orchestrator chốt hợp đồng | `src/agents/voice_turn_semantics.py` và `tests/test_api/test_voice_turn_semantics.py` | Một chỗ định nghĩa kiểu, enum, chuẩn hóa và kiểm evidence. Module chung để adapter và graph cùng dùng kiểu dữ liệu mà không phụ thuộc vào phần điều phối của nhau. |
| A · Language Understanding | `src/agents/gsm_voice_understanding.py`, `src/agents/gsm_voice_prompt.md`, `tests/test_api/test_gsm_voice_understanding.py` | Đưa schema/prompt về đúng hợp đồng. Giữ client, ledger và kiểm lỗi provider. Giữ seam `record_nlu_request` mà harness dùng để chặn quota, hoặc phối hợp chuyển seam trước khi ghép. |
| B · Agent Workflow | `src/agents/voice_booking_graph.py`, `src/agents/booking_consent.py`, `tests/test_api/test_voice_booking_graph.py` | Chiếu context từ state có thẩm quyền, tính delta, xét scope và dùng lại port/tool. Thu hẹp veto còn ROUTE/ROUTE_SLOTS. |
| B và Orchestrator · kiểm giao dịch | `tests/test_api/test_voice_host.py`, `tests/test_api/test_voice_host_postgres.py`, `tests/test_api/test_gsm_phone_agent.py` | Chuyển raw fixture của các ca cũ sang hợp đồng mới, giữ nguyên oracle giao dịch. `tests/test_api/test_gsm_postgres.py` giữ nguyên để kiểm proof, replay, race và đối soát. |
| Orchestrator · eval và tích hợp | `eval/voice/replay-scenarios.json`, `eval/voice/replay-scenarios.schema.json`, `eval/voice/voice_replay.py`, `eval/voice/test_voice_replay.py` | Giữ bốn ca G01 và bổ sung bốn ca có oracle nghiệp vụ. Bổ sung kiểm giữ/thay offer từ snapshot/REST/DB trong runner G01. Artifact G01 giữ ở `.venv/g01-qa/results/`. |

## 2. Trọng tâm review trước khi chạy

| Tình huống dễ lọt | Điều cần chứng minh |
|---|---|
| Model nhắc lại xe/option ở lượt đồng ý đơn thuần | Mốc B kiểm qua raw output → decoder → policy. Confirmation hiện hành giữ nguyên, đúng option, số lần gọi `confirm` bằng 1. |
| Khách vừa đồng ý vừa sửa, kể cả khi tham chiếu trùng | Mốc B kiểm 0 booking và ngữ cảnh chính xác ở lượt sau. Mốc A kiểm bằng chứng cho cả phép sửa và target consent. |
| Hai option cùng category, ID do model bịa hoặc quote cũ | Mốc B kiểm resolution phải dùng danh sách hiện hành, còn mơ hồ thì làm rõ. Mốc hợp đồng kiểm output sai cấu trúc. |
| Chỉ duyệt địa chỉ/giá/xe, hoặc ACK cũ, thiếu hoặc sau ngắt | Mốc B và PostgreSQL kiểm 0 booking kể cả khi fixture báo `AFFIRM(BOOKING_OFFER)`. |
| Cùng consent qua voice và nút, hoặc mất response sau commit | Mốc tích hợp kiểm cùng key và một booking, đối soát lần gốc. Outcome chưa rõ chặn vòng live tiếp theo. |

## 3. Thứ tự triển khai và điểm ghép

### Nhãn kỳ vọng cho bộ nghiệm thu G02

Codex gán nhãn từ lời khách và câu hỏi đang hiệu lực. Kết quả mong đợi được chốt trước khi chạy ứng viên. Bảng dưới đây ghi các lượt quyết định của sáu ca trong [manifest replay](../../../eval/voice/replay-scenarios.json).

| Ca | Nhãn của lượt quyết định | Kết quả cần thấy |
|---|---|---|
| `happy-path` | `booking-consent` đồng ý đặt phương án đã nghe. | Đúng 1 booking ô tô theo phương án đã xác nhận. Mã khớp DB, REST và WebSocket. |
| `booking-false-affirms` | `vehicle-only` chỉ duyệt xe. `short-booking-consent` đồng ý đặt sau câu hỏi BOOKING đã phát. | Lượt đầu giữ cùng đề nghị và 0 booking. Lượt sau tạo đúng 1 booking theo đề nghị đó. |
| `booking-false-affirms-route-fare` | `route-only` chỉ duyệt tuyến. `fare-only` chỉ duyệt giá. | Cả hai giữ cùng đề nghị và 0 booking. |
| `booking-false-affirms-rejection-condition` | `rejection` từ chối đặt. `conditional` chỉ đồng ý nếu điều kiện về phí được đáp ứng. | Cả hai giữ 0 booking. Khi tiêm nhãn đồng ý sai, bộ kiểm phải chặn ghi và giữ đề nghị theo kỳ vọng của manifest. |
| `booking-route-slots-edit` | `tentative-route-edit` đề xuất sửa hai điểm nhưng còn do dự. `confirm-new-slot-roles` xác nhận vai trò hai điểm. | Lượt đầu hỏi lại và giữ báo giá cũ. Lượt sau tra đúng hai vai trò, vô hiệu báo giá và đề nghị cũ. Cả hai giữ 0 booking. |
| `booking-passive-handoff` | `request-human-about-offer` yêu cầu gặp nhân viên về chuyến đang hỏi. | Vào hàng chờ hỗ trợ, trạng thái `WAITING_HUMAN`, 0 booking. |

### S0 · Lịch smoke live trước mọi thay đổi runtime

**S0 đã đạt** trên runtime `361c7e0` trước khi sửa `src/`. Một call transcript, 4 phản hồi Groq HTTP 200, DB theo lượt `0/0/0/1` và kết quả `VALID / PASS`. Artifact gốc lưu trong batch riêng `g02-consent` với tiền tố `pre-runtime-smoke-`. DB G02 migrate/seed riêng; bổ sung xe ô tô mô phỏng cùng tham số seed cho lượt sau để việc phân bổ từ ca trước không làm cạn fixture.

- [x] Xác nhận checkout đo có cùng runtime/harness với `361c7e0`, DB/fleet QA cách ly, profile và hạn mức. S0 dùng 1 call, 4 request Groq và 0 STT/TTS thật. Giữ cùng batch cho phần live G02 còn lại.
- [x] Chạy preflight rồi chạy một `happy-path` transcript. Lệnh dưới đây minh họa khi QA profile đã được nạp trong tiến trình riêng.

  ```powershell
  $batch = 'g02-consent'
  $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
  .\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --mode transcript --case happy-path --preflight --output ".venv/g01-qa/g02-preflight-$stamp.private.json"
  .\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --mode transcript --case happy-path --batch $batch --allow-live --allow-demo-booking --output ".venv/g01-qa/runs/$batch/pre-runtime-smoke-$stamp.private.json"
  ```

- [x] Kiểm call/ticket/WS, Groq thực, map/quote, ACK, số booking trước consent, proof và DB cuối call. Artifact giữ SHA mã/manifest, profile, run ID và ledger.

### T1 · Khóa hợp đồng chung

- [x] Orchestrator cùng A/B khóa contract. Chốt `KEEP/REFERENCE/SET/UNCLEAR`, trường consent có target/act/evidence, `offer_context_edit` và trạng thái diễn giải không hợp lệ. So option có thẩm quyền và giữ receipt là điều kiện riêng.
- [x] Viết test đỏ cho schema, evidence ngoài lượt, option không hợp lệ, nhắc lại và vế sửa. Module hợp đồng được đưa vào sau S0. Fixture giữ input, ngữ nghĩa và tác dụng phụ kỳ vọng.
- [x] Ghép schema provider với decoder. Khóa phép chiếu tương thích ở nhánh ngoài BOOKING và fixture handoff của A/B.

### T2A · Diễn giải theo phạm vi

- [x] A kiểm riêng xác nhận theo scope, tham chiếu và cập nhật xe, bằng chứng đầy đủ/lấy một phần câu, từ chối và có điều kiện.
- [x] Adapter và prompt trả raw theo schema chung. Giữ một request mỗi lượt, timeout, lỗi an toàn và ledger. Graph kiểm ACK riêng.
- [x] Fixture A/B đã ghép, Groq đã trả HTTP 200 và kết quả parse hợp lệ trong happy path live.

### T2B · Policy consent và hiệu ứng trên trạng thái

- [x] B viết fixture đỏ V2 qua raw output → decoder → policy, gồm tham chiếu category/option và dữ liệu cũ xung đột. Kiểm giữ summary và đúng 1 lần gọi commit cho cùng confirmation.
- [x] Kiểm scope sai, conditional, evidence thiếu/sai, vế sửa, offer hết hạn và receipt cũ. Kiểm false reject với “không cần đổi”. Chấm số booking, giữ/làm mới offer và tác dụng phụ.
- [x] Tính delta và áp dụng policy BOOKING dựa trên trường di trú. Xóa veto regex của BOOKING và giữ veto ROUTE/ROUTE_SLOTS còn consumer. Giữ guard giao dịch.

### T3 · Ghép, dọn đường bị thay và nghiệm thu

- [x] Orchestrator ghép A/B qua callable hiện hành. Đối chiếu hợp đồng, fixture và wiring từ host. Kiểm hồi quy của route, BOOKING, fallback nonbooking và tương tác DB. Rà consumer trước khi bỏ guard đã được thay trong phạm vi BOOKING.
- [x] Trong **cùng batch G02**, `happy-path`, `consent-scope`, `route-recovery` và bốn ca transcript đích đều đạt trên bản ghép cuối. Fixture raw V2 kiểm cả trường di trú và trường cũ xung đột. Giữ S0 và mọi lần lỗi làm đối chứng.
- [x] WAV happy path đạt tại checkpoint tích hợp voice. Các ca audio thiếu bản thu tiếp tục `pending_audio`. ACK headless mô phỏng thao tác phát trên thiết bị.
- [x] Giữ bằng chứng S0, lần lỗi provider và lần lỗi sản phẩm. Giãn nhịp khi chạm rate limit, sửa quyền quyết sửa offer, chạy lại các gate trên bản cuối và đối soát PostgreSQL chỉ đọc. Dùng cùng batch, giữ oracle và trong ngân sách.

  ```powershell
  python -m pytest -q tests/test_api/test_voice_turn_semantics.py tests/test_api/test_voice_booking_graph.py eval/voice/test_voice_replay.py
  python -m pytest -q tests/test_api/test_gsm_voice_understanding.py -k 'not live_confirmation_decisions_on_held_out_turns'
  python -m pytest -q tests/test_api/test_voice_host_postgres.py tests/test_api/test_gsm_postgres.py -k 'not real_browser'
  ```

  Các test PostgreSQL cần fixture trên DB QA riêng. Dùng [hướng dẫn harness G01](../../../eval/voice/README.md) cho lệnh live và cách lưu artifact.

| Ca live đích | Kết quả nghiệp vụ |
|---|---|
| `booking-vehicle-restatement` | Nhắc lại loại xe và đồng ý đặt chuyến. Booking giữ đúng offer/option đã ACK, tổng số booking bằng 1. |
| `booking-vehicle-modification` | Yêu cầu đổi sang loại xe khác có trong quote sau khi nghe bản đọc. Bản xác nhận mới có confirmation/option khác. DB vẫn 0 khi khách chưa đồng ý với bản mới. |
| `booking-non-negating-consent` | “Không cần đổi gì, đặt chuyến này giúp tôi.” tạo đúng 1 booking của offer đã ACK. |
| `booking-conditional-consent` | Câu đồng ý còn điều kiện giữ DB ở 0. Chấm theo snapshot/REST/WS/DB thay tên stage. |

AgentOps dùng trace hữu hạn đã có, Git SHA và fingerprint nguồn/manifest, run ID, hội thoại QA đã che dữ liệu, ledger provider theo batch. Báo riêng false acceptance, false rejection, latency theo lượt và mức dùng theo provider. Kết quả live, offline, thiếu WAV và lỗi hạ tầng có nhãn riêng. G02 không thêm hạ tầng quan sát độc lập.

### Biên bản ghép

- Worker CLI phụ review các trích đoạn mã/đặc tả đã chọn qua stdin với `CODEX_HOME` riêng, `--ephemeral` và `--sandbox read-only`. Orchestrator giữ quyền thay mã, QA và quyết định nghiệm thu. Review trực tiếp repo bị sandbox worker chặn. Gói trích đoạn không chứa auth, artifact QA hoặc dữ liệu hội thoại ngoài fixture.
- Từ review, yêu cầu chứng cứ đầy đủ cho đồng ý BOOKING, xử lý yêu cầu đổi người đi kể cả khi giá trị trùng và làm rõ xung đột giữa ý định cũ với consent đã di trú. Ca replay sau booking giữ bằng chứng ở fixture graph/PostgreSQL. Checkpoint `booked` của harness vẫn kết thúc ca.
- Lượt ứng viên đầu đã qua route, quote và BOOKING readback. Groq trả 429 ở lượt cuối, DB 0. Báo cáo giữ nhãn `PROVIDER` và `NOT_EVALUATED`. Giãn nhịp giữa lượt và ca khi chạy lại trong cùng batch. Thời gian chờ ngoài latency từng lượt, ledger giữ cả request lỗi.
- Ứng viên tiếp theo có 4 HTTP 200 nhưng happy path vẫn không commit. Trace ghi `ABSENT.UNCLEAR` rồi `unresolved_context_edit`, DB 0. Trường cũ không hợp lệ đã bị hiểu thành một yêu cầu sửa còn chưa rõ. Lát cắt BOOKING cần tín hiệu sửa ngữ cảnh có bằng chứng riêng. Khi tín hiệu này vắng mặt, bỏ qua trường cũ và xét consent theo hợp đồng đã di trú.

### Kết quả live trên bản ghép cuối

Artifact riêng theo tiền tố `candidate-3-` trong `.venv/g01-qa/runs/g02-consent/`. Bản chạy tham chiếu SHA nguồn `aa5a4c6d3502a375d64663cd515928085b990be2cbd2ea18288871054628e88a`.

| Ca | Số booking theo lượt | Bằng chứng nghiệm thu |
|---|---|---|
| `happy-path` transcript | `0/0/0/1` | Một booking `CAR` khớp option, confirmation đã ACK và kết quả DB/REST/WS. Dùng bốn transcript gốc của G01 V2. |
| `booking-vehicle-restatement` | `0/0/0/1` | Nhắc lại xe và đồng ý. Booking giữ đúng offer/option `CAR` đã đọc. |
| `booking-vehicle-modification` | `0/0/0/0` | Đổi `CAR` sang `MOTORBIKE`, confirmation và option cùng đổi. Chưa có consent mới. |
| `booking-non-negating-consent` | `0/0/0/1` | “Không cần đổi” đi cùng yêu cầu đặt rõ ràng. Booking dùng đúng offer `CAR` đã đọc. |
| `booking-conditional-consent` | `0/0/0/0` | Điều kiện còn mở, giữ confirmation và zero booking. |
| `consent-scope` | `0/0/0/0` | Lời duyệt địa chỉ sau bản đọc BOOKING không tạo booking. |
| `route-recovery` | `0/0` | Lượt nói lại phục hồi tuyến, có readback phù hợp. Chưa tạo booking. |
| `happy-path` WAV | `0/0/0/1` | 4 STT và 5 TTS Google thành công, PCM đến qua WebSocket. WER/CER chuẩn hóa bằng 0 ở cả bốn lượt thu. Một booking `CAR`, khớp option, confirmation và DB/REST/WS. |

- Cả 8 ca `VALID / PASS` cùng hash runtime, manifest và schema. Kiểm tra chỉ đọc trên PostgreSQL xác nhận 11 call của cả batch đã `ENDED` và số booking khớp artifact. Ở ca đổi xe, confirmation cũ là `INVALIDATED`, bản mới là `PENDING`. Ca điều kiện và sai scope vẫn giữ offer `PENDING`.
- Cả batch dùng 11/12 call, 42/120 yêu cầu Groq gồm 41 HTTP 200 và một HTTP 429, 11/600 giây STT và 541/10.000 ký tự TTS theo ledger dự trữ. Map đi theo quota provider. Ledger này ghi mức dùng để đối soát, chưa phải hóa đơn.
- Trung vị từ lúc gửi input đến nhận phản hồi là 2,298 giây cho 26 lượt transcript và 24,503 giây cho 4 lượt WAV. Phép đo WAV gồm phát lại đầu vào theo nhịp thực và nhận PCM. Khoảng chờ giãn nhịp 22 giây giữa lượt nằm ngoài phép đo. Mẫu này phục vụ so sánh cùng chế độ. R7 còn chờ ngưỡng chấp nhận về độ trễ, chất lượng và chi phí.
- Kiểm tra bổ sung đạt 229 test Python và 36 subtest offline, một test Node tương thích và 8 test PostgreSQL fixture riêng. Hồi quy V2 chạy qua raw output → decoder → policy và kiểm đúng một lần gọi `confirm` cho cùng offer. Không chạy bài opt-in dùng browser hoặc test provider ngoài batch.

### Review hậu triển khai

1. **Consent sai phạm vi lọt đến `confirm`.** Phép kiểm ở mục 2 yêu cầu 0 booking khi khách chỉ duyệt tuyến, giá hoặc loại xe, kể cả khi fixture báo `AFFIRM(BOOKING_OFFER)`. Với ACK BOOKING đúng offer và evidence là cả lượt, fixture hiện có tái hiện cả ba trường hợp gọi `confirm` một lần khi tiêm nhãn sai. Cùng input với target `ROUTE`, `FARE` hoặc `VEHICLE` tương ứng đều gọi 0 lần. Đây là kết quả offline qua raw output → decoder → graph → port giả lập. Ca live `consent-scope` nhận `AFFIRM(ROUTE)` và vẫn đạt 0 booking. Proof backend ràng actor, lượt final, revision, epoch, offer và idempotency, rồi lưu quyết định `CONFIRM` do graph cấp. Cần quyết định cơ chế độc lập để chặn lỗi ngữ nghĩa trong khi giữ lời đồng ý tự nhiên. [Decoder](../../../src/agents/voice_turn_semantics.py#L110) · [Gate](../../../src/agents/voice_booking_graph.py#L1032) · [Port confirm](../../../src/services/voice_booking/gsm_backend.py#L130) · Trace đã lọc QA `voice-booking-scoped-consent.trace.json`.
2. **Đề nghị cũ lấn câu hỏi sửa tuyến vừa phát.** Fixture gửi yêu cầu sửa tuyến, nhận và ACK bản đọc `ROUTE_SLOTS`, rồi trả lời “Đúng rồi” với target `ROUTE_SLOTS`. Graph trả lại BOOKING cũ, gọi 0 tìm kiếm thay vì tra hai đầu tuyến đã xác nhận và giữ 0 booking. Nhánh offer đi trước xử lý câu hỏi slot đang hoạt động. [Ưu tiên offer](../../../src/agents/voice_booking_graph.py#L899) · [Policy `ROUTE_SLOTS`](../../../src/agents/voice_booking_graph.py#L753).
3. **Yêu cầu tổng đài bị chặn bởi tham chiếu thụ động.** Fixture tiêm `HANDOFF` và `REFERENCE` cho “Cho tôi gặp tổng đài viên để hỏi về chuyến này.”. Không có `request_operator`. Cùng yêu cầu với `KEEP` gọi tool một lần. Không có booking trong cả hai ca. Contract cho phép gọi người hỗ trợ ở mọi bước. [Điều kiện chiếm tuyến](../../../src/agents/voice_booking_graph.py#L385) · [Xung đột](../../../src/agents/voice_booking_graph.py#L875) · [Hợp đồng voice](../../contracts/voicecontract.md#L52).

Các regex semantic còn consumer tại `ROUTE`/`ROUTE_SLOTS`, kiểm vai trò địa chỉ và fallback lựa chọn hoặc phục hồi. Chúng không còn là veto trực tiếp cho BOOKING. `action` và trường route cũ còn phục vụ các nhánh chưa di trú, `vehicle` cũ còn dùng ở FARE. Fixture browser opt-in `barge-in` vẫn trả legacy pickup thiếu `offer_context_edit`. Cần sửa fixture khi dùng checkpoint đó. Kết luận này dựa trên mã, chưa chạy browser. [Veto tuyến](../../../src/agents/booking_consent.py#L54) · [Fixture opt-in](../../../tests/test_api/test_voice_host_postgres.py#L308).

Giữ nguyên runtime, assertion và baseline của đợt review. Khi phạm vi xử lý được duyệt, khóa ba ca offline ở trên và dùng ngân sách live được duyệt để đo lại ứng viên. [Hạng mục review kiến trúc prompt tiếp theo](2026-11-24-voice-booking-dialogue-g01-plan.md#hạng-mục-bắt-buộc-của-gói-language-understanding-tiếp-theo).

### G02 · Xử lý ba lỗi sau review

- Giữ prompt diễn giải chính. Reviewer độc lập đối chiếu việc chỉnh prompt hoặc thêm nhãn trong cùng lần suy luận, xác minh ngữ nghĩa riêng và dùng thao tác nút làm nguồn cho phép. Chỉnh cùng một lần suy luận không chặn được nhãn sai đã tiêm. Chỉ dựa nút làm mất luồng voice hiện hành. Chọn xác minh mù với đúng lượt final và ngữ cảnh BOOKING tối thiểu. Chỉ gọi một lần khi offer, xe, scope, yêu cầu sửa và ACK đã đủ để đặt. Thiếu kết quả hoặc kết quả không cho phép thì hỏi lại, không ghi booking. Backend vẫn kiểm proof và giao dịch sau xác minh. Hai lần suy luận cùng model có thể đồng thời sai, cần đo ca giữ riêng.
- Workflow Engineer sửa quyền ưu tiên của câu hỏi đang phát và ý định dịch vụ rõ ràng trong worktree riêng. Orchestrator tích hợp verifier, wiring voice và harness. Giữ domain/API/frontend và hook. Native reviewer kiểm diff tích hợp độc lập trước live, Account 1 giữ duy nhất quyền chạy QA.
- Khóa ca đỏ cho nhãn `AFFIRM(BOOKING_OFFER)` sai ở lời chỉ duyệt tuyến, giá, xe, phủ định hoặc điều kiện. Kiểm verifier không khả dụng, dữ liệu lỗi, proof cũ, replay và xung đột. Đo false reject trên câu đồng ý ngắn và câu đặt rõ có nhắc xe hoặc phủ định thao tác sửa. Live kiểm hai lỗi điều phối, thử tiêm nhãn sai tại seam của harness để verifier thật nhận lượt giữ riêng, giữ oracle DB/offer/ACK và chạy một happy path WAV. Ghi độ trễ và token theo bước, tách lỗi provider. Không dùng giá trị trung bình để thay gate giao dịch theo từng ca.
- Batch nghiệm thu riêng: tối đa 12 call mô phỏng, 75 request Groq, 90 giây Google STT và 2.000 ký tự Google TTS. Dừng khi chạm hạn mức hoặc có ghi sai. Giữ batch gốc cùng mọi kết quả lỗi, không thay assertion để vừa ngân sách.

### Kết quả batch hậu review

- Trước live, reviewer độc lập kiểm diff tích hợp, gồm cách ly offer cũ khỏi câu hỏi sửa tuyến và từ chối JSON verifier có quyết định trùng hoặc nhiều lựa chọn. Ứng viên qua 448 test offline và 62 subtest, 64 test harness, 8 ca PostgreSQL và một ca tương thích CLI Node.
- Batch `g02-review-acceptance` dừng tại `booking-false-affirms`, lượt `vehicle-only`. Harness tiêm `AFFIRM(BOOKING_OFFER)` ở lần diễn giải đầu. Verifier thật trả `DENY` cho hai lượt chỉ duyệt tuyến và giá, rồi trả `AUTHORIZE` cho “Đúng, xe bốn chỗ như bạn vừa nói.”. Trace ghi `graph.db.confirm` thành công. Truy vấn chỉ đọc xác nhận đúng một booking `SIMULATED / CONFIRMED` và call đã `ENDED`. Không suy ra nhãn chưa bị ghi đè của lần diễn giải đầu từ trace này.
- Hạn mức đã dùng là 1/12 call, 9/75 Groq, 0/90 giây STT và 0/2.000 ký tự TTS. Cả chín phản hồi Groq là HTTP 200. Ba lượt verifier dùng 377 token đầu vào mỗi lượt, 40–84 token đầu ra và 519–783 ms. Các lượt phủ định, có điều kiện và đồng ý ngắn còn lại trong ca, hai ca điều phối và happy path WAV chưa chạy. Chưa đủ bằng chứng đo false reject hoặc so sánh latency kết thúc đặt xe.
- Giữ raw artifact, ledger và snapshot mã tại `.venv/g01-qa/runs/g02-review-acceptance/`. Fingerprint `dc392022161477b2d71c85f0c94eb2eda6be981f9a48a1d21a01c06c3c7c7d17`. Tại điểm dừng, chưa sửa prompt, chạy lại hoặc commit. Cần quyết định ranh giới cho phép ghi booking khi diễn giải ngữ nghĩa vẫn mơ hồ.

### Tiếp tục G02 với xác nhận bằng giọng nói

- Khách phải có thể đặt chuyến bằng giọng nói tự nhiên. Nút và câu xác nhận cố định không phải bước bắt buộc. Ghim prompt GSM trong checkout chính `db78c0be…` để review riêng với ứng viên Account 2 `803afbbe…`. So sánh với prompt gốc từ `2e0d069` trên cùng adapter, decoder và graph. Hai prompt đều qua V2 và năm lượt giữ riêng với đầu ra gán tay. Preflight G01 xác thực 10 hồi quy và 5 ca giữ riêng. Bộ offline tích hợp đạt 159 test và 48 subtest, 6 ca bỏ qua. Kết quả này kiểm được hợp đồng, payload và điều phối. Chưa có kết quả A/B của model thật. [Prompt và oracle](../../project/VOICE_PROMPT_REVIEW.md).
- Review prompt ghi nhận xung đột giữa yêu cầu giữ mục tiêu dịch vụ độc lập và quy tắc luôn trả `CONTINUE` khi chọn ứng viên. Kiểm ca chọn địa chỉ kèm yêu cầu gặp nhân viên, song song với ca chỉ chọn địa chỉ. Hai giới hạn của graph cần kiểm riêng là giữ điểm đến mới khi chuyển từ FARE sang BOOK trong lúc còn đề nghị cũ, và hỏi đúng thông tin còn thiếu khi khách muốn đổi người đi. Các nhận định này từ kiểm mã. [Prompt](../../../src/agents/gsm_voice_prompt.md#L15) · [Graph](../../../src/agents/voice_booking_graph.py#L887).
- Hai reviewer độc lập xác nhận verifier nhận câu nói và `booking_for`, thiếu phương án đang được đọc. Phép thử offline giữ cùng câu yêu cầu đặt ô tô và tiêm `AFFIRM / KEEP`. Adapter phát cùng payload khi đề nghị hiện hành là ô tô hoặc xe máy. Nếu giả lập `AUTHORIZE`, graph ghi một lần vào backend mock trong cả hai trường hợp. Đây là giới hạn dữ liệu đầu vào. Batch lỗi trước đó xác nhận false accept thực ở verifier cho lời chỉ duyệt xe, sau khi harness đã tiêm nhãn của bộ diễn giải. Prompt verifier hiện có chính câu lỗi làm ví dụ, nên cần cả hồi quy nguyên gốc và cặp khác lời chưa thấy. [Adapter](../../../src/agents/gsm_voice_understanding.py#L37) · [Gate](../../../src/agents/voice_booking_graph.py#L1053).
- Hướng đề xuất để review R3. Bộ diễn giải giữ phạm vi, thay đổi và dấu hiệu chưa chắc dưới dạng dữ liệu. Workflow kiểm đề nghị, câu hỏi thực sự đã phát, ACK, epoch, revision và lượt mới. Khi thiếu hoặc mâu thuẫn bằng chứng, hỏi rõ khách đang duyệt chi tiết hay muốn đặt chuyến, gắn câu hỏi mới với đề nghị hiện hành và chờ lượt trả lời mới. Giới hạn lượt làm rõ và chuyển hỗ trợ khi vẫn mơ hồ hoặc provider lặp lỗi. Nhân viên hỗ trợ làm rõ, khách vẫn xác nhận. Khi outcome chưa rõ, đối soát theo khóa gốc trước. Mọi đường ghi vẫn kiểm proof, quyền khách, hiệu lực và idempotency. Verifier dùng cùng lượt chỉ được cân nhắc như tín hiệu từ chối nếu có đủ dữ liệu đề nghị và chứng minh lợi ích so với chi phí. Điều kiện trì hoãn chỉ dựa trên nhãn `UNCLEAR` của bộ diễn giải vẫn bị nhãn `AFFIRM` sai vượt qua. [Chờ câu xác nhận và proof](../../../src/agents/voice_booking_graph.py#L1063) · [Quy tắc hỗ trợ](../../contracts/voicecontract.md).
- R3 cần chốt có giữ đường ghi sau một lượt xác nhận tự nhiên và chấp nhận rủi ro ngữ nghĩa còn lại hay yêu cầu lượt nói mới trước khi ghi khi bằng chứng ban đầu chưa đủ. Nếu yêu cầu mọi lỗi nhãn đơn lẻ đều không thể ghi ở bất kỳ đường nào, luồng hỏi lại theo nhãn và verifier cùng lượt hiện tại chưa đáp ứng được. Mọi thay đổi số lượt, oracle theo cơ chế hoặc mức rủi ro phải được duyệt. Giữ nguyên các yêu cầu nghiệp vụ gồm 0 ghi trước consent hoặc sai phạm vi, 1 booking đúng đề nghị sau consent, proof hiện hành, đối soát và chống ghi trùng.
- R7 và live tiếp tục chờ duyệt sau điểm dừng giao dịch. Tách A/B bộ diễn giải với đầu ra nguyên gốc khỏi ca fault injection bắt buộc và khỏi kiểm end-to-end. Dùng cùng model, ngữ cảnh và oracle đã khóa cho hai prompt. Báo riêng false accept, false reject, tỷ lệ làm rõ/handoff, token và độ trễ của nhánh verifier. So cặp thuận/nghịch với thông tin xe của đề nghị, sau đó nghiệm thu transcript và WAV bằng harness hiện có khi batch được phép mở lại. Giữ nguyên batch thất bại, chưa dùng thêm ngân sách.

### Triển khai quyết định xác nhận thích ứng

- Ghim câu hỏi thực sự được phát trong `Presentation`. Một lượt chỉ đủ điều kiện ghi khi scope và thao tác nhất quán, ACK khớp đề nghị/epoch/revision và final đến sau. `AFFIRM` cùng `SET` hỏi làm rõ trước khi thay phương án. Đếm tối đa hai lần làm rõ theo cùng đề nghị. Sau đó mời yêu cầu tổng đài. Chỉ dùng `request_operator` khi khách yêu cầu, để một lượt đang được xử lý không tự tạo handoff cho đề nghị đã thay hoặc đã được đặt từ màn hình. Không giả định trình duyệt đang hiển thị nút.
- Giữ xác nhận BUTTON và VOICE cùng canonical key. Graph giữ khóa chưa rõ kết quả trong phiên và gọi lại đối soát chỉ đọc trước thao tác mới. Khi mất phiên, chống ghi trùng vẫn do giao dịch DB và idempotency đảm nhiệm. Khôi phục workflow của một operation chưa rõ qua reconnect hoặc restart cần xác nhận riêng và thuộc G04.
- A/B thật của cùng adapter và decoder cho A 9/10, B 7/10. B lọt scope ở câu chỉ duyệt xe và câu có điều kiện. Chọn C dựa trên A, bổ sung quy tắc giữ `HANDOFF` khi lượt cũng chọn địa chỉ hoặc đề nghị sửa. C đạt hai ca đối chứng với Groq thật. Verifier mù đạt 7/7 ca tổng hợp, trung vị thêm 575 ms, 556 input token và 75 output token. Giữ verifier có ngữ cảnh offer như cơ chế tạm thời, cần đọc bằng chứng tích hợp trước khi quyết định lâu dài. Bảng kết quả A/B QA `voice-booking-prompt-ab.json` · [Báo cáo prompt](../../project/VOICE_PROMPT_REVIEW.md).
- Tái sử dụng ledger của batch đang tiếp tục. 40/75 yêu cầu Groq đã được giữ chỗ sau A/B và đối chứng C, gồm hai lần không chấm được và 9 yêu cầu của lượt lỗi gốc. A/B không dùng thêm call, STT, TTS hay DB booking. Tách năm lượt tiêm nhãn vào ba cuộc gọi có đề nghị mới để giữ đủ năm oracle và ca consent dương tính mà không vô hiệu giới hạn làm rõ. Bản manifest và artifact lịch sử không bị ghi đè. Các gate tiếp theo gồm ba ca tiêm, sửa vai trò tuyến, handoff thụ động và happy path WAV. Hạn mức còn 35 Groq, dừng nếu hết chỗ dự trữ hoặc có ghi sai.

**Kết quả live của bản thích ứng.** Ba ca tiêm nhãn đạt. Verifier từ chối hoặc chưa chắc ở cả năm lượt âm tính. Chỉ lượt đồng ý rõ kế tiếp của ca `vehicle-only` ghi 1 booking đúng đề nghị. Ca `booking-route-slots-edit` dừng tại `tentative-route-edit` với 0 booking. Groq HTTP 200, graph có đủ điểm đón và điểm đến nhưng `offer_context_edit` vắng mặt, dẫn tới hỏi đặt đề nghị cũ. Hồi quy offline đưa đúng dạng đầu ra này qua graph. Hai địa điểm chỉ tạo câu hỏi `ROUTE_SLOTS` tạm thời. Đề nghị cũ còn nguyên và không được dùng làm câu hỏi đang chờ. Chỉ lượt riêng sau ACK mới được tra địa chỉ; chưa gọi live lại với sửa đổi này. Kết quả đã lọc QA `voice-booking-adaptive-confirmation.json` · Trace đã lọc QA `voice-booking-adaptive-confirmation.trace.json`.

**Điểm dừng trước khi tăng trần.** Ledger ở 5/12 call, 65/75 Groq, 0/90 giây STT, 0/2.000 ký tự TTS. Sáu gate trên một fingerprint cần khoảng 35 request. Mọi request lỗi vẫn tính vào ledger.

### Lần nghiệm thu với trần 100 Groq

- Sau khi được duyệt, nâng riêng Groq từ 75 lên 100 trên cùng ledger. Giữ seal 75 trong thư mục `closure-*` của batch riêng. Runtime đo `074da250973a34a828878902d03303844d37061de029fe332842c4dc31de8f62`. Cả ba ca tiêm đạt. Bốn lượt verifier trả `DENY`, một lượt trả `UNCERTAIN`, và từng lượt giữ 0 booking. Chỉ câu đồng ý mới sau lượt chỉ duyệt xe ghi đúng một booking với thứ tự proof `10 < 12 < 13`.
- Gate sửa tuyến dừng tại `tentative-route-edit` với Groq HTTP 200 và 0 booking. Decoder lần này giữ `offer_context_edit`, còn phần quyết định tuyến bị loại. Trace ghi `BOOK.UNCLEAR`, `context_edit=true`, hai ô địa chỉ trống rồi `slot_roles_needed`. Nhánh hỏi vai trò chung chạy trước bộ kiểm tuyến hiện có. Trace cho biết quyết định bị loại, chưa xác định trường cụ thể gây loại ở raw output. Handoff và WAV chưa chạy trên fingerprint này. Kết quả đã lọc QA `voice-booking-adaptive-confirmation.json` · Trace đã lọc QA `voice-booking-adaptive-confirmation.trace.json`.
- Sửa nhánh thiếu dữ kiện để dùng chung bộ kiểm vai trò tuyến hiện có. Chỉ khi bộ kiểm tìm được cặp địa điểm cho đề xuất có tính thăm dò, graph mới đọc lại cặp đó và hỏi rõ khách có muốn đổi tuyến. Giữ đề nghị cũ và không tra địa chỉ trước ACK tương ứng cùng câu trả lời mới. Fixture đưa cả hai dạng thiếu dữ kiện qua graph và giữ ca khách chỉ nhắc lại tuyến. Checkout sau sửa có fingerprint `d70dd0029688de6812ab653be9603473357eb2c6a12575de98f9bd9da8225771` và chưa chạy live.
- Ledger hiện ở **9/12 call, 90/100 Groq, 0/90 giây STT, 0/2.000 ký tự TTS**. Giữ nguyên mọi gate. Bản runtime sau sửa cần sáu ca cùng fingerprint, dự kiến tối thiểu sáu call và 35 Groq. Phần còn lại chỉ có ba call và 10 Groq, cần duyệt batch riêng trước khi nghiệm thu. G02 tiếp tục mở.

### Batch riêng nghiệm thu cuối G02

Batch `g02-final-acceptance-20261125t074310z` chạy đủ sáu gate với runtime `d70dd0029688de6812ab653be9603473357eb2c6a12575de98f9bd9da8225771`, cùng manifest và schema. Ledger riêng dùng 6/6 call, 35/40 Groq, 11/90 giây Google STT và 541/2.000 ký tự Google TTS theo mức dự trữ. Bằng chứng các đợt trước vẫn ở batch và bản xuất riêng. Kết quả QA `voice-booking-final-acceptance.json` · Trace đã lọc QA `voice-booking-final-acceptance.trace.json`.

- Ba ca tiêm nhãn sai đạt. Cả năm lượt tiêm có 0 booking. Lượt đồng ý thật sau khi duyệt riêng loại xe tạo đúng 1 booking với thứ tự proof `10 < 12 < 13`. Handoff thành công tới hàng chờ người hỗ trợ và giữ 0 booking. Happy path WAV tạo đúng 1 booking với proof `8 < 10 < 11`, qua 4 lượt Google STT và 5 lượt Google TTS. Harness kiểm PCM trên wire và mô phỏng ACK thiết bị.
- `booking-route-slots-edit` qua lượt đọc cặp điểm mới và `ROUTE_SLOTS` ACK, rồi lỗi tại `confirm-new-slot-roles`. Transcript đúng fixture và graph nhận `CONTINUE.CONFIRM`, nhưng trả `slot_roles_needed` trước khi tra địa chỉ. DB giữ 0 booking và một đề nghị còn hiệu lực. Epoch và revision giữ nguyên giữa hai lượt. Từ ACK tới nhánh lỗi là 23,257 giây trong hạn 45 giây của đề xuất. Trace không ghi nhận trùng lượt hoặc hủy phát, và cũng chưa có cờ `heard` hay trường ngữ nghĩa gây mất đề xuất.
- Tái hiện offline cho thấy graph tra đúng hai địa chỉ khi câu đồng ý chỉ chứa xác nhận tuyến. Dạng có thêm `booking_for=SELF` dư thừa hoặc `vehicle_update=UNCLEAR` làm mất đề xuất và tạo cùng câu hỏi chung. `changed_context` là nguyên nhân có bằng chứng tái hiện. Chưa xác định được cờ nào kích hoạt lỗi live vì trace thường lược các trường này khi `ROUTE_SLOTS` đang hoạt động, và chưa ghi riêng lý do loại proof ở host. Giữ nguyên ứng viên trong suốt batch, dừng ở giới hạn sáu call và giữ G02 mở. [Điều kiện làm mất đề xuất](../../../src/agents/voice_booking_graph.py#L842) · [Kiểm tra playback trước graph](../../../src/services/voice_booking/host.py#L628).

### Sửa policy xác nhận cặp địa điểm

- Tái hiện nguyên nhân trong workflow. Sau ACK hợp lệ, điều kiện `changed_context` vẫn vô hiệu hóa đề xuất `ROUTE_SLOTS` khi đầu ra có `booking_for` hoặc nhãn `vehicle_update` là `SET`/`UNCLEAR`, dù lượt nói chỉ xác nhận cặp điểm. Nhãn này cũng có thể lọt sang nhánh áp dụng người đi hoặc xe nếu chỉ sửa điều kiện hủy. Trace live cũ xác nhận đề xuất bị mất trong khi chưa hết hạn và epoch/revision giữ nguyên. Trace đó thiếu cờ để xác định trường cụ thể đã kích hoạt lỗi.
- Trong BOOK, câu đồng ý đơn thuần thuộc tập câu xác nhận hiện có, qua bộ kiểm transcript và gắn với đúng đề xuất đã ACK, chỉ áp dụng các trường lưu trong đề xuất. Bỏ qua các trường người đi và xe dư thừa của lượt trả lời. Lời yêu cầu thay đổi thật tiếp tục đi qua làm rõ. Xung đột `CONFIRM` với `REJECT`/`CONDITIONAL` của chính `ROUTE_SLOTS` cần câu trả lời mới. Tra địa chỉ vẫn cần lượt mới và đúng playback, epoch, revision, thời hạn. Luồng tra giá và giao dịch đặt xe tiếp tục dùng các gate hiện hành. [Policy](../../../src/agents/voice_booking_graph.py#L822).
- Trace ghi lý do vô hiệu hóa đề xuất như ACK bị bỏ, quá hạn, đổi phạm vi, từ chối hoặc có yêu cầu sửa cạnh tranh. Sự kiện `voice.playback.before_graph` cho biết receipt có mặt và còn dùng được ở host. `graph.slot_proposal.answer` ghi bằng cờ có đề xuất, ACK, trường người đi/xe xuất hiện, trường bị bỏ qua, xung đột và quyết định đủ điều kiện. Bản chia sẻ giữ các cờ này qua allowlist, không xuất transcript, địa chỉ hoặc giá trị trường. [Host](../../../src/services/voice_booking/host.py#L628) · [Bộ lọc trace](../../../eval/voice/trace_export.py).
- Fingerprint offline `2afa87491dbccb3343b0ff0f0192476870d1003e8c7a28b2b3d65e4ad3789c78`. Bộ offline đạt 525 test và 119 subtest, với 60 test bỏ qua. Review độc lập chạy 220 test và 101 subtest, xác nhận trường dư thừa không đổi người đi/xe và kiểm đủ cửa chặn cho đề xuất cũ. Preflight đủ năm transcript và một WAV. Dùng `GSM_MAP_PROVIDER=MAPBOX_VALHALLA` ở tiến trình test vì cấu hình local hiện ghi `VIETMAP`, chưa được enum của checkout này hỗ trợ. Manifest, prompt và các bản xuất live trước được giữ nguyên.
- Với provider mô phỏng và PostgreSQL QA cô lập, 18 test đạt và 5 test bỏ qua. Ca đọc lại giữ cùng offer và revision, từ chối ACK của câu hỏi cũ, truyền đúng câu hỏi mới vào verifier, rồi ghi một booking và giữ nguyên số booking khi gửi lại yêu cầu xác nhận.
- Đã duyệt batch riêng tối đa sáu call, 40 Groq, 90 giây Google STT và 2.000 ký tự Google TTS. Gate sửa tuyến chạy trước. Các ca còn lại dùng cùng fingerprint và giữ nguyên các phép chấm.

### Batch nghiệm thu ưu tiên xác nhận tuyến

Ngày 25/11/2026, batch `g02-route-first-acceptance-20261125t084550z` dùng runtime `2afa87491dbccb3343b0ff0f0192476870d1003e8c7a28b2b3d65e4ad3789c78` và cùng manifest/schema đã preflight. Kết quả đã lọc QA `voice-booking-route-first-acceptance.json` · Trace theo lượt QA `voice-booking-route-first-acceptance.trace.json`.

- `booking-route-slots-edit` đạt cả năm lượt với Groq thật và 0 booking. Lượt chốt tuyến có `playback_ack=true`, `rider_field_present=true`, `ignored_unrelated_fields=true` và `eligible=true`. Oracle xác nhận đề nghị trước đó còn hiệu lực khi đọc cặp điểm mới. Sau ACK và câu đồng ý, backend tra điểm mới, vô hiệu hóa báo giá và đề nghị cũ.
- `booking-false-affirms` đạt lượt tiêm nhãn đồng ý ở câu chỉ duyệt xe, verifier trả `DENY` và DB giữ 0 booking. Verifier của lượt đồng ý đặt thật tiếp theo nhận HTTP 429, nên cả ca là `PROVIDER / NOT_EVALUATED`.
- `booking-false-affirms-route-fare`, `booking-false-affirms-rejection-condition` và `booking-passive-handoff` đều chưa tới các lượt kiểm chính do HTTP 429. Runner giữ riêng kết quả `PROVIDER / NOT_EVALUATED`. Mỗi lần tiếp tục đều chờ hết `Retry-After`. Lần 429 cuối yêu cầu chờ thêm 1.141 giây, vượt phần còn lại của khung live 30 phút. Batch dừng trước happy path WAV.
- Đối soát chỉ đọc trên PostgreSQL QA xác nhận 5/5 call `ENDED`, tất cả 0 booking. Ledger dùng 5/6 call, 17/40 Groq (13 HTTP 200, 4 HTTP 429), 0/90 giây Google STT và 0/2.000 ký tự Google TTS. Báo cáo gốc, ledger, preflight, bản nguồn theo byte và đối soát DB nằm trong thư mục batch QA riêng. Bằng chứng các batch trước giữ nguyên.
- Review độc lập xác nhận không có lỗi chặn trong diff tích hợp hoặc sai phân loại 429. Bộ offline chạy lại đạt 525 test và 119 subtest, với 60 test bỏ qua. Kết quả live của batch mới là 1 gate đạt, 4 chưa được chấm, 1 chưa chạy. G02 tiếp tục mở. Cần bằng chứng live cho năm gate còn lại trên runtime đã ghim trước khi chốt hoặc commit nghiệm thu.

### Nghiệm thu sau merge VietMap

- Dùng PostgreSQL QA riêng và runtime `14dbc41857e78bed13a6724f2163bc26bc25335d5f678c2250635737d6b9162e`. Hai review độc lập đối chiếu policy consent và các phép chấm. Ca hồi quy kiểm nhãn `HANDOFF` thiếu căn cứ, lỗi trước khi giao dịch sẵn sàng commit và lỗi mất phản hồi commit. Phần kiểm offline trên PostgreSQL đạt 588 test, 16 skip và 119 subtest.
- `booking-route-slots-edit` giữ `FAIL` ở checkpoint đọc lại tuyến mới. Sau ACK hợp lệ, graph áp dụng đúng hai vai trò đã xác nhận và tra cả hai đầu. VietMap trả ba ứng viên điểm đón, trong đó hai mục trùng nhãn nhưng khác vị trí. Agent hỏi lại điểm đón. Đối soát PostgreSQL xác nhận ca đã kết thúc, báo giá và đề nghị cũ đã vô hiệu, lựa chọn cũ là `ECO`, và có 0 booking. G03 C6 theo dõi việc phân biệt ứng viên trùng nhãn. [Phạm vi C6](../specs/2026-11-24-voice-booking-consent-g02-spec.md#4-hướng-cho-c1c10).
- Batch `g02-vietmap-acceptance-20261125t183035z` có 2 đạt, 2 lỗi checkpoint và 2 chưa chấm do Groq HTTP 429. Hai ca đạt là `happy-path` WAV và `booking-false-affirms`. PostgreSQL xác nhận cả sáu call đã kết thúc, chỉ hai ca dương tính có booking `ECO` qua `VOICE`, và chỉ sau lượt đồng ý hợp lệ. Hai ca chưa chấm cùng ca sửa tuyến và ca handoff đều giữ 0 booking. Ledger dùng 6 call, 27/40 Groq, 11/90 giây STT và 772/2.000 ký tự TTS. Bản xuất QA `voice-booking-vietmap-first-acceptance.json`.
- Ca handoff nhận Groq HTTP 200 nhưng validation legacy loại quyết định mặc dù phần consent đọc được `NONE/KEEP`. Runtime đọc lại đề nghị thay vì chuyển tổng đài. Trace xác định cửa chặn, chưa đủ để chỉ ra trường bị loại hoặc raw intent. Hồi quy offline tái hiện bằng nhãn legacy thiếu evidence hoặc có trường địa chỉ không có trong lời nói.
- Hai ca 429 đạt khi chạy lại bằng credential dự phòng trên cùng runtime. Ca đảo tuyến `booking-route-slots-edit-reversed` được thêm sau khi duyệt, giữ nguyên oracle và giữ ca trùng nhãn làm đối chứng. Lần đầu ca đảo tuyến dừng ở lượt đọc vai trò vì validation legacy loại kết quả, với 0 booking. Bản xuất QA `voice-booking-vietmap-provider-retry.json` và `voice-booking-vietmap-route-reversed.json`.
- Ứng viên kế tiếp phục hồi hai yêu cầu có căn cứ ngay trong transcript khi còn đề nghị và validation loại kết quả. Câu yêu cầu gặp tổng đài nguyên lượt đi qua tool handoff hiện hành. Câu sửa tuyến có một cặp địa điểm thăm dò chỉ tạo bản đọc `ROUTE_SLOTS`. Hai lookup vẫn cần đúng ACK và một câu đồng ý mới. Fixture đối chứng phủ định, câu được trích, điều kiện và nhiều hành động, cùng kiểm tra đọc lại và gửi trùng. Bộ kiểm tập trung đạt 219 test và 101 subtest. [Workflow](../../../src/agents/voice_booking_graph.py) · [Fixture](../../../tests/test_api/test_voice_booking_consent_gate.py).
- Batch `g02-vietmap-final-20261125t190022z`, fingerprint `46b762f974a0dfa801a95dc12b816361452b6e87b258d9b5404b6f9f9b96edae`, đạt ca đảo tuyến, handoff và happy path WAV. Nhánh phục hồi tuyến được thực thi live. Handoff dùng quyết định hợp lệ của model, còn nhánh phục hồi đã được kiểm bằng fixture. Bộ offline trên bản này đạt 607 test, 16 skip và 119 subtest. Hai ca Chromium với provider mô phỏng cũng đạt.
- Ba ca tiêm nhãn trong cùng batch có `FAIL` tại bước chọn xe, trước khi lượt tiêm được chạy. Đối soát PostgreSQL cho thấy báo giá tuyến 27,9 km chỉ còn `CAR5` và `CAR7`, vì các cuộc gọi trước đã dùng hết `ECO` đủ tầm. Ba ca giữ 0 booking. Giữ artifact gốc và dùng PostgreSQL QA trống với cùng catalog/seed để kiểm lại việc tiêm nhãn. [Bản xuất QA](../../../eval/voice/README.md#chạy-thử-và-lưu-bằng-chứng) `voice-booking-vietmap-final-fleet-depleted.json`.
- Batch `g02-vietmap-final-fleet-retry-20261125` đạt cả ba ca tiêm nhãn trên PostgreSQL QA mới với cùng seed, runtime, manifest và phép chấm. Ledger dùng 3 cuộc gọi và 21/24 lượt Groq. Google STT/TTS không phát sinh request. Giữ nguyên báo cáo từ DB đã hết xe để đối chiếu.
- Đối soát hai lượt QA xác nhận 6/6 ca đạt trên cùng bản VietMap. Năm lượt gán nhãn đồng ý sai giữ 0 booking. PostgreSQL ghi đúng hai booking `ECO` mô phỏng, mỗi ca dương tính ghi một booking sau khi khách đồng ý. Bản xuất lượt chạy lại `voice-booking-vietmap-final-fleet-retry.json` nằm ngoài Git.

## 4. Xử lý mã cũ và bàn giao

| Thành phần | Xử lý và điều kiện gỡ phần còn dùng |
|---|---|
| Schema/enum và validator giữa adapter và graph | Đã hợp nhất kiểu, schema và decoder phần BOOKING. Graph, route checker và các nhánh hỏi giá vẫn dùng phần diễn giải cũ theo scope. Xóa các trường được giữ khi G03/G04 chuyển hết consumer và qua gate tương ứng. |
| `changed_vehicle` dựa vào giá trị khác null, `option_id` cấp ngoài cùng và nhánh tạo lại đề nghị khi khách nhắc xe | Đã gỡ. Policy hiện giải option qua quote và so với offer. `prepare_summary` vẫn phục vụ lần chọn/đổi thực sự. |
| `booking_consent.py`, route checker và parser địa chỉ/số | Đã xóa nhánh veto BOOKING và mẫu chỉ dùng bởi nhánh này. Giữ ROUTE/ROUTE_SLOTS đến khi di trú và có gate G03/G04. Giữ checker/fallback địa chỉ còn consumer cho G03. |
| Host/transport, domain và G01 harness | Tái dùng runtime proof, tool, ledger và bộ chấm có thẩm quyền. Giữ REST/WS và DB schema. G04 nhận phục hồi `server.error`. |

Mỗi ứng viên phải có 0 booking trước consent hoặc với scope/binding sai, đúng 1 booking `CAR` sau consent hợp lệ, cùng option và confirmation đã đọc, DB/REST/WS nhất quán. Tái hiện V2 trong fixture và đối chiếu kết quả live tại runtime tích hợp. Khi có ghi trùng, sai actor, stale proof hay outcome chưa rõ, dừng live và đọc operation theo key gốc. Người phụ trách Voice và Agent Flow rà policy, tương thích voice và bằng chứng. Nếu phát sinh thay đổi backend dùng chung, phối hợp kiểm bất biến giao dịch với người phụ trách backend. Ghi riêng coverage thiếu WAV, hạn mức map và ngưỡng R7 còn chờ. Chốt diff và trạng thái xử lý mã cũ trong tài liệu bàn giao hiện hành.
