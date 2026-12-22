# GSM-08 · Luồng backend cho FE và trợ lý

> **Quyết định MVP · 18/11/2026.** Booking mới đã ghi thành công trả mã và CONFIRMED ngay. [Luồng được Quốc duyệt](../MVP_FLOW.md).

Production dùng REST 1.16.0 và PostgreSQL đã áp dụng migrations 001–021. Dùng [OpenAPI](../../contracts/reference/openapi.json) và [hợp đồng REST](../../contracts/apicontract.md) cho thao tác hiện hành. Workbook 1.4 là tài liệu review lịch sử. Sau khi khởi động FastAPI, kiểm `/ready` rồi mở [Swagger development](http://127.0.0.1:8000/docs).

<a id="cau-hinh-nhom"></a>
## Cấu hình dùng chung của nhóm

| File | Ai dùng và cách nạp |
|---|---|
| [Mẫu backend](../../../.env.example) → `.env` tại gốc | API, migration và seed dùng Pydantic Settings, đọc theo thư mục làm việc. Chạy từ gốc repo. Biến môi trường của tiến trình ưu tiên hơn file, sau đó đến default trong src/config.py. Khởi động lại tiến trình sau khi sửa cấu hình. |
| [Biến web tham khảo](../../../frontend/.env.example) | Đặt các biến công khai VITE_* trong cùng .env ở gốc. Lệnh Node bên dưới nạp chúng cho Vite. |
| [Ghi chú Google cũ](../google-nonvoice/GOOGLE_ENV.example) | Đường dẫn lịch sử nay chỉ trỏ đến hai mẫu chính. |
| [Compose pilot](../../../compose.pilot.yml) | Từ gốc, Compose nội suy từ shell và .env (hoặc file chọn qua --env-file). GSM_PILOT_ENV_FILE chọn env_file đưa vào container. environment trong YAML ghi đè APP_ENV, DATABASE_URL, GSM_ENABLE_MOCK, GSM_MANUAL_INPUT_POLICY và GSM_MAP_PROVIDER. GSM_PG_PASSWORD cần có ở bước nội suy. Compose template thông thường dùng .env ở gốc. |

**Thiết lập lần đầu trên PowerShell** tại gốc repo. Lệnh sau tạo cấu hình khi chưa có.

```powershell
if (!(Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
```

Nhóm lấy giá trị dùng chung của cùng môi trường từ kho bí mật hoặc kênh riêng có kiểm soát quyền. Mỗi người dùng token logging được cấp và URL DB phù hợp máy mình. Thay đổi tên biến/default thì cập nhật hai mẫu liên quan trong cùng commit. Các biến VITE_* được đóng gói vào trình duyệt. Giới hạn browser key theo origin/Maps JavaScript API và server key theo API/quyền server. LLM, JWT, DSN, token voice và mật khẩu DB chỉ dùng phía server.

### Env dùng chung khi bàn giao

Dùng một file riêng `.env` tại gốc repo. Trong thư mục `frontend/`, chạy `npm ci` rồi `node --env-file=../.env ./node_modules/vite/bin/vite.js --mode development` để dùng cấu hình chung. Khi tự build, chạy `npm run typecheck` và `node --env-file=../.env ./node_modules/vite/bin/vite.js build`. Vite chỉ công bố các biến có tiền tố `VITE_`. Đặt `VITE_API_BASE_URL=http://localhost:8080` khi chạy Vite local và để trống khi build web cùng origin.

Trên host, đặt `COMPOSE_PROJECT_NAME`, `GSM_RELEASE_IMAGE`, mật khẩu PostgreSQL, khóa JWT/OTP, SMTP và khóa VietMap server theo môi trường triển khai. Dùng cùng file với `--env-file` và đặt `GSM_PILOT_ENV_FILE` tới đường dẫn tuyệt đối của nó. Khi tự build web, đặt `VITE_GSM_RELEASE_SHA` theo SHA của API. Workflow GitHub lấy SHA từ commit và khóa hiển thị VietMap từ environment `pilot-staging`.

Profile bàn giao nhập tay dùng `NONVOICE_PILOT`, catalog `VIETNAM` và `GSM_RELEASE_VOICE_MODE=OFF`. Production hiện bật Native LiveKit cho AI và WebSocket cho relay tổng đài viên. PostgreSQL và Redis chạy bên trong mạng Compose. Tại host đã có người dùng, đối chiếu tên project, mật khẩu database và các khóa đang dùng trước khi khởi động. Khi tích hợp Voice, đội phụ trách chọn chế độ, cấu hình provider và nghiệm thu theo [runbook phát hành](../otp-auth/RUNBOOK.md#nghiệm-thu-sau-redeploy).

### Chọn luồng cần chạy

- **Nhập tay với VietMap** cần DB đã migrate/seed, JWT, `NONVOICE_PILOT`, `GSM_MAP_PROVIDER=VIETMAP`, `VIETMAP_API_KEY` cho backend và `VITE_VIETMAP_TILEMAP_KEY` cho bản đồ C3/C4.
- **OTP email** là mặc định, xem [cấu hình Redis, SMTP và nghiệm thu](../otp-auth/RUNBOOK.md). **OTP SMS dev** dùng EMULATOR, project demo và cổng loopback. **SMS production** cần cờ `GSM_PRODUCTION_SMS_ENABLED=true`, FIREBASE, project thật đồng bộ BE/FE, web key phía BE, các trường VITE_FIREBASE_* cho reCAPTCHA, domain được phép và quota SMS được chủ project duyệt.
- **Thoại AI Native LiveKit.** Frontend đọc `/ready` rồi dùng hợp đồng join, heartbeat, ngắt và ACK. Audio qua WebRTC. Khi reconnect, đọc snapshot và xin owner mới với revision, epoch và phiên trước đó. [Hợp đồng Voice](../../contracts/voicecontract.md#transport-native-livekit-livekit-session-01).
- **Thoại với tổng đài viên.** Sau khi nhân viên nhận ca và khách chấp nhận lời mời, lấy stream ticket và mở WebSocket `/api/v1/voice-stream`. Đường relay này không dùng STT hoặc TTS. [QA relay](../HUMAN_RELAY_QA.md).
- **VoiceHost tương thích.** AI qua WebSocket vẫn có thể dùng trong local/QA. Nếu profile chọn Google STT/TTS, cấp ADC và DeepSeek theo [hướng dẫn phát triển](../RUN_LOCAL.md#bật-voice). ChunkFormer và VieNeu đang chạy trên production xử lý cục bộ hai bước STT/TTS.
- **Test** dùng DB QA riêng qua biến tiến trình GSM_TEST_DATABASE_URL. GSM_REQUIRE_POSTGRES_TESTS=1 để lỗi ngay nếu thiếu. Harness Chromium đọc GSM_INTEGRATION_DB_ADMIN, GSM_INTEGRATION_MODE và GSM_INTEGRATION_UI từ process, hướng dẫn ở [harness](../../../scripts/gsm_integration/README.md). Playwright demo có thể nhận GSM_DEMO_PORT. Các biến QA và GSM_SMOKE_* dành cho lệnh test tương ứng. Đừng trỏ DB QA vào dữ liệu làm việc. CI nhận env/secrets từ runner.
- Pydantic đọc trường của Settings. Với tracing/tooling đọc môi trường hệ điều hành, cấp biến vào tiến trình chạy công cụ theo hướng dẫn của nó. AI logging tiếp tục dùng hooks của repo.

### Kiểm kê từng trường

Bảng dưới đây giữ lần kiểm kê 20/11/2026. Dùng [.env.example](../../../.env.example), [mẫu Vite](../../../frontend/.env.example) và [runbook phát hành](../otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg) để lấy tên trường và giá trị hiện hành. Cột cuối ghi nhận có giá trị hay mẫu giữ chỗ tại thời điểm đó.


#### Backend, Compose và công cụ

| Trường | Chức năng | Dùng khi | Mẫu của nhóm | Máy Quốc |
|---|---|---|---|---|
| `APP_NAME` | Tên ứng dụng | FastAPI, tùy chọn | `AI20K Agent` | Có giá trị |
| `APP_ENV` | Môi trường development, test hoặc production | API và giới hạn auth | `development` | Có giá trị |
| `APP_PORT` | Cổng ứng dụng trong Settings | Lệnh Uvicorn ưu tiên --port | `8000` | Có giá trị |
| `APP_HOST` | Địa chỉ bind trong Settings | Lệnh Uvicorn ưu tiên --host | `0.0.0.0` | Có giá trị |
| `LOG_LEVEL` | Mức log | Ứng dụng | `INFO` | Có giá trị |
| `CORS_ORIGINS` | Danh sách origin FE, phân cách bằng dấu phẩy | Truy cập REST từ browser | `http://127.0.0.1:5173,http://localhost:5173` | Có giá trị |
| `DATABASE_URL` | DSN PostgreSQL có quyền kết nối | REST, migration và seed | `postgresql://localhost:5432/gsm08` | Có giá trị |
| `GSM_JWT_SECRET` | Khóa ký JWT, ít nhất 32 byte | Auth và booking | Trống | Có giá trị |
| `GSM_ENABLE_MOCK` | Cờ cấu hình mock của backend | Dev, pilot giữ false | `false` | Có giá trị |
| `GSM_SEED_CUSTOMER_EMAIL` | Email khách thử | Chỉ khi seed dev | Trống | Có giá trị |
| `GSM_SEED_CUSTOMER_PASSWORD` | Mật khẩu khách thử, 8–128 ký tự | Chỉ khi seed dev | Trống | Có giá trị |
| `GSM_SEED_OPERATOR_EMAIL` | Email nhân viên thử | Chỉ khi seed dev | Trống | Có giá trị |
| `GSM_SEED_OPERATOR_PASSWORD` | Mật khẩu nhân viên thử, 8–128 ký tự | Chỉ khi seed dev | Trống | Có giá trị |
| `GSM_MANUAL_INPUT_POLICY` | Quyền nhập tay hoặc fallback theo phiên | Pilot NONVOICE_PILOT, mặc định code VOICE_FIRST | `NONVOICE_PILOT` | Có giá trị |
| `GSM_MAP_PROVIDER` | Nhà cung cấp tìm địa chỉ và tính tuyến | VietMap hoặc legacy Nominatim/OSRM | `VIETMAP` | Có giá trị |
| `VIETMAP_API_KEY` | Key riêng cho Autocomplete, Place, Reverse và Route v4 | VietMap live | Trống | Có giá trị |
| `GSM_SERVICE_REGION` | Phạm vi tra bản đồ. Chế độ toàn quốc dùng catalog giá mô phỏng Hà Nội | Bản đồ và báo giá | `VIETNAM` | Có giá trị |
| `GSM_SERVICE_BOUNDS` | Khung phục vụ [tây, nam, đông, bắc] | Tìm/chốt địa chỉ | `[102,8,118,24]` | Có giá trị |
| `GSM_LOCATION_MAX_AGE_S` | Tuổi tối đa của tọa độ GPS, giây | Dùng vị trí hiện tại | `120` | Có giá trị |
| `GSM_LOCATION_MAX_ACCURACY_M` | Sai số GPS cho phép, mét | Dùng vị trí hiện tại | `200` | Có giá trị |
| `GSM_LOCATION_FUTURE_SKEW_S` | Dung sai thời điểm GPS đi trước, giây | Dùng vị trí hiện tại | `30` | Có giá trị |
| `GSM_PROVIDER_TIMEOUT_S` | Timeout gọi provider, giây | Tìm kiếm, định tuyến | `5` | Có giá trị |
| `GSM_GEOCODER_URL` | URL geocoder thay thế | Chỉ NOMINATIM_OSRM | Trống | Trống |
| `GSM_ROUTER_URL` | URL router thay thế | Chỉ NOMINATIM_OSRM | Trống | Trống |
| `GSM_GEOCODER_COUNTRY_CODES` | Giới hạn quốc gia tìm kiếm | Geocoder thay thế | `vn` | Có giá trị |
| `GSM_GEOCODER_TOKEN` | Token geocoder nếu endpoint yêu cầu | Geocoder thay thế | Trống | Trống |
| `GSM_ROUTER_TOKEN` | Token router nếu endpoint yêu cầu | Router thay thế | Trống | Trống |
| `GSM_PHONE_AUTH_MODE` | DISABLED, EMULATOR hoặc FIREBASE | OTP | `DISABLED` | Có giá trị |
| `GSM_FIREBASE_PROJECT_ID` | Project demo-* cho emulator hoặc ID project Firebase thật | OTP | Trống | Có giá trị |
| `GSM_FIREBASE_WEB_API_KEY` | Key cho Identity Toolkit ở backend | SMS thật | Trống | Trống |
| `GSM_AUTH_EMULATOR_PORT` | Cổng Firebase Auth Emulator trên loopback | OTP dev | `9099` | Có giá trị |
| `GSM_SMS_DAILY_LIMIT` | Trần gửi SMS qua backend trong 24 giờ, 0 khóa gửi thật | SMS thật, chọn 1–10 khi được duyệt | `0` | Có giá trị |
| `GSM_VOICE_WS_URL` | URL đầy đủ của host cấp trong stream ticket | Voice thật | Trống | Trống |
| `GSM_VOICE_SERVICE_SECRET` | Secret dùng chung giữa host thoại và API nội bộ | Voice thật | Trống | Trống |
| `GSM_VOICE_SERVICE_IPS` | Danh sách IP host thoại tin cậy | Voice thật | `127.0.0.1,::1` | Có giá trị |
| `OPENAI_API_KEY` | Key cho ChatOpenAI | Khi chạy agent dùng OpenAI | Trống | Mẫu giữ chỗ |
| `MODEL_CLASSIFY` | Model phân loại | Agent | `gpt-4o-mini` | Có giá trị |
| `MODEL_GENERATE` | Model sinh phản hồi | Agent | `gpt-4o` | Có giá trị |
| `MODEL_JUDGE` | Model đánh giá, phải khác model sinh | Eval agent | `gpt-4o-mini` | Có giá trị |
| `MODEL_NAME` | Tên model legacy trong Settings | Tương thích cấu hình | `gpt-4o` | Có giá trị |
| `LLM_TEMPERATURE` | Temperature cho generate | Agent | `0.7` | Có giá trị |
| `AGENT_MAX_ITERATIONS` | Giới hạn bước lập luận | Agent | `8` | Có giá trị |
| `CHROMA_PERSIST_DIR` | Thư mục lưu vector | RAG | `./data/chroma` | Có giá trị |
| `LANGCHAIN_API_KEY` | Key LangSmith | Chỉ khi dùng tracing | Trống | Mẫu giữ chỗ |
| `LANGCHAIN_PROJECT` | Tên project trace | LangSmith | `ai20k-agent` | Có giá trị |
| `LANGCHAIN_TRACING_V2` | Cờ bật trace | LangSmith | `false` | Có giá trị |
| `AI_LOG_SERVER` | Endpoint logging của chương trình | Hook/script logging | `https://ai-logs.note.transformerlabs.ai/api/ingest` | Có giá trị |
| `AI_LOG_API_KEY` | Key logging theo tài khoản được cấp | Hook/script logging | Trống | Có giá trị |
| `AI_LOG_DIR` | Thư mục log cục bộ | Hook/script logging | `.ai-log` | Có giá trị |
| `GSM_PG_PASSWORD` | Mật khẩu PostgreSQL do Compose pilot khởi tạo | Chỉ Compose pilot | Trống | Trống |
| `GSM_PILOT_API_PORT` | Cổng API publish trên máy host | Compose pilot | `8000` | Có giá trị |
| `GSM_PILOT_ENV_FILE` | File env được truyền vào container backend | Compose pilot | `.env` | Có giá trị |

#### Trình duyệt

| Trường | Chức năng | Dùng khi | Mẫu của nhóm | Máy Quốc |
|---|---|---|---|---|
| `VITE_API_BASE_URL` | Base URL cho HTTP client | Dev mặc định localhost:8000 nếu bỏ khai báo, production mặc định cùng origin | `http://localhost:8000` | Chưa khai báo · dùng mặc định |
| `VITE_VIETMAP_TILEMAP_KEY` | Key public giới hạn origin cho tile/style VietMap trên VietMap GL JS | Bản đồ VietMap live | Trống | Có giá trị |
| `VITE_GOOGLE_MAP_ID` | Map ID dự phòng, FE hiện chưa đọc | Tùy chọn cho cloud styling sau này | Trống | Trống |
| `VITE_FIREBASE_WEB_API_KEY` | Public web key khởi tạo Firebase web app | reCAPTCHA cho SMS thật | Trống | Trống |
| `VITE_FIREBASE_AUTH_DOMAIN` | Auth domain của Firebase web app | reCAPTCHA cho SMS thật | Trống | Trống |
| `VITE_FIREBASE_PROJECT_ID` | Project ID của Firebase web app, cùng project với BE | reCAPTCHA cho SMS thật | Trống | Trống |
| `VITE_VOICE_WS_ORIGIN` | Origin được phép của URL ticket WSS, gồm scheme/host/port | Voice thật | Trống | Trống |
| `VITE_QA_CONTROLS` | Hiện công cụ QA khi bằng 1 trong mode demo | Chỉ dev:demo | `0` | Có giá trị |
| `VITE_QA_SCENARIO` | booking_processing để mô phỏng POST chậm | Chỉ dev:demo | Trống | Trống |

File cục bộ cũ còn khai báo GSM_APP_ENV, LLM_PROVIDER, OPENAI_MAX_TOKENS và OPENAI_TEMPERATURE. Settings/router hiện tại không đọc bốn tên này. Dùng APP_ENV và LLM_TEMPERATURE cho hai tùy chọn tương ứng. Các giá trị cũ được giữ nguyên trên máy.

## Hành trình của khách

1. Mở `/login` và xác minh OTP email. CUSTOMER vào trang trợ lý, OPERATOR vào hàng chờ. Tài khoản mới mặc định là CUSTOMER. SMS production đóng. SMS Emulator dùng cho development/test. Web giữ JWT tối đa 15 phút trong bộ nhớ và tự làm mới qua cookie phiên còn hạn. [Runbook OTP](../otp-auth/RUNBOOK.md)
2. Mở call. Khách có thể nói hoặc nhập khi snapshot cho phép. Khi lời nói thiếu thông tin, agent hỏi lại. Nếu vẫn chưa rõ, adapter tin cậy có thể mở nhập tay qua `voice.allow_manual_input` hoặc tạo handoff. Khách có thể yêu cầu gặp nhân viên ở mọi bước.
3. Khi đặt cho mình, khách có thể dùng vị trí hiện tại để tự điền điểm đón. FE gửi tọa độ, độ chính xác và thời gian đo. BE kiểm phạm vi và tra VietMap Reverse. Khi đổi sang OTHER, hệ thống xóa điểm lấy từ người đặt. Khách cũng có thể tìm bằng VietMap Autocomplete, chọn kết quả qua Place và chốt cả hai điểm.
4. BE lấy quãng đường theo đường đi và thời gian hành trình riêng cho CAR/DRIVE (`vietmap/car`) và MOTORBIKE/TWO_WHEELER (`vietmap/motorcycle`). Kiểm pin và khả năng phục vụ theo loại, áp pricing_policy đúng phiên bản. FE đọc từng option để hiện tuyến, giá và ETA đón. VietMap GL JS vẽ bản đồ và tuyến GeoJSON trên FE. Đổi tab dùng quote hiện tại; đổi địa chỉ cần báo giá mới.
5. Hỏi giá dừng ngay ở quote. Muốn đặt, chọn option → tạo confirmation → trình bày đúng summary → ghi receipt SCREEN hoặc AUDIO → khách đồng ý → dùng confirmation_request_id làm booking key. Backend kiểm lại xe và pin, ghi chuyến và trả mã cùng CONFIRMED ngay trong phản hồi thành công. Khi mất phản hồi, đối soát operation và booking theo key cũ.
6. Tra cứu lịch sử hoặc `booking_code` của chính khách. Đặt lại sao chép địa chỉ để chốt và báo giá mới.

### Hồ sơ và chuyến đã đặt

Các đường dẫn sau có tiền tố `/api/v1`. Dùng token của phiên hiện tại khi đọc booking và hồ sơ.

| Thao tác | Dữ liệu hoặc kết quả |
|---|---|
| `GET /auth/profile` và `PATCH /auth/profile` | Đọc email đã liên kết, tên và avatar. Khách có số chuyến đang ở trạng thái `CONFIRMED`. PATCH cập nhật tên hoặc avatar. |
| `GET /bookings/{booking_id}/map-route` | Tuyến hành khách từ điểm đón đến điểm đến theo loại xe của chuyến. |
| `GET /bookings/{booking_id}/pickup-approach` | Vị trí của xe đã phân và tuyến VietMap từ xe tới điểm đón. Trạng thái riêng cho biết có đường, xe trùng điểm đón, thiếu vị trí, thiếu đường hoặc chuyến đã ngừng hoạt động. |
| `POST /bookings/{booking_id}/cancel` | Chủ chuyến xác nhận hủy trong 180 giây. Server quyết định theo hạn đã lưu và giữ chuyến trong lịch sử. |

Các mã chuyến mới dùng tiền tố `GSM-`. Tra cứu chuyến đã lưu tiếp tục chấp nhận mã cũ `GSM-DEMO-`. [Hợp đồng](../../contracts/apicontract.md) · [Schema](../../database/DATABASE.md)

### Ca hỗ trợ có tổng đài viên

Khách được rút khi ca còn WAITING. Khi nhân viên nhận ca, họ xem ngữ cảnh và có thể trả về trợ lý hoặc kết thúc. Nhân viên gửi lời mời thoại riêng. Khi khách chấp nhận, hai bên mới có thể lấy vé và chủ động bật mic ở chế độ có relay.

Khách có thể gửi GPS một lần hoặc chia sẻ trực tiếp. Nhân viên thấy ghim riêng, có thể tra ứng viên điểm đón từ vị trí mới nhất khi đặt cho chính khách và chủ động chọn địa chỉ. Ghim không tự đổi điểm đón. Nhân viên cũng có thể nhập tay hai điểm và chọn đặt hộ. Sau khi khách xác nhận bằng lời hai địa chỉ, nhân viên xác nhận tuyến và lấy giá. Nhân viên đọc lại phương án xe và tổng giá, ghi nhận đồng ý lần hai, rồi gửi lệnh đặt. Chuyến được lưu vào tài khoản khách và hiện trong lịch sử. [Hợp đồng REST](../../contracts/apicontract.md) · [Bàn giao hỗ trợ](../FE_HANDOFF.md#phạm-vi-ứng-viên-rest-1150) · [Kiểm thử hai vai](../HUMAN_RELAY_QA.md)

### Ví dụ cước để FE đối chiếu

Khi chỉ mở ô tô, FE vẫn nhận đủ hai nhóm trong `availability` nếu còn phương án bán được. Xe máy có `NO_VEHICLE` và không có option. Nếu ô tô cũng hết, quote trả `409 NO_VEHICLE`; lỗi Routes thật vẫn trả mã `PROVIDER_*` cho FE hiển thị lỗi dịch vụ.

Với **5.000 m** cho mỗi loại trong ví dụ tính độc lập, policy seed ô tô cho **54.500 đồng** (12.000 + 5 × 8.500). Policy xe máy cho **30.000 đồng** (10.000 gồm 1 km đầu + 4 × 5.000). Trên đường thật hai loại có thể có số mét khác nhau. Tiền nguyên VND, giá ghi `PROJECT_DEMO`; xem `src/gsm/providers.py` và policy seed trong `src/gsm/db.py`. Lưu snapshot giá của phương án đã chọn để tra cứu lịch sử.

## Đăng nhập OTP

Email và SMS dùng cùng hai endpoint. Với email gửi `{"channel":"email","email":"<địa chỉ đã xác minh>"}` vào endpoint yêu cầu mã. Web gửi `X-GSM-Web-Session: 1` ở bước xác minh để nhận cookie HttpOnly. Hạn mặc định của phiên web là 7 ngày cho khách, 12 giờ cho tổng đài viên. Các ví dụ gọi tay bên dưới dành cho SMS Emulator. [Schema và lỗi hiện hành](../../contracts/apicontract.md) · [Runbook email](../otp-auth/RUNBOOK.md)

| Bước | Lệnh và kết quả |
|---|---|
| Gửi mã | POST `/api/v1/auth/otp/request` với `{"phone_number":"0900000000"}` cho emulator. Live cần thêm `recaptcha_token` từ Firebase Web RecaptchaVerifier. Nhận `data.challenge_id`, `expires_at`, `resend_after_s`. |
| Xác minh | POST `/api/v1/auth/otp/verify` với `{"challenge_id":"<UUID từ bước trên>","code":"<6 chữ số>"}`. Mã có thể bắt đầu bằng số 0. Nhận `data.access_token`, `expires_in`, `user`. |
| Mở phiên | Dùng Bearer cho `GET /api/v1/auth/me`. Web giữ JWT trong bộ nhớ, dùng `POST /auth/session` để lấy JWT mới từ cookie còn hạn và `DELETE /auth/session` khi đăng xuất. |
| Gửi lại và lỗi | Chờ 60 giây trước lần gửi mới. Challenge hết hạn sau 5 phút, tối đa 5 lần thử, chỉ dùng một lần. Lấy challenge mới sau khi hết hạn hoặc bị thay thế. Gửi lại sau timeout phải tôn trọng cooldown. |
| Khách / nhân viên | Vai trò lấy từ DB. Để cấp quyền cho nhân viên, quản trị viên xác minh đúng danh tính nhân viên rồi chạy `python -m src.gsm.db grant-operator <user_id>` tại terminal quản trị DB. Nhân viên đọc lại `/auth/me`. Email/mật khẩu seed phục vụ FE cũ ở development/test. |

Firebase chịu trách nhiệm phát và xác minh mã. Backend tự gọi provider qua kênh cố định, đối chiếu project/subject và số đã yêu cầu rồi phát JWT của GSM. Migration 004 giữ user_id và booking hiện có. Định danh OTP là cặp issuer/subject; tài khoản qua OTP mới độc lập với seed cũ. DB lưu HMAC của số và nguồn yêu cầu cho giới hạn gửi, không lưu mã OTP. Challenge đã dùng mất vé xác minh; bản ghi quá 24 giờ được dọn ở lần yêu cầu mã tiếp theo. Giữ `GSM_JWT_SECRET` ổn định và riêng cho từng môi trường.

### Chạy miễn phí ở máy phát triển

Cần Node, Firebase CLI, Python và PostgreSQL. Từ root repo, khởi động Firebase Authentication Emulator riêng trên loopback. Dùng project demo và lưu dữ liệu emulator bên ngoài Git để giữ Firebase UID giữa các phiên.

```powershell
$authData = Join-Path $env:LOCALAPPDATA 'GSM08/P-081/FirebaseAuth'
npx --yes firebase-tools@15.36.0 emulators:start --only auth --project demo-gsm08 --config scripts/gsm_auth/firebase.json --import "$authData" --export-on-exit "$authData"
```

Ở lượt đầu thiếu thư mục export, có thể bỏ đối số `--import`. Emulator hiện mã ngay trong terminal của nó. Khi emulator đang chạy ẩn, trên máy phát triển có thể đọc mã của **số test vừa yêu cầu** từ nguồn loopback sau trong terminal riêng:

```powershell
$testNumber = Read-Host 'Số test ở dạng +84'
$codes = (Invoke-RestMethod 'http://127.0.0.1:9099/emulator/v1/projects/demo-gsm08/verificationCodes').verificationCodes
($codes | Where-Object phoneNumber -eq $testNumber | Select-Object -Last 1).code
```

Trong `.env` private ở root, dùng `GSM_PHONE_AUTH_MODE=EMULATOR`, `GSM_FIREBASE_PROJECT_ID=demo-gsm08`, `GSM_AUTH_EMULATOR_PORT=9099`, `GSM_SMS_DAILY_LIMIT=0`, `GSM_MANUAL_INPUT_POLICY=NONVOICE_PILOT`, và DATABASE_URL của PostgreSQL development. Sau đó chạy:

```powershell
python -m src.gsm.db migrate
python -m src.gsm.db seed
python -m uvicorn src.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Migration 005 đưa đội xe vào PostgreSQL. Profile `VIETNAM` dùng danh mục 3.000 xe tại 71 điểm tập kết. Profile `HANOI` có bộ riêng 48 xe. Báo giá chỉ kiểm khả dụng. Khi khách đồng ý đặt, backend khóa xe đủ điều kiện, ghi phân bổ và lưu vị trí xe theo migration 018. [Nguồn đội xe](../../../src/gsm/seed_data/fleet/README.md)

Dừng các tiến trình viết booking 1.3.0 trước khi migrate. Khi còn booking cũ `PENDING_DISPATCH`, chạy riêng `python -m src.gsm.dispatch --once` để xử lý tối đa một bản ghi cũ, hoặc chạy worker dài hạn với cùng DB. Compose bật worker bằng profile `legacy`. Giữ mã, cước và receipt cũ. Booking mới xác nhận khi worker dừng.

`GET /ready` kiểm DB/schema và cho biết mode OTP. Trong Swagger, dùng hai operation OTP và dán JWT GSM vào BearerAuth. Khi phát triển FE, đọc challenge và nhập mã trong cùng phiên trình duyệt. Emulator chỉ phục vụ test; production từ chối chế độ này.

### Khi cần SMS tới điện thoại thật

Chủ project cần bật Phone sign-in, cho phép khu vực Việt Nam, cấu hình domain cho web và reCAPTCHA. Chọn `GSM_PHONE_AUTH_MODE=FIREBASE`, project ID, Firebase Web API key riêng cho Identity Toolkit và giới hạn gửi được chủ project chấp thuận. Mặc định backend đặt mức **0**; giá trị 1–10 là trần request gửi qua backend này trong 24 giờ trượt. Các client hoặc dịch vụ khác dùng cùng project có thể tiêu quota riêng. Theo bảng giá Google Identity Platform, 10 SMS đầu mỗi ngày được miễn phí, Firebase công bố SMS xác minh cần Blaze. Lượt nghiệm thu local không gửi SMS và không chứng minh nhà mạng đã giao tin. [Bảng giá](https://cloud.google.com/identity-platform/pricing) · [Giới hạn](https://firebase.google.com/docs/auth/limits) · [Firebase Web](https://firebase.google.com/docs/auth/web/phone-auth).

## Bàn giao agent, voice và giao diện AI

Sang lấy customer_id, call_id và audio_epoch từ phiên đã xác thực. Khi có lượt nói cuối của khách, host tạo `tools_for_turn(customer_id=…, call_id=…, audio_epoch=…, final_turn_id=…)` ở `src/gsm/agent_tools.py`. Khánh bind danh sách StructuredTool trả về vào model của lượt đó. Các tham số danh tính và turn ID do host cấp. Tool kiểm owner, ACTIVE, epoch và revision. Key của mutation ổn định theo lượt nói, operation và slot.

| Lời khách / bước | Tool hoặc adapter | FE hiển thị |
|---|---|---|
| “Đặt hộ tôi” / hai địa danh | set_booking_for, search_address, read_call | SELF/OTHER, ứng viên, chờ chốt hai điểm |
| Khách chốt hai điểm | Adapter ghi bằng chứng trình bày và final rồi dùng confirmRouteVoice | Hai điểm được chốt, revision mới |
| “Bao nhiêu tiền?” | quote_ride | Option, giá VND, khoảng cách, thời gian. Khách có thể dừng tại đây. |
| “Chọn xe máy” | prepare_summary | Nguyên văn summary, hiệu lực và lựa chọn |
| Đọc xong và khách đồng ý | Adapter xác minh phát xong, ghi AUDIO receipt và final, gọi createBookingVoice | HTTP 201, mã chuyến và CONFIRMED ngay; getBooking để tra cứu |
| “Tra chuyến…”, “Đặt lại chuyến này” | lookup_bookings, rebook_ride | Kết quả theo ownership, bản nháp cần xác nhận |
| “Gặp tổng đài viên” | request_operator | WAITING → CLAIMED, rút khi đang chờ |

Web đọc snapshot và sự kiện của call, dùng `last_event_seq` để đồng bộ khi kết nối lại. Production dùng Native LiveKit cho AI. Worker nhận dạng bằng ChunkFormer và tổng hợp bằng VieNeu, còn LangGraph, DeepSeek và Jev chạy ở API. Google STT/TTS thuộc profile VoiceHost tương thích. Kênh thoại khách–nhân viên chuyển tiếp PCM theo lời mời đã chấp nhận. `/ready` công bố riêng khả năng thoại AI và thoại hỗ trợ. Chọn `FULL`, `HUMAN_ONLY` hoặc `OFF` trong production. [Hợp đồng thoại](../../contracts/voicecontract.md) · [Vận hành release](../otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

## Phục hồi và phát hành

Backup bằng pg_dump -Fc với client tương thích phiên bản DB, lưu file ngoài repo vào kho backup có kiểm soát. Restore vào database riêng bằng pg_restore --exit-on-error --no-owner -d <database-restore> <file>. So sánh số dòng, booking/consent, migration và /ready trước khi dùng dữ liệu phục hồi. Đặt DATABASE_URL qua secret hoặc .pgpass. Chỉ dọn database thử nghiệm sau khi đối chiếu.

Workflow pilot-release là rehearsal GitHub Environment pilot-staging, build image, thử migration/readiness/contract booking 1.4 và xuất image artifact. Cần nhóm chốt host/runner, registry hoặc cơ chế chuyển image, DB/secret store, backup, provider, quyền duyệt và người vận hành để nối job deploy thật.

Trước rollout áp dụng backup và kiểm restore, đóng writer khi chạy migration có thay đổi schema và chỉ mở lại sau /ready. Phát hành FE có schema chấp nhận field tùy chọn trước để live decoder không báo lỗi khi BE bắt đầu trả manual_input_policy. Nếu rollback app, dùng image đã kiểm tương thích với schema đang chạy. Schema từ 002 cần image có hỗ trợ snapshot fare. Không roll back về writer 001 trên schema 002. Khi phải quay lại DB từ backup, dùng quy trình phục hồi có phê duyệt để xử lý phần dữ liệu phát sinh sau thời điểm backup.
