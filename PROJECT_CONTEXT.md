# GSM-08 · Bối cảnh dự án

## Trạng thái hiện tại

[Bé Xanh đang phục vụ trên production](https://gsm08-p081.duckdns.org/login). Thoại với AI dùng Native LiveKit/WebRTC. Thoại với tổng đài viên dùng WebSocket. [Kiến trúc hiện tại](docs/architecture/technical-reference.md) · [Hồ sơ production](docs/project/production-runtime.md) · [Runbook](infra/terraform-gcp/RUNBOOK.vi.md)

## Phân công AI Engineer · Hồ Nguyễn Minh Sang

| Mảng | Phạm vi đóng góp |
| --- | --- |
| Voice AI Engineering | Phụ trách pipeline thoại tiếng Việt, STT/TTS, LiveKit/WebRTC, endpointing, VAD và barge-in. Phối hợp tích hợp giao diện. |
| AI Agent Engineering | Phụ trách luồng đặt xe bằng thoại trên LangGraph, từ hiểu ngữ cảnh và gọi công cụ đến phục hồi hội thoại và guardrails. Phối hợp với Khanh về nghiệp vụ agent và với Quốc ở ranh giới API đặt xe. |
| Dataset Engineering | Phụ trách dữ liệu benchmark thoại, gồm mẫu công khai, dữ liệu điều chỉnh theo miền, biến thể tổng hợp và fixture. Chia sẻ chuẩn bị và đối chiếu ground truth Golden. |
| AI Evaluation & Benchmarking | Phụ trách phương pháp, chỉ số và bộ công cụ đánh giá AI thoại theo thành phần, nhiều lượt và end-to-end. Khanh phụ trách QA sản phẩm và pilot, phối hợp duyệt bộ ca chung. |
| Performance Optimization & Observability | Phụ trách đo độ trễ, tối ưu suy luận và tra cứu song song, OpenTelemetry và truy vết luồng thoại. |
| Cloud & Deployment Engineering | Trực tiếp triển khai các đợt AWS/GCP và chuyển hạ tầng có hồ sơ, kiểm tra phát hành và chuẩn bị rollback. Phối hợp với Quốc về CI/CD và vận hành nền tảng. |

<details>
<summary>Tham chiếu đóng góp và mốc kiểm chứng</summary>

1. **Voice AI Engineering.** Chính: pipeline thoại tiếng Việt thời gian thực, STT/TTS streaming, LiveKit/WebRTC, endpointing, VAD, barge-in. Phối hợp tích hợp UI. PR #31; Native LiveKit và ChunkFormer có các mốc QA/RC riêng (d9b83bc, dbfc51b, aa4e93f).
2. **AI Agent Engineering.** Chính trong luồng đặt xe bằng thoại: phát triển và tối ưu LangGraph, hiểu ngữ cảnh, trạng thái, gọi công cụ, phục hồi và guardrails đặt chuyến. Chia sẻ nghiệp vụ Agent. PR #79 (merge aef4b48, gồm checkpoint bd5cefe cho tìm địa chỉ chỉ đọc) đã merge vào `main`. Riêng SEARCH khi không có menu ứng viên (70337bc) không thuộc PR #79: đã có hồi quy offline trong `tests/test_api/test_voice_address_refinement.py` và vào `main` qua PR #89 (733c7c0). Hồ sơ lưu trữ ngày 11/12 ghi staging Native sẵn sàng (`ai_voice_transport=LIVEKIT`) với backend và worker cùng SHA 70337bc, cùng hash `voice_booking_graph.py`, `native_dialogue.py`, `voice_turn_semantics.py` (hồ sơ `staging-70337bc-current.txt` và `recoverability-manual-health.txt`). Đó là bằng chứng sẵn sàng, chưa phải kiểm chức năng SEARCH trực tiếp trên staging hay production.
3. **Dataset Engineering.** Chính ở dữ liệu benchmark thoại: tiếp nhận mẫu công khai, điều chỉnh theo miền, tạo biến thể tổng hợp và fixture. Chia sẻ chuẩn bị và đối chiếu ground truth Golden. f699ca1, c34ebff, f391387.
4. **AI Evaluation & Benchmarking.** Chính ở phương pháp, chỉ số, framework và harness đánh giá thoại theo thành phần, nhiều lượt và end-to-end. Tách khỏi QA định kỳ và các suite do đồng đội phụ trách. ec45323, 36f946b, ef216cc, 9972d19.
5. **Performance Optimization & Observability.** Chính ở đo độ trễ và OpenTelemetry thoại, truy vết phân tán, tối ưu suy luận và tra cứu song song. Cache VietMap có cờ, TTL 0 trong profile benchmark V1 nên không tính vào lợi ích. c567c3c, 59f8706, 1dc985d, e014250.
6. **Cloud & Deployment Engineering.** Chính ở các đợt triển khai AWS/GCP và migration có hồ sơ, xác minh release, smoke và rollback. Chia sẻ CI/CD và hỗ trợ độ tin cậy vận hành. 4ca122a, 7e3e17b, 276e7bb, PR #86 đã merge.

Mức vai trò: “Chính” là phần Sang dẫn dắt, “Chia sẻ” là phần làm cùng đồng đội, “Phối hợp” hoặc “hỗ trợ” là phần đóng góp bổ trợ. Mốc đã merge được kiểm bằng lịch sử `origin/main` `733c7c0`; trạng thái staging và production lấy từ các mục ngày 12/12 và phần Native LiveKit staging bên dưới, không suy từ commit. Các mốc trên ghi theo hồ sơ kiểm toán. Bản thử nghiệm, ứng viên staging, thay đổi đã merge và release production có bằng chứng riêng. [Bàn giao kỹ thuật](docs/project/BE_HANDOFF.md) · [Nguồn Golden Dataset](eval/submission/golden/DATASET-PROVENANCE.md) · [Chỉ mục đánh giá](eval/submission/EVIDENCE-INDEX.md)

</details>

## Nhật ký mốc triển khai và kiểm thử

[Manifest và artifact theo từng bài đo](eval/BENCHMARKS.vi.md)

Bảng đánh giá README tóm tắt chỉ số Optimize V2 và dẫn tới Dataset Card cùng kết quả của từng phép đo. Mỗi card có file JSON ghép đầu vào với đáp án từ nguồn đã khóa. Quy tắc chấm, mẫu số và giới hạn nằm trong [phương pháp đánh giá](eval/EVALUATION-METHODOLOGY.vi.md).

Các mục sau giữ bối cảnh ở thời điểm ghi nhận.

## Native LiveKit T6 · 11/12/2026

Đã chuẩn bị telemetry vận hành metadata-only và các kiểm tra offline. [Bàn giao observability](infra/livekit-acceptance/PRODUCTION-OBSERVABILITY.vi.md). Chưa triển khai T6. Giữ các cổng hạ tầng T5 trước cutover.

## Ứng viên LiveKit Native · 10/12/2026

LiveKit Native hỗ trợ cấu hình production bật tường minh; WebSocket vẫn mặc định. [Runbook production](infra/livekit-acceptance/PRODUCTION-RUNTIME.vi.md).

Bản nghiệm thu cô lập ghép backend B1 với frontend /customer/call, bật Native Silero và tắt Pipecat. Các điều kiện chuyển sang production nằm trong [runbook LiveKit Native](infra/livekit-acceptance/README.vi.md).

## Kết quả bàn giao Platform Engineer · 10/10 task

Quốc phụ trách bàn giao T-021, T-032 và T-033. T-021 đã kiểm xong phần cấu hình trong repo. Trên QA cô lập, F5 giữ đúng lượt đặt nhập tay. Hai lượt kiểm đặt khi mất mạng và khôi phục đều không phát sinh chuyến thừa. Kiểm quyền với hai khách và hai tổng đài viên đạt qua REST/PostgreSQL. T-032 đã đóng theo kết quả local và xác nhận OTP email thủ công của Quốc. T-033 đã đạt phạm vi nghiệm thu web trên `gsm-va2.duckdns.org` tại SHA `8a5658a` với hai khách và một tổng đài viên. [Reliability](eval/results/reliability/reliability-20261207.md) · [Ma trận quyền](eval/results/gate3/access-control-20261207.md)

## Host chính thức · 10/12/2026

Live URL chính thức của nhóm là `https://gsm08-p081.duckdns.org/login`. Ngày 10/12 `/ready` báo sẵn sàng cho thoại AI, VietMap và OTP email, `voice_endpoint_origin` là `wss://gsm08-p081.duckdns.org`, bản phát hành `e0bbc23` build 09/12 06:21 UTC. SHA này chưa có trên nhánh nào của GitHub; cần deploy lại từ một commit trên `main`. Tên `gsm-va2.duckdns.org` và `g08va.duckdns.org` không còn bản ghi DNS; các mục bên dưới giữ tên host theo thời điểm ghi.

## Production GCP · 06/12/2026

Production chạy bản `8a5658a` trên GCP Singapore tại `https://gsm-va2.duckdns.org/login`. AWS giữ PostgreSQL, Redis và cấu hình quay lui, với API và worker ghi đã dừng. Link web AWS chuyển hướng tạm sang GCP. Hai bản ghi DNS giữ nguyên. [Bàn giao production GCP](docs/project/BE_HANDOFF.md#production-gcp--06122026)

## Task E · Consent booking trong AgentSession local · 07/12/2026

Đã nối đường ACK của bài đọc booking vào native QA và chạy lại trên VM Linux
(GCP). Heartbeat ổn định (p95 3,8 ms). Ca `valid` tạo 1 booking mô phỏng, ca
`interrupted` và `replay` đạt. Ca đổi lộ trình chỉ được kiểm sau chạy từ
PostgreSQL (post hoc), chưa chạy lại đầu cuối. Còn nhiều giới hạn, xem runbook. [Runbook](docs/history/livekit-session-local.md#task-e--consent-booking-trong-agentsession-local)

## Task D · LangGraph trong AgentSession local · 07/12/2026

Chromium đã chạy ba lượt thoại với VietNote, LangGraph, VietMap và Aoede.
Ca cuối dừng ở lời hỏi xác nhận đặt chuyến với 0 booking. Worker giữ giới
hạn authority 500 ms và dùng kết nối PostgreSQL tái sử dụng cho heartbeat.
[Runbook và số đo](docs/history/livekit-session-local.md#task-d--langgraph-trong-agentsession-local)

## Task C.3 · Aoede streaming trong AgentSession local · 07/12/2026

Local QA đã phát Aoede streaming tới Chromium qua AgentSession và xử
lý hai lượt VietNote. Smoke ở mức PARTIAL do phiên worker hết authority
sớm. [Runbook](docs/history/livekit-session-local.md#task-c3--aoede-streaming-trong-agentsession-local)

## Task C.2a.3 · Phục hồi khi ngắt giả · 07/12/2026

Smoke phân biệt event resume với clip phát hết sau ngắt. VietNote
local vẫn có final ngoài dự kiến ở fixture vocalization ngắn.
[Kết quả và giới hạn](docs/history/livekit-session-local.md#task-c2a3--phục-hồi-sau-ngắt-giả)

## Task C.2a.2 · Vòng đời final VietNote · 07/12/2026

Adapter chặn final đã qua thế hệ VAD trước khi chuyển sang AgentSession.
Kiểm thử phân biệt kết quả đến trễ với phân đoạn endpointing hợp lệ.
[Thiết lập và số đo](docs/history/livekit-session-local.md#task-c2a2--vòng-đời-final-vietnote)

## Task C.2a.1 · Endpointing VietNote 500 ms · 07/12/2026

QA local dùng Silero 500 ms và AgentSession 500–1.000 ms. Trong phép
so sánh cùng WAV, số câu có khoảng nghỉ bị commit sớm giảm từ 4/4 xuống
2/4. [Thiết lập và số đo](docs/history/livekit-session-local.md#task-c2a1--so-sánh-endpointing-200-và-500-ms)

## Task C.2 · Endpointing và native barge-in local · 07/12/2026

QA VietNote áp dụng endpointing 200–1.000 ms và native pause/resume.
Hai câu chuẩn có final sớm hơn C.1. Fixture có khoảng nghỉ dài phát
sinh thêm lượt thoại. [Thiết lập và số đo](docs/history/livekit-session-local.md#task-c2--endpointing-và-native-barge-in)

## Task C.1 · VietNote FP32 local · 07/12/2026

AgentSession nhận hai câu từ Chromium, phát hai WAV qua RoomIO và
dọn phiên thành công. Hai final khớp reference sau chuẩn hóa benchmark.
[Thiết lập và số đo](docs/history/livekit-session-local.md#task-c1--vietnote-fp32-trong-agentsession)

## Task B.1 · Độ trễ ngắt thật AgentSession · 07/12/2026

Cấu hình QA phát hiện nhanh đạt 180 và 200 ms trên hai fixture. Ca đối
chứng có hai âm ngắn phát hết clip agent. Chế độ đệm nhận mặc định cho
kết quả tốt hơn playout hint 10 ms trong phép thử này.
[Cấu hình và số đo](docs/history/livekit-session-local.md#task-b1--tối-ưu-độ-trễ-ngắt-thật--07122026)

## Task B · Barge-in AgentSession local · 07/12/2026

QA local dùng Agents và Silero 1.9.0 đã xác minh hủy audio khi khách nói,
giữ mic và phát phản hồi mới trong cùng phiên. Với đoạn giọng ngắn,
SDK VAD-only đã tạm dừng rồi hủy clip thay vì phát tiếp.
[Bàn giao và số đo](docs/project/BE_HANDOFF.md#barge-in-agentsession-local--07122026)

## Task A · Baseline LiveKit AgentSession local · 07/12/2026

Đã thêm hai mode QA dùng chung WAV và smoke Chromium để đo chất lượng
LiveKit khi phát qua VoiceHost hoặc AgentSession 1.9.0. Cả hai mode chỉ
dùng trong `APP_ENV=test`. [Thiết lập và kết quả](docs/history/livekit-session-local.md#so-sánh-voicehost-và-agentsession-bằng-wav)

## Task 5B.2a · Ngắt phiên RTC trong QA cô lập · 07/12/2026

Đã tái hiện ngắt kết nối LiveKit giữa drain và ACK lượt hai. Lượt đầu có ACK 200, lượt hai chưa có ACK. Đã lưu ca smoke và điểm thu lý do ngắt SDK để điều tra tiếp. [Bàn giao frontend](docs/project/FE_HANDOFF.md#task-5b2a--ngắt-phiên-rtc-khi-chờ-ack-lượt-hai--07122026)

## Booking consent RTC trong QA cô lập · 07/12/2026

Adapter LiveKit đã nối ACK trình duyệt vào hàng rào receipt và xác nhận của
VoiceHost. Cờ consent mặc định tắt, chỉ dùng cho QA test cô lập. [Runbook LiveKit](docs/history/livekit-session-local.md#booking-consent-rtc-trong-qa-cô-lập)

## Xác minh lại vòng đời nhiều lượt LiveKit · 07/12/2026

Smoke hai lượt thật đã đạt trên heartbeat không khóa hàng. Hai final, hai lần graph, hai phản hồi PCM và cùng điểm đến trong một phiên. Đã dọn phòng, ghi 0 booking. Consent RTC vẫn tắt. [Bàn giao backend](docs/project/BE_HANDOFF.md#xác-minh-lại-vòng-đời-nhiều-lượt-livekit--07122026)

## Vòng đời nhiều lượt LiveKit local · 07/12/2026

RTC đã có tín hiệu drain để tái mở thu trong cùng phiên. Smoke thật nhận đúng câu Nhà Hát Lớn–Hồ Hoàn Kiếm và chạy graph một lần, nhưng worker timeout trước phản hồi audio. Đã dọn phiên và xác nhận 0 booking. Chưa nghiệm thu hai lượt hoặc consent. [Bàn giao backend](docs/project/BE_HANDOFF.md#vòng-đời-nhiều-lượt-livekit-local--07122026)

## VoiceHost qua LiveKit local · 07/12/2026

Đã chạy một lượt fixture Nội Bài–VinUni qua Silero, Google STT, LangGraph, Google TTS và phát PCM trở lại Chromium. Một final, một lượt graph, 0 booking. STT nhận sai tên điểm đến, agent yêu cầu mốc gần đó. [Bàn giao backend](docs/project/BE_HANDOFF.md#voicehost-qua-livekit-local--07122026)

## LiveKit audio hai chiều local · 07/12/2026

Smoke Chromium ↔ Python qua LiveKit đạt với microphone giả lập và fixture WAV tiếng Việt. QA subscribe đúng agent, cleanup xóa phòng và call WebSocket riêng vẫn ready. [Bàn giao frontend](docs/project/FE_HANDOFF.md#livekit-audio-hai-chiều-local--07122026)

## LiveKit frontend microphone local · 06/12/2026

Trang QA dành cho khách đã gửi microphone Chromium qua LiveKit đến probe Python. Lượt smoke nhận 50 frame PCM không im lặng ở 48 kHz mono, kiểm cleanup và giữ WebSocket sẵn sàng trên call riêng. [Bàn giao frontend](docs/project/FE_HANDOFF.md#livekit-frontend-microphone-local--06122026)

## LiveKit backend session local · 06/12/2026

Prototype session đã ghép trên baseline API `8a5658a` với migration `019`–`021`. Một smoke trên PostgreSQL và LiveKit cô lập xác minh login seed, JWT và owner, SDK vào đúng phòng, cleanup sau release và WebSocket ready trên call riêng. [Bàn giao backend](docs/project/BE_HANDOFF.md#livekit-backend-session-local--06122026) · [Contract và lệnh chạy](docs/project/LIVEKIT_SESSION_LOCAL.md)

## Hoàn tất bàn giao frontend và backend

Ngày 05/12/2026, Quốc xác nhận hoàn tất phần fullstack FE/BE của GSM-08 và chốt bộ tài liệu theo bản local. Mốc bàn giao gồm web khách và tổng đài viên, API REST 1.16.0 và PostgreSQL đến migration 018. Bản tích hợp chạy ở cổng 8080, Vite dùng cùng API ở cổng 5173. [Bàn giao frontend](docs/project/FE_HANDOFF.md) · [Bàn giao backend](docs/project/BE_HANDOFF.md)

Đã kiểm tra bổ sung luồng đặt lại từ lịch sử trên cả hai cổng. Khách xem và chỉnh hai địa chỉ của chuyến cũ ở màn lập hành trình trước khi lấy báo giá mới.

## Bàn giao ứng viên trước PR

Hai điểm đọc chính là context này để tra phạm vi, và [hướng dẫn frontend](frontend/README.md) để tìm module, chạy web và kiểm tra CI. Backend chạy theo [hướng dẫn tích hợp](docs/project/backend-catalog/INTEGRATION.md#cau-hinh-nhom). [Checklist của ban tổ chức](docs/guide/deliverables/checklist.md) xác định vị trí README, sơ đồ kiến trúc, nhật ký, worklog, đánh giá, video, pitch deck, liên kết triển khai và AI logs. Đội tiếp quản Voice có [hợp đồng sự kiện](docs/contracts/voicecontract.md) và [hướng dẫn tích hợp](docs/project/VOICE_AGENT_HANDOFF.md).

Nhóm dùng chung một file `.env` riêng tại gốc repo cho backend và các biến build web. Nạp các giá trị bí mật từ môi trường của đội vận hành. Vite đọc cấu hình lúc build, backend đọc cấu hình khi khởi động. Với GitHub Actions, đối chiếu các giá trị build công khai trong environment `pilot-staging`. Cấu hình production, nâng schema, kiểm tra SHA web/API và cách quay lui được duy trì trong [runbook phát hành](docs/project/otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg).

Chromium đã kiểm lại đặt xe từ lịch sử, chuyển sáng/tối ở chi tiết chuyến và khôi phục bản đồ hỗ trợ sau F5 trên cả hai cổng. Luồng tổng đài viên đã kiểm đặt xe cho khách, lưu ghi chú riêng và kết thúc ca. Diễn tập Compose đã nâng từ schema 010 lên 018 với dữ liệu cũ và kiểm cùng phiên bản web/API. [Kết quả frontend](docs/project/FE_HANDOFF.md) · [Kết quả backend](docs/project/BE_HANDOFF.md)

## Quy ước chạy và kiểm thử local

Cổng `8080` là bản Docker chính để chạy luồng tích hợp. Cổng `5173` chạy Vite để chỉnh và thử UI/UX, dùng chung API ở `8080`. Sau mỗi thay đổi ứng dụng, cập nhật cả hai bản rồi kiểm tra luồng vừa sửa trên từng cổng trước khi bàn giao. Chỉ kiểm tra trang đã deploy khi Quốc yêu cầu riêng.

## Tiến độ

Bản local dùng REST **1.16.0** và PostgreSQL đến migration **018**. Sau popup tìm thấy xe, C6 hiển thị **Xe đang đến** cùng đường VietMap từ xe đến điểm đón. Nếu hai tọa độ trùng nhau, nhãn là **Xe tại điểm đón**. Từ chi tiết chuyến, khách mở **Xem vị trí tài xế** để trở lại bản đồ của đúng chuyến. Tọa độ là vị trí danh mục lưu lúc phân xe. [Bàn giao FE](docs/project/FE_HANDOFF.md) · [Bàn giao BE](docs/project/BE_HANDOFF.md)

Danh mục quốc gia hiện có tên tài xế hiển thị cố định cho cả 3.000 xe. Tên do đồ án sinh theo mã xe. Khi đặt thành công, PostgreSQL lưu thông tin của xe được phân để khách tra cùng tài xế, dòng xe và mã xe trong popup, chi tiết và biên lai. Mã chuyến mới dùng tiền tố `GSM-`; tìm kiếm vẫn nhận mã cũ. Chromium đã kiểm ô tô, xe máy, đăng nhập lại, hủy chuyến và luồng tổng đài viên không dùng voice. Việc điều xe ngoài thực tế cần nguồn vận hành của hãng. [Danh mục đội xe](src/gsm/seed_data/fleet/README.md) · [Bàn giao FE](docs/project/FE_HANDOFF.md) · [Bàn giao BE](docs/project/BE_HANDOFF.md)

C4 mặc định chọn xe có thể đặt giá thấp nhất và giữ lựa chọn hợp lệ khi nhận lại giá. Đồng hồ báo giá dùng thời hạn backend. VietMap ưu tiên tìm điểm đến quanh điểm đón của chuyến. [Bàn giao frontend](docs/project/FE_HANDOFF.md#chọn-xe-mặc-định-và-thời-hạn-báo-giá) · [Bàn giao backend](docs/project/BE_HANDOFF.md#gợi-ý-điểm-đến-và-thời-gian-phản-hồi-báo-giá)

Bản đồ desktop ở C1/C2, C3, radar, C6 và O2 phủ tới mép ngoài của sidebar. C4 giữ bản đồ trong thẻ và cuộn cả cột phương tiện ở desktop hẹp để đọc trọn thẻ xe. [Bàn giao bố cục](docs/project/FE_HANDOFF.md#bản-đồ-sát-mép-và-nút-thu-mở-desktop)

Các sidebar desktop có chung nút thu mở, giữ phiên thoại và trạng thái các bước đặt xe. QA kiểm hai chiều H1/O2 qua relay local với nguồn mic tổng hợp và C2 qua fixture. C6 và chi tiết chuyến giữ tuyến VietMap cùng phương án xe khi còn hạn và tải lại đường đi theo loại xe của booking khi tuyến hết hạn. [Bàn giao sidebar và bản đồ](docs/project/FE_HANDOFF.md#sidebar-desktop-và-bản-đồ-chuyến-đã-đặt)

C3 đối chiếu địa chỉ theo lựa chọn mới nhất của từng ô, giữ ghim và báo giá cùng revision. Với truy vấn số nhà, VietMap kiểm số, đường/ngõ và khu vực tại bước gợi ý lẫn xác minh. [Bàn giao C3](docs/project/FE_HANDOFF.md#chọn-và-xác-minh-địa-chỉ-c3)

Bố cục desktop C1–C2 co giãn theo khung nhìn. C2 dành chiều cao còn lại cho hội thoại và giữ nút điều khiển trong tầm nhìn ở khung ngang thấp. [Bàn giao C2](docs/project/FE_HANDOFF.md#bố-cục-desktop-hội-thoại-c2)

Dừng lượt đặt nháp dùng lệnh kết thúc phiên có kiểm tra booking. Khách có 180 giây để xác nhận hủy chuyến theo đồng hồ backend. Migration 017 giữ bản ghi hủy trong lịch sử. [Bàn giao frontend](docs/project/FE_HANDOFF.md#dừng-đặt-và-hủy-chuyến) · [Hợp đồng](docs/contracts/apicontract.md#dừng-lượt-đặt-và-hủy-chuyến)

Popup hồ sơ cá nhân dùng chung đã được cập nhật cho hai giao diện sáng và tối. [Thiết kế và kiểm thử popup](docs/project/FE_HANDOFF.md#popup-thông-tin-cá-nhân)

Popup hồ sơ khi mở qua Vite cần API có route `/auth/profile` và migration 016 trở lên. Lỗi 404 do image local cũ được hiển thị riêng với nút thử lại. [Tái hiện và bàn giao](docs/project/FE_HANDOFF.md#popup-hồ-sơ-sau-đăng-nhập-otp)

Các nút dùng chung chuyển động hover từ header. [Chi tiết hiệu ứng và kiểm thử](docs/project/FE_HANDOFF.md#hiệu-ứng-hover-của-nút)

Hồ sơ tài khoản ngày 04/12 dùng REST 1.16.0 và migration 016. Khách xem tổng chuyến đã xác nhận, mở lịch sử và cập nhật tên hoặc avatar. Tổng đài viên dùng cùng popup cho thông tin cá nhân. [Bàn giao frontend](docs/project/FE_HANDOFF.md#hồ-sơ-cá-nhân--04122026) · [Bàn giao backend](docs/project/BE_HANDOFF.md#hồ-sơ-tài-khoản--04122026)

Menu Tài khoản trên bản local giữ nguyên chiều cao header khi mở. Đã kiểm với khách và tổng đài viên từ 320 đến 1440 px. [Bàn giao frontend](docs/project/FE_HANDOFF.md#menu-tài-khoản--04122026)

Audit 04/12 bổ sung hồi quy cho relay HUMAN khi PCM đến dồn, cho luồng đặt lại từ hai điểm đã lưu và cho đo radar trong Chromium. [Bàn giao backend](docs/project/BE_HANDOFF.md#hồi-quy-relay-human--04122026) · [Bàn giao frontend](docs/project/FE_HANDOFF.md#hồi-quy-đặt-xe-và-hỗ-trợ--04122026)

C3 dùng điểm đã lưu để vẽ tuyến và mở xem giá kể cả khi tập gợi ý của điểm cũ không còn. [Bàn giao FE](docs/project/FE_HANDOFF.md) · [Bàn giao BE](docs/project/BE_HANDOFF.md)

Docker local 8080 đã chạy phạm vi Việt Nam với API 1.15.0 và catalog 3.000 xe mô phỏng trên volume cũ. C3 hiển thị toast theo lỗi xác minh của từng ô. Đã kiểm báo giá qua VietMap thật ở khu vực Dĩ An và Hà Nội trên 8080 và 5173.

Header dùng chung hiệu ứng hover và biểu tượng bánh răng cho Tài khoản. Từ 04/12, Cuộc gọi trên màn chọn xe, xác nhận, quét và kết quả mở thanh điều khiển tại chỗ cho chính phiên Bé Xanh. [Bàn giao nút Cuộc gọi](docs/project/FE_HANDOFF.md#thanh-cuộc-gọi-tại-bước-đặt-xe--04122026)

Pilot production trước đợt mở vùng Việt Nam chạy merge `a53a308`, gồm cập nhật giao diện từ `main` ở `242f694` và bản sửa chuyển sang màn chọn xe khi agent báo giá đặt xe. Đã đối chiếu bundle web, REST 1.15.0, migration 015, chế độ nhập tay và thoại `FULL`. Đã cấp và kiểm tra quyền `OPERATOR` cho một tài khoản đã xác minh email trên production. [Bàn giao phát hành](docs/project/BE_HANDOFF.md#phát-hành-rest-1150-trên-pilot) · [Runbook](docs/project/otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg).

## Rà các màn desktop GSM-08 · 03/12/2026

C2–C3 dùng điểm đã lưu để đồng bộ ghim, transcript theo vai và vệt trên geometry VietMap. Chi tiết lịch sử định tâm theo điểm được chọn. O1 giữ hàng đang thao tác khi có ca mới. H1/O2 ẩn ghim vị trí đã hết tuổi. C5–C6 và OTP dùng luồng hiện có, đã chạy lại Chromium với dữ liệu tổng hợp. [Bàn giao giao diện](docs/project/FE_HANDOFF.md#rà-luồng-desktop-c2c9-a1a2-và-hỗ-trợ--03122026)

## Pilot production Việt Nam · 04/12/2026

Từ tối 05/12, API và web production chạy `3703601`, gộp `main@c592527` với các bản sửa thoại và observability. REST 1.16.0 và migration 018 đã xác minh. Cloudinary dùng ba biến public khớp giữa hai file env được cung cấp. [Bàn giao phát hành](docs/project/BE_HANDOFF.md#cập-nhật-từ-main-lên-production--05122026).

Ngày 05/12, API và web production cập nhật lên `a39e53e` để đo thời gian từ chốt lượt tới playback, tách span provider và nối ACK/ngắt vào trace. Ba lượt synthetic qua provider thật và Chromium ghi CloudWatch/X-Ray, 0 booking. Sampling lượt thường giữ 10%. [Bàn giao E2E](docs/project/BE_HANDOFF.md#observability-e2e-trên-production--05122026).

Ngày 05/12, API production cập nhật lên `dddb69b` để thu telemetry qua CloudWatch Agent hiện có. Web giữ bản `b310cb8`. Đã xác minh cả hai luồng log, metric mới, trace X-Ray tương quan và một lượt synthetic với 0 booking. [Bàn giao observability](docs/project/BE_HANDOFF.md#observability-trên-production-aws--05122026).

Kiểm nâng STT xác nhận `Recognize` với Chirp 3 tại Singapore trả 403 cho danh tính production. `us` và `eu` gọi được nhưng tăng độ trễ rõ rệt trên WAV đối chứng. Production tiếp tục dùng Chirp 2 tại Singapore. [Bằng chứng kiểm nâng STT](docs/project/BE_HANDOFF.md#kiểm-điều-kiện-nâng-chirp-3--04122026).

Kiểm toán Guardrails & Safety trên `7223b69` xác định cần bổ sung thu hồi quyền thoại theo phiên, bằng chứng consent phù hợp với chuyến thật và kiểm phục hồi qua restart trước khi mở rộng điều xe. Tài liệu kèm sơ đồ, ma trận, đối chiếu độc lập và số liệu test cô lập. [Báo cáo kiểm toán](docs/project/GUARDRAILS-SAFETY-AUDIT.vi.md)

Production chạy `b310cb8`, gộp `origin/main@8d96774` với các bản sửa thoại của flow-debug. Bản này thêm mini call dùng báo giá hiện tại, điều chỉnh hàng đợi audio tổng đài và mặc định đăng nhập công khai bằng email. Hồi quy đã kiểm chuyển sang màn chọn xe, thoát hỏi lặp và đặt xe sau bước đồng ý. Đã đối chiếu API và bundle web, `/ready` 200, WSS 101, thoại `FULL`, runtime `GSM_SERVICE_REGION=VIETNAM`, 3.000 xe mô phỏng, một tài khoản OPERATOR đang hoạt động và tuyến VietMap thật dài 1.077 m tại TP.HCM. [Bàn giao backend](docs/project/BE_HANDOFF.md#cập-nhật-mini-call-lên-production--04122026).

Trước đó, `f972fe7` gộp `origin/main@2610dd7` và mở vùng pilot Việt Nam. Kiểm tra lúc phát hành xác nhận bốn hạng giá và chế độ nhập tay. [Bàn giao phát hành vùng Việt Nam](docs/project/BE_HANDOFF.md#phát-hành-production-việt-nam--04122026).

## Ứng viên phát hành Quoosc · 03/12/2026

Workflow phát hành gắn cùng SHA vào HTML và API, kiểm từ Nginx và `/ready`. Diễn tập trên PostgreSQL cô lập nâng `010 → 015`, nạp catalog Việt Nam trước khi mở API và giữ khách cũ, 48 xe Hà Nội cùng trạng thái xe đã phân. Hướng dẫn trên host kiểm đủ catalog và giá còn hiệu lực trước khi mở web, sau đó đối chiếu SHA và chạy smoke ngoài Hà Nội. [Runbook phát hành và quay lui](docs/project/otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

## Chọn xe và báo giá C4 · 03/12/2026

Ứng viên C4 dùng Tailwind có tiền tố cho phản hồi thao tác, Framer Motion cho dấu chọn và bảng giá căn phải. Cụm báo giá hết hạn lấy giá mới qua luồng hiện có. Bằng chứng Chromium trên HTTP fixture chờ Quốc duyệt trước đợt C2–C3. [Bàn giao và cách kiểm lại C4](docs/project/FE_HANDOFF.md#chọn-xe-và-báo-giá-c4--03122026)

Hover C4 phản hồi rõ trên thẻ xe, tab loại xe và nút thao tác bằng Tailwind `gsm:`, với trạng thái tĩnh khi giảm chuyển động.

## Chọn địa chỉ và lấy báo giá C3 · 03/12/2026

Ứng viên Quoosc chấp nhận điểm đón và điểm đến theo polygon Việt Nam, kể cả khác tỉnh. Catalogue thử có 3.000 xe mô phỏng ở 71 điểm tập kết. C3 phân biệt hết xe, thiếu tuyến, báo giá hết hạn và dịch vụ gián đoạn. VietMap đã trả tuyến thật Hà Nội–Bắc Ninh cho ô tô và xe máy. Chromium đã đặt một chuyến mô phỏng tại Đà Nẵng qua API và PostgreSQL QA. [Bàn giao C3](docs/project/FE_HANDOFF.md#chọn-địa-chỉ-và-lấy-báo-giá-c3--03122026) · [Bàn giao vùng toàn quốc](docs/project/BE_HANDOFF.md#vùng-đặt-xe-việt-nam--03122026)

## Cuộc gọi AI trên web · 02/12/2026

Ứng viên sửa thanh bên C2 cho hội thoại dài và nhiều ứng viên, đồng thời tách màu sóng của khách và trợ lý. Nhãn và TTS bỏ mã bản đồ trong khi kết quả định tuyến vẫn dùng ghim gốc. Kiểm bằng dữ liệu tổng hợp và TTS fixture. [Bàn giao FE](docs/project/FE_HANDOFF.md#bố-cục-cuộc-gọi-ai-và-nhãn-địa-chỉ--02122026) · [Bàn giao BE](docs/project/BE_HANDOFF.md#nhãn-địa-chỉ-trong-cuộc-gọi-ai--02122026)

Sau khi xác nhận đặt xe trên desktop, bản đồ quét nằm bên phải phần tóm tắt. Web đợi ít nhất 5 giây từ khi hiện màn quét và có xác nhận của backend rồi mới hiện xe tìm được. Kiểm độc lập bằng Chromium với xe máy, phản hồi mô phỏng trả ngay cho kết quả sau 5,08 giây. Khi giữ phản hồi quá 6 giây, kết quả hiện trong 0,63 giây sau khi trả dữ liệu. Mỗi lượt gửi đúng một yêu cầu tạo chuyến. Đã kiểm cả canvas VietMap GL dùng dữ liệu bản đồ thử. [Bàn giao màn quét xe](docs/project/FE_HANDOFF.md#màn-quét-xe-c55a--02122026)

## Phiên đăng nhập web và cuộc gọi hỗ trợ · 02/12/2026

Pilot production đang chạy merge `2fa9f87`, gồm `flow-debug` và `main` ở `bb236a9`. REST 1.15.0, migration 015, nhập tay và thoại `FULL` đã qua kiểm tra trên production. [Bàn giao phát hành](docs/project/BE_HANDOFF.md#phát-hành-rest-1150-trên-pilot) · [Runbook](docs/project/otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg).

Ứng viên Quoosc dùng REST 1.15.0 và migration 015. Kiểm lại ngày 02/12, API public trả REST 1.15.0 và báo sẵn sàng cho OTP email và phiên web. Quyền tổng đài viên tra theo tài khoản đã xác minh trong database của host. [Runbook phát hành](docs/project/otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg) · [Đối chiếu vai trò](docs/project/otp-auth/RUNBOOK.md#đăng-nhập-otp-thành-công-nhưng-vào-màn-khách)

Phiên mới có hạn cố định 7 ngày cho khách và 12 giờ cho tổng đài viên. Web tự lấy JWT mới khi phiên còn hạn, kể cả sau khi máy ngủ. Đăng xuất thu hồi phiên ngay. Phiên cấp trước bản cập nhật dùng hạn đã cấp đến lần đăng nhập kế tiếp. [Runbook đăng nhập](docs/project/otp-auth/RUNBOOK.md)

Trên Docker local `8080`, khách có thể chia sẻ vị trí trong ca hỗ trợ, nhân viên tra tuyến qua VietMap và đặt chuyến sau khi nghe khách đồng ý. Khách mở được chi tiết chuyến trong lịch sử sau F5. Kịch bản hai trình duyệt dùng vị trí và âm thanh tổng hợp, cùng đội xe mô phỏng. Kịch bản cũng kiểm hai chiều thoại khi giao diện bận, khi rớt mạng và sau khi bấm kết nối lại. [Kiểm thử cuộc gọi giữa khách và nhân viên](docs/project/HUMAN_RELAY_QA.md)

## Vị trí khách và bàn hỗ trợ O2 · 01/12/2026

REST 1.15.0 cho tổng đài viên đang nhận ca tra địa chỉ từ vị trí gần nhất mà khách chủ động chia sẻ. H1 hỗ trợ gửi một lần hoặc chia sẻ trực tiếp. Khi ghim di chuyển, nhân viên vẫn quyết định có đổi điểm đón sau khi trao đổi với khách. O2 dùng cụm micro của H1 và bộ chọn địa chỉ của màn nhập tay C3. Chuyến đặt qua hỗ trợ thuộc tài khoản khách và mở lại được trong **Chuyến của tôi**. Phiên bản cơ sở dữ liệu là 015. [Bàn giao frontend](docs/project/FE_HANDOFF.md) · [Bàn giao backend](docs/project/BE_HANDOFF.md)

## Đặt xe trong cuộc gọi với tổng đài viên · 01/12/2026

Quoosc dùng REST 1.14.0 và hai migration 014–015 cho đặt xe qua tổng đài viên. Trong ca đã nhận, nhân viên ghi nhận hai lần đồng ý bằng lời của khách, lần đầu cho điểm đón và điểm đến, lần sau cho phương án xe và giá cụ thể. Màn khách tự cập nhật hành trình và mã chuyến. Hàng chờ và bàn xử lý ca dùng giao diện web hai chế độ sáng/tối. Docker local ở cổng 8080 đã chạy bản này với PostgreSQL và kênh thoại giữa khách và nhân viên. [Luồng web](docs/project/frontend.md) · [Bàn giao frontend](docs/project/FE_HANDOFF.md) · [Bàn giao backend](docs/project/BE_HANDOFF.md)

## Tích hợp web G1–G6 · Quoosc

Working tree tích hợp chia sẻ vị trí và cập nhật hành trình theo ca, hàng chờ tìm kiếm/ETA, lời mời thoại có lưu consent, relay HUMAN_AUDIO và đường nhập snapshot đội xe. Mốc G1–G6 dùng REST 1.13.0 với migrations 011–013. Profile relay cô lập đã có kiểm thử với Chromium, FastAPI, PostgreSQL và tín hiệu âm tổng hợp. Chưa nghiệm thu hai người nghe trên thiết bị thật hoặc dữ liệu đội xe từ nhóm Data. Đồ thị AI và SMS thuộc phạm vi riêng. [Frontend](docs/project/FE_HANDOFF.md) · [Backend](docs/project/BE_HANDOFF.md) · [QA relay](docs/project/HUMAN_RELAY_QA.md) · [Nhập đội xe](src/gsm/seed_data/fleet/README.md)

Pilot production đã chạy bản kết hợp `flow-debug` ở `709d578` với `main` ở `5054166`. Đã xác minh bundle web, readiness và kết nối thoại WSS trên URL public. [Bàn giao phát hành](docs/project/BE_HANDOFF.md#phát-hành-pilot-production-ngày-0212).

Worktree `flow-debug` xử lý vòng hỏi lại sau lỗi báo giá, bổ sung mốc, chọn điểm cùng tên và judge sai cấu trúc. [Phạm vi sửa và trạng thái nghiệm thu](docs/project/BE_HANDOFF.md#phục-hồi-khi-voice-hỏi-lặp).

Worktree `flow-debug` sửa bước xác minh địa chỉ thoại khi VietMap Place không còn tên địa phương cũ mà Autocomplete đã xác nhận cho cùng `ref_id`. Đối chứng trên cùng phản hồi VietMap thật giữ đúng Gigamall ở đường Phạm Văn Đồng. [Bàn giao Gigamall](docs/project/BE_HANDOFF.md#xác-minh-tên-địa-phương-cũ-khi-tra-địa-chỉ-thoại).

Worktree `flow-debug` bổ sung ngữ cảnh cho lượt đồng ý dùng điểm thay thế và dùng kết quả NLU để lưu đúng ứng viên đã phát. [Tiêu chí, giới hạn kiểm chứng và các ngữ cảnh còn thiếu](docs/project/BE_HANDOFF.md#xác-nhận-điểm-thay-thế-theo-ngữ-cảnh).

Ngày 30/11, nhóm xác nhận có ba thành viên. Quốc làm frontend/backend, Khanh phụ trách Agent/PM và Sang phụ trách Voice. Đợt QA ngắt lời có thể do một người thực hiện bằng laptop, tai nghe Bluetooth và điện thoại phát câu khách. [Phiếu thử trên thiết bị](eval/voice/barge-in-study/README.md#phiếu-kiểm-trên-loa-và-mic-thật)

Mốc kiểm kê Voice ngày 30/11 đối chiếu phần đã làm, bằng chứng và việc còn mở cho toàn bộ phạm vi sản phẩm, nghiên cứu và nộp bài. Trên cùng graph tích hợp, hai lượt audio Nội Bài → VinUni dừng trước khi đặt, còn một cuộc gọi Nhà hát Lớn Hà Nội → Hồ Hoàn Kiếm dùng bốn dịch vụ thật và hoàn tất đúng một chuyến xe máy mô phỏng sau xác nhận. [Ma trận phạm vi và ba mức sẵn sàng](eval/results/report.md#đối-chiếu-phạm-vi-đã-giao-ngày-3011)

Sau phép đo hành trình trên graph `24629082`, nhánh tích hợp đã rút gọn lời đọc khi có bốn lựa chọn xe. Trên cùng báo giá và giọng Chirp, âm thanh sinh ra giảm từ 29,88 xuống 25,20 giây. [Đối chứng trên bốn phương án](eval/results/qa-audio-journey-2026-11-30/nominal/vehicle-menu-comparison.json)

Hướng xử lý địa điểm cho MVP là đề xuất một điểm trên bản đồ khi chưa xác định được vị trí khách yêu cầu. Agent nói rõ phần còn thiếu và chờ khách đồng ý dùng điểm thay thế. Điểm đón từ thiết bị của chính khách vẫn được đọc là “Vị trí hiện tại”. [Luồng đề xuất địa điểm](docs/project/BE_HANDOFF.md#đề-xuất-một-địa-điểm-đã-xác-minh).

Nhánh `feat/voice-vietnam-eval` đã tích hợp `origin/main` ở `e14913e`. Bộ 240 ca hội thoại dùng công cụ mô phỏng. QA tích hợp chạy API và PostgreSQL trong Docker, gọi DeepSeek và VietMap thật với các địa danh công cộng và dùng đội xe mô phỏng. [Bộ đánh giá hội thoại](docs/project/BE_HANDOFF.md#bản-đồ-toàn-quốc-và-đánh-giá-hội-thoại) · [Kiểm thử trên Docker](docs/project/BE_HANDOFF.md#kiểm-thử-địa-điểm-trên-docker-ngày-3011).

Working tree đã thống nhất lời thoại “em – bác”. Khi có địa điểm thay thế, agent nêu đúng nơi chưa tìm thấy trước, rồi xin ý kiến khách. [Bàn giao và tình trạng kiểm thử](docs/project/BE_HANDOFF.md#lời-thoại-khi-đề-xuất-địa-điểm-thay-thế).

Ngày 29/11 pilot đã cập nhật cách đọc lựa chọn địa chỉ và ba nhãn VietMap của Bến xe Mỹ Đình. [Bàn giao backend](docs/project/BE_HANDOFF.md#nhãn-địa-chỉ-trong-lượt-chọn-ngày-2911).

Lời báo giá và xác nhận tuyến giữ phường, quận và thành phố trong địa chỉ của khách.

Trong working tree đã có xử lý khách hỏi lại danh sách địa chỉ và mô tả ca eval dễ đọc. Bộ KPI MVP đối chiếu PRD ở [hướng dẫn đọc report](eval/release/README.md). Các thay đổi này đang chờ QA trên thiết bị.

PR #49 tích hợp `develop@5739227`. Docker local giữ PostgreSQL, Firebase Auth Emulator và Nginx, dùng VietMap và DeepSeek cho luồng hiện tại. [Hướng dẫn](docs/project/LOCAL_DOCKER.md).

Ngày 27/11, `fix/voice-audio-latency` tích hợp `origin/main@c70d162` (PR #45) tại `4cdb6e6`. Bản gộp có toast dùng chung, phản hồi kết thúc hỗ trợ và hiệu ứng desktop cập nhật. Phần đang làm về GPS và ghim VietMap được giữ trong working tree. [Bàn giao tích hợp](docs/project/FE_HANDOFF.md#tích-hợp-main-vào-nhánh-voice--27112026).

`fix/voice-audio-latency` đã tích hợp `origin/main@0d259ff` tại `a9806bb`, với REST 1.11.0 và VietMap. [Bàn giao tích hợp](docs/project/BE_HANDOFF.md#tích-hợp-main-vào-nhánh-voice).

G02 đã hoàn tất với 6/6 ca live đạt trên cùng bản VietMap. Ba ca kiểm đồng ý đạt sau khi chạy lại trên DB QA mới có xe `ECO` đủ tầm. Ca địa chỉ trùng nhãn giữ làm đối chứng cho G03. [Nghiệm thu G02 trên VietMap](docs/brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#nghiệm-thu-sau-merge-vietmap).

G03 hoàn tất. Cả 5 ca G03 và 6 hồi quy G02 đạt live trên `f7c7bf9e171e`, gồm happy path WAV. Hai ca dương tính mỗi ca tạo đúng một booking mô phỏng sau xác nhận. Cả năm lượt đồng ý sai bị chặn. [Nghiệm thu G03](docs/brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#nghiệm-thu-g03).

G04 hoàn tất. C7 transcript đạt trên tuyến đã xác nhận và ghi 0 booking. WAV đạt 5/5 mốc, giữ đúng báo giá sau timeout PCM và chỉ tạo một booking mô phỏng sau đồng ý mới. Chromium xác nhận nút cũ biến mất khi khách từ chối. Suite PostgreSQL đạt 588 test và 128 subtest. [Nghiệm thu G04](docs/brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#nghiệm-thu-g04).

G05 hoàn tất. Voice GSM và demo dùng chung phần gửi request Groq, host và adapter dùng các kiểu lượt thoại độc lập với graph, replay và exporter dùng cùng phép đếm lỗi. Hai ca transcript đạt live và suite PostgreSQL đạt 672 test. [Nghiệm thu G05](docs/brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#nghiệm-thu-g05).

Bản sửa demo ngày 27/11 giữ các lựa chọn địa chỉ phân biệt được, phục hồi theo tên đã đọc và giữ ghim GPS dạng gợi ý khi đang gọi thoại. Replay DeepSeek và VietMap trên PostgreSQL QA qua ba lượt tới báo giá, 0 booking. [Bàn giao BE](docs/project/BE_HANDOFF.md#làm-rõ-địa-chỉ-trùng-tên-trong-demo) · [Bàn giao FE](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/36f946be9c49d3c2e4b4069a85e8516743d1c954/docs/project/FE_HANDOFF.md#giữ-vị-trí-thiết-bị-ở-dạng-nháp-khi-gọi-thoại).

Bản demo kế tiếp phân biệt ghim VietMap cùng tên trong nhãn dùng chung cho UI và thoại. Replay giữ điểm đón Hồ Hoàn Kiếm khi đổi Nhà Hát Lớn sang Nội Bài, chọn ghim số hai và lấy báo giá với 0 booking. [Bàn giao](docs/project/BE_HANDOFF.md#làm-rõ-địa-chỉ-trùng-tên-trong-demo).

Đối chứng hai WAV VieNeu-TTS trên trang QA cho tuyến Nhà Hát Lớn đến Hồ Hoàn Kiếm. Bản nhận dạng lặp từ “lớn” không tìm được điểm đón. Khi bản nhận dạng đúng, agent đọc ba lựa chọn điểm đón từ VietMap. [Bàn giao QA](docs/project/BE_HANDOFF.md#đối-chứng-wav-nhà-hát-lớn-đến-hồ-hoàn-kiếm--27112026).

Trang QA transcript tách riêng bước hiểu câu và tra VietMap cho mỗi lượt đầu. Hai câu kiểm thử qua Chromium với DeepSeek và VietMap trả ứng viên ở cả hai đầu tuyến. [Bàn giao QA](docs/project/BE_HANDOFF.md#thử-transcript-với-vietmap).

Demo QA riêng ở cổng 8024 dùng LLM judge trên gợi ý VietMap chưa lọc tên, sau đó kiểm ghim bằng Place. Chromium xác minh đúng cổng và số nhà trong hai ca. Ca tên chung Nhà Hát Lớn vẫn đề xuất một ghim dù có nhiều gợi ý. [Bàn giao QA](docs/project/BE_HANDOFF.md#thử-transcript-với-vietmap).

Demo transcript nhiều lượt ở cổng 8025 kết hợp judge với graph và giao dịch booking trên DB QA. Chromium xác minh qua tuyến, báo giá, lựa chọn Eco và consent đến một booking mô phỏng. [Bàn giao QA](docs/project/BE_HANDOFF.md#thử-transcript-với-vietmap).

Demo transcript thử tra địa chỉ ngoài giao dịch cập nhật. Khi thiếu vị trí cụ thể, demo hỏi chọn vị trí thay thế đã xác minh hoặc hỏi mốc để tra tiếp, giữ nguyên tuyến trong lúc chờ khách. [Bàn giao QA](docs/project/BE_HANDOFF.md#thử-transcript-với-vietmap).

Luồng voice LIVE dùng VietMap của MVP và trang transcript dùng cùng `VoiceBookingGraph`. Graph kiểm ứng viên trước khi cập nhật tuyến. Khi khách chọn vị trí thay thế đã nghe, backend cập nhật các đầu tuyến đã kiểm trong một giao dịch. [Bàn giao tích hợp](docs/project/BE_HANDOFF.md#tích-hợp-tra-địa-chỉ-thoại-vào-demo-mvp).

Demo MVP Docker dùng DeepSeek Flash trong VoiceHost và dùng Google STT/TTS qua ADC. Frontend thật chạy trên loopback `5190`, API trên `58086`. [Bàn giao Docker](docs/project/BE_HANDOFF.md#demo-mvp-docker-dùng-deepseek).

Sửa phục hồi sau lượt tìm địa chỉ thoại trả rỗng. Graph tiếp tục tra đúng vai trò khi khách nói lại rõ địa chỉ, giữ ghim phía còn lại, và dùng tên VietMap `VinUniversity` cho truy vấn thoại `VinUni` tại Hà Nội. [Bàn giao QA](docs/project/BE_HANDOFF.md#phục-hồi-điểm-đến-sau-khi-chọn-ghim-nội-bài).

## Trước triển khai · Desktop và tổng đài viên

Pilot AWS web + email OTP đã lên tại `https://g08va.duckdns.org` từ cặp image `ama2352/gsm08` qua SSM. HTTPS readiness, trang đăng nhập, JavaScript, điều kiện Origin cho phiên web và SMTP TLS/AUTH đã qua kiểm tra. Còn chờ OTP tới inbox, đăng nhập thật và triển khai voice. [Hướng dẫn EC2](infra/terraform/README.md) · [Bàn giao backend](docs/project/BE_HANDOFF.md#hạ-tầng-aws-cho-pilot)

Pilot AWS đã phát hành bản bật voice. Container API lấy được token Google WIF và khởi tạo STT/TTS. WSS public trả 101. IMDSv2 vẫn bắt buộc và firewall giới hạn truy cập metadata theo bridge/IP của API. Còn chờ cuộc gọi thật qua trình duyệt. [Bàn giao backend](docs/project/BE_HANDOFF.md#hạ-tầng-aws-cho-pilot)

Frontend pilot AWS đã bật chế độ giữ mic qua các lượt thoại của khách. Hai ca Chromium với mic giả đã qua, gồm chuyển lượt và phục hồi lỗi TTS. Bundle public xác nhận bật cờ giữ mic, readiness và WSS vẫn đạt. [Bàn giao backend](docs/project/BE_HANDOFF.md#hạ-tầng-aws-cho-pilot)

Pilot AWS đã bật caption qua WSS đúng origin cho khách có stream ticket và bật ngắt lời tự động khi agent đang phát. Journal giữ nội dung đã che. Kiểm runtime, HTTP và WSS public đã đạt. Còn chờ thử mic thật trên pilot. [Bàn giao backend](docs/project/BE_HANDOFF.md#hạ-tầng-aws-cho-pilot)

Pilot AWS hiện tạm tắt ngắt lời tự động để đối chứng bước xác nhận tuyến. Container API đã khởi động lại với cùng digest và HTTPS `/ready` đạt. [Bàn giao backend](docs/project/BE_HANDOFF.md#hạ-tầng-aws-cho-pilot)

Pilot AWS tăng trần TTS nội bộ lên 15.000 ký tự và giữ bộ đếm tích lũy. Backend đã xác minh câu mẫu 87 ký tự qua Google TTS. [Bàn giao backend](docs/project/BE_HANDOFF.md#hạ-tầng-aws-cho-pilot)

Pilot AWS đã phát hành bản sửa đồng bộ địa chỉ thoại để màn gọi tải lại hai đầu tuyến trước khi khách xác nhận cả tuyến. SSM kiểm đúng mã trong container và HTTPS `/ready` cùng `/login` đạt. [Bàn giao backend](docs/project/BE_HANDOFF.md#hạ-tầng-aws-cho-pilot)

Pilot AWS đã phát hành phần lưu lựa chọn bằng thoại vào tuyến nháp khi mỗi địa danh có nhiều ghim. Màn gọi đọc hai địa chỉ đã chọn từ snapshot trước khi xác nhận tuyến và báo giá. [Bàn giao backend](docs/project/BE_HANDOFF.md#hạ-tầng-aws-cho-pilot)

Pilot AWS tự điền điểm đón GPS sau khi tra được địa chỉ hợp lệ. Voice chỉ hỏi điểm đến khi đã có điểm đón GPS và phiên chưa có điểm đến. Kiểm Chromium dùng fixture và HTTPS pilot đã đạt. [Bàn giao frontend](docs/project/FE_HANDOFF.md#tự-điền-điểm-đón-gps-khi-mở-màn-gọi)

REST 1.11.0 và migration 010 bổ sung ca đang nhận, lịch sử, số ca hoàn tất theo ngày Việt Nam và ghi chú riêng của tổng đài viên. O2 đã kiểm mở lại sau đăng nhập, phân quyền hai nhân viên, đối soát kết thúc ca và thu hồi quyền xem. Chromium cũng đã dùng dịch vụ VietMap thật để tìm hai địa điểm công cộng và lấy báo giá cho ô tô, xe máy.

Bản phát hành cho `g08va.duckdns.org` dùng cùng SHA cho web và API. Diễn tập Docker cô lập đã nâng PostgreSQL từ schema PR53 (`010`) lên `015`, giữ tài khoản kiểm thử, kiểm 48 xe mô phỏng và 5 chính sách giá sau hai lần khởi tạo. Nginx phục vụ các route SPA, chuyển tiếp phiên HTTPS và nhận WebSocket `101`. Nghiệm thu email đến inbox, thoại và GPS trên thiết bị thật thực hiện sau redeploy. [Quy trình phát hành](docs/project/otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

## Gate 3 · Unified OTP Auth trên Quoosc

REST 1.9.0 dùng email OTP mặc định trên desktop, bảo toàn client Firebase SMS hiện có. Migration 006 bổ sung định danh email xác minh, 007 giữ phiên web có thể thu hồi để F5 khôi phục đăng nhập. Redis giữ challenge, giới hạn gửi/thử và consume một lần. SMS production đóng theo mặc định, emulator dành cho dev/test. [Runbook](docs/project/otp-auth/RUNBOOK.md) · [Bàn giao BE](docs/project/BE_HANDOFF.md) · [Bàn giao FE](docs/project/FE_HANDOFF.md).

## VietMap trên Quoosc

Working tree trên `Quoosc@5ed13c2` tiếp nối phần migration đã chuyển sang đây. REST 1.7.0 dùng VietMap cho tìm địa chỉ nhập tay và thoại, reverse GPS và Route v4 cho cả ô tô lẫn xe máy. VietMap GL JS render Street/Dark trên web. Xem [cấu hình và tái hiện](docs/project/vietmap/RUNBOOK.md), [bàn giao BE](docs/project/BE_HANDOFF.md) và [bàn giao FE](docs/project/FE_HANDOFF.md).

## Nền voice trước migration bản đồ · 22/11/2026

G01 đã đóng tại `361c7e0`. Gate xác nhận tuyến G02 đã đạt live trên `2afa8749…`. Trong batch đó, bốn ca transcript chưa được chấm do Groq 429, và ca WAV chưa chạy vì thời gian chờ vượt khung batch. PostgreSQL QA xác nhận cả năm cuộc gọi đã kết thúc với 0 booking. Bằng chứng batch trước (5/6 trên `d70dd002…`) được giữ riêng. [Batch nghiệm thu ưu tiên xác nhận tuyến](docs/brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#batch-nghiệm-thu-ưu-tiên-xác-nhận-tuyến).

Toàn bộ MVP local có stack Docker tại `http://localhost:8080/login`: PostgreSQL, OTP emulator, Valhalla, REST/voice và React build. Đã kiểm login OTP qua Chromium, WebSocket qua Nginx và giữ dữ liệu khi recreate container. [Cách chạy Docker · 26/11/2026](docs/project/LOCAL_DOCKER.md) · [Kết quả và giới hạn](docs/project/BE_HANDOFF.md#toàn-bộ-mvp-local-trong-docker--26112026).

Đối chứng ngày 24/11/2026 cho thấy VIETMAP tìm được ba số nhà Mapbox bỏ sót và cần kiểm thêm thứ hạng ứng viên trong flow thoại trước khi đổi provider. [Kết quả thử VIETMAP](docs/project/BE_HANDOFF.md#đối-chứng-tìm-địa-chỉ-với-vietmap--24112026).

Kiểm tra Mapbox và Groq ngày 23/11/2026 xác nhận hai tuyến vào bước đọc lại địa chỉ và ghi nhận lỗi nối phần hỏi giá vào truy vấn điểm đến. [Kết quả và điểm đọc tiếp](docs/project/BE_HANDOFF.md#vùng-mapbox-và-nhận-diện-điểm-đón-điểm-đến--23112026).

Một người phụ trách Voice và Agent Flow. Người còn lại phụ trách frontend và backend dùng chung. Phạm vi mô phỏng, các điểm phối hợp và cách chạy nghiệm thu nằm trong [VOICE_AGENT_HANDOFF](docs/project/VOICE_AGENT_HANDOFF.md).

`feature/voice-agent-flow` tích hợp PR #29 trên `origin/main@2c45864`. Giao diện cuộc gọi, tuyến, báo giá và luồng xác nhận dùng nền REST 1.6.0 của main. Transport voice 1.0 và các bước xử lý thoại được bàn giao riêng. Xem [chạy host thoại](docs/google-llm-v1/agent-flow.md) và [kiểm chứng backend](docs/project/BE_HANDOFF.md#tích-hợp-voice-agent-với-pr-29--22112026).

Profile local 5178/8007 có xác nhận đặt chuyến theo ngữ nghĩa. Profile 5177/8006 giữ phiên đang mở và có trace theo phiên/lượt/phản hồi. [Bàn giao xác nhận đặt chuyến](docs/project/BE_HANDOFF.md#xác-nhận-đặt-chuyến-theo-ngữ-nghĩa).

Profile local 5183/8012 đợi 1,28 giây im lặng trước khi chốt lượt thoại tự động. Chromium với mic ảo đã gửi hai đoạn nói cách nhau 900 ms thành một lượt STT. [Web local](http://127.0.0.1:5183/login) · [Kiểm tra chốt lượt](docs/project/BE_HANDOFF.md#chốt-lượt-khi-khách-nghỉ-giữa-câu).

Profile local 5184/8013 bật transcript trong phiên và tăng đệm phát TTS. Chromium đã xác minh nội dung của khách và trợ lý trên UI và lịch phát không hở khung trong mẫu thử. [Demo transcript](http://127.0.0.1:5184/login) · [Bàn giao FE](docs/project/FE_HANDOFF.md#transcript-local-và-đệm-phát-tts).

Bộ replay audio của demo đã đạt trên năm bản thu. Ca Hồ Hoàn Kiếm → Nhà Hát Lớn khớp giữa STT trực tiếp và Chromium. Happy path Ga Hà Nội → Nội Bài tạo một booking mô phỏng sau xác nhận, mã khớp giữa lời đáp, WebSocket, API và UI. [Kết quả](docs/project/BE_HANDOFF.md#replay-audio-demo--24112026).

Profile local 5185/8014 đọc tối đa ba ứng viên và phục hồi khi khách nói lại một địa chỉ rõ vai trò. Các ca hồi quy backend đã kiểm lựa chọn số 3, ba lần tìm rỗng và câu sửa sau lỗi Groq. [Demo](http://127.0.0.1:5185/login) · [Phục hồi trạng thái khi tìm địa chỉ](docs/project/BE_HANDOFF.md#phục-hồi-trạng-thái-khi-tìm-địa-chỉ).

Hỏi giá dùng luồng tra giá tham khảo riêng, không tạo báo giá đặt xe. [Cách luồng FARE xử lý dữ liệu](docs/project/BE_HANDOFF.md#hỏi-giá-độc-lập-với-đặt-xe).

Đặc tả eval bổ sung ca hai lượt chọn lại điểm đón và ma trận phục hồi sau lỗi giữa chừng. Ca mới chờ WAV và triển khai trong runner. [Tiêu chí chấm từ trace](eval/voice/README.md#đặc-tả-ca-phục-hồi-hội-thoại).

## Gate 2 — sprint 16–22/11/2026

Hạn 23:59 ngày 22/11/2026, múi giờ Asia/Bangkok, theo yêu cầu được giao và snapshot pack. Kế hoạch dưới đây là mục tiêu chưa nghiệm thu.

| Ngày | Mục tiêu dự kiến | Owner |
|---|---|---|
| 16/11 | Đồng bộ context/contract, chuẩn bị giao FE; rà soát quyết định voice | Quốc + Sol; Sang |
| 17–18/11 | FE demo có trạng thái + real gateways cùng interface; BE chuẩn bị contract/DB theo handoff khi bắt đầu | Quốc + Terra/Sol; Khanh phối hợp Agent |
| 19–20/11 | Nối core booking và ít nhất một luồng âm thanh mới → STT → agent/tool/DB → TTS; queue/claim/withdraw | Quốc, Khanh, Sang |
| 21/11 | Review, test quyền/idempotency/race/error, sửa tích hợp, thu evidence thật | Cả nhóm |
| 22/11 | Dự phòng sửa lỗi, video Gate 2 3 phút, đối chiếu checklist và nộp trước 23:59 | Khanh/PM + cả nhóm |

Phạm vi chốt tháng 11 gồm login CUSTOMER/OPERATOR, voice-first route/quote/consent/booking, hỏi giá, lịch sử/đặt lại và handoff có hủy chờ WAITING. Tại Gate 2, hủy booking sau tạo, PSTN/SIP và dashboard nâng cao thuộc roadmap. Hủy chuyến được triển khai sau mốc này. Video cuối kỳ 10 phút vẫn thuộc kế hoạch dài hạn. Gate 2 cần ≥10 PR merged và ≥5 manual outputs thực theo yêu cầu pack; số lượng/evidence chưa xác minh. Lịch trên chưa tạo hoặc đánh dấu hoàn thành PR, outputs hay Gate 2.

## Quyết định chung

1. Giữ `src/` và `frontend/`; không tạo backend/FE thứ hai. Contract chuẩn ở `docs/contracts/apicontract.md` + reference/openapi.json sau setup.
2. FE triển khai **mock và real gateway cùng interface**, chọn tại app composition bằng env.demo đang có. Không comment API thật, không đổi code UI khi chuyển live; live lỗi không tự fallback mock.
3. BE sở hữu giá, quyền, trạng thái và điều kiện phục vụ. Chốt hai địa chỉ trước quote; đổi route vô hiệu quote/confirmation cũ. Tiền integer VND; distance_m/duration_s/eta_s.
4. Consent gắn summary hiện tại. Voice/nút dùng cùng confirmation và idempotency key. Unknown outcome phải đối soát; chỉ definite failure mới về bắt đầu đặt.
5. `VOICE_FIRST` dùng fallback do BE cấp. `NONVOICE_PILOT` dùng quyền nhập địa chỉ public do BE tính. Partial transcript không đặt xe. Một transport owner/call; cleanup mic/audio/listeners.
6. Dispatch SIMULATED, fare PROJECT_DEMO phải ghi rõ. Chưa có private API Green SM; cần xác nhận ranh giới mô phỏng với mentor khi đánh giá “không mock”. Voice thật vẫn là điều kiện của demo cuối.
7. Agent coding tự chia việc, kiểm tra, sửa lỗi và ghi handoff; người dùng không phải duyệt từng component. Tách status hoàn thiện adapter khỏi status đã kiểm chứng live.

## Nguồn chuẩn và rule

Đọc PROJECT_CONTEXT → scoped AGENTS → spec/task liên quan → source, đồng thời áp dụng root AGENTS và rule template theo phạm vi nhiệm vụ. Code/evidence mô tả hiện trạng; contract mô tả mục tiêu. Không đổi spec để hợp thức hóa code demo. Giữ hooks/AI log/CI/CODEOWNERS/docs/guide. Không đưa secret/PII vào public log, URL hoặc localStorage.
Handoff FE/BE lưu riêng trong docs/project; ADR ở WORKLOG. Gate 2 cần video 3 phút, architecture khớp code, ≥10 PR merged, README và ≥5 manual outputs thật; pack chưa cung cấp các bằng chứng này.

## Kế hoạch eval · 27/11/2026

[Harness release](eval/release/README.md) đã có import speech vùng miền, mẫu golden, driver STT/journey và suite dùng chung qua các checkout sản phẩm. Viewer mở report đơn, so hai release và truy trace theo turn. Diễn tập offline hoàn tất với seed và hai clip tự tạo. Owner Voice còn chạy smoke QA với PostgreSQL cô lập, thiết bị và ngân sách được duyệt. [Handoff](docs/project/BE_HANDOFF.md#kế-hoạch-bàn-giao-eval-vùng-miền-và-agent-flow--27112026).

Các lượt smoke ngày 28–29/11 đã được lưu trữ cục bộ. Chưa có benchmark ViMD toàn bộ hoặc benchmark hội thoại nhiều lượt đủ để báo cáo chất lượng release.

Pilot đã sửa luồng chọn lại số sau một lượt nhận giọng sai khi chọn địa chỉ. [Bàn giao voice booking](docs/project/BE_HANDOFF.md#chọn-lại-địa-chỉ-sau-lượt-nghe-sai).

Pilot 29/11 đã phát hành đọc đủ địa chỉ điểm đến và tự kết thúc voice sau mã chuyến, mở chi tiết booking. Suite host PostgreSQL và Chromium QA đạt 9/9, có ca TTS lời cuối thất bại. [Bàn giao BE](docs/project/BE_HANDOFF.md#đọc-địa-chỉ-và-kết-thúc-cuộc-gọi-khi-có-mã-chuyến).

Pilot rút ngắn lời hỏi lại khi chưa rõ ý khách sau báo giá. [Bàn giao BE](docs/project/BE_HANDOFF.md#hỏi-ngắn-sau-báo-giá).
