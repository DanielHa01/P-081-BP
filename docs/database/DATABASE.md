# PostgreSQL GSM-08

## Schema và phạm vi

PostgreSQL lưu người dùng, phiên web, trạng thái hội thoại và giao dịch đặt xe. Redis lưu mã OTP và giới hạn gửi mã theo thời hạn. [SQL migrations](../../src/gsm/migrations/) là nguồn thực thi; [DBML và sơ đồ ERD](#erd-và-công-cụ-kiểm-tra) giúp đọc quan hệ giữa các bảng. Đã đối chiếu bảng `gsm_migrations` trên production ngày 13/12/2026: đủ migrations 001–021, gồm quyền sở hữu phiên LiveKit, phục hồi và hàng đợi dọn phòng. [Hồ sơ production](../project/production-runtime.md) · [Chạy migration và seed local](../project/RUN_LOCAL.md#1-backend) · [Sao lưu và phục hồi production](../../infra/terraform-gcp/RUNBOOK.vi.md#sao-lưu-và-phục-hồi-dữ-liệu)

Khi xác minh email, hệ thống liên kết danh tính với người dùng. Hồ sơ và chuyến đi dùng ID người dùng để đọc lại qua các lần đăng nhập. Mã chuyến mới dùng `GSM-`, mã lịch sử vẫn tra cứu được. Khi đọc đường xe đến đón, backend dùng tọa độ đã lưu với booking. [Hợp đồng hồ sơ và chuyến](../project/backend-catalog/INTEGRATION.md#hồ-sơ-và-chuyến-đã-đặt)

Migration 018 thêm `bookings.fleet_catalog_location` để giữ vị trí tập kết tĩnh của đúng xe vào lúc ghi phân bổ. SQL `NULL` phân biệt chuyến cũ với JSON `null` dùng khi đã phân xe nhưng không có vị trí catalog được phép trả. Tọa độ được đọc qua endpoint bản đồ riêng theo quyền và trạng thái booking. [Migration 018](../../src/gsm/migrations/018_booking_catalog_location.sql)

Migration 017 thêm `bookings.confirmed_at`, `bookings.cancelled_at` và trạng thái `CANCELLED`. Cột mới được để null ở chuyến có sẵn để bảo toàn mốc thời gian lịch sử. [Migration 017](../../src/gsm/migrations/017_booking_cancellation.sql)

Migration 016 thêm `users.avatar_url` (nullable) cho ảnh trên Cloudinary. Tên sử dụng cột `users.display_name` hiện có. Tổng chuyến trong hồ sơ được đếm trực tiếp từ các booking đã xác nhận. [Migration 016](../../src/gsm/migrations/016_account_avatar.sql)

> **Quyết định MVP · 18/11/2026.** Chuẩn nghiệm thu mới áp dụng cho cả nút và thoại: trả mã và CONFIRMED ngay khi giao dịch ghi thành công. Schema, kết quả test và mô tả 202/PENDING_DISPATCH của bản đang chạy được giữ để đối chiếu khi Sol nâng phiên bản. [Luồng được Quốc duyệt](../project/MVP_FLOW.md).

## Phiên thoại và dọn phòng · migrations 019–021

Ba migration thêm trạng thái bền vững cho transport Native LiveKit. Khóa lock luôn theo thứ tự: hàng `call_sessions` trước, rồi `call_voice_owners`. Mọi thay đổi owner đi qua khóa hàng cuộc gọi. GSM ghi tên (stem) migration đã áp, nên không sửa file đã áp. Thay đổi sau đó đi bằng migration mới, như 020 và 021. [019](../../src/gsm/migrations/019_voice_transport_ownership.sql) · [020](../../src/gsm/migrations/020_voice_session_recovery.sql) · [021](../../src/gsm/migrations/021_voice_cleanup_pilot.sql)

| Bảng | Khóa | Nội dung chính |
|---|---|---|
| `voice_session_ids` | `id` (UUID phiên) | Sổ vĩnh viễn mọi UUID phiên đã dùng, FK `call_id`. Chặn dùng lại `request_id`. `cleanup_disposition` (`QUARANTINED`/`RESOLVED`, migration 021) giữ kết luận sau khi chi tiết dọn phòng bị nén. |
| `call_voice_owners` | `call_id` (1 owner/cuộc gọi) | `actor_id`, `transport` (`WS`/`LIVEKIT`), `owner_id` (UNIQUE, là `session_id`), `generation > 0`, `active`, `lease_expires_at`, `worker_expires_at`, `room_name`, `dispatch_state` (`PENDING`/`SENDING`/`READY`/`UNKNOWN`/`CLOSED`), `dispatch_id`, `dispatch_started_at`, `interrupt_requested`, `interrupt_applied`, `last_sweep_at` (020), `agent_name` (021). CHECK: `transport='LIVEKIT'` khi và chỉ khi có `room_name`. |
| `voice_room_cleanup` | `room_name` | Hàng đợi xóa phòng SFU: `not_before`, `attempts`, `claim_id`/`claim_until` (claim 60 s), `uncertain`, `automation_attempts` và `manual_rechecks` (cả hai SQL chỉ ép `>= 0`; giới hạn tự động 8 là hằng số runtime `MAX_CLEANUP_ATTEMPTS`, không phải ràng buộc DB), `quarantined_at`, `last_checked_at`, `last_outcome` (`REMOVED`/`FAILED`/`RESCHEDULED`), `resolved_at` (021). Chỉ mục một phần `voice_cleanup_eligible` trên hàng chưa quarantine. |
| `voice_cleanup_counters` | `name` | Bộ đếm tổng hợp với tên cố định (ví dụ `automatic_attempts_reserved`, `quarantine_entered`, `manual_resolved`, `shutdown_deferred`). Không chứa room, session hay actor. |

- **019** tạo ba bảng đầu bằng `CREATE TABLE` thường, nên không áp lặp lên DB đã có bảng. **020** là bản nâng cấp tiến cho DB đã áp 019: dùng `IF NOT EXISTS`, backfill `voice_session_ids` từ owner hiện có, đánh dấu `uncertain` cho phòng của owner ở `SENDING`/`UNKNOWN`, quy đổi `attempts` sang `automation_attempts` và quarantine hàng đã hết ngân sách. **021** thêm `agent_name`, `resolved_at`, `cleanup_disposition`, dời `not_before` của hàng đang chạy theo backoff (không đặt lại ngân sách) và tạo `voice_cleanup_counters`.
- Ghim WebSocket là opt-in: `pin_ws` chỉ ghi owner `WS` (`active=false`, `generation=1`) khi `GSM_LIVEKIT_ENABLED` bật (hoặc production Native), cuộc gọi là `LIVE`, người gọi là khách và vé không phải relay người. Khi cờ tắt không có hàng owner nào được tạo. `join` LiveKit thay owner bằng compare-and-swap dưới khóa hàng cuộc gọi: cần `expected_context_revision` và `expected_audio_epoch` khớp, và `previous_session_id` (nếu có) bằng `owner_id` hiện tại, rồi tăng `generation` và `audio_epoch`. Cuộc gọi đã ghim `LIVEKIT` từ chối vé AI WebSocket bằng 409 `VOICE_OWNER_STALE`. Vé relay người chỉ đi qua khi owner đã bị thu hồi, ca là `HUMAN_ACTIVE`, handoff `CLAIMED` và lời mời thoại `ACCEPTED`.
- Thu hồi (`revoke`) đặt `active=false`, `dispatch_state='CLOSED'` và xếp phòng vào `voice_room_cleanup` trong cùng giao dịch. Nó chạy ở mọi chuyển trạng thái ca (`WAITING_HUMAN`, `HUMAN_ACTIVE`, quay lại `ACTIVE`), khi cuộc gọi kết thúc, khi release và khi lease hết hạn. Dispatch không rõ kết quả đi qua `UNKNOWN` rồi thu hồi, nên kết thúc ở `CLOSED` và phòng vào dọn với `uncertain=true`.
- Dọn thành công: phòng không `uncertain` bị xóa khỏi `voice_room_cleanup`. Phòng `uncertain` được giữ và kiểm lại (`last_outcome`) cho tới khi chạm 8 lần tự động và vào quarantine. Reconciler chạy trong tiến trình API và phải còn chạy, cùng PostgreSQL và SFU, cho tới khi hàng đợi hết.
- Không có migration lùi. Khi quay về bản mã trước, giữ nguyên bảng và hàng (mã WebSocket cũ không đọc chúng). Chưa có quy trình xóa bảng được duyệt.
- Vận hành: `python -m src.gsm.livekit_sessions metrics` in bộ đếm tổng hợp. `recheck <room>` và `resolve <room>` chỉ áp cho phòng đã quarantine, chạy trên host tin cậy và không khôi phục quyền cho phiên.

## Khách đồng ý qua lời nói trong ca hỗ trợ · migration 014

`operator_verbal_consents` lưu event nội bộ, nhân viên, khách, handoff, call, revision và thời điểm máy chủ. Quyết định tuyến lưu snapshot hai điểm và `booking_for` cùng hash. Quyết định đặt chuyến liên kết đúng `confirmation_request_id` duy nhất và hash của summary đã lưu. Khi tạo booking, `confirmation_requests.confirmed_via` ghi `OPERATOR_VERBAL` và `confirmed_event_id` trỏ event nội bộ. `presented_event_id` là null cho kênh này. Các dữ liệu nhạy cảm nằm trong DB, còn event chỉ chứa purpose, channel, hash và decision.

Migration 015 thêm unique index một quyết định tuyến theo handoff và revision đã chốt. Server kiểm hash của hai điểm và người đi tại revision hiện hành trước khi chấp nhận booking trong ca hỗ trợ.

## Bàn tổng đài và dữ liệu đội xe · migrations 010–013

| Migration | Thay đổi |
|---|---|
| 010 | Tạo `operator_handoff_notes` cho ghi chú nội bộ và thêm chỉ mục cho ca đang nhận và đã xử lý theo tổng đài viên. |
| 011 | Thêm `handoff_requests.shared_location` để lưu vị trí khách chủ động chia sẻ trong ca hỗ trợ. |
| 012 | Thêm `handoff_requests.voice_invitation` để lưu lời mời và quyết định thoại theo ca. |
| 013 | Tạo `fleet_measurement_feeds` cho metadata snapshot đội xe và thêm thời điểm đo, trạng thái đo, thời điểm phân bổ vào `fleet_vehicles`. |

## Báo giá tối đa 4 phương án · migration 009

Ràng buộc `quote_options.rank` nới từ 1–3 lên 1–4 cho REST 1.10.0. Ràng buộc cũ của 001 không đặt tên nên migration tìm theo định nghĩa rồi tạo lại `quote_options_rank_fare_eta` (giữ điều kiện `fare_vnd >= 0` và `eta_s >= 0`).

## Thuộc tính đội xe · migration 008

`fleet_vehicles` thêm `service_code` (khóa ngoại tới `service_types.code`), `model_code`, `vehicle_label`, `plate_display`, `driver_display_name`, `battery_pct`, `lat` và `lng`. Các cột cho phép null để dòng seed trước 008 vẫn hợp lệ; `lat` và `lng` phải cùng có hoặc cùng trống. Index mới theo vùng, dịch vụ và quãng tới đón phục vụ việc lọc theo xe 4/5/7 chỗ. Phân bổ xe vẫn đọc các cột của 005. Seed nạp 48 xe từ [dataset đội xe](../../src/gsm/seed_data/fleet/README.md) và tắt khả dụng các xe `SIM-FLEET-*` cũ.

## Phiên trình duyệt · migration 007

`web_sessions` liên kết `user_id` với digest SHA-256 của cookie ngẫu nhiên và thời điểm hết hạn cố định. Bearer phát hành qua phiên web phải khớp ID phiên và tài khoản còn hoạt động. Đăng xuất xóa phiên. Trigger trên `users.status` xóa phiên của tài khoản vừa bị khóa. [Runbook OTP](../project/otp-auth/RUNBOOK.md).

## Định danh email OTP · migration 006

`users.email_otp_address` là địa chỉ đã chuẩn hóa và có UNIQUE riêng. `email_otp_verified_at` chỉ được ghi sau xác minh OTP. Định danh email mới có thể không có mật khẩu. Index trên email legacy hỗ trợ phát hiện trùng địa chỉ sau chuẩn hóa mà không sửa các dòng cũ. Migration giữ nguyên khóa ngoại booking và cặp định danh Firebase. OTP email và giới hạn chống spam dùng Redis private. [Runbook](../project/otp-auth/RUNBOOK.md).

## Đăng nhập bằng điện thoại · migration 004

Tại mốc 004, schema có 14 bảng nghiệp vụ và bảng kỹ thuật `gsm_migrations`. Migration này giữ khóa chính của các user cũ và bổ sung định danh điện thoại duy nhất theo cặp `phone_issuer`, `phone_subject`. `phone_otp_challenges` giữ HMAC của số điện thoại và nguồn gửi, thời hạn, số lần thử và session provider tạm thời. Mã OTP do Firebase quản lý. Quyền CUSTOMER/OPERATOR và trạng thái ACTIVE/DISABLED đọc từ PostgreSQL mỗi lần xác thực. [Hướng dẫn auth, FE và voice](../project/backend-catalog/INTEGRATION.md)

## Lịch sử baseline · migrations 001–005

Runtime dùng psycopg và SQL migration có version, không ORM/Alembic. 001/002 giữ nguyên. 003 thêm service_types.vehicle_category/travel_mode có CHECK cặp CAR/DRIVE và MOTORBIKE/TWO_WHEELER; quotes.booking_for/availability; quote_options.vehicle_category/route_metrics; confirmation_requests.summary_text/summary_version. JSONB snapshot backfill booking_for=SELF. Các service trước 003 chỉ dùng DRIVE: route backfill từ quote summary với provider LEGACY_UNKNOWN. Summary cũ backfill nguyên văn theo snapshot tên dịch vụ/giá cũ, không đổi hash/receipt.

004 thêm OTP. 005 thêm `fleet_vehicles`, FK/UNIQUE `bookings.fleet_vehicle_ref` và bỏ mặc định `PENDING_DISPATCH`. Booking mới ghi `CONFIRMED`, phân bổ một xe và lưu snapshot trong cùng giao dịch. Migration giữ lịch sử và receipt cũ, để FK trống khi chưa có phân bổ. Worker hiện hành chỉ xử lý pending legacy và ghi xe từ cùng bảng đội xe khi còn phương án phù hợp. Các trường trình bày mẫu xe, mã catalog và tên hiển thị nằm trong `dispatch_snapshot` JSONB hiện có.

Seed lặp không ghi đè dữ liệu cũ: giữ gsm-demo-1, thêm gsm-car-tier-1 và gsm-bike-tier-1, service ECO/CAR và BIKE/MOTORBIKE. Policy mới nhất hiệu lực trong HANOI dùng cho quote mới, quote cũ giữ fare/version. Fleet inputs khai báo riêng CAR/MOTORBIKE trong providers.py; đây là seed mô phỏng, không telemetry. Worker đọc route của selected option. Google raw response/polyline không lưu DB; projection tạm và giới hạn quyền lưu address/metrics được ghi tại [hồ sơ nghiệm thu lịch sử](../project/google-nonvoice/LIVE_ACCEPTANCE_2026-11-18.md). Các phần thiết kế ban đầu bên dưới là lịch sử.

## ERD và công cụ kiểm tra

`GSM08_MVP_ERD.dbml` do `docs/database/tools/dbml_tool.py` sinh ra từ SQL migration 001–021, không sửa tay. Thứ tự nguồn có thẩm quyền: SQL migration, rồi `tools/catalog.json` (catalog do PostgreSQL thật xuất sau khi áp 21 tệp). DBML là bản xem lại có mất mát theo định dạng, mở được bằng dbdiagram.io: 23 bảng, 245 cột, 36 FK, 39 CHECK, 47 index/unique (không tính PK), 16 enum. Bảng `gsm_migrations` do bộ chạy migration tạo lúc runtime nên không nằm trong DBML.

- **Giữ được trong DBML:** thứ tự cột, kiểu, NOT NULL, default, collation (trong note), PK đơn và ghép (kể cả thứ tự cột), FK (cột, cột cha, `ON DELETE/UPDATE`), CHECK (tên và biểu thức), tên và thứ tự khóa của mọi index/unique, `DESC`, index biểu thức, loại ràng buộc (UNIQUE constraint hay index thường, trong note `UNIQUE CONSTRAINT`), enum. FK có khóa duy nhất không một phần trùm lên các cột FK được vẽ là một-một (`Ref cha - con`), còn lại là nhiều-một (`con > cha`). Văn bản SQL (biểu thức, predicate, default) được lưu nguyên byte trong catalog và mã hóa không mất mát trong DBML (`\\`, `\n`, `\t`, `\xHH`, backtick thành `\x60`). Ví dụ `users_legacy_email_normalized` cắt `btrim` theo dấu cách, tab, xuống dòng, CR, form feed và vertical tab (migration 006 dùng `E' \t\n\r\f\013'`); cả sáu ký tự có trong catalog và được `verify` kiểm.
- **Không biểu diễn được và mất mát khi xuất bằng `dbml2sql`** (đã đo bằng CLI thật): (1) DBML không có predicate của index một phần. Chín index có `WHERE` giữ predicate trong note, bị bỏ khi xuất; ba trong số đó là unique một phần (`active_booking_per_call`, `active_handoff_per_call`, `operator_verbal_consent_handoff_route_revision`) nên thành unique **vô điều kiện**. (2) Mười hai UNIQUE constraint trong PostgreSQL được xuất thành `CREATE UNIQUE INDEX` riêng, không có UNIQUE constraint nào trong DDL xuất ra; tính duy nhất vẫn có nhưng danh tính constraint mất (`bookings_booking_code_key`, `web_sessions_cookie_digest_key`, `users_phone_identity`, …). (3) Mọi FK bị thêm `DEFERRABLE INITIALLY IMMEDIATE`. (4) Tên PK mặc định bị bỏ (cột và thứ tự vẫn đúng). (5) Collation của `users.email_otp_address` bị bỏ. (6) Literal có ký tự điều khiển của `users_legacy_email_normalized` được xuất trong chuỗi chuẩn `' \t\n\r\f\v'`; PostgreSQL sẽ đọc đó là dấu gạch chéo ngược cộng chữ, không phải ký tự điều khiển. Không chạy DDL xuất từ DBML; migration SQL mới là schema.
- **Kiểm tra:** `verify` phân tích ngược DBML và so từng thuộc tính nói trên với catalog. `selftest` chạy 37 đột biến (28 trên văn bản DBML, 9 trên catalog: đổi kiểu, NOT NULL, default, cột/đích/hành động FK, toán tử một-một, CHECK, cờ unique, hạ UNIQUE constraint thành index thường, sửa hoặc rút gọn literal `btrim`, đổi predicate, bỏ `DESC`, đảo thứ tự khóa index hay PK ghép, enum, bỏ bảng…), đòi cả 37 bị bắt, cùng một kiểm dương. `selftest` cũng chạy 17 phép thử hồi quy trên đầu ra thật của CLI (`dbml2sql-export.sql`, gồm đảo hoặc bỏ PK, bỏ hoặc hạ index đã là constraint, thêm UNIQUE constraint, đổi literal, DESC, FK, CHECK, kiểu, NOT NULL, default, enum, bỏ bảng). `export-check` chạy `@dbml/cli` thật, so cả PK, và chỉ chấp nhận đúng sáu mất mát liệt kê ở trên.

```sh
python docs/database/tools/dbml_tool.py catalog --migrations <thư mục 001–021>   # cần pixeltable-pgserver, psycopg
python docs/database/tools/dbml_tool.py build && python docs/database/tools/dbml_tool.py verify
python docs/database/tools/dbml_tool.py selftest
python docs/database/tools/dbml_tool.py export-check --cmd "npx dbml2sql" < /dev/null   # cần @dbml/cli; --save-fixture ghi lại dbml2sql-export.sql
```

Ba ERD gọn theo miền: [lõi báo giá và booking](../assets/architecture/07a-erd-booking-core.png), [danh tính và handoff](../assets/architecture/07b-erd-identity-handoff.png), [transport thoại](../assets/architecture/07c-erd-voice-transport.png). Bảng nhóm sau tóm tắt các quan hệ nghiệp vụ chính, gồm các bảng bổ sung sau baseline.

| Nhóm | Bảng | Vai trò |
|---|---|---|
| Danh tính/config | users, service_types, pricing_policies | Auth, loại dịch vụ, version policy |
| Voice/context/HITL | call_sessions, conversation_messages, call_events, handoff_requests | State bền vững, final transcript, control events, queue/claim |
| Quote/consent/booking | quotes, quote_options, confirmation_requests, operator_verbal_consents, bookings, fleet_vehicles | Snapshot báo giá, xác nhận đúng nội dung, cấp xe mô phỏng và ghi booking |
| Trace/chống trùng | agent_tool_calls, idempotency_records | Logical tool attempt, response receipt/replay |

## Ghi chú thiết kế ban đầu (lịch sử)

Các mục từ đây giữ lại đề xuất thiết kế trước khi hoàn thành các migration. Dùng schema ở đầu trang và các lệnh trong runbook local để triển khai.

### ORM/migration

PostgreSQL, SQLAlchemy/Alembic phù hợp skeleton gợi ý. Hiện driver/ORM chưa được kích hoạt đầy đủ trong repo; kiểm tra versions/compatibility trước thêm dependency. Một migration head, một người tích hợp. Không dựng bảng trips/fleet/driver/payment trong sprint. Withdraw dùng CANCELLED đã có, không thêm bảng.

Chọn UUID/time UTC theo DBML, tiền integer VND, units mét/giây. FK restrict, composite FK chống option/call/customer mismatch. Implement constraints:

- revision/epoch≥0, seq/attempt≥1, money/distance/time hợp lệ; rank1..3.
- READY quote có1–3 options tạo atomically; không update price snapshot đã phát hành.
- Unique quote_id/confirmation_request_id/idempotency_record cho booking theo DBML.
- Partial unique active booking(call_id) khi PENDING_DISPATCH/CONFIRMED.
- Partial unique active handoff(call_id) khi WAITING/CLAIMED.
- Unique idempotency(actor_id,operation,key); tool attempt(call_id,logical_operation_id,attempt_no); event seq/client_event_id trong call.

Kiểm tra trạng thái tài khoản, quyền theo role, ownership, policy validity và proof thuộc service; không giả CHECK liên bảng giải quyết tất cả. Thứ tự row locks đồng bộ giữa handlers; kiểm thử concurrency trên PostgreSQL thật. SQLite unit tests không thay bài test race này.

Migration 002 lưu fare_basis và pricing_policy_version trên quote option và backfill từ pricing_policy_id gốc. Booking và confirmation đọc cặp trường qua selected_option_id. Khi công bố chính sách giá mới, tạo version mới.

### JSONB và dữ liệu riêng

State snapshot validate theo StoredDialogueStateSnapshot; API trả projection DialogueStateSnapshot, không internal.*. Candidate sets riêng slot/TTL; đổi slot giữ slot còn lại. Internal presentation/customer proof theo internal-evidence schema; không replay xuống browser. Quote/address snapshot cần để phục vụ nhưng không đưa full address vào event journal redacted hoặc kho RAG.

Không lưu audio chunks/partial TTS trong DB. Final transcript che PII, raw audio recording tắt mặc định. Mã hóa/TLS/retention/access control là cấu hình thực thi, không phải bảo đảm do tên cột.

### Seed / chạy / test

Tạo migration và script seed idempotent: customer/operator, service types, PROJECT_DEMO pricing policies, synthetic history để tra cứu; mật khẩu demo chỉ cho môi trường dev, truyền qua env hoặc tạo một lần, không reuse production secret. README phải có lệnh thật sau khi viết script; không ghi migrate/seed đã chạy nếu chưa chạy.

Test tối thiểu: migrate database rỗng; seed chạy lại không trùng; rollback transaction booking lỗi; voice/button tranh nhau một confirmation; quote cross-owner bị từ chối; active booking unique; claim/withdraw race; restart worker phục hồi pending. Kết quả phải ghi trong BE_HANDOFF, không lấy schema validation làm evidence database.
