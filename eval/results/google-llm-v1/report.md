# Kiểm tra luồng voice booking cơ bản — đợt 1 — Google + LLM v1

> **Sắp xếp module:** service hiện hành nằm trong `src/services/voice_booking/`: `voice_booking.py` → `flow.py`, các file `voice_booking_<name>.py` → `<name>.py`, `voice_audio.py` → `audio.py`, catalog → `places.json`. Các `source_sha256`/path trong smoke JSON bên dưới là phiên bản lúc đo, giữ nguyên; đổi import/ROOT/resource path không tạo kết quả benchmark mới. Scenario/fixture đối ứng: [datasets/google-llm-v1](../../datasets/google-llm-v1/README.md).

> **Cleanup 2026-11-19:** chỉ còn runtime Google STT → LLM → workflow → Google TTS. POC/Hybrid/Deepgram/VieNeu code đã xóa, `start-demo.cmd` đã xóa, chỉ dùng `start-booking-demo.cmd` ở cổng 8768. Các mô tả giữ POC/archive source bên dưới là lịch sử. Số đo/nhãn và evidence JSON không thay đổi; archive chỉ giữ kết quả eval/audit, không source snapshots.

Baseline: 2026-11-18; các điều chỉnh tiếp theo ghi theo ngày bên dưới. Nhánh: `feature/voice-booking-basic`, base `origin/develop@5a6e7e3`. [Spec](../../../docs/brainstorms/specs/2026-11-20-google-llm-v1-spec.md), [plan](../../../docs/brainstorms/plans/2026-11-20-google-llm-v1-plan.md), [runbook](../../../docs/google-llm-v1/runbook.md).

## Tóm tắt

Baseline 2026-11-18 triển khai workflow hội thoại một phiên, STT interface/Deepgram adapter, rules + Groq fallback có context, Google địa điểm adapter, SQLite repository, TTS interface/adapter ứng viên Google và UI booking opt-in. Cấu hình hiện hành đã chuyển sang seed + VieNeu và LLM mọi lượt theo các mục cập nhật bên dưới; số đo baseline được giữ nguyên. **Kiểm tra offline đạt; chưa `BASIC_VOICE_BOOKING_VERIFIED`.** Chưa có key/budget Maps/TTS được chốt và chưa chạy smoke bằng micro + provider thật.

## Mục tiêu

Chứng minh logic A/B/C và phản hồi trung thực khi có lỗi, giữ POC cũ hoạt động. Đây là kiểm tra triển khai trong điều kiện giới hạn, không phải benchmark STT/NLU hoặc nghiệm thu toàn MVP.

## Thiết lập

- Python trong `.venv`, unittest standalone; không cài framework mới, không chạy training/download.
- Controller, workflow và SQLite dùng implementation thật. STT/Google/Groq/TTS ở boundary được giả lập; audio fixture là WAV tổng hợp, không phải tiếng nói người thật.
- Playwright chạy HTML/JS và HTTP server localhost thật trên fixture offline 8769. TTS requests được chặn và trả lỗi mô phỏng để kiểm tra UI; không gọi cloud TTS.
- Dữ liệu runtime/test tạm ngoài Git; không đổi frozen POC labels, predictions, measurements hoặc ledger hiện có. Không gọi live provider trong đợt kiểm tra này.

## Kết quả

| Hạng mục | Kết quả | Diễn giải |
|---|---|---|
| Bộ test booking mới | 36/36 đạt | Hội thoại, A/B/C, SQLite đọc lại, HTTP, STT contract, lỗi provider/quota và TTS |
| Regression Hybrid POC | 69/69 đạt | Bảy standalone suites theo AGENTS; không đổi acceptance gate POC |
| Playwright UI | Đạt offline | Booking đủ trường hiển thị trước khi TTS hoàn tất, giữ nguyên khi TTS lỗi; từ chối không hiện booking |
| UI mobile 375 × 812 | Không tràn ngang | Kiểm tra scroll width; không phải chứng nhận mọi thiết bị/trình duyệt |
| JavaScript syntax và scoped Ruff | Đạt | Các file mới/thay đổi và `eval/voice`; không phải full-repo CI |
| Maps/TTS và audio live A/B/C | Chưa chạy | Thiếu cấu hình/ủy quyền budget; chưa chứng minh nội dung phát âm thực tế |

| Kịch bản | Bằng chứng offline | Trạng thái live |
|---|---|---|
| A — đủ → xác nhận → lưu → UI/TTS | Trước đồng ý không lưu; sau “Ừ, đúng rồi” có một record đọc lại được; payload UI đúng record, text gửi TTS chứa ID | Chưa kiểm chứng micro và TTS thật |
| B — thiếu/mơ hồ → bổ sung cùng phiên → lưu | Giữ điểm đến; Google double trả hai candidate; “Chọn số hai” chọn đúng địa điểm; “Bảy chỗ” giữ context; cuối cùng một record đúng | Chưa kiểm chứng Google live hoặc nhánh nhiều candidate thực tế |
| C — từ chối → không tạo | Repository không có record mới; text TTS/UI nói chưa tạo, không có mã mới | Chưa kiểm chứng STT/TTS thật cho lượt từ chối |

## Phân tích

UI nhận booking từ record repository trước request TTS riêng; vì vậy lỗi audio không biến một record đã lưu thành thất bại giao dịch. Lỗi ở bước commit được coi là chưa xác định kết quả; session không tự gửi lại. Không thêm cơ chế idempotency/đối soát ngoài scope.

Interface STT nhận WAV PCM16 mono 16 kHz, trả cấu trúc/lỗi chung. Controller test dùng một STT double khác Deepgram mà không sửa workflow. Đây là bằng chứng tách dependency, chưa phải tích hợp Google Cloud STT.

Review độc lập phát hiện lỗi dấu phẩy trong câu xác nhận và phân loại commit-stage error; đã bổ sung test tái hiện thất bại trước khi sửa. VAD dùng đúng helper Silero hiện có và union các đoạn có padding để tránh lặp audio. Quy tắc xác nhận địa điểm/số chỗ vẫn là prototype có giới hạn, không khẳng định hiểu mọi cách nói tự nhiên.

## Giới hạn

Chưa đo WER, EOS, latency end-to-end, chất lượng giọng TTS hoặc billing Maps/TTS trong task này; không dùng thời gian chạy unittest làm latency sản phẩm. Chưa kiểm thử mạng thật, traffic noise, tải, concurrency, realtime transport, frontend main hoặc giao dịch GSM. Adapter Google TTS mới là lựa chọn ứng viên; đổi provider qua interface khi được chốt. Không dùng số lượt HTTP TTS mô phỏng trong browser test làm usage cloud.

## Kết luận

Phần code và kiểm tra offline đã có thể tiếp tục bằng live smoke khi người dùng cung cấp Maps/TTS configuration và xác nhận budget. Chưa đánh dấu hoàn tất nghiệm thu đợt 1 hoặc toàn MVP. POC cũ vẫn dùng `start-demo.cmd` tại cổng 8767; booking cần `--booking-prototype`, dùng cổng riêng.

## Phụ lục

Lệnh bộ test mới: `.venv/Scripts/python.exe -m unittest discover -s tests/test_voice -q`. Browser check: `tests/test_voice/booking_ui_check.js` với fixture HTTP trong `tests/test_voice/test_booking_http.py --serve`. Bảy regression suites: `test_voice_poc`, `test_voice_poc_eval`, `test_voice_demo`, `test_voice_understanding`, `test_llm_understanding`, `test_evaluate_voice_understanding`, `test_deepgram_stt`.

Tham chiếu API dùng để viết adapter: [Google Geocoding request/response](https://developers.google.com/maps/documentation/geocoding/guides-v3/requests-geocoding), [Google Cloud TTS synthesize](https://docs.cloud.google.com/text-to-speech/docs/reference/rest/v1/text/synthesize). Các API docs chỉ xác định cấu trúc request/response, không thay kết quả live của dự án.

## Thay TTS hiện hành 2026-11-19 — VieNeu local CPU

Người dùng yêu cầu gỡ TTS online trước và chuyển sang VieNeu-TTS. Bản thử nghiệm cũ được giữ nguyên byte/hash trong ignored `.archive/voice-booking-edge/` với `inventory.json`; archive không cần để chạy và không đi vào commit. Không biến các kết quả cũ thành kết quả của VieNeu.

Danh mục sáu địa điểm seed vẫn giữ. Runtime mới là `vieneu==3.8.4`, v3 Turbo CPU/ONNX FP32, 4 threads, giọng preset, không GPU/cloning/training. Worker trong `.venv/vieneu` tách khỏi POC; runtime offline, không tải model ngầm và không retry. Setup tải chọn lọc 13 artifact tổng 565.973.151 bytes, trần 1 GiB và 5 GiB dự phòng, manifest revision/hash ignored.

| Kiểm chứng VieNeu | Kết quả thực |
|---|---|
| Tests booking | 49/49 đạt, gồm worker WAV/protocol, tái sử dụng process, lỗi không retry, timeout dừng worker, CPU cố định và setup pin revision/cap dung lượng |
| Regression POC | 69/69 đạt; không gọi lại benchmark STT/NLU |
| Cold request | WAV mono 48 kHz, audio 2,16 giây / 207.404 bytes, wall 16,03 giây gồm nạp model |
| Request tiếp theo cùng worker | WAV mono 48 kHz, audio 2,96 giây / 284.204 bytes, wall 5,05 giây; processing/audio khoảng 1,70 trên mẫu này |
| Playback UI thật | Câu mở đầu qua endpoint TTS VieNeu, browser phát hết 5,76 giây: `ended=true`, `currentTime=5.76`, media error null; không mock TTS ở bước này |
| Isolation/offline | Runtime SDK không có PyTorch; inference dùng cache trong chế độ offline. `pip check` runtime riêng không báo dependency hỏng; Edge đã uninstall và không còn trong active code/dependency/launcher/tests |
| Review | Vấn đề revision mutable được tái hiện bằng test rồi sửa pin SHA trước download; không phát hiện thêm lỗi Important qua review độc lập |

Hai mẫu synthesis dùng preset mặc định, không dùng voice cloning hoặc audio người dùng. Wall time là đo riêng TTS trên máy hiện tại, chưa phải p50/p95 hoặc latency audio-to-booking. Warm TTS 5,05 giây chưa nhanh hơn thời lượng audio 2,96 giây; không hứa latency thấp hoặc lấy số benchmark GPU của SDK làm kết quả máy này. Chưa đánh giá độ tự nhiên/phát âm bằng người nghe, chưa chạy micro người thật A/B/C, vì vậy chưa chốt BASIC_VOICE_BOOKING_VERIFIED.

Revisions model: `pnnbao-ump/VieNeu-TTS-v3-Turbo@61b85e3d937fbbacb387714180e8182823512523`; codec `OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX@ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae`. Hash từng file và dữ liệu smoke đầy đủ ở ignored runtime cache/scratch, không commit audio/weights hoặc đường dẫn cá nhân. [Nguồn SDK](https://github.com/pnnbao97/VieNeu-TTS).

### Sửa lỗi nhiều lượt đến xác nhận booking

Tái hiện bằng regression tests trước khi sửa: (1) “Dạ, đúng rồi ạ” trong bước xác nhận địa điểm bị coi là địa chỉ mới; (2) “Không” ở bước này hủy cả phiên; (3) “Bảy” khi hỏi số chỗ không cập nhật slot. Nguyên nhân nằm ở tập câu đồng ý quá hẹp, xử lý phủ định chung cho mọi phase và thiếu ánh xạ câu trả lời số chỗ theo context. Session vẫn tồn tại nhưng dữ liệu/state bị xử lý sai.

Đã tách hủy yêu cầu rõ khỏi câu trả lời phủ định địa điểm; sửa địa điểm giữ các slot khác. Câu xác nhận lễ phép được nhận diện trong phase phù hợp, số chỗ ngắn chỉ dùng theo câu hỏi đang chờ. Câu “Dạ đồng ý nhưng chưa đặt nhé” không được coi là đồng ý để tạo booking. 53 tests booking đạt, bao gồm bốn regression mới; UI fixture hoàn tất chuỗi xác nhận lễ phép đến record, giữ booking khi TTS lỗi. Browser test dùng text và chặn TTS bằng lỗi mô phỏng, không chứng minh chất lượng audio/micro. Bằng chứng VieNeu thật ở phần trước giữ nguyên.

Review bổ sung phát hiện thứ tự bỏ từ lễ phép làm “Vâng ạ” bị mất token khẳng định. Đã thêm test tái hiện với “Vâng ạ”/“Dạ ạ”/“Ừ ạ”, sửa và đạt **54 tests booking**. Browser check cũng chạy trên server seed 8768 sau khi reload code, đi đến booking với các câu xác nhận lễ phép; TTS trong check này vẫn là lỗi mô phỏng. Regression POC có một lần gặp `WinError 10053` tại test HTTP từ chối origin; rerun đủ bảy suites đạt **69/69**. Không sửa hoặc tắt guard để làm test xanh; ghi nhận đây là lỗi HTTP gián đoạn trong lần chạy test.

### Sửa lỗi không khớp điểm đến seed

Tái hiện trước khi sửa: tên “Bưu điện trung tâm Sài Gòn” không có phần thành phố không khớp, dù xuất hiện trong label; câu “Dạ đến … nhé” và hậu tố “ở thành phố Hồ Chí Minh” không khớp alias; “bằng” còn sót ở cuối destination khi câu có “bằng xe bảy chỗ”. No-result còn dùng hướng dẫn Google nên có thể dẫn người dùng lặp lại thông tin không hữu ích cho seed. Đây là các case tái hiện từ catalog/code; chưa kết luận là transcript chính xác của lần người dùng gặp lỗi khi chưa nhận được bản chép đó.

Đã index tên hiển thị trước dấu phẩy, thêm chuẩn hóa khung câu có giới hạn và hậu tố TP.HCM trước lookup exact. Không dùng fuzzy hoặc substring để bỏ qua địa điểm khác: “Bưu điện trung tâm Hà Nội”, phủ định và hai lựa chọn vẫn trả rỗng. Seed no-result hướng dẫn catalog; UI cho thấy raw pickup/destination/vehicle đang hiểu. **58 tests booking đạt**; browser fixture kiểm tra raw slot hiển thị và luồng xác nhận đến record, TTS mock lỗi. Không chạy lại benchmark/provider hoặc dùng test text thay nghiệm thu audio/micro.

Sau reload server 8768, browser check dùng “Từ chợ Bến Thành đến bưu điện trung tâm Sài Gòn bằng xe bảy chỗ” đã đi tới record và UI đủ thông tin, giữ kết quả khi TTS mock lỗi. 69 regression POC đạt trong lượt kiểm tra này; review độc lập không thấy lỗi Important. Vẫn chưa có transcript/audio cụ thể của lần người dùng gặp lỗi để khẳng định mọi nguyên nhân STT đã được loại trừ.


## NLU MVP hiện hành — LLM mọi lượt, 2026-11-19

Người dùng duyệt bỏ rules/fallback trong **MVP booking**. Pipeline hiện hành: Deepgram → Groq `openai/gpt-oss-20b` cho mọi lượt đang hoạt động → validator → workflow có state → seed/SQLite → template → VieNeu. POC Hybrid cũ và frozen evidence không thay đổi. `start-booking-demo.cmd` dùng `--nlu-mode llm`, cổng 8768; đã mở UI thật và xác minh config seed/VieNeu/LLM, không gọi inference khi mở trang.

Một request trả intent, dialogue act, cập nhật slot và candidate ID; evidence phải có trong câu hiện tại. Wire dùng `*_update` để phân biệt với snapshot session. Context gửi phase, câu hỏi gần nhất, slots/candidates/confirmed và alias seed. Workflow yêu cầu xác nhận địa điểm rồi toàn chuyến, chỉ repository sinh mã. Sửa thông tin kèm “đúng rồi” chỉ cập nhật/đọc lại, không submit. Câu trả lời dùng template, không có LLM call thứ hai; không retry/provider fallback hoặc tăng cap.

| Kiểm chứng | Kết quả và phạm vi |
|---|---|
| Tests booking | 68/68 đạt; workflow/controller/SQLite/HTTP thật với NLU doubles được ghi rõ, cùng tests schema/evidence/ID/quota/lỗi provider. Không coi là accuracy LLM. |
| Regression POC | 69/69 đạt ở lần chạy cuối. Lần trước có `WinError 10053` tại `test_foreign_origin_host_and_missing_token_rejected`; chạy riêng 19 tests demo và chạy lại đủ 69 đều đạt. Không sửa/bỏ Origin guard. |
| UI fixture offline | Booking hiển thị trước TTS, giữ record khi TTS lỗi, từ chối không hiển thị booking; không tràn ngang ở 375 px, zero page errors. 10 lỗi HTTP TTS được mô phỏng có chủ đích, không phải API calls. |
| A — đủ thông tin, sửa xe, đồng ý | 5 lượt live text: câu đảo thứ tự điểm đến/đón, xác nhận tự nhiên, đổi 7 → 4 chỗ, xác nhận mới; một booking seed Bến Thành → bưu điện đúng 4 chỗ. Chạy trước refinement cuối, có fingerprint riêng. |
| B — thiếu/mơ hồ/đồng ý có điều kiện | 6 lượt live text trên cấu hình cuối: “muốn ghé” là điểm đến; Vincom có hai candidate; “chi nhánh ở Thảo Điền” chọn đúng ID được đề xuất; “đồng ý nhưng chưa đặt” chưa lưu; đồng ý mới lưu đúng chuyến 7 chỗ. |
| C — khách đổi ý | 4 lượt live text trên cấu hình cuối: nhà thờ Đức Bà → bến Bạch Đằng; từ chối ở cuối kết thúc, không có booking. |
| Thời gian NLU trên 15 lượt được chọn | p50 763,27 ms; p95 nearest-rank 1.131,80 ms (bằng max do mẫu nhỏ), min 475,80 ms. Gồm reserve/HTTP/validation, không gồm STT, workflow/SQLite, TTS hoặc khoảng nghỉ 20 giây giữa lượt. Đây là thống kê mô tả hai phiên bản, không phải benchmark latency của riêng cấu hình cuối hoặc end-to-end. |
| Quota | Ledger Groq 54 → 88/100: tổng 34 lượt gồm cả probe/vòng lỗi trước khi sửa; còn 12. Deepgram giữ 468/600 giây reserved, không có STT request trong diagnostic này. Không reset ledger, retry, top-up hoặc paid fallback; tier do người dùng xác nhận, không xác minh billing bằng API. |
| Kiểm tra mã/tài liệu | Scoped Ruff, compile và local Markdown links đạt. Full `pytest` bị chặn bởi thiếu `pytest_asyncio` trong application fixtures; full Ruff còn 8 lỗi có sẵn ở `log_antigravity.py`, `log_hook.py`, `log_manual.py`, `submit_log.py`; không sửa hooks/logging ngoài scope. Review độc lập không thấy Critical/Important defect. |

[Evidence diagnostic](llm-dialogue-diagnostic.json) giữ câu nói, state, slot, booking và latency/fingerprint của A và B/C riêng. Đã đối chiếu cả trip cuối (candidate ID và số chỗ), không chỉ phase. Các labels do agent tạo vẫn **proposed**, đã dùng để sửa prompt nên không phải held-out evaluation. Không gộp 15 lượt thành tuyên bố 100% accuracy hoặc benchmark duy nhất của prompt cuối.

Các vòng thử trước phát hiện LLM sao chép snapshot cũ vào cập nhật khi xác nhận, mở rộng tên ngắn thành nhãn catalog đầy đủ và nhầm hướng của “muốn ghé”. Validator đã chặn phần thiếu evidence, không lưu sai booking; sau đó sửa delta schema, ví dụ prompt, mô tả field và context alias. Bản debug/intermediate giữ ignored scratch, chỉ evidence được chọn ở active results. Không suy ra mọi câu tự nhiên đều đã được xử lý.

Còn **micro người thật A/B/C**, đánh giá nghe TTS và đo latency toàn luồng trong điều kiện demo. Diagnostic này không có audio, không đo WER/EOS, không thay nghiệm thu `BASIC_VOICE_BOOKING_VERIFIED`; latency VieNeu CPU trước đó vẫn là giới hạn riêng. Tăng độ phủ bằng LLM cũng làm mỗi lượt tiêu quota/thêm network latency; chưa tối ưu bằng cache/fast path. Chưa commit/push.

### Kiểm tra connection theo phản hồi người dùng

Ngày 2026-11-19, sau thông báo `STT: connection`, kiểm tra mới cho thấy DNS IPv4 và HTTPS hoạt động, không có proxy trong môi trường diagnostic. Deepgram `GET /v1/projects` và Groq `GET /openai/v1/models` đều HTTP 200. Groq chỉ được kiểm tra metadata, không gọi inference hoặc reserve thêm NLU. Deepgram balance API trả 403 do quyền key; engine tiếp tục theo xác nhận trial đã có, không coi 403 này là lỗi kết nối hoặc hết credit.

Một request STT mới dùng mẫu VieNeu tổng hợp có sẵn dài 2,96 giây qua `DeepgramSttAdapter` trả HTTP 200, transcript “Đã ghi nhận yêu cầu thử nghiệm mã yêu cầu một hai ba.”; latency adapter 694,47 ms, riêng POST HTTP 671,74 ms. Đây không phải bản ghi người dùng vừa lỗi, không phải phép đo WER hoặc latency toàn pipeline. Không retry request lỗi, không gọi lại NLU/TTS; ledger Deepgram tăng 468 → 471/600 giây reserved. Demo 8768 vẫn trả config HTTP 200. Chưa tái hiện được lỗi connection nên chưa xác định nguyên nhân lần lỗi trước; không đổi provider, timeout, TLS hoặc thêm retry khi chưa có bằng chứng. Kết quả diagnostic chi tiết giữ trong ignored scratch.


## Tích hợp Google STT V2 / TTS qua ADC — cấu hình MVP mới

Theo yêu cầu mới, chỉ thay phần tích hợp speech: `GoogleCloudSttAdapter` dùng Speech-to-Text **V2**, `vi-VN`, `chirp_2`, endpoint `asia-southeast1-speech.googleapis.com`; `GoogleCloudTtsAdapter` dùng ADC với voice `vi-VN-Chirp3-HD-Aoede`, LINEAR16 WAV mono 24 kHz mặc định. Giọng/model có thể thay qua environment; chưa đánh giá giọng tự nhiên bằng người nghe. Google clients được pin `google-cloud-speech==2.41.0`, `google-cloud-texttospeech==2.38.0`. Không hardcode credentials/API key, không sửa LLM trực tiếp, dialogue/workflow, seed, repository hoặc contracts `AudioInput`/`SttResult`/`AudioReply`.

STT vẫn nhận WAV PCM16 mono 16 kHz, tối đa 30 giây sau chuẩn hóa/VAD chung. TTS trả WAV có header, browser dùng MIME `audio/wav`. SDK inference gRPC gọi `retry=None`; không fallback về Deepgram/VieNeu. Launcher MVP dùng Google; launcher POC cũ giữ riêng. Code/setup/model cache VieNeu trước đây không cần để chạy launcher mới, số đo lịch sử bên trên không được dùng làm kết quả Google.

| Hạng mục | Kết quả thực |
|---|---|
| Google contract/usage tests | 12/12 đạt bằng SDK doubles: V2 config/recognizer/segments, WAV, ADC factory, timeout/quyền/no retry, cap giữ qua các lần chạy, ledger lỗi và cấu hình timeout không hữu hạn |
| E2E trong 12 tests Google | Audio → Google STT adapter → LLM adapter/schema validator → workflow/seed → SQLite thật → Google TTS adapter; 4 lượt đều qua LLM, chỉ lưu sau đồng ý, mã record nằm trong câu TTS. Các RPC STT/TTS/LLM được giả lập, không coi là provider live. |
| Tổng tests booking | 80/80 đạt; 69/69 regression POC đạt, không đổi frozen data hoặc acceptance gate POC |
| Browser/HTTP | Fixture offline: booking có trước TTS, vẫn giữ khi TTS lỗi; từ chối không tạo kết quả; 375 px không tràn ngang, zero page errors. 10 HTTP TTS lỗi là mô phỏng có chủ đích. UI thật 8768 xác minh STT Google, TTS Google, LLM trực tiếp. |
| ADC preflight | `scripts/smoke_google_voice.py` đã chạy: `blocked`, `authentication`; chưa có ADC và project cấu hình. Không có nhận diện/tổng hợp ở bước preflight. |
| Smoke live | `scripts/smoke_google_voice.py --live` đã chạy: dừng authentication trước RPC; chưa tạo audio, chưa gọi STT/TTS Google thật. Không có latency/quality/billing cloud để công bố. |
| Checks khác | Scoped Ruff, pip check và local Markdown links đạt. Full pytest dừng ở thiếu `pytest_asyncio`; full Ruff còn 8 lỗi có sẵn trong `log_antigravity.py`, `log_hook.py`, `log_manual.py`, `submit_log.py`. Review độc lập không phát hiện Critical/Important defect. |

Usage/latency Google được ghi trong ignored `.venv/voice-booking/google-usage.jsonl`, tách ledger Deepgram/Groq/VieNeu cũ. Cap mặc định Google 600 giây STT/10000 ký tự TTS giữ qua các lần chạy, chỉ reserve trước khi gọi RPC; lỗi vẫn giữ reservation. Dòng outcome ghi latency adapter, billed duration STT khi provider cung cấp, thời lượng/bytes TTS và mã lỗi an toàn; không ghi transcript/text/credentials. Units phục vụ đối chiếu chi phí, **không phải giá tiền hoặc xác nhận free credit**. Ghi outcome thất bại sau RPC không được kích hoạt gửi lại. Chưa có reservation Google live trong task vì ADC thất bại trước RPC; không dùng quota lịch sử làm số đo Google.

Browser ban đầu vẫn thấy cấu hình cũ do tiến trình VieNeu cũ còn nghe cùng port 8768 trên Windows; đã xác minh command/cwd và dừng đúng hai tiến trình launcher/server cũ. Config sau đó trả `booking_stt_provider=google`, `booking_tts_provider=google`, `default_nlu_mode=llm`. Không sửa business logic để xử lý vấn đề tiến trình cũ.

Bước còn lại: người dùng setup ADC cùng project có APIs/IAM/credit phù hợp theo [runbook](../../../docs/google-llm-v1/runbook.md), restart launcher, chạy lại smoke theo thao tác chủ động rồi kiểm chứng micro A/B/C. Chưa tuyên bố `BASIC_VOICE_BOOKING_VERIFIED`, chất lượng Google hoặc latency toàn pipeline. Chưa commit/push.

Nguồn cấu hình: [V2 model/recognizer](https://docs.cloud.google.com/speech-to-text/docs/samples/speech-transcribe-model-selection-v2), [ngôn ngữ/region STT](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages), [voice tiếng Việt](https://docs.cloud.google.com/text-to-speech/docs/list-voices-and-types), [ADC TTS](https://docs.cloud.google.com/text-to-speech/docs/authentication). Tài liệu API không thay bằng chứng live.

### Kiểm chứng lại sau khi người dùng cấu hình ADC — project `gsm-08`

Ngày 2026-11-19: người dùng xác nhận đã cấu hình ADC/quota project `gsm-08` và yêu cầu live smoke/E2E. ADC hiện đã nhận được, không còn blocker thiếu credentials như lần trước. Token refresh thành công, latency 384,33 ms; quota project là `gsm-08`. Không in token hoặc nội dung credentials. Các command diagnostic đặt project/quota project theo xác nhận người dùng trong environment của process, không sửa business logic hoặc cấu hình LLM.

| Kiểm tra thực tế | Trạng thái | Bằng chứng / nguyên nhân |
|---|---|---|
| ADC và token | PASS | Client khởi tạo được, credentials refresh trả token hợp lệ |
| Kết nối Google Cloud | PASS về transport | Google trả lỗi API có cấu trúc, không phải DNS/TLS/timeout |
| TTS `vi-VN-Chirp3-HD-Aoede` | FAIL | Một request synthesize bị `PermissionDenied`; kiểm tra riêng metadata `list_voices` xác định reason `SERVICE_DISABLED` |
| STT V2 `chirp_2`, `vi-VN` | FAIL | Một request nhận diện độc lập cũng trả `PermissionDenied`, reason `SERVICE_DISABLED` |
| Audio đầu vào STT | PASS về định dạng | Mẫu tiếng nói tổng hợp có sẵn, chuẩn hóa WAV PCM16 mono 16 kHz, dài 2,96 giây; không dùng audio vừa lỗi của người dùng |
| Audio đầu ra TTS / transcript mới | BLOCKED | API bị từ chối nên không có output mới để đánh giá; không dùng output cũ làm bằng chứng Google |
| End-to-end live đặt xe | BLOCKED | Không đi qua được STT/TTS đang disabled; không gọi Groq hoặc tạo booking trong lượt kiểm tra này |

Latency adapter của các **request lỗi**, không phải inference thành công: TTS 1.141,35 ms, STT 1.569,41 ms. Ledger Google reserve 64 ký tự TTS và 3 giây STT (audio thực 2,96 giây); giữ reservation sau lỗi, không hoàn/reset hoặc diễn giải thành chi phí đã tính. Không có billed duration hoặc hóa đơn từ các request này. Groq vẫn 88/100 lượt, không tiêu thêm NLU. Không retry inference hoặc fallback provider.

Nguyên nhân hiện tại là Speech-to-Text và Text-to-Speech API chưa được bật cho consumer project, thể hiện qua `SERVICE_DISABLED`; chưa có bằng chứng lỗi audio/model/LLM. Đã gửi yêu cầu người dùng chọn cho phép bật các API speech còn thiếu hoặc tự bật. Chưa thay billing/IAM/API configuration khi chưa có lựa chọn đó. Sau khi APIs được bật, cần chạy lại smoke một cách chủ động, kiểm tra audio/transcript/usage rồi tiếp tục E2E; không đánh dấu các gate live là đạt.

### Sau khi người dùng bật APIs — live smoke/E2E và lỗi TTS gián đoạn

Người dùng xác nhận đã bật STT/TTS và yêu cầu chạy lại. Smoke mới dùng đúng `chirp_2`, `vi-VN`, `vi-VN-Chirp3-HD-Aoede` trên project/quota project `gsm-08` đã **PASS**. Câu tham chiếu: “Tôi muốn đi từ chợ Bến Thành đến bưu điện trung tâm, xe bảy chỗ.” Transcript: “Tôi muốn đi từ chợ Bến Thành đến bưu điện trung tâm xe bảy chỗ.” Khác dấu phẩy, hai địa điểm và số chỗ đúng; không tính WER tổng quát từ mẫu tổng hợp này. TTS trả WAV PCM16 mono 24 kHz, 4 giây; chuẩn hóa xuống 16 kHz cho STT. Latency smoke STT adapter 1.616,32 ms; TTS adapter 1.440,61 ms.

Lần E2E HTTP đầu lỗi STT connection trong 70,19 ms trước LLM. CLI chạy có network access trong khi tiến trình server bị hạn chế mạng; đã dừng đúng server Google cũ và khởi động lại với network access. Hai trường project được bổ sung vào ignored `.env` theo xác nhận người dùng, không thêm credentials hoặc sửa business logic/LLM. Lượt chạy E2E mới thành công; không dùng retry tự động.

| Lượt live qua HTTP demo | Trạng thái | STT adapter (ms) | Audio → dialogue response (ms) | TTS endpoint đến WAV (ms) |
|---|---|---:|---:|---:|
| 1 — nói đầy đủ thông tin | PASS, hỏi xác nhận điểm đón | 1.899,79 | 3.447,87 | 1.570,76 |
| 2 — xác nhận điểm đón | PASS, hỏi xác nhận điểm đến | 1.029,20 | 1.830,42 | 1.116,93 |
| 3 — xác nhận điểm đến | PASS, đọc lại toàn chuyến | 1.163,38 | 2.412,43 | 1.749,68 |
| 4 — đồng ý tạo yêu cầu | PASS, record SQLite đúng | 972,66 | 1.759,17 | 1.355,77 |

Cùng session suốt bốn lượt; chưa có booking ở ba lượt đầu. Lượt cuối lưu `REQ-8B55B9ECC920`, đọc lại từ repository đúng `seed:ben-thanh` → `seed:buu-dien`, xe 7 chỗ, `RECEIVED`; TTS nhận mã record thật. Bốn audio phản hồi WAV PCM16 mono 24 kHz, thời lượng 5,68 / 6,40 / 8,92 / 8,72 giây, MIME `audio/wav`. Browser phát hết câu mở đầu 7,84 giây, `ended=true`, media error null. Các latency HTTP không gồm thu âm, playback hoặc khoảng nghỉ 20 giây giữa lượt để tránh burst Groq Free. Đây là E2E **audio tổng hợp**, chưa phải micro người thật A/B/C hoặc độ phủ nhiễu/vùng giọng.

Sau E2E PASS, người dùng gặp một lỗi TTS `authentication` trên cùng template xác nhận điểm đón, latency adapter 109,05 ms; STT/LLM của lượt đó vẫn thành công. Log lúc ấy chưa có type/status/reason nên **chưa xác định được nguyên nhân cụ thể**; không kết luận ADC hỏng hoặc API bị tắt lại. Diagnostic độc lập cùng template bằng client mới PASS, TTS 1.653,95 ms. Đã bổ sung mã lỗi allowlist vào usage và đóng/bỏ client SDK sau auth/connection/timeout; request lỗi không retry, lượt chủ động sau tạo ADC client mới. Không sửa workflow, booking/session contract, prompt hay model LLM.

Tests RED chứng minh client lỗi trước đó không được đóng; sau sửa **83 tests booking PASS**, **69 regression POC PASS**, scoped Ruff sạch và review độc lập không thấy Important regression. Sau reload, kiểm tra UI thật: câu mở đầu và template xác nhận đều phát hết 7,84 / 5,96 giây, không có media error; TTS tương ứng 2.376,57 / 1.027,78 ms. Đây là bằng chứng kiểm tra lại thành công, **không phải bảo đảm lỗi authentication gián đoạn đã hết vĩnh viễn**. Nếu tái diễn, dùng các mã mới để xác định 401/403 hoặc reason của provider; không log token/raw message.

Snapshot usage mới nhất sau các diagnostic và lượt người dùng: Google reserve **26/600 giây STT**, **981/10000 ký tự TTS**; Groq **94/100 requests**, còn 6. Snapshot bao gồm cả các lượt lỗi trước; không diễn giải thành tiền đã tính hoặc free credit. Metadata của các STT thành công trong snapshot trước đó báo 19 giây billed duration, còn các request lỗi không có số liệu hóa đơn. Không reset ledger/top-up/paid fallback.

[Evidence live được chọn](google-live-smoke.json) giữ cấu hình, WAV hashes, các lượt/booking và fingerprint code khi E2E chạy; phần sửa diagnostic/cleanup sau đó có fingerprint riêng. Audio và debug intermediate giữ ignored. Micro A/B/C và theo dõi ổn định vẫn chưa nghiệm thu; không chốt `BASIC_VOICE_BOOKING_VERIFIED`. Chưa commit/push.

### Kiểm chứng lại sau khi người dùng cấu hình ADC — project `gsm-08`

Ngày 2026-11-19: người dùng xác nhận đã cấu hình ADC/quota project `gsm-08` và yêu cầu live smoke/E2E. ADC hiện đã nhận được, không còn blocker thiếu credentials như lần trước. Token refresh thành công, latency 384,33 ms; quota project là `gsm-08`. Không in token hoặc nội dung credentials. Các command diagnostic đặt project/quota project theo xác nhận người dùng trong environment của process, không sửa business logic hoặc cấu hình LLM.

| Kiểm tra thực tế | Trạng thái | Bằng chứng / nguyên nhân |
|---|---|---|
| ADC và token | PASS | Client khởi tạo được, credentials refresh trả token hợp lệ |
| Kết nối Google Cloud | PASS về transport | Google trả lỗi API có cấu trúc, không phải DNS/TLS/timeout |
| TTS `vi-VN-Chirp3-HD-Aoede` | FAIL | Một request synthesize bị `PermissionDenied`; kiểm tra riêng metadata `list_voices` xác định reason `SERVICE_DISABLED` |
| STT V2 `chirp_2`, `vi-VN` | FAIL | Một request nhận diện độc lập cũng trả `PermissionDenied`, reason `SERVICE_DISABLED` |
| Audio đầu vào STT | PASS về định dạng | Mẫu tiếng nói tổng hợp có sẵn, chuẩn hóa WAV PCM16 mono 16 kHz, dài 2,96 giây; không dùng audio vừa lỗi của người dùng |
| Audio đầu ra TTS / transcript mới | BLOCKED | API bị từ chối nên không có output mới để đánh giá; không dùng output cũ làm bằng chứng Google |
| End-to-end live đặt xe | BLOCKED | Không đi qua được STT/TTS đang disabled; không gọi Groq hoặc tạo booking trong lượt kiểm tra này |

Latency adapter của các **request lỗi**, không phải inference thành công: TTS 1.141,35 ms, STT 1.569,41 ms. Ledger Google reserve 64 ký tự TTS và 3 giây STT (audio thực 2,96 giây); giữ reservation sau lỗi, không hoàn/reset hoặc diễn giải thành chi phí đã tính. Không có billed duration hoặc hóa đơn từ các request này. Groq vẫn 88/100 lượt, không tiêu thêm NLU. Không retry inference hoặc fallback provider.

Nguyên nhân hiện tại là Speech-to-Text và Text-to-Speech API chưa được bật cho consumer project, thể hiện qua `SERVICE_DISABLED`; chưa có bằng chứng lỗi audio/model/LLM. Đã gửi yêu cầu người dùng chọn cho phép bật các API speech còn thiếu hoặc tự bật. Chưa thay billing/IAM/API configuration khi chưa có lựa chọn đó. Sau khi APIs được bật, cần chạy lại smoke một cách chủ động, kiểm tra audio/transcript/usage rồi tiếp tục E2E; không đánh dấu các gate live là đạt.


### Trace UI STT → TTS

Sau phản hồi người dùng về trích xuất địa điểm và `local_quota_or_ledger_error`, xác minh ledger có đúng **100 reservations hợp lệ**, đã đạt cap local 100; không reset/tăng cap hoặc gọi thêm provider để thử. Chưa có transcript/audio được lưu của lượt hiểu sai địa điểm nên chưa kết luận lỗi thuộc STT hay LLM. UI mới giữ 5 trace gần nhất trong bộ nhớ tab để đối chiếu ở các lần thử sau, không dựng lại bằng chứng đã mất.

Backend bổ sung trace cho STT (giữ transcript), LLM+validator (intent/act/slot updates/selection), tra địa điểm, repository và workflow (phase/câu hỏi đang chờ). Timing LLM+validation gộp; workflow bao gồm các bước con. TTS/playback được ghi trên browser, TTS scope HTTP+WAV download, không giả thành thời gian inference riêng của provider. Bước lỗi có code, không gọi có trạng thái riêng; không hiển thị key/token, raw credentials hoặc suy luận nội bộ. Contract audio bytes và business decisions giữ nguyên; chỉ thêm trace metadata và phân biệt lỗi typed `local_quota`.

**87 tests booking PASS**, gồm success/slot trace, giữ STT success khi NLU quota fail và STT/TTS failure trace không đổi exception behavior. Browser fixture PASS: slot updates, booking success cạnh TTS error, quota ở bước LLM, lịch sử tối đa 5, text injection không thành HTML, 375 px không tràn ngang, zero page errors; 11 HTTP lỗi TTS được mô phỏng, không gọi Google/Groq. Scoped Ruff và links đạt; review độc lập không phát hiện Important/Critical defect. 69/69 regression POC đạt ở lần chạy cuối. Trên UI thật 8768 đã xác minh trace quota hiển thị đúng local_quota; request bị chặn trước provider, không gọi TTS trong kiểm tra này và ledger vẫn 100/100. Chưa dùng test doubles để chốt quality của model. Không commit/push, không giải quyết lỗi địa điểm bằng cách tự đổi prompt/labels trong task trace.


### Bỏ cap Groq local theo yêu cầu người dùng

MVP không còn chặn ở mốc 100 requests. `reserve_request(..., limit=None)` vẫn lock, kiểm tra ledger và ghi một reservation cho mỗi attempt; không xóa/reset 100 dòng cũ. POC/evaluator vẫn mặc định cap cũ. Model, prompt/schema, business decisions, quota thực tế của Groq và no retry/fallback giữ nguyên; `remaining_requests` trong diagnostic MVP là null, không ngụ ý provider không giới hạn.

TDD: ledger tạm có 100 dòng ban đầu làm test fail với local_quota; sau sửa ghi tiếp thành 102 và hai HTTP double calls, giữ toàn bộ lịch sử. 88 tests booking và 3 tests LLM POC đạt; scoped Ruff sạch. Không dùng test này làm kết quả accuracy hoặc benchmark, không ghi đè frozen evidence. Thay đổi helper làm source fingerprint mới khác bản POC đã đóng băng; các gate kiểm tra hash vẫn giữ nguyên, không sửa evidence để hợp thức hóa. Chưa commit/push.


Kiểm tra live sau reload: một lượt text duy nhất qua endpoint MVP, ledger **100 → 101** không bị cap chặn. Câu “Mình muốn di chuyển đến nhà thờ Đức Bà Sài Gòn” trả HTTP 200, destination đúng “nhà thờ Đức Bà Sài Gòn”, pickup null và workflow hỏi điểm đón; trace understanding success, không error. Không gọi STT/TTS trong probe này; kết quả text không chứng minh audio trước đó đã nhận diện đúng. Không retry, không xóa lịch sử usage.


### Xác nhận người dùng và rà soát trước commit

Người dùng báo flow đặt xe theo seed map demo thành công. Ghi nhận happy-path thủ công đạt; chưa có xác nhận riêng rằng đã thử micro B (thiếu/mơ hồ) và C (từ chối). Không tự chuyển các checkbox còn thiếu thành nghiệm thu đầy đủ hoặc dựng metadata thiết bị/điều kiện thu. Implementation hoàn tất không đồng nghĩa mọi gate nghiệm thu đã được xác nhận.

Dọn active tree: 5 file VieNeu superseded (adapter, worker, setup, dependency, tests) được lưu ignored `.archive/voice-booking-vieneu/` với inventory SHA256/path mapping, bytes nguyên trạng. Các số đo VieNeu phía trên là lịch sử được giữ nguyên, không phải dependency/default mới. `.env.example` chỉ giữ giá trị credential/project/connection trống và default không nhạy cảm; loại URL, hook/telemetry/local-tool config khỏi example, không sửa `.env` thật hoặc hooks. Không đưa debug/audio/model/ledger/archive vào commit.


Kiểm tra cuối sau cleanup: **80 tests booking hiện hành PASS** (8 tests VieNeu cũ đã archive; con số 88 ở mốc trước giữ làm lịch sử), scoped Ruff/links đạt. Full pytest vẫn dừng ở thiếu pytest_asyncio; full Ruff còn 8 lỗi có sẵn trong logging scripts, không sửa/bỏ hooks. Review cuối không phát hiện Important/Critical; đã loại khai báo dependency Google bị lặp. Rà staged deliverables đối chiếu giá trị secret trong ignored env mà không xuất giá trị; example không chứa URL hoặc local-tool config. Điều kiện commit “plan hoàn thiện” vẫn cần xác nhận micro B/C hoặc người dùng chọn commit tiến độ với các mục đó giữ chưa nghiệm thu.


### Xác nhận B/C và bàn giao commit

Người dùng bổ sung kết quả thủ công: “Vincom” được hỏi chọn Đồng Khởi/Thảo Điền; thiếu loại xe hoặc nói xe 5 chỗ được hỏi lại xe 4/7; “tôi không đồng ý” nhận phản hồi chưa tạo yêu cầu. Ghi nhận các nhánh B/C đã được người dùng kiểm tra, bên cạnh happy-path A. Không dựng raw audio, thiết bị, metadata điều kiện thu hoặc số record-count của những lượt thủ công này; scenario/repository tests cung cấp kiểm tra bổ sung, không thay dữ liệu audio chưa có.

Vấn đề “Đúng nha”: trace được người dùng cung cấp có STT “Đúng nha.”, dialogue_act confirm, mọi slot update null; truy vấn destination nhận 0 candidate. Đây không phải bằng chứng một regex chỉ chấp nhận “Đúng”. Kiểm tra độc lập cùng context xác nhận pickup bằng text và một clip Google TTS/STT tổng hợp đều chuyển đúng sang hỏi destination, không tạo booking. Chưa có raw destination của lượt người dùng để kết luận vì sao lookup không khớp. Đã thêm query vào trace address và previous_waiting_for vào trace workflow; không đổi prompt, thêm regex xác nhận hoặc đoán địa chỉ.

Sau bổ sung trace, **81 tests booking hiện hành đạt**; số 80 trước đó là mốc trước test mới. `.env.example` không có URL, credential/project/connection value thật hoặc config tool cá nhân. 35 staged deliverables đã được đối chiếu với 9 giá trị nhạy cảm từ ignored env bằng scanner không in giá trị, không có match; chỉ file chính được stage. Người dùng yêu cầu commit rõ ràng sau phần kiểm tra này; commit không đồng nghĩa đã có benchmark audio toàn diện hoặc đã chứng minh hết lỗi authentication gián đoạn. Không push.

?nh demo ???c gi? l?m b?ng ch?ng minh h?a: [h?i x?c nh?n chuy?n](demo-intent-confirm.png), [k?t qu? y?u c?u ?? l?u](demo-show-booking.png). ?nh th? hi?n lu?ng seed th? nghi?m, kh?ng ph?i benchmark STT/NLU ho?c b?ng ch?ng ?? ?i?u ph?i xe th?t.
