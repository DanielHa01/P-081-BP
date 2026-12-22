# Kế hoạch MVP — Đợt 1: Luồng voice đặt xe cơ bản — Google + LLM v1

> **Dành cho agent triển khai:** dùng `superpowers:executing-plans` khi thực thi trực tiếp hoặc `superpowers:subagent-driven-development` nếu người dùng chọn chia task. Đọc spec và rules trước code; TDD theo từng task. Plan chưa phải lệnh implement/commit/push.

**Goal:** một khách trên localhost nói yêu cầu, được hỏi phần thiếu, xác nhận địa điểm/chuyến, tạo yêu cầu thử nghiệm đã lưu, xem đầy đủ kết quả booking trên UI và nghe mã yêu cầu qua TTS.

**Architecture:** workflow có state trong memory cho một phiên, LLM hiểu mọi lượt với context và validator, seed address adapter (Google tùy chọn), BookingRepository và TTS adapter. Dùng audio Start/Stop/UI booking; không sửa frontend main hoặc xây toàn bộ backend MVP.

## Cleanup kiến trúc cũ

Theo yêu cầu mới, xóa POC/Hybrid cũ và chỉ giữ Google STT → LLM → workflow → Google TTS. Không đổi business logic hoặc prompt; không gọi provider để cleanup, không commit/push trong task này.

- [x] Tách settings/locks/ledger và audio/VAD còn cần; bỏ Deepgram wrapper không dùng. Không giữ code cũ trong archive.
- [x] Entry/UI chỉ còn booking Google + Groq client riêng; bỏ router/regex NLU, acceptance gate, public sample UI và evaluator POC. `start-demo.cmd` đã xóa; chỉ còn `start-booking-demo.cmd` và `scripts/voice_booking_demo.py/.html`.
- [x] Kiểm tra import isolation, booking tests và UI; cập nhật dependencies/docs. Archive chỉ giữ kết quả eval/audit; giữ frozen manifests và số đo, không thay credentials/ledgers.

Kiểm tra cleanup: 81 tests booking pass, scoped Ruff và 64 links Markdown pass; VAD AST giữ nguyên, frozen JSON/JSONL/ảnh giữ nguyên sau chuẩn hóa newline Git. UI offline kiểm tra booking trước TTS, lỗi TTS không mất kết quả, từ chối không lưu, trace/XSS/mobile. Không gọi provider hoặc commit. Review độc lập không có lỗi quan trọng; giới hạn nhỏ có sẵn: khi bind port thất bại, CLI thoát trước khối đóng state.

Bổ sung cleanup launcher/setup: xóa `start-demo.cmd`; đổi tên entry/UI booking thành `scripts/voice_booking_demo.py/.html`, cập nhật launcher và tests. Không còn script setup Hybrid trong active tree; `scripts/setup.sh`/hook setup là template chung nên giữ nguyên. `eval/voice/requirements.txt` chỉ còn dependencies flow Google + LLM và decoder/VAD.

## Sắp xếp dữ liệu, tài liệu và services

- Datasets/results ghép theo tên `hybrid`, `google-llm-v1`, `stt-poc-experiments`, `template`; không có parent legacy. Raw/config/labels giữ nguyên byte, đường dẫn lịch sử được giải bằng provenance. `stt-poc-experiments` công bố manifest đã chuẩn hóa path; raw kết quả vẫn ở archive local, không phục hồi artifacts trung gian vào Git.
- Spec/plan hiện hành ở `docs/specs/google-llm-v1/` và `docs/plans/google-llm-v1/`; tài liệu Hybrid chuyển vào `docs/history/poc/`. Technical Book giữ nguyên.
- Các service booking vào package `src/services/voice_booking/`, imports/resource path/ROOT cập nhật; agent LLM và service template `llm.py` giữ vị trí riêng. Chỉ sắp xếp, không thay logic hoặc gọi provider.

## Đối chiếu hoàn thành và bàn giao

Implementation của luồng seed demo đã hoàn thành: Google STT V2 → LLM trực tiếp → workflow/seed → SQLite → Google TTS, UI booking và trace. Người dùng xác nhận happy-path A thành công, B hỏi chọn Vincom Đồng Khởi/Thảo Điền và hỏi lại khi thiếu hoặc nói xe 5 chỗ, C “tôi không đồng ý” trả chưa tạo yêu cầu. Ghi nhận nghiệm thu thủ công trong phạm vi seed demo, kết hợp với scenario/contract tests; không diễn giải thành benchmark mọi điều kiện audio.

Câu “Đúng nha” đã được kiểm tra text và audio tổng hợp: LLM trả confirm, không sửa slots. Trace người dùng gửi cho thấy truy vấn destination trả 0 candidate sau xác nhận; chưa có raw destination để kết luận nguyên nhân. Trace nay có query và previous_waiting_for để đối chiếu tiếp; không thêm regex hoặc tự đổi địa chỉ cho khớp seed. Thông tin thiết bị/môi trường thu chưa được cung cấp đầy đủ, ổn định TTS authentication gián đoạn vẫn là giới hạn cần theo dõi; không tự đánh dấu các dữ liệu đó đã có.

Các số đo/cấu hình VieNeu và mốc quota dưới đây là lịch sử; xem report. Code/setup/tests/dependency VieNeu superseded đã bị xóa theo yêu cầu cleanup mới; kết quả eval và hash lịch sử được giữ, mã đã commit có thể tra trong Git history. Commit chỉ gồm integration hiện hành, tests, cấu hình mẫu sạch, tài liệu duy trì và hai evidence JSON được chọn; không audio, weights, ledger, `.env` hoặc debug trung gian. Người dùng đã yêu cầu commit rõ ràng; không push.

## Trace UI — điều chỉnh hiện hành

- [x] Backend trả trace cho STT, LLM+validator, tra địa điểm, lưu booking và workflow; giữ đúng lỗi/contract audio, không thay quyết định nghiệp vụ. Thời gian gộp phải ghi rõ phạm vi, không giả timing riêng cho validator.
- [x] UI hiển thị trace các lượt gần nhất: transcript STT, slot cập nhật, phase, trạng thái/thời gian/lỗi từng bước; TTS/playback đo phía browser. Không key/token hoặc chain-of-thought; không lưu hội thoại vào Git/log.
- [x] Test thành công và lỗi/quota bằng doubles; kiểm tra UI, Markdown/Ruff và POC regression. Khi triển khai trace, Groq đạt cap cũ 100/100 nên dùng doubles. Người dùng sau đó yêu cầu bỏ cap local cho MVP; không reset ledger. Reload demo sau khi kiểm tra, không commit/push.

## Bỏ cap local Groq cho MVP — yêu cầu mới

- [x] `reserve_request` hỗ trợ `limit=None`; MVP chọn chế độ ghi usage không cap. POC/evaluator giữ mặc định cũ, không sửa các kết quả benchmark lịch sử.
- [x] Ledger cũ được giữ nguyên. Test seed 100 lượt rồi ghi tiếp 101/102 bằng HTTP double; vẫn kiểm tra lỗi ledger, provider 429 và no retry.
- [x] Cập nhật AGENTS/runbook/config comment, reload demo; giữ model Free hiện tại và business logic/LLM.

## Thay provider Google Cloud — yêu cầu hiện hành

Phạm vi chỉ là tích hợp STT/TTS của MVP; POC Hybrid cũ giữ để demo riêng. Không sửa business logic, `AudioInput`, `SttResult`, `AudioReply`, LLM mọi lượt, session, seed hoặc repository. Các mô tả Deepgram/VieNeu phía dưới là lịch sử của đợt trước, được thay cho MVP bằng điều chỉnh này.

- [x] Contract tests RED: STT V2 `vi-VN`, WAV PCM16 mono 16 kHz, TTS WAV, ADC, no retry, lỗi/quota và logging không chứa nội dung nhạy cảm.
- [x] Adapter Google SDK dùng ADC; STT mặc định `chirp_2`/`asia-southeast1`, TTS `vi-VN-Chirp3-HD-Aoede`; model/voice/timeout/cap qua environment. Ledger Google riêng, giữ nguyên evidence/quota lịch sử.
- [x] Nối MVP/launcher/UI với Google, POC cũ sau đó đã xóa theo yêu cầu cleanup. Thêm smoke runner STT/TTS, E2E doubles qua LLM adapter/workflow thật và SQLite; không giả đã smoke live.
- [x] Cập nhật `.env.example`, dependencies, spec/runbook/report; chạy regressions/Ruff/links và review. Live cần ADC, project và APIs đã bật; không hardcode credentials hoặc tự cấu hình billing/tăng quota.

- [x] Sau khi người dùng bật APIs: smoke Google STT/TTS thật PASS; E2E live 4 lượt với audio tổng hợp PASS, booking đọc lại từ SQLite đúng. Browser phát audio Google đến ended; xem report/evidence riêng theo phiên bản code.
- [ ] Micro người thật A/B/C và theo dõi ổn định TTS: đã thấy một lỗi authentication gián đoạn sau smoke PASS; thêm diagnostic an toàn và bỏ client lỗi, UI kiểm tra lại PASS nhưng chưa chứng minh nguyên nhân hoặc hết lỗi vĩnh viễn. Không chốt nghiệm thu từ audio tổng hợp.

## Điều chỉnh NLU đã duyệt — 2026-11-19

MVP chuyển sang một request Groq `openai/gpt-oss-20b` cho mỗi lượt đang hoạt động; POC Hybrid cũ giữ nguyên. Các bước Task 1 về rules/fallback bên dưới là lịch sử triển khai, được thay bằng điều chỉnh này.

- [x] Mở rộng hợp đồng: intent, dialogue act (`provide/correct/select/confirm/deny/cancel/unclear`), cập nhật slot có evidence, candidate ID thuộc danh sách cho phép. Context gồm phase, câu hỏi gần nhất, slots và candidates/catalog seed.
- [x] Viết test RED rồi triển khai parser strict schema và validator; một request/lượt, ledger Groq cũ, không retry/fallback. Không tăng quota.
- [x] Workflow dùng kết quả đã validate, không regex để hiểu câu; correction ưu tiên hơn confirmation, ID lạ/partial/sai phase không được chọn. Chỉ tạo sau xác nhận toàn chuyến, không có cập nhật kèm theo.
- [x] Nối demo MVP; POC cũ sau đó đã xóa, launcher cũ đã xóa; kiểm tra scenario A/B/C, lỗi provider, UI booking/TTS và regression. Tests workflow dùng NLU doubles, không đánh đồng với chất lượng LLM.
- [x] Diagnostic live nhỏ trong quota còn lại, ghi số lượt/latency/kết quả thực; cập nhật report/runbook, review cuối. Micro A/B/C vẫn là gate riêng; không commit/push trong task này.

Các dịch vụ được inject qua interface Python `Protocol`; code chọn provider chỉ nằm ở nơi khởi tạo demo. MVP hiện dùng Google STT V2 qua `SttProvider` và Google TTS qua `TtsAdapter`; không tự chuyển provider. Deepgram/VieNeu chỉ còn là lịch sử, runtime đã xóa.

**Tech Stack:** Python và dependencies hiện có; SQLite local nếu chưa có booking service để reuse; Google Cloud Speech/TTS clients qua ADC, Groq hiện có, catalog seed và SQLite; VieNeu không còn được khởi tạo trong MVP. Workflow đơn giản theo state, chưa cần thêm planner/ReAct/framework.

**Spec:** [voice-booking-spec.md](../specs/2026-11-20-google-llm-v1-spec.md). Trạng thái: Google STT/TTS qua ADC và LLM mọi lượt; live smoke tổng hợp và user happy-path thành công, người dùng đã xác nhận các nhánh A/B/C; metadata micro và theo dõi ổn định còn giới hạn. [Báo cáo](../../../eval/results/google-llm-v1/report.md).

## Tiến độ cập nhật 2026-11-19

Nhánh `feature/voice-booking-basic` tách từ `origin/develop` tại `5a6e7e3`. Baseline đã commit tại `0d19696`; thay đổi seed + VieNeu + NLU LLM hiện chưa commit/push. POC mặc định được giữ nguyên, booking bật riêng bằng `--booking-prototype` hoặc `start-booking-demo.cmd`.

| Task | Trạng thái / bằng chứng |
|---|---|
| 1 — Context và hỏi bổ sung | Hoàn thành implementation và kiểm tra controller/scenario |
| 2 — Địa điểm và repository | Hoàn thành trong phạm vi seed: sáu địa điểm/alias, chọn candidate, SQLite lưu/đọc lại source seed và tọa độ null. Google giữ tùy chọn, chưa live-tested |
| 3 — Audio/STT/TTS/UI | Hoàn thành Google STT V2/TTS qua ADC; WAV, playback, UI/HTTP, trace và lỗi TTS đã kiểm tra |
| 4 — Kiểm chứng/bàn giao | Code/scenarios, Google live tổng hợp và UI/review đạt; người dùng xác nhận luồng seed thành công. Người dùng xác nhận A/B/C trong seed demo; chưa có đầy đủ metadata thu hoặc chứng minh ổn định mọi điều kiện |

Checkbox đã đánh dấu dựa trên code/tests hoặc bằng chứng waveform/playback thật được ghi trong report. Test doubles không thay smoke micro người thật; Google live không còn là gate của demo seed. Dùng `unittest discover` standalone, tránh application fixtures LangGraph không liên quan. Một số tên test được gộp theo hành vi vào scenario/controller tests; các assertion nằm trong `tests/test_voice/`.

## Ràng buộc chung

- Một người dùng, một phiên, một lượt xử lý tại một thời điểm trên localhost; địa bàn/catalog/micro/browser và điều kiện âm thanh xác định trước.
- Không cache, Redis, auth/JWT/tickets/ownership mới, idempotency/race/đối soát tự động, quote-pricing-dispatch mới, streaming WSS/WebRTC, RAG/HITL hoặc tối ưu latency trong plan đầu.
- Không bỏ cơ chế an toàn có sẵn, không mở public hoặc gửi booking thật; key luôn server-side, không vào logs/UI/Git. Không sửa `frontend/`, PRD, hooks hoặc frozen evidence POC.
- MVP dùng cap Google STT/TTS cấu hình environment (mặc định 600 giây/10000 ký tự). Groq MVP không còn cap local theo yêu cầu mới nhưng vẫn ghi ledger; không reset/top-up/paid fallback/automatic retry. Các cap Deepgram/Groq POC cũ chỉ là lịch sử.
- Chỉ commit khi người dùng yêu cầu riêng. Tài liệu/debug trung gian lưu ignored scratch/archive; chỉ giữ deliverables chính, report cuối và metadata không có path cá nhân.

## Review Focus

1. Câu “bảy chỗ” phải giữ đúng hai địa điểm của lượt trước — Task 1.
2. Khách cung cấp cả ba trường trong một câu: không hỏi lại phần đã rõ — Task 1.
3. Resolver trả nhiều/không có candidate: hỏi chọn hoặc bổ sung, không tự tạo địa điểm — Task 2.
4. “Không đồng ý” hoặc “ừ” ở sai bước: không tạo yêu cầu — Task 1/2.
5. Provider/repository lỗi: báo đúng, không tự retry hoặc dựng mã yêu cầu; TTS lỗi sau khi lưu vẫn giữ kết quả booking trên UI — Task 2/3/4.

## Chuẩn bị — không mở rộng thành dự án backend riêng

- [x] Kiểm tra branch/status và source/rules mới nhất; chọn nhánh làm việc riêng nếu bắt đầu implement. Không tự merge main/develop hoặc ghi đè code đồng đội.
- [x] Đọc POC, spec này và các service đang có; nếu backend booking/address service đã được đồng đội triển khai thì tái sử dụng qua port. Không chờ toàn bộ contract FE để làm prototype nội bộ.
- [x] Chốt cấu hình demo: sáu địa điểm seed TP.HCM, xe 4/7 chỗ, một phiên localhost, VieNeu CPU/ONNX FP32 4 threads; runtime/model đã setup. Không coi seed là xác minh địa chỉ Google Maps.
- [ ] Ghi browser, micro, người thử và môi trường âm thanh thực tế khi smoke A/B/C; hiện chưa có bằng chứng micro người thật cho toàn luồng mới.
- [x] Dùng môi trường riêng hiện có; nếu thiếu app dependencies thì cài trong môi trường ignored. Lệnh tests bên dưới dùng `$mvpPython` trỏ tới Python đó; không giả định môi trường POC có đủ toàn bộ app deps.

## Task 1 — Hội thoại có context và hỏi phần thiếu

**Files:** create `src/services/voice_booking/flow.py`, `src/services/voice_booking/contracts.py` (types và Protocol dùng chung, không import SDK provider), `src/agents/booking_understanding.py`, `src/agents/voice_booking_prompt.md`; test `tests/test_voice/test_basic_dialogue.py`. Không rewrite graph/template hiện có.

**Interfaces:** `BookingSession` có session_id, phase, pickup/destination raw/candidates/confirmed, vehicle_seats 4/7 và câu hỏi đang chờ. `SlotPatch` phân biệt field không cập nhật và field được khách cung cấp. `DialogueReply` có text/phase và `booking: BookingRequest | None` lấy từ repository sau khi lưu thành công; không chỉ trả booking_id vì UI cần toàn bộ thông tin đã lưu. `BookingRequest` được định nghĩa ở Task 2.

Đặt các type hợp đồng liên task và Protocol trong `src/services/voice_booking/contracts.py`; các task sau bổ sung tại đây, không định nghĩa lại type theo provider. `VoiceBookingFlow` nhận NLU/resolver/repository qua constructor; controller nhận STT/TTS, chuyển transcript vào flow. Workflow không import engine/SDK/provider exceptions.

- `LlmBookingUnderstanding.parse(text: str, session: BookingSession) -> SlotPatch` async.
- `VoiceBookingFlow.handle_text(session_id: str, text: str) -> DialogueReply` async; sử dụng các ports Task 2/3 qua injection.

- [x] Viết tests `test_full_request_keeps_all_slots`, `test_natural_travel_request_without_booking_keyword`, `test_missing_pickup_asks_pickup`, `test_seven_seats_uses_existing_context`, `test_generic_car_asks_four_or_seven_seats`, `test_yes_outside_confirmation_does_not_submit`, `test_ambiguous_confirmation_asks_again`, `test_rejection_does_not_submit`. Assert thông tin cũ được giữ, xe 4/7 được phân biệt, không hỏi lại trường đã rõ và zero create calls trước đồng ý. Đối chiếu bảng hội thoại phần 5 của spec.
- [x] Run: `& $mvpPython -m unittest discover -s tests/test_voice -p test_basic_dialogue.py -q`; Expected RED đúng behavior/type còn thiếu.
- [x] Implement state tuần tự Collect → ResolveAddress → Confirm → Create → Done. Hướng dẫn câu nói, template hỏi phần thiếu; rules theo context, Groq tối đa một fallback/lượt. Schema/prompt MVP riêng không sửa frozen POC. Không thêm giá/ID do LLM sinh hoặc classifier/planner vòng lặp.
- [x] Run lại; Expected PASS bằng doubles, không API. Trước khi chuyển sang Task 2 phải chứng minh session giữ được thông tin qua nhiều lượt.
- [x] Sửa lỗi tiếp nối hội thoại: xác nhận có từ lễ phép không ghi đè địa chỉ; “không” khi hỏi địa điểm yêu cầu sửa địa điểm, giữ các slot khác; số chỗ trả lời ngắn theo câu hỏi đang chờ. Test chuỗi xác nhận đến booking và trường hợp đồng ý có điều kiện không được tạo yêu cầu.

## Task 2 — Đối chiếu địa điểm seed và lưu yêu cầu thử nghiệm

**Files:** `src/services/voice_booking/tools.py`, `src/services/voice_booking/places.json`; tests `tests/test_voice/test_basic_booking_tools.py`, `tests/test_voice/test_seeded_booking.py`. SQLite runtime ở `.venv/voice-booking/requests.sqlite3`, ngoài Git.

**Consumes:** session/patch/flow Task 1. **Produces:** async `AddressResolver.search(query: str) -> list[AddressCandidate]`; `BookingRepository.create(request: ConfirmedTrip) -> BookingRequest`. Seed candidate có ID `seed:*`, nhãn, `source=seed`, tọa độ nullable; không giả Google place ID. ConfirmedTrip có pickup/destination đã được khách chọn và vehicle_seats; BookingRequest có id/created_at/trip/status `RECEIVED`.

- [x] Tests `test_no_candidate_asks_for_details`, `test_multiple_candidates_require_selection`, `test_approximate_match_is_not_verified_house_number`, `test_google_error_blocks_submission_without_retry`, `test_confirmed_request_is_persisted_and_readable`, `test_repository_failure_does_not_return_fake_id`, `test_unknown_write_outcome_is_not_reported_as_absent`. Assert từng candidate được khách xác nhận trước summary; record có id/created_at/trip/status `RECEIVED`, đọc được sau khi mở lại repository; lỗi không tự gọi lại provider/create.
- [x] Run: `& $mvpPython -m unittest discover -s tests/test_voice -p test_basic_booking_tools.py -q`; Expected RED.
- [x] Implement Google adapter tối thiểu cho địa bàn chọn; không cache. Flow hỏi chọn/xác nhận khi cần; chưa xác minh được thì chưa tạo. Persist một request thông thường sau đồng ý, trả đầy đủ `BookingRequest` từ repository. Phân biệt ghi thất bại với chưa xác định kết quả ghi: phản hồi trung thực, không giả ID, không khẳng định không có record khi có thể đã ghi; chưa xây đối soát tự động. Chưa auth/idempotency/worker dispatch/quote API.
- [x] Run lại; Expected PASS. Kiểm tra file DB mở lại vẫn có record đã tạo. Live Google test tách riêng sau khi có key/budget; không gọi provider trong unit tests.
- [x] Seed resolver hiện hành: match alias có/không dấu, unknown trả rỗng, “Vincom” có hai candidate; chọn “số hai” trong cùng session; SQLite roundtrip giữ source seed và tọa độ null. Google adapter đã viết ở baseline nhưng chưa kiểm chứng online, không làm gate đợt này.
- [x] Sửa khớp tên seed: nhận tên hiển thị không kèm phần thành phố, khung câu lễ phép và hậu tố TP.HCM rõ ràng; không ép khớp địa điểm khác thành phố/phủ định/hai lựa chọn. Bỏ “bằng xe … chỗ” khỏi slot địa điểm; no-result hướng dẫn catalog. UI hiển thị raw slots đang hiểu. Bộ booking hiện có 58 tests đạt; chưa thay bằng chứng micro người thật.

## Task 3 — Nối audio, TTS và UI demo nội bộ

**Files:** `scripts/voice_booking_demo.py`, `scripts/voice_booking_demo.html`, `src/services/voice_booking/contracts.py`, `src/services/voice_booking/stt.py`, `src/services/voice_booking/runtime.py`; VieNeu ở `src/services/voice_booking_vieneu.py`, `scripts/voice_booking_tts_worker.py`, `scripts/setup_vieneu_tts.py`, `eval/voice/requirements-vieneu.txt`, `start-booking-demo.cmd`. Tests trong `tests/test_voice/`, gồm `test_vieneu_tts.py` và `booking_ui_check.js`; regression `tests/test_voice_demo.py`. Không sửa `frontend/` trên main.

**Consumes:** flow/repository/resolver Task 1/2 và audio processing POC. **Produces:** async `TtsAdapter.synthesize(text: str) -> AudioReply` với bytes/mime; entrypoint chỉ phục vụ booking, cùng session qua các lượt. Routes nội bộ có thể `POST /api/booking/start`, `/api/booking/text`, `/api/booking/audio`; routes POC cũ đã xóa trong cleanup. Đây không phải public API contract của MVP.

**STT contract:** `SttProvider.transcribe(audio: AudioInput) -> SttResult` async; `AudioInput` là WAV bytes PCM16 mono 16 kHz. Các trường `SttResult` và mã `SttError` theo phần “Interface và adapter provider” của spec. `DeepgramSttAdapter` bọc `eval/voice/deepgram_stt.py`, tái sử dụng ledger/quota/no-retry; không copy engine hoặc sửa frozen evidence. Khởi tạo adapter ở server và inject vào controller; UI không chọn hay xử lý SDK provider.

- [x] Viết contract tests `test_stt_adapter_returns_normalized_result`, `test_empty_transcript_does_not_enter_booking_flow`, `test_stt_errors_are_normalized_without_secrets`, `test_stt_adapter_does_not_retry_or_switch_provider`, `test_controller_accepts_alternative_stt_double`. Assert trường/đơn vị đúng spec, giữ nguyên audio gửi engine, lỗi giữ `outcome_unknown`; đổi sang fake implementation cùng interface không cần sửa NLU/workflow/UI. Không dùng Google live để chứng minh khả năng thay adapter.
- [x] Run: `& $mvpPython -m unittest discover -s tests/test_voice -p test_stt_contract.py -q`; Expected RED trước khi có hợp đồng/adapter, PASS sau khi ánh xạ engine hiện có. Không gọi provider thật trong contract tests.
- [x] Implement Protocol/types và `DeepgramSttAdapter.transcribe(audio: AudioInput) -> SttResult` async; đưa lời gọi engine blocking ra khỏi event loop, chuẩn hóa kết quả/lỗi theo spec. Giữ normalization/VAD ở audio boundary; không bổ sung provider VAD ngầm. Chỉ thêm cấu hình server-side để chọn adapter đang hỗ trợ; chưa cài SDK Google hoặc framework multi-provider.

Response nội bộ giữ `booking` độc lập với kết quả TTS (`audio` hoặc `audio_error`): không để lỗi tổng hợp audio xóa record thành công khỏi response. UI render booking ngay khi nhận kết quả lưu; không chờ synthesize/playback. Có thể trả booking/text trước rồi lấy audio ở request nội bộ riêng; không yêu cầu streaming.

- [x] Tests `test_audio_transcript_enters_current_booking_session`, `test_question_and_confirmation_are_spoken`, `test_rejection_keeps_repository_empty`, `test_stt_error_does_not_call_booking`, `test_groq_error_does_not_submit_or_retry`, `test_tts_error_is_visible_without_fake_audio`; fake STT/Groq/TTS ở boundary, controller/repository dùng logic thật.
- [x] Thêm kiểm tra UI `test_saved_booking_details_are_displayed`, `test_no_success_before_persistence`, `test_booking_result_does_not_wait_for_tts`, `test_tts_failure_preserves_booking_result`, `test_rejection_shows_no_new_booking`. Assert khối kết quả có đúng id/created_at/pickup/destination/vehicle_seats/status từ record; TTS chậm/lỗi không che kết quả đã lưu, không gọi create lần nữa. Kiểm tra DOM/hành vi UI bằng công cụ sẵn có, không chỉ tìm chuỗi trong HTML.
- [x] Run: `& $mvpPython -m unittest discover -s tests/test_voice -q`; Expected RED cho mode chưa có.
- [x] Implement mode prototype trên UI POC: micro Start/Stop → transcript → flow → câu trả lời/TTS → nghe xong mới cho lượt kế tiếp. Hiển thị câu hỏi hiện tại; sau khi lưu thành công hiển thị khối kết quả gồm mã yêu cầu, thời gian tạo, điểm đón/đến, loại xe 4/7 chỗ và nhãn “Đã ghi nhận yêu cầu thử nghiệm” (`RECEIVED`). Dùng dữ liệu record, không dựng từ transcript; không thông báo đã có tài xế. Trước khi lưu chỉ hiện chờ xác nhận/lỗi, từ chối hiện “Chưa tạo yêu cầu”. Giữ khối kết quả nếu TTS lỗi và báo lỗi audio riêng; không dựng giao diện sản phẩm mới.
- [x] Adapter VieNeu CPU đã trả WAV mono 48 kHz thật; hai mẫu đo wall 16,03 giây cold và 5,05 giây lượt tiếp theo. Browser phát hết câu mở đầu 5,76 giây, `ended=true`, không có media error; không mock TTS ở bước này. Chưa coi đây là đánh giá chất lượng giọng đọc hoặc latency toàn luồng.
- [x] Run lại; Expected PASS. Chạy lại standalone tests Hybrid liên quan để mode mặc định POC không bị regression. Không gọi API chỉ vì trang mở; không tự retry khi lỗi.

## Task 4 — Kiểm chứng luồng cơ bản và bàn giao đợt 1

**Files:** test `tests/test_voice/test_basic_booking_scenarios.py`; cập nhật `docs/google-llm-v1/runbook.md` với mode prototype. Sau chạy thực, lưu đúng một report cuối `eval/results/google-llm-v1/report.md`; không sinh report giả trước khi có kết quả.

**Consumes:** UI/audio/flow/tools/TTS đã nối. **Produces:** ba kịch bản có expected/actual rõ và bằng chứng request đã lưu, kết quả UI, transcript, phản hồi audio, thời gian/usage cơ bản; không bộ benchmark diện rộng. Dùng các bước chi tiết tại phần 8 của spec, không tạo thêm tài liệu kịch bản riêng.

- [x] Viết `test_scenario_a_complete_booking`: đủ thông tin → khách xác nhận hai candidate → summary → đồng ý → đúng một record mới. Assert không create trước đồng ý; mở lại repository đọc đúng dữ liệu; UI hiển thị đầy đủ record và audio đọc đúng ID.
- [x] Viết `test_scenario_b_clarification_in_same_session`: chỉ có điểm đến → bổ sung điểm đón mơ hồ → chọn candidate → “Bảy chỗ” → summary/đồng ý. Test double Google trả hai candidate để nhánh mơ hồ ổn định. Assert cùng session, không mất dữ liệu/hỏi lại trường đã rõ, chưa create khi thiếu/chưa xác minh; cuối luồng một record đúng và UI/TTS khớp.
- [x] Viết `test_scenario_c_rejection`: đủ dữ liệu và xác nhận địa điểm → summary → “Không đặt nữa”. Assert zero create calls, số record không tăng; UI/TTS nói chưa tạo yêu cầu, không có mã mới hoặc thông báo thành công.
- [x] Run: `& $mvpPython -m unittest discover -s tests/test_voice -p test_basic_booking_scenarios.py -q`; Expected RED trước khi integration đủ, PASS sau nối hoàn chỉnh. Mỗi kịch bản dùng session mới và đối chiếu số record trước/sau. Kiểm tra lỗi kỹ thuật bằng doubles ở Task 2/3, không cố gây lỗi live/tiêu quota; không mở scope duplicate/race/security/every-error-branch.
- [x] Micro A / happy-path seed — người dùng báo flow đặt xe theo seed map demo thành công. Đây là xác nhận thủ công; không tự tạo nhãn audio, thiết bị hoặc số đo còn thiếu.
- [x] Micro B — người dùng xác nhận nhánh hỏi chọn Vincom Đồng Khởi/Thảo Điền và hỏi lại 4/7 chỗ khi thiếu hoặc nói 5 chỗ. Phần tiếp nối/lưu record được kiểm tra thêm bằng scenario/controller; không dựng bản ghi micro chi tiết chưa có.
- [x] Micro C — người dùng nói “tôi không đồng ý”, agent trả chưa tạo yêu cầu; test repository/scenario xác minh zero create calls. Không tự tạo số liệu record-count của lượt người dùng.
- [ ] Người thử nghe và đối chiếu câu hỏi, địa danh, loại xe, mã yêu cầu; ghi expected/actual và điều kiện thu vào report. Phân biệt lỗi STT, NLU và TTS. Chỉ chốt `BASIC_VOICE_BOOKING_VERIFIED` khi A/B/C đạt trong điều kiện đã công bố; không dùng text/doubles hoặc riêng playback câu mở đầu để thay thế.
- [x] Trong report cuối, ghi riêng controller/doubles và live; đánh dấu A/B/C đạt/chưa đạt kèm bằng chứng, không dùng text thay audio. Với B, dùng alias “Vincom” trả hai candidate từ catalog seed; không coi seed là bằng chứng Google live. Ghi giới hạn, provider usage và điều kiện chạy; audio không commit vào Git.
- [x] Chạy relevant tests, scoped Ruff/JS syntax/Markdown links; kiểm tra POC regression. Các checks full repo trước push theo CONTRIBUTING; báo dependency thiếu/lỗi có sẵn, không disable hook/check để xanh.
- [x] Dọn thư mục, archive scratch nếu cần audit, giữ final deliverables và không path cá nhân/credentials. Ghi trạng thái BASIC_VOICE_BOOKING_VERIFIED hoặc blocker thật. Không claim toàn bộ MVP/FE main đã hoàn tất. Chưa commit/push nếu người dùng chưa yêu cầu.

## Deferred — không phải task ngầm của đợt 1

Cache/tuning; idempotency/race/đối soát; auth/JWT/quyền/session isolation; quote/pricing/dispatch; realtime WSS/WebRTC; tích hợp FE chính; RAG/HITL và evaluation đầy đủ PRD. Những phần này không bị xóa khỏi yêu cầu sản phẩm, sẽ có plan riêng sau khi kiểm chứng được vòng voice → yêu cầu đã lưu → TTS.

## Tự review và thực thi

Plan chỉ có 4 task triển khai phụ thuộc nối tiếp, không có mục tiêu toàn bộ P0. Đã thực thi và review độc lập; các lỗi dấu phẩy trong câu xác nhận, VAD helper, phân loại lỗi commit và pin model revision đã có regression tests. Interface sản phẩm/FE main chưa thay đổi. Phần code, tests và playback VieNeu đã hoàn thành; **còn nghiệm thu micro A/B/C cùng đánh giá nội dung giọng đọc**, chưa chốt `BASIC_VOICE_BOOKING_VERIFIED`.

## Lịch sử điều chỉnh 2026-11-19 — seed + VieNeu local CPU (đã archive)

- [x] Giữ seed resolver và provenance `source=seed`; Google Maps vẫn tùy chọn, không làm gate demo.
- [x] Thay TTS bằng `src/services/voice_booking_vieneu.py` và `scripts/voice_booking_tts_worker.py`; gỡ implementation/dependency/test/launcher TTS cũ khỏi active tree.
- [x] `eval/voice/requirements-vieneu.txt` pin SDK 3.8.4; cài riêng `.venv/vieneu`, không ảnh hưởng Python POC. Model CPU/ONNX FP32, 4 threads, preset; không GPU/cloning/training hoặc retries.
- [x] `scripts/setup_vieneu_tts.py` preflight dung lượng, tải chọn lọc ~540 MiB, giữ hash/revision ignored; synthesize offline, không tải weights ngầm.
- [x] Launcher dùng `--tts-provider vieneu`, giữ POC cũ và cap STT/NLU; UI công bố VieNeu CPU.
- [x] Kiểm chứng audio VieNeu CPU thực và playback UI: WAV 48 kHz giải mã được; browser phát đến `ended=true`, không có media error. 49 tests booking và 69 regression POC đạt.
Smoke micro A/B/C và ghi điều kiện thu được theo dõi duy nhất ở phần Chuẩn bị/Task 4 phía trên, không đánh dấu hoàn thành từ audio tổng hợp.

### Sửa lỗi duy trì hội thoại sau kiểm thử thủ công

Đã tái hiện và sửa ba lỗi ở lớp hiểu câu trả lời/chuyển state, không phải session ID bị mất; review bổ sung case câu đáp ngắn “Vâng ạ”. Bộ booking hiện có 54 tests đạt; UI đã đi đến booking với “Dạ, đúng rồi ạ” → “Vâng, chính xác ạ” → “Dạ tôi đồng ý nhé”, cùng session. Đây là bằng chứng text/controller/UI với TTS giả lập lỗi, chưa thay nghiệm thu micro A/B/C. Demo vẫn dùng Start/Stop từng lượt; chỉ bấm Bắt đầu phiên mới một lần cho mỗi cuộc hội thoại, không reset giữa các câu.


### Kiểm tra NLU LLM mọi lượt

68 tests booking, 69 regression POC, UI fixture và review đạt. Live text đã kiểm chứng A 5 lượt (fingerprint trước refinement cuối), B/C 10 lượt (cấu hình cuối), đối chiếu trip/slot và không submit khi sửa hoặc đồng ý có điều kiện; xem report/evidence, không dùng làm accuracy hoặc nghiệm thu micro. Groq hiện 88/100 lượt reserved, còn 12; Deepgram 468/600 giây. Những probe/vòng lỗi trước vẫn tính quota. Full pytest thiếu pytest_asyncio; full Ruff 8 lỗi có sẵn ở logging scripts. Không commit/push. Micro A/B/C vẫn chưa đánh dấu hoàn thành.


### Kết quả tích hợp Google

80 tests booking (12 tests Google, gồm E2E qua adapter Google + LLM adapter + workflow + SQLite + TTS bằng SDK doubles), 69 regression POC đạt; scoped Ruff và pip check sạch. UI/HTTP fixture vẫn hiển thị booking trước TTS và giữ khi TTS lỗi; browser thật 8768 xác minh Google/Google/LLM. Đã dừng đúng tiến trình VieNeu cũ còn chiếm port trước khi kiểm tra config mới. Review độc lập không thấy Critical/Important defect.

Preflight ADC và smoke `--live` trả authentication trước inference vì máy chưa có ADC/project; **chưa kiểm chứng STT/TTS Google thật**, chưa có số đo chất lượng/latency cloud mới. Full pytest thiếu pytest_asyncio; full Ruff còn 8 lỗi có sẵn trong logging scripts. Không commit/push hoặc thay đổi billing/API/IAM tự động.

Kiểm tra sau sắp xếp: 81 booking tests, scoped Ruff và UI fixture offline đều pass; 16 JSON/JSONL/ảnh/dataset giữ nguyên byte, 167 link Markdown hợp lệ. Review độc lập xác nhận seed/ledger và provenance mapping; không gọi provider hoặc rerun benchmark.

Công bố metadata POC theo yêu cầu: đổi `stt-baselines` thành `stt-poc-experiments`, bỏ folder private. Bốn manifest vào Git với 57 audio_path được chuẩn hóa; bản audit/hash ở archive ignored và provenance đối ứng. Không đổi nhãn/audio hashes/số đo hoặc xem chúng là baseline của Google + LLM.

Cập nhật tổ chức POC: Hybrid là kiến trúc cuối của POC, gom ở `eval/datasets/poc/`, `eval/results/poc/`, `docs/history/poc/`. Các thử nghiệm trước Hybrid, kể cả nhóm stt-poc-experiments vừa công bố, đã chuyển vào archive ignored theo yêu cầu mới; các ghi chú công bố bên trên là lịch sử. Giữ nguyên hai manifest Hybrid cùng raw/config/measurements và hash; không trộn bộ test, rerun hoặc thay logic runtime.
