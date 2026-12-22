# GSM-08 · Unified OTP Auth · Gate 3

Production dùng OTP email cho khách và tổng đài viên. Phiên web dùng cookie HttpOnly, sau đó client nhận bearer ngắn hạn khi cần gọi API. SMS đang tắt trên host công khai. Readiness chỉ kiểm khả năng phục vụ, còn việc gửi và nhận email được nghiệm thu riêng. [Host hiện hành](../production-runtime.md) · [Khôi phục production](../../../infra/terraform-gcp/RUNBOOK.vi.md). Các mục phát hành dùng hostname cũ bên dưới thuộc mốc trước đó.

## Chuẩn bị máy phát triển

1. Cài dependencies bằng `python -m pip install -r requirements.txt`. Dùng PostgreSQL development riêng. Chạy `python -m src.gsm.db migrate` để áp chuỗi migration hiện hành 001–021, gồm `006_email_otp`, `007_web_sessions` và `016_account_avatar`. `python -m src.gsm.db seed` chỉ dành cho development/test và vẫn tạo tài khoản mật khẩu cũ phục vụ `/dev/login`.
2. Với FastAPI chạy trực tiếp, dùng `REDIS_URL` trỏ Redis private. Trên máy phát triển có thể bind Redis riêng cho OTP vào loopback. Khi dùng `compose.pilot.yml`, mặc định API dùng `redis://redis:6379/0` qua mạng internal, Redis không publish cổng. Dịch vụ giữ dữ liệu trong volume với AOF đồng bộ và `noeviction`. `GSM_PILOT_REDIS_URL` chỉ dùng khi trỏ sang Redis private khác mà API có thể truy cập từ container.
3. Dùng `.env` hoặc secret store của **máy chủ** cho `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_APP_PASSWORD`, `SMTP_FROM_NAME`, `OTP_HMAC_SECRET`, `REDIS_URL` và `GSM_JWT_SECRET`. `OTP_HMAC_SECRET` là 32 byte ngẫu nhiên dạng 64 ký tự hex, riêng cho mỗi môi trường và riêng với khóa JWT. `SMTP_USER` là địa chỉ gửi đã được nhà cung cấp cấp quyền. Cổng 465 dùng TLS ngay khi mở kết nối, các cổng khác bắt buộc STARTTLS với xác minh chứng chỉ. Dùng SMTP fixture hoặc mail catcher trong development.
4. Mở API bằng `python -m uvicorn src.main:app --host 127.0.0.1 --port 8000 --no-access-log`. Trong terminal FE đặt `$env:VITE_API_BASE_URL='http://127.0.0.1:8000'`, chạy `npm --prefix frontend run dev:live`, mở `http://127.0.0.1:5173/login`. Với HTTP dev, dùng cùng hostname loopback cho FE và API, chọn `localhost` cho cả hai hoặc `127.0.0.1` cho cả hai. Nếu Vite dùng cổng khác 5173, cập nhật `GSM_WEB_SESSION_ORIGINS` và `CORS_ORIGINS` rồi khởi động lại API. `GSM_WEB_SESSION_ALLOW_HTTP_LOOPBACK` có hiệu lực chỉ trong dev/test. `/ready` báo `email_otp_ready` và `web_session_ready` theo cấu hình và DB/Redis. Xác thực SMTP, SMTP chấp nhận thư và thư đến inbox là ba mốc kiểm riêng.

### Kiểm hồ sơ sau khi xác minh email

Trên 8080 và 5173 dùng cùng API, đăng nhập cùng tài khoản, mở **Thông tin cá nhân** và so email với email vừa xác minh. Đổi tên hoặc ảnh rồi đăng xuất và đăng nhập lại. Mở **Chuyến của tôi** để đối chiếu chuyến đã lưu. Dùng một tài khoản khác để kiểm tách biệt hồ sơ và lịch sử. [Hai cổng local](../LOCAL_DOCKER.md#dùng-vite-5173-với-api-docker-8080) · [Hợp đồng hồ sơ](../../contracts/apicontract.md#delta-1160--hồ-sơ-tài-khoản)

## Kênh và dữ liệu

- Web desktop mặc định email. SMS chỉ khả dụng khi `/ready` báo `EMULATOR` hoặc `FIREBASE`. Ở production, backend chỉ bật SMS nếu chủ dự án đặt `GSM_PRODUCTION_SMS_ENABLED=true`, cấu hình `FIREBASE` với project/key thật và cấp ngân sách SMS. Nhánh gửi SMS vẫn yêu cầu reCAPTCHA. Firebase Auth Emulator chỉ dành cho dev/test và dùng project `demo-*` trên loopback. [Cách chạy Firebase Emulator](../backend-catalog/INTEGRATION.md#chạy-miễn-phí-ở-máy-phát-triển).
- Email được trim và chuẩn hóa chữ thường ASCII, không gộp dấu chấm hoặc địa chỉ có hậu tố `+`. Challenge Redis hết hạn sau 180 giây, cooldown gửi lại 60 giây. IP và mailbox có các cửa sổ 1 giờ và 24 giờ. Giới hạn gửi tương ứng 15/80 mỗi IP, 5/20 mỗi mailbox. Giới hạn thử tương ứng 30/120 mỗi IP, 10/25 mỗi mailbox, tối đa 5 mã sai trên một challenge. Các cửa sổ được tính từ lần đầu trong mỗi kỳ giới hạn và vẫn áp dụng khi gửi lại. Giữ cấu hình proxy tin cậy để FastAPI đọc đúng IP khách.
- Redis giữ fingerprint HMAC theo mailbox/IP, HMAC OTP ràng buộc challenge/mailbox và địa chỉ mã hóa xác thực với TTL. Chỉ gửi thành công tới SMTP và ghi challenge thành công mới trả `200`. SMTP từ chối dứt khoát giữ challenge trước và cho thử lại sớm nhất sau tối đa 10 giây. Timeout không rõ kết quả giữ cửa sổ 60 giây và không phát challenge mới. Nếu Redis mất kết nối, API trả `503`. Nếu OTP đã consume nhưng DB hoặc cấp phiên thất bại, API trả `OTP_RESTART_REQUIRED`. Khách xin mã mới sau cooldown, và có thể đăng nhập lại cùng tài khoản đã tạo nếu giao dịch DB thực tế đã commit.
- Migration 006 bổ sung định danh `users.email_otp_address` và dấu xác minh. Cặp `email/password_hash` legacy, Firebase issuer/subject, quyền, trạng thái, user ID và booking được bảo toàn. Một địa chỉ trùng bất kỳ email legacy đã chuẩn hóa cần quản trị viên xử lý riêng. Khi gặp hai dòng legacy chỉ khác hoa/thường, giữ nguyên cả hai, kiểm tra chủ sở hữu và chọn ID trước khi gắn định danh. Không tự gắn email vào tài khoản Firebase.
- Cấp quyền nhân viên qua terminal quản trị DB. Sau khi xác minh danh tính nhân viên và họ hoàn tất OTP, chạy `python -m src.gsm.db grant-operator <user_id>` bằng ID đã kiểm. Muốn giữ ID của nhân viên email/mật khẩu cũ, quản trị viên xác minh mailbox và collision trước, gắn địa chỉ đã chuẩn hóa vào `email_otp_address` trên đúng tài khoản active không có `phone_subject`, rồi nhân viên hoàn tất OTP đầu tiên. Mốc `email_otp_verified_at` do xác minh OTP ghi. Quyền tiếp tục lấy từ `/auth/me`, kể cả khi đổi quyền hoặc khóa tài khoản. Không chuyển tài khoản dev/seed nguyên trạng lên production.
- Phiên web có hạn cố định 7 ngày cho khách và 12 giờ cho tổng đài viên. API đọc `GSM_WEB_SESSION_CUSTOMER_TTL_SECONDS` và `GSM_WEB_SESSION_OPERATOR_TTL_SECONDS` khi tạo phiên mới. Các cookie và dòng PostgreSQL đã cấp giữ hạn cũ, người dùng đăng nhập lại để nhận hạn mới. F5 và làm mới JWT giữ nguyên hạn phiên.
- JWT vẫn giữ trong memory và có hạn tối đa 15 phút. Web gọi `POST /api/v1/auth/session` qua cookie HttpOnly trước yêu cầu cần JWT sắp hết hạn. Nếu API từ chối JWT sớm, web thử khôi phục cùng tài khoản và vai trò. Chỉ thao tác đọc được tự gửi lại. Trên HTTPS cookie có tiền tố `__Host-`, `Secure`, `Path=/` và chỉ thuộc host cấp phiên. `DELETE /api/v1/auth/session` thu hồi phiên và xóa cookie. Khóa tài khoản hoặc nâng quyền khách lên tổng đài viên thu hồi phiên web đã cấp. Chạy lại lệnh cấp quyền cho tài khoản đã là tổng đài viên giữ phiên hiện tại. REST client dùng Bearer riêng vẫn nhận JWT tối đa 15 phút.
- Khi refresh ở bước nhập mã, browser chỉ khôi phục challenge ID, kênh, hạn và mốc được gửi lại trong `sessionStorage`. Người dùng có thể nhập mã tiếp hoặc nhập lại địa chỉ nhận để gửi mới. JWT, OTP và email đầy đủ không nằm trong metadata. Mail OTP gửi cả text/plain và HTML theo bố cục Cineon, dùng nhận diện GSM-08.

## Kiểm thử tái hiện

Trỏ `GSM_TEST_DATABASE_URL` và `GSM_TEST_REDIS_URL` vào PostgreSQL và Redis test riêng. Test tự tạo schema PostgreSQL và namespace Redis theo lượt, dùng SMTP double trong bộ nhớ.

```powershell
$env:GSM_REQUIRE_POSTGRES_TESTS='1'
$env:GSM_REQUIRE_REDIS_TESTS='1'
$env:GSM_TEST_WEB_SESSION_BROWSER='1'
python -m pytest -q -s tests/test_api/test_gsm_web_session.py tests/test_api/test_gsm_email_otp.py tests/test_api/test_gsm_phone_agent.py tests/test_api/test_gsm_postgres.py
python -m ruff check src tests
npm --prefix frontend run check
Push-Location frontend
npx playwright test --config=playwright.live.config.ts otp.spec.ts
Pop-Location
```

## Nghiệm thu trên host HTTPS

Host hiện hành và hướng dẫn Native nằm trong [hồ sơ production](../production-runtime.md) và [runbook GCP](../../../infra/terraform-gcp/RUNBOOK.vi.md). Các lệnh dưới mục phát hành gsm-va2 là hồ sơ WebSocket lịch sử.

<a id="phát-hành-lên-g08vaduckdnsorg"></a>

### Phát hành lên gsm-va2.duckdns.org

Kiểm lại ngày 02/12/2026, `/openapi.json` public trả REST 1.15.0 và `/ready` báo `email_otp_ready=true`, `web_session_ready=true`. Chromium chạy riêng bản frontend đang phát hành với phản hồi đăng nhập mô phỏng đã mở `/operator/queue` cho `OPERATOR` và `/customer/call` cho `CUSTOMER`. Quyền của từng người dùng có trong phản hồi của phiên đăng nhập thật. Nghiệm thu email đến inbox và nghe nói, GPS trên thiết bị thật vẫn cần thực hiện.

Sau khi merge vào `main`, workflow **GSM-08 CI/CD** build web và API từ cùng SHA, diễn tập nâng database PR53 rồi xuất artifact `gsm08-release-<SHA>`. Có thể chạy lại bằng `workflow_dispatch`. Artifact chứa `frontend/dist`, image API, các file Compose và cấu hình Nginx. Web build với API cùng origin, `VITE_GSM_WEB_SESSION=1`, `VITE_VOICE_WS_ORIGIN` của host và key hiển thị VietMap từ GitHub Environment `pilot-staging`. Các giá trị này nằm trong build web. Đổi chúng cần build lại. SHA công khai có trong thẻ meta `gsm-release-sha`, cùng giá trị với `/ready.release.sha` của API. [Workflow](../../../.github/workflows/deploy.yml)

| Hạng mục | Giá trị trên host |
| --- | --- |
| Website và cuộc gọi | Mặc định origin là `https://gsm-va2.duckdns.org`, WebSocket là `wss://gsm-va2.duckdns.org/api/v1/voice-stream`. Nếu đổi tên miền, đặt cùng origin mới trong `GSM_RELEASE_ORIGIN`, `GSM_VOICE_WS_URL` và biến build web `VITE_VOICE_WS_ORIGIN` (chỉ scheme và host). |
| Bản phát hành và dữ liệu | Đặt `GSM_RELEASE_IMAGE=gsm08:<SHA>`, `COMPOSE_PROJECT_NAME` đúng tên dự án đang dùng database PR53, và `GSM_PILOT_ENV_FILE` bằng đường dẫn tuyệt đối đến file env riêng. Đối chiếu mount PostgreSQL, Redis và project cũ bằng `docker compose ls` và `docker inspect --format '{{json .Mounts}}' <container-postgres>`. Sao lưu database và giữ artifact trước khi nâng cấp. |
| Đăng nhập, bản đồ | Giữ `GSM_PG_PASSWORD`, `GSM_JWT_SECRET`, `OTP_HMAC_SECRET` đang dùng. Đặt `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_APP_PASSWORD` và `VIETMAP_API_KEY` trong kho secret của host. Nếu host còn dùng App Password hoặc key VietMap backend từng gửi qua chat, chủ tài khoản cần cấp lại. Phiên khách mặc định 7 ngày, phiên nhân viên 12 giờ. |
| Thoại | `GSM_RELEASE_VOICE_MODE=FULL` mặc định mở AI và thoại khách ↔ nhân viên. Chuẩn bị `DEEPSEEK_API_KEY` và danh tính Google có quyền STT/TTS, đặt `GOOGLE_CLOUD_PROJECT` cho dự án đó. Dùng workload identity sẵn có, hoặc đặt `GSM_GOOGLE_ADC_FILE` là đường dẫn tuyệt đối tới file ADC mà user của container đọc được và thêm `compose.google-adc.yml`. `HUMAN_ONLY` chỉ mở thoại giữa hai người và dùng được khi nhóm chưa cấp credential AI. `OFF` chỉ mở dịch vụ web. |
| Đặt xe và GPS | Cả ba chế độ đều cho nhập tay và lấy điểm đón từ trình duyệt qua HTTPS. Đặt `GSM_SERVICE_REGION=VIETNAM` trong file runtime do `GSM_PILOT_ENV_FILE` trỏ tới. API, migrate, seed và worker dùng chung file này. Đội xe và giá dùng catalog pilot. |

Giải nén artifact vào thư mục phát hành trên host. Với Nginx đi kèm, ví dụ Bash dưới đây đọc cấu hình riêng ở `/etc/gsm08/release.env`. Máy chủ HTTPS hiện tại chuyển tiếp về `127.0.0.1:8080` (đổi bằng `GSM_RELEASE_WEB_PORT` nếu cần). Tại điểm kết thúc TLS, ghi đè `X-Forwarded-Proto` theo scheme thật, truyền Host, dùng HTTP/1.1 và chuyển tiếp `Upgrade`/`Connection` cho WebSocket. Nginx đi kèm kết nối tới API qua loopback. API chỉ tin header chuyển tiếp từ loopback trong cấu hình này.

Khi host dùng Caddy, so upstream trong site block đang phục vụ với cấu hình đi kèm. Nếu cần đổi upstream, import [g08va.caddy](../../../scripts/docker/g08va.caddy) tại vị trí của chỉ thị `reverse_proxy` hiện có, dùng đường dẫn file mà Caddy đọc được. Caddy chạy trực tiếp trên VPS dùng mặc định `127.0.0.1:8080`. Nếu Caddy chạy ở container riêng, khai báo mạng ngoài `<COMPOSE_PROJECT_NAME>_web_edge` trong Compose của Caddy, gắn **service Caddy** vào mạng này bên cạnh mạng public hiện có và đặt `GSM08_WEB_UPSTREAM=gsm08-web:80` trong môi trường của service. Xác minh bằng `caddy validate` với Caddyfile đang dùng rồi reload khi chuyển bản. [Chuyển tiếp HTTPS và WebSocket trong Caddy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy)

Các lệnh dưới đây dùng bản env bàn giao trước khi tích hợp Voice. Lưu bản backend đã điền thông số tại `/etc/gsm08/release.env`, đặt `GSM_PILOT_ENV_FILE=/etc/gsm08/release.env` trong file đó và giữ `GSM_RELEASE_VOICE_MODE=OFF`. Compose đọc cùng file qua `--env-file` để nội suy mode. Khi đội Voice chuyển sang `FULL`, kiểm provider bằng lệnh `run --rm --no-deps api python -m scripts.gsm_auth.preflight --voice-providers` của cùng Compose trước khi đổi bản. Truyền mode đã chọn vào preflight cuối.
Nếu env runtime cũ còn đặt `GSM_RELEASE_SHA` hoặc `GSM_RELEASE_BUILT_AT`, bỏ hai giá trị ghi đè đó để API báo metadata được đóng trong image.

```bash
release=(docker compose --env-file /etc/gsm08/release.env -f compose.pilot.yml -f compose.production.yml -f compose.web.yml)
# Khi dùng ADC dạng file, thêm overlay trước các lệnh bên dưới.
# release+=(-f compose.google-adc.yml)
(
set -euo pipefail
docker load -i gsm08-image.tar.gz
"${release[@]}" config --services
"${release[@]}" pull --policy missing postgres redis web
"${release[@]}" up -d --wait postgres redis
"${release[@]}" run --rm --no-deps migrate
"${release[@]}" run --rm --no-deps migrate python -m src.gsm.db seed-pilot-catalog
catalog=$("${release[@]}" exec -T postgres psql -X -v ON_ERROR_STOP=1 -U gsm08 -d gsm08 -At -c "
  SELECT (SELECT count(*) FROM fleet_vehicles WHERE region_code='VIETNAM' AND vehicle_ref LIKE 'SIMV-VN-%'),
         (SELECT count(DISTINCT service_code) FROM fleet_vehicles WHERE region_code='VIETNAM' AND vehicle_ref LIKE 'SIMV-VN-%'),
         (SELECT count(DISTINCT s.id) FROM pricing_policies p JOIN service_types s ON s.id=p.service_type_id
          WHERE s.enabled AND p.is_active AND p.region_code='VIETNAM' AND p.basis='PROJECT_DEMO'
          AND p.effective_at<=now() AND (p.expires_at IS NULL OR p.expires_at>now()));")
if [[ "$catalog" != '3000|4|4' ]]; then
  printf 'Catalog Vietnam: expected 3000|4|4, got %s\n' "$catalog" >&2
  exit 1
fi
"${release[@]}" up -d --no-build --pull never --wait web
"${release[@]}" exec -T api python -m scripts.gsm_auth.preflight --pilot-origin https://gsm-va2.duckdns.org --voice-mode OFF
)
```

Ứng viên ngày 05/12 yêu cầu schema đến `018_booking_catalog_location`. Nếu volume ở mốc PR53 (`010`), lệnh migrate áp các migration `011`–`018` trước khi mở API mới. Nếu volume ở `015`, lệnh áp tiếp `016`–`018`. Seed bổ sung xe và tên tài xế còn thiếu, giữ xe đã phân, lịch sử và feed đã kích hoạt. Một process API giữ phòng thoại dùng chung. Volume `pilot_voice_usage` giữ sổ sử dụng. Worker chỉ khởi động nếu host dùng profile `legacy`. Khi host đã chạy worker này, cập nhật nó bằng cùng image và file runtime sau bước seed. [Dataset và quy tắc feed](../../../src/gsm/seed_data/fleet/README.md)

Nếu host đã phục vụ `frontend/dist` bằng reverse proxy riêng, phát hành thư mục này từ **cùng artifact** và chỉ chạy service `api` với Compose pilot/production. Proxy `/api/`, `/ready` và `/openapi.json` trước quy tắc trả `index.html` cho các route web. Cấu hình `FORWARDED_ALLOW_IPS` bằng địa chỉ proxy trực tiếp và giới hạn cổng API cho proxy đó. [Compose production](../../../compose.production.yml) · [Nginx cùng API](../../../compose.web.yml)

#### Transport thoại trên URL demo và quy trình phát hành Native

Production dùng Native LiveKit cho thoại AI. Relay khách ↔ tổng đài viên tiếp tục dùng WebSocket. Xem [hồ sơ production](../production-runtime.md) để chọn đúng origin, topology và cấu hình khi khôi phục. Các ví dụ hostname cũ bên trên thuộc lần phát hành trước.

Các lệnh Compose ở mục này vẫn là phát hành bản WebSocket. Bản có migration 019–021 và Native LiveKit cần cặp image API/worker/SFU riêng, volume attestation, usage ledger và ingress `/rtc`, nên phải theo [runbook phát hành Native](../../../infra/livekit-acceptance/PRODUCTION-RUNTIME.vi.md) và được phê duyệt riêng cho deploy, migration và rollback. Điểm cần nhớ khi phê duyệt:

- **Kích hoạt.** `APP_ENV=production`, `GSM_LIVEKIT_ENABLED=true`, `GSM_RELEASE_VOICE_MODE=FULL`, `GSM_NATIVE_RELEASE_ENVIRONMENT=production`, cùng SHA đủ 40 ký tự và cùng agent name ở API và worker. Cổng phát hành kiểm HTTP 200 **và** `ai_voice_available=true` **và** `capabilities.ai_voice_transport=LIVEKIT`. Trường `ai_voice_transport` vắng khi `ai_voice_available=true` nghĩa là WebSocket. Nếu `ai_voice_available=false` thì không có AI voice.
- **Readiness** chỉ điều khiển giao diện. Nó không chặn `join` hay `heartbeat`.
- **Drain.** Chặn `POST /api/v1/calls/*/livekit/join` ở ingress và kiểm lại, giữ các route khác, đợi hết owner đang hoạt động (lease 45 s cho phiên bị bỏ), và giữ API (reconciler), PostgreSQL, SFU chạy cho tới khi `python -m src.gsm.livekit_sessions metrics` báo hàng đợi dọn phòng trống. Dừng worker không phải drain.
- **Rollback** sau drain: khôi phục digest image và `frontend/dist` WebSocket trước đó, tắt `GSM_LIVEKIT_ENABLED`, giữ bảng 019–021. Nếu đã dùng HAProxy SNI, dừng HAProxy, trả TCP 443 về Caddy, gỡ firewall UDP 3478/7882, rồi smoke `/ready`, WSS `voice-stream` và relay người. Chi tiết ở [runbook GCP](../../../infra/terraform-gcp/RUNBOOK.vi.md).

#### Kiểm bản đang phục vụ và quay lui

Đối chiếu cả hai giá trị sau với SHA đầy đủ trong tên artifact. Tải `/login` qua tên miền HTTPS để kiểm bản qua ingress. Nếu web và API lệch SHA, kiểm image của service `api`, đường dẫn bind `frontend/dist` và cache HTML của proxy.

```bash
curl -fsS https://gsm-va2.duckdns.org/ready | jq -r '.release.sha'
curl -fsS https://gsm-va2.duckdns.org/login | grep 'name="gsm-release-sha"'
```

Trong smoke test, đăng nhập bằng tài khoản QA rồi lấy báo giá cho **Ga Đà Nẵng → Sân bay Đà Nẵng**, dừng ở màn chọn xe. Ghi kết quả tuyến, hạng và giá mà API trả. Nếu host đang dùng feed đã kích hoạt, đối chiếu với xe sẵn có của feed. Kiểm đọc một chuyến đã có trước lần nâng cấp.

Nếu cần quay lui, dùng lại **cặp image và `frontend/dist` của cùng artifact trước**, cùng tên Compose project, cấu hình runtime phù hợp với bản cũ và volume hiện hữu. Chạy `up -d --no-build --pull never --wait web` từ thư mục artifact trước, hoặc phục hồi upstream cũ nếu proxy tách riêng. Xác minh `/ready` và `/login` lại. Schema `015` đã diễn tập theo hướng nâng cấp. Giữ các bảng và hàng mới khi quay lại artifact tương thích schema, rồi kiểm lại booking sau khi đổi bản.

### Đăng nhập OTP thành công nhưng vào màn khách

Sau khi đăng nhập trên đúng tên miền, đối chiếu `data.user.role` và `data.user.user_id` trong phản hồi `POST /api/v1/auth/otp/verify`. Một phiên đang đăng nhập cũng có thể đối chiếu `data.role` và `data.user_id` trong phản hồi `GET /api/v1/auth/me` do web gọi. Chỉ cần đọc hai trường này. Phản hồi xác minh OTP còn chứa access token.

Tài khoản OTP mới có vai trò `CUSTOMER`. `SMTP_USER` chỉ định hộp thư gửi mã. Quyền nhân viên được lưu trong PostgreSQL của từng môi trường. Với Compose ở phần trên, mở `psql` trên VPS bằng `"${release[@]}" exec postgres psql -X -U gsm08 -d gsm08`. Truy vấn sau đối chiếu ID và vai trò của tài khoản đã đăng nhập qua email.

```sql
\prompt 'Email OTP của nhân viên: ' operator_mailbox
SELECT id AS user_id, role, status, email_otp_verified_at IS NOT NULL AS otp_verified
FROM users WHERE email_otp_address = lower(btrim(:'operator_mailbox'));
\q
```

Sau khi xác nhận đây là tài khoản nhân viên, đối chiếu ID với phiên đăng nhập. Nếu vai trò là `CUSTOMER`, trạng thái là `ACTIVE` và `otp_verified` là `true`, dùng lệnh `grant-operator` trong Bash trên host để cấp quyền.

```bash
read -r -p 'Nhập user_id vừa đối chiếu: ' operator_id
"${release[@]}" exec -T api python -m src.gsm.db grant-operator "$operator_id"
```

Lệnh thu hồi các phiên web cũ khi đổi quyền. Đăng nhập OTP lại rồi mở `/operator/queue`. Nếu `/auth/me` đã trả `OPERATOR` mà web vẫn chuyển sang `/customer/call`, kiểm bản frontend đang phục vụ và chuyển hướng sau đăng nhập. [Luồng chọn trang theo vai trò](../../../frontend/src/modules/auth/model/roles.ts)

### Nghiệm thu sau redeploy

- Dùng preflight dưới đây cho profile WebSocket của đợt redeploy cũ. Với Native production, làm theo [smoke hiện hành](../../../infra/terraform-gcp/RUNBOOK.vi.md#readiness-và-smoke). Preflight kiểm `/ready`, phiên bản API, VietMap, quyền lấy điểm đón, chính sách cookie và trạng thái SMS. Khi bật thoại, preflight kiểm origin WSS và bắt tay WebSocket qua tên miền thật, đợi HTTP `101` cùng phản hồi handshake hợp lệ rồi đóng kết nối trước khi mở phiên âm thanh. Với `FULL`, hai trường `human_audio_available` và `ai_voice_available` phải cùng là `true`. Chạy `python -m scripts.gsm_auth.preflight --smtp-auth` trong container API để kiểm TLS/AUTH của SMTP.
- Khách và tổng đài viên đăng nhập trên hai thiết bị, nhận ca, chấp nhận lời mời, nghe nói cả hai chiều rồi kết thúc. Khách bật GPS và gửi vị trí, nhân viên đối chiếu điểm nhận được và đo độ trễ. Nhân viên đặt thử theo lời khách rồi kiểm tra chi tiết chuyến trong lịch sử của khách. Với `FULL`, gọi thêm Bé Xanh để kiểm STT, phản hồi AI và âm thanh TTS qua tài khoản thật.
- Sau khi Quốc duyệt hộp thư, yêu cầu đúng một OTP từ `/login`. Ghi riêng SMTP chấp nhận thư, inbox nhận được, đăng nhập HTTPS và F5/đăng xuất. Người nhận tự nhập OTP trong browser. Không dùng `SMTP_USER` làm địa chỉ nhận mặc định và không chuyển mã qua chat. Chỉ ghi thời điểm, status và trace ID đã che khi cần.
- Khi Quốc duyệt bật SMS, cần bật Firebase Phone provider, project/key cùng cấu hình FE, domain pilot trong Firebase Authorized domains, reCAPTCHA và quota dương. Xác nhận backend đổi capability và dùng tài khoản test do chủ dự án chỉ định trước ca SMS thật. Emulator chỉ dùng loopback với project `demo-*` trong dev/test.
- Xác minh cấu hình Redis được tách theo môi trường và giữ cùng nguồn secret cho mọi worker. Khi phục hồi từ bản sao có thể chứa challenge đã dùng, cho hết TTL hoặc xóa namespace OTP cũ trước khi nhận lại traffic xác minh.
