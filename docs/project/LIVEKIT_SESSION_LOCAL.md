# Phát triển và kiểm thử Native LiveKit

Dùng hướng dẫn này để thử quyền sở hữu phiên, audio WebRTC và hội thoại trong môi trường cô lập. [Hợp đồng Voice](../contracts/voicecontract.md) quy định API, snapshot, ACK và lỗi. [Nhật ký các thử nghiệm trước](../history/livekit-session-local.md) giữ nguyên cấu hình và số đo theo từng mốc.

## Chọn cấu hình kiểm thử

| Mục tiêu | Dịch vụ và provider |
| --- | --- |
| Join, heartbeat, release | FastAPI test, PostgreSQL thử nghiệm và LiveKit Server. Smoke bên dưới dùng SDK probe, không cần worker AI hay provider giọng nói. |
| Mic, audio hai chiều, ngắt lời | Web dev và worker của profile QA. Giữ model, SDK, origin và URL kết nối cùng môi trường. Có thể phát fixture PCM trước khi dùng provider thật. |
| Hội thoại và xác nhận đặt xe | API và worker cùng cấu hình đã duyệt, dispatch mô phỏng, cơ sở dữ liệu và ngân sách provider riêng. Kiểm ca hợp lệ, từ chối, chen lời và gửi lại. |
| Đối chiếu production | So image, web, model và overlay của release candidate với runtime công khai. Production dùng ChunkFormer và VieNeu. Profile QA cũ có thể dùng VietNote hoặc Google. VieNeu trên bản hiện tại cần release profile phù hợp và SDK/model đã pin. [Cấu hình phát hành](../../infra/livekit-acceptance/PRODUCTION-RUNTIME.vi.md). |

Google ADC cần khi bài thử gọi Google STT/TTS, ví dụ VoiceHost qua WebSocket hoặc Native QA dùng Aoede. Smoke quyền sở hữu và relay không dùng STT/TTS. ChunkFormer và VieNeu xử lý cục bộ hai bước này. [Chuẩn bị ChunkFormer](LIVEKIT_CHUNKFORMER_STT.md) · [QA relay](HUMAN_RELAY_QA.md).

## Dựng môi trường cô lập trên Windows

Cần Python 3.11, Docker Desktop và dependency trong `requirements.txt` cùng `eval/voice/requirements.txt`. Chạy từ gốc repo trong PowerShell với cổng 18081 và 17880 còn trống. Các container và tài khoản dưới đây chỉ dành cho QA.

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

## Kiểm audio và hội thoại trong trình duyệt

1. Chạy `npm --prefix frontend ci` và chuẩn bị Chromium của Playwright. Dùng trang dev LiveKit với `VITE_QA_LIVEKIT=1`, tài khoản seed, API QA và URL WebRTC mà browser truy cập được.
2. Nếu chạy worker, cài [requirements worker](../../src/services/livekit_worker/requirements.txt), dùng SFU credential chung với API và agent name khớp dispatch. Cấp worker token riêng cho API và worker. Chạy `python -m src.services.livekit_worker start` với profile QA đã chọn. [Compose cho môi trường nghiệm thu](../../infra/livekit-acceptance/README.vi.md#build-và-kiểm-tra-cấu-hình).
3. Từ `frontend/`, chạy `node tests/livekit/session-mic.smoke.mjs` để thử mic. Với profile voice pipeline, cấp `GSM_RTC_INPUT_WAV` và dùng `node tests/livekit/session-mic.smoke.mjs --voice-pipeline`. Ca booking cần cấu hình consent và fixture riêng. [Ca thử đã lưu](../history/livekit-session-local.md#booking-consent-rtc-trong-qa-cô-lập).
4. Kiểm phòng đúng, mic đến worker, audio đến browser và tuyến giữ đúng sau reconnect. Ca từ chối hoặc ngắt đề nghị phải có 0 chuyến. Ca hợp lệ tạo đúng một chuyến mô phỏng. Sau mỗi ca, kiểm owner đã thu hồi và phòng đã dọn.

## Dọn môi trường QA

Đóng phiên trên browser trước. Dừng tiến trình local đã khởi động và dọn đúng các container, mạng của lần QA. Giữ volume thử nghiệm nếu còn cần tái hiện. Các lệnh QA chỉ dùng cho cơ sở dữ liệu, bí mật và host thử nghiệm.
