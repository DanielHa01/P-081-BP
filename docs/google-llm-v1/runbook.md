# Chạy và kiểm thử voice booking

> **Lưu trữ thời Gate 2.** Những lệnh và kết quả dưới đây mô tả prototype Groq/SQLite. Launcher `start-booking-demo.cmd` đã được gỡ khỏi nhánh hiện hành. Xem [launcher trong Git history](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/7356202a7ea232dd679bf6f6a1b214432d8273d7/start-booking-demo.cmd), [chạy Docker tích hợp](../project/LOCAL_DOCKER.md) hoặc [chạy host thoại hiện hành](../project/RUN_LOCAL.md#bật-voice).

Luồng duy nhất: Google STT V2 → Groq LLM → validator/workflow → seed/SQLite → Google TTS. [Spec](../brainstorms/specs/2026-11-20-google-llm-v1-spec.md), [plan](../brainstorms/plans/2026-11-20-google-llm-v1-plan.md). POC/Hybrid cũ đã xóa runtime, giữ kết quả eval lịch sử.

Chạy `start-booking-demo.cmd`, mở http://127.0.0.1:8768/. Không inference khi mở trang; bấm bắt đầu phiên, nói hoặc nhập text, trả lời các câu xác nhận trong cùng phiên. Ctrl+C dừng server; không mở nhiều server cùng port.

### Luồng booking MVP — Google STT V2 + Google TTS (ADC)

Demo dùng `start-booking-demo.cmd`/8768: Google STT V2 → LLM trực tiếp → validator/workflow → seed/SQLite → Google TTS. Không dùng regex/Hybrid để hiểu lượt booking. Các worker/setup VieNeu trước đây không còn là dependency của launcher MVP; số đo cũ giữ trong report.

1. Cài [Google Cloud CLI](https://docs.cloud.google.com/sdk/docs/install) nếu chưa có. Chọn project đã cấu hình credit/billing, bật hai API; code không tự bật billing/API hoặc tạo service account.

```powershell
$voiceProject = "your-google-cloud-project-id"
gcloud auth login
gcloud services enable speech.googleapis.com texttospeech.googleapis.com --project=$voiceProject
gcloud auth application-default login
gcloud auth application-default set-quota-project $voiceProject
.venv/Scripts/python.exe -m pip install -r eval/voice/requirements.txt
```

`gcloud auth login` cho CLI không thay `application-default login` cho Python. ADC local dùng cùng tài khoản Windows chạy server; trên Google Cloud dùng attached service account hoặc workload identity. Không hardcode/copy JSON credentials vào repo. Nếu dùng `GOOGLE_APPLICATION_CREDENTIALS` thì export đường dẫn trong shell khởi động server; SDK ADC không tự đọc biến này từ `.env`. Người quản trị cấp quyền STT nhận diện và quyền dùng quota project; không tự cấp Owner/Editor để vượt lỗi. Xem [ADC STT](https://docs.cloud.google.com/speech-to-text/docs/v1/authentication) và [ADC TTS](https://docs.cloud.google.com/text-to-speech/docs/authentication).

2. Điền `.env` ignored theo `.env.example`, giữ `GROQ_API_KEY` và model/quota LLM cũ. Tối thiểu đặt `GOOGLE_CLOUD_PROJECT` và `GOOGLE_CLOUD_QUOTA_PROJECT` đúng project. Không thêm `GOOGLE_TTS_API_KEY` hoặc key STT.

| Biến | Mặc định / cách dùng |
|---|---|
| `GOOGLE_STT_LOCATION`, `GOOGLE_STT_MODEL` | `asia-southeast1`, `chirp_2`; dùng endpoint cùng region, recognizer `_` không cần tạo resource. Đổi model phải chọn region hỗ trợ `vi-VN`, không tự fallback. |
| `GOOGLE_TTS_VOICE` | `vi-VN-Chirp3-HD-Aoede`, ưu tiên giọng tự nhiên; model family nằm trong tên voice. Có thể chọn voice `vi-VN-*` khác được Google hỗ trợ. Chưa đánh giá phát âm bằng người nghe. |
| `GOOGLE_TTS_SAMPLE_RATE_HZ` | 24000; hỗ trợ 16000/24000/48000. TTS trả LINEAR16 có WAV header, mono PCM16, MIME `audio/wav`; STT vẫn nhận WAV mono PCM16 16 kHz qua normalizer chung. |
| `GOOGLE_STT_TIMEOUT_SECONDS`, `GOOGLE_TTS_TIMEOUT_SECONDS` | 30/30 giây; SDK `retry=None` cho mọi inference RPC. Không tăng timeout hoặc gửi lại sau lỗi một cách ngầm định. |
| `GOOGLE_STT_LIMIT_SECONDS`, `GOOGLE_TTS_LIMIT_CHARACTERS` | 600 giây / 10000 ký tự qua các lần chạy. Đây là cap local riêng Google, không phải free allowance, ngân sách tiền hoặc phần credit Deepgram chuyển sang. Không reset ledger. |

3. Kiểm tra ADC trước, rồi mới smoke live có giới hạn:

```powershell
.venv/Scripts/python.exe scripts/smoke_google_voice.py
# Khi ADC/project/APIs/credit đã sẵn sàng: một TTS + một STT, không gọi LLM.
.venv/Scripts/python.exe scripts/smoke_google_voice.py --live
.\start-booking-demo.cmd
```

Smoke live dùng câu đặt xe tổng hợp, lưu WAV tại ignored `.venv/voice-booking/google-smoke/reply.wav`, chuẩn hóa xuống 16 kHz rồi nhận diện bằng V2. Không coi TTS tổng hợp là micro người thật hoặc benchmark WER. Không chạy lặp để retry khi lỗi. Mở http://127.0.0.1:8768, bấm bắt đầu phiên một lần, trả lời từng lượt; booking hiện sau khi SQLite xác nhận, không chờ TTS. Voice/cap giờ dùng environment thay các flags cũ `--tts-voice`/`--tts-character-limit`.

Usage/latency nằm ở ignored `.venv/voice-booking/google-usage.jsonl`: một dòng `reserved` trước RPC, một `success/error` sau RPC, cùng `attempt_id`. Chỉ cộng `reserved_units` ở dòng reserved: STT làm tròn lên giây, TTS tính ký tự Unicode của text thuần. Metadata STT có `billed_audio_seconds` khi provider trả; không có thì null, không tự suy ra miễn phí. Latency adapter gồm setup/reserve/RPC/validation; không là latency toàn pipeline. Đối chiếu [Google Cloud Billing](https://console.cloud.google.com/billing) cho chi phí tiền thực tế; không cộng hai loại đơn vị hoặc coi cap local là hóa đơn. Log không có transcript, text TTS, key/token, nội dung lỗi provider hoặc path credentials; lỗi vẫn giữ reservation. Nếu ghi outcome log thất bại sau RPC thì không gửi lại inference, reservation vẫn giữ.

Lỗi `authentication` cần kiểm tra ADC/IAM/quota project/API enablement; `quota` có thể là cap local hoặc provider resource limit; `connection/timeout` không chứng minh hết credit. UI giữ booking nếu riêng TTS thất bại. Không đổi sang Deepgram/VieNeu như fallback tự động.

Sau lỗi xác thực/kết nối/timeout, adapter đóng và bỏ client SDK; **không gửi lại request hiện tại**. Chỉ thao tác tiếp theo mới tạo client ADC mới. Log outcome thêm `provider_error_type`, `provider_http_status` và `provider_reason` thuộc allowlist; không ghi raw error message/metadata. Một lỗi authentication gián đoạn từng xuất hiện sau nhiều lượt thành công; cleanup này giúp phục hồi và chẩn đoán, chưa chứng minh nguyên nhân đã được xử lý dứt điểm.

Nếu CLI smoke hoạt động nhưng server không kết nối được, kiểm tra môi trường chạy của chính server. Trong phiên kiểm chứng đã có server do agent chạy trong sandbox hạn chế mạng; chạy lại cùng launcher trong môi trường có network access thì luồng HTTP hoạt động. Khi tự chạy trên máy, dùng terminal bình thường với ADC của cùng tài khoản Windows, không cần thêm API key hay tắt kiểm tra TLS. Restart server sau khi đổi cấu hình environment; tránh nhiều tiến trình cùng port.

Offline: `.venv/Scripts/python.exe -m unittest discover -s tests/test_voice -q`. `test_google_voice` dùng SDK doubles nhưng validator, LLM adapter, workflow, SQLite và WAV thật; không khẳng định provider live. Fixture UI: `tests/test_voice/test_booking_http.py --serve` tại 8769; `tests/test_voice/booking_ui_check.js` kiểm tra UI và lỗi TTS. Micro A/B/C vẫn cần kiểm chứng sau khi đổi provider.

### Trace STT → TTS trên UI

Trong chế độ MVP, panel **Trace STT → TTS** mở sẵn và giữ 5 lượt gần nhất trong tab, lượt mới nhất ở trên; bấm phiên mới hoặc reload sẽ xóa lịch sử UI. Mỗi lượt có transcript/văn bản, thời gian và trạng thái Audio, STT, LLM+validator, tra địa điểm, lưu booking, workflow, TTS và playback. Xem `updates` của bước LLM để phân biệt transcript đúng nhưng trích xuất slot sai; đối chiếu `previous_waiting_for` → `waiting_for` và `query` của bước tra địa điểm để biết câu xác nhận đã chuyển sang xử lý trường nào. Không có key/token hoặc chain-of-thought. Trace chỉ trong bộ nhớ/response UI, không ghi hội thoại vào usage log/Git.

LLM và validation đo chung; workflow là tổng thời gian gồm các bước con, không cộng thêm lần nữa. TTS đo ở browser gồm HTTP và tải WAV; playback có thời lượng audio riêng. Bước không gọi ghi rõ không gọi, thời gian không đo được để trống. Khi STT lỗi, UI vẫn có bước lỗi; khi LLM chạm cap, trace giữ transcript STT đã thành công. Booking đã lưu vẫn hiển thị nếu riêng TTS thất bại.

Tại thời điểm triển khai trace, ledger Groq đã có 100 reservations hợp lệ và chạm cap cũ. **Theo yêu cầu mới, MVP bỏ cap 100 requests local**, tiếp tục ghi usage vào cùng ledger, không xóa/reset lịch sử. Không còn số “requests còn lại” của cap local trong diagnostic MVP (`remaining_requests=null`). Quota/rate limit của tài khoản Groq vẫn áp dụng; provider trả 429 thì báo lỗi, không tự retry/fallback. POC/evaluator cũ đã ngừng sử dụng. Không suy ra quota provider từ số dòng trong ledger.

### NLU của MVP hiện hành

MVP booking dùng LLM cho mọi lượt đang hoạt động: Google STT V2 → Groq `openai/gpt-oss-20b` → validator → workflow → seed/SQLite → template → Google TTS. Chạy `start-booking-demo.cmd` (8768); launcher `start-demo.cmd` cũ đã xóa. Không cần tự nhập câu theo mẫu. Địa điểm phải thuộc catalog demo, “Vincom” cần chọn chi nhánh. Mọi lượt, kể cả “đúng rồi”, đều reserve một Groq request; lỗi không tự gửi lại. `http_429` là provider rate limit, không chứng minh hết local cap/credit; chờ rồi chủ động gửi lượt mới, không xóa ledger.

Thử: “Cho mình về cái bưu điện trung tâm Sài Gòn ấy, mình đang ở chợ Bến Thành, đi xe bảy chỗ nha”; trả lời xác nhận từng địa điểm; ở summary nói “Đúng rồi, nhưng đổi sang xe bốn chỗ” (chỉ sửa và đọc lại); sau đó đồng ý rõ để lưu. Thử phiên mới với thiếu thông tin/Vincom mơ hồ, và phiên từ chối. Micro A/B/C và đánh giá phát âm TTS vẫn cần người thử.


## Archive và kiểm tra cleanup

`.archive/` chỉ giữ kết quả eval và metadata audit/hash, không giữ source code cũ. Các runner/parser POC không còn dùng được; tra mã cũ trong Git history. Số đo/nhãn lịch sử không được chạy lại hoặc diễn giải thành benchmark của flow mới. `eval/results/poc/provenance.json` giữ hash nguồn và ghi rõ việc bỏ source snapshot nhúng; không thay số đo/config/predictions. Frozen manifests giữ trong `eval/datasets/`, không phải dependency của UI.

`faster-whisper` chỉ cung cấp decoder audio và Silero VAD ONNX; không tải hoặc chạy Whisper STT. VAD còn được hỗ trợ tại audio boundary; UI dùng audio đầy đủ theo mặc định, VAD không phải khử nhiễu.
