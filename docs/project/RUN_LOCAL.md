# Phát triển ứng dụng GSM-08 trên máy

Dùng Vite và FastAPI để sửa web, thử nghiệp vụ và đặt xe nhập tay. [Chạy bằng Docker](LOCAL_DOCKER.md) · [QA Native LiveKit](LIVEKIT_SESSION_LOCAL.md). Production dùng Native LiveKit cho AI. Phần Bật voice bên dưới hướng dẫn profile WebSocket tương thích.

Bản tích hợp chính chạy trên Docker ở **8080**. Để sửa UI trên **5173** với cùng API và dữ liệu, làm theo [hướng dẫn hai cổng](LOCAL_DOCKER.md#dùng-vite-5173-với-api-docker-8080). Các bước dưới đây dành cho cấu hình chạy FastAPI riêng ở **8000**.

## Yêu cầu

- Python 3.11 trở lên, Node.js ≥ 22.19
- PostgreSQL (đã kiểm trên bản 18)
- Hai key VietMap riêng cho server và tile/style trình duyệt

## 1. Backend

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # rồi điền các biến ở bảng dưới
python -m src.gsm.db migrate
python -m src.gsm.db seed          # tạo tài khoản seed và đội xe mô phỏng
uvicorn src.main:app --reload --port 8000
```

Kiểm tra: `GET http://127.0.0.1:8000/ready` trả `"status": "ready"`, `map_provider=VIETMAP` và `maps_configured=true`.

API tự chạy job xóa kết quả tìm địa chỉ của provider sau 1 giờ; chạy tay bằng `python -m src.gsm.retention --once`. Worker `python -m src.gsm.dispatch` chỉ cần cho booking pending tạo trước REST 1.4.0. Sau khi clone, cài hook ghi log AI một lần theo mục [Cài hook ghi log AI](../TEMPLATE.md#4-cài-hook-ghi-log-ai).

Xem [runbook VietMap](vietmap/RUNBOOK.md) để kiểm hai profile tuyến trên desktop.

## 2. Frontend

```bash
cp frontend/.env.example frontend/.env.local    # đặt VITE_API_BASE_URL=http://localhost:8000 và VITE_VIETMAP_TILEMAP_KEY
npm --prefix frontend ci
npm --prefix frontend run dev                   # http://localhost:5173, gọi backend thật
npm --prefix frontend run dev:demo              # chế độ demo, không cần backend
```

Mở `http://localhost:5173/login` để thử OTP. Cấu hình Redis/SMTP cho email theo [runbook OTP](otp-auth/RUNBOOK.md), hoặc dùng SMS Emulator trong profile development. `/dev/login` dành cho QA với tài khoản seed và chỉ có trong Vite dev. Giữ frontend và API cùng hostname loopback để cookie hoạt động.

## Biến môi trường chính

Backend (`.env`, mẫu đầy đủ ở [.env.example](../../.env.example)):

| Biến | Ví dụ | Ý nghĩa |
|---|---|---|
| `DATABASE_URL` | `postgresql://user:pass@localhost:5432/gsm08` | PostgreSQL |
| `GSM_JWT_SECRET` | chuỗi ngẫu nhiên ≥ 32 byte | Ký access token |
| `GSM_SEED_CUSTOMER_EMAIL`, `GSM_SEED_CUSTOMER_PASSWORD` | | Tài khoản khách khi seed |
| `GSM_SEED_OPERATOR_EMAIL`, `GSM_SEED_OPERATOR_PASSWORD` | | Tài khoản tổng đài viên khi seed |
| `CORS_ORIGINS` | `http://localhost:5173` | Origin của frontend |
| `GSM_MANUAL_INPUT_POLICY` | `NONVOICE_PILOT` | Cho phép nhập tay không cần voice |
| `GSM_MAP_PROVIDER` | `VIETMAP` | Provider bản đồ |
| `VIETMAP_API_KEY` | trống | Key riêng của backend cho Autocomplete, Place, Reverse và Route |
| `GSM_SERVICE_REGION`, `GSM_SERVICE_BOUNDS` | `VIETNAM`, `[105.65,20.85,106.05,21.23]` | `VIETNAM` dùng polygon. Khung tọa độ dành cho profile cũ và phạm vi feed Hà Nội được giữ lại. |
| `GSM_PHONE_AUTH_MODE` | `DISABLED` / `EMULATOR` / `FIREBASE` | Cách đăng nhập OTP qua SMS |
| `REDIS_URL`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_APP_PASSWORD` | | OTP email: Redis giữ challenge, SMTP gửi mã. [Runbook OTP](otp-auth/RUNBOOK.md) |
| `GSM_WEB_SESSION_ORIGINS` | `http://127.0.0.1:5173,http://localhost:5173` | Origin được cấp cookie phiên web |
| `GSM_PROVIDER_RESULT_RETENTION_S` | `3600` | Thời gian giữ ứng viên đã resolve |
| `DEEPSEEK_API_KEY` | | LLM `deepseek-flash` của host thoại AI tích hợp |
| `AI_LOG_API_KEY` | | Key ghi log AI của từng thành viên, xem [AI usage logging](../TEMPLATE.md#ai-usage-logging) |

Frontend (`frontend/.env`):

| Biến | Ví dụ | Ý nghĩa |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | Địa chỉ backend |
| `VITE_VIETMAP_TILEMAP_KEY` | trống | Key public giới hạn origin cho tile/style VietMap |
| `VITE_FIREBASE_*` | | Cấu hình Firebase khi bật SMS thật |
| `VITE_VOICE_WS_ORIGIN` | | Origin voice host khi có |

Không commit `.env` hay token. Hướng dẫn cấu hình chi tiết từng nhóm: [INTEGRATION](backend-catalog/INTEGRATION.md#cau-hinh-nhom).

## Bật voice

Profile dưới đây dùng VoiceHost/WebSocket và Google STT/TTS. Google ADC cần khi profile gọi Google. Để kiểm Native, dùng [hướng dẫn LiveKit QA](LIVEKIT_SESSION_LOCAL.md) với provider và cơ sở dữ liệu riêng.

Voice host chạy chung tiến trình FastAPI. Để thử AI voice trong development, dùng cấu hình sau.

| Cần | Cách làm |
|---|---|
| Thư viện voice | `pip install -r eval/voice/requirements.txt` |
| DeepSeek | Điền `DEEPSEEK_API_KEY` trong `.env` của API. Groq thuộc prototype và các lượt replay dùng adapter Groq. |
| Google Cloud STT/TTS | `gcloud auth application-default login`, đặt `GOOGLE_CLOUD_PROJECT` và `GOOGLE_CLOUD_QUOTA_PROJECT` |
| Bật AI ở backend development | `GSM_MANUAL_INPUT_POLICY=VOICE_FIRST` và `GSM_VOICE_WS_URL=ws://localhost:8000/api/v1/voice-stream` |
| Origin thoại ở frontend | `VITE_VOICE_WS_ORIGIN=ws://localhost:8000` trong `frontend/.env.local` |

Chạy một Uvicorn worker với `--ws-max-size 4096 --ws-max-queue 16`. Kiểm `/ready` báo `ai_voice_available=true` khi thử AI và `human_audio_available=true` khi thử thoại với tổng đài viên. Để chạy riêng relay local, giữ cấu hình URL và origin như trên, dùng `NONVOICE_PILOT` cùng `GSM_HUMAN_RELAY_ENABLED=true`. Production chọn `FULL`, `HUMAN_ONLY` hoặc `OFF` qua runbook. `GSM_VOICE_TRACE=1` ghi thời gian từng bước. [Hợp đồng thoại](../contracts/voicecontract.md) · [Chế độ phát hành](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

## Truy vấn mẫu

### Trên giao diện

Đăng nhập tài khoản khách rồi thử:

| Thao tác | Kết quả mong đợi |
|---|---|
| Điểm đón `ga hà nội`, điểm đến `công viên thống nhất` | Tối đa 5 gợi ý; báo giá có phương án ô tô và xe máy, mỗi loại một tuyến riêng trên bản đồ |
| Bấm "Dùng vị trí hiện tại" khi đặt cho mình | Khi định vị và tra địa chỉ thành công, tự điền điểm đón theo GPS. Khách vẫn có thể sửa và chốt tuyến. |
| Chọn phương án, bấm đồng ý | Nhận mã chuyến trạng thái CONFIRMED |
| Vào lịch sử chuyến, chọn đặt lại | Hai địa chỉ cũ được điền sẵn, giá mới được tính lại |
| Bấm gặp tổng đài viên, đăng nhập tài khoản tổng đài viên ở cửa sổ khác | Ca hiện trong hàng chờ, nhân viên nhận ca và thấy ngữ cảnh |

### Qua REST

Mỗi lệnh ghi (trừ đăng nhập) cần header `Idempotency-Key` (UUID mới) và `Authorization: Bearer <token>`.

```bash
API=http://127.0.0.1:8000/api/v1
key() { python -c "import uuid; print(uuid.uuid4())"; }

# 1. Đăng nhập tài khoản seed
TOKEN=$(curl -s -X POST $API/auth/login -H "Content-Type: application/json" \
  -d '{"email":"<GSM_SEED_CUSTOMER_EMAIL>","password":"<GSM_SEED_CUSTOMER_PASSWORD>"}' | python -c "import sys,json; print(json.load(sys.stdin)['data']['access_token'])")
AUTH="Authorization: Bearer $TOKEN"

# 2. Mở cuộc gọi
curl -s -X POST $API/calls -H "$AUTH" -H "Content-Type: application/json" -H "Idempotency-Key: $(key)" \
  -d '{"voice_mode":"LIVE","locale":"vi-VN"}'

# 3. Tìm điểm đón (thay CALL_ID và revision theo phản hồi trước)
curl -s -X POST $API/calls/CALL_ID/address-candidates -H "$AUTH" -H "Content-Type: application/json" -H "Idempotency-Key: $(key)" \
  -d '{"slot":"PICKUP","query":"ga hà nội","expected_context_revision":0}'
```

Các bước tiếp theo theo thứ tự: tìm điểm đến (`slot: DROPOFF`) → `POST /calls/{id}/route-confirmations` → `POST /calls/{id}/quotes` → `POST /calls/{id}/confirmation-requests` → `POST /confirmation-requests/{id}/presentations` → `POST /bookings`. Swagger tại `/docs` có sẵn ví dụ cho từng bước.

## Kiểm thử

```bash
make lint
pytest tests/ -v                                          # test cần DB tự bỏ qua khi thiếu GSM_TEST_DATABASE_URL
GSM_TEST_DATABASE_URL=postgresql://… pytest tests/ -v     # đủ bộ, dùng một PostgreSQL có thể xóa
npm --prefix frontend run check                           # typecheck, lint, unit test, build
```

Kết quả kiểm thử từng module nằm ở [BE handoff](BE_HANDOFF.md) và [FE handoff](FE_HANDOFF.md).
