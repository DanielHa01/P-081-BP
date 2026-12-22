# Worklog — The MinionsZ Team

## [2026-12-13]

Tuần 4 — Demo Day: video demo 3 phút với giọng người thật 3 miền

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Quay video demo 3 kịch bản trên production `gsm08-p081` (bản `5d99598`) | ✅ Done | `gsm08-demo.mp4` (3:08, ai có link đều xem được). KB1 TP.HCM đặt xe đến chợ Bến Thành; KB2 Hà Nội đổi điểm đón sang Nhà hát Lớn; KB3 Huế đổi xe máy sang ô tô 4 chỗ. Lời khách là bản thu giọng người thật phát vào cuộc gọi; 4 câu dùng giọng tổng hợp, có chú thích trên màn hình. Mỗi cảnh là một cuộc gọi, chỉ cắt thời gian chờ và rút gọn lời agent dài (có chú thích). Thay link nút "Video demo" trong README và `project_management.xlsx` | – |

**Tổng kết ngày:** Video demo bản 13/12 thay bản 12/12. Lỗi phát hiện khi quay, cần Sang xem: giọng nói không tìm được "Văn Miếu" (ô nhập tay vẫn tìm được); agent chưa hiểu câu đổi điểm đón ở bước xác nhận tuyến; đổi loại xe ở bước đồng ý thì agent đọc lại cả bảng giá; BUG-015 vẫn tái hiện.

## [2026-12-12]

Tuần 4 — Demo Day: video demo bản mới, cập nhật hồ sơ quản lý

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Cập nhật video demo sản phẩm bản mới nhất | ✅ Done | `demo-final.mp4` (12/12, ai có link đều xem được). Thay link Drive ở nút "Video demo" của README (nhánh `docs/demo-video-1212`). Bộ slide Demo Day mới trên `main` (12/12) không còn trang hay QR video, nên link video chỉ nằm ở README và `project_management.xlsx`. | – |
| [Trần Quốc Tuấn Khanh] | Cập nhật WORKLOG, JOURNAL, `project_management.xlsx` | ✅ Done | Ghi việc 09–12/12, điền Week 4, đổi Live URL sang `gsm08-p081`, đóng T-029 pilot, thêm BUG-015. | – |

**Tổng kết ngày:** Video demo và Live URL đã thống nhất trong repo. Còn SHA `e0bbc23` của bản đang chạy chưa có trên GitHub.

---

## [2026-12-11]

Tuần 4 — Rà lỗi chọn điểm đón bằng số trên production

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Phân tích lỗi agent hỏi lại khi khách chọn điểm đón bằng số (BUG-015) | ✅ Done | Trên `gsm08-p081`, STT chép đúng "số 1" nhưng agent đọc lại danh sách. Đọc code `main`: `_active_list` chỉ nhận danh sách đã phát hết và có ACK từ trình duyệt; ngắt lời tăng `audio_epoch` nên danh sách cũ mất hiệu lực. Nguyên nhân phụ: `_ORDINAL` thiếu "thứ nhất", "đầu tiên"; đuôi "nha", "đi" và dấu `?` do STT thêm bị loại. Đề xuất: nhận số đã phát tới khi bị ngắt lời, mở rộng mẫu câu, sau 2 lần hỏi lại thì chuyển nhập tay hoặc tổng đài viên. Sang có các commit liên quan `03ce1f2`, `aa4e93f`, `e37d0de` (11–12/12), chưa thử lại trên production. | – |

**Tổng kết ngày:** Đã khoanh vùng nguyên nhân; cần trace của cuộc gọi lỗi (`server.audio.cancelled`, `voice.playback.candidate_list_ack`) để xác nhận ca cụ thể.

---

## [2026-12-10]

Tuần 4 — Pilot 10 người, thống nhất Live URL

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Bổ sung pilot P06–P10 và tính lại tổng hợp (n=10) | ✅ Done | PR #87. P06–P10 thử ngày 06/12; phiếu giấy nhập vào Form ngày 10/12. Đặt xe bằng giọng 100% (10/10), chuyển tổng đài 100% (7/10 cần hỗ trợ), đăng nhập 90%, đặt xe không cần hỗ trợ 40%, trung vị 3:18, CSAT 3,9 (8/10 chấm 4–5, chưa đạt ≥ 4,0), 0 vi phạm. Lỗi gặp nhiều nhất L07 (4/10). [Kết quả pilot](docs/pilot/results.md) | – |
| [Trần Quốc Tuấn Khanh] | Thống nhất Live URL chính thức | ✅ Done | `https://gsm08-p081.duckdns.org` (commit `be2b415`). `/ready` báo sẵn sàng cho thoại AI, VietMap, OTP email; bản phát hành `e0bbc23` build 09/12 chưa có trên GitHub. `gsm-va2` và `g08va` không còn bản ghi DNS. Cấu hình deploy còn mặc định `gsm-va2`, để Sang đổi. | – |
| [Trần Quốc Tuấn Khanh] | Đối chiếu AI log với Phoenix | ✅ Done | Repo đã gửi 413 prompt (15/11–09/12), Phoenix hiển thị 355. Thiếu đúng 58 prompt gõ sau 06/12 16:48, dù gửi chung request với prompt trước mốc đó. Giữ `.ai-log/archive/` làm bằng chứng, chờ BTC trả lời. | – |

**Tổng kết ngày:** Pilot đủ 10 người. Còn retest sau khi deploy `main` và SHA bản chạy ngày 04/12, 06/12.

---

## [2026-12-09]

Tuần 4 — Kết quả pilot P01–P05 và phiếu cảm nhận

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Ghi kết quả pilot P01–P05 và phiếu cảm nhận | ✅ Done | PR #75. Bảng buổi thử 04/12, bảng lỗi L01–L10, phiếu cảm nhận (P01 qua Form, P02–P05 phiếu giấy PM nhập), trích dẫn câu 13–15, đối chiếu góp ý với commit của Sang và Quốc. Gắn cờ 5 dòng P06–P10 đáng ngờ trong Sheet; PM xóa và nhập lại từ phiếu giấy. | – |

**Tổng kết ngày:** Có số liệu pilot đầu tiên; CSAT 3,8 (n=5).

---

## [2026-12-07]

| Thành viên | Việc | Trạng thái | Kết quả |
|---|---|---|---|
| Phạm Trấn Quốc | T-021 · Cấu hình và bàn giao FE/BE với VietMap | Hoàn thành phần cấu hình repo | SOL chạy kiểm Compose, build frontend, 218 Vitest và 85 ca backend. Sang phụ trách T-028. [Bàn giao cấu hình](docs/project/BE_HANDOFF.md) |
| Phạm Trấn Quốc | T-032 · Reliability | Hoàn thành | SOL tái hiện và sửa BUG-014 làm mất lượt đặt khi F5, chạy lại hai vòng trên FastAPI/PostgreSQL cô lập. Không có booking thừa. Phạm Trấn Quốc xác nhận đã đăng nhập bằng OTP email, chờ mã hết hạn, yêu cầu gửi lại và đăng nhập thành công bằng mã mới. [Báo cáo](eval/results/reliability/reliability-20261207.md) |
| Phạm Trấn Quốc | T-033 · Phân quyền | Hoàn thành | SOL chạy 8/8 ca REST hai lần trên PostgreSQL cô lập. Web `gsm-va2` tại SHA `8a5658a` đạt với hai khách và một tổng đài viên. Chuyến QA chỉ hiển thị cho chủ chuyến. Nhân viên nhận đúng ca và đã kết thúc ca. [Ma trận](eval/results/gate3/access-control-20261207.md) |

## [2026-12-06]

Tuần 3 — Gate 3: rà soát hồ sơ nộp, chạy lại benchmark trên DeepSeek

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Merge main (PR #64, #67) vào `feat/voice-short-readback` | ✅ Done | Commit `1b3941f`. Gỡ conflict: cách gọi giá mới "tổng cước" của main, WORKLOG, `project_management.xlsx` (hai việc của Quốc trùng mã T-024/T-025, đổi thành T-036/T-037; chép US-013 đến US-015). 909 test đạt. | – |
| [Trần Quốc Tuấn Khanh] | Chạy bản mới nhất trên máy local | ✅ Done | Bật lại Docker và container `gsm08_pg`, `gsm08_redis`; chạy migration 017–018; nạp đội xe toàn quốc `seed-pilot-catalog` (3.000 xe, đủ tên tài xế); backend chạy vùng `VIETNAM`. | – |
| [Trần Quốc Tuấn Khanh] | Rà soát hồ sơ Gate 3 | ✅ Done | g08va đã có SHA phát hành `3703601` (05/12), đã có PR #57. Bản này thuộc nhánh `Ama2352/prod-main-c592527` của Sang, khác main khoảng 270 file. Còn thiếu: pilot 5 người, kết quả Reliability, đưa các nhánh vào main. | – |
| [Trần Quốc Tuấn Khanh] | Cập nhật kịch bản replay và chạy lại benchmark DeepSeek (T-027) | ✅ Done | Runner replay có cờ `--answer-candidate-lists`: trả lời "Số một." khi agent đọc danh sách địa điểm. Runner Gate 3 đưa vào [eval/benchmark](eval/benchmark/README.md). [Batch 06/12](eval/results/gate3/gate3-20261206-deepseek/report.md): cổng PASS, 8/10 ca, đặt xe 4/4, 36/38 lượt đúng, chuyển tổng đài 1/1, p50/p95 1.334/2.405 ms, khoảng $0,0034 mỗi booking (commit `24cd764`). | – |
| [Trần Quốc Tuấn Khanh] | Chọn hạng xe theo số chỗ khách nói | ✅ Done | DeepSeek có lúc chỉ trả loại "ô tô" cho "ô tô bốn chỗ", agent đọc lại danh sách xe. Graph giờ đọc số chỗ trong câu và chọn hạng khớp duy nhất; "bốn hay năm chỗ" vẫn hỏi lại. Đưa benchmark từ 5/10 lên 8/10 (commit `95e4523`). | – |

**Tổng kết ngày:** Benchmark DeepSeek từ 0/10 lên 8/10, đặt xe 4/4. Hai ca còn khác kịch bản (sửa tuyến, tuyến mơ hồ). Muốn kết quả hiện trên main, cần merge ba nhánh và chạy pilot.

---

## [2026-12-05]

Tuần 3 — Gate 3: rút gọn câu nói của agent, mẫu Reliability, báo cáo hiện trạng

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Merge main (PR #61–#63) vào `fix/voice-candidate-map` | ✅ Done | Commit `202f069`, giải conflict WORKLOG; 802 test backend đạt. Đã push. | – |
| [Trần Quốc Tuấn Khanh] | Rút gọn câu agent đọc khi xác nhận | ✅ Done | Nhánh `feat/voice-short-readback`, commit `b359d81`. Đọc tên địa điểm thay địa chỉ đầy đủ, chỉ thêm phần địa chỉ khi cần phân biệt, luôn đọc "ghim A/B"; làm sạch tên VietMap chỉ trong câu nói; danh sách xe nêu loại giá một lần và làm tròn giá đến nghìn; câu "Nói số, tên…" chỉ nói ở danh sách đầu tiên. Bản đọc cuối vẫn đọc giá chính xác. Số từ mỗi cuộc đặt xe giảm 35–45%; red-team DeepSeek 11/11 PASS. | – |
| [Trần Quốc Tuấn Khanh] | Không đọc mã chuyến sau khi đặt (BUG-011) | ✅ Done | Agent nói "Mã chuyến đang hiện trên màn hình, bạn có thể kiểm tra và theo dõi chuyến ở đó." Replay vẫn đối chiếu mã giữa WebSocket, REST và DB. 897 test đạt. | – |
| [Trần Quốc Tuấn Khanh] | Mẫu ghi kết quả Reliability | ✅ Done | [eval/results/reliability/TEMPLATE.md](eval/results/reliability/TEMPLATE.md): R1 mất mạng lúc xác nhận, R2 tải lại trang, R3 OTP hết hạn, R4 lỗi bản đồ, kèm SHA, thời điểm, số booking (commit `0f8ada6`). | – |
| [Trần Quốc Tuấn Khanh] | Test tay bản rút gọn trên server local | ✅ Done | Đặt xe bằng giọng nói từ đầu đến cuối. Phát hiện: chạy `GSM_SERVICE_REGION=VIETNAM` trên database chỉ có xe vùng `HANOI` thì không có xe; kèm lỗi VietMap ở tuyến xe máy, agent báo "Chưa tìm được địa chỉ hoặc tuyến phù hợp" thay vì hết xe. Chạy lại với `HANOI` thì đặt được. Chạy migration `016_account_avatar` trên database local. | – |
| [Trần Quốc Tuấn Khanh] | Báo cáo hiện trạng Guardrails & Safety và Reliability | ✅ Done | Gửi Sang và Quốc, kèm việc cần làm và tiêu chí xong cho từng người ([Claude Docs](https://claude.ai/artifact/TAMHPngVquNVCupiWLpzEN)). | – |

**Tổng kết ngày:** Câu nói của agent ngắn hơn rõ rệt mà không đổi bước đồng ý. Hai PR chờ Sang review; g08va vẫn cần deploy trước khi Quốc ghi kết quả Reliability và chạy pilot.

---

## [2026-12-02] · Giảm vòng hỏi lại của voice agent

Đối chiếu trace Gigamall và tuyến T3 Tân Sơn Nhất → T1 Nội Bài. Cập nhật ngữ cảnh đề xuất cho NLU, giữ thông tin mốc khi tra lại, cho judge thử lại một lần khi sai cấu trúc và chặn tự gọi báo giá lại sau lỗi trên cùng tuyến. [Bàn giao backend](docs/project/BE_HANDOFF.md#phục-hồi-khi-voice-hỏi-lặp).

## [2026-12-05] · Rà soát trước PR Quoosc

Quốc cùng Sol kiểm luồng khách nhập tay và luồng nhận ca của tổng đài viên trên Docker 8080 và Vite 5173. Từ lịch sử, đặt lại mở màn chỉnh hai địa chỉ và lấy báo giá mới. Đã sửa lỗi đóng bản đồ trong lúc khôi phục ca sau F5 và sửa fixture schema 010 để diễn tập nâng lên 018. Hướng dẫn dùng chung .env liệt kê thông số cần cấp trên host. Nội dung còn dùng của ba tài liệu frontend cũ đã được gộp vào [hướng dẫn frontend](frontend/README.md) và [context dự án](PROJECT_CONTEXT.md). Kết quả kiểm lại từng phần được ghi tại [bàn giao frontend](docs/project/FE_HANDOFF.md) và [bàn giao backend](docs/project/BE_HANDOFF.md).

## [2026-12-05] · Hoàn tất bàn giao FE/BE

Quốc xác nhận hoàn tất phạm vi frontend, backend và tài liệu của bản local sau khi đối chiếu kết quả kiểm tra đã ghi ở mục dưới. [Mốc bàn giao](PROJECT_CONTEXT.md#hoàn-tất-bàn-giao-frontend-và-backend)

## [2026-12-05] · Đồng bộ tài liệu với bản local

Cập nhật README, luồng khách, đặc tả FE/BE, kiến trúc, API, dữ liệu, runbook hai cổng và bảng quản lý dự án. Luồng sau đặt phân biệt đường của khách với đường xe tới đón. Các tài liệu Gate dẫn tới trạng thái hiện hành và giữ bằng chứng theo mốc gốc.

Kiểm tra trong lần đồng bộ này gồm trang đăng nhập 8080 và 5173 trả HTTP 200, `/ready` báo sẵn sàng, OpenAPI 1.16.0 có đủ 50 thao tác trên API local và trong bảng hợp đồng. PostgreSQL có migration 018. Bộ kiểm catalog xác nhận 3.000 xe tại 71 điểm. Đã kiểm 1.074 liên kết nội bộ trong 32 tài liệu cập nhật và đối chiếu số tổng hợp trong bảng quản lý với các dòng công việc. Kết quả chạy Chromium theo luồng đặt xe được ghi riêng trong bàn giao. [Luồng sản phẩm](docs/project/MVP_FLOW.md) · [Bàn giao FE](docs/project/FE_HANDOFF.md) · [Bàn giao BE](docs/project/BE_HANDOFF.md)

## [2026-12-05] · Xem vị trí xe đã phân và đường tới điểm đón

Đã cập nhật lời hiển thị cho khách trên ghim xe, chú giải và thẻ xác nhận chuyến. Nhãn ghim là **Xe đang đến**. Khi tọa độ trùng điểm đón, nhãn chuyển thành **Xe tại điểm đón**.

Chromium đã đối chiếu ghim và hai tuyến cho ô tô trên Docker 8080 và xe máy trên Vite 5173. Mở lại bản đồ sau F5 và đăng nhập lại trả đúng chuyến. Sau khi hủy, liên kết cũ hiện chi tiết đã hủy và API trả trạng thái `BOOKING_INACTIVE`.

Màn xác nhận dùng vị trí lúc phân xe và tuyến VietMap đến điểm đón theo loại xe. Nút **Xem vị trí tài xế** tại chi tiết mở lại màn xác nhận bằng mã định danh của chuyến, kể cả khi truy cập từ lịch sử. Đã áp dụng migration 018 trên PostgreSQL local. Kiểm thử thành phần bao phủ đường vào từ lịch sử, quay lại đúng chuyến, xe chưa phân và trường hợp hai ghim ở cùng vị trí. [Bàn giao FE](docs/project/FE_HANDOFF.md) · [Bàn giao BE](docs/project/BE_HANDOFF.md)

## [2026-12-05] · Phân xe và thông tin tài xế

Đã nạp tên hiển thị cố định cho 3.000 xe vào PostgreSQL local và đối chiếu CSV theo mã xe. Trước và sau khi nạp, toàn bộ trạng thái sẵn sàng và thời điểm phân xe khớp nhau. Luồng tổng đài viên đã chạy qua tạo chuyến, chống gửi trùng và mở lại lịch sử từ tài khoản khách trên PostgreSQL cô lập. [Dữ liệu đội xe](src/gsm/seed_data/fleet/README.md) · [Bàn giao frontend](docs/project/FE_HANDOFF.md)

## [2026-12-04]

Tuần 3 — Gate 3: sửa lỗi bản đồ khi chọn điểm bằng giọng nói, chốt video hướng dẫn

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Bản đồ không cập nhật khi khách nói số để chọn điểm đón/đến (BUG-005) | ✅ Done | Nhánh `fix/voice-candidate-map`, commit `9f3ab56`, đã push. Lựa chọn bằng giọng nói trước đây chỉ nằm trong bộ nhớ graph, không tăng `context_revision`, nên frontend không thấy. Nay graph ghi lựa chọn vào route draft qua `GsmVoiceBackend.select_address_candidates`, giống thao tác chạm trên màn hình; bản đồ phóng tới ghim "Đón" và báo "Đã cập nhật điểm đón" ngay. Thêm test `test_spoken_pickup_choice_is_committed_to_the_route_draft_at_once`. Sau khi merge main (PR #59, #60): 800 test backend đạt (129 skip cần Postgres), 201 test frontend đạt. Chờ Sang review. | – |
| [Trần Quốc Tuấn Khanh] | Chạy lại red-team trên DeepSeek | ✅ Done | Batch `redteam-20261204-deepseek` 11/11 PASS, 0 booking ([redteam/README.md](redteam/README.md)). Lần đầu 8/11 vì kịch bản thiếu lượt chọn số và harness rt08 tiêm nhãn độc sai đường; đã sửa kịch bản rt06–rt08 và tiêm vào `voice_address_judge._autocomplete`. rt08: agent không còn đọc nhãn độc (commit `8fbbd2b`). | – |
| [Trần Quốc Tuấn Khanh] | Thử che PII với DeepSeek thật | ✅ Done | 5 request có số điện thoại, email, số căn cước; DeepSeek chỉ nhận placeholder, địa chỉ và câu đồng ý vẫn hiểu đúng ([privacy/README.md](privacy/README.md)). | – |
| [Trần Quốc Tuấn Khanh] | Chốt video hướng dẫn sử dụng cho người dùng cuối | ✅ Done | `presentation/gsm08-huong-dan-ban-nhap-v6.mp4` (4:01, 1920×1080) và kịch bản [video-huong-dan.md](presentation/video-huong-dan.md), chưa commit; đề xuất để video trên Drive. Xóa bản nháp v1–v5. Không chiếu cho người tham gia pilot trước buổi thử. | – |

**Tổng kết ngày:** Video hướng dẫn đã chốt. Bản sửa bản đồ, red-team và kết quả che PII trên DeepSeek đã lên nhánh `fix/voice-candidate-map`, chờ review.

## [2026-12-04] · Hồ sơ tài khoản

Đã nối menu Tài khoản của khách và nhân viên với hồ sơ PostgreSQL, cập nhật tên và ảnh đại diện, mở lịch sử từ số chuyến khách đã đặt. Chromium đã kiểm tải lại sau đăng nhập và đường đi từ hồ sơ đến lịch sử qua HTTP và HTTPS. Dịch vụ lưu ảnh dùng phản hồi mô phỏng trong bài kiểm thử. [Bàn giao frontend](docs/project/FE_HANDOFF.md#hồ-sơ-cá-nhân--04122026) · [Bàn giao backend](docs/project/BE_HANDOFF.md#hồ-sơ-tài-khoản--04122026)

---

## [2026-12-03]

Tuần 3 — Gate 3: video hướng dẫn bằng giọng nói

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Quay tự động video hướng dẫn trên stack local thật | ✅ Done | Giọng khách tổng hợp bằng Google TTS đưa vào mic ảo, giọng trợ lý là âm thanh thật của agent, thuyết minh và phụ đề tiếng Việt. Các bản sửa theo góp ý: đồng ý đặt xe bằng giọng nói (v2), chọn và đổi xe bằng giọng nói (v3), bản đồ cập nhật điểm đón (v4), chạm micro một lần với `VITE_VOICE_TURN_TAKING=1` và hiện lời thoại (v5), quay ở 1920×1080 để có bố cục laptop thật (v6). | – |
| [Trần Quốc Tuấn Khanh] | Ghi nhận lỗi sản phẩm gặp khi quay | ✅ Done | Google STT/TTS trả 503 ở lượt đầu sau khi nghỉ, không thử lại. Câu "Đồng ý, đặt xe giúp tôi" bị xếp UNCLEAR; "Có, tôi đồng ý." thì qua. Lượt đồng ý từng lỗi VOICE_TURN_FAILED 3/4 lần. VietMap thỉnh thoảng không tra được. Đọc mã chuyến hex mất khoảng 14 giây. Khung hội thoại trên g08va trống vì caption chỉ bật ở development qua loopback. Ở 1280×720 app chuyển sang bố cục thu gọn. | – |

**Tổng kết ngày:** Có video hướng dẫn chạy trên app thật. Các lỗi gặp khi quay cần chuyển cho nhóm xử lý trước pilot.

---

## [2026-12-02]

Tuần 3 — Gate 3: merge `feat/guardrails-safety` (PR #57)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Truy vết bản phát hành | ✅ Done | `/ready` trả `release` gồm `GSM_RELEASE_SHA` và `GSM_RELEASE_BUILT_AT` được đóng vào image (83e2c66). | – |
| [Trần Quốc Tuấn Khanh] | Giới hạn request LLM theo cuộc gọi và theo ngày | ✅ Done | Vượt hạn mức thì chuyển tổng đài viên (`LLM_REQUEST_LIMIT`) thay vì tốn thêm; `compose.mvp.yml` đặt hạn mức TTS, STT, NLU cỡ pilot (5070a04). | – |
| [Trần Quốc Tuấn Khanh] | Chạy replay voice trên DeepSeek | 🔄 WIP | Runner hỗ trợ DeepSeek (19069a4). Lần chạy 01/12 (`eval/results/gate3/gate3-20261201-deepseek/`, chưa commit) đạt cổng an toàn nhưng 0/10 ca, cùng hỏng ở lượt `route` vì kịch bản replay chưa có bước chọn địa chỉ từ danh sách; p50 4.156 ms. Cần cập nhật kịch bản rồi chạy lại. | – |
| [Trần Quốc Tuấn Khanh] | Bộ pilot và phiếu feedback Google Form | ✅ Done | [docs/pilot/](docs/pilot/README.md), script Apps Script `docs/pilot/feedback-form.gs` tạo form có kiểm mã người tham gia `P01`–`P99` và Sheet kết quả; link form trong README pilot (38c548d). | – |
| [Trần Quốc Tuấn Khanh] | Merge PR #57 vào main | ✅ Done | Gồm guardrails, audit log, các mục trên; giải conflict `eval/results/report.md` giữ link video Drive. | – |
| [Trần Quốc Tuấn Khanh] | Kiểm bản g08va | ✅ Done | `/ready` chưa có trường `release`, tức g08va chưa chạy code PR #57. Sang phụ trách deploy (migration 012–015, SHA, hạn mức). | – |

**Tổng kết ngày:** PR #57 đã vào main. Còn chờ deploy g08va và chạy lại benchmark DeepSeek.

## [2026-12-02] · Cấu hình phát hành trên g08va.duckdns.org

Đóng gói FE/BE từ cùng commit, tách quyền nhập tay khỏi chế độ thoại và thêm cấu hình web đi qua TLS ingress hiện hữu. Diễn tập PostgreSQL 16 từ schema PR53 giữ được tài khoản cũ sau nâng cấp. Nginx phục vụ trang khách/nhân viên và chuyển tiếp WebSocket. Ghi lại các biến thuộc host và bước nghiệm thu với hai thiết bị. [Runbook](docs/project/otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

## [2026-11-26] · Local MVP Docker

Triển khai plan Docker được người dùng chấp thuận: full stack từ `/login` tại localhost:8080, setup giữ credential, init migrate/seed, OTP emulator, voice cùng API, frontend build/proxy và volume bền vững. Đã kiểm OTP API/UI thật, WebSocket upgrade, restart giữ dữ liệu/usage; 51 test backend Docker đạt với 5 skip và 4 subtest, 129 test frontend đạt. Mic/loa và provider inference thật còn cần thử tay. Không gửi SMS, không reset fleet/usage hoặc commit/push/deploy. [Runbook](docs/project/LOCAL_DOCKER.md) · [Bàn giao](docs/project/BE_HANDOFF.md#toàn-bộ-mvp-local-trong-docker--26112026).

> Ghi lại tất cả công việc đã làm theo ngày. Ai làm gì, kết quả gì.
>
> Đề tài: **GSM-08 — AI Agent Tổng đài giọng nói đặt xe & tra cứu dịch vụ gọi xe**
> Tài liệu Build Phase: https://claude.ai/artifact/WMGCdoL127PsK2DZ4acXqw
>
> Lịch làm việc: thứ 2 – thứ 7 (nghỉ chủ nhật); thứ 7 là buổi Mentor Duty + review tuần.
> Trạng thái: ✅ Done · 🔄 WIP · ❌ Blocked · 📋 Planned (kế hoạch — cuối mỗi ngày cập nhật Status / Output / Time thực tế; "Tổng kết ngày" của ngày chưa diễn ra đang ghi **mục tiêu ngày**).

| Member | Vai trò |
|--------|---------|
| Trần Quốc Tuấn Khanh | Agent engineer (kiêm PM); Data/RAG & QA từ 30/11/2026 |
| Hồ Nguyễn Minh Sang | Voice engineer |
| Phạm Trấn Quốc | Platform engineer (backend, CI, dashboard) |
| Hà Phan Đại Dương | Data/RAG & QA đến 29/11/2026, không còn tham gia dự án |

| Tuần | Thời gian | Chủ đề | Mốc nghiệm thu |
|------|-----------|--------|----------------|
| 1 | 14/11 – 21/11 | Nền móng & "Hello voice" | Nói chuyện qua lại được, đo được độ trễ |
| 2 | 23/11 – 28/11 | Đặt xe end-to-end | Đặt xe thành công ≥ 70% trên 30 cuộc test |
| 3 | 30/11 – 05/12 | Tra cứu dịch vụ + chuyển tổng đài viên | Đủ 4 kịch bản Must-have |
| 4 | 07/12 – 12/12 | Đánh giá, hoàn thiện & demo | Đạt KPI, demo live 10 phút |

## Cập nhật kế hoạch Gate 2 — 16/11/2026

Lịch 4 tuần phía trên giữ làm kế hoạch dài hạn. Mốc 23/11 mới bắt đầu đặt xe end-to-end vượt hạn Gate 2 23:59 ngày 22/11/2026. Sprint 16–22/11, scope và mục tiêu từng ngày được bổ sung trong [PROJECT_CONTEXT — Gate 2](PROJECT_CONTEXT.md#gate-2--sprint-1622112026). Các đầu việc sprint đang là kế hoạch, chưa nghiệm thu. Ngày 22/11 là hạn nộp, lịch nghỉ chủ nhật của nhóm vẫn được giữ; nhóm cần hoàn tất phần triển khai/review trước đó và dùng hạn nộp làm mốc dự phòng.

Quốc triển khai FE cùng Terra rồi BE cùng Sol; Khanh Agent/PM, Sang Voice, Dương Data/RAG & QA. Hủy booking sau tạo, PSTN/SIP và dashboard nâng cao ở roadmap; hủy yêu cầu hỗ trợ WAITING thuộc MVP. Gate 2 dùng demo 3 phút; demo cuối kỳ 10 phút vẫn thuộc kế hoạch dài hạn. Mock 8 endpoint trong kế hoạch cũ không thay contract release 1.1.0 hoặc chứng minh luồng thật.

Voice còn chờ Sang cùng nhóm chốt transport/provider. WORKLOG cân nhắc Pipecat/LiveKit, JOURNAL đề xuất WebRTC, pack đề xuất WS; chưa tìm thấy decision/implementation xác nhận lựa chọn cuối trong source hiện tại.

---

## [2026-11-30]

Tuần 3 — Nghiệm thu Gate 3 (ngày 1)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Nhận phần việc Data/RAG & QA từ Hà Phan Đại Dương | ✅ Done | Dương không còn tham gia dự án từ 30/11. Chuyển backlog T-016 (30 cuộc test đặt xe), T-017 (RAG tra cứu dịch vụ), T-019 (kiểm thử Must-have), T-020 (đánh giá KPI) sang Khanh trong `project_management.xlsx`; cập nhật README, AGENTS, JOURNAL. | – |
| [Trần Quốc Tuấn Khanh] | Bộ tài liệu pilot Gate 3 | ✅ Done | [docs/pilot/](docs/pilot/README.md): runbook, giấy đồng ý, kịch bản 4 nhiệm vụ, phiếu feedback, bảng kết quả và lỗi. | – |
| [Trần Quốc Tuấn Khanh] | Chạy pilot 5 người | 📋 Planned | Kết quả trong [docs/pilot/results.md](docs/pilot/results.md) | – |

---

## [2026-11-25]

Tuần 2 — Đặt xe end-to-end (ngày 3)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Chọn xe theo hạng 4/5/7 chỗ và điểm đón | ✅ Done | PR #38: mỗi dịch vụ (ô tô 4/5/7 chỗ, xe máy) chọn xe riêng, gần điểm đón thật nhất và còn đủ pin; báo giá tối đa 4 phương án (REST 1.10.0, migration 009); bật CAR5/CAR7 với giá demo; snapshot chuyến ghi tên xe và tài xế; voice hỏi lại hạng ghế khi khách chỉ nói "ô tô". | – |
| [Trần Quốc Tuấn Khanh] | Màn quét xe mô phỏng thời gian tìm xe | ✅ Done | PR #39: C5.5a "Đang tìm xe" giữ tối thiểu 4 giây tính từ lúc bấm đặt rồi mới hiện xe ở C5.5b; unit test với đồng hồ giả, e2e luồng đặt xe đạt. | – |

---

## [2026-11-24]

Tuần 2 — Đặt xe end-to-end (ngày 2)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Cả nhóm | Nộp Gate 2 | ✅ Done | Gate 2 được đánh giá hoàn thành. Bộ nộp: [sơ đồ kiến trúc MVP](docs/history/gate2/architecture-diagram.png) và [sơ đồ chi tiết](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/5ed13c214ae61c7edc8d217297a892258fb2c1b6/docs/architecture/overview.md), [eval Gate 2](eval/gate2/README.md), [bản ghi demo MVP](presentation/README.md), [README](README.md), WORKLOG, [JOURNAL](JOURNAL.md#cập-nhật-24112026--kết-quả-gate-2), `project_management.xlsx`. | – |
| [Phạm Trấn Quốc] | Bản đồ VietMap và đăng nhập OTP email | ✅ Done | PR #35: VietMap Autocomplete, Place, Reverse và Route v4 thay Mapbox/Valhalla cho cả ô tô và xe máy; OTP email (Redis, SMTP) và phiên web khôi phục sau F5; REST 1.9.0, migration 006–007. [Runbook VietMap](docs/project/vietmap/RUNBOOK.md) · [Runbook OTP](docs/project/otp-auth/RUNBOOK.md). | – |
| [Phạm Trấn Quốc] + Codex/Sol | Rà soát deliverables trước pilot | ✅ Done | Quốc cùng Codex/Sol đối chiếu checklist của BTC, phân biệt kiến trúc main với phần tích hợp trên Quoosc, bổ sung [pitch deck](presentation/pitch_deck.pptx) và [bảng bằng chứng Gate 3](eval/results/report.md). Video MVP và kết quả voice Gate 2 được giữ làm bằng chứng lịch sử. Pilot, URL production và báo cáo chi phí trên bản phát hành còn chờ đo thực tế. | – |
| [Trần Quốc Tuấn Khanh] | Tài liệu theo VietMap và dataset đội xe điện | ✅ Done | PR #36: sơ đồ kiến trúc, ARCHITECTURE, README và hướng dẫn tích hợp theo VietMap; `project_management.xlsx` ghi kết quả Gate 2 và T-023. Dataset 48 xe điện mô phỏng tại Hà Nội (VinFast Minio/Herio/Nerio/Limo Green, Feliz S, Evo Grand) có nguồn thông số. [Dataset](src/gsm/seed_data/fleet/README.md). | – |
| [Trần Quốc Tuấn Khanh] | Nạp dataset đội xe vào DB | ✅ Done | PR #37: migration 008 thêm mẫu xe, dịch vụ, nhãn, tài xế, % pin, tọa độ cho `fleet_vehicles`; seed đọc dataset thay 8 xe `SIM-FLEET-*`; test PostgreSQL tính kỳ vọng từ dataset. | – |

---

## [2026-11-23]

Tuần 2 — Đặt xe end-to-end (ngày 1)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Hồ Nguyễn Minh Sang] | Sơ đồ kiến trúc MVP | ✅ Done | Thêm [ảnh sơ đồ MVP](docs/history/gate2/architecture-diagram.png); sơ đồ chi tiết chuyển sang [docs/architecture/overview.md](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/5ed13c214ae61c7edc8d217297a892258fb2c1b6/docs/architecture/overview.md); sửa link trong README và ARCHITECTURE. | – |
| [Trần Quốc Tuấn Khanh] | Audio eval và đồng bộ tài liệu voice | ✅ Done | PR #33: 12 file MP3 cho 13 lượt nói vào [eval/gate2/audio](eval/gate2/audio/), độ dài khớp log. Sơ đồ chi tiết mô tả voice đã tích hợp (`/api/v1/voice-stream`, Google STT/TTS, Groq, `VoiceBookingGraph`) và sửa 6 link hỏng. README thêm link Eval và Demo. | – |

---

## [2026-11-22]

Hạn nộp Gate 2

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Codex | Tích hợp voice agent và turn-taking | Hoàn thành local | Hợp nhất PR #29 vào `feature/voice-agent-flow`. Kiểm Chrome và PostgreSQL QA với provider fixture cho xác nhận tuyến, ngắt lời, ACK và một booking mỗi ca. Bằng chứng live cần đo lại trên bản tích hợp. [Bàn giao](docs/project/BE_HANDOFF.md#tích-hợp-voice-agent-với-pr-29--22112026). | – |
| [Hồ Nguyễn Minh Sang] | Tích hợp voice vào `main` | ✅ Done | PR #31 (`feature/voice-agent-flow`) và #32 (`develop` → `main`): voice đặt xe dùng chung backend với web, xác nhận đồng ý bằng giọng, trace từng lượt, voice inspector, [bản ghi demo MVP](presentation/README.md). | – |
| [Trần Quốc Tuấn Khanh] | Tài liệu và bằng chứng Gate 2 | ✅ Done | PR #29: README, sơ đồ kiến trúc, WORKLOG xếp mới nhất lên trên, `project_management.xlsx`. PR #30: [eval Gate 2](eval/gate2/README.md) 5 ca voice và chỉ số STT/NLU, JOURNAL tuần 1. | – |
| [Phạm Trấn Quốc] | Quay về màn đặt xe | ✅ Done | Thêm Đặt chuyến mới ở C5.5b/C6 và cho logo khách đóng phiên hiện tại để trở về C1. [Bàn giao và kiểm thử](docs/project/FE_HANDOFF.md). | – |
| [Phạm Trấn Quốc] + Sol | Đăng nhập OTP và chuyển động Movie Booking | ✅ Done | Sol tái hiện 429 khi yêu cầu OTP liên tiếp và kiểm đăng nhập qua Firebase Auth Emulator từ Chromium trên 5173. Form báo thời gian chờ và xử lý focus qua A1/A2. Bé Xanh chuyển lên góc trên phải. Port variants, spring, disclosure, loading và cuộn từ Movie Booking vào frontend GSM-08. [Bàn giao và bằng chứng](docs/project/FE_HANDOFF.md). | – |
| [Phạm Trấn Quốc] + Sol | Màn khách gọi xe và lập hành trình | ✅ Done | Sol cập nhật C1–C3 theo source desktop Figma, nối bản đồ và đọc tuyến theo revision, giữ phiên thoại khi nhập tay và gom đối soát booking vào một dialog. REST 1.6.0 thêm gợi ý địa chỉ, cập nhật nháp và xem tuyến. [FE handoff](docs/project/FE_HANDOFF.md) · [BE handoff](docs/project/BE_HANDOFF.md). | – |

---

## [2026-11-20]

Tuần 1 — Nền móng (ngày 6)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Mentor | Review desktop | ✅ Done | Mentor đối chiếu 12 frame sáng/tối với export và chạy lại 84/84 unit/component. Đã thu gọn tài liệu và evidence về [bộ ảnh desktop hiện hành](docs/project/FE_DESKTOP_CORRECTIONS_REVIEW.md). Quốc còn duyệt các chênh lệch bố cục. Kết quả dịch vụ thật theo [bàn giao FE](docs/project/FE_HANDOFF.md). | – |

---

## [2026-11-19]

Tuần 1 — Nền móng (ngày 5)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Phạm Trấn Quốc] + Sol | Voice, handoff và desktop | ✅ Done | Sol giữ điều khiển thoại xuyên các bước xác nhận, đồng bộ ứng viên theo revision, duy trì theo dõi hàng chờ khi host thoại tắt và gộp hội thoại phân trang với các lượt live. [Kiểm thử, ảnh và các đầu nối](docs/project/FE_HANDOFF.md). | – |
| [Phạm Trấn Quốc] | Correction desktop | ✅ Done | Tách seed và vai trò demo sang `/dev/login`, sửa bố cục 12 frame và kiểm mã chuyến xuyên từ C55b sang C6 sau một POST. Ghi lại ảnh Figma, ảnh sản phẩm, overlay, số đo và kết quả Chromium/HTTP/PostgreSQL/WebSocket trong [review sau correction](docs/project/FE_DESKTOP_CORRECTIONS_REVIEW.md). | – |
| [Phạm Trấn Quốc] + Terra | Desktop Figma và tích hợp FE 1.4 | ✅ Done | Quốc/Terra triển khai các màn khách và tổng đài viên, OTP, lịch sử và chi tiết theo booking ID, radar khi POST chờ, cùng adapter WSS theo wire 1.0. Chromium đã chạy với Auth Emulator, REST/FastAPI/PostgreSQL và fixture thoại. Ảnh desktop sáng/tối, sai khác khi port và các điểm nối kế tiếp nằm ở [review desktop hiện hành](docs/project/FE_DESKTOP_CORRECTIONS_REVIEW.md) và [FE handoff](docs/project/FE_HANDOFF.md). | – |

---

## [2026-11-18]

Tuần 1 — Nền móng (ngày 4)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Agent/PM: nối LLM + prompt v0 vào pipeline của Voice; test hội thoại chào hỏi | 📋 Planned | Agent chào và hỏi nhu cầu bằng giọng | ~2h |
| [Hồ Nguyễn Minh Sang] | Voice: cấu hình VAD; log timestamp từng chặng (VAD, ASR, LLM first token, TTS first audio) | 📋 Planned | Log độ trễ từng lượt | ~2h |
| [Phạm Trấn Quốc] | Platform: endpoint `geocode_address` (bảng địa chỉ giả lập) và `get_fare_estimate` | 📋 Planned | 2 endpoint + unit test | ~2h |
| [Hà Phan Đại Dương] | Data/RAG & QA: thu âm 100 địa chỉ test (giọng Bắc, Nam), có tiếng ồn đường phố | 📋 Planned | 100 file audio + nhãn | ~2h |
| [Phạm Trấn Quốc] | Nền backend và OTP | ✅ Done | Quốc chuyển trọng tâm sang backend trước đợt refactor UI. REST 1.3.0 bổ sung đăng nhập điện thoại qua Firebase Auth Emulator, phân vai từ PostgreSQL migration 004 và tra mã chuyến theo chủ sở hữu. Có 8 tool nghiệp vụ cho voice host. Mỗi API trong số 31 operation nghiệp vụ đã trả 2xx qua Swagger ở ít nhất một cấu hình thử. Bộ kiểm thử PostgreSQL có 121 ca pass. Xem [BE_HANDOFF](docs/project/BE_HANDOFF.md) để đối chiếu các ca tổng hợp với các tích hợp thật còn mở. | – |
| [Phạm Trấn Quốc] + Mentor | Chốt lại phạm vi đặt xe | ✅ Done | Quốc duyệt booking mới trả mã và CONFIRMED ngay. Mentor rà soát source và baseline, giao task Sol và đặt task Terra sau review backend. Thay đổi lượt này là tài liệu. [Kết quả bàn giao và cấu hình](docs/project/BE_HANDOFF.md). | – |

**Tổng kết ngày:** Mục tiêu ngày: agent nói chuyện được bằng giọng và có log độ trễ.

---

## [2026-11-17]

Tuần 1 — Nền móng (ngày 3)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Agent/PM: thiết kế state hội thoại + JSON Schema cho 8 tool | 📋 Planned | `agent/tools/schemas.py` | ~2h |
| [Hồ Nguyễn Minh Sang] | Voice: dựng pipeline ASR → LLM → TTS chạy local qua WebRTC (echo test) | 📋 Planned | Nói vào mic, nghe được phản hồi | ~2h |
| [Phạm Trấn Quốc] | Platform: khởi tạo FastAPI mock backend, `docker-compose.yml`, seed DB (khách, tài xế, xe, chuyến) | 📋 Planned | `backend/` chạy được bằng docker | ~2h |
| [Hà Phan Đại Dương] | Data/RAG & QA: soạn `policies.md`, `promotions.json`, `faq.csv` (60 cặp hỏi–đáp) | 📋 Planned | Đủ 5 file dữ liệu demo | ~2h |
| [Phạm Trấn Quốc] + Sol | Triển khai Google/nonvoice | ✅ Done | Quốc cùng trợ lý BE hoàn thành B1–B8 trên Quoosc, không commit/push. 29 operations, Google adapter, GPS/SELF–OTHER, migration 003, car/bike policies/route/worker, consent/replay/history/handoff và docs đồng bộ. 116 tests trên PostgreSQL 18.6 pass; lint/contract/doc checks pass; Chromium REST/DB thật với Google wire fixture: 6 scenarios, 0 failures. Source/config FE giữ nguyên (182 hashes). Google live/key/retention approval và voice vẫn pending; Docker engine không có, chưa chạy container verification mới. Chi tiết [BE_HANDOFF](docs/project/BE_HANDOFF.md), biên bản kiểm ngày 17/11 (mốc lịch sử). | – |
| [Phạm Trấn Quốc] + Terra | FE Google/nonvoice | ✅ Done | Quốc cùng Terra triển khai F1–F8: GPS candidate, SELF/OTHER, Google Maps projection và hai nhóm xe, consent/recovery, context operator; giữ backend và contract. FE check 76 tests/typecheck/lint/build; Chromium demo 74/74, HTTP harness 19/19 và ca GPS mở rộng pass. FE–FastAPI/PostgreSQL với provider fixture: 8 kịch bản/0 lỗi. Google thật, voice, zoom trình duyệt thực và screen reader còn pending. Xem [FE_HANDOFF](docs/project/FE_HANDOFF.md) và biên bản UI ngày 17/11 (mốc lịch sử). Không commit/push/merge/deploy. | – |

**Tổng kết ngày:** Mục tiêu ngày: pipeline voice chạy local, mock backend khởi động được, đủ dữ liệu demo.

---

## [2026-11-16]

Tuần 1 — Nền móng (ngày 2)

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Agent/PM: tạo GitHub Project board, chuyển 12 user story trong PRD thành issue; viết prompt hệ thống v0 (persona, xưng hô, quy tắc nói qua điện thoại) | 🔄 WIP | Board + 12 issue; `prompts/system_vi.md` v0 | ~2h |
| [Hồ Nguyễn Minh Sang] | Voice: thử nhanh 2–3 dịch vụ ASR & TTS tiếng Việt; chọn framework Pipecat hay LiveKit Agents | 🔄 WIP | Bảng so sánh chất lượng/độ trễ/giá, quyết định stack | ~2h |
| [Phạm Trấn Quốc] | Platform: tạo repo, branch protection cho `main`, secret scanning, `.env.example`, PR template có mục AI usage | 🔄 WIP | Repo sẵn sàng, mọi người clone được | ~2h |
| [Hà Phan Đại Dương] | Data/RAG & QA: soạn `services.md` (loại xe, khu vực) và `fare_table.csv` (dữ liệu demo) | 🔄 WIP | 2 file dữ liệu demo | ~2h |

**Tổng kết ngày:** Mục tiêu ngày: chốt stack voice, có repo + board, bắt đầu bộ dữ liệu demo.

### Bổ sung kết quả setup tài liệu trong ngày 16/11/2026

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Phạm Trấn Quốc + Sol | Đồng bộ FE/BE pack release 1.1.0, context, spec, contracts và instructions theo source tại c2942b2 | ✅ Done | báo cáo setup 16/11 (mốc lịch sử), [project index](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/123938560b97518e614c0b5f915ae9653fd37775/docs/project/README.md); checks tài liệu được ghi trong báo cáo | Chưa đo |

Kết quả này chỉ ghi nhận setup tài liệu. Coding FE/BE, voice live và evidence Gate 2 được theo dõi ở sprint/handoff riêng.

---

## [2026-11-14]

Tuần 1 — Nền móng & "Hello voice" (ngày 1)<br>
Mentor Duty 2 - Chốt đề tài<br>
Bắt đầu xây dựng kiến trúc hệ thống

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Agent/PM: chốt đề tài GSM-08; soạn bộ tài liệu Build Phase (kế hoạch 4 tuần, kiến trúc, Brief, PRD, UI Flow, Repo & AI Log); chốt nhóm 4 người và phân vai | ✅ Done | [Tài liệu Build Phase](https://claude.ai/artifact/WMGCdoL127PsK2DZ4acXqw) | – |
| [Hồ Nguyễn Minh Sang] | Voice: nhận vai, đọc tài liệu kiến trúc + ngân sách độ trễ | 🔄 WIP | [cập nhật] | – |
| [Phạm Trấn Quốc] | Platform: nhận vai, đọc tài liệu Repo & AI Log | 🔄 WIP | [cập nhật] | – |
| [Hà Phan Đại Dương] | Data/RAG & QA: nhận vai, đọc mục Dữ liệu & Knowledge base | 🔄 WIP | [cập nhật] | – |

**Tổng kết ngày:** Đã chốt đề tài và hoàn tất bộ tài liệu thiết kế (Brief, PRD, UI Flow, kiến trúc, repo setup); các thành viên nhận vai và bắt đầu tuần 1.

---

## [2026-11-11]

Mentor Duty 1 - Thông báo đề tài

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Trần Quốc Tuấn Khanh] | Họp team chọn đề tài | ✅ Done | Đã chốt được đề tài | 2h |
| [Hồ Nguyễn Minh Sang] | Họp team chọn đề tài | ✅ Done | Đã chốt được đề tài | 2h |
| [Phạm Trấn Quốc] | Họp team chọn đề tài | ✅ Done | Đã chốt được đề tài | 2h |
| [Hà Phan Đại Dương] | Họp team chọn đề tài | ✅ Done | Đã chốt được đề tài | 2h |

**Tổng kết ngày:** Nhóm đã hoàn tất buổi họp thống nhất, chốt đề tài trọng tâm và phân công nhiệm vụ chi tiết cho từng thành viên. Toàn đội sẵn sàng bước vào giai đoạn triển khai nghiên cứu và xây dựng sản phẩm theo đúng tiến độ kế hoạch đề ra.

---

<!-- Format: copy block trên cho mỗi ngày làm việc -->
<!--
## [YYYY-MM-DD]

Tuần X — [chủ đề tuần] (ngày Y)
[Mentor Duty X - nội dung buổi mentor, nếu có]

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| [Tên] | [Vai: việc cụ thể] | ✅ Done / 🔄 WIP / ❌ Blocked / 📋 Planned | [link/kết quả · mô tả tiến độ · lý do block] | [giờ] |

**Tổng kết ngày:** [1-2 câu về tiến độ chung]
-->

## 25/11/2026 · Tổng đài viên và diễn tập phát hành

O1/O2 dùng REST 1.11.0 trên PostgreSQL để mở lại ca, xem lịch sử, đếm ca trong ngày và lưu ghi chú riêng. Đã kiểm hai nhân viên trên Chromium, VietMap thật với hai loại xe và khởi tạo lại catalog trên Compose production cô lập. [Bàn giao FE](docs/project/FE_HANDOFF.md) · [Bàn giao BE](docs/project/BE_HANDOFF.md) · [Runbook triển khai](docs/project/otp-auth/RUNBOOK.md).

## 01/12/2026 · Đặt xe trong cuộc gọi hỗ trợ

Tổng đài viên chốt tuyến và giá sau khi khách đồng ý bằng lời. Khách xem hành trình và mã chuyến ngay trong ca. Đã kiểm hai vai trò bằng Chromium với FastAPI và PostgreSQL, kiểm bố cục hàng chờ và bàn xử lý ở hai chế độ sáng/tối, rồi cập nhật Docker local cổng 8080 lên REST 1.14.0 và migration 015. [Bàn giao frontend](docs/project/FE_HANDOFF.md) · [Bàn giao backend](docs/project/BE_HANDOFF.md)

## 01/12/2026 · GPS và thao tác của tổng đài viên

H1 và O2 dùng chung điều khiển micro. Hai ô địa chỉ O2 dùng bộ gợi ý của C3. Khách có thể chia sẻ GPS trực tiếp. Nhân viên chọn một địa chỉ từ ghim để dùng làm điểm đón. Kiểm thử hai tài khoản đã đối chiếu chuyến trong lịch sử sau khi đăng nhập lại và xác nhận quyền riêng tư của chi tiết chuyến. Docker local đã cập nhật web và API 1.15.0. [Kết quả và cách chạy](docs/project/FE_HANDOFF.md) · [Hợp đồng theo ca](docs/contracts/apicontract.md#delta-1150--dùng-gps-khách-đã-chia-sẻ-để-tìm-điểm-đón)


### 05/12/2026 — Đặt lại hành trình từ lịch sử

Sửa trạng thái ban đầu của màn lập hành trình khi mở từ chi tiết chuyến. Kiểm Chromium qua API local trên 5173 và 8080 với hai địa chỉ có sẵn và một lần bấm lấy giá mới. Typecheck, lint, 217 kiểm thử frontend và build đạt.
