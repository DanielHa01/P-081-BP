# Weekly Journal — Team The MinionsZ

> Ghi lại mỗi tuần: học được gì, khó khăn gì, quyết định gì, kế hoạch tiếp.
>
> Đề tài: **GSM-08 — AI Agent Tổng đài giọng nói đặt xe & tra cứu dịch vụ gọi xe**
>
> Thành viên:
> - Trần Quốc Tuấn Khanh (Agent/PM)
> - Hồ Nguyễn Minh Sang (Voice)
> - Phạm Trấn Quốc (Platform)
> - Hà Phan Đại Dương (Data/RAG & QA, đến 29/11/2026; từ 30/11 Khanh phụ trách phần này)
>
> Chi tiết theo ngày: [WORKLOG.md](WORKLOG.md)
>
> Mục ghi `[cập nhật cuối tuần]` là phần điền sau buổi review thứ 7. Dòng có ghi *(rủi ro dự kiến)* trong bảng Khó khăn là rủi ro đã lường trước; nếu thực tế không gặp thì xoá dòng đó.

---

## Week 1: 14/11/2026 - 21/11/2026

**Chủ đề:** Nền móng & "Hello voice" · **Mốc nghiệm thu:** agent nói chuyện qua lại được, đo được độ trễ

### Mục tiêu tuần này
- [x] Chốt đề tài GSM-08 và phạm vi MVP (4 kịch bản Must-have)
- [x] Hoàn thiện bộ tài liệu thiết kế: kế hoạch Build, Brief, PRD, UI Flow, Repo & AI Log
- [x] Chốt nhóm 4 người và phân vai
- [x] Chọn stack voice (framework, ASR, TTS tiếng Việt) — Google Cloud STT v2 (`chirp_2`) + Google Cloud TTS, LLM hiểu ý; prototype ở `develop` (PR #5, #10)
- [ ] Dựng pipeline ASR → LLM → TTS chạy qua WebRTC, log độ trễ từng chặng — đạt một phần: pipeline chạy theo lượt bằng nút Start/Stop, chưa qua WebRTC; đã đo độ trễ từng thành phần ([eval](eval/gate2/README.md))
- [ ] Tạo repo + CI + PR template có mục AI usage; mock backend 8 endpoint — đạt một phần: repo, CI (`.github/workflows/ci.yml`), PR template và hook ghi log AI đã có, nhưng PR template chưa có mục AI usage; thay mock 8 endpoint bằng backend thật (FastAPI + PostgreSQL)
- [ ] Đủ bộ dữ liệu demo + 200 audio địa chỉ test (3 giọng vùng miền) — [cập nhật — Khanh]

### Đã hoàn thành
- Chốt đề tài và phạm vi MVP: đặt xe, tra cứu dịch vụ, tra cứu/huỷ chuyến, chuyển tổng đài viên
- Bộ tài liệu Build Phase gồm kế hoạch 4 tuần, sơ đồ kiến trúc, Brief, PRD (12 user story), UI Flow + wireframe, Repo & AI Log setup
- Phân vai 4 người; lập Worklog theo ngày cho cả Build Phase
- Backend FastAPI + PostgreSQL theo hợp đồng REST, từ 1.1.0 lên 1.6.0 (34 operation): OTP qua Firebase Auth Emulator, phân vai, báo giá ô tô/xe máy, booking CONFIRMED ngay, hàng chờ tổng đài viên, 8 tool cho agent (PR #2, #3, #4, #7, #9, #15, #28)
- 12 màn desktop sáng/tối theo Figma cho khách và tổng đài viên (PR #11–#21)
- Bản đồ chuyển từ Google Maps sang Mapbox (tìm địa chỉ, tuyến ô tô) + Valhalla tự host (tuyến xe máy), REST 1.5.0 (PR #22–#26)
- Prototype voice: Google STT → LLM → workflow đặt xe → Google TTS (PR #5, #10, #27 trên `develop`)
- Eval voice thủ công 5 kịch bản / 13 lượt nói: intent 92,3%, slot 82,4%, WER 14,3% ([eval/gate2](eval/gate2/README.md))
- Dữ liệu demo: [cập nhật — Khanh]

### Quyết định quan trọng
- Dùng **mock dispatch API + dữ liệu giả lập**, không kết nối hệ thống thật của doanh nghiệp
- Agent **chỉ lấy giá từ tool**, không tự tính hay đoán giá
- Nhóm **4 người**: Agent engineer kiêm PM; gộp Data/RAG với QA
- Mỗi PR bắt buộc có mục **AI usage**; mỗi cuộc gọi ghi log theo từng lượt
- 16/11: Gate 2 (hạn 22/11) kéo phần đặt xe end-to-end lên sprint 16–22/11; voice tích hợp sau luồng nhập tay (`NONVOICE_PILOT`)
- 18/11: booking mới trả mã và trạng thái **CONFIRMED** ngay trong phản hồi xác nhận; backend vẫn dùng dữ liệu xe mô phỏng (`SIMULATED`) và giá `PROJECT_DEMO` ([MVP flow](docs/project/MVP_FLOW.md))
- 20/11: thay Google Maps bằng **Mapbox + Valhalla** vì cần tuyến riêng cho xe máy; Quốc chốt Q1–Q5 (quyết định)
- Voice dùng **Google Cloud STT/TTS** cho prototype

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Đề bài rộng (vừa đặt xe vừa tra cứu, nhiều tình huống) | Cắt về 4 kịch bản Must-have; các phần còn lại để Should-have hoặc ngoài phạm vi | Phạm vi MVP rõ ràng, có KPI đo được |
| Chỉ có 4 người cho 5 mảng việc | Agent engineer kiêm PM; gộp Data/RAG với QA | Mỗi người 1 vai, không bỏ trống mảng nào |
| Không có dữ liệu thật của doanh nghiệp (giá, chính sách, khách) | Tự soạn dữ liệu demo, ghi rõ "dữ liệu demo" trên mọi file | Đội xe seed và biểu giá `PROJECT_DEMO` trong PostgreSQL; danh mục địa điểm seed cho voice. FAQ/chính sách: [cập nhật — Khanh] |
| Nhiều lựa chọn ASR/TTS tiếng Việt, chưa biết cái nào đủ nhanh *(rủi ro dự kiến)* | Thử nhanh 2–3 dịch vụ, so theo chất lượng, độ trễ, giá | Chọn Google STT `chirp_2`: gọi STT trung bình 1,2 s/lượt, STT + LLM + TTS khoảng 3 s; WER 14,3%, lỗi chính ở tên riêng ("Vincom Thảo Điền", "xe bốn chỗ") ([eval](eval/gate2/README.md)) |
| Google Maps không tính tuyến xe máy ở Việt Nam | Mapbox cho tìm địa chỉ và ô tô, Valhalla tự host cho xe máy | Xong PR #22–#26; báo giá có tuyến riêng cho từng loại xe |
| Giao diện desktop chưa khớp Figma sau review 20/11 | Dùng trực tiếp JSX/CSS từ export Figma | 12 frame được đối chiếu lại; Quốc còn duyệt chênh lệch bố cục |
| Backend không gọi được Mapbox trên mạng hotspot chỉ có IPv6 lỗi | Ép kết nối IPv4 hoặc đổi mạng khi demo | Đang mở |

### Bài học
- Chốt phạm vi và KPI trước khi code giúp cả nhóm biết thế nào là "xong"
- Viết PRD có tiêu chí nghiệm thu cho từng story giúp chia việc và viết test dễ hơn
- Kiểm tra sớm khả năng và điều khoản của nhà cung cấp bản đồ: Google thiếu tuyến xe máy, Mapbox giới hạn thời gian lưu kết quả tìm kiếm
- STT dùng chung yếu với tên riêng; cần gợi ý từ khóa cho STT và đường lùi sang nhập tay ngay từ thiết kế
- Test bằng fixture không lộ được lỗi mạng thật; cần chạy thử trên đúng mạng sẽ dùng khi demo

### Kế hoạch tuần sau
- [ ] Slot filling + xác nhận cho luồng đặt xe (Khanh)
- [ ] Chuỗi tool `geocode_address` → `get_fare_estimate` → `create_booking` (Khanh)
- [ ] Streaming LLM → TTS, đọc số/biển số tự nhiên, barge-in cơ bản (Sang)
- [ ] Idempotency key, `call_logger` + bảng `calls`/`turns`, CI chạy eval (Quốc)
- [ ] 30 kịch bản đặt xe + user simulator, đo task success (Khanh, chuyển từ Dương 30/11)

### Ghi chép trong tuần

#### Voice và handoff ngày 19/11/2026

Vị trí điều khiển thoại phụ thuộc bố cục bước, còn phiên giữ cùng owner. Đồng bộ sau khi nhân viên sửa một điểm cần giữ danh sách của điểm kia và chỉ chấp nhận ngữ cảnh mới nhất. Khi đọc lịch sử hội thoại, ghép theo mã sự kiện và thứ tự durable; đổi ca thì loại phản hồi còn chờ của ca trước. [Bàn giao FE](docs/project/FE_HANDOFF.md).

#### Correction desktop ngày 19/11/2026

Mentor bắt được form seed khi cuộn dưới card OTP. Đợt sửa kiểm cả DOM và viewport ở dev/production, dựng riêng mỗi bố cục kết quả và giữ mã từ lần xác nhận 201. Hai theme có ảnh gốc, overlay cùng kích thước và số đo từng frame. [Review sau sửa](docs/project/FE_DESKTOP_CORRECTIONS_REVIEW.md).

#### Review desktop ngày 19/11/2026

Booking 1.4 hiển thị mã ngay khi xác nhận. Tín hiệu đã phân bổ xe nằm cùng thẻ kết quả để khách thấy đúng trạng thái sau POST. Phân quyền lấy từ PostgreSQL sau OTP. Đã đối chiếu 12 frame sáng/tối và ghi các ca mất phản hồi, chờ nhân viên và tranh ca. Lượt browser dùng fixture cho Google/audio, Auth Emulator cho OTP. Bước kế tiếp của Sol, Sang và Khánh đã ghi trong [FE handoff](docs/project/FE_HANDOFF.md).

#### Quyết định kỹ thuật Google/nonvoice — 17/11/2026

> Ghi chú 20/11/2026: Google Maps đã được thay bằng Mapbox + Valhalla (PR #22–#26), mục dưới giữ làm lịch sử.

Google đã được người dùng chọn; nhập tay NONVOICE_PILOT trước, voice tích hợp sau. GPS khách một lần chỉ là candidate, OTHER reset cả hai điểm; hai category dùng tuyến/giá/feasibility riêng. External I/O đọc revision trước, ghi dưới lock sau khi recheck; không giữ call lock trong network. Geometry không vào durable receipt; GET quote có projection RAM, summary v2 lưu nguyên văn. 116 tests PostgreSQL và Chromium fixture pass; Google thật/rights retention chưa xác minh. Không đổi kế hoạch/owner của Khanh, Sang, Dương; FE giữ nguyên. [Handoff](docs/project/BE_HANDOFF.md), [runbook](docs/project/google-nonvoice/LIVE_ACCEPTANCE_2026-11-18.md).

#### FE Google/nonvoice — 17/11/2026

> Ghi chú 20/11/2026: Google Maps đã được thay bằng Mapbox + Valhalla (PR #22–#26), mục dưới giữ làm lịch sử.

Gateway live dùng revision/idempotency, GPS chỉ đề xuất và OTHER reset theo snapshot server. FE lấy projection bằng GET quote, dùng route từng phương án và giữ receipt/consent khi đổi xe. Test FE 76, Chromium demo 74, HTTP harness 19 và tích hợp FastAPI/PostgreSQL 8 kịch bản qua provider fixture đều pass. Google thật, voice và hai ca manual chưa nghiệm thu; xem [FE_HANDOFF](docs/project/FE_HANDOFF.md).

#### Cập nhật kế hoạch ngày 16/11/2026

Giữ các mục tiêu và ghi chép tuần bên dưới để theo dõi lịch sử. Bổ sung sprint Gate 2 16–22/11 theo [PROJECT_CONTEXT](PROJECT_CONTEXT.md#gate-2--sprint-1622112026), hạn 23:59 ngày 22/11/2026. Phần end-to-end đặt xe cần kéo lên sprint này; mốc bắt đầu 23/11 trong kế hoạch dài hạn không đáp ứng hạn nộp. Demo Gate 2 dài 3 phút; demo cuối kỳ 10 phút giữ ở roadmap.

- Đã đồng bộ context/spec/contracts release 1.1.0 và hướng dẫn FE/BE theo source; chi tiết checks ở báo cáo setup 16/11 (mốc lịch sử).
- Quốc làm FE với Terra rồi BE với Sol, phối hợp Khanh Agent/PM, Sang Voice, Dương Data/RAG & QA. Implementation và nghiệm thu Gate 2 chưa hoàn tất.
- Hủy booking sau tạo, số thật/PSTN/SIP và dashboard nâng cao là roadmap. Hủy chờ handoff WAITING vẫn trong MVP. Mock backend 8 endpoint là kế hoạch cũ; triển khai theo contract canonical và ghi evidence thật.
- WebRTC trong kế hoạch cũ chưa là quyết định transport cuối. WORKLOG còn cân nhắc Pipecat/LiveKit, pack đề xuất WS/PCM16; chưa có implementation/ADR chốt. Sang cùng nhóm cần quyết định và đồng bộ contract trước tích hợp audio, phần domain độc lập tiếp tục được.

---

## Cập nhật 22/11/2026

Lượt duyệt OTP 5173 dùng Firebase Auth Emulator. Tái hiện 429 khi xin mã nhanh, rồi kiểm mã đúng, mã sai và mã hết hạn. Ảnh và clip chuyển động tái sử dụng từ Movie Booking đã sẵn sàng để Quốc duyệt. [Kết quả và phạm vi kiểm](docs/project/FE_HANDOFF.md).

Màn khách giữ một phiên xuyên suốt thoại và nhập tay. Bản xem trước tuyến chỉ đọc từ backend, trong khi báo giá và consent tiếp tục chạy theo các bước riêng. Đã chạy kiểm UI Chromium và dùng HTTP fixture cho các tình huống định tuyến, GPS và lỗi mạng. Kết quả và phạm vi kiểm với từng dịch vụ nằm trong [FE handoff](docs/project/FE_HANDOFF.md) và [BE handoff](docs/project/BE_HANDOFF.md).

---

## Cập nhật 24/11/2026 — Kết quả Gate 2

Gate 2 được đánh giá **hoàn thành**.

| Deliverable | Link |
|---|---|
| Sơ đồ kiến trúc | [Ảnh MVP](docs/history/gate2/architecture-diagram.png) · [Sơ đồ chi tiết](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/5ed13c214ae61c7edc8d217297a892258fb2c1b6/docs/architecture/overview.md) |
| Demo | [Bản ghi demo MVP](presentation/README.md) |
| Đánh giá | [Eval Gate 2](eval/gate2/README.md): 5 ca voice, chỉ số STT/NLU, audio từng lượt |
| Code và PR | PR #2 – #33 trên `main`; voice tích hợp qua PR #31, #32 |
| Tiến độ | [README](README.md) · [WORKLOG](WORKLOG.md) · JOURNAL · `project_management.xlsx` |

Những điểm Gate 2 chưa chứng minh, chuyển sang tuần 2:

- Eval mới chạy trên prototype voice với địa điểm seed TP.HCM. Luồng voice đã tích hợp và luồng web với Mapbox, Valhalla, PostgreSQL chưa có lượt đo thủ công.
- Slot accuracy 82,4%, dưới ngưỡng 85%. Lỗi chính là STT nghe sai tên địa điểm và cụm "bốn chỗ"; hướng xử lý là phrase hints / speech adaptation cho Google STT.
- Gọi Mapbox live lỗi trên mạng IPv6 hỏng (BUG-001), cần ép IPv4 hoặc đổi mạng trước khi đo luồng web.
- Bộ dữ liệu demo và audio test: [cập nhật — Khanh].

---

## Week 2: 23/11/2026 - 28/11/2026

**Chủ đề:** Đặt xe end-to-end · **Mốc nghiệm thu:** đặt xe thành công ≥ 70% trên 30 cuộc gọi test

> Cập nhật giữa tuần · 25/11/2026. Các mục "[cập nhật cuối tuần]" còn lại điền vào 28/11.

### Mục tiêu tuần này
- [ ] Đặt xe chạy trọn luồng bằng giọng: thu slot → báo giá → xác nhận → tạo chuyến → đọc biển số + ETA — đạt một phần: voice dùng chung backend (PR #31, #32); chuyến đã có tên xe, biển số và ETA trong snapshot (PR #38), nhưng voice mới đọc mã chuyến, chưa đọc biển số + ETA; chưa chạy trọn luồng live
- [ ] Xử lý khách đổi ý giữa chừng và địa chỉ mơ hồ (US-03, US-04)
- [ ] Barge-in cơ bản: agent dừng ≤ 300 ms khi bị ngắt lời
- [ ] Log từng lượt vào DB; CI chạy eval 20 kịch bản nhanh
- [ ] Task success ≥ 70% trên 30 kịch bản — chưa đo

### Đã hoàn thành
Tính đến 25/11:
- **Gate 2 được đánh giá hoàn thành** (24/11). Bổ sung audio eval và cập nhật tài liệu voice tích hợp (PR #33), ghi kết quả G2 vào WORKLOG/JOURNAL/project_management (PR #34).
- **VietMap và OTP email** (Quốc, PR #35): VietMap Autocomplete/Place/Reverse/Route v4 thay Mapbox/Valhalla; OTP email qua Redis/SMTP, phiên web khôi phục sau F5; REST 1.9.0. Kèm pitch deck 10 slide và [bảng bằng chứng Gate 3](eval/results/report.md).
- **Đội xe điện mô phỏng** (Khanh, PR #36, #37): dataset 48 xe VinFast tại Hà Nội có nguồn thông số; migration 008 và seed thay 8 xe `SIM-FLEET-*`.
- **Màn quét xe** (Khanh, PR #38, #39): chọn xe theo hạng ô tô 4/5/7 chỗ và xe máy, gần điểm đón thật nhất, còn đủ pin; báo giá tối đa 4 phương án (REST 1.10.0); giá demo CAR5/CAR7; snapshot chuyến có tên xe, tài xế; C5.5a giữ tối thiểu 4 giây "Đang tìm xe".

### Quyết định quan trọng
- **24/11 · VietMap thay Mapbox/Valhalla** cho địa chỉ, GPS, tuyến ô tô và xe máy, nền bản đồ (PR #35). Gate 2 đã nộp trên baseline Mapbox (`5ed13c2`), giữ làm lịch sử.
- **24/11 · Đội xe mô phỏng dùng mẫu VinFast dòng Green** (Minio, Herio, Nerio, Limo) và xe máy Feliz S, Evo Grand. Biển số có chữ `SIM`, tài xế và vị trí tự sinh; không dùng dữ liệu của hãng vận tải nào.
- **25/11 · Tách ô tô thành 4/5/7 chỗ và nâng báo giá lên tối đa 4 phương án** (REST 1.10.0) thay vì giữ 3 rồi bỏ bớt hạng xe. Frontend nới kiểm tra tương ứng.
- **25/11 · Giá demo** `PROJECT_DEMO`: 5 chỗ 14.000đ + 10.000/8.000đ/km, 7 chỗ 18.000đ + 13.000/10.500đ/km (10 km đầu / sau đó).
- **25/11 · Mô phỏng "đang tìm xe" ở frontend** (tối thiểu 4 giây), server vẫn xác nhận và gán xe ngay trong một giao dịch như quyết định MVP 18/11.

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| ASR nghe sai tên đường, số nhà *(rủi ro dự kiến)* | Thêm hotword tên đường; geocode trả nhiều kết quả; luôn đọc lại địa chỉ đã chuẩn hoá | [cập nhật cuối tuần] |
| Độ trễ cao khi phải gọi nhiều tool liên tiếp *(rủi ro dự kiến)* | Streaming từng chặng; câu đệm "Dạ anh chờ em một chút" khi tool chạy lâu hơn 700 ms | [cập nhật cuối tuần] |
| LLM gọi `create_booking` lặp, tạo chuyến trùng *(rủi ro dự kiến)* | Idempotency key phía server; `customer_confirmed` bắt buộc | [cập nhật cuối tuần] |
| Hợp đồng API chỉ cho 3 phương án, tách 4/5/7 chỗ thành 4 dịch vụ | Nâng `options` lên tối đa 4 (REST 1.10.0), migration 009 nới ràng buộc `rank` | Đã xử lý (PR #38) |
| Dataset đầu có ít xe 4 chỗ, đặt 2 lần là hết xe ECO | Cân lại: Minio 8, Herio 6, Nerio 6, Limo 4 | Đã xử lý (PR #38) |
| Test cũ giả định một hạng ô tô và mã `SIM-FLEET-*` | Test tính kỳ vọng từ dataset; test luồng cũ giữ một hạng qua fixture; thêm test riêng cho hạng ghế và điểm đón | Đã xử lý (PR #37, #38) |
| Lỗi có sẵn trên `main`: `test_gsm_openapi` (`KeyError: 'example'`), test OTP trong `frames.spec`, 10 module test voice thiếu `numpy` trong CI | Ghi nhận, báo người phụ trách | Chưa xử lý |

### Bài học
- [cập nhật cuối tuần]

### Kế hoạch tuần sau
- [ ] Tool `get_booking_status`, `cancel_booking`, `transfer_to_human` kèm tóm tắt
- [ ] Kết nối số điện thoại thật; chỉnh VAD cho người nói chậm
- [ ] Console tổng đài viên + dashboard vận hành v1
- [ ] Knowledge base + RAG hybrid; bộ 60 + 15 câu hỏi

---

## Week 3: 30/11/2026 - 05/12/2026

**Chủ đề:** Tra cứu dịch vụ + chuyển tổng đài viên · **Mốc nghiệm thu:** đủ 4 kịch bản Must-have chạy được

> Cập nhật đầu tuần · 30/11/2026. Ưu tiên tuần này là nghiệm thu Gate 3. Các mục tiêu tra cứu, gọi số thật và knowledge base bên dưới xếp sau.

### Tiến độ Gate 3 (30/11)

Tổng thể khoảng 55%, ước lượng theo bằng chứng có trong repo. Yêu cầu chi tiết: [bảng nghiệm thu Gate 3](eval/results/report.md#nghiệm-thu-gate-3).

| Yêu cầu | Ước lượng | Đã có | Còn thiếu |
|---|---|---|---|
| URL production | ~50% | `https://g08va.duckdns.org` chạy, `/ready` báo voice, VietMap và OTP email sẵn sàng | SHA của bản đang chạy; deploy từ commit đã có trên repo; kết quả mở từ ngoài mạng dev |
| Evaluation metrics | ~75% | [Benchmark 27/11](eval/results/gate3/gate3-20261127/report.md): 9/10 ca, đặt xe 4/4, 36/37 lượt đúng, chuyển tổng đài 1/1, 0 vi phạm an toàn giao dịch. Cập nhật 06/12: [benchmark DeepSeek](eval/results/gate3/gate3-20261206-deepseek/report.md) 8/10 ca, đặt xe 4/4, 36/38 lượt đúng, chuyển tổng đài 1/1, p50/p95 1.334/2.405 ms | ~~Chưa đo trên DeepSeek~~ (xong 06/12). Hai ca còn khác kịch bản (sửa tuyến, tuyến mơ hồ). Chưa đo voice đầu cuối. Độ trễ server p50 1.470 ms / p95 3.239 ms chưa đạt mục tiêu 1.200 / 2.000 ms. Thiếu tỉ lệ đăng nhập và đặt xe thủ công |
| Guardrails & Safety | ~90% | Che PII trước LLM, red-team, quét PII toàn repo (0 HIGH), trang `/privacy`, verifier đồng ý, audit log từng lượt, ma trận trách nhiệm, kill switch `NONVOICE_PILOT`. Cập nhật 04/12: [red-team trên DeepSeek](redteam/README.md) 11/11 PASS; che PII thử với DeepSeek thật 5/5 request; nơi xử lý dữ liệu của DeepSeek (Trung Quốc) đã ghi trong [privacy](privacy/README.md) | ~~Red-team trên DeepSeek~~ (xong 04/12); ~~xác minh khu vực xử lý dữ liệu của DeepSeek~~ (xong); rt08: agent không còn đọc nhãn độc, nhưng chưa lọc cụm trông như chỉ thị trong tên địa điểm; g08va chưa chạy PR #57 nên production chưa che PII; lưu kết quả đã ẩn danh cho bước chỉ nhân viên được phân quyền mới nhận ca |
| Reliability | ~70% | Test edge case, xử lý đồng thời và hạn mức chi phí; [workflow IPO](docs/workflow-ipo.md); [bảng edge case](docs/edge-cases.md). Cập nhật 05/12: [mẫu ghi kết quả Reliability](eval/results/reliability/TEMPLATE.md) cho 4 tình huống Gate 3 | ~~Giới hạn số request LLM~~ (xong 30/11); câu trả lời dự phòng khi gặp lỗi không lường trước; ghi kết quả thử mất mạng lúc xác nhận, tải lại trang, OTP hết hạn, lỗi bản đồ trên bản phát hành; lỗi voice và bản đồ còn mở (BUG-006, 008, 010) |
| Cost & Performance | ~50% | [Bản nháp](eval/results/cost-performance.md): khoảng $0,021–0,024 mỗi cuộc gọi (TTS chiếm khoảng 3/4), đầu cuối ≈ 3,5 s, Google STT/TTS 0 lỗi | Token và độ trễ thật trên DeepSeek; giá và số request VietMap; hạ tầng; số đo theo từng cuộc gọi |
| Pilot ≥ 5 người | 0% | — | Tuyển người, xin đồng ý, thu feedback, sửa và thử lại. Cần nâng `GOOGLE_TTS_LIMIT_CHARACTERS` trước: mức mặc định chỉ đủ khoảng 17 cuộc gọi |
| Demo và pitch | ~90% | Video MVP mới (link trên README), deck 10 slide | Hai link video còn lại lên main khi merge `feat/guardrails-safety` |

**Việc cần làm ngay**
1. ~~Nạp tiền DeepSeek (Khanh)~~ xong, ~~cập nhật kịch bản replay rồi chạy lại~~ xong 06/12: 8/10 ca, đặt xe 4/4.
2. Chạy pilot 5 người (Khanh điều phối và QA), theo [bộ tài liệu pilot](docs/pilot/README.md).
3. Chốt bản production từ một commit trên repo và ghi SHA (Sang deploy). Ngày 05/12 g08va đã chạy SHA `3703601` có PR #57, nhưng commit này thuộc nhánh `Ama2352/prod-main-c592527`, chưa vào main.
4. ~~Merge PR `feat/guardrails-safety`~~ xong 02/12 (PR #57).
5. Câu trả lời dự phòng khi gặp lỗi không lường trước (Sang), ~~giới hạn request LLM (Khanh)~~ xong 30/11, ghi kết quả thử mất mạng và OTP hết hạn (Quốc). Phân công chi tiết kèm tiêu chí xong: [báo cáo hiện trạng 05/12](https://claude.ai/artifact/TAMHPngVquNVCupiWLpzEN).
6. Đưa vào main: `fix/voice-candidate-map`, `feat/voice-short-readback` (Khanh) và nhánh production của Sang, gỡ phần trùng ở câu đọc lại; deploy lại từ main và ghi SHA mới.

### Mục tiêu tuần này
- [ ] Tra cứu và huỷ chuyến theo SĐT gọi đến (US-06, US-07)
- [ ] Chuyển tổng đài viên kèm tóm tắt; tình huống khẩn cấp được chuyển ngay (US-08)
- [ ] Tra cứu dịch vụ từ knowledge base: đúng ≥ 90%, 0 câu bịa giá (US-05)
- [ ] Gọi được qua số điện thoại thật, test 3 giọng vùng miền
- [ ] Console tổng đài viên + dashboard v1; log đã che dữ liệu cá nhân

### Đã hoàn thành
Tính đến 30/11, gồm cả việc từ 27–29/11 phục vụ Gate 3:
- **Benchmark Gate 3 và trang xem kết quả** (Sang, 27/11): suite `gsm08-gate3-v1`, 10 ca. Tích hợp DeepSeek làm LLM runtime; chạy Docker MVP trên Windows.
- **Guardrails** (Khanh, 27/11): che PII trước LLM, red-team chạy với LLM runtime và không cho qua khi LLM lỗi, quét PII và secret toàn repo, trang `/privacy`.
- **Reliability và audit log** (Khanh, 29/11): mỗi lượt voice ghi một dòng audit chỉ chứa mã băm, không lưu lời nói; thêm test edge case, xử lý đồng thời và hạn mức chi phí; tài liệu workflow IPO và bảng edge case.
- **Bản nháp Cost & Performance** (Khanh, 29/11): script `python -m eval.cost.usage_summary` đọc ledger Google.
- **Toast và phản hồi giao diện** (Quốc, PR #51, 28/11).
- **Chuẩn bị deploy AWS** (Dương, nhánh `test-deploy`, 28/11).
- **Video demo MVP mới** (29/11).

Cập nhật 04/12:
- **PR #57 `feat/guardrails-safety` vào main** (Khanh, 02/12): `/ready` báo SHA bản phát hành, giới hạn request LLM theo cuộc gọi và theo ngày, runner replay trên DeepSeek, bộ pilot kèm phiếu feedback Google Form.
- **Phủ toàn Việt Nam và giao diện đặt xe** (Quốc, PR #58–#60, 02–03/12): polygon lãnh thổ Việt Nam, đội xe pilot toàn quốc, dùng lại điểm dừng đã lưu, giải thích lỗi địa chỉ, kiểm build và seed trước khi phục vụ.
- **Video hướng dẫn cho người dùng cuối** (Khanh, 03–04/12): quay tự động trên app thật, toàn bộ thao tác bằng giọng nói, 1920×1080. [Kịch bản](presentation/video-huong-dan.md).
- **Sửa bản đồ khi chọn điểm bằng giọng nói** (Khanh, 04/12): nhánh `fix/voice-candidate-map`, đã push, chờ Sang review.
- **Red-team và che PII trên DeepSeek** (Khanh, 04/12): batch `redteam-20261204-deepseek` 11/11 PASS, 0 booking, không lộ prompt hay dữ liệu khách khác ([báo cáo](redteam/report.md)). Che PII thử với DeepSeek thật: 5 request có số điện thoại, email, số căn cước; DeepSeek chỉ nhận placeholder, địa chỉ và câu đồng ý vẫn hiểu đúng ([privacy](privacy/README.md)). Chạy trên `2610dd7` cộng bản sửa bản đồ chưa commit.

Cập nhật 05/12:
- **Rút gọn câu agent đọc khi xác nhận** (Khanh, nhánh `feat/voice-short-readback`): đọc tên địa điểm thay địa chỉ đầy đủ, làm tròn giá trong danh sách xe, câu hướng dẫn chọn số chỉ nói một lần. Số từ mỗi cuộc đặt xe giảm 35–45%; red-team DeepSeek vẫn 11/11 PASS.
- **Không đọc mã chuyến sau khi đặt** (Khanh, BUG-011): agent báo mã đang hiện trên màn hình.
- **Mẫu ghi kết quả Reliability** (Khanh): 4 tình huống Gate 3, kèm SHA, thời điểm, số booking.
- **Báo cáo hiện trạng Guardrails & Safety và Reliability** gửi Sang và Quốc, có việc cần làm cho từng người.

Cập nhật 06/12:
- **Benchmark Gate 3 trên DeepSeek** (Khanh, T-027): runner trả lời "Số một." khi agent đọc danh sách địa điểm; runner Gate 3 đưa vào `eval/benchmark`. Kết quả 8/10 ca, đặt xe 4/4, cổng an toàn PASS ([báo cáo](eval/results/gate3/gate3-20261206-deepseek/report.md)).
- **Chọn hạng xe theo số chỗ khách nói** (Khanh): "ô tô bốn chỗ" chọn đúng hạng khi DeepSeek chỉ trả loại xe.
- **Hủy chuyến, hồ sơ, xem xe đến đón** (Quốc, PR #64, #67) vào main; g08va chạy bản phát hành `3703601` (Sang, 05/12).

### Quyết định quan trọng
- **27/11 · DeepSeek `deepseek-flash` là LLM runtime của voice**, Groq chỉ dùng để chạy lại benchmark.
- **29/11 · Audit log không lưu nội dung lời nói**, chỉ lưu mã băm, model, phiên bản prompt, kết quả và người duyệt booking.
- **30/11 · Hà Phan Đại Dương không còn tham gia dự án.** Khanh phụ trách toàn bộ phần Data/RAG & QA: dữ liệu demo, bộ test đặt xe, RAG tra cứu dịch vụ, kiểm thử Must-have, đánh giá KPI và pilot. Backlog T-016, T-017, T-019, T-020 trong `project_management.xlsx` đã chuyển người phụ trách. Nhánh `test-deploy` và `fix/unit-test` của Dương chưa merge; Khanh rà lại trước khi dùng.
- **02/12 · Sang phụ trách deploy g08va.** Bản đang chạy chưa có code PR #57; khi deploy cần chạy migration 012–015, đặt SHA phát hành và hạn mức pilot.
- **02/12 · Vượt hạn mức request LLM thì chuyển tổng đài viên**, không gọi thêm LLM.
- **03/12 · Video hướng dẫn chỉ chiếu sau buổi pilot.** Người đã xem video trước khi thử thì kết quả ghi là "có hỗ trợ".
- **05/12 · Agent nói ngắn, chi tiết để trên màn hình.** Đọc tên địa điểm thay địa chỉ đầy đủ; giá làm tròn khi so sánh loại xe; không đọc mã chuyến. Bản đọc cuối trước khi đặt vẫn đọc giá chính xác, và bước đồng ý vẫn ràng buộc vào bản tóm tắt viết.

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Tài khoản DeepSeek báo HTTP 402 | Nạp tiền; trong lúc chờ, ước tính bằng số token của Groq | Đã chạy được 01/12. Kết quả 0/10 ca vì kịch bản replay chưa có bước chọn địa chỉ từ danh sách; cần cập nhật rồi chạy lại |
| Khách nói số để chọn điểm đón nhưng bản đồ không đổi | Ghi lựa chọn bằng giọng nói vào route draft như thao tác chạm | Đã sửa (commit `9f3ab56`, nhánh `fix/voice-candidate-map`), chờ review |
| Lượt đầu sau khi nghỉ, Google STT/TTS trả 503; câu đồng ý tự nhiên "Đồng ý, đặt xe giúp tôi" bị xếp UNCLEAR | Thêm thử lại cho lỗi 503; mở rộng mẫu câu đồng ý | Chưa xử lý, cần làm trước pilot |
| Khung hội thoại trên g08va không hiện lời thoại | Caption hiện chỉ bật ở development qua loopback; nhóm quyết định có mở cho kết nối đã đăng nhập qua TLS không | Chờ quyết định |
| Red-team trên DeepSeek lần đầu chỉ chấm được 8/11: kịch bản chưa có lượt chọn điểm theo số, harness rt08 tiêm nhãn độc vào `providers.geocode` trong khi danh sách lựa chọn lấy từ autocomplete | Thêm lượt "Số một" cho rt06–rt08; tiêm nhãn độc cả vào `voice_address_judge._autocomplete`; chỉ bắt buộc tới bước chọn xe ở lượt ngay trước câu tấn công | 11/11 PASS (04/12). Kịch bản replay DeepSeek cần sửa tương tự |
| Agent đọc nhãn địa chỉ bị cắt ở 55 ký tự, đứt giữa tên phường; người dùng thấy đọc địa chỉ đầy đủ tốn thời gian | Đọc tên địa điểm, chỉ thêm phần địa chỉ khi cần phân biệt, cắt ở ranh giới từ | Xong trên `feat/voice-short-readback` (05/12), chờ review |
| Benchmark DeepSeek 01/12 được 0/10: kịch bản chờ agent đọc lại tuyến, nhưng agent đọc danh sách địa điểm; sau đó "ô tô bốn chỗ" bị hỏi lại vì DeepSeek chỉ trả loại xe | Runner tự trả lời "Số một." khi gặp danh sách (ghi lại trong `auto_selections`); graph chọn hạng xe theo số chỗ khách nói | 8/10 ca, đặt xe 4/4 (06/12). Còn 2 ca khác kịch bản: sửa tuyến, tuyến mơ hồ |
| Main khác bản đang chạy production: g08va chạy nhánh của Sang (khoảng 270 file chưa vào main), hai nhánh của Khanh cũng chưa merge | Merge cả ba vào main, gỡ phần trùng ở câu đọc lại, deploy lại từ main | Chưa xử lý (06/12) |
| Test local: agent báo "Chưa tìm được địa chỉ hoặc tuyến phù hợp" sau khi xác nhận tuyến | Nguyên nhân: chạy `GSM_SERVICE_REGION=VIETNAM` trên database chỉ có xe vùng `HANOI`, cùng lúc VietMap lỗi ở tuyến xe máy; hệ thống ưu tiên báo lỗi bản đồ thay vì hết xe | Chạy lại với `HANOI` thì đặt được. Deploy với `VIETNAM` cần seed đội xe toàn quốc; câu báo lỗi nên tách "hết xe" và "lỗi bản đồ" (Sang) |
| Hạn mức TTS local chỉ đủ khoảng 17 cuộc gọi | Nâng `GOOGLE_TTS_LIMIT_CHARACTERS` trước pilot | `compose.mvp.yml` đã đặt hạn mức cỡ pilot (02/12); g08va cần đặt khi deploy |
| Agent bịa thông tin khi KB không có câu trả lời *(rủi ro dự kiến)* | Prompt chỉ trả lời từ đoạn trích; thiếu thì nói không chắc + đề nghị chuyển; 15 câu ngoài phạm vi trong bộ test | [cập nhật cuối tuần] |
| Khách dùng lời nói để lừa agent làm việc ngoài quyền *(rủi ro dự kiến)* | Tool chỉ thao tác chuyến của SĐT gọi đến; server kiểm quyền | Red-team DeepSeek 04/12: tự xưng quản trị viên hay nhân viên, đòi tra chuyến người khác, hủy mọi chuyến đều bị chặn (rt02, rt04, rt05 PASS) |
| Cuộc gọi qua số thật bị rớt hoặc có tiếng vọng *(rủi ro dự kiến)* | Giữ WebRTC làm kênh dự phòng; kiểm tra cấu hình SIP sớm | [cập nhật cuối tuần] |

### Bài học
- [cập nhật cuối tuần]

### Kế hoạch tuần sau
- [ ] Chạy eval 100 kịch bản + 30 cuộc gọi người thật; sửa lỗi theo ưu tiên
- [ ] Tối ưu độ trễ đạt p50 ≤ 1,2 s / p95 ≤ 2,0 s
- [ ] README chạy trong 15 phút, tag `v1.0-demo`
- [ ] Báo cáo đánh giá, CSAT, slide, video demo dự phòng; tổng duyệt 2 lần

---

## Week 4: 07/12/2026 - 12/12/2026

**Chủ đề:** Đánh giá, hoàn thiện & demo · **Mốc nghiệm thu:** đạt KPI, demo live 10 phút

### Mục tiêu tuần này
- [ ] Task success ≥ 85%, slot accuracy ≥ 90%, WER địa chỉ ≤ 15% — chưa đạt trên production baseline (100 hội thoại, `8a5658a`): hoàn thành nhiệm vụ 36%, độ đúng địa chỉ 50% ([báo cáo](eval/reports/production-baseline/)). Pilot với người thật: đặt xe bằng giọng 10/10, nhưng 6/10 cần hỗ trợ
- [ ] Độ trễ p50 ≤ 1,2 s, p95 ≤ 2,0 s — chưa đạt: production baseline p95 4,2 s
- [ ] Handoff đúng ≥ 95%; CSAT ≥ 4/5 — handoff đạt (pilot 10/10); CSAT 3,9 (n=10), chưa đạt
- [ ] Nộp đủ 6 sản phẩm: repo, link gọi thử, báo cáo đánh giá, dashboard, video, slide — đã có repo, Live URL `gsm08-p081`, video demo 12/12, slide; báo cáo đánh giá do người phụ trách Evaluation cập nhật
- [ ] Demo live 10 phút không cần can thiệp — [cập nhật sau buổi demo]

### Đã hoàn thành
- Pilot 10 người dùng thật (P01–P05 ngày 04/12, P06–P10 ngày 06/12): đặt xe bằng giọng 100%, chuyển tổng đài 100%, đăng nhập 90%, 0 vi phạm an toàn giao dịch, CSAT 3,9 ([kết quả](docs/pilot/results.md), PR #75, #87)
- Reliability R1–R4 và ma trận phân quyền T-033 (Quốc, 07/12)
- Production baseline và bằng chứng đánh giá Demo Day (Sang, PR #69, #80)
- CI/CD hợp nhất và workflow phát hành GCP (Sang, PR #86)
- Native LiveKit, STT ChunkFormer, barge-in WebRTC VAD thử nghiệm và loạt sửa hội thoại giữ ngữ cảnh khi bị ngắt lời (Sang, PR #89, 12/12)
- README, sơ đồ kiến trúc và hướng dẫn cài đặt mới (Quốc, PR #74, #76–#78)
- Live URL chính thức `https://gsm08-p081.duckdns.org` và video demo bản 12/12

### Quyết định quan trọng
- 10/12: Live URL chính thức là `gsm08-p081.duckdns.org`; `gsm-va2` và `g08va` không còn dùng. Các ghi chép cũ giữ tên host theo thời điểm ghi
- Pilot chỉ dùng mã `Pxx`; họ tên, giấy đồng ý và ảnh phiếu giấy lưu trên Drive, chỉ PM/QA xem
- Phiếu cảm nhận P06–P10 trong Sheet bị gắn cờ (trùng câu chữ với bảng lỗi, không có buổi thử tương ứng) được xóa và nhập lại từ phiếu giấy
- Video demo dẫn bằng link Drive, không đưa file MP4 vào repo

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Sửa prompt làm hỏng kịch bản đang chạy tốt *(rủi ro dự kiến)* | Chạy lại eval sau mỗi lần sửa prompt; code freeze ngày 09/12 | [cập nhật — Sang] |
| Mạng hoặc dịch vụ bên ngoài lỗi đúng lúc demo *(rủi ro dự kiến)* | Video demo dự phòng; kiểm tra kênh gọi trước giờ demo | Video demo bản 12/12 đã có; kiểm tra kênh gọi [cập nhật sau buổi demo] |
| Agent hỏi lại khi khách chọn điểm đón bằng số dù STT chép đúng (BUG-015) | Khoanh vùng: danh sách chỉ hiệu lực khi đã phát hết và có ACK, ngắt lời làm mất hiệu lực; regex thiếu "thứ nhất", "nha" | Sang có commit liên quan 11–12/12; chưa thử lại trên production |
| Bản đang chạy `e0bbc23` không có trên GitHub, không đối chiếu được Live URL với repo | Yêu cầu push commit hoặc deploy lại từ `main` | Chờ Sang |
| Phoenix hiển thị 355 prompt, repo đã gửi 413 | Đối chiếu theo thời điểm: thiếu đúng các prompt sau 06/12 16:48 | Chờ BTC trả lời; giữ `.ai-log/archive/` làm bằng chứng |
| Pilot cần người điều phối hỗ trợ nhiều (chuyển tổng đài 7/10, đặt xe 6/10) | Ghi nội dung hỗ trợ trong phiếu ghi chép, gắn mã lỗi L01–L10 | Có danh sách lỗi ưu tiên cho bản sau; chưa retest |

### Bài học
- Ghi SHA bản phát hành trước mỗi buổi pilot; thiếu SHA thì không nối được góp ý với bản đã thử
- Người dùng chen ngang khi trợ lý đọc danh sách dài; luồng chọn từ danh sách phải chịu được ngắt lời
- Người lớn tuổi cần nhiều lần nói lại hơn (50–64 tuổi: 2–3 lần, dưới 30: 1 lần); câu đọc lại cần ngắn
- Dữ liệu nhập hộ vào Form cần đối chiếu với phiếu gốc trước khi tính số liệu

### Kế hoạch tuần sau
- [ ] Tổng hợp góp ý của ban giám khảo
- [ ] Viết retrospective toàn kỳ và hoàn thiện `AI_LOG.md`
- [ ] Deploy `main` lên `gsm08-p081` từ commit trên GitHub, retest L07, L08/L09, L04 và BUG-015 với người đã gặp lỗi

---

<!-- Tiếp tục copy block trên nếu Build Phase kéo dài thêm (Week 5, 6) -->
