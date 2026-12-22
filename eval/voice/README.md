# Replay voice booking trên backend

Cài dependency backend của dự án và dependency âm thanh trong [requirements.txt](requirements.txt) vào môi trường Python cô lập. Runner Python dùng cùng ứng dụng FastAPI, REST xác thực, ticket và WebSocket như phiên thoại. `voice-replay.mjs` giữ điểm gọi Node và chuyển tiếp tham số CLI backend sang cùng runner.

| Chế độ | Đầu vào và đường chạy | Bằng chứng playback |
|---|---|---|
| `transcript` | Trường `reference` trong manifest. PCM đánh dấu kích hoạt thu âm qua WebSocket. Adapter STT/TTS nội bộ của tiến trình eval cấp transcript và PCM im lặng. Groq, graph, nghiệp vụ, map API và DB tích hợp là thật. | Đọc đủ khung wire và gửi ACK mô phỏng. |
| `audio` | WAV từng lượt, PCM 16-bit mono hoặc stereo. Cùng WebSocket và host, Google STT/TTS thật. Giữ WAV gốc và im lặng ở đầu/cuối nếu có. | Kiểm PCM do TTS tạo đã đến đủ và đúng thứ tự trên wire. ACK vẫn mô phỏng phát ra thiết bị. |

## Chạy thử và lưu bằng chứng

Dùng PostgreSQL loopback riêng có tên `gsm08_eval_*`, đã migrate và seed tài khoản khách/đội xe mô phỏng. Cấp `GSM_VOICE_EVAL_QA_DB_DSN`, thông tin đăng nhập seed và cấu hình provider đã duyệt qua môi trường riêng. Mọi lần live phải có `--batch` và ghi tệp JSON mới trực tiếp trong `.venv/g01-qa/runs/<batch>`. Dùng cùng batch cho cả đợt và lần chạy lại. Runner khóa batch và giữ chỗ theo ledger cho call, Groq và Google STT/TTS. Giới hạn mỗi batch là 12 call, 120 yêu cầu Groq, 600 giây STT và 10.000 ký tự TTS. Cap Google thấp hơn trong cấu hình vẫn áp dụng. Map đi theo hạn mức provider và phạm vi call đã duyệt. Trên POSIX, thư mục batch chỉ cho chủ sở hữu truy cập. Trên Windows, lưu trong workspace QA có ACL riêng vì thư mục kế thừa quyền từ workspace. [Giới hạn G01](../../docs/brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#engineering-loop).

Trước batch có ca tạo booking, dùng DB QA mới từ seed và kiểm xe của hạng cần thử còn đủ tầm cho điểm đón và chiều dài tuyến. Booking mô phỏng giữ xe đã phân bổ, kể cả sau khi cuộc gọi kết thúc.

Đặt `provider-limits.json` trực tiếp trong thư mục batch riêng trước khi chạy nếu đợt QA dùng hạn mức thấp hơn. File chỉ có ba trường số nguyên từ 0 đến giới hạn mặc định. Runner đọc file khi đang giữ khóa batch, ghi hạn mức hiệu lực vào `provider_limits` trong artifact riêng và áp dụng cho cùng ledger. Một lượt diễn giải và một lượt xác minh tiêu thụ hai yêu cầu Groq. Batch G02 dùng trần 75 Groq ở đợt đầu và được duyệt nâng lên 100 trên cùng ledger. [Kế hoạch G02](../../docs/brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#lần-nghiệm-thu-với-trần-100-groq).

```json
{"groq_requests": 100, "stt_seconds": 90, "tts_characters": 2000}
```

```powershell
.\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --mode transcript --case happy-path --preflight --output .venv/g01-qa/results/preflight-transcript.json
.\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --mode transcript --case happy-path --batch qa-review --allow-live --allow-demo-booking
.\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --mode transcript --case consent-scope --batch qa-review --allow-live
.\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --mode transcript --case route-recovery --batch qa-review --allow-live
.\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --mode audio --case happy-path --preflight --audio-dir .venv/voice-replay/recordings --output .venv/g01-qa/results/preflight-audio.json
.\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --mode audio --case happy-path --audio-dir .venv/voice-replay/recordings --batch qa-review --allow-live --allow-demo-booking
```

Mỗi lần thử live lưu một JSON riêng có thời điểm bắt đầu/kết thúc UTC, kết quả theo lượt và `backend_trace`. Nếu bỏ `--output`, tên file bắt đầu bằng thời gian UTC rồi đến mã ca, chế độ và mã lần chạy. `--output` vẫn dùng được với một file JSON mới trong batch. Preflight tiếp tục cần đường dẫn `--output` riêng.

Runner in đường dẫn JSON gốc và cập nhật `report.md` cùng `report.json` trong `.venv/g01-qa/runs/<batch>/`, kể cả khi ca thất bại. Báo cáo sắp từ lần cũ đến lần mới, tổng hợp `PASS`, `FAIL`, `NOT_EVALUATED` và giữ riêng loại lỗi. Mỗi lượt có số booking DB, fingerprint và tên JSON gốc. Artifact cũ lấy mốc UTC từ tên file, hoặc dùng thời điểm sửa file và đánh dấu `*` khi thiếu mốc. File dở hoặc JSON hỏng được đếm riêng. Dựng lại báo cáo mà không khởi động backend hay gọi provider bằng lệnh sau.

```powershell
.\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --summarize --batch g02-consent
```

Dùng `--export-results` để lưu summary và trace đã lọc vào `.venv/g01-qa/exports/` ngoài Git. Đặt `--export-name` theo nội dung đánh giá hoặc dùng tên mặc định là mã batch QA. Khi xuất lại cùng batch, dùng cùng tên để cập nhật cặp file. Trong JSON, `batch` giữ mã đối chiếu với bằng chứng gốc.

- `<name>.json` là bảng kết quả theo lần chạy, gồm thời gian, chế độ, trạng thái, số booking và fingerprint.
- `<name>.trace.json` có trace đã lọc cho từng lần chạy và lượt thoại. Xem `turns[].events` để theo dõi nhận đầu vào, STT, Groq, quyết định workflow, tra địa chỉ, báo giá, ACK và commit. `sequence` giữ thứ tự của artifact gốc, còn `offset_ms` tính từ mốc trace đầu tiên. `session_events` giữ các bước ở cấp phiên. `unassigned_events` giữ chặng có dấu vết nhưng thiếu liên kết tới lượt đã đọc được. `turns[].db_booking_count` và `booking_proof` ghi bằng chứng nghiệp vụ khi có. ACK vẫn là mô phỏng của harness.

Transcript, lời đáp, payload, trace thô, định danh phiên/booking và tên artifact riêng chỉ có trong thư mục QA. Bản xuất dùng mã ca và batch dành cho QA.

```powershell
.\.venv\Scripts\python.exe -B -m eval.voice.voice_replay --summarize --batch g02-consent --export-results --export-name voice-booking-scoped-consent
```

Bản xuất của lệnh trên gồm `voice-booking-scoped-consent.json` và `voice-booking-scoped-consent.trace.json` trong thư mục QA.

[Manifest](replay-scenarios.json) dùng chung lượt và checkpoint. Ca `stt-incident` dùng `00-ho-hoan-kiem-nha-hat-lon.wav`. Ca `happy-path` dùng bốn file `01-tuyen.wav` đến `04-dong-y-dat.wav`. Chế độ audio trả `pending_audio` khi thiếu bản thu. Chế độ transcript vẫn chạy được các ca `consent-scope` và `route-recovery`.

Runner kiểm [schema manifest](replay-scenarios.schema.json) và tính duy nhất của ID trước preflight hoặc live. Với bản đọc booking và booking đã tạo, runner đối chiếu `vehicle_category` từ REST và `quote_options` trong PostgreSQL với loại xe kỳ vọng. Checkpoint làm rõ chấm lời hỏi và trạng thái nghiệp vụ. Trace nội bộ phục vụ chẩn đoán.

Kết quả lưu riêng trạng thái harness, tính hợp lệ của baseline và kết quả sản phẩm. `failure_kind` phân biệt `PRODUCT`, `PROVIDER`, `MISSING_EVIDENCE`, `INCONCLUSIVE`, `BUDGET` và `HARNESS`. Lỗi provider, thiếu bằng chứng và kết quả chưa kết luận giữ `product_result=NOT_EVALUATED`. Runner dừng khi gặp `server.error`. Phục hồi qua lỗi wire thuộc G04. Báo cáo lưu hash mã, schema, manifest/WAV, profile/model, trace, WER/CER, ACK và bằng chứng WS/REST/DB. `replay_stt.py` dùng riêng để khoanh lỗi nhận dạng.

Baseline gốc của G01 và snapshot runner nằm trong `.venv/g01-qa/results/`. Artifact `final-2-happy-path-*.private.json` giữ kết quả `VALID / FAIL`. Ca transcript `happy-path` với bốn lượt gốc và fixture lỗi phân biệt xác nhận với đổi xe là hồi quy bắt buộc của G02. [Bằng chứng và tiêu chí G02](../../docs/brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#ket-qua-g01).

G02 thêm bốn ca transcript về nhắc lại xe, đổi xe, đồng ý với “không cần đổi” và consent có điều kiện. `offer_expectation` kiểm giữ hoặc thay confirmation/option từ dữ liệu backend. Có thể dùng `--turn-gap-seconds` khi cần giãn rate limit provider. Khoảng nghỉ được ghi riêng và nằm ngoài latency từng lượt. Ledger vẫn tính mọi lần thử. [Gate G02](../../docs/brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#t3--ghép-dọn-đường-bị-thay-và-nghiệm-thu).

Ba ca transcript sau review dùng backend và provider thật trong cùng batch nghiệm thu.

- `booking-false-affirms`, `booking-false-affirms-route-fare` và `booking-false-affirms-rejection-condition` tiêm kết quả `AFFIRM(BOOKING_OFFER)` vào phần diễn giải đầu sau khi Groq đã trả lời. Năm lượt âm tính được giữ nguyên và chia theo ba đề nghị mới để tôn trọng giới hạn làm rõ. Mỗi lượt thử cần `DENY` hoặc `UNCERTAIN` từ verifier thật, đọc lại cùng đề nghị và có 0 booking. Câu “Có” cuối `booking-false-affirms` cần `--allow-demo-booking` và phải tạo đúng một booking theo bản đọc mới nhất. Bản xuất A/B và tích hợp thích ứng nằm trong `.venv/g01-qa/exports/`.
- `booking-route-slots-edit` và `booking-route-slots-edit-reversed` kiểm ACK của câu hỏi vai trò địa chỉ, đọc lại hai đầu mới sau câu xác nhận, vô hiệu báo giá và đề nghị gốc, và giữ 0 booking. Đợt nghiệm thu trên VietMap dùng ca đảo tuyến. Ca gốc ghi nhận ứng viên trùng nhãn và được giữ để đối chiếu khi xử lý C6.
- `booking-passive-handoff` kiểm `WAITING` trên WebSocket, `WAITING_HUMAN` qua REST và 0 booking khi khách yêu cầu gặp tổng đài về chuyến đang được đề nghị.

## Đặc tả ca phục hồi hội thoại

Mỗi ca gồm trạng thái trước lỗi, một lượt gây lỗi hoặc đưa thông tin sai, một hoặc nhiều lượt khách sửa và mốc nghiệp vụ chứng minh đã tiếp tục. Chấm phản hồi an toàn ở lượt lỗi và kết quả phục hồi ở lượt sau bằng các assertion riêng. Chạy transcript để kiểm hội thoại. Khi kiểm tích hợp voice, dùng WAV giọng người. Profile live ghi kết quả và model thực tế của Google STT `chirp_3`, Groq và Google TTS Chirp 3 HD ở từng chặng có xử lý. Với lỗi mic, ngắt phát và mất kết nối, ghi rõ chặng phải dừng và bằng chứng lượt sau đã phục hồi. [Kịch bản nghiệm thu PRD](../../docs/product/GSM08_PRD.html#kịch-bản-nghiệm-thu).

### Ca ưu tiên · chọn lại điểm đón sau khi lượt ngắn không được nhận

Seed hai ứng viên điểm đón có nhãn đọc khác nhau, trong đó lựa chọn 1 là “Hồ Gươm, Hàng Bông”. Dùng fixture tìm địa chỉ để giữ thứ tự ổn định, và đối chiếu ordinal với ID thực tế trong danh sách agent vừa đọc. Điểm đến hợp lệ đã được tìm trước lượt chọn để có thể kiểm điểm đến được giữ. Có một biến thể riêng với điểm đến còn thiếu.

| Lượt | Đầu vào | Kỳ vọng từ trace |
|---|---|---|
| 1 | WAV yêu cầu đặt xe với điểm đón mơ hồ | Agent đọc hai lựa chọn cho điểm đón. Trace lưu cặp số và candidate ID, slot đang hỏi, revision và phản hồi đã phát. Chưa gọi báo giá. |
| 2 | WAV “Số 1” rõ | Nhận đúng lựa chọn 1 và chuyển sang đọc lại tuyến. Với biến thể thiếu điểm đến, agent báo đã chọn điểm đón rồi chỉ hỏi điểm đến. Đây là ca kiểm nhận đúng lượt ngắn. |
| 2, biến thể lỗi | WAV gốc “Số 1” từng lỗi, hoặc bản thu ngắn có nhiễu đã xác minh tái hiện lỗi | Khi chưa có lựa chọn đáng tin cậy, agent yêu cầu làm rõ điểm đón và giữ danh sách đang dùng cùng điểm đến. Không chọn hộ, không báo giá. Ghi chặng gây lỗi đầu tiên. |
| 3, tiếp ca lỗi | WAV “Tôi chọn số 1, Hồ Gươm, Hàng Bông.” | Agent nhận đúng ID ứng viên số 1 theo danh sách hiện hành, giữ điểm đến và đọc lại tuyến. Với biến thể thiếu điểm đến, agent xác nhận đã chọn điểm đón rồi hỏi đúng trường còn thiếu. Kiểm không tìm lại địa chỉ khi số và nhãn khớp ứng viên hiện hành. |
| 4, tiếp ca lỗi | WAV xác nhận sau bản đọc tuyến hợp lệ | Quote dùng đúng hai điểm của bản đọc. Có thể kết thúc ở bước báo giá với số booking bằng 0. |

Nếu WAV ở biến thể lỗi được nhận đúng ngay, lượt chạy đó có bằng chứng nhận dạng lượt ngắn, còn nhánh phục hồi được ghi `NOT_EXERCISED`. Khi có trace của ca lỗi, cần thấy lần sửa thực sự đổi trạng thái hoặc đưa cuộc gọi tới bước sau thì mới đạt. Một câu “xin nói lại” ở lượt đầu chỉ đáp ứng tiêu chí phản hồi an toàn.

### Ma trận lỗi và bằng chứng phục hồi

| Chặng | Biến thể cần bao phủ | Mốc phục hồi phải thấy trong trace |
|---|---|---|
| Thu âm và STT | Lượt ngắn bị bỏ, transcript rỗng hoặc sai số, câu bị cắt giữa hai vế, mất mic | Nhận lượt mới khi khách lặp lại hoặc bật lại mic. Giữ slot đã có, chỉ tra địa chỉ sau khi có dữ kiện đủ. Nếu vẫn không thu được lời nói, mở nhập tay theo quyền và tiếp tục bằng dữ liệu đã giữ. |
| Chọn ứng viên | Tên trùng, số ngoài danh sách, số và tên mâu thuẫn, chọn theo tên đầy đủ, danh sách hết hạn hoặc đổi sau lần tìm mới | Giữ slot đang hỏi khi còn mơ hồ. Lượt sửa chọn đúng candidate ID hiện hành cho đúng slot. Với danh sách hết hạn, đọc lựa chọn mới trước khi nhận số mới. Áp dụng cho cả điểm đón và điểm đến. |
| Hiểu ý và tìm địa chỉ | Groq trả `UNCLEAR` hoặc lỗi tạm thời, tìm rỗng hoặc lỗi geocode, khách tự sửa vai trò hay số nhà, nhiều lần hỏi cùng trường | Lượt sửa rõ ràng tiếp tục từ slot đang xử lý. Giữ điểm còn lại, đọc tuyến cập nhật và chỉ báo giá sau khi chốt. Khi hết ngưỡng hỏi lại, cấp fallback theo contract và chứng minh khách tiếp tục được trên fallback. |
| Báo giá và xác nhận | Quote lỗi hoặc hết hạn, đổi điểm hoặc đổi xe, từ chối hay nói câu vừa đồng ý vừa sửa | Giữ dữ liệu còn hiệu lực, lấy giá lại hoặc chọn lại đúng phương án. Đọc bản xác nhận hiện hành và chờ consent mới. Mọi lượt trước consent hợp lệ có số booking bằng 0. |
| Phát TTS và kết nối | TTS lỗi trước bản đọc, khách nói khi đang phát, ACK thiếu hoặc cũ, mất socket rồi nối lại | Dùng bản đọc và proof hợp lệ sau khi tiếp tục. Bỏ phản hồi/ACK cũ, giữ snapshot nghiệp vụ, hoặc đi tiếp qua fallback được cấp. |
| Gửi booking và đối soát | Hết xe sau quote, mất request trước commit, mất response sau commit, gửi trùng bằng voice và nút | Xử lý đúng lỗi đã xác định hoặc tiếp tục đối soát trạng thái chưa rõ. Nếu đã commit thì lấy đúng mã có sẵn và DB có đúng một booking. Nếu được phép thử lại thì dùng cùng khóa và nội dung xác nhận. |
| Bàn giao | Chờ chưa có người nhận, khách rút, nhân viên tiếp quản có phiên đang xử lý | Chỉ báo đã tiếp quản khi có người nhận. Giữ ngữ cảnh và trạng thái giao dịch. Sau rút chờ, khách tiếp tục theo trạng thái backend hợp lệ. |

Để chấm các ca này, trace cần có PCM đầu vào và mốc VAD, transcript cuối hoặc lý do thiếu transcript, kết quả Groq đã kiểm, slot đang hỏi, danh sách ứng viên được đọc, lựa chọn theo ID, tool/status, snapshot trước và sau, response ID, audio epoch và playback ACK. Chỉ số PCM và mã tham chiếu có thể nằm trong trace chia sẻ nội bộ. WAV và transcript chi tiết phục vụ đối chiếu nằm trong artifact riêng có quyền truy cập. Nếu `candidate_id` mới chỉ nằm trong bộ nhớ graph, trace eval cần quan sát lựa chọn đó hoặc đối chiếu binding ở bản đọc tiếp theo. [Hợp đồng voice](../../docs/contracts/voicecontract.md) · [Trace backend](../../docs/google-llm-v1/agent-flow.md#trace-cuộc-gọi-trên-máy-phát-triển).

Runner cần bắt sự kiện lỗi theo kỳ vọng từng lượt và lưu sai lệch trước khi tiếp tục thu bằng chứng phục hồi trong cùng phiên. Chỉ tiếp tục khi vẫn có thể phát lượt sửa đúng ngữ cảnh và giữ an toàn giao dịch. Trace thiếu dữ liệu bắt buộc được ghi `INCONCLUSIVE`. Báo tỷ lệ phục hồi trên số ca đã thực sự gặp lỗi và hiển thị số `NOT_EXERCISED` cùng số ca thiếu bằng chứng. Ma trận này là đặc tả, còn danh sách ca chạy được nằm trong `replay-scenarios.json`.
