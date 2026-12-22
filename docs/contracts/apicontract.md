# Hợp đồng REST và nghiệp vụ

`GET /ready` công bố `human_audio_available`, `ai_voice_available` và `voice_endpoint_origin`. Origin là null khi runtime chưa sẵn sàng. Browser đối chiếu origin với cấu hình web. Readiness và cấp stream ticket dùng cùng bộ kiểm tra endpoint `/api/v1/voice-stream`. Production yêu cầu WSS. API mời nhân viên trả 503 khi HUMAN không khả dụng.

Pilot `NONVOICE_PILOT` ở development/test có thể bật riêng relay hỗ trợ bằng `GSM_HUMAN_RELAY_ENABLED=true` cùng endpoint WebSocket loopback. Khi đó chỉ ca `HUMAN_ACTIVE` có lời mời đã chấp nhận được cấp stream ticket. `/ready` báo khả dụng thoại hỗ trợ và tắt thoại AI. [Cấu hình Docker local](../project/LOCAL_DOCKER.md#pilot-local-có-thoại-hỗ-trợ)

Production có thể chọn `GSM_RELEASE_VOICE_MODE` độc lập với quyền nhập địa chỉ. `FULL` cấp vé cho cuộc gọi AI và thoại khách ↔ nhân viên. `HUMAN_ONLY` chỉ cấp vé cho hai bên của ca đã nhận sau khi khách chấp nhận lời mời. `OFF` đóng cả hai loại vé. Web, phiên cookie và WSS công khai dùng cùng host HTTPS. [Hồ sơ production](../project/production-runtime.md)

## Transport thoại Native LiveKit

Đọc transport AI từ `/ready`: `ai_voice_available=true` cùng `capabilities.ai_voice_transport="LIVEKIT"` là Native. `ai_voice_available=true` mà không có `ai_voice_transport` là WebSocket. `ai_voice_available=false` là không có AI voice. Khi worker Native chưa được chứng thực, `ai_voice_transport` bị ẩn và `ai_voice_available=false`, còn nhập tay và relay người vẫn theo trạng thái DB và đăng nhập. `/ready` chỉ để frontend chọn transport. Nó không chặn các route `join` và `heartbeat`.

Các route `/api/v1/calls/{call_id}/livekit/*` (`join`, `heartbeat`, `interrupt`, `sessions/{session_id}` kiểu DELETE, `playback-finished`, `native-playback-finished`, `client-diagnostics`) và `/api/v1/internal/voice/livekit/*` được khai `include_in_schema=False`. Vì vậy chúng không có trong `openapi.json` và không đổi số phiên bản REST. Các route Native chính được đăng ký theo cấu hình môi trường. Endpoint trợ kiểm `semantic-grant` và `pcm` thuộc router QA chỉ đăng ký ngoài production. Body, phong bì phản hồi, snapshot phiên, diagnostics và mã lỗi nằm ở [hợp đồng voice](voicecontract.md#transport-native-livekit-livekit-session-01). `POST /calls/{call_id}/stream-tickets` trả 409 `VOICE_OWNER_STALE` khi cuộc gọi đã ghim `LIVEKIT`, trừ vé relay người khi ca là `HUMAN_ACTIVE` với lời mời thoại đã chấp nhận và owner đã bị thu hồi.

Production dùng Native LiveKit cho thoại AI và relay WebSocket cho cuộc gọi với tổng đài viên. [Cấu hình và readiness](../project/production-runtime.md) · [Thiết kế cơ sở dữ liệu](../database/DATABASE.md)

## Vùng đặt xe Việt Nam

Với `GSM_SERVICE_REGION=VIETNAM`, áp cùng vùng polygon cho hai đầu hành trình ở luồng khách, AI và nhân viên. `422 OUTSIDE_VIETNAM` xác định điểm thuộc ngoài Việt Nam. `422 LOCATION_UNVERIFIED` yêu cầu chọn điểm cụ thể hơn khi ghim chưa thể phân loại. Cấu hình HANOI cũ vẫn trả `OUTSIDE_SERVICE_AREA` theo vùng riêng. `NO_ROUTE` thuộc định tuyến, `NO_VEHICLE` thuộc khâu tìm phương tiện và `PROVIDER_*` thuộc lỗi dịch vụ. Nơi nằm trong vùng địa chỉ có thể thiếu xe hoặc thiếu tuyến phù hợp. Báo giá pilot dùng `PROJECT_DEMO` và việc điều phối từ bộ seed có `SIMULATED`.

## Delta 1.16.0 · Hồ sơ tài khoản

`GET /api/v1/auth/profile` trả về `user`, `email` và `booked_trip_count` của chủ JWT. Số chuyến đếm các booking hiện ở trạng thái `CONFIRMED` theo `customer_id`, kể cả chuyến do nhân viên đặt hộ. Chuyến đã hủy vẫn có trong lịch sử và chi tiết nhưng không còn trong số đếm. Giá trị là null với tổng đài viên. Email ưu tiên địa chỉ OTP đã liên kết, và là null với tài khoản chỉ có số điện thoại.

`PATCH /api/v1/auth/profile` nhận một hoặc cả hai trường `display_name` và `avatar_url` rồi trả về hồ sơ đã lưu. Tên dài tối đa 120 ký tự. URL ảnh phải là tài nguyên ảnh HTTPS có phiên bản của cloud đã cấu hình. Cả hai thao tác dùng `Cache-Control: no-store`. Danh tính trong phản hồi đăng nhập, khôi phục phiên và `/auth/me` có thêm trường tùy chọn `avatar_url`. [OpenAPI](reference/openapi.json)

## Delta 1.15.0 · Dùng GPS khách đã chia sẻ để tìm điểm đón

Nhân viên phụ trách ca `CLAIMED/HUMAN_ACTIVE` có thể gọi `POST /api/v1/calls/{call_id}/location-candidates` khi chuyến đặt cho chính khách và chưa có booking. Dùng cùng schema `PickupLocationRequest`. Lấy `lat`, `lng`, `accuracy_m` và `measured_at_ms` từ vị trí chia sẻ mới nhất của chi tiết ca. Chuyển `measured_at_ms` sang `observed_at` dạng ISO 8601 và giữ độ chính xác đến mili giây. Server đối chiếu với bản ghi ca trước/sau khi tra địa chỉ. Sai vị trí, khác thời điểm hoặc có vị trí mới trả `409 STALE_CONTEXT`. Vị trí hết hạn, độ chính xác kém hoặc ngoài vùng trả `422 LOCATION_INVALID`.

Kết quả tra giữ revision hiện tại, hai điểm đã chọn, báo giá và đề nghị còn hiệu lực. Nhân viên chọn ứng viên điểm đón bằng `POST /api/v1/calls/{call_id}/route-draft`. Server kiểm lại vị trí chia sẻ của ứng viên khi áp dụng. Khi có vị trí mới, tra lại với khóa mới. Thao tác chọn cập nhật bản nháp và vô hiệu hóa báo giá theo quy tắc hiện có. Chia sẻ định kỳ chỉ lưu vị trí của ca.

Retry cùng key và body trong đúng ca đang được giao giữ kết quả đã lưu. Ứng viên kết quả cũ chỉ áp dụng được khi vẫn trỏ đến vị trí hiện hành của ca. Quyền khách tra GPS cho chuyến SELF trong phiên ACTIVE giữ luồng hiện có. [OpenAPI hiện hành](reference/openapi.json)

## Delta 1.14.0 · Nhân viên ghi nhận khách đồng ý qua lời nói

- `POST /api/v1/operator/handoffs/{handoff_id}/route-confirmations` nhận `{expected_context_revision, verbal_consent: true}`. Nhân viên chọn hai đầu tuyến qua `updateRouteDraft`, đọc lại và bấm xác nhận sau khi nghe khách đồng ý rõ ràng. Server chốt hai điểm của bản nháp, tăng revision và trả `200 CallSessionResponse`. Nếu tuyến đã được chốt ở revision hiện tại, server ghi lời đồng ý cho ca đang giao và giữ nguyên revision, báo giá và đề nghị còn hiệu lực. Đối soát qua `CONFIRM_OPERATOR_ROUTE`.
- `POST /api/v1/operator/handoffs/{handoff_id}/bookings` nhận `{expected_context_revision, confirmation_request_id, verbal_consent: true}`. Nhân viên đọc lại `summary_text` của yêu cầu xác nhận cho đúng option và bấm đặt xe sau khi nghe khách đồng ý rõ ràng. Server yêu cầu lời đồng ý với tuyến ở đúng ca và revision, kể cả khi tuyến đã được khách hoặc AI xác nhận trước khi chuyển ca. Nếu thiếu, server trả `409 CONSENT_PROOF_REQUIRED`. `Idempotency-Key` bằng `confirmation_request_id`. Server trả `201 BookingResponse` với booking của khách và dispatch `SIMULATED`. Đối soát qua `CREATE_OPERATOR_BOOKING`.

`GET /api/v1/handoffs/{handoff_id}` trả `context.operator_route_consent_revision` trong chi tiết ca `CLAIMED/HUMAN_ACTIVE`. Giá trị bằng revision đã chốt khi lời đồng ý hợp lệ cho đúng ca và tuyến hiện tại. Giá trị null yêu cầu nhân viên đọc lại tuyến và xin khách đồng ý. Lần nhận ca tiếp theo cần lời đồng ý riêng. Thay đổi điểm hoặc người đi cũng yêu cầu xác nhận tuyến mới.

Cả hai thao tác dùng bearer của chính nhân viên, yêu cầu ca `CLAIMED/HUMAN_ACTIVE` đang giao cho người đó và khóa ca trước khi xác thực revision hoặc trả lại kết quả POST cũ. GET operation theo chủ receipt, có thể trả metadata kết quả cũ sau khi đóng ca. GET booking cấp cho chủ chuyến và nhân viên đang giữ ca. Dùng lại cùng body và key khi retry kết quả chưa rõ, và đọc snapshot mới nếu revision đổi. Hết hạn hoặc đổi báo giá/yêu cầu xác nhận cần tạo đề nghị mới và hỏi khách lại.

Khách quyết định bằng lời nói. Nhân viên thực hiện hai lượt xác nhận trên giao diện. Lời mời thoại chỉ cấp quyền tham gia relay. Trong `HUMAN_ACTIVE`, chỉ nhân viên được phân công ghi dữ liệu đặt xe. Lệnh mới của khách hoặc AI sửa điểm, đổi người đi, tạo báo giá, chuẩn bị hoặc rút đề nghị, ghi SCREEN presentation và xác nhận chuyến trả `409 CALL_NOT_ACTIVE`. Khách vẫn có thể đọc dữ liệu được cấp quyền, chia sẻ vị trí cho ca, trả lời lời mời thoại, kết thúc cuộc gọi và đối soát thao tác đã commit. Khi nhận ca hoặc trả ca về tự phục vụ, server xóa liên kết SCREEN presentation cũ trên đề nghị đang chờ để khách xem lại tóm tắt trước lần xác nhận mới.

Migration 014 ghi bằng chứng riêng `OPERATOR_VERBAL` với thời điểm máy chủ, nhân viên, khách, ca, revision và dữ liệu gắn với tuyến hoặc summary đã đọc. Sự kiện nội bộ giữ loại thao tác và summary hash. Booking history của khách và `server.booking.updated` dùng cùng booking đã commit.

## Delta 1.13.0 · Lời mời thoại hỗ trợ

Migration 012 lưu `handoff_requests.voice_invitation` dạng JSONB gồm `invitation_id` (UUID) và `status` (PENDING, ACCEPTED, DECLINED). Khi nhận ca, giá trị vẫn là null. GET chi tiết chỉ trả trường này cho khách sở hữu và nhân viên đang được phân công trên ca CLAIMED/HUMAN_ACTIVE. Giải quyết hoặc kết thúc ca xóa lời mời.

- `POST /api/v1/operator/handoffs/{handoff_id}/voice-invitations` do nhân viên được giao thực hiện, không có body. Sau khi khách từ chối, một khóa mới tạo lời mời mới.
- `POST /api/v1/handoffs/{handoff_id}/voice-invitations/answer` do khách sở hữu thực hiện, nhận `{ invitation_id, status }` với status ACCEPTED hoặc DECLINED.

Cả hai dùng header `Idempotency-Key` UUID và trả HTTP 200 với đối tượng lời mời trong `data`. Trả lời lời mời cũ hoặc đổi quyết định đã lưu trả 409. Phát `server.state.updated` để trình duyệt đọc lại chi tiết. Relay chỉ dùng trạng thái của lời mời hiện hành trong ca CLAIMED/HUMAN_ACTIVE.

## Delta 1.12.0 · Chia sẻ vị trí cho ca hỗ trợ

`GET /api/v1/handoffs/{handoff_id}` có thể trả `queue_position` cho khách sở hữu ca đang chờ. Thứ tự tính từ 1 theo `requested_at, id` trên các ca WAITING. Trường này vắng trong dữ liệu hàng chờ nhân viên và ca đã được nhận.

`estimated_wait_seconds` là trung vị thời gian từ gửi yêu cầu đến lúc nhận ca, tính trong 30 ngày cho cùng lý do hỗ trợ. Trường chỉ xuất hiện với khách đang chờ và khi có ít nhất năm ca đã được nhận. Đây là thời gian tham khảo từ lịch sử.

`GET /api/v1/operator/handoffs?q=chua+ro+dia+chi&limit=20` tìm trên toàn bộ ca WAITING theo một phần UUID (chấp nhận dấu #), mã lý do hoặc nhãn tiếng Việt có hoặc không dấu. Gửi lại cùng `q` với `next_cursor`. Cursor của bộ lọc khác trả 422. Khi bỏ lọc, bắt đầu lại ở trang đầu. Phân trang theo `requested_at,id` nên ca mốc đã được nhận hoặc rút vẫn giữ vị trí duyệt.

`POST /api/v1/handoffs/{handoff_id}/location` nhận `share_id`, `lat`, `lng`, `accuracy_m` và `measured_at_ms` (Unix milliseconds). Chỉ khách sở hữu ca `WAITING` hoặc `CLAIMED` có thể ghi. Thời điểm đo được chấp nhận trong vòng hai phút trước hoặc mười giây sau giờ máy chủ. Phản hồi 200 chứa vị trí đã lưu và giờ `shared_at`. Gửi lại cùng ID của vị trí hiện tại trả lại biên nhận cũ. Một lần gửi cũ hơn vị trí đã lưu nhận 409.

`GET /api/v1/handoffs/{handoff_id}` trả `shared_location` cho khách sở hữu và nhân viên đang được giao ca. Migration 011 giữ đúng một vị trí theo ticket và xóa khi rút yêu cầu, giải quyết ca hoặc kết thúc phiên. Dữ liệu vị trí chia sẻ nằm ngoài hàng chờ, transcript và sự kiện WebSocket. Gửi vị trí không thay đổi điểm đón, revision hành trình, báo giá hoặc booking. Xem mẫu trong OpenAPI và `reference/examples.json`.

Nhân viên đang được phân công có thể dùng `POST /api/v1/calls/{call_id}/route-draft` để lưu ứng viên đã cấp theo slot, candidate ID và revision. Thao tác vẫn dùng `UPDATE_ROUTE_DRAFT` với khóa idempotency và ghi sự kiện `server.state.updated` để client đọc lại snapshot. Đảo điểm qua `swap` yêu cầu quyền khách. Xác nhận tuyến trong ca hỗ trợ theo delta 1.14.0. Cập nhật bản nháp vô hiệu hóa báo giá và yêu cầu xác nhận cũ theo quy tắc hiện hành.

## Delta 1.11.0 · Ca và ghi chú của tổng đài viên · 25/11/2026

Các operation mới dưới `/api/v1` yêu cầu Bearer của `OPERATOR`. Migration 010 thêm bảng ghi chú và index phân trang. Request và response chi tiết có mẫu trong OpenAPI.

| Method và path | Operation | Kết quả |
| --- | --- | --- |
| `GET /operator/handoffs/assigned?status=CLAIMED` | `listOperatorAssignments` | Ca đang được giao cho chính nhân viên. Dùng `RESOLVED` để xem ca đã xử lý. |
| `GET /operator/handoffs/today` | `getOperatorToday` | `local_date` và `resolved_count` của chính nhân viên theo nửa đêm giờ Việt Nam. |
| `GET /operator/handoffs/{handoff_id}/notes` | `listOperatorNotes` | Ghi chú do chính nhân viên lưu cho ca đang phụ trách hoặc đã xử lý. |
| `POST /operator/handoffs/{handoff_id}/notes` | `saveOperatorNote` | `200` trả ghi chú đã lưu. Gửi lại cùng `note_id` và nội dung đã trim trả cùng bản ghi, kể cả sau khi xử lý ca. |

Hai danh sách hỗ trợ `limit` từ 1 đến 100 và `cursor` lấy từ `next_cursor` của trang trước. Cursor chỉ áp dụng cho bộ lọc và nhân viên hiện tại. API ghi chú trả `404` khi ca không thuộc nhân viên, `409 NOTE_ID_CONFLICT` khi đổi nội dung với cùng ID, `409 HANDOFF_NOT_ACTIVE` khi thêm ghi chú mới sau khi xử lý ca và `422` khi nội dung không hợp lệ. Response dùng `Cache-Control: no-store`. Ghi chú không xuất hiện trong snapshot, transcript hoặc sự kiện của khách.

## Delta 1.10.0 · Tách xe 4/5/7 chỗ · 25/11/2026

`QuoteResult.options` cho tối đa **4** phương án (trước là 3), `QuoteOption.rank` từ 1 đến 4. Mỗi phương án là một dịch vụ đang bật có xe tới được điểm đón: `ECO` (ô tô 4 chỗ), `CAR5`, `CAR7` và `BIKE`. `availability` vẫn đúng một mục cho mỗi `vehicle_category`; loại xe `READY` khi ít nhất một dịch vụ của loại đó có xe. Báo giá vẫn giữ ít nhất một phương án cho mỗi loại `READY`.

Xe được chọn theo đúng dịch vụ khách chọn và gần điểm đón nhất: quãng tới đón và `eta_s` tính từ vị trí xe tới điểm đón của báo giá. `DispatchSnapshot.vehicle_label` và `driver_display_name` lấy từ xe được phân bổ (dữ liệu mô phỏng). Client cũ chỉ kiểm tối đa 3 phương án cần nới giới hạn. Migration 009 nới ràng buộc `quote_options.rank`.

## Delta 1.9.0 · Khôi phục phiên web · 24/11/2026

Web gửi `X-GSM-Web-Session: 1` khi xác minh OTP hoặc dùng login development. Backend kiểm Origin, cấp cookie `HttpOnly; SameSite=Strict` và trả `LoginResult` với Bearer gắn phiên. Trên HTTPS cookie có `Secure`. Client hiện có tiếp tục gọi hai operation với payload cũ và nhận Bearer khi bỏ header này.

| Method và path | Operation | Kết quả |
| --- | --- | --- |
| `POST /auth/session` | `restoreWebSession` | `200 LoginResult` từ cookie hợp lệ. Bearer tối đa 15 phút và bị giới hạn bởi hạn phiên còn lại. `401` khi hết hạn, bị thu hồi, khóa tài khoản hoặc thiếu cookie. |
| `DELETE /auth/session` | `revokeWebSession` | `204` thu hồi phiên, xóa cookie. Có thể gọi lại sau khi phiên đã hết hạn. |

Hai operation nhận `X-GSM-Web-Session: 1` và Origin trong danh sách cho phép, trả `403 WEB_SESSION_ORIGIN_DENIED` nếu Origin hoặc giao thức không được phép. Các API nghiệp vụ và `/auth/me` tiếp tục nhận Bearer. Role/status đọc từ DB và Bearer do phiên web phát hành mất hiệu lực khi phiên bị thu hồi.

## Delta 1.8.0 · Đăng nhập OTP email và SMS · 24/11/2026

`POST /api/v1/auth/otp/request` nhận `{ "channel": "email", "email": "customer@example.test" }`, `{ "channel": "phone", "phone_number": "0900000000" }` hoặc payload phone cũ bỏ `channel`. SMS thật tiếp tục cần `recaptcha_token`. `requestPhoneOtp` và `verifyPhoneOtp` giữ nguyên operation ID. Đáp ứng `200` trả `challenge_id` opaque, `expires_at` và `resend_after_s` theo schema `PhoneOtpChallengeResponse` hiện có.

`POST /api/v1/auth/otp/verify` dùng đúng hai trường `challenge_id` và `code`. Mã là chuỗi sáu chữ số, giữ số 0 đầu. Mỗi challenge email có hạn ba phút, tối đa năm mã sai và dùng một lần. Sau khi gửi lại thành công, challenge trước bị thay thế. `200` giữ nguyên `LoginResultResponse`. Đọc vai trò từ `GET /api/v1/auth/me`. Tài khoản email tự đăng ký bắt đầu là `CUSTOMER`.

| HTTP | Lý do | Khôi phục |
| --- | --- | --- |
| 401 | `OTP_INVALID`, `OTP_EXPIRED`, `OTP_ATTEMPTS_EXHAUSTED` hoặc `UNAUTHORIZED` | Sửa mã sai hoặc xin mã mới khi hết hạn/hết lượt. Tài khoản không hoạt động hoặc email legacy chưa được cấp quyền nhận cùng lỗi `UNAUTHORIZED`. |
| 403 | `SMS_NOT_ENABLED` ở production | Chọn email. |
| 409 | `OTP_SUPERSEDED` | Dùng challenge mới. |
| 422 | Email sai hoặc payload không hợp lệ, reCAPTCHA không hợp lệ ở SMS | Sửa thông tin và gửi lại. |
| 429 | `OTP_RATE_LIMITED` | Dùng `Retry-After` và `details[field=retry_after_s]` theo giây. `SMS_BUDGET_REACHED` tiếp tục áp dụng cho Firebase khi đạt trần. |
| 503 | `EMAIL_OTP_UNAVAILABLE` hoặc `OTP_RESTART_REQUIRED` | Khi Redis/SMTP lỗi, chờ trước khi gửi lại. Khi không thể mở phiên sau consume, xin mã mới sau cooldown. |

[Mẫu tổng hợp](reference/examples.json) · [Cấu hình và nghiệm thu](../project/otp-auth/RUNBOOK.md).

## Delta 1.7.0 · VietMap cho cả hai loại xe · 24/11/2026

| Thao tác hoặc trường | Hành vi |
|---|---|
| `POST /calls/{call_id}/address-suggestions` | Autocomplete v4 trả nhãn và `place_ref` đã băm, kèm `resolve_token` tùy chọn. Không trả tọa độ, gọi Place hoặc đổi revision. Token ký phía server, hạn 5 phút, ràng buộc phiên, trạng thái, revision, epoch, slot và query. Chỉ giữ token trong bộ nhớ UI. |
| `POST /calls/{call_id}/address-candidates` | Khi khách chọn gợi ý, gửi `suggestion_token` cùng slot, query và revision ban đầu. Server gọi Place đúng một lần và trả candidate chứa tọa độ. Token hết hạn hoặc lệch ngữ cảnh trả HTTP 409 `CANDIDATE_INVALID` nếu revision còn đúng. Client tìm lại bằng key lệnh mới. Gửi truy vấn trực tiếp vẫn được hỗ trợ, tối đa ba lần Place. FE dùng candidate ID đã resolve để cập nhật draft. |
| `Address.provider` và `place_ref` | Kết quả mới dùng `VIETMAP` với danh tính đã băm trong dữ liệu lưu. Reverse v4 gắn nhãn tiếng Việt và giữ tọa độ GPS đã qua kiểm tra. Bản ghi Mapbox cũ vẫn đọc được. Rebook dùng tọa độ đã chốt, yêu cầu xác nhận tuyến và giá mới. Khi sửa hoặc vị trí ngoài vùng, phải chọn lại bằng provider hiện hành. |
| `POST /calls/{call_id}/route-preview` và `POST /calls/{call_id}/quotes` | Cùng dùng VietMap Route v4. `CAR/DRIVE` gửi `vehicle=car`, `MOTORBIKE/TWO_WHEELER` gửi `vehicle=motorcycle`. Xem trước chỉ trả tuyến cho đúng revision và loại xe, không kiểm pin hay tạo quote. Báo giá kiểm tuyến rồi kiểm xe/pin riêng từng nhóm. `NO_ROUTE`, `PROVIDER_UNAVAILABLE` và `NO_VEHICLE` tiếp tục là ba kết quả khác nhau trong availability. |
| `RouteMetrics.provider` và `MapRoute.provider` | Quote mới dùng `VIETMAP` với profile `vietmap/car` hoặc `vietmap/motorcycle`. Đơn vị là mét và giây, geometry là GeoJSON `[lng, lat]`. `GET /quotes/{quote_id}` trả projection theo option khi còn hiệu lực. Provenance `MAPBOX` và `VALHALLA` vẫn hợp lệ khi đọc lịch sử. |
| `/ready` | Với profile web `VIETMAP`, `maps_configured` theo sự hiện diện của key server (`vietmap_configured`). Health check vẫn kiểm PostgreSQL và migration. |

Với truy vấn có số nhà, VietMap kiểm cả số, đường/ngõ và địa bàn được nhập khi trả gợi ý và khi giải ghim qua Place. Số có 0 ở đầu được chuẩn hóa, hậu tố chữ và cấu trúc số nhà con được giữ. `ADDRESS_NUMBER_UNVERIFIED` yêu cầu người dùng bổ sung khu vực hoặc chủ động tìm và chọn một ghim theo tên đường. Một kết quả chưa xác minh số nhà không làm đổi draft hay báo giá tại API.

Luồng manual và tool thoại tìm qua cùng resolver. Thoại chỉ giữ gợi ý khớp địa chỉ hoặc tên và địa bàn đã nói, dùng thứ tự để hỏi lại khi trùng. REST envelope, wire voice, event, consent, idempotency và 34 operation giữ cấu trúc hiện hành. [OpenAPI 1.7.0](reference/openapi.json) · [Runbook](../project/vietmap/RUNBOOK.md).

> **Quyết định MVP · 18/11/2026.** Nút và thoại đều trả mã cùng trạng thái CONFIRMED ngay khi giao dịch ghi thành công. [Luồng được Quốc duyệt](../project/MVP_FLOW.md).

## Lịch sử 1.6.0 · Hành trình trước báo giá · 22/11/2026

| Thao tác | Hành vi |
|---|---|
| `POST /calls/{call_id}/address-suggestions` | CUSTOMER và OPERATOR được phân công đọc gợi ý theo `slot`, `query` và `expected_context_revision` khi được nhập tay. Kết quả chỉ gồm nhãn và `place_ref`. Khi khách chọn, dùng thao tác cấp ứng viên hiện hành rồi đối chiếu `place_ref`. |
| `POST /calls/{call_id}/route-draft` | Dùng khóa idempotency khi chọn `candidate_id`, xóa một `slot` với `clear: true` hoặc đảo hai điểm với `swap: true`. Kiểm tra phiên và revision. Khi đổi draft, server vô hiệu hóa báo giá và xác nhận cũ, tăng revision và trả ID phiên cùng revision mới. Xóa hoặc đảo yêu cầu quyền nhập tay của khách. Xóa một ô đã rỗng giữ nguyên revision. Tập ứng viên của khách được giữ đến khi xác nhận tuyến để có thể đổi lựa chọn trong cùng danh sách. `UPDATE_ROUTE_DRAFT` đối soát qua GET operation. |
| `POST /calls/{call_id}/route-preview` | Đọc hai địa chỉ đã chọn hoặc ID ứng viên hiện hành theo từng slot. Đầu vào gồm revision và `vehicle_category`. Trả `RouteMetrics` và `MapRoute` tạm thời sau khi kiểm lại revision. Dùng Mapbox Directions cho CAR và Valhalla cho MOTORBIKE. Không tạo receipt, giữ xe, báo giá, xác nhận hay booking. |

Đề xuất GPS giữ địa chỉ đón đã chọn trong phiên. Khách có thể thay điểm đón bằng một gợi ý. Màn gọi hỗ trợ tự lưu điểm đón từ GPS đã cấp quyền và xác minh cho phiên khách tự đặt xe, kể cả khi `VOICE_FIRST` khóa nhập địa chỉ bằng văn bản. `LOCATION_INVALID` có thể trả lý do `LOW_ACCURACY`, `STALE_POSITION` hoặc `OUTSIDE_SERVICE_AREA` trong `error.details`. Xác nhận hai điểm và ghi consent tiếp tục dùng API hiện hành. Envelope REST và wire voice giữ phiên bản 1.0.

## Lịch sử 1.5.0 Mapbox/Valhalla · 21/11/2026

Cấu hình hiện hành dùng `GSM_MAP_PROVIDER=VIETMAP`.

| Phần | Thay đổi |
|---|---|
| `MapRoute` | Thêm `provider`, `profile` và `geometry` (schema mới `GeoJsonLineString`, tọa độ `[lng, lat]`). Ba trường này bắt buộc, cùng một cấu trúc cho mọi provider và mọi loại xe. **Bỏ `encoded_polyline`** (polyline Google). |
| `RouteMetrics.provider` | Thêm `MAPBOX` (ô tô, `mapbox/driving`) và `VALHALLA` (xe máy, mặc định `valhalla/motor_scooter`). |
| Google Maps Platform | **Đã gỡ** (Q4). `GSM_MAP_PROVIDER` chỉ còn `MAPBOX_VALHALLA` (mặc định) và `NOMINATIM_OSRM`; giá trị `GOOGLE` cũ trong `.env` được hiểu là `MAPBOX_VALHALLA` kèm cảnh báo. `RouteMetrics.provider=GOOGLE` vẫn hợp lệ để đọc quote/booking cũ. `/ready` thay `google_location_configured` bằng `mapbox_configured` và `valhalla_configured`. Đăng nhập OTP vẫn dùng Firebase Auth. |
| `Address.provider` / `place_ref` | Schema không đổi. Giá trị mới là `MAPBOX` và `mapbox_id`. Tìm điểm đón/đến dùng Search Box, GPS dùng Geocoding v6 reverse. |
| Lưu trữ (Mapbox Temporary) | Sau `route-confirmations`, `candidate_sets` của mỗi ô chỉ còn ứng viên khách đã chọn. Quote/booking lưu tọa độ và nhãn đã xác nhận, không lưu geometry. Đặt lại chuyến (`rebook`) đưa hai điểm về bước xác nhận và tính giá mới. |
| Hạn giữ kết quả tìm kiếm | Sau `GSM_PROVIDER_RESULT_RETENTION_S` (mặc định 3600 giây), server xóa ứng viên khỏi receipt của `SEARCH_ADDRESS`/`SUGGEST_PICKUP_LOCATION` và khỏi `candidate_sets` đã hết hạn. Replay muộn với cùng key vẫn trả status cũ, cùng `candidate_set_id`/`expires_at` (đã quá hạn) và `candidates=[]`. Client tìm lại bằng key mới. GET operation vẫn trả `SUCCEEDED`. |

Mỗi loại xe dùng engine riêng. Engine xe máy lỗi thì `availability` của MOTORBIKE là `PROVIDER_UNAVAILABLE`, ô tô vẫn báo giá. Không dùng tuyến ô tô để tính tiền xe máy. Lỗi mới: `ROUTING_ENGINE_UNREACHABLE`, `ROUTING_DATA_MISSING` (503) và `NO_ROUTE` (422).

## Lịch sử tích hợp · backend 1.4.0

So với 1.3.0, `createBookingButton` và `createBookingVoice` trả **HTTP 201 ConfirmedBookingResponse** cho lần tạo thành công. Cả hai trả cùng envelope với `booking_id`, `booking_code`, `status=CONFIRMED`, cước VND đã chốt, tuyến/loại xe, thông tin policy và `dispatch_snapshot` có `vehicle_ref`. [Ví dụ request nút/voice và response 201](reference/examples.json).

Server khóa xe đủ điều kiện của option đã chọn, ghi trạng thái xe, consent, booking, call snapshot `BOOKING_CONFIRMED`, sự kiện `server.booking.updated` và receipt trong cùng giao dịch. Quote chỉ đọc khả dụng ở thời điểm tính giá. Xe được chọn theo khoảng cách tới điểm đón tăng dần, rồi theo mã xe. Cự ly còn lại phải đủ cho đường tới đón, hành trình và dự phòng.

Hai kênh dùng cùng khóa `confirmation_request_id` và hash của confirmation/revision. Replay trả nguyên HTTP status và body đã lưu, có `Idempotency-Replayed: true`. HTTP 202 còn dùng cho replay `PENDING_DISPATCH` từ 1.3.0 hoặc `kind=OPERATION` chưa có kết quả. GET booking đọc trạng thái hiện tại. Khi mất phản hồi, gọi GET operation với `operation=CREATE_BOOKING` để lấy kết quả hoặc gửi lại đúng body/key theo hướng dẫn đối soát.

Mã mới dùng `GSM-` và định danh sinh trên server. `GET /bookings?booking_code=…` tìm trong lịch sử của chủ chuyến, ưu tiên mã lưu khớp chính xác rồi thử biến thể `GSM-`/`GSM-DEMO-` cùng hậu tố. `booking_code` trong phản hồi và biên nhận giữ nguyên mã đã lưu cho chuyến cũ.

`dispatch_snapshot` lấy từ dòng xe được khóa và ghi cùng booking. `vehicle_label`, `model_code`, `model_name` và `driver_display_name` dùng dữ liệu của xe đã phân. Với catalog mô phỏng, `vehicle_source=SIMULATED_CATALOG` và `catalog_vehicle_code` chứa mã nhận diện của catalog. `plate_display` là biển đăng ký được phép hiển thị và có giá trị `null` với nguồn hiện tại. Feed đo đạc có `vehicle_source=MEASURED_FLEET` và hiện chỉ có thông tin mẫu xe, không có tên tài xế hay biển số. Cả hai nguồn giữ `dispatch_mode=SIMULATED` và `dispatch_snapshot.provider=SIMULATOR`. Các trường mới có thể vắng ở lịch sử và biên nhận cũ. Tên catalog là dữ liệu tổng hợp.

Khi đọc lịch sử hoặc chi tiết, chuyến cũ có thể bổ sung trường còn trống từ đúng xe catalog đã phân. Tên đã lưu và biên nhận gốc giữ nguyên. Chủ chuyến và nhân viên được phân công đọc được thông tin theo quyền hiện hành. Payload không chứa pin, tọa độ xe, dữ liệu liên lạc hay thông tin nguồn nhập.

Chọn lại giá sau `409 NO_VEHICLE`, `QUOTE_EXPIRED` hoặc `QUOTE_INVALIDATED` với `recovery_action=REQUOTE`. Nếu revision đổi, tải lại call. Lỗi Places/Routes lúc tìm địa chỉ hoặc báo giá giữ mã lỗi provider riêng. Booking xác nhận dùng dữ liệu đã đóng băng trên option và đọc fleet từ PostgreSQL, nên không phát request Google mới.

Các phản hồi tạo/đọc quote và confirmation kèm `X-GSM-Request-Time` (ISO 8601 UTC, thời điểm backend nhận request hiện tại) và `Cache-Control: no-store`. Khi replay idempotent, body và `meta.server_time` giữ nguyên theo biên nhận gốc, còn header phản ánh lần gọi mới. Web neo `expires_at` theo header và thời gian request đo bằng đồng hồ đơn điệu. Backend vẫn quyết định yêu cầu còn hạn hay không.

Trong quote, loại xe không có dịch vụ/chính sách đang bán xuất hiện trong `availability` với `NO_VEHICLE`. Backend chỉ gọi Routes cho các loại đang bán. Nếu tuyến hợp lệ và hết xe ở loại đang bán, `createQuote` trả HTTP 409 `NO_VEHICLE` với `RETURN_TO_CALL`. Nếu Routes của loại đang bán gặp lỗi, backend giữ lỗi provider tương ứng. Schema và enum 1.4.0 giữ nguyên.

31 operation GSM. Khách đăng nhập qua `POST /api/v1/auth/otp/request` rồi `POST /api/v1/auth/otp/verify`. Kết quả dùng chung LoginResult và JWT cho `/auth/me`, booking, history và handoff. Email/mật khẩu chỉ phục vụ development/test. Vai trò lấy từ PostgreSQL. `GET /api/v1/bookings?booking_code=...` tìm mã chính xác trong lịch sử của người đang đăng nhập. [Luồng, Firebase Emulator, cấu hình và contract cho FE/agent](../project/backend-catalog/INTEGRATION.md).

## Delta 1.2.0 Google/nonvoice

Canonical OpenAPI đã có handler cho 29 operations. Đường dẫn vẫn /api/v1, envelope api_version=1.0 và voice version=1.0. Hai operation mới: POST /calls/{call_id}/location-candidates (SUGGEST_PICKUP_LOCATION) và POST /calls/{call_id}/booking-context (UPDATE_BOOKING_CONTEXT). Cả hai đối soát qua GET operation với resource CALL. Xem [luồng địa chỉ và báo giá](../project/backend-catalog/INTEGRATION.md), [BE handoff](../project/BE_HANDOFF.md).

Snapshot thêm booking_for SELF/OTHER; legacy thiếu đọc SELF. Address.source là TEXT_SEARCH/DEVICE_LOCATION/REBOOK. Option thêm vehicle_category CAR/MOTORBIKE, route với provider/travel_mode/distance_m/duration_s. Quote.availability có hai category READY/NO_ROUTE/NO_VEHICLE/PROVIDER_UNAVAILABLE; distance/duration cấp quote chỉ summary rank1, deprecated. Confirmation/Booking giữ booking_for/category/route đã chọn, fields optional cho replay cũ. Summary mới lưu nguyên văn; không đổi hash/receipt cũ. Handoff context chi tiết chỉ owner/assigned operator, queue bỏ route và selection IDs.

POST quote và replay có map_route=null để giữ receipt bền vững và byte/status ổn định. GET quote có thể bổ sung map_route từ projection bộ nhớ của tiến trình khi quote READY còn hạn, không gọi Google thêm. Projection mất sau restart hoặc khi GET vào process khác; trả null hợp lệ. Không có geometry trong DB/receipt/summary. Lưu ý giới hạn retention trong runbook trước kiểm chứng Google thật. Các mô tả release 1.1 bên dưới là lịch sử, bất biến consent/quyền vẫn áp dụng.

Đây là contract triển khai chung của hai pack, **chưa phải danh sách API đã chạy**. Đọc file này trước; tra đúng schema trong `reference/openapi.json` khi code. Sau setup: `docs/contracts/apicontract.md` và `docs/contracts/reference/` là bản chuẩn trong repo.

## Thay đổi so với v1 trước

Giữ API/body/enum nghiệp vụ đã thiết kế; thêm **withdrawHandoff** để khách rút yêu cầu chưa ai nhận và về AI, cùng enum operation WITHDRAW_HANDOFF. Có **27 operation**, gồm hai internal voice command có thể gọi service trực tiếp trong monolith. Giữ 13 bảng, không thêm bảng cho nhánh mới. REST meta.api_version vẫn `1.0`, voice envelope.version vẫn `1.0`; 1.1.0 là phiên bản phát hành đặc tả có bổ sung endpoint. Examples là dữ liệu tổng hợp, không phải evidence hay biểu giá Green SM.

## Metadata định giá trên confirmation và booking

Confirmation và Booking trả thêm `fare_basis` và `pricing_policy_version` từ `selected_option_id`. Hai field có mặt trong response mới, gồm POST confirmation, POST booking (kind BOOKING), GET detail và từng item lịch sử. Cặp field có thể cùng vắng trong replay của response cũ. FE gắn nhãn PROJECT_DEMO theo fare_basis khi có giá trị. Nếu replay cũ thiếu cặp field, dùng GET resource tương ứng để đọc metadata. `dispatch_mode` vẫn chỉ mô tả điều phối.

Migration 002 thêm snapshot vào quote_options, backfill theo pricing_policy_id gốc. Policy mới dùng phiên bản mới. Chạy migration trước khi khởi động app và worker mới. Trong một lần nâng cấp, dừng tiến trình BE cũ ghi quote trước khi áp dụng 002 vì schema mới yêu cầu hai trường snapshot. Dữ liệu đã phát hành đi theo option đã chọn.

Tất cả option đã phát hành bởi BE trước 002 dùng PROJECT_DEMO. Định dạng summary và hash cho các option này giữ nguyên. Migration không sửa consent, receipt, request hash, key hoặc response đã lưu. Replay cũ giữ nguyên status/body, còn GET trả metadata đã backfill. Việc thêm policy mới không yêu cầu khách xác nhận lại quote cũ đang hợp lệ.

## Policy nhập địa chỉ không cần voice

`GSM_MANUAL_INPUT_POLICY` là cấu hình server. Mặc định `VOICE_FIRST` dùng quyền fallback hiện có. `NONVOICE_PILOT` cho CUSTOMER đã xác thực nhập địa chỉ trong call của mình ở `ACTIVE` qua API công khai hiện hành. Quyền này được tính theo cấu hình hiện tại và không ghi đè quyền fallback đã lưu. Ownership, trạng thái call, revision, Idempotency-Key và các kiểm tra consent tiếp tục áp dụng. OPERATOR giữ quyền chỉnh sửa theo assignment trong `HUMAN_ACTIVE`.

Đọc `state_snapshot.fallback.manual_input_allowed` để biết quyền hiện tại. `manual_input_policy` là metadata tùy chọn, gồm `NONVOICE_PILOT`, `VOICE_FIRST`, `DEMO`. Khi replay trả snapshot đã lưu, dùng GET call để cập nhật capability nếu cần. Cấp vé cho kênh thoại đang tắt trả 503 `TOOL_UNAVAILABLE`. `GET /ready` công bố riêng từng kênh và trả 503 nếu DB/schema hoặc dịch vụ đăng nhập bắt buộc chưa sẵn sàng.

## Quy ước bắt buộc

- API prefix `/api/v1`. FE base URL là host (ví dụ http://localhost:8000), không chứa prefix; `/health` ngoài prefix. WSS path `/api/v1/voice-stream`.
- UUID; timestamp ISO8601 UTC; tiền VND integer; mét/giây; tọa độ object `{lat,lng}`. ETA xe tới đón khác duration hành trình.
- Success `{data,meta}`; error `{error:{code,message,retryable,recovery_action,details},meta}`. Không trả exception stack/secret.
- Bearer JWT cho REST, token giữ trong memory FE. OTP đúng lần đầu tạo CUSTOMER. Quản trị viên cấp quyền OPERATOR và thu hồi phiên web của tài khoản vừa nâng quyền. Tài khoản seed email development vẫn có password hash. Web dùng cookie phiên còn hạn để lấy JWT mới. Logout thu hồi phiên web ở máy chủ.
- CUSTOMER chỉ truy cập resource của mình; OPERATOR xem queue đã che và context sau claim. Không lấy customer_id/role/giá từ body tự khai.
- Các lệnh nghiệp vụ có Idempotency-Key theo OpenAPI; đăng nhập OTP dùng challenge một lần và thời gian chờ gửi lại. Login seed và cấp stream ticket cũng không dùng key. UUID sinh một lần cho logical command; booking key **bằng confirmation_request_id**. Retry giữ nguyên body/key.
- Internal voice endpoints không dành cho browser. Browser không được giữ service credential hoặc dựng trusted STT final/proof.

## Danh sách API

Xem [OpenAPI REST 1.16.0](reference/openapi.json) để tra body, phản hồi và lỗi theo từng operation. Ingress production không công bố URL /openapi.json. Mở /docs ở môi trường phát triển để thử các thao tác được phép.

Mở `/docs` trên FastAPI development để thử từng thao tác. Hợp đồng 1.16.0 mô tả 50 thao tác. Hai workbook API và use case ghi lại các lần review trước. [OpenAPI hiện hành](reference/openapi.json) · [Hướng dẫn tích hợp](../project/backend-catalog/INTEGRATION.md)

Các đường dẫn bên dưới có tiền tố `/api/v1`. OpenAPI ghi chi tiết schema, tham số, quyền và mã lỗi. Hai thao tác `/auth/session` kiểm cookie phiên web và origin của trình duyệt.

| Method/path | operationId | Role | Request body | Success |
|---|---|---|---|---|
| `POST /auth/otp/request` | `requestPhoneOtp` | PUBLIC | `RequestOtp` | 200 PhoneOtpChallengeResponse |
| `POST /auth/otp/verify` | `verifyPhoneOtp` | PUBLIC | `VerifyPhoneOtp` | 200 LoginResultResponse |
| `POST /auth/login` | `login` | PUBLIC | `LoginRequest` | 200 LoginResultResponse |
| `GET /auth/me` | `getMe` | CUSTOMER/OPERATOR | `—` | 200 UserResponse |
| `POST /auth/session` | `restoreWebSession` | PUBLIC | — | 200 LoginResultResponse |
| `DELETE /auth/session` | `revokeWebSession` | PUBLIC | — | 204 |
| `GET /auth/profile` | `getOwnProfile` | CUSTOMER/OPERATOR | — | 200 AccountProfileResponse |
| `PATCH /auth/profile` | `updateOwnProfile` | CUSTOMER/OPERATOR | `AccountProfilePatch` | 200 AccountProfileResponse |
| `POST /calls` | `createCall` | CUSTOMER | `CreateCallRequest` | 201 CallSessionResponse; 202 OperationResponse |
| `GET /calls/{call_id}` | `getCall` | CUSTOMER/OPERATOR | `—` | 200 CallSessionResponse |
| `POST /calls/{call_id}/end` | `endCall` | CUSTOMER/OPERATOR | `EndCallRequest` | 200 CallSessionResponse; 202 OperationResponse |
| `POST /calls/{call_id}/stream-tickets` | `issueStreamTicket` | CUSTOMER/OPERATOR | `—` | 200 StreamTicketResponse |
| `GET /calls/{call_id}/events` | `listCallEvents` | CUSTOMER/OPERATOR | `—` | 200 EventPageResponse |
| `POST /calls/{call_id}/address-candidates` | `searchAddress` | CUSTOMER/OPERATOR | `CandidateSearchRequest` | 200 CandidateSearchResultResponse; 202 OperationResponse |
| `POST /calls/{call_id}/address-suggestions` | `previewAddress` | CUSTOMER/OPERATOR | `CandidateSearchRequest` | 200 AddressPreviewResponse |
| `POST /calls/{call_id}/route-draft` | `updateRouteDraft` | CUSTOMER/OPERATOR | `RouteDraftRequest` | 200 RouteDraftChangeResponse, 202 OperationResponse |
| `POST /calls/{call_id}/route-preview` | `previewRoute` | CUSTOMER | `RoutePreviewRequest` | 200 RoutePreviewResponse |
| `POST /calls/{call_id}/location-candidates` | `suggestPickupLocation` | CUSTOMER/OPERATOR | `PickupLocationRequest` | 200 CandidateSearchResultResponse; 202 OperationResponse |
| `POST /calls/{call_id}/booking-context` | `updateBookingContext` | CUSTOMER/OPERATOR | `BookingContextRequest` | 200 CallSessionResponse; 202 OperationResponse |
| `POST /calls/{call_id}/route-confirmations` | `confirmRouteButton` | CUSTOMER | `RouteConfirmationRequest` | 200 CallSessionResponse; 202 OperationResponse |
| `POST /internal/voice/route-confirmations` | `confirmRouteVoice` | VOICE_SERVICE | `VoiceRouteConfirmationRequest` | 200 CallSessionResponse; 202 OperationResponse |
| `POST /calls/{call_id}/quotes` | `createQuote` | CUSTOMER/OPERATOR | `CreateQuoteRequest` | 201 QuoteResponse; 202 OperationResponse |
| `GET /quotes/{quote_id}` | `getQuote` | CUSTOMER/OPERATOR | `—` | 200 QuoteResponse |
| `POST /calls/{call_id}/confirmation-requests` | `createConfirmation` | CUSTOMER/OPERATOR | `CreateConfirmationRequest` | 201 ConfirmationResponse; 202 OperationResponse |
| `GET /confirmation-requests/{confirmation_id}` | `getConfirmation` | CUSTOMER/OPERATOR | `—` | 200 ConfirmationResponse |
| `POST /confirmation-requests/{confirmation_id}/presentations` | `recordScreenPresentation` | CUSTOMER | `ScreenPresentationRequest` | 201 PresentationReceiptResponse; 202 OperationResponse |
| `POST /bookings` | `createBookingButton` | CUSTOMER | `CreateBookingRequest` | 201 ConfirmedBookingResponse; 202 legacy/operation |
| `GET /bookings` | `listBookings` | CUSTOMER | `—` | 200 BookingListResponse |
| `POST /internal/voice/booking-confirmations` | `createBookingVoice` | VOICE_SERVICE | `VoiceBookingRequest` | 201 ConfirmedBookingResponse; 202 legacy/operation |
| `GET /bookings/{booking_id}` | `getBooking` | CUSTOMER/OPERATOR | `—` | 200 BookingResponse |
| `GET /bookings/{booking_id}/map-route` | `getBookingMapRoute` | CUSTOMER/OPERATOR theo quyền đọc chuyến | `—` | 200 BookingMapRouteResponse |
| `GET /bookings/{booking_id}/pickup-approach` | `getBookingPickupApproach` | Chủ chuyến hoặc tổng đài viên đang được phân công | `—` | 200 BookingPickupApproachResponse |
| `POST /bookings/{booking_id}/cancel` | `cancelBooking` | CUSTOMER chủ chuyến | `{ "confirmed": true }` | 200 BookingResponse |
| `POST /bookings/{booking_id}/rebook` | `rebook` | CUSTOMER | `RebookRequest` | 200 CallSessionResponse; 202 OperationResponse |
| `GET /operations/{idempotency_key}` | `getOperation` | CUSTOMER/OPERATOR | `—` | 200 OperationResponse |
| `POST /calls/{call_id}/handoffs` | `createHandoff` | CUSTOMER | `CreateHandoffRequest` | 201 HandoffResponse; 202 OperationResponse |
| `GET /handoffs/{handoff_id}` | `getHandoff` | CUSTOMER/OPERATOR | `—` | 200 HandoffResponse |
| `GET /operator/handoffs` | `listHandoffQueue` | OPERATOR | `—` | 200 HandoffQueueResponse |
| `GET /operator/handoffs/assigned` | `listOperatorAssignments` | OPERATOR | — | 200 OperatorAssignmentsResponse |
| `GET /operator/handoffs/today` | `getOperatorToday` | OPERATOR | — | 200 OperatorTodayResponse |
| `GET /operator/handoffs/{handoff_id}/notes` | `listOperatorNotes` | OPERATOR | — | 200 OperatorNotesResponse |
| `POST /operator/handoffs/{handoff_id}/notes` | `saveOperatorNote` | OPERATOR | `OperatorNoteInput` | 200 OperatorNoteResponse |
| `POST /handoffs/{handoff_id}/location` | `shareHandoffLocation` | CUSTOMER | `ShareHandoffLocationRequest` | 200 SharedHandoffLocationResponse |
| `POST /operator/handoffs/{handoff_id}/voice-invitations` | `inviteHandoffVoice` | OPERATOR | — | 200 HandoffVoiceInvitationResponse |
| `POST /handoffs/{handoff_id}/voice-invitations/answer` | `answerHandoffVoice` | CUSTOMER | `AnswerHandoffVoiceRequest` | 200 HandoffVoiceInvitationResponse |
| `POST /operator/handoffs/{handoff_id}/claim` | `claimHandoff` | OPERATOR | `—` | 200 HandoffResponse; 202 OperationResponse |
| `POST /operator/handoffs/{handoff_id}/route-confirmations` | `confirmOperatorRoute` | OPERATOR | `OperatorRouteConfirmationRequest` | 200 CallSessionResponse; 202 OperationResponse |
| `POST /operator/handoffs/{handoff_id}/bookings` | `createOperatorBooking` | OPERATOR | `OperatorBookingRequest` | 201 BookingResponse; 202 OperationResponse |
| `POST /operator/handoffs/{handoff_id}/resolve` | `resolveHandoff` | OPERATOR | `ResolveHandoffRequest` | 200 HandoffResponse; 202 OperationResponse |
| `POST /handoffs/{handoff_id}/withdraw` | `withdrawHandoff` | CUSTOMER | `WithdrawHandoffRequest` | 200 HandoffResponse; 202 OperationResponse |

## Chuỗi đặt xe

1. POST calls trả call_session_id thật. Khách nói qua voice; backend final transcript gọi address service. Public address-candidates của CUSTOMER cần quyền nhập địa chỉ theo policy server; OPERATOR đã claim dùng theo quyền. Chỉ sửa candidate set của slot được yêu cầu, giữ slot còn lại.
2. Khách xác nhận hai điểm qua route-confirmations. Với BUTTON, bỏ ID ở ô đã có địa chỉ lưu trong bản nháp để dùng lại địa chỉ đó tại đúng revision. ID được gửi phải thuộc tập ứng viên hiện hành của ô tương ứng. VOICE vẫn gửi hai ID qua endpoint riêng. Server chuẩn hóa và lưu tuyến cùng revision.
3. POST quotes tại revision hiện tại: geocode/routing/pricing/feasibility thật trả READY với 1–4 options. Quote mặc định 300 giây; không có xe trả lỗi, không trả READY rỗng. Giá quote bất biến.
4. Chọn option → POST confirmation-requests. Server tạo summary/hash, expiry không vượt quote. FE render summary rồi record SCREEN presentation; presentation không phải consent. Với voice, gateway ghi AUDIO receipt sau phát xong đúng response.
5. Khách xác nhận rõ ràng → POST bookings (BUTTON) hoặc trusted voice service. FE không gửi giá/service/customer tùy ý. Server kiểm tra quyền, route, expiry/revision/proof rồi ghi confirmation + booking + receipt cùng transaction.
6. POST trả 201 BOOKING CONFIRMED khi đã commit. Với 202, đọc data.kind để phân biệt replay booking cũ và operation đang xử lý. GET booking trả trạng thái hiện tại và giữ nguồn điều phối trong `dispatch_mode`.

Ví dụ body BUTTON tạo booking (ID minh họa phải thay bằng ID BE trả):

```json
{"confirmation_request_id":"00000000-0000-4000-8000-000000000030","expected_context_revision":3}
```

Header Idempotency-Key dùng chính UUID confirmation đó. Cùng câu xác nhận bằng voice và click không được thành hai booking.

## Retry / lỗi / quay lại

Tra idempotency **sau auth nhưng trước kiểm tra expiry/revision của lần thực thi mới**. Cùng key khác canonical payload →409. Replay hoàn tất trả status/body cũ + Idempotency-Replayed. Operation SUCCEEDED chưa có nghĩa dispatch CONFIRMED. Nếu response thất lạc, GET operations theo key+operation; 404 vẫn phải retry đúng key/body cũ, không sinh key khác.

| Code/tình huống | FE và agent phải làm |
|---|---|
| 401 | Đăng nhập lại; không tự cấp quyền hoặc dùng demo để tiếp tục live |
| STALE_CONTEXT | Đọc snapshot mới, không ghi đè dữ liệu mới bằng callback cũ |
| QUOTE_EXPIRED/INVALIDATED | Lấy quote/confirmation mới, xin khách xác nhận lại |
| NO_VEHICLE/OUTSIDE_SERVICE_AREA/FAILED xác định | Báo lý do, trở về trang gọi bắt đầu đặt |
| 202 Operation PROCESSING/UNKNOWN hoặc timeout sau mutation | Hiện đang xử lý, giữ key và đối soát; không báo thành công/thất bại bừa |
| BOOKING_ALREADY_CREATED | Hiển thị booking hiện có; muốn hành trình độc lập thì phiên mới |
| IDEMPOTENCY_CONFLICT | Dừng retry tự động, sửa nguyên nhân; không đổi key để vượt lỗi |
| MANUAL_INPUT_NOT_ALLOWED | Giữ voice/handoff; không bật form nhập tùy ý |
| HANDOFF_ALREADY_CLAIMED / HANDOFF_NOT_WAITING | Đọc trạng thái mới; không tự chuyển quyền từ người hỗ trợ về AI |
| TOOL_UNAVAILABLE / 429 | Theo recovery_action/Retry-After; không rơi sang fake success |

## Hỏi giá, tra cứu, đặt lại

Hỏi giá dùng cùng hai điểm đã chốt và quote pipeline; không consent thì không có booking. GET bookings chỉ trả của khách; chi tiết dùng giá/trạng thái đã lưu. Rebook chỉ copy route chưa xác nhận sang call đích thuộc khách; chốt lại và quote mới. Không tái sử dụng giá, driver hoặc confirmation cũ.

## HITL và nhánh quay lại AI

Create handoff: call WAITING_HUMAN, tạm dừng agent mutation; booking đã commit tiếp tục đối soát. Claim nguyên tử: chỉ một operator nhận, call HUMAN_ACTIVE; cấp stream ticket cho operator sau claim để nối hỗ trợ thực tế.

**Khách chưa được nhận:** POST `/handoffs/{handoff_id}/withdraw`, body expected_context_revision, Idempotency-Key riêng. Cùng thứ tự khóa call/handoff như claim, chỉ WAITING→CANCELLED. Call về ACTIVE, tăng audio_epoch, giữ business revision nếu route không đổi; khôi phục checkpoint đã kiểm tra. Claim thắng trước thì 409, không giật cuộc gọi khỏi nhân viên. Emit các event handoff/state hiện có; không thêm voice event loại mới.

**Đã được nhận:** nhân viên đang giữ handoff có thể resolve RESUME_AGENT hoặc END_CALL. Khách vẫn có quyền kết thúc call. Nhân viên chuẩn bị tuyến và báo giá, rồi ghi nhận lời đồng ý của khách theo delta 1.14.0. Booking đã commit được giữ khi ca kết thúc.

Các timeout 300 giây quote, 30 giây ticket, 15 phút JWT là mặc định đề xuất của đồ án; cấu hình server và phản hồi expiry là nguồn chuẩn, FE không hard-code đồng hồ quyết định quyền.

### Dừng lượt đặt và hủy chuyến

- Dừng lượt đặt chưa gửi bằng `POST /calls/{call_id}/end`, dùng Idempotency-Key và body `{"reason":"CUSTOMER_ENDED","draft_only":true}`. Nếu lệnh đặt đã thắng, API trả `BOOKING_ALREADY_CREATED`. Đọc lại call và booking/operation hiện có. Việc dừng chỉ kết thúc phiên nháp.
- Hủy chỉ sau khi khách xác nhận hành động cuối cùng và xác định được đúng `booking_id`. Nếu khách cung cấp mã chuyến, tra chính xác bằng `GET /bookings?booking_code=...` với danh tính khách. Nếu chưa xác định được một chuyến duy nhất thì cần hỏi lại khách. Agent tích hợp sau có thể gọi hai operation này bằng cùng danh tính CUSTOMER. Hai thao tác hiện hỗ trợ kích hoạt qua web.
- `GET /bookings/{booking_id}` trả `cancellation_deadline` và `cancellation_checked_at` để dựng countdown. `POST /bookings/{booking_id}/cancel` đối chiếu thời điểm máy chủ nhận body hợp lệ với hạn 180 giây tính từ lúc xác nhận. Từ đúng deadline trở đi trả 409 `BOOKING_CANCELLATION_EXPIRED`. Trạng thái không cho hủy trả 409 `BOOKING_NOT_CANCELLABLE`. Gửi lại sau khi chuyến đã hủy trả cùng dữ liệu cuối `CANCELLED`. Khi mất phản hồi, GET chi tiết để xác minh trước khi báo kết quả. Hủy giữ lịch sử và phát một `server.booking.updated`.

### Booked-trip road geometry (05/12/2026)

GET `/bookings/{booking_id}/map-route` returns `data.map_route` (MapRoute). It freshly routes the stored pickup/dropoff using the selected option category (CAR: DRIVE; MOTORBIKE: TWO_WHEELER), with the same ownership/support assignment rules as GET booking, including ended owner calls. Geometry expires after 5 minutes; response uses `Cache-Control: no-store`. This read does not depend on quote expiry or in-memory projection, persist geometry, create quotes, reprice or mutate bookings. Provider failures remain errors; missing mock geometry returns 503.

GET `/bookings/{booking_id}/pickup-approach` tách đường xe → điểm đón khỏi tuyến điểm đón → điểm đến. Trả `booking_id`, `vehicle_location`, `pickup_location`, `location_source`, `status` và `map_route` trong `data`, với `Cache-Control: no-store`. `location_source=CATALOG_SNAPSHOT` lấy vị trí tập kết đã chụp lúc phân xe, còn `LEGACY_CATALOG` đọc đúng xe của chuyến cũ khi vị trí khớp catalog cố định. Tọa độ đo đạc từ feed nằm ngoài phản hồi. Endpoint kiểm lại quyền và trạng thái sau khi gọi nhà cung cấp. Không thay đổi chuyến, cước, phân xe hoặc hạn hủy.

`READY` có geometry VietMap còn hạn 5 phút theo đúng profile ô tô hoặc xe máy. `AT_PICKUP` dùng chung vị trí và giữ `map_route=null`. `ROUTE_UNAVAILABLE` giữ ghim cùng `map_route=null` để có thể gọi lại khi dịch vụ phục hồi. `LOCATION_UNAVAILABLE` báo thiếu tọa độ cần thiết. `BOOKING_INACTIVE` dùng cho chuyến chưa xác nhận, đã hủy hoặc kết thúc thất bại và luôn trả `vehicle_location=null`. Mã chuyến không thuộc quyền đọc trả 404.
