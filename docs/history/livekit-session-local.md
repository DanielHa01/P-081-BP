# LiveKit backend session local

Backend local dùng phần join, heartbeat và release của prototype
`livekit-session-0.1` trong `lk-session-backend/eval/voice/livekit/session-contract.md`.
REST công khai và wire WebSocket 1.0 giữ nguyên. Router thử nghiệm chỉ đăng ký
ở môi trường development/test. Cờ `GSM_LIVEKIT_ENABLED` mặc định tắt.

## Cấu hình LangGraph cho lần tích hợp LiveKit tiếp theo

Trước khi chạy API QA với VietMap, đặt các biến sau trong môi trường của tiến trình backend.

~~~powershell
$env:GSM_MAP_PROVIDER = 'VIETMAP'
$env:GSM_NLU_MAP_JUDGE_PROVIDER = 'DEEPSEEK'
$env:GSM_NLU_CONSENT_PROVIDER = 'JEV'
~~~

Backend dùng Jev `jev-1.14.0` cho xác minh đồng ý đặt chuyến. Khởi tạo backend
qua `configured_host` để giữ phân giải pickup/dropoff song song và VietMap
Place song song. Các biến trên áp dụng cho lần tích hợp kế tiếp. Kết quả
smoke Task D và Task E bên dưới ghi lại cấu hình của các lần chạy trước.

## Task E · Consent booking trong AgentSession local

Chỉ dùng cơ sở dữ liệu QA và dispatch mô phỏng. Để kiểm Task E, thêm
`GSM_LIVEKIT_CONSENT_QA=true` vào cấu hình Task D của API và worker.
Lần chạy Task E trên VM Linux dùng `GSM_NLU_MAP_JUDGE_PROVIDER=DEEPSEEK` và
`GSM_NLU_CONSENT_PROVIDER=JEV` (đọc từ `qa.env` trên VM). Lần chạy Windows
ban đầu dùng DEEPSEEK cho cả hai.

AgentSession tiếp tục xử lý mic, VAD, VietNote và phát các phản hồi
thường qua RoomIO. Riêng offer đặt chuyến đi qua bộ phát PCM hữu hạn
của consent RTC hiện có để Chromium xác định được frame cuối. ACK của
khách chỉ có hiệu lực với đúng phiên, owner, offer, nonce, response,
epoch, revision và chỉ số frame. Backend lưu nguồn `NATIVE_RTC`, nonce
và thế hệ thoại cùng biên nhận. Worker drain chỉ mở điều kiện nhận ACK.
Câu nói xác nhận phải bắt đầu sau khi server ghi nhận ACK. Kiểm tra thời
điểm dùng chung đồng hồ monotonic của API và worker trên một máy QA.

Chạy harness Chromium hiện có với `--audio-baseline=vietnote --native-graph`
và lần lượt đặt `GSM_RTC_NATIVE_BOOKING_CASE` thành `valid`, `interrupted`
và `replay`. Oracle đọc PostgreSQL theo call để đếm booking, biên nhận
phát, final xác nhận hợp lệ và lệnh `CREATE_BOOKING`. Browser đo đầu ra
số của Web Audio. Thiết lập này áp dụng cho QA trên một máy.

Ngày 07/12/2026 trên Windows, cả ba ca dừng trước khi tạo offer do thời
gian đọc DB của heartbeat (đo được 998,7 ms) vượt timeout RPC 200 ms. Chạy lại
trên VM Linux (GCP, e2-standard-8, PostgreSQL, Redis, LiveKit, API, worker và
Chromium cùng máy), heartbeat p50 3,1 ms, p95 3,8 ms, không timeout. Không
đổi timeout hay authority grant.

Kết quả: `valid` tạo 1 booking mô phỏng (13.800 đồng, 1 lệnh `CREATE_BOOKING`);
`interrupted` trả 409 cho ACK sớm và sau ngắt lời, 0 booking; `replay` đạt
với WebSocket có task đọc nền (lỗi ClientConnectionResetError trước đó do worker
không trả lời ping của server trong lúc phát câu trả lời khoảng 22 giây; đây là
suy luận, chưa có packet capture).

Ca đổi lộ trình (`modify`): sau khi lộ trình và bảng giá đã có, câu "Tôi muốn đổi điểm đến sang Nhà thờ Lớn Hà Nội." (WAV tổng hợp bằng Google TTS, giọng vi-VN-Neural2-A, SHA-256 d450c7d1…ee16c) được nhận. Điểm đón giữ nguyên Nhà Hát Lớn Hà Nội Tràng Tiền, điểm đến đổi sang Nhà Thờ Chính Tòa Thánh Giuse (ứng viên số 1 do harness chọn). Quote cũ chuyển INVALIDATED, trạng thái phiên không còn quote hiện hành và lộ trình chưa xác nhận lại. PostgreSQL ghi 0 booking, 0 lệnh `CREATE_BOOKING`. Giai đoạn này chưa có offer nên chưa có bằng chứng consent để vô hiệu. Harness dừng ở một assertion cũ đòi lộ trình còn "hồ hoàn kiếm"; assertion đã sửa nhưng chưa chạy lại đầu cuối vì hết hạn mức TTS. Trạng thái cuối được kiểm sau từ PostgreSQL (modify-db-final-state.txt).

Giới hạn đã biết (chưa xử lý trong Task E):
- Ngắt lời nhầm: VAD và Adaptive Interruption chưa được đánh giá về tỉ lệ ngắt nhầm. Không có mẫu đo riêng.
- Echo cancellation: Chromium bật echoCancellation, noiseSuppression và autoGainControl, nhưng mic ảo PulseAudio trên một VM không phản ánh echo loa-mic thật.
- Độ trễ ngắt lời (thời điểm audio thực sự dừng) chưa được kiểm chứng. Ca `interrupted` chỉ chứng minh an toàn: ACK sớm trả 409 và 0 booking.
- Độ trễ end-to-end chỉ có 4 lượt trên một VM, đo đến audio đã giải mã trong Chromium, không phải benchmark.
- Đổi lộ trình chỉ kiểm ở giai đoạn đã có bảng giá và chưa có offer. Đổi điểm đến khi offer đang chờ chưa được kiểm.
- Kết quả STT và VietMap có biến thiên giữa các lượt (ví dụ "tôi trận số một", hoặc không tìm thấy Hồ Hoàn Kiếm ở lượt đầu). Cần chạy lại khi gặp.
- Hạn mức TTS QA đặt 20.000 ký tự và đã đặt trước 18.649 (số đặt trước, không phải số thành công). Không còn dư cho thêm một lần chạy đầy đủ.

Cấu hình đã chạy: `GSM_MAP_PROVIDER=VIETMAP`, Map Judge DeepSeek, Consent Jev
`jev-1.14.0` (theo config-verification.txt), VietNote FP32, Aoede. Semantic
SELECT tắt. Bằng chứng ở `task-e-evidence/` và manifest tái lập
`attempt9/repro-manifest.json`. Không có commit tích hợp riêng cho gói đã chạy
trên VM; nó dùng commit nền 16432e6 cộng các file triển khai ghi trong manifest.

## Task D · LangGraph trong AgentSession local

Bật GSM_LIVEKIT_NATIVE_GRAPH_QA=1 cho backend và worker trong môi trường
test. Dùng baseline vietnote, Aoede streaming và trace local như Task C.3.
Giữ GSM_LIVEKIT_CONSENT_QA=false. Backend dùng configured_host để lấy
LangGraph và provider hiện có. Worker chuyển từng transcript đã commit qua
socket nội bộ và phát câu trả lời bằng AgentSession. Graph dùng ID lượt
tất định và journal của VoiceHost để loại replay.

Heartbeat vẫn cấp tối đa 500 ms từ lúc yêu cầu bắt đầu. Backend đọc
PostgreSQL trên executor riêng với kết nối tái sử dụng, đọc mới owner ở
mỗi request. Worker gửi heartbeat sớm hơn và không chấp nhận snapshot
đến sau khi grant trước đã hết hạn.

Smoke Chromium dùng cờ --native-graph của session-mic.smoke.mjs.
GSM_RTC_NATIVE_CDP trỏ tới Chromium có thiết bị thu thật hoặc ảo. Đặt
GSM_RTC_NATIVE_MIC_FEEDER thành đường dẫn script PowerShell phát WAV vào
thiết bị thu trước AEC. GSM_RTC_BOOKING_FIXTURES trỏ tới bộ WAV QA hiện có.
Harness nghe âm trên track browser trước khi khách gửi ACK cho tuyến
hoặc câu hỏi chọn địa chỉ. Worker drain chỉ mở điều kiện nhận ACK.
Đường này dừng ở đề nghị đặt xe và không cấp bằng chứng phát lời đọc
xác nhận booking.

Ca cuối có ba final, ba commit, ba lần chạy graph và ba phản hồi đến
Chromium. Tuyến Nhà Hát Lớn Hà Nội → Hồ Hoàn Kiếm được xác nhận qua ACK
của khách. Xe máy giá 13.800 đồng, đề nghị đặt chuyến ở trạng thái
PENDING. DB có 0 booking, 0 bằng chứng phát lời xác nhận booking và 0
bản ghi chống lặp tạo booking. Sau khi trình duyệt chủ động ngắt, SDK
đóng, owner CLOSED và room đã được dọn. Một ca trước đó tiếp tục chạy
sau khi một heartbeat mất 200,6 ms và hết thời gian chờ.

| Mốc đo (ms) | Ngắt lời chào | Yêu cầu tuyến | Xác nhận tuyến |
| --- | ---: | ---: | ---: |
| VAD end đến flush | 5 | 3 | 2 |
| Flush đến final | 193 | 158 | 201 |
| LangGraph | 1.430 | 2.947 | 2.362 |
| Aoede đến PCM đầu | 272 | 229 | 283 |
| Mic đến âm phản hồi trong Chromium, tính từ khi người dùng nói xong | 3.080 | 4.658 | 4.600 |

Trên đồng hồ audio Chromium, lời chào ngừng sau khoảng 498 ms từ khi
người dùng bắt đầu nói. Phản hồi kế tiếp bắt đầu khoảng 3.542 ms sau khi
lời chào ngừng. Có một ca thành công với tuyến đúng trong ba lần chạy.
Một lần VietNote nhận thiếu địa danh khiến kết quả bản đồ sai, lần còn
lại gặp khoảng nghỉ làm tách câu. Đồng hồ Chromium và worker lệch tới
khoảng 3,4 giây, nên chưa xác minh được độ trễ từ mic đến VAD hoặc PCM
đầu của worker đến Chromium. Các số đo trình duyệt dùng tín hiệu trên
track, trước loa vật lý.

## Task C.3 · Aoede streaming trong AgentSession local

Chạy worker QA với baseline vietnote hiện có, bật GSM_LIVEKIT_AOEDE_QA=1
và giữ đường dẫn GSM_LIVEKIT_VIETNOTE_TRACE trong thư mục QA local.
Google ADC và phiên bản google-cloud-texttospeech đã pin trong
[requirements của voice QA](../../eval/voice/requirements.txt) phải có
trong môi trường worker. Đặt GOOGLE_TTS_STREAMING=1 để dùng Chirp 3 HD
vi-VN-Chirp3-HD-Aoede streaming. Đặt cờ này về 0 để dùng đường unary
của adapter Google. AgentSession đóng luồng khi ngắt và đường QA không
thử lại RPC đã gửi.

Chạy Chromium smoke từ frontend với fixture hai câu của Task C.1.

~~~powershell
node tests/livekit/session-mic.smoke.mjs --audio-baseline=vietnote --aoede-tts
~~~

QA phát một lời chào để thử ngắt và trả lời bằng hai câu cố định sau hai
lượt VietNote. RoomIO phát trực tiếp PCM 16 kHz từ adapter Google.
VietNote FP32 giữ đệm đuôi 640 ms, Silero giữ fast VAD và endpointing
500–1.000 ms, Chromium giữ AEC, NS và AGC. Cloud Adaptive Interruption
đã tắt trong đường QA. WebSocket và đường QA phát WAV vẫn dùng các điểm
vào hiện có.

Thử echo có kiểm soát ở mức 6 dB vẫn ghi nhận tự ngắt với AEC bật.
Ngắt giả do vocalization ngắn vẫn có thể sinh final và commit.
Native resume có thể phát lại audio rồi mới cắt nếu final VietNote đến
muộn. Smoke Aoede dùng fixture tiếng nói, chưa xác nhận hai tình huống
này đã được giải quyết.

Kết quả local ngày 07/12/2026 là PARTIAL. Một phiên ghi nhận hai final
VietNote, hai commit và ba yêu cầu Aoede streaming. Chromium nhận lời
chào sớm hơn PCM cuối 661 ms, ngắt lời chào sau 440 ms và nhận cả hai
phản hồi kế tiếp. Worker hết authority sau phản hồi cuối và trước thao
tác kết thúc của Chromium. Lượt kiểm tra chặt hơn cũng hết authority
trong lúc đang phát. Các lần thử dọn được owner và phòng. Chuỗi
heartbeat và thời hạn authority vẫn áp dụng khi chạy Aoede.

## Contract nối frontend

Mọi route có prefix `/api/v1`, dùng Bearer của GSM-08 và trả envelope
`{data, meta}` hoặc `{error, meta}` cùng `Cache-Control: no-store`.

| Thao tác | Request | Kết quả |
|---|---|---|
| `POST /calls/{call_id}/livekit/join` | `request_id` UUID mới, `expected_context_revision`, `expected_audio_epoch` và `previous_session_id` tùy chọn | HTTP 200 cho khách sở hữu call LIVE đang ACTIVE. `data` gồm contract_version, transport, call_session_id, session_id, generation, room_name, participant_identity, server_url, participant_token, expires_at, lease_expires_at, context_revision, audio_epoch, dispatch_id, agent_name, agent_identity, controller, consent_enabled và hai cờ interrupt. |
| `POST /calls/{call_id}/livekit/heartbeat` | `session_id` hiện hành | HTTP 200, gia hạn lease phía client thêm 45 giây và trả mô tả phiên bỏ ba trường server_url, participant_token, expires_at. |
| `DELETE /calls/{call_id}/livekit/sessions/{session_id}` | Không cần body | HTTP 200 với `data.released=true`. Backend đóng owner, tăng audio epoch và xếp lịch xóa phòng SFU. |

JWT sống 60 giây, chỉ cấp mic publish và subscribe trong một phòng. Giữ token
trong bộ nhớ. Client đọc lại snapshot và gửi revision/epoch hiện hành khi tạo
generation mới. Một call ghim RTC khi reserve hoặc ghim WS khi backend cấp ticket
WS cho khách trong chế độ thử nghiệm. Ticket và wire WS của call WS vẫn theo
contract hiện hành.

Cấu hình local chỉ dùng lease phía client. Hai cờ interrupt luôn false và
`consent_enabled=false`. SFU tạo explicit dispatch để giữ dạng response của
prototype. Việc kiểm tra kết nối phòng không cần voice worker. Cleanup xóa phòng
và vô hiệu owner trong GSM-08. JWT đã cấp còn hiệu lực chữ ký đến hạn ban đầu.

## Dựng môi trường cô lập trên Windows

Chạy ở root repo, với Python 3.11 đã cài `requirements.txt` và
`eval/voice/requirements.txt`, Docker Desktop đang chạy.

```powershell
docker network create gsm08-rtc-session-qa
docker run -d --name gsm08-rtc-pg --network gsm08-rtc-session-qa -p 127.0.0.1::5432 -e POSTGRES_DB=gsm08_rtc -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16.16
docker run -d --name gsm08-rtc-probe --network gsm08-rtc-session-qa python:3.11-slim sleep infinity
docker exec gsm08-rtc-probe pip install --no-compile livekit==1.2.1

$env:APP_ENV = 'test'
$pgPort = (docker port gsm08-rtc-pg 5432/tcp).Split(':')[-1]
$env:DATABASE_URL = "postgresql://postgres@127.0.0.1:${pgPort}/gsm08_rtc"
$env:GSM_JWT_SECRET = [guid]::NewGuid().ToString('N')
$env:GSM_SEED_CUSTOMER_EMAIL = 'customer@example.test'
$env:GSM_SEED_OPERATOR_EMAIL = 'operator@example.test'
$env:GSM_SEED_CUSTOMER_PASSWORD = [guid]::NewGuid().ToString('N')
$env:GSM_SEED_OPERATOR_PASSWORD = [guid]::NewGuid().ToString('N')
$env:GSM_LIVEKIT_ENABLED = 'true'
$env:GSM_LIVEKIT_URL = 'ws://livekit:7880'
$env:GSM_LIVEKIT_API_URL = 'http://127.0.0.1:17880'
$env:GSM_LIVEKIT_API_KEY = 'local-rtc'
$env:GSM_LIVEKIT_API_SECRET = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:LIVEKIT_KEYS = "${env:GSM_LIVEKIT_API_KEY}: $env:GSM_LIVEKIT_API_SECRET"
docker run -d --name gsm08-rtc-sfu --network gsm08-rtc-session-qa --network-alias livekit -p 127.0.0.1:17880:7880 -e LIVEKIT_KEYS livekit/livekit-server:v1.13.11 --bind 0.0.0.0

$env:GSM_MANUAL_INPUT_POLICY = 'VOICE_FIRST'
Remove-Item Env:GSM_RELEASE_VOICE_MODE -ErrorAction SilentlyContinue
$env:GSM_VOICE_WS_URL = 'ws://127.0.0.1:18081/api/v1/voice-stream'
$env:CORS_ORIGINS = 'http://127.0.0.1:18081'
$env:DEEPSEEK_API_KEY = 'local-test-placeholder'
$env:GOOGLE_APPLICATION_CREDENTIALS = Join-Path $env:TEMP ("absent-rtc-adc-" + [guid]::NewGuid())
$env:GSM_VOICE_USAGE_DIR = Join-Path $env:TEMP ("gsm08-rtc-usage-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $env:GSM_VOICE_USAGE_DIR | Out-Null
$env:GSM_MAP_PROVIDER = 'NOMINATIM_OSRM'
$env:SMTP_HOST = ''
$env:REDIS_URL = ''
$env:OTP_HMAC_SECRET = ''
$env:GSM_OBS_ENABLED = 'false'
docker exec gsm08-rtc-pg pg_isready -U postgres -d gsm08_rtc
python -m src.gsm.db migrate
python -m src.gsm.db seed
$python = (Get-Command python).Source
$api = Start-Process -FilePath $python -ArgumentList '-m','uvicorn','src.main:app','--host','127.0.0.1','--port','18081' -WindowStyle Hidden -PassThru
```

Khi `http://127.0.0.1:18081/ready` trả HTTP 200, chạy đúng một lượt kiểm.
Script dùng auth seed, SDK Python trong Linux bridge và một call riêng để kiểm
WS tới `server.session.ready`. Không dùng Redis hay provider thật trong lượt này.

```powershell
python -m scripts.gsm_integration.livekit_session_smoke
```

Địa chỉ `ws://livekit:7880` dành cho probe trong mạng Docker. Frontend trên host
cần URL truy cập được từ trình duyệt và cấu hình ICE phù hợp.

## Smoke microphone trên frontend

Dùng lại PostgreSQL và container probe ở trên. Giữ LiveKit 1.13.11 và cấu hình
lại dịch vụ SFU local để trình duyệt trên host và probe trong bridge cùng kết
nối. Giữ ánh xạ TCP `127.0.0.1:17880:7880`, thêm TCP
`127.0.0.1:17881:17881` và UDP `127.0.0.1:17882:17882`. Trong
`LIVEKIT_CONFIG`, đặt:

```yaml
port: 7880
rtc:
  node_ip: 127.0.0.1
  use_external_ip: false
  advertise_internal_ip: true
  enable_loopback_candidate: true
  tcp_port: 17881
  udp_port: 17882
```

Khởi động lại API local với `GSM_LIVEKIT_URL=ws://127.0.0.1:17880` và thêm
`http://127.0.0.1:5173` vào `CORS_ORIGINS`. Probe trong Docker vẫn dùng
`ws://livekit:7880`.

Từ `frontend/`, dùng Node 22.22 trở lên cho SDK và chạy:

```powershell
$env:VITE_QA_LIVEKIT = '1'
$env:VITE_GSM_WEB_SESSION = '0'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:18081'
npm run dev
```

Smoke khởi đầu ở `/dev/login`, dùng đăng nhập seed thật rồi chuyển route
`/dev/livekit` trong cùng tài liệu để giữ Bearer trong bộ nhớ. Chạy từ
`frontend/` với biến seed và khóa SFU local của phần trên. Tùy chọn
`GSM_RTC_CHROMIUM` trỏ đến Chromium đã cài, nếu bỏ trống thì dùng Chromium
mặc định của Playwright.

```powershell
node tests/livekit/session-mic.smoke.mjs
```

Kết quả trên Windows · Chromium 159.0.8154.6 vào đúng phòng, publish mic từ
fixture WAV tổng hợp và báo AEC, NS, AGC đều bật, 48 kHz mono. Probe SDK 1.2.1
nhận 50 frame không im lặng, 24.000 mẫu ở 48 kHz mono, tương đương 0,50 giây.
ICE chọn UDP, cặp `host/prflx` được nominate và thành công. Release trả 200,
owner `CLOSED`, phòng vắng khỏi SFU. Call riêng qua WS nhận
`server.session.ready` trong cùng lượt smoke. Kết quả đo cấu hình capture,
chưa đo hiệu quả AEC, NS, AGC trên thiết bị thật.

## Smoke audio hai chiều

Dùng cùng API, Vite, LiveKit và container probe. Từ `frontend/`, với biến
môi trường của lượt kiểm microphone:

```powershell
node tests/livekit/session-mic.smoke.mjs --bidirectional
```

Probe Python thay vai agent thử nghiệm bằng JWT ký từ SFU local, khớp
`agent_identity` của dispatch và chỉ có quyền media trong phòng đó.
Trang QA giữ `autoSubscribe: false` và chỉ subscribe track audio nguồn
microphone từ đúng identity, loại participant AGENT và SID đã ghim. Nút
**Bật loa QA** mở playback bằng thao tác người dùng.

Sau khi probe nhận PCM từ microphone Chromium, nó phát fixture tiếng Việt
tổng hợp `eval/voice/barge-in-study/qa-0-0.wav` qua SDK native, PCM 48 kHz
mono, frame 20 ms và queue 100 ms. Lượt kiểm đo ba mốc riêng: lần đầu
Chromium quan sát gói RTP, cửa sổ PCM không im lặng đầu tiên tại AudioWorklet,
và sự kiện `playing` cùng mức tiến `currentTime` của audio element. Worklet
chỉ đo envelope RMS ở nhánh im lặng. Nó không phát thêm âm thanh.

Độ trễ lấy từ lần đầu gọi `capture_frame` phía Python. Đồng hồ container
và Chromium được đối chiếu với đồng hồ host qua vòng ping có RTT nhỏ nhất.
Độ trễ RTP vẫn có sai số do chu kỳ polling, còn mốc PCM gồm thời gian xử lý
cửa sổ 20 ms và chuyển thông báo từ worklet về trang. Các mốc này và
`playing` không phải phép đo âm thanh phát ra ở loa.

Kết quả 07/12/2026, một lượt trên Chromium 159.0.8154.6. Uplink nhận 50 frame
không im lặng ở 48 kHz mono (0,50 giây). Downlink gửi 171 frame, 3,420 giây
sau padding từ fixture 3,405 giây. Khoảng gửi lớn nhất 22,14 ms. Chromium
ghi 159 gói RTP, 0 mất, 0 mẫu concealment và 3,180 giây mẫu được jitter
buffer nhả. Bộ đếm `totalSamplesReceived` là 4,780 giây trên cả track, có
phần ngoài fixture. Envelope RMS khớp 0,966, với 0 ms thiếu liên tiếp ở các
cửa sổ nguồn vượt ngưỡng tín hiệu.

PCM không im lặng đầu tiên quan sát sau 277,2 ms tính từ lần submit đầu
của Python, gồm phần dẫn đầu dưới ngưỡng của fixture (khoảng 140 ms).
Tổng nửa RTT hiệu chỉnh đồng hồ là 5 ms, chưa gồm trễ callback và polling.
Gói RTP đầu được quan sát 84,6 ms trước submit và trạng thái `playing`
được quan sát 88,4 ms trước submit, khi track đã mở. Không tách được gói
RTP đầu của riêng fixture. Audio element chạy không mute và `currentTime`
tiến 3,719 giây trong cửa sổ đo. Release trả 200, owner `CLOSED`, phòng
đã xóa và call riêng qua WS nhận `server.session.ready`.

## Smoke một lượt với VoiceHost thật

API dùng hồ sơ `APP_ENV=test`, `GSM_LIVEKIT_ENABLED=true`,
`GSM_LIVEKIT_PIPELINE_QA=true` và `GSM_LIVEKIT_WORKER_TOKEN` tạm riêng
cho worker loopback. Khởi động VoiceHost theo cấu hình provider đã được cấp
và mở inspector bằng `scripts.voice_inspector.install` chỉ trên loopback.
Đặt `GSM_VOICE_TRACE=1` để đọc mốc STT, graph, TTS. Giữ speech credentials
ở API, chỉ cấp SFU credentials và token worker cho tiến trình worker. Dùng
SDK theo `src/services/livekit_worker/requirements.txt`, cấu hình
`GSM_LIVEKIT_WORKER_QA=isolated-voice`,
`GSM_LIVEKIT_BACKEND_URL=http://127.0.0.1:18081`, `LIVEKIT_URL`,
`LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` và tên agent trùng với dispatch.

```powershell
python -m src.services.livekit_worker start
# Terminal frontend, đặt GSM_RTC_INPUT_WAV tới WAV fixture của nhóm có im lặng đuôi
node tests/livekit/session-mic.smoke.mjs --voice-pipeline
```

Kết quả 07/12/2026 với một câu fixture có sẵn từ Nội Bài đến VinUni.
Browser → RTC → worker → VoiceHost chạy Silero, Google STT, LangGraph
với DeepSeek và VietMap, Google TTS rồi phát PCM về đúng room. Có một
final, một lần chạy graph, 0 booking. Phiên giữ audio epoch 1, revision 0
trước release. Worker drain 296 frame và SFU xóa phòng sau DELETE.
WebSocket cấp ticket và upgrade trên call riêng, dừng trước frame start
để tránh phát lời chào bằng Google TTS.

Silero chờ im lặng 1.280 ms. STT 1.738,65 ms, graph 3.046,35 ms, TTS
1.388,56 ms. Từ lần click bật mic tới PCM không im lặng tại browser là
11.945 ms. Từ PCM đầu vào VoiceHost tới mốc đó là khoảng 11.437 ms, và từ
endpoint VAD tới mốc đó là khoảng 6.777 ms. Worklet nhận tín hiệu khác im
lặng. Chưa đo loa vật lý.

STT nhận đúng Nội Bài và nghe VinUni thành “phim Uni”. Agent hỏi lại tên
đường hoặc mốc gần điểm đến sau khi tra bản đồ. Đây là một lượt xử lý và
phát âm thành công, còn fixture chưa chứng minh nhận dạng đúng tuyến.
Adapter tại mốc 5A chỉ nhận một final trên mỗi generation và giữ consent RTC đóng.

## Smoke hai lượt trong một phiên RTC

Từ milestone 5B.1, RTC giữ cùng VoiceHost call, graph và audio epoch trong
suốt phiên. Mỗi lần thu mới tạo ID lượt riêng, chỉ số PCM về 0 và Silero
detector mới qua `TurnSession`. PCM đến trong lúc STT, graph hoặc nguồn phát
đang bận được bỏ. Sau khi nguồn SDK drain hết phản hồi, worker gửi
`rtc.audio.drained` kèm response ID, audio epoch và chỉ số frame cuối. Adapter
so khớp cả ba trường rồi mới mở lượt kế tiếp. Tín hiệu chỉ xác nhận queue
gửi của worker đã cạn. Consent RTC vẫn đóng.

Đặt `GSM_RTC_INPUT_WAV` tới WAV PCM mono ghép hai fixture có sẵn. Để riêng
khoảng im lặng giữa hai câu đủ cho agent đọc xong phản hồi đầu. Ca QA dùng
fixture tuyến Nhà Hát Lớn–Hồ Hoàn Kiếm và câu “Đọc lại giúp mình”, ngăn bởi
36 giây im lặng, rồi 10 giây im lặng cuối. Chạy cùng smoke script:

```powershell
node tests/livekit/session-mic.smoke.mjs --voice-pipeline --two-turns
```

Smoke đối chiếu hai turn ID, hai lần graph, hai lần PCM audio agent ở Chromium,
audio epoch, revision, đích giữ qua lượt sau và không có booking, confirmation
hay receipt AUDIO. So mốc PCM của mỗi lượt với frame đầu của đúng response
để phát hiện audio cũ.

Lượt kiểm 07/12/2026 chưa đạt hai lượt. Lần mở phòng đầu không được SFU
cấp worker và dừng trước khi bật mic. Ca tiếp theo nhận một final hợp lệ
“Muốn đặt xe đi từ nhà hát lớn Hà Nội đến Hồ Hoàng Kiếm.” Graph chạy một
lần và tạo câu hỏi chọn điểm đón, revision từ 0 lên 2, epoch không đổi ở 1
trong khi xử lý. Worker báo timeout trước khi phát phản hồi. Không có lượt
STT thứ hai hay audio agent ở browser. Đã release, kết thúc call và đối
chiếu phòng đã xóa, 0 booking, 0 confirmation, 0 receipt AUDIO.

STT của lượt đầu mất 1.740,44 ms, graph 2.720,99 ms. Tái hiện riêng cho
thấy heartbeat có thể chờ khóa hàng call vượt 200 ms. Đã chuyển heartbeat
nội bộ sang đọc một snapshot không khóa hàng và kiểm lại khi giữ khóa
call. Chưa chạy lại thoại thật. Cần xác minh hai lượt và xác nhận thời
điểm phát xong ở browser trước khi tích hợp consent.

### Chạy lại trên heartbeat đọc snapshot · 07/12/2026

Đã khởi động lại API và worker từ `240b4cf`, giữ nguyên fixture, provider
và deadline worker. Lần mở phòng đầu không được SFU cấp worker, dừng trước
mic và dọn phiên với 0 lượt thoại. Lần sau hoàn tất hai lượt trong một
phiên đã xác thực. Bản sửa heartbeat dùng một câu SELECT không khóa hàng
call. Bản cũ đã được tái hiện chờ quá deadline 200 ms khi hàng call bị giữ
khóa, còn bản mới đã qua lượt chạy thật có cập nhật revision.

| Lượt | STT final | Epoch / revision sau graph | STT / graph / TTS | Endpoint đến PCM browser | PCM nguồn phát |
|---|---|---|---|---|---|
| 1 | Muốn đặt xe đi từ nhà hát lớn Hà Nội đến Hồ Hoàng Kiếm. | 1 / 2 | 1.744,50 / 2.413,98 / 3.052,44 ms | 7.786,70 ms | 904 frame |
| 2 | Lại giúp mình. | 1 / 2 | 937,07 / 862,87 / 2.716,95 ms | 4.916,50 ms | 942 frame |

Lượt hai thiếu từ “Đọc” so với fixture, nhưng agent đọc lại đúng ba lựa chọn
điểm đón của lượt đầu. Candidate điểm đến giữ nguyên. Worker drain phản hồi
đầu rồi backend ghi frame capture thứ hai sau 59 ms, với turn ID mới.
AudioWorklet nhận PCM không im lặng của hai phản hồi sau frame đầu của
từng response. Smoke exit 0 với 2 final, 2 lần graph, 0 booking,
0 confirmation và 0 receipt AUDIO. DELETE trả 200, owner CLOSED và phòng
vắng khỏi SFU. WS riêng cấp ticket và upgrade. Chưa đo loa vật lý hoặc
chứng minh phát xong từ browser. Consent RTC vẫn tắt.

## Booking consent RTC trong QA cô lập

`GSM_LIVEKIT_CONSENT_QA=true` chỉ có hiệu lực cùng `APP_ENV=test`,
`GSM_LIVEKIT_ENABLED=true` và `GSM_LIVEKIT_PIPELINE_QA=true`. Mặc định tắt.
`GSM_LIVEKIT_CONSENT_QA=true` cũng phải được truyền vào worker QA để worker
có quyền gửi dữ liệu. Token của khách tiếp tục cấm gửi dữ liệu LiveKit.
`consent_enabled` trong phiên quảng bá khả năng gửi ACK, còn quyền ghi
booking vẫn cần AUDIO receipt và một final xác nhận riêng được verifier chấp thuận.

Lời đọc cần ACK (gồm offer) và lời báo booking thành công đi qua kênh dữ liệu
LiveKit reliable, chỉ gửi cho participant khách của phiên. Khung PCM 20 ms
được đánh chỉ số để Chromium có điểm kết thúc rõ ràng. Các phản hồi khác
vẫn dùng track RTP đang có. Browser chỉ gửi ACK khi các frame đầy đủ và
đồng hồ đầu ra Web Audio đã qua điểm kết thúc. Worker drain chỉ xác nhận
việc gửi. ACK dùng REST bearer của khách ở
`POST /api/v1/calls/{call_id}/livekit/playback-finished`, gắn với phiên,
response, playback ID, epoch, revision, chỉ số cuối và mã offer hiện hành.
VoiceHost tái sử dụng receipt và kiểm tra người nói ở lượt sau. DB kiểm
tra lại owner đang hoạt động và gắn cả receipt lẫn final với generation.
Đường QA chạy API một tiến trình. Đồng hồ Web Audio đo đầu ra số của
trình duyệt, không xác nhận loa vật lý.

`GSM_RTC_BOOKING_FIXTURES` trỏ tới thư mục fixture WAV QA có sẵn
(`route.wav`, các câu chọn điểm, `yes.wav`, `motorbike.wav`, `book_explicit.wav`).
`GSM_RTC_BOOKING_ROUTE_WAV` có thể trỏ riêng đến đoạn tuyến đã kiểm.

```powershell
node tests/livekit/session-mic.smoke.mjs --voice-pipeline --booking
```

### Kết quả thử ngày 07/12/2026

Chromium đã phát đủ 1.004 frame danh sách điểm đón (20,08 giây) và ACK
được chấp nhận ở epoch 1, revision 2. Lượt “Tôi chọn số 1” dẫn tới bản
đọc đúng tuyến Nhà Hát Lớn Hà Nội Tràng Tiền → Hồ Hoàn Kiếm. Trình duyệt
bắt đầu phát 480 frame của bản đọc tuyến (9,60 giây) rồi phiên đóng
trước lúc phát hết. Không có ACK cho bản đọc tuyến, không có offer đặt xe
hay booking. DB ghi call ENDED và owner CLOSED, SFU ghi đã đóng phòng.

Các lần thử trước phát hiện heartbeat quá hạn và worker thiếu quyền gửi
dữ liệu SDK. Heartbeat nay chỉ thử lại trong thời gian còn lại của quyền
hiện hành. Quyền gửi dữ liệu chỉ mở cho worker QA có cờ consent. ACK cho
danh sách điểm đón đã qua đường này. Chưa xác minh xuyên suốt tới
AUDIO receipt của offer, final xác nhận hay lời báo mã chuyến.

## So sánh VoiceHost và AgentSession bằng WAV

Dùng API, worker SDK 1.9.0, Chromium và SFU local hiện có. Chỉ
`APP_ENV=test` với cả hai cờ LiveKit enabled/pipeline QA mới chấp nhận mode
baseline. Đặt cùng `GSM_LIVEKIT_BASELINE_MODE` và
`GSM_LIVEKIT_BASELINE_WAV` cho API và worker. WAV đầu ra là PCM16 mono 16 kHz,
dài 30–60 giây. Cả hai lần chạy dùng cùng `GSM_RTC_INPUT_WAV` cho microphone
Chromium, đủ dài cho 96 giây quan sát. Giữ cài đặt frontend QA và login
như phần trên.

- `legacy` với `GSM_LIVEKIT_CONSENT_QA=true` trên API và worker. VoiceHost
  đọc WAV từ nguồn fixture, gửi PCM qua WebSocket nội bộ và DataChannel
  tới bộ phát Web Audio. ACK thử nghiệm chỉ đánh dấu phát xong WAV.
- `native` với `GSM_LIVEKIT_CONSENT_QA=false`. RoomIO nối microphone của
  khách và track đầu ra của agent. `AgentSession.say(audio=...)` phát WAV
  qua RTP. Cả hai mode dùng cùng xác thực và giới hạn quyền của worker,
  không khởi tạo provider voice, không gửi lời xác nhận đặt xe.

Chạy từng mode từ `frontend/` sau khi API đã sẵn sàng và worker đã
đăng ký. Đổi mode trên cả hai tiến trình giữa hai lần chạy.

```powershell
node tests/livekit/session-mic.smoke.mjs --audio-baseline=legacy
node tests/livekit/session-mic.smoke.mjs --audio-baseline=native
```

Smoke in số liệu RTP/RTCP và ICE theo giây, trạng thái mic, thay đổi chất
lượng và tín hiệu ngắt/reconnect. RTP chiều agent ở mode `legacy` là track
rỗi; WAV được đo qua Web Audio và ACK. Mode `native` đo RTP nhận và PCM
giải mã trong Chromium. Đo tại trình duyệt không xác nhận loa vật lý.

### Quan sát local ngày 07/12/2026

Mode `legacy` hoàn tất WAV 37,98 giây, ACK HTTP 200 và đủ 96 mẫu
quan sát với mic hoạt động. Không ghi nhận `LOST` trước cleanup.
Trình duyệt xin release HTTP 200, owner chuyển CLOSED và phòng được xóa.

Hai lần thử đầu của mode `native` khởi động RoomIO và nhận RTP xuống
Chromium. Worker rời phòng sớm trong khi browser và ICE vẫn hoạt động.
Lần thử có kết nối đọc PostgreSQL tái sử dụng ghi `TimeoutError` ở worker,
không ghi `LOST`. Cách đọc này dùng cho cả hai mode trong lần so sánh
local, giữ nguyên giới hạn thời gian cấp quyền.

Ở lần native sau khi cấp WAV theo nhịp khung 20 ms, worker ghi
`complete=True` cho 1.899 khung (37,98 giây) và Chromium giải mã được
tín hiệu có tiếng trên track RTP. WAV có các khoảng im lặng dài.
So sánh này dùng một clip và một phiên mỗi mode hoàn tất, vì vậy chưa
đủ để quy lỗi `LOST` của kịch bản hai lượt trước đó cho VoiceHost.

## Barge-in AgentSession với Silero local

Giữ cấu hình API và worker của phép so sánh trên, tắt consent, dùng
Agents và Silero plugin cùng phiên bản 1.9.0. Chọn mode `barge` để hủy
playout ngay theo VAD. Chọn `barge-resume` để kiểm tra native pause và
resume sau đoạn vocalization ngắn. Khi chỉ dùng VAD, không có final
transcript để SDK phân biệt lời nói có nội dung với tín hiệu ngắn.

Cấp WAV đầu ra PCM16 mono 16 kHz dài 5–12 giây có lời nói rõ quanh
điểm chèn. WAV mic riêng có khoảng lặng mở đầu rồi có lời nói sau khoảng
8 giây tính từ khi Chromium mở thiết bị giả. Chọn đoạn mic dài cho
`barge` và đoạn ngắn cho `barge-resume`. Smoke kiểm tra sự chồng lấn
trên PCM thu thực tế, vì thời gian khởi động worker có thể thay đổi.
Đặt `GSM_RTC_BARGE_WORKER_LOG` trỏ vào stdout của đúng worker local.

```powershell
node tests/livekit/session-mic.smoke.mjs --audio-baseline=barge
node tests/livekit/session-mic.smoke.mjs --audio-baseline=barge-resume
```

Hai tap PCM 20 ms dùng chung AudioContext trong Chromium. Tap mic nằm
sau xử lý thu âm của trình duyệt. Tap agent lấy PCM giải mã từ track
RoomIO. So log SDK với hai tap bằng giờ hệ thống của cùng máy Windows.
Mốc VAD dùng thời điểm phát event user speaking, còn mốc hủy lấy từ
event `playback_finished` có `interrupted=True`. Các mốc này đo tại
trình duyệt và worker, ngoài đường âm thanh vật lý.

### Kết quả QA local ngày 07/12/2026

| Lần thử | Mic → VAD | Mic → hết audio browser | VAD → hủy tại worker | Audio còn sau hủy |
| --- | ---: | ---: | ---: | ---: |
| Ngắt thật 1 | 178 ms | 339 ms | 65 ms | 96 ms |
| Ngắt thật 2 | 249 ms | 539 ms | 67 ms | 223 ms |
| Đoạn giọng 360 ms | 169 ms | 320 ms | 949 ms | 0 ms |

Hai mẫu ngắt thật dừng sau 1,837 và 2,096 giây của clip agent 7,44 giây.
Cả hai vượt mục tiêu 300 ms. Đoạn giọng ngắn làm SDK tạm dừng ở 216 ms,
sau đó commit lượt theo VAD và hủy clip dù chế độ resume đang bật. Đây
là 1 lần ngắt giả trên 1 mẫu giọng ngắn có hiệu chuẩn. Phản hồi mới
2 giây phát thành công trong cả ba phiên.

Smoke hiệu chuẩn giờ browser với API cùng host bằng năm lần GET và
chọn lần có RTT thấp nhất. Chênh lệch thời gian trên số mẫu AudioContext
so với mốc theo giờ host trong hai lần ngắt thật lần lượt là 3 và 1 ms.
Các số đo là mẫu smoke đơn lẻ. Ba phiên giữ mic và track đầu ra,
cleanup HTTP 200, owner CLOSED, phòng bị xóa và 0 booking.

Windows SDK chạy job bằng thread. Worker đăng ký plugin trên main
thread và nạp model Silero trong prewarm để tránh import chậm sau khi
đã bắt đầu nhận heartbeat. Lần QA dùng API local với kết nối đọc
PostgreSQL tái sử dụng và worker với tên dispatch riêng, load cố định
trong launcher thử nghiệm. Thời hạn heartbeat giữ nguyên.

### Task B.1 · Tối ưu độ trễ ngắt thật · 07/12/2026

Chạy hai fixture mic trong cùng cấu hình Windows, Chromium, SFU và WAV
agent. Fixture 1 dùng WAV ngắt thật của Task B. Fixture 2 dùng
`eval/voice/barge-in-study/qa-1-1.wav` sau 8,2 giây im lặng. Mỗi cấu hình
có một lượt mỗi fixture. Các số đo dưới đây dùng mili giây.

| Cấu hình | Fixture | Mic → VAD | VAD → hủy | Sau hủy → audio dừng | Mic → audio dừng |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 1 | 135 | 64 | 102 | 301 |
| Baseline | 2 | 187 | 56 | 175 | 418 |
| Phát hiện nhanh | 1 | 65 | 60 | 55 | 180 |
| Phát hiện nhanh | 2 | 68 | 60 | 72 | 200 |
| Phát hiện nhanh và playout hint 10 ms | 1 | 93 | 79 | 68 | 240 |
| Phát hiện nhanh và playout hint 10 ms | 2 | 140 | 62 | 99 | 301 |

Bật cấu hình được chọn bằng `GSM_LIVEKIT_BARGE_FAST_VAD=1` ở worker
cô lập mode `barge`. RoomIO lấy khung mic 20 ms thay cho 50 ms, Silero
xác nhận bắt đầu tiếng nói ở 32 ms thay cho 50 ms và ngưỡng ngắt của
AgentSession là 80 ms thay cho 120 ms. Ngưỡng kích hoạt Silero giữ ở
0,50. Có thể đặt `GSM_RTC_BARGE_MIN_DURATION=0.08` cho smoke để xác
nhận worker đang dùng đúng cấu hình.

Silero suy luận theo khung 32 ms ở 16 kHz. Mốc Mic → VAD gồm cả đường
RTP chiều lên và thời gian gom khung ở RoomIO. AgentSession kiểm tra
`speech_duration` từ VAD trước khi yêu cầu hủy. Kết quả chỉ đo hiệu ứng
của cả nhóm phát hiện nhanh, gồm ba tham số.

SDK 1.9.0 đóng khung đầu ra RoomIO 50 ms và truyền `queue_size_ms=200`
cho `AudioSource`. API `AudioOutputOptions` của bản này không có trường
chỉnh hai giá trị đó. Khi hủy, SDK xóa phần PCM gom dở, rút các frame
chờ, gọi `AudioSource.clear_queue()` và báo `playback_finished`. Audio
còn nghe sau mốc này có thể gồm gói đã gửi và đệm ở đường nhận. Các
phép đo không tách riêng thời gian ở SFU, đường truyền và Chromium.

Đặt `GSM_RTC_BARGE_PLAYOUT_MS=10` trong smoke để lặp lại phép thử riêng
tùy chọn nhận `RemoteTrack.setPlayoutDelay(0.01)`. Chromium đọc lại
được hint 10 ms. Độ trễ jitter buffer trung bình theo bộ đếm RTP ở hai
fixture là 32,7 và 56,2 ms, so với 30,7 và 30,3 ms ở nhóm phát hiện
nhanh dùng cấu hình nhận mặc định. Giữ cấu hình nhận mặc định cho QA.

Sáu phiên đo đều giữ mic và track, phát được phản hồi sau hủy và
cleanup thành công. So đường bao PCM 20 ms của audio bình thường và
audio phục hồi với WAV cho hệ số tương quan 0,90–0,98, không thấy một
khung 20 ms mất tín hiệu theo ngưỡng kiểm. Kết quả giới hạn ở âm thanh
số và các fixture đã thử.

Với phát hiện nhanh và đệm nhận mặc định, ca đối chứng đưa xung nhiễu
50 ms và đoạn giọng 48 ms vào mic trong lúc agent phát. Tap mic ghi
nhận cả hai, SDK phát hết clip và phản hồi kế tiếp. Smoke chạy ca này
với `GSM_RTC_BARGE_NOISE_CONTROL=1`. Cả bảy phiên xác nhận owner
`CLOSED`, phòng đã xóa và 0 booking.

### Task C.1 · VietNote FP32 trong AgentSession

Mode `vietnote` chỉ chạy trong QA local. Đặt
`GSM_LIVEKIT_BASELINE_MODE=vietnote` cho API và worker, bật
`GSM_LIVEKIT_BARGE_FAST_VAD=1` ở worker và giữ consent tắt. Cấp
`GSM_LIVEKIT_VIETNOTE_MODEL_DIR` trỏ đến thư mục FP32 đã dùng trong
benchmark WS1 `stt-three-way/vietnote_adapter.py`. Benchmark đặt artifact
trong `followup-fp32/model` với bốn file `encoder.onnx`, `decoder.onnx`,
`joiner.onnx` và `tokens.txt`. Worker xác minh SHA-256 của cả bốn file
theo revision `8227a1ce93f0412360b6994cdcc8c323a4f5ff19`. Dùng
Sherpa-ONNX 2.0.3 từ runtime benchmark, Agents và Silero 1.9.0.

Adapter chuyển PCM16 mono 16 kHz sang float32 và giải mã tuần tự ngoài
event loop. Worker warm-up bằng stream riêng. Một lần flush có tiếng
nói thêm đúng 10.240 mẫu zero, gọi `input_finished`, giải mã phần đuôi
và reset stream. Adapter chụp số lượt khi enqueue flush để lần bắt đầu
kế tiếp không bị flush trước tiêu thụ. AgentSession giữ endpointing
fixed 0,5–3,0 giây. Khi release, adapter niêm phong STT trước
`aclose()` và đặt thời gian chờ transcript riêng của **shutdown** về 0,
phù hợp với giới hạn dọn worker 1 giây.

Smoke dùng hai WAV có reference từ dataset-r2 `rapid-r2-book-danang` và
`rapid-r2-correct-hanoi-pickup`, ghép sau 8,2 và 20 giây tính từ lúc
thiết bị mic giả bắt đầu. Chuyển từ 48 kHz sang 16 kHz bằng trung bình
nhóm ba mẫu như benchmark. Phản hồi agent đọc từ cùng WAV của Task B.
`GSM_LIVEKIT_VIETNOTE_TRACE` bật trace cục bộ cho fixture QA và cần
trỏ đến tệp riêng ngoài repo. Đặt `GSM_RTC_INPUT_WAV`,
`GSM_RTC_BARGE_WORKER_LOG` và `GSM_RTC_BARGE_MIN_DURATION=0.08` như
phần trên.

```powershell
node tests/livekit/session-mic.smoke.mjs --audio-baseline=vietnote
```

Smoke đếm interim/final và lượt commit từ AgentSession, kiểm hai clip
phản hồi ở tap PCM Chromium và chờ cả SDK đóng sau release. Chỉ chấm
CER và SyER với scorer đã có của benchmark `phase2_score.py`. Mốc
speech start/end lấy từ RMS của mic đã xử lý. CPU đo trên toàn worker
Windows, gồm RoomIO, Silero và các job thread. Peak RAM là peak working
set của tiến trình, gồm cả prewarm.

Lượt đạt ghi 16 interim, hai final, hai commit và hai phản hồi nghe
được ở Chromium. Chấm theo scorer WS1, Đà Nẵng có CER 0/119 và SyER
0/28, Hà Nội có CER 0/88 và SyER 0/22. Cả hai giữ phần đuôi.

| Fixture | Mic → interim đầu | Giải mã khi flush | Flush → final | Speech end → final |
| --- | ---: | ---: | ---: | ---: |
| Đà Nẵng | 1.319 ms | 70 ms | 72 ms | 1.150 ms |
| Hà Nội | 903 ms | 97 ms | 98 ms | 852 ms |

Một lần ngắt thật đạt 360 ms từ mic đến lúc audio dừng ở Chromium.
Peak working set của worker là 1,35 GB. CPU trung bình trong kịch bản
là 260,4% theo một lõi, tương đương 16,3% trên 16 CPU logic của máy.
Worker khởi tạo và warm-up khi nhận job VietNote trước khi mic bắt đầu
fixture. Lượt đạt ưu tiên API local và giới hạn CPU affinity của
worker ở 12 CPU logic. Các lượt bị timeout heartbeat hoặc không đạt
hiệu chuẩn đồng hồ không được tính vào số đo. Giới hạn heartbeat
giữ nguyên. Capture được nhả, owner CLOSED, phòng bị xóa và worker
báo `cleanup_failed=False`. PostgreSQL kiểm tra 0 booking.

### Task C.2 · Endpointing và native barge-in

Giữ thiết lập QA `vietnote` ở trên. Worker nạp Silero với thời gian
im lặng 200 ms và dùng endpointing fixed 200–1.000 ms của AgentSession.
RoomIO nhận PCM mono 16 kHz theo khung 20 ms. Silero dùng 32 ms tiếng
nói tối thiểu và ngưỡng 0,50. AgentSession dùng ngắt theo VAD từ 80 ms,
bật native pause/resume và đặt thời gian chờ ngắt giả ở 600 ms. Trình
duyệt giữ đệm nhận mặc định và bật AEC, NS, AGC. Trace `config` lấy
giá trị từ VAD, RoomIO và AgentSession sau khi start. FP32, warm-up và
10.240 mẫu zero khi flush vẫn dùng đường giải mã tuần tự ngoài event loop.

Trong SDK 1.9.0, VAD nhận im lặng và AgentSession tính phần endpointing
còn lại theo thời điểm tiếng nói cuối. Hai ngưỡng 200 ms có thể chồng lên
nhau. Native pause giữ audio đã xếp hàng trong `AudioSource`. Có final
transcript thì SDK hủy clip đang tạm dừng. Khi hết thời gian chờ mà chưa
có transcript, SDK có thể phát tiếp clip đó. Giới hạn output và quyền
heartbeat của worker giữ nguyên.

Chạy từ `frontend/` với cùng biến môi trường như C.1. Dùng tệp mic riêng
cho mỗi lượt và chạy tuần tự để ghép log theo khoảng thời gian.

```powershell
node tests/livekit/session-mic.smoke.mjs --audio-baseline=vietnote --vietnote-case=endpoint
node tests/livekit/session-mic.smoke.mjs --audio-baseline=vietnote
node tests/livekit/session-mic.smoke.mjs --audio-baseline=vietnote --vietnote-case=noise
node tests/livekit/session-mic.smoke.mjs --audio-baseline=vietnote --vietnote-case=resume
```

Lượt endpointing dùng lại cặp Đà Nẵng và Hà Nội. Fixture tạm dừng
`rapid-voice-mid-turn-pause` lấy từ cùng manifest dataset-r2, đưa vào mic
ở 8,2 giây và nối Hà Nội ở 24 giây. Để thử ngắt thật, nối một clip Hà Nội
ở 22 giây sau phần đầu WAV mic của từng fixture B.1. Với đối chứng tiếng
ồn B.1 và đoạn vocalization Task B, cửa sổ 18 giây kiểm trực tiếp
clip agent đang phát, các event pause/resume và số final của tín hiệu
ngắn. Mỗi trace transcript lưu riêng ngoài repo.

#### Endpointing với fixture chuẩn

Mỗi ô dưới đây là một quan sát, tính bằng ms. C.2 dùng cấu hình cuối.
Mic đo RMS trên PCM sau xử lý của Chromium. VAD end là event AgentSession
chuyển user từ speaking về listening. STT finalization tính từ lúc
decoder nhận flush đến event final, gồm khoảng giải mã. Commit đo tại
callback `on_user_turn_completed`.

| Fixture | Task | Speech end → VAD | VAD → flush | Flush → final | Speech end → final | Speech end → commit | CER | SyER |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hà Nội | C.1 | 753 | 1 | 98 | 852 | 854 | 0/88 | 0/22 |
| Hà Nội | C.2 | 497 | 27 | 82 | 606 | 608 | 0/88 | 0/22 |
| Đà Nẵng | C.1 | 1.010 | 68 | 72 | 1.150 | 1.152 | 0/119 | 0/28 |
| Đà Nẵng | C.2 | 516 | 39 | 104 | 659 | 678 | 2/119 | 1/28 |

Lượt C.2 này ghi hai final, hai commit và giữ bốn âm tiết cuối của
cả hai reference. Thời gian giải mã tại flush lần lượt là 80 và 102 ms
cho Hà Nội và Đà Nẵng. Worker dùng đỉnh 991.768.576 byte working set,
CPU trung bình 256,3% theo một CPU logic, tương đương 16,0% của host
16 CPU logic trong cửa sổ thử 24,98 giây.

Lượt kiểm endpointing đầu tiên với resume tắt tách câu Đà Nẵng thành hai
final. VAD bắt đầu đoạn kế 16 ms sau khi decoder bắt đầu flush đoạn
trước. Cả hai lượt dùng chung ngưỡng endpointing. Số mẫu hiện có chưa
xác lập nguyên nhân của chênh lệch phân đoạn giữa hai lượt.

Fixture `rapid-voice-mid-turn-pause` có khoảng lặng khoảng 1,48 giây
trong WAV nguồn. Trong một phiên giữ đủ 38/38 mẫu mic và đóng sạch,
fixture này tạo ba final cho một câu và có commit ngay trong khoảng
nghỉ. Final đoạn hai đến sau VAD start đoạn ba, với 90 ms chờ trong
hàng đợi STT từ lúc enqueue flush. Câu Hà Nội nối sau đó tạo thêm một
final khớp reference. Khi ghép các mảnh của fixture tạm dừng chỉ để chấm,
CER là 9/59 và SyER 5/16. Cấu hình 200–1.000 ms tiếp tục được giữ cho thử
nghiệm sau.

#### Interruption và giới hạn runtime

| Lượt | Mic → VAD | VAD → pause/hủy | Tồn dư đến khi trình duyệt dừng | Mic → dừng |
| --- | ---: | ---: | ---: | ---: |
| C.1, cùng câu Đà Nẵng, hủy trực tiếp | 133 ms | 77 ms | 150 ms | 360 ms |
| C.2, Đà Nẵng, native pause | 115 ms | 60 ms | 65 ms | 240 ms |
| C.2, fixture B.1 số 1, native pause | 129 ms | 56 ms | 135 ms | 320 ms |
| C.2, fixture B.1 số 2, lần đầu | 124 ms | 79 ms | 158 ms | 360 ms |
| C.2, fixture B.1 số 2, lần thử lại | 167 ms | 24 ms | 128 ms | 320 ms |
| C.2, Hà Nội nói chồng, mất authority sau pause | 132 ms | 59 ms | 107 ms | 298 ms |

Mỗi hàng là một mẫu. C.2 đo đến lúc audio biến mất tại tap giải mã
Chromium. Native hủy handle sau VAD 6.240 ms ở Đà Nẵng và 2.741 ms ở
fixture số 1 khi final về. Audio đã dừng trước mốc hủy. Câu Đà Nẵng
có một final và hai WAV sau commit phát xong trong phiên. Fixture số 1
phát hết WAV recovery 2 giây, sau đó mất authority trước fixture Hà Nội.
Trong năm lần tiếng nói chồng có tap đo được, hai lần đạt mục tiêu
300 ms. Bốn lần có WAV sau đó phát hết ở tap Chromium. Hai lượt fixture
B.1 số 2 đều tách câu ngắt thành hai final và cắt WAV recovery đầu tiên.
WAV kế tiếp phát đủ trong hai lượt đó. Một lượt Hà Nội cắt tiếng bằng
native pause nhưng mất authority trước khi có final. Các lần mất
authority trước khi có lời nói chồng nằm ngoài mẫu đo độ trễ.

Lượt đối chứng ngắn B.1 đưa hai tín hiệu đến mic, phát hết clip 7,44
giây, không pause/hủy và không có final hay commit. Đây là một lượt
kiểm hoàn tất. Hai lượt đối chứng trước đó mất authority trong playback.

Native recovery phát event `false-resumed=True` ở 3/5 lượt vocalization
có overlap. Cả năm lượt đều chưa đạt tiêu chí phát hết clip gốc với
0 final. Ở lượt 360 ms đầu, Chromium có tiếng trở lại sau khoảng trống
1.200 ms, sau đó SDK hủy clip vì có final. Hai lát cắt 230 và 180 ms
cũng resume rồi hủy khi final đến. Lượt 140 ms và lần lặp 360 ms hủy
trước khi resume. Các kết quả này giữ trạng thái **PARTIAL**.

Log local theo tên fixture nằm ở `%TEMP%/gsm08-task-c2-*-smoke.log`,
với stdout worker `gsm08-task-c2-vietnote-worker.out` và
`gsm08-task-c2-retry-vietnote-worker.out`. Trace transcript nằm riêng
ở `gsm08-task-c2-verified.jsonl` và `gsm08-task-c2-retry.jsonl`.
Cặp chuẩn, lượt pause và đối chứng tiếng ồn nhả capture, owner CLOSED,
xóa room và ghi 0 booking.

Trace C.1 ghi CPU worker 260,4% theo một CPU logic và không có cảnh báo
stall ≥100 ms trong cửa sổ của mẫu 360 ms. Thành phần lớn nhất đo được
là 150 ms audio còn nghe sau native cancel. Phiên khác ở C.2 có stall
Windows 116–353 ms trong FFI, logging hoặc vòng lặp I/O. Một số phiên
phải đóng theo hàng rào heartbeat. Lượt retry đặt ưu tiên High cho tiến
trình API, AboveNormal cho worker và affinity worker 12/16 CPU logic.
Giữ nguyên timeout và giới hạn authority theo cấu hình QA.

Claude kiểm độc lập source SDK 1.9.0, trace runtime và cách đo.
Hai ngưỡng im lặng 200 ms chồng nhau. Giờ browser và worker hiệu chuẩn
qua API cùng host, RTT nửa vòng ở các lượt đo chính là 11–24 ms. Mic
đo bằng ngưỡng RMS ở tap sau AEC. Âm tiết yếu ở đuôi có thể làm mốc
speech end sai lệch. Số mẫu nhỏ và đo tại tap browser, trước loa.

### Task C.2a.1 · So sánh endpointing 200 và 500 ms

Worker QA VietNote dùng Silero `min_silence_duration=0.5` và endpointing
fixed `min_delay=0.5`, `max_delay=1.0`. Trace sau khi start đọc lại các
giá trị từ Silero và AgentSession. Hai nhánh dùng cùng Fast VAD, native
pause/resume, VietNote FP32 và WAV agent của C.2.

Mỗi nhánh dùng một WAV mic dài 76 giây, PCM16 mono 16 kHz. Hà Nội và
Đà Nẵng bắt đầu ở giây 16 và 27,4. Các phiên bản
`rapid-voice-mid-turn-pause` bắt đầu ở giây 38, 45,8, 53,6 và 61,4.
Ba bản ngắn thay khoảng lặng từ giây 1,32 đến 2,80 của WAV nguồn bằng
300, 500 và 800 ms zero PCM. Bản 1.480 ms giữ waveform gốc sau khi
chuyển sample rate. SHA-256 của WAV ghép là
`9f19863a8defe0458fdd617d83f6e0d96d339a7b4485f86836dd6b8053acf260`.

Chạy smoke cũ với `--vietnote-case=endpoint-matrix` để thu đủ 72 giây.
`GSM_RTC_VIETNOTE_ENDPOINT_MS` xác nhận ngưỡng của worker đang chạy,
nhận 200 hoặc 500. Biến này không đổi cấu hình worker. Log đo nằm ở
`%TEMP%/gsm08-c2a1-*-smoke.log`, bộ ghép fixture và bộ giảm số liệu ở
`gsm08-c2a1-fixture.py` và `gsm08-c2a1-score.py` trong cùng thư mục.

Mốc hết lời là khung 20 ms cuối vượt RMS 0,005 ở tap mic Chromium,
sau khi khớp envelope của từng câu với WAV nguồn. Đo final và commit
cuối được gán cho câu theo thế hệ VAD. False cutoff là câu có ít nhất
một commit tới trước khi nói hết, sớm hơn biên bảo thủ bằng nửa RTT
cộng 40 ms. Đếm cả các final và commit bị tách. CER và SyER dùng scorer
WS1 trên các mảnh final nối theo thứ tự chỉ để chấm. Mỗi phiên bản
khoảng nghỉ dùng chung lời và giọng, nên mẫu này không ước lượng được
tỷ lệ cắt nhầm ngoài tập thử hoặc xác nhận mục tiêu sản phẩm 5%.

Kết quả cặp chính, một lượt trên mỗi cấu hình. Mỗi ô dùng thứ tự
200 → 500 ms. Độ trễ ở câu bị tách đo đến final hoặc commit cuối của
các mảnh, dù trước đó đã có một commit sớm.

| Câu | Hết lời → final (ms) | Hết lời → commit (ms) | Final / commit | CER | SyER | Cắt sớm |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Hà Nội | 518 → 878 | 523 → 896 | 1/1 → 1/1 | 0/88 → 0/88 | 0/22 → 0/22 | Không → Không |
| Đà Nẵng | 409 → 808 | 411 → 810 | 1/1 → 1/1 | 2/119 → 0/119 | 1/28 → 0/28 | Không → Không |
| 300 ms | 812 → 752 | 1.014 → 754 | 3/3 → 1/1 | 13/59 → 12/59 | 5/16 → 6/16 | Có → Không |
| 500 ms | 709 → 763 | 911 → 765 | 3/3 → 1/1 | 15/59 → 9/59 | 6/16 → 5/16 | Có → Không |
| 800 ms | 531 → 753 | 532 → 755 | 3/3 → 2/2 | 12/59 → 8/59 | 6/16 → 5/16 | Có → Có |
| 1.480 ms | 715 → 1.154 | 924 → 1.159 | 3/3 → 2/2 | 7/59 → 6/59 | 4/16 → 5/16 | Có → Có |

Cắt sớm giảm từ 4/4 xuống 2/4 trên các câu có khoảng nghỉ và từ 4/6
xuống 2/6 khi tính cả câu chuẩn. Tổng số final/commit từ 14/14 xuống
8/8. Với hai câu chuẩn, mức tăng trung bình là khoảng 380 ms đến final
và 386 ms đến commit. Cả hai lượt chính thu đủ 72/72 mẫu trạng thái
mic, nhả capture, đóng SDK và owner, xóa phòng, ghi 0 booking.

Lượt lặp 500 ms cũng cho 8 final, 8 commit và 2/4 câu có khoảng nghỉ bị
cắt sớm, ở cùng các mức 800 và 1.480 ms. Lượt này giữ mic 72/72, dọn
sạch và ghi 0 booking.

| Câu | Hết lời → final / commit, lượt lặp (ms) | CER | SyER |
| --- | ---: | ---: | ---: |
| Hà Nội | 1.288 / 1.291 | 0/88 | 0/22 |
| Đà Nẵng | 938 / 940 | 2/119 | 1/28 |
| 300 ms | 846 / 851 | 13/59 | 6/16 |
| 500 ms | 918 / 922 | 12/59 | 6/16 |
| 800 ms | 923 / 928 | 8/59 | 5/16 |
| 1.480 ms | 2.586 / 2.592 | 8/59 | 5/16 |

Ở 500 ms, commit đầu đến trước khi nói hết lần lượt 2.544 và 3.255 ms
ở hai câu bị tách của lượt chính, rồi 2.340 và 2.867 ms ở lượt lặp.
Final 2.586 ms ở đuôi câu 1.480 ms gồm 1.110 ms chờ xử lý flush
trong STT và 589 ms từ xử lý flush đến final. Độ trễ của một lượt
phụ thuộc tải runtime bên cạnh ngưỡng im lặng.

Claude xác nhận diff, giá trị runtime và kết quả của bộ giảm số liệu.
Đổi ngưỡng RMS sang 0,003 hoặc 0,010 hoặc dùng timestamp output của
tap vẫn cho cùng phân loại cutoff. Timestamp output làm mốc hết lời
dịch khoảng 50 ms, tương tự ở cả hai nhánh. Đồng hồ mẫu lệch so với
giờ hệ thống trong hai lượt, nên phép đo chính khớp waveform và dùng
timestamp wall theo từng câu. Các bản chèn zero PCM có nền lặng khác
WAV gốc, và cặp chính chỉ
gồm hai phiên chạy tuần tự. Nhánh 200 ms chạy từ mã C.2 `e5962b2`
trước khi chỉnh ngưỡng.

Smoke barge-in C.2 chạy lại trên 500 ms đo một lần dừng tiếng ở browser
sau 280 ms, có đúng hai final và hai commit, phát WAV sau ngắt, giữ
mic 38/38 và dọn sạch với 0 booking.

### Task C.2a.2 · Vòng đời final VietNote

Giữ Silero 500 ms và AgentSession fixed 500–1.000 ms như C.2a.1.
Trace cũ fixture B.1 số 2 ở nhánh 200 ms có flush đoạn 1, VAD mở đoạn
2 sau 19 ms và final đoạn 1 theo sau VAD start 222 ms. VietNote giải mã
ngoài event loop. Adapter đã gắn số thế hệ ở lúc flush nhưng luôn đưa
kết quả vào hàng chờ commit khi decode xong. AgentSession nhận final
cũ trong khi đã xử lý đoạn mới và có thể commit mảnh cũ sau VAD end
của đoạn mới, trước khi final của đoạn mới sẵn sàng.

VietNote gắn thế hệ của flush vào request ID và kiểm tra lại khi SDK
lấy final từ stream. Nếu VAD đã mở thế hệ khác, adapter ghi
`stale_final_dropped` và bỏ final khỏi đường chuyển tiếp. Chỉ final
được chuyển mới tạo mục chờ commit. Cơ chế một flush hữu hiệu mỗi
thế hệ vẫn giữ nguyên. Hai câu khác thế hệ có thể có cùng nội dung
và mỗi câu vẫn được commit. Các final đã chuyển trước khi VAD mở
đoạn mới vẫn theo cơ chế commit native.

Phân loại bằng số thế hệ và dấu thời gian. Duplicate là nhiều final
cùng thế hệ. Stale là final xuất hiện sau VAD start của thế hệ sau.
Các thế hệ riêng qua endpointing có thể hợp lệ dù nguồn WAV là một
câu dài. C.2a.1 minh họa điều đó ở khoảng nghỉ 800 và 1.480 ms với
cấu hình 500 ms. Hai lượt matrix và một lượt barge-in cũ của C.2a.1
có 18 final, không thấy duplicate hoặc stale.

Kiểm thử SDK tái hiện final cũ lọt qua khi thế hệ kế đã mở. Sau sửa,
test bao phủ cả lúc decoder còn xử lý và lúc kết quả đã có trong
hàng đợi stream. Đo Chromium dùng `final_forwarded` đối chiếu từng
event `user_input_transcribed` và đếm riêng các final cũ bị chặn.
Các log local nằm ở `%TEMP%/gsm08-c2a2-after-*-smoke.log`
và trace riêng `gsm08-c2a2-after.jsonl`.

Claude xác nhận lỗi ở ranh giới VietNote–SDK. SDK vẫn có hàng đợi
giữa stream và consumer. Khi bỏ một final trễ, lời ở mảnh cũ có thể
bị mất nếu VAD đã tách một câu nguồn. Adapter giữ ranh giới thế hệ và
không ghép mảnh cũ vào lời của thế hệ mới.

Kết quả Chromium sau sửa, mỗi hàng là một phiên với hai câu. Cả ba
phiên dùng đúng ngưỡng 500–1.000 ms.

| Fixture | Final/commit câu ngắt | Final/commit câu tiếp theo | WAV recovery phát hết |
| --- | ---: | ---: | --- |
| Đà Nẵng → Hà Nội | 1/1 | 1/1 | Có, 96 khung có tiếng |
| B.1 số 1 → Hà Nội | 1/1 | 1/1 | Có, 97 khung có tiếng |
| B.1 số 2 → Hà Nội | 1/1 | 1/1 | Có, 97 khung có tiếng |

Tổng cộng 0/6 duplicate, 0/6 stale, 6 final và 6 commit. Ba phiên
giữ mic 38/38 mỗi phiên, dọn owner và phòng, ghi 0 booking. B.1 số 2
có trace và playback đầy đủ nhưng không qua kiểm tra hiệu chuẩn đồng
hồ của harness: offset tuyệt đối cộng nửa RTT là 46 ms, ngưỡng 45 ms.
Hai smoke còn lại qua. Ba câu Hà Nội khớp reference, câu Đà Nẵng giữ
đuôi với CER 2/119 và SyER 1/28. B.1 số 2 nhận đủ câu nguồn khi đối chiếu
nội dung, B.1 số 1 có final nhưng thiếu reference đã xác minh để chấm
độ đầy đủ. Nhánh chặn final cũ được tái hiện bằng test stream, chưa
phát sinh lại tự nhiên trong ba ca Chromium ở 500 ms. Năm test VietNote
chạy với SDK 1.9.0 đều qua. Trạng thái PARTIAL.

### Task C.2a.3 · Phục hồi sau ngắt giả

Giữ Silero 500 ms, AgentSession 500–1.000 ms và hàng rào final theo thế
hệ của C.2a.2. Runtime local vẫn dùng ngắt VAD 80 ms, `min_words=0`,
native pause/resume và `false_interruption_timeout=0.6`.

Trong Agents 1.9.0, bộ đếm 600 ms bắt đầu khi VAD báo hết lời.
SDK chờ quyết định kết thúc lượt nếu nó còn chạy. Khi một final có chữ
đến, SDK có thể hủy handle đang pause. Nếu timer đã resume, một
final sau đó vẫn có thể ngắt clip vừa phát tiếp. Trong năm ca vocal cũ
có ba event resume, nhưng clip gốc vẫn bị hủy ở cả năm. Hai ca có tiếng
trở lại ở tap Chromium sau pause khoảng 1.370 và 1.526 ms. Đây là
mốc phát tiếp tạm thời.

Lỗi ở các ca vocal đã tái hiện là STT tạo final có chữ từ tín hiệu
không chủ định nói. Đổi timer không sửa bản chép. Ngưỡng số từ có thể
loại lượt ngắn thật. `backchannel_boundary` thuộc chế độ adaptive và
SDK cần dịch vụ LiveKit Inference cho chế độ đó. Worker local giữ
cấu hình để lời nói ngắn còn được đưa đến AgentSession.

Smoke ghi bằng chứng guard trước kiểm tra final/commit. Một lần
phục hồi đạt khi có pause, SDK resume, tap Chromium có audio trở lại
sau khoảng lặng, clip gốc phát hết và lượt thử có 0 final, 0 commit.
Tỷ lệ phục hồi dùng số lần ngắt giả làm mẫu số. Tỷ lệ ngắt giả dùng
số phiên có stimulus âm tính đã xác minh làm mẫu số. Hai xung ngắn
trong cùng fixture tiếng ồn tính là một phiên đối chứng. Ca mất
authority hoặc thiếu bằng chứng đồng hồ được ghi riêng. Số đo
pause → tiếng trở lại dùng tap Chromium và giờ host, trước loa.

| Chỉ số | Lượt cũ C.2, endpoint 200 ms | C.2a.3, endpoint 500 ms |
| --- | ---: | ---: |
| SDK báo resume sau ngắt giả | 3/5 | 0/7 |
| Phục hồi xong clip gốc | 0/5 | 0/7 |
| Ngắt sai trên stimulus âm tính | 5/6 | 7/9 |

Trong 9 phiên âm tính hợp lệ ở C.2a.3 có hai phiên tiếng ồn ngắn: clip
phát hết, 0 final và 0 commit. Bảy phiên vocalization 140–360 ms đều
tạo một final và một commit ngoài dự kiến, với final đến 97–184 ms sau
VAD end. Một lượt 230 ms mất authority sớm và không đạt hiệu chuẩn
đồng hồ. Lượt 230 ms lặp lại hoàn tất phép đo và nằm trong 9 mẫu.
Các cohort chạy khác ngưỡng endpointing và khác số lần lặp. Số liệu
mô tả các fixture đã thử, chưa đủ để ước lượng tỷ lệ trong sản phẩm.

Log local `%TEMP%/gsm08-c2a3-*-smoke.log` và reducer
`gsm08-c2a3-reduce.mjs` dùng trace riêng `gsm08-c2a2-after.jsonl` trong
cùng thư mục. Claude kiểm source SDK, diff harness và replay trace
độc lập. Harness ghi được cả resume tạm thời bị cắt lại và resume
phát hết qua kiểm tra logic, còn Chromium chưa có mẫu phục hồi
hoàn tất để đo độ trễ thành công.

Trong bốn phiên ngắt thật hợp lệ có bốn câu ngắt được nhận final và
commit, sau đó có WAV mới phát hết tại Chromium. Ba phiên ngắt sạch
khỏi clip gốc mà không resume giữa chừng. Cặp câu chuẩn, B.1 số 2 và
hai lượt câu Việt ngắn 0,88 giây tạo tổng cộng 8 final, 8 commit,
không thấy final trùng hoặc lỗi thời trong trace.

Hai lượt câu 0,88 giây đều giữ lượt thật, với CER 4/12 và SyER 2/3
cho câu ngắn. Một lượt bị chờ 900 ms trong hàng đợi flush, nhận final
sau VAD end 1.181 ms. SDK đã resume ở 615 ms rồi hủy clip khi final
đến và phát phản hồi mới. Lượt còn lại nhận final sau 479 ms và
không resume tạm thời. Một lần thử câu ngắn trước đó mất authority
trước khi có bằng chứng speech và không tính vào bốn mẫu. Các phiên
đã đo dọn sạch, 0 booking. Trạng thái PARTIAL.

### Task C.2a.5a · Smoke LiveKit Cloud Inference

Trong QA VietNote, đặt `GSM_LIVEKIT_ADAPTIVE_QA=1` để yêu cầu native
Adaptive Interruption. Cấp `LIVEKIT_INFERENCE_API_KEY` và
`LIVEKIT_INFERENCE_API_SECRET` riêng cho worker. SDK dùng hai biến
Inference cho Cloud và vẫn dùng cặp RTC hiện có để kết nối SFU local.
Mốc xác nhận inference là metric có thời gian phản hồi của máy chủ,
ngoài dấu hiệu detector active lúc khởi động.

Smoke Chromium với fixture B.1 số 2 và probe SDK 1.9.0 nhận HTTP 401
ở WebSocket Inference. Probe xác nhận SDK đọc đúng hai biến riêng.
Worker bật detector rồi ghi rõ chuyển về VAD khi gặp lỗi. Chưa có
phản hồi inference để đo độ trễ. Smoke nhả mic và xóa room với 0
booking. Kết quả NO-GO cho A/B.

Sau khi cập nhật key Cloud, ánh xạ riêng cặp `LIVEKIT_API_KEY` và
`LIVEKIT_API_SECRET` của Cloud sang biến Inference khi khởi chạy
worker. SFU local vẫn dùng cặp key riêng. Phép kiểm thử gặp timeout
và lỗi DNS ở lượt đầu, sau đó xác thực WebSocket thành công (HTTP 101).
Lượt Chromium chạy lại ghi một kết quả Adaptive từ ba yêu cầu, RTT
211,4 ms và thời gian xử lý mô hình 19,7 ms. Probe SDK độc lập cũng
nhận kết quả Cloud, RTT 134,7 ms và xử lý mô hình 22,7 ms. Lượt
Chromium đạt không fallback, đóng phiên sạch, 0 booking. Kết quả GO
cho A/B trong QA. Khi đo A/B, ghi riêng các lượt có fallback.
