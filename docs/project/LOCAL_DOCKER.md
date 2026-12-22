# Chạy ứng dụng GSM-08 bằng Docker local

Compose mặc định phục vụ phát triển web và API. Profile voice đi kèm dùng WebSocket và Google STT/TTS, nên cần ADC khi chạy đường AI này. [Phát triển ứng dụng](RUN_LOCAL.md) · [QA Native LiveKit](LIVEKIT_SESSION_LOCAL.md). Bundle production dùng cấu hình và ingress riêng.

Mở **http://localhost:8080/login** để dùng React, FastAPI và PostgreSQL tích hợp từ OTP tới cuộc gọi, báo giá, xác nhận đặt xe và lịch sử.

Để chạy demo DeepSeek cô lập, dùng [`start-mvp-demo.cmd`](../../start-mvp-demo.cmd) với cấu hình demo riêng `.venv/mvp-docker/demo.env`. Script mở trang QA `/dev/login` của stack đó. Prototype Groq dùng launcher cũ được ghi lại trong [runbook lưu trữ](../google-llm-v1/runbook.md).

## Chuẩn bị lần đầu

Cần Docker Desktop đang chạy, Docker Compose ≥ 2.24 và trình duyệt có microphone. Container tự cài Python/Node/Firebase CLI; không cần venv hoặc npm trên host để chạy stack. VietMap, DeepSeek và Google STT/TTS vẫn là dịch vụ bên ngoài và cần credential/quota hợp lệ.

Từ root repo:

```bash
docker compose run --rm --no-deps setup
```

Lệnh tạo `.env` từ mẫu nếu thiếu và chỉ điền các giá trị local còn trống: mật khẩu PostgreSQL, JWT secret, hai danh tính seed và UID chạy API. Nếu có, key tile VietMap public được lấy từ `frontend/.env.local`. Không thay giá trị đã có và không in secret. `.env` được giữ private và không đưa vào image.

Trước khi chốt snapshot usage, dừng voice host native để không ghi thêm trong lúc chuyển môi trường. Setup chỉ stage các usage ledger từ `.venv` (hoặc `GSM_VOICE_USAGE_DIR`) vào `.docker-local/usage`, dưới thư mục cha private bị Git bỏ qua. Init nhập chúng vào volume, giữ lịch sử dài hơn nếu hai bản cùng chuỗi append-only; dùng file lock và ghi atomic để giữ cap đã dùng trước khi chuyển từ native sang Docker. Nếu hai bản đã phân nhánh khác nhau, init dừng để đối soát, không ghi đè hoặc reset cap. Với usage dir ngoài repo không mount được vào setup container, copy riêng `voice-booking/google-usage.jsonl`, `nlu-trial-usage.jsonl` và `deepseek-nlu-usage.jsonl` tới staging theo đúng cây thư mục trước khi chạy setup. Không copy audio/transcript hoặc toàn bộ `.venv`.

Trong `.env`, kiểm tra các giá trị bạn nhận từ nhóm:

| Trường | Mục đích |
| --- | --- |
| `VIETMAP_API_KEY` | VietMap phía backend, token dành cho request server |
| `VITE_VIETMAP_TILEMAP_KEY` | Token public dành cho bản đồ trình duyệt, cho phép origin `http://localhost:8080` |
| `DEEPSEEK_API_KEY` | LLM hiểu lời khách |
| `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_QUOTA_PROJECT` | Project/quota Google STT/TTS |
| `GOOGLE_STT_*`, `GOOGLE_TTS_*` | Giữ cấu hình voice đang được nhóm sử dụng và các giới hạn local |
| `GSM_GOOGLE_ADC_FILE` | Tùy chọn: đường dẫn tuyệt đối tới file ADC trên host |

Mặc định Compose mount read-only `$HOME/.config/gcloud/application_default_credentials.json` vào API. Nếu chưa có ADC, tạo bằng `gcloud auth application-default login` trên host hoặc nhận cấu hình xác thực đã được nhóm cấp. Không copy credential vào repo/image. API dùng UID của chủ thư mục repo để đọc file ADC private mà không chạy root. Nếu file ADC thuộc UID khác, đặt `GSM_RUNTIME_UID` phù hợp trước khi build.

## Chạy hằng ngày

```bash
docker compose up -d --build --wait
```

Mở **http://localhost:8080/login**. Chỉ web loopback 8080 được publish. API, PostgreSQL và Auth Emulator liên lạc qua mạng Docker. Backend/Vite/Emulator đang chạy ngoài Docker trên các cổng 8000/5173/9099 không bị chiếm cổng.

Stack gồm `web` (React + Nginx), `api` (voice và REST cùng một worker), `postgres`, `auth-emulator` và `init` chạy một lần. `init` đợi database healthy rồi migrate/seed; API đợi init thành công cùng emulator healthy; web đợi API `/ready`. Provider configured trong readiness không chứng minh credential/quota hay từng request provider thật đã đạt.

Nếu đang chạy stack cũ từ `compose.pilot.yml`, dừng stack đó trước khi chuyển vì hai file dùng chung tên project/service mặc định. `down` không xóa volume. Muốn chạy song song, dùng project name riêng cho pilot và hiểu rằng volume của project mới không chứa dữ liệu pilot cũ; không thay project name của stack có dữ liệu chỉ để tránh lỗi.

Các URL nội bộ, OTP mode, origin, route provider và voice policy được Compose đặt đúng cho local. Không cần sửa `DATABASE_URL` của môi trường host. Browser dùng API cùng origin và voice `ws://localhost:8080/api/v1/voice-stream`; không nhập tên service Docker vào URL trình duyệt.

### Dùng Vite 5173 với API Docker 8080

Giữ Docker đang chạy ở `http://localhost:8080`. Trong `frontend/.env.local`, đặt `VITE_API_BASE_URL=http://localhost:8080` và cấu hình khóa hiển thị VietMap cho origin của cả hai cổng. Từ gốc repo chạy `npm --prefix frontend ci` khi cần cài dependencies, sau đó `npm --prefix frontend run dev:live`. Mở `http://localhost:5173/login`. Dùng cùng hostname `localhost` trong trình duyệt và URL API. Khởi động lại Vite khi đổi biến môi trường.

Sau khi sửa ứng dụng, build lại web/API Docker bằng lệnh phía trên. Kiểm `/ready` trên 8080, rồi kiểm cùng chức năng trên hai cổng. Hai giao diện dùng chung PostgreSQL qua API. Bộ kiểm luồng nhập tay có trong [đặc tả luồng khách](MVP_FLOW.md) và [bàn giao FE](FE_HANDOFF.md).

### Pilot local có thoại hỗ trợ

Trên stack phát triển loopback, đặt `GSM_MANUAL_INPUT_POLICY=NONVOICE_PILOT`, `GSM_HUMAN_RELAY_ENABLED=true` và `GSM_VOICE_WS_URL=ws://localhost:8080/api/v1/voice-stream` trong environment của API. Giữ `GSM_WEB_SESSION_ALLOW_HTTP_LOOPBACK=true` và `http://localhost:8080` trong cả `CORS_ORIGINS` lẫn `GSM_WEB_SESSION_ORIGINS`. Các origin HTTP loopback khác đang dùng cho phát triển cũng có thể giữ trong danh sách. Dùng URL `http://localhost:8080/login` với bản web Docker đã cấu hình cùng WebSocket origin.

Ở cấu hình này, `/ready` báo `human_audio_available=true` và `ai_voice_available=false`. Người nhận ca mời khách vào audio và hai vai trò lấy ticket sau khi khách chấp nhận. Backend khởi tạo relay với cấu hình HUMAN_ONLY. Chế độ pilot dùng VietMap cho địa chỉ và tuyến, còn relay hoạt động mà không gọi DeepSeek hoặc Google STT/TTS. Profile QA có quy tắc origin riêng. [QA relay](HUMAN_RELAY_QA.md)

## Đăng nhập OTP

Đăng nhập thông thường dùng email OTP khi Redis và SMTP đã được cấu hình. Sau khi xác minh, mở **Tài khoản → Thông tin cá nhân** để xem email, tên và ảnh. Đăng nhập lại cùng tài khoản để đọc hồ sơ và lịch sử đã lưu. [Runbook email OTP](otp-auth/RUNBOOK.md)

Các bước sau dùng SMS Emulator trong môi trường phát triển.

1. Chọn SMS trên form, nhập số điện thoại test Việt Nam tại `/login` và bấm Nhận mã OTP.
2. Trong terminal riêng, lấy mã của đúng số vừa nhập:

```bash
docker compose exec auth-emulator node /app/otp.mjs 0900000001
```

3. Nhập mã sáu số vào trang đăng nhập. Emulator không gửi SMS. Lệnh chỉ in mã của số test được yêu cầu; không in toàn bộ danh sách.
4. Bắt đầu cuộc gọi, cho phép microphone, chốt hai địa chỉ, nghe giá và xác nhận chuyến. Mã thành công do backend cấp có trạng thái `CONFIRMED`.

Bản frontend build dùng gateway thật. Không có route `/dev/login` trong bản build. Tài khoản seed vẫn được tạo phục vụ công cụ dev; login OTP mới mặc định có vai trò CUSTOMER. Cấp quyền operator cho đúng user bằng công cụ quản trị hiện có, không đổi vai trò từ trình duyệt.

## Theo dõi, dừng và dữ liệu

```bash
docker compose ps
docker compose logs --tail 80 api init
docker compose down
```

`down` giữ database, Firebase identities, voice usage ledger. Emulator export khi dừng bình thường rồi import khi khởi động lại; crash/force kill có thể mất thay đổi emulator chưa export. Không dùng `down -v` khi cần giữ dữ liệu. Khởi động lại bằng lệnh hằng ngày. Không đổi `GSM_PG_PASSWORD` sau khi volume PostgreSQL đã có dữ liệu mà chưa đổi password trong database tương ứng.

Với image hỗ trợ `VIETNAM`, đặt `GSM_SERVICE_REGION=VIETNAM` trong `.env`. Để nạp bộ 3.000 xe trên volume cũ, chạy `docker compose exec api python -m src.gsm.db seed-pilot-catalog` sau khi API dùng image và cấu hình mới. Chạy lặp giữ booking, tài khoản và phân bổ xe. Bộ này cần vị trí từng xe và giữ nguyên số lượng khi chạy lại.

Riêng profile QA Hà Nội cũ, nếu hết xe demo sau nhiều lần đặt, có thể bổ sung bằng:

```bash
docker compose exec api python -m scripts.gsm_integration.prepare_fleet
```

Lệnh bổ sung xe QA rảnh tới mức bốn xe đủ điều kiện tuyến mẫu cho mỗi loại, giữ nguyên lịch sử và xe đã phân bổ. Chỉ cho phép database development/test trên loopback hoặc service Docker `postgres`; không tự động bổ sung lúc khởi động.

## Khi khởi động không đạt

| Biểu hiện | Kiểm tra |
| --- | --- |
| PostgreSQL báo thiếu password hoặc init lỗi seed | Chạy `setup`, kiểm tra biến được nêu trong lỗi; giữ nguyên giá trị đã dùng với volume cũ |
| Docker báo không tìm thấy ADC mount | Tạo ADC hoặc đặt `GSM_GOOGLE_ADC_FILE` đúng đường dẫn file; SDK đọc biến đường dẫn trong môi trường container |
| `/ready` trả 503 | Xem `docker compose logs --tail 80 init api`, kiểm tra migration và DB |
| Không nhận OTP | Kiểm `docker compose ps`, rồi helper của đúng số test; không gửi SMS và không cần Firebase browser key |
| VietMap không hiện bản đồ | Kiểm `VITE_VIETMAP_TILEMAP_KEY` ở root `.env`, origin cho phép và build lại web |
| Voice không nối được | Dùng đúng URL `localhost:8080`, kiểm mic và log API; không thay ticket URL bằng `api:8000` |
| Google/DeepSeek trả lỗi hoặc chạm cap | Kiểm ADC/IAM/project/API/quota/cap và ledger; không xóa ledger để bỏ qua giới hạn |

Điều phối xe là `SIMULATED`, giá là `PROJECT_DEMO`. Stack local không phải cấu hình deploy production. Xem [voice host](../google-llm-v1/agent-flow.md), [bàn giao BE](BE_HANDOFF.md) và [bàn giao FE](FE_HANDOFF.md) để phân biệt các phép thử hạ tầng, fixture và provider live.
