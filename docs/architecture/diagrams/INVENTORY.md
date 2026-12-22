# Phase 1B · kiểm kê, trước/sau và bằng chứng mã

Tài liệu này ghi lại các đợt thiết kế sơ đồ và cấu hình được kiểm ở từng thời điểm. Xem [cấu hình production đang phục vụ](../../project/production-runtime.md) và [kiến trúc kỹ thuật](../technical-reference.md) khi tích hợp.

Hồ sơ lịch sử của PR #92. Xem [bộ sơ đồ hiện hành](README.md) và [hồ sơ production](../../project/production-runtime.md) để đọc kiến trúc đang chạy.

Phạm vi: chỉ tài liệu và tài sản (docs/assets). Không có tệp `src/`, `tests/`, `frontend/`, `infra/` nào do Phase 1B sửa. Các chỉnh sửa Phase 1 và vai trò có từ trước, cùng mã đang sửa dở của worktree, được giữ nguyên. Bản vá toàn bộ trạng thái trước Phase 1B nằm ngoài repo tại `%TEMP%/gsm08-phase1b/pre-phase1b.patch` (không đưa vào repo).

Baseline bằng chứng: `origin/main` = `733c7c0` (Phase 1B); Phase 3 dùng `33179ae`, mã `src/`, `infra/`, `frontend/src/` chỉ khác một dòng CSS (xem mục 9). Ngày quan sát production: 12/12/2026.

## 1. Bốn ảnh nhị phân bắt buộc (đã mở và xem trực tiếp trước khi sửa)

| # | Đường dẫn cũ | Kích thước | SHA-256 | Quan sát khi xem | Xử lý |
|---|---|---|---|---|---|
| 1 | `docs/architecture-diagram.png` | 1178 × 646 | `b2d987d0…7405` | Sơ đồ Gate 2: Web, Voice gateway, Google STT/TTS, workflow, FastAPI, PostgreSQL. Không có VietMap, VoiceHost, LiveKit. | Chuyển vào [`docs/history/gate2/`](../../history/gate2/README.md), nội dung không đổi. |
| 2 | `docs/assets/readme/system-architecture.webp` | 1920 × 1080 | `c9b896bf…fa85e1` | Ba luồng (đặt xe, thoại AI, thoại tổng đài viên). Chỉ WebSocket, DeepSeek, Google; chữ nhỏ, không có Native. | Lưu trữ ở [`docs/history/architecture-pre-native/`](../../history/architecture-pre-native/README.md). Thay bằng 01 và 02. |
| 3 | `docs/assets/readme/system-architecture-detailed.webp` | 2400 × 1500 | `ff7d5dbc…5a81` | Chi tiết FastAPI + VoiceHost, nhiều đường chéo, đường nối chồng lên tiêu đề lane 03. Không có Native, migration 019–021, observability. | Lưu trữ như trên. Thay bằng 01. |
| 4 | `docs/assets/readme/repository-structure.png` | 1586 × 992 | `4e64f2ae…8e1d` | Cây thư mục sáu mục, không có `infra/`, `src/observability`, `docs/history`. | Lưu trữ như trên. Thay bằng 06. |

Ảnh mới: chín PNG 2× ở [`docs/assets/architecture/`](../../assets/architecture/) cộng chín SVG nguồn ở [`svg/`](svg/). Đã mở và xem từng PNG sau khi dựng (xem mục 6).

## 2. Tài sản và tham chiếu liên quan

| Tài sản | Ai tham chiếu (trước) | Sau Phase 1B |
|---|---|---|
| `docs/architecture-diagram.png` | `docs/architecture/overview.md:5`, `README.md:189`, `JOURNAL.md:129`, `WORKLOG.md:190,204`, `docs/TEMPLATE.md:144` | Mọi liên kết trỏ `docs/history/gate2/architecture-diagram.png` (hoặc README lưu trữ). `docs/TEMPLATE.md:106` chỉ là cây thư mục minh họa, không phải liên kết. |
| `system-architecture-detailed.webp` | `README.md:180` | README dùng `docs/assets/architecture/01-system-overview.png`. |
| `system-architecture.webp` | `README.md:185` | README dùng `02-native-control-audio.png` và ba sơ đồ chi tiết khác trong khối `<details>`. |
| `repository-structure.png` | `README.md:217` | README dùng `06-repository-structure.png`. |
| `GSM08_MVP_ERD.dbml` | `ARCHITECTURE.md:30`, `DOCS.md:69` (ghi “REST 1.3.0”), `docs/project/README.md:23` (“ERD lịch sử REST 1.3”, “SQL 001–018”), `DATABASE.md:78`, `src/AGENTS.md:9` | DBML sinh lại 001–021. Nhãn lỗi thời ở `DOCS.md`, `docs/project/README.md`, `DATABASE.md` đã sửa. |
| `docs/workflow-diagram.mmd` | `docs/workflow-ipo.md:40`, `docs/guide/chapter-07.md:333` | Không liên quan, không đổi. |
| `docs/assets/readme/{gsm08-banner,login,route-preview,vehicle-fares,voice-assistant}.webp`, `route-divider.svg` | README | Ảnh sản phẩm, không đổi (alt text đã đúng). |
| `docs/presentation/**`, `docs/pitch-deck.pdf`, `presentation/pitch_deck.pptx` | Bộ slide Phase 3 | **Không đụng.** Không tham chiếu bốn ảnh trên. |
| Báo cáo ghim SHA (`docs/architecture/task-e-freeze*.{md,json}`, `docs/project/ADDRESS_DIALOGUE_RCA_*`) | — | **Không đụng.** |
| `eval/gate2/**` (audio, JSON, README) | README, overview | Giữ nguyên vị trí; chỉ thêm liên kết tới bản lưu trữ ảnh. |

## 3. Tệp Phase 1B tạo, sửa, di chuyển

| Loại | Đường dẫn |
|---|---|
| Tạo | `docs/architecture/diagrams/{README.md,INVENTORY.md,build_diagrams.py,dia.py,render.py,svg/*.svg (9)}` |
| Tạo | `docs/assets/architecture/*.png` (9: 01–06, 07a, 07b, 07c) |
| Tạo | `docs/database/tools/{dbml_tool.py,dbml_notes.json,catalog.json}` |
| Tạo | `docs/history/gate2/{README.md,architecture-diagram.png}`, `docs/history/architecture-pre-native/{README.md,3 ảnh}` |
| Viết lại | `docs/database/GSM08_MVP_ERD.dbml` (sinh từ catalog PostgreSQL) |
| Sửa | `docs/architecture/overview.md` (đầu trang, bảng sơ đồ, nhúng 03/02/04/05), `README.md` (badge, ảnh, alt, Gate 2), `docs/database/DATABASE.md` (đoạn DBML), `docs/history/README.md`, `docs/project/README.md`, `DOCS.md`, `JOURNAL.md`, `WORKLOG.md`, `docs/TEMPLATE.md` (chỉ đổi đường dẫn ảnh Gate 2) |
| Di chuyển (`mv`, chưa `git add`) | 1 ảnh Gate 2 + 3 ảnh README cũ vào `docs/history/` |

## 4. Bằng chứng mã (đọc bằng `git show origin/main:<tệp>`)

| Khẳng định trong sơ đồ | Nguồn trên `733c7c0` |
|---|---|
| Một tiến trình FastAPI: lifespan dựng VoiceHost, validate manifest Native, chạy purge và reconciler; router `/api/v1`; `/voice-stream`, `/health`, `/ready` | `src/main.py:34-95, 138-147, 155-200` |
| Router LiveKit chỉ gắn khi không production hoặc `livekit_production_enabled`; router graph template chỉ khi `app_env != production` | `src/main.py:137-142` |
| `/ready` chỉ giữ `ai_voice_transport=LIVEKIT` khi worker đã attest; nếu không thì gỡ trường và `ai_voice_available=false` | `src/main.py` (`ready`), `src/gsm/voice_capabilities.py:47` |
| Mặc định cấu hình: `gsm_livekit_enabled=False`, map judge và consent provider `DEEPSEEK`, map provider `VIETMAP`, `gsm_obs_sampling_rate=0.1` (tối đa 0,25) | `src/config.py:83-92, 97, 122-124` |
| Manifest phát hành Native: consent provider `JEV`, map judge `DEEPSEEK`, TTS `vi-VN-Chirp3-HD-Aoede`, barge-in WebRTC bật | `src/gsm/native_release_manifest.json` (`fixed`) |
| Graph thoại: `read_call → interpret → booking | history | handoff` | `src/agents/voice_booking_graph.py:1430-1440` |
| Tool gắn danh tính từ phiên gọi (`tools_for_turn(customer_id, call_id, audio_epoch, final_turn_id)`), 8 tool | `src/gsm/agent_tools.py:21` |
| `Guardrails` của template chỉ nằm trong graph ReAct `/chat`; `PiiMask` được dùng lại ở đường thoại | `src/agents/graph.py:30`, `nodes/reason_node.py:14`, `nodes/finalize_node.py:14` (Guardrails); `src/agents/gsm_voice_understanding.py:137`, `voice_address_judge.py:210` (PiiMask) |
| Transcript lưu `'[redacted]'` | `src/services/voice_booking/host.py:280-285` |
| STT `chirp_2`, TTS `vi-VN-Chirp3-HD-Aoede`; DeepSeek `deepseek-flash` | `src/services/voice_booking/google.py:30-31`, `deepseek.py:71` |
| Lease 45 s, tối đa 8 lần dọn tự động, trần lùi 900 s, claim 60 s, sweep 0,5 s và 64 hàng mỗi lượt | `src/gsm/livekit_sessions.py:21, 22, 24, 341, 378, 384, 520` |
| Token tham gia 60 s | `src/gsm/livekit_media.py:15` |
| Worker heartbeat 100 ms, grant sống 0,5 s | `src/services/livekit_worker/session.py:99-100` (`scheduled = started + .10`), `authority.py:63` |
| Barge-in: khung 30 ms (960 byte), bỏ 10 khung đầu, xác nhận 3 khung, RMS ≥ 64 | `src/services/livekit_worker/webrtc_barge_in.py:7-13, 70` |
| Browser heartbeat 10 s | `frontend/src/modules/voice/transport/LiveKitVoiceTransport.ts:496` |
| Spool `operational`, `diagnostic`, `worker-operational`; OTLP/HTTP exporter riêng, endpoint nội bộ | `src/observability/events.py:12`, `runtime.py:803`, `worker.py:241`, `exporter.py:8-40` |
| Relay OTLP 172.29.251.1:4316 → gRPC 127.0.0.1:4317, spanmetrics; Ops Agent đọc ba spool | `infra/terraform-gcp/otel-relay.yml`, `ops-agent-native-observability.yaml` |
| Compose release: `backend`, `worker` (`network_mode: service:backend`), `livekit`; attestation chung volume | `infra/livekit-acceptance/compose.release.example.yml` |
| HAProxy SNI: web host → Caddy 8443 (PROXY v2), TURN host → LiveKit 5349 | `infra/livekit-acceptance/production-edge/haproxy-sni.cfg.in` |
| 23 bảng, 36 FK, 39 CHECK, 47 index/unique, 16 enum | PostgreSQL thật sau 001–021: `docs/database/tools/catalog.json` |

Các con số vận hành khác (SFU `v1.13.11`, cổng 7882/3478/443/17880) lấy từ `PRODUCTION-RUNTIME.vi.md` và `production-edge/README.md`, đã được Phase 1 đối chiếu; Phase 1B không chạy lại SFU.

## 5. DBML 001–021: cách xác minh (sau hai vòng rà soát độc lập)

1. Xuất lại 21 migration từ `origin/main` `733c7c04…` bằng `git show` (từng tệp giống hệt bản đã dùng trước đó), áp tuần tự lên PostgreSQL đi kèm (`pixeltable-pgserver`): cả 21 tệp chạy thành công.
2. `dbml_tool.py catalog` đọc `pg_attribute`, `pg_constraint`, `pg_index` (kể cả `indoption` cho DESC, `pg_get_indexdef` cho biểu thức, predicate), `pg_collation`, `pg_enum` ra `catalog.json`. **Văn bản SQL được giữ nguyên byte, không làm phẳng khoảng trắng.** Sửa lỗi của vòng rà soát thứ hai: trước đây `flat()` rút literal `E' \t\n\r\f\013'` của `users_legacy_email_normalized` (migration 006:23) về một dấu cách, nên catalog, DBML và bản xuất cùng sai mà `verify` vẫn qua. Nay catalog có đủ sáu ký tự (space, tab, LF, CR, FF, VT).
3. `build` sinh DBML. SQL text được mã hóa không mất mát (`\\`, `\n`, `\t`, `\r`, `\f`, `\v`, `\xHH`, backtick thành `\x60`) và `verify` giải mã trước khi so. Loại ràng buộc (UNIQUE constraint hay index thường) nằm trong note `UNIQUE CONSTRAINT`.
4. `verify`: `tables=23 columns=245 fks=36 checks=39 index/unique=47 enums=16`, `VERIFY OK`.
5. `selftest`: kiểm dương và **37/37** đột biến bị bắt (28 sửa văn bản DBML, 9 sửa catalog), thêm ba đột biến mới của vòng này: hạ UNIQUE constraint thành index thường, đổi và rút gọn literal `btrim`; ở catalog: làm phẳng literal, đổi loại constraint, đảo cột PK ghép. Có kiểm hồi quy riêng đòi catalog giữ đủ sáu ký tự.
6. `export-check` chạy `@dbml/cli` thật và nay so cả PK (cột và thứ tự), loại constraint, literal. Kết quả `EXPORT-CHECK OK (only the documented losses differ)`. Đầu ra thật của CLI được lưu thành `docs/database/tools/dbml2sql-export.sql` và `selftest` chạy **17/17** phép thử hồi quy lên nó (đảo PK ghép như vòng 2 đã làm, bỏ PK, bỏ hoặc hạ index vốn là constraint, thêm UNIQUE constraint, đổi hoặc rút gọn literal, DESC, FK, CHECK, kiểu, NOT NULL, default, enum, bỏ bảng). Sáu mất mát đã biết (đo bằng CLI): 9 predicate index bị bỏ (3 unique một phần thành vô điều kiện), **12 UNIQUE constraint xuất thành `CREATE UNIQUE INDEX` riêng**, 36 FK thêm `DEFERRABLE INITIALLY IMMEDIATE`, 23 tên PK bị bỏ (cột đúng), 1 collation bị bỏ, và literal `users_legacy_email_normalized` xuất trong chuỗi chuẩn với chuỗi thoát dạng chữ (PostgreSQL sẽ đọc thành gạch chéo ngược, không phải ký tự điều khiển).

Bảng runtime `gsm_migrations` do bộ chạy migration tạo (`src/gsm/db.py`) nên không nằm trong DBML. DBML chỉ là bản xem lại; migration SQL và `catalog.json` mới là nguồn có thẩm quyền.

## 6. Kiểm tra đã chạy

| Kiểm tra | Kết quả |
|---|---|
| `build_diagrams.py` hai lần liên tiếp, so SHA-256 chín SVG | giống từng byte; không cảnh báo tràn chữ |
| `render.py` (Chrome 159, headless) | chín PNG 3600 px chiều ngang (2×) |
| Mở và xem lại từng PNG sau lần sửa cuối | 01–06, 07a, 07b, 07c đều được xem lại: đầu mũi tên hai chiều đúng hướng ở 01 và 02, 03 có consent verifier gọi từ graph và đường reply xuất phát từ graph, 04 có nhánh uncertain, 05 tách media UDP khỏi HAProxy TCP và đặt PostgreSQL/Redis ngoài Compose, 07a/b/c mũi tên cha → con |
| `dbml_tool.py verify` / `selftest` / `export-check` | `VERIFY OK` / `SELFTEST OK` (37/37 đột biến, 17/17 phép thử xuất) / `EXPORT-CHECK OK` |
| Kiểm liên kết tương đối và neo trong tệp Phase 1B | xem báo cáo giao cho coordinator |

Không chạy `pytest` vì Phase 1B không sửa mã.

## 7. Xử lý các phát hiện của rà soát độc lập (`independent-review.md`)

| # | Phát hiện | Xử lý |
|---|---|---|
| 1 | Đầu mũi tên đầu cạnh hai chiều ở 01/02 ngược; 01 thiếu cạnh relay HUMAN_AUDIO; gộp media và `/rtc` | `dia.py`: marker đầu dùng cùng hình tam giác (với `auto-start-reverse` thì tự đảo). 01: thêm cạnh tím WSS relay từ web tổng đài viên qua ingress tới VoiceHost; tách “WebRTC media UDP 7882/TURN” khỏi “signaling /rtc qua ingress”. |
| 2 | 07a: hai FK vẽ ngược; nhãn FK bị bỏ ở cạnh cùng hàng | Đảo `fleet_vehicles → bookings` và `service_types → pricing_policies` (cha → con, đúng SQL 005 và 001). Cạnh cùng hàng không còn khai báo nhãn (khoảng hở quá hẹp); tên cột FK nằm trong hộp. Lưu ý: khi chỉnh lần này tôi lỡ xóa khối ERD khỏi `build_diagrams.py`; đã khôi phục và dựng lại cả ba ERD rồi xem lại. |
| 3 | Kiểm DBML yếu; SQL export đổi ràng buộc; DATABASE.md nói quá | Viết lại `dbml_tool.py` như mục 5; đổi toán tử một-một; kiểu `double precision`; ghi giới hạn định dạng trong đầu DBML, `DATABASE.md` và README công cụ. |
| 4 | Ghim `call_voice_owners` “mọi cuộc gọi”; “worker chỉ nói chuyện với SFU và API”; consent/reply gắn nhầm vào tool; Jev vs DeepSeek | `overview.md` (dòng 9, 228, 297) và `README.md`: WS chỉ ghim khi `GSM_LIVEKIT_ENABLED` bật (`pin_ws`, `livekit_sessions.py:145-158`); worker gọi Google TTS bằng ADC. 03: verifier gọi từ node booking của graph, reply do graph dựng; vẫn tách manifest Native `JEV` khỏi mặc định `DEEPSEEK`. 01 và 02 sửa chữ về worker. |
| 5 | 04 ẩn chuyển trạng thái uncertain; pill chồng viền; 05 chỉ dán nhãn UDP, PG/Redis đặt trong Compose | 04: nút “Thất bại hoặc phòng uncertain” theo `livekit_sessions.py:402-416`, cùng ngân sách 8 lần, bỏ pill trùng viền. 05: đường UDP riêng không qua HAProxy/Caddy, HAProxy ghi rõ TCP, PostgreSQL/Redis nằm ngoài khung Compose. |
| – | 06 trộn cây ghim với đường dẫn Phase 1B | 06: đường dẫn Phase 1B được đánh dấu “(thêm ở Phase 1B)” kèm dòng chú thích riêng. |
| – | INVENTORY.md:16 ghi tám PNG | Sửa thành chín. |
| – | README:337 liên kết `.github/workflows/deploy.yml` | Có từ trước ở `origin/main`, ngoài phạm vi, giữ nguyên và ghi trong báo cáo. |

## 8. Xử lý `independent-recheck.md`

| # | Phát hiện | Xử lý |
|---|---|---|
| 1 | Catalog làm phẳng khoảng trắng trong literal SQL (`users_legacy_email_normalized`) | Bỏ `flat()` khỏi catalog; mã hóa không mất mát trong DBML; kiểm hồi quy và hai đột biến (DBML và catalog). Catalog có đủ sáu ký tự điều khiển. |
| 2 | 12 UNIQUE constraint thành `CREATE UNIQUE INDEX` khi xuất | Catalog ghi `kind`; DBML mang note `UNIQUE CONSTRAINT`; `export-check` đếm và liệt kê 12 tên như mất mát đã biết; `DATABASE.md` công bố. |
| 3 | `export-check` chấp nhận PK ghép bị đảo | Thêm so sánh PK (đơn và ghép, có thứ tự); 17 phép thử hồi quy trên đầu ra CLI thật (có đúng phép thử đảo PK). |
| – | Nhãn 04 gộp `recheck`, `resolve`, `metrics` → RESOLVED | Đổi thành “recheck · metrics · resolve (resolve → RESOLVED)”; dựng lại và xem lại 04. |

## 9. Phase 3 · nhãn runtime VM demo (chỉ tài liệu)

Phạm vi: README, `docs/architecture/overview.md`, `docs/architecture/diagrams/` (nguồn, SVG), `docs/assets/architecture/*.png`, `docs/contracts/{voicecontract,apicontract}.md`, `docs/database/DATABASE.md`. Không sửa mã, infra, cấu hình, `AGENTS.md`, `PROJECT_CONTEXT.md`, sổ công việc, `docs/presentation/**`, `docs/pitch-deck.pdf`, speaker notes. Không chạy benchmark hay cuộc gọi.

| Khẳng định mới | Nguồn |
|---|---|
| Baseline mã chuyển `733c7c0` → `33179ae`: `git diff 733c7c0 origin/main -- src infra frontend/src` chỉ một dòng xóa trong `voice-call-screen.css` | `git diff --stat` |
| VieNeu chỉ chạy khi `release.profile == "staging"` và `GSM_LIVEKIT_TTS_PROVIDER=vieneu`; `Vieneu(mode="v3nano", threads=4, steps=8)`, `infer_stream(max_chars=90)` | `src/services/livekit_worker/worker.py:81-89`, `vieneu_tts.py` trên `origin/main` |
| Manifest mẫu: Aoede streaming, `GSM_LIVEKIT_WEBRTC_BARGE_IN=1`, consent `JEV`, map judge `DEEPSEEK` | `src/gsm/native_release_manifest.json` |
| VM demo: DNS `136.110.4.28`, VM `gsm08-native-c3d-24h`, `/ready` `LIVEKIT`, SHA `5d995986…`, profile `staging`, overlay bind-mount; ChunkFormer RNNT Large; VieNeu Trúc Ly; WebRTC barge-in 0 và Pipecat shadow 0; AEC/NS/AGC yêu cầu trong bundle; OTel 0,25, collector 0.143.0 | Báo cáo đọc chỉ đọc của Codex, `%TEMP%/gsm08-gate1-task55d/gate1-evidence.vi.md` (ngoài repo). Đã đọc tệp, không chạy lại. |
| Số −51,2% thuộc V1 `f74ee466` (VietNote FP32 + Aoede streaming), 40 cặp; kèm SyER 7,46→10,08%, CER 4,80→6,34%, exact match địa chỉ 23/34→17/34, chốt sớm 5/40→21/40, booking 11/17→9/17 | `eval/reports/optimized-v1/GSM08-OPTIMIZATION.vi.md` |

Sơ đồ đổi nhãn: 01 (legend, lane Native, worker, ô TTS Aoede tùy chọn, OTel, panel bằng chứng), 02 (worker, panel), 03 (nhãn nguồn vào, Jev), 04 (phụ đề, panel), 05 (phụ đề, lane, panel), 06 (phụ đề, ô worker), 07c (nhãn ledger). Bố cục và ngữ nghĩa Phase 1B giữ nguyên. Dựng lại: `build_diagrams.py` hai lần cho SVG giống từng byte, không cảnh báo tràn chữ; `render.py` dựng chín PNG 2×.
