# Bàn giao backend GSM-08

## Duy trì backend hiện hành

FastAPI phục vụ REST, phiên Native LiveKit và các dịch vụ địa chỉ, báo giá, booking và hỗ trợ. API chạy LangGraph, DeepSeek và Jev. Worker xử lý giọng nói cạnh SFU. PostgreSQL production có migrations 001–021. Khi thay đổi DTO hoặc quyền, đối chiếu [REST](../contracts/apicontract.md), [Voice](../contracts/voicecontract.md) và [tích hợp nghiệp vụ](backend-catalog/INTEGRATION.md).

Khi phát hành, dùng [runbook GCP](../../infra/terraform-gcp/RUNBOOK.vi.md) và kiểm các overlay/model trong [hồ sơ host](production-runtime.md). Các kết quả thử và quyết định ở phần dưới được giữ theo thời điểm bàn giao.

## Đồng bộ mã nguồn Native LiveKit theo production

PR đồng bộ các phần mã ứng dụng đã đối chiếu với production. Bản dựng worker tái tạo ba tệp LiveKit Agents 1.9.0 đã xác minh bằng checksum. Phạm vi gồm luồng đặt xe bằng giọng nói, chuẩn hóa cách đọc địa chỉ, yêu cầu vị trí thiết bị và ACK phát audio.

Playback PCM gom khung và xử lý ngắt lời giữ hành vi production đã ghi nhận. Bản vá incremental PCM và dừng RTP ngay thuộc nhánh thử nghiệm riêng. Đọc báo cáo kiểm thử trong PR đồng bộ trước khi chuẩn bị phát hành.

## Workflow CI/CD hợp nhất

[Workflow CI/CD](../../.github/workflows/deploy.yml) chạy kiểm tra backend và frontend trước rehearsal. Push vào main chỉ build, rehearsal và xuất artifact cùng SHA. Rehearsal cần biến hoặc secret VITE_VIETMAP_TILEMAP_KEY trong pilot-staging.

Chạy thủ công trên main với verify-iap để kiểm đăng nhập GCP qua WIF và IAP. Chọn deploy để yêu cầu VM tải đúng artifact đã qua rehearsal từ GitHub. [Runbook](../../infra/terraform-gcp/RUNBOOK.vi.md#phát-hành-thủ-công-bằng-github-actions) mô tả lệnh cài script Linux, quyền sudo giới hạn và rollback. Tách runner CI khỏi VM production trước khi bật quyền deploy.

Đã gỡ bộ script observability cũ trên EC2 và launcher relay GCP có lỗi dòng lệnh. Terraform AWS phục vụ rollback, công cụ migration rehearsal và cấu hình relay GCP vẫn có trong repo. Xem hướng dẫn relay trong [README hạ tầng GCP](../../infra/terraform-gcp/README.md).

CI frontend truyền source đã checkout qua git archive vào container Playwright dùng một lần. npm và Playwright ghi vào filesystem của container, được dọn bằng docker run --rm. Ngày 10/12 đã sửa quyền sở hữu các file root để lại trong workspace runner và kiểm tra user runner ghi được vào thư mục checkout.

## Native LiveKit trên staging

Xác nhận ứng viên và tuyến dùng Interpret khi khách chen lời. Xác nhận tuyến vẫn cần ROUTE verifier và các kiểm tra chủ phiên, revision và audio epoch. ACK, consent và các kiểm tra khi tạo chuyến giữ nguyên.

Worker giữ VietNote FP32 dưới cấu hình staging, sửa hàng đợi nhận dạng và cho phép chen lời ở lời chào. Cấu hình SMTP và thông tin xác thực thuộc môi trường triển khai. Merge PR chỉ chạy CI và rehearsal theo workflow, còn triển khai production cần kích hoạt thủ công.

## T6 · Telemetry Native LiveKit

Ứng viên dựa trên `5f8247a` có telemetry vận hành API/worker và playout quan sát từ browser, đã kiểm offline. [Cấu hình, phạm vi số đo và cổng release](../../infra/livekit-acceptance/PRODUCTION-OBSERVABILITY.vi.md). Chưa triển khai T6. Các blocker T5 vẫn cần được xử lý trước cutover production.

## Ứng viên LiveKit Native · 10/12/2026

LiveKit Native hỗ trợ cấu hình production bật tường minh; WebSocket vẫn mặc định. [Runbook production](../../infra/livekit-acceptance/PRODUCTION-RUNTIME.vi.md).

Dùng [cấu hình nghiệm thu cô lập](../../infra/livekit-acceptance/README.vi.md) để ghép đúng image API/worker và frontend. Bản này giữ các check quyền hiện tại và đường WebSocket mặc định trong production.

## Semantic observability trên release candidate Voice

RC bổ sung log ngữ nghĩa chỉ dành cho phiên Voice QA được cấp quyền, tách payload có giới hạn khỏi trace vận hành. WebSocket và LiveKit dùng cùng schema, có lệnh dựng lại timeline bằng session ID. Đọc [cấu hình, cách tra phiên và giới hạn](semantic-observability/README.vi.md) trước khi bật. Kiểm thử local dùng fixture, PostgreSQL tách riêng và OTLP loopback. Chưa kiểm delivery trên GCP của RC.

## Tích hợp Optimized V1 và main vào develop · 09/12/2026

Bản tích hợp giữ cập nhật tuyến và hiệu lực báo giá trong cùng giao dịch,
đồng thời giữ telemetry chẩn đoán chọn địa chỉ của nhánh tối ưu. Luồng
`/customer/call` mặc định dùng WebSocket. Native LiveKit cần bật cờ riêng
và trang `/dev/livekit` dùng cấu hình QA.

Đã kiểm trên PostgreSQL cô lập: nâng schema từ `018` lên `021`, giữ bản ghi
kiểm thử, chạy lại migration an toàn và xác nhận chốt bảo vệ WebSocket khi
tắt LiveKit. [Hướng dẫn LiveKit QA](LIVEKIT_SESSION_LOCAL.md).

## Task E · Consent booking trong AgentSession local

Đã bổ sung ACK cho offer hữu hạn trong native QA. Trên VM Linux, `valid`
tạo đúng 1 booking mô phỏng; `interrupted` trả 409 cho ACK sớm, 0 booking;
`replay` đạt sau khi worker giữ đọc WebSocket trong lúc phát. Lỗi heartbeat
trước đó chỉ xảy ra ở môi trường Windows.

Ca đổi lộ trình (`modify`): sau khi lộ trình và bảng giá đã có, câu "Tôi muốn đổi điểm đến sang Nhà thờ Lớn Hà Nội." (WAV tổng hợp bằng Google TTS, giọng vi-VN-Neural2-A, SHA-256 d450c7d1…ee16c) được nhận. Điểm đón giữ nguyên Nhà Hát Lớn Hà Nội Tràng Tiền, điểm đến đổi sang Nhà Thờ Chính Tòa Thánh Giuse (ứng viên số 1 do harness chọn). Quote cũ chuyển INVALIDATED, trạng thái phiên không còn quote hiện hành và lộ trình chưa xác nhận lại. PostgreSQL ghi 0 booking, 0 lệnh `CREATE_BOOKING`. Giai đoạn này chưa có offer nên chưa có bằng chứng consent để vô hiệu. Harness dừng ở một assertion cũ đòi lộ trình còn "hồ hoàn kiếm"; assertion đã sửa nhưng chưa chạy lại đầu cuối vì hết hạn mức TTS. Trạng thái cuối được kiểm sau từ PostgreSQL (modify-db-final-state.txt).

Giới hạn đã biết (chưa xử lý trong Task E):
- Ngắt lời nhầm: VAD và Adaptive Interruption chưa được đánh giá về tỉ lệ ngắt nhầm. Không có mẫu đo riêng.
- Echo cancellation: Chromium bật echoCancellation, noiseSuppression và autoGainControl, nhưng mic ảo PulseAudio trên một VM không phản ánh echo loa-mic thật.
- Độ trễ ngắt lời (thời điểm audio thực sự dừng) chưa được kiểm chứng. Ca `interrupted` chỉ chứng minh an toàn: ACK sớm trả 409 và 0 booking.
- Độ trễ end-to-end chỉ có 4 lượt trên một VM, đo đến audio đã giải mã trong Chromium, không phải benchmark.
- Đổi lộ trình chỉ kiểm ở giai đoạn đã có bảng giá và chưa có offer. Đổi điểm đến khi offer đang chờ chưa được kiểm.
- Kết quả STT và VietMap có biến thiên giữa các lượt (ví dụ "tôi trận số một", hoặc không tìm thấy Hồ Hoàn Kiếm ở lượt đầu). Cần chạy lại khi gặp.
- Hạn mức TTS QA đặt 20.000 ký tự, đã đặt trước 18.649 (số đặt trước). Không còn dư cho thêm một lần chạy đầy đủ. [Thiết lập và điều kiện nghiệm thu](../history/livekit-session-local.md#task-e--consent-booking-trong-agentsession-local)

## Address Selection · Phục hồi câu chọn số kèm tên rút gọn

LangGraph dùng câu hỏi xác nhận một ứng viên đã có khi số nói ra,
số do Interpret nhận diện và `menu_number` trùng nhau. Phần tên người
dùng nói phải khớp toàn bộ với đoạn tên Interpret trích và khớp theo thứ tự
với nhãn ứng viên. Lượt xác nhận tiếp theo cần ACK và danh sách còn hiệu lực.
Kiểm thử offline đạt 8 test và 37 subtest. Codex review độc lập và xác nhận
GO cho final validation trước khi tích hợp LiveKit. Kết quả chưa bao phủ
đầu ra Interpret thật của pilot hoặc ca 06 có action `CONFIRM`.

## Telemetry chẩn đoán LangGraph pilot

Span ghi tham chiếu HMAC của danh sách, ứng viên và địa điểm để đối chiếu
Autocomplete, Map Judge, Place và lựa chọn được đọc trong cùng cuộc gọi. Các event ghi
verdict, kết quả chọn và mã lý do. Đầu ra Interpret chỉ ghi operation
và cờ cho biết có số, tên, `menu_number` và hai số có trùng nhau không. DeepSeek ghi thời gian tới
headers, loại lỗi transport đã giới hạn và pha I/O khi nhận diện được.
Trace chưa đo socket reuse hoặc các mốc DNS/TCP/TLS riêng. Không xuất
payload, nội dung exception, địa chỉ hay credential.

Hai đề xuất cải thiện SELECT và deadline Interpret vẫn ở mức thiết kế.
Kiểm tra bằng test observability, graph và Jev hiện có trước khi dùng
instrumentation cho pilot. Kết quả pilot gốc và scorers giữ nguyên.

## Task D · LangGraph trong AgentSession local

Backend QA nhận transcript đã commit, tái sử dụng LangGraph và giữ một
lần thực thi cho mỗi lượt. Chromium xác nhận tuyến và nhận lời hỏi đặt
xe máy. Phiên đóng đúng sau bước này. DB ghi 0 booking, 0 bằng chứng phát
xác nhận đặt xe và 0 bản ghi chống lặp tạo booking. Kiểm thử tập trung
authority, dialogue và consent đạt 20/20.
[Cấu hình và bằng chứng runtime](../history/livekit-session-local.md#task-d--langgraph-trong-agentsession-local)

## Task C.3 · Aoede streaming trong AgentSession local

QA local nối adapter Google Aoede hiện có vào TTS native và giữ đường
unary theo cờ Google. Đã đo hai lượt thoại thật và ngắt audio ở
Chromium. Smoke vẫn PARTIAL do worker hết authority trước khi browser
kết thúc. [Cấu hình, kiểm thử và giới hạn](../history/livekit-session-local.md#task-c3--aoede-streaming-trong-agentsession-local)

## Smoke WebSocket Voice Pipeline · Phase 2 · 07/12/2026

**BLOCKED ở lượt phân giải địa chỉ.** Cùng bốn WAV của ca `happy-path`,
cùng runtime container trên GCP Singapore và hai PostgreSQL QA riêng.
Baseline `2b11d99b8302a76ea0774f6e58f21b25051a0c2f` chạy địa chỉ/Place
tuần tự và dùng DeepSeek cho judge/verifier. Optimized
`52d22959798c08abf2148129a452242da79adfb5` chạy hai cấp song song và bật
Jev cho cả hai tác vụ. Hai SHA có cùng prompt interpret, Google
Chirp 2/Aoede, telemetry và bộ đo của client. Preflight và ngân sách
của [driver journey](../../eval/release/qa_journey.py) nhận cả hai provider.
Smoke dùng [replay WebSocket hiện có](../../eval/voice/voice_replay.py)
vì ca WAV đã có oracle trong replay.

Trace lượt đầu là `959dfc4652c52441723e892ed8ed748b` và
`e58b0602d320206ad4bdb6aa989afd44`. Cả hai ghi HTTP 200 ở VietMap
Autocomplete/Place và map judge. Optimized ghi hai RPC
`jev-1.14.0` cho map judge. Cả hai vào `graph.reply.pickup_choices`
và dừng ở oracle yêu cầu đọc lại tuyến, vì audio tiếp theo dành cho
xác nhận tuyến. Không chạy lượt báo giá, chọn xe hoặc Consent Verifier.
Cả hai kết thúc với 0 booking, container QA đã dọn. Thiếu WAV cho câu
chọn đúng điểm đón trong nhánh hỏi lại và câu đồng ý có điều kiện hoặc sửa chuyến.

| Mốc lượt phân giải địa chỉ | Baseline (ms) | Optimized (ms) |
| --- | ---: | ---: |
| Google STT RPC | 947 | 908 |
| LangGraph | 4.433 | 3.034 |
| Interpret RPC | 1.440 | 1.669 |
| Phân giải hai đầu tuyến (wall time) | 2.856 | 1.198 |
| Map Judge RPC | 746, 521 | 255, 415 |
| VietMap Autocomplete RPC | 1.049, 134 | 183, 239 |
| VietMap Place RPC (min–max) | 46–49 (4) | 47–587 (6) |
| Google TTS RPC | 3.097 | 3.055 |
| Client bắt đầu gửi audio → nhận PCM hợp lệ đầu tiên | 15.927 | 14.440 |

Mốc client gồm thời gian gửi WAV theo nhịp, thuộc lượt hỏi chọn điểm
đón. Thiết bị phát dùng ACK mô phỏng sau khi client kiểm PCM đầy đủ.
Các RPC song song có thể chồng nhau. Một lượt mỗi cấu hình chỉ kiểm
đường chạy và phép đo, chưa đánh giá độ chính xác hoặc cải thiện tổng thể.

## Độ sẵn sàng đánh giá Voice Pipeline · Phase 1 · 07/12/2026

OpenTelemetry nhận các phase và kết quả HTTP của Jev. Span
`voice.provider.request` phân biệt interpret, map judge, consent verifier,
VietMap Autocomplete và Place. Span ghi provider, model đã khai báo trong
allowlist, thời gian RPC, mã HTTP, loại lỗi và token khi provider trả số liệu.
Đo VietMap tại lệnh gửi HTTP, sau khi lấy semaphore. Đo LLM qua lúc nhận đủ
HTTP body. Phép đo tách khỏi ledger và parse. Trace được lấy mẫu nên khi chạy
QA cần sử dụng chế độ lấy mẫu đầy đủ để đối chiếu từng request.

Đường WebSocket nối PCM đầu vào, STT, graph, TTS, chunk đầu và tín hiệu
client nhận chunk đầu theo cùng trace ID. Phép kiểm offline dùng STT/TTS
giả lập và client telemetry mô phỏng. Native LiveKit chưa có mốc client
nhận audio đầu tương đương. [Trace runtime](../../src/observability/runtime.py)
· [Kiểm thử](../../tests/test_api/test_observability_runtime.py).

Baseline lịch sử `59f870667dc26656fced09e9230938feac265b1a` đứng ngay trước
parallel pickup/dropoff `c567c3c`. Worktree trên `5227b35c3812492806651db7ddecb0922dfd0a0b`
đã có tối ưu đó, còn Place song song, hai tích hợp Jev và phần telemetry
đang ở working tree. Chưa có SHA optimized. Hai bản dùng để đo cần được
ghim trên cùng nền runtime WebSocket với cùng prompt interpret trước khi
đánh giá tác động của đúng bốn tối ưu.

Driver journey hiện có hỗ trợ audio qua WebSocket và PostgreSQL cô lập.
Preflight và bộ đếm LLM hiện chỉ theo dõi DeepSeek qua `actual.nlu.complete`.
Chưa có xác nhận về bộ WAV/manifest đã duyệt và có nhãn giao dịch để ghép
cặp hai build. Chờ session evaluation bàn giao các đầu vào và xác nhận
hỗ trợ đếm request Jev trước khi mở smoke GCP. [Driver](../../eval/release/qa_journey.py)
· [Quy trình QA](../../eval/release/QA_JOURNEY.md).

## Tích hợp Jev cho map judge và booking consent · 07/12/2026

Codex account 2 đã nối Jev System One `jev-1.14.0` vào hai adapter.
`GSM_NLU_MAP_JUDGE_PROVIDER` và `GSM_NLU_CONSENT_PROVIDER` chọn riêng
`DEEPSEEK` hoặc `JEV` và mặc định `DEEPSEEK`. Interpret giữ DeepSeek.
Hai adapter che PII trước khi gửi, dùng cùng ledger với interpret và dùng
một Jev client mỗi VoiceHost. Mỗi worker tái sử dụng session riêng, đóng
theo vòng đời host. Jev dùng connect/read 5/15 giây và tắt redirect.
Map retry đúng một lần với cùng payload nếu HTTP 200 sai định dạng.
Consent gửi một Choice với ba tiêu chí feasibility và trả verdict nghiệp
vụ hiện hành. Lỗi provider kết thúc theo đường xử lý lỗi hiện hành.

Kiểm offline tập trung cuối đạt 59 test và 10 subtest, bỏ qua 1. Lượt rộng
gồm graph và booking gate đạt 304 test và 385 subtest, bỏ qua 1. Toàn suite
offline đạt 1.158 test và 401 subtest, bỏ qua 157, lỗi 8. Cả 8 lỗi tái hiện
khi nạp các module liên quan từ Git HEAD, gồm một fixture warmup thiếu
cấu hình LiveKit, ba fixture manual fallback thiếu `call.id`, một kỳ vọng
đọc giá và ba kỳ vọng câu trả lời trong `test_reliability_edge_cases.py`.

Smoke GCP Singapore dùng container `--rm` từ image API `8a5658a` và overlay
tmpfs. Factory chọn `JEV,JEV`, map trả `PROPOSE dropoff-1` trên đúng bộ sáu
ứng viên trước Place (HTTP 200, 275,2 ms). Consent giữ riêng đã đóng băng
nhãn trước request và đạt 5/5. Đồng ý rõ → `AUTHORIZE`, đồng ý có điều kiện,
sửa và chọn lại → `DENY`, câu bỏ lửng → `UNCERTAIN`. False authorization
0/4. Đóng host rồi bỏ hai cờ và dựng lại đúng một lần. Factory chọn mặc
định `DEEPSEEK,DEEPSEEK`, map vẫn `PROPOSE dropoff-1` (HTTP 200, 1.305,3 ms)
và ca đồng ý rõ trả `AUTHORIZE` (HTTP 200, 1.723,4 ms). Ledger ghi 8 lần
gửi cho 8 HTTP 200. Docker xác minh container đã được xóa. Smoke dừng ở
adapter, 0 thao tác booking và 0 kết nối DB sản xuất. Các lỗi IAP và thiếu
OpenAPI trong overlay đã được xử lý trước lượt gọi provider.

Đọc tiếp [transport](../../src/services/voice_booking/jev.py),
[factory](../../src/services/voice_booking/host.py),
[map adapter](../../src/agents/voice_address_judge.py),
[consent adapter](../../src/agents/gsm_voice_understanding.py),
[eval](../../eval/address_ab/compare.py) và [test](../../tests/test_jev_voice_nlu.py).
Claude review độc lập sau bàn giao.

## Feasibility Jev cho booking consent verifier · 07/12/2026

Codex account 2 audit seam adapter và đối chiếu ba nhãn từ ví dụ hiện có
trong prompt verifier. Phép thử Singapore trên image `8a5658a` gửi đúng
một request mỗi model mỗi ca và cùng context đã che PII. Jev dùng một
Choice với `jev-1.14.0`. Cả hai model đúng 3/3, Jev có 0/2 false
authorization và kết quả khớp contract hiện hành.

Median RPC tới hết body là DeepSeek 888,45 ms và Jev 217,80 ms.
Ba ca xuất hiện trong phần ví dụ của prompt nên đây là kiểm tra tương thích,
không phải đánh giá trên tập giữ riêng. Chưa nối adapter vào VoiceHost
hay kiểm giao dịch end-to-end.

## Feasibility DeepSeek/Jev trên GCP Singapore · 07/12/2026

Đo từ container tạm trên VM GCP zone `asia-southeast1-a`, dùng image
`8a5658a`, adapter A/B hiện có và cùng ca QA sáu ứng viên. Mỗi model gọi
ba lần mỗi điều kiện, tổng 18 request HTTP 200, tất cả đúng ground truth.
Không thay đổi container đang phục vụ.

| Điều kiện | DeepSeek RPC tới hết body (ms) | Jev RPC tới hết body (ms) |
|---|---|---|
| Payload gốc, tái sử dụng client | 1.223,63 / 1.225,78 / 1.059,74 | 253,62 / 211,42 / 223,63 |
| Payload gốc, client mới | 1.000,54 / 1.110,39 / 1.194,67 | 238,60 / 242,14 / 265,65 |
| Biến thể câu dẫn, tái sử dụng client | 1.088,75 / 1.240,58 / 901,27 | 223,43 / 218,21 / 211,53 |

Lượt đầu của nhóm client tái sử dụng mở socket. Hai lượt sau và cả ba
biến thể tái sử dụng socket. DeepSeek báo 1.152 token cache cho payload
gốc và 640 đối với biến thể, với RPC chồng lấp giữa các nhóm. Jev không
trả số cache trong trường usage ghi nhận. Có thời gian tới HTTP headers,
chưa tách DNS/TCP/TLS. Trên GCP lượt Jev đầu chỉ 253,62 ms và ba client mới
đều dưới 266 ms. Chưa xác định nguyên nhân của mẫu Jev trên 5 giây ở local.

## Đối chiếu X-Ray và retest DeepSeek/Jev · 07/12/2026

Codex account 2 kiểm tra ranh giới RPC và cấu hình production. Worker bị
chặn socket trước khi gửi tới provider. Cùng phép đo hoàn tất từ tiến trình
local có mạng, đúng 5 request mỗi model, xen kẽ, trên cùng payload QA sáu
ứng viên. Mỗi provider có một HTTP session. Cả hai qua validator và đúng
ground truth 5/5.

Thời gian tới hết body, theo thứ tự request của từng model, là DeepSeek
1.360,48 / 728,72 / 939,73 / 1.045,70 / 649,18 ms và Jev
5.558,00 / 236,46 / 235,26 / 236,59 / 241,49 ms. Từ lượt hai trở đi đo thấy
cùng socket cho mỗi model. Jev lượt đầu chờ 5.556,78 ms tới HTTP headers.
DeepSeek báo 1.152/1.305 input token được cache ở cả năm lượt. Trace chưa
tách được DNS, TCP, TLS và thời gian xử lý provider, nên chưa xác định
nguyên nhân chung cho chênh lệch với X-Ray. So sánh chỉ mô tả ca QA này
và cấu hình local.

## A/B prompt interpret và feasibility Jev · 07/12/2026

Claude rút prompt `src/agents/gsm_voice_prompt.md` từ 17.187 còn 16.340 byte
khi chuẩn hóa LF. Một RPC DeepSeek mỗi arm trên cùng ca transcript QA cho
5.172 → 5.095 token đầu vào, 239 token đầu ra mỗi arm và 1.841,5 →
1.935,1 ms. Hai phản hồi đã parse giống nhau và đạt cả tám kiểm tra của
ca. Candidate được gửi với CRLF trong lần đo, còn baseline dùng LF.
Một lần đo mỗi arm chưa xác lập tác động lên latency. 58 test offline
đạt, 1 test bỏ qua.

Phép so sánh Jev và DeepSeek dùng cùng payload từ receipt QA 12 của
`hanoi-docker-a791bc5e`, gồm sáu ứng viên VietMap. Mỗi model được gọi đúng
một lần, HTTP 200, không retry. Cả hai trả verdict khớp ground truth
đã review và qua validator hiện tại. Tới lúc nhận hết body, DeepSeek
Flash mất 1.547,48 ms, Jev `jev-1.14.0` mất 5.972,00 ms. Tính luôn
adapter, hai số là 1.547,85 và 5.972,36 ms. Kết quả chỉ bao phủ bước
judge trước Place và một ca QA. Không đổi model hay định tuyến production.

## Song song hóa VietMap Place sau map judge · 07/12/2026

`src/agents/voice_address_judge.py` dùng pool riêng cho các Place lookup
sau verdict, vẫn qua giới hạn bốn request của map transport. Kết quả và lỗi
từng ứng viên được ghi theo thứ tự judge. Test xác minh các lookup chồng
nhau và giữ trace context. Trace trước sửa ghi ba RPC Place khoảng 39–40 ms
mỗi RPC. Mức giảm khoảng 75–80 ms ở một lượt tương tự là ước tính.

Claude audit prompt `interpret` và `map_judge` từ source và đối chiếu các
span X-Ray ở mục Observability E2E. Prompt giữ nguyên. Phép thử một ca Jev
so với DeepSeek có ca QA đã đối chiếu với payload và verdict kỳ vọng.
Môi trường hiện thiếu `TYPESAFE_API_KEY`, nên chưa thực hiện inference.
`eval/address_ab/compare.py` đã cập nhật cách dùng chuỗi prompt và tính hash
của prompt dùng để gửi.

## Ngữ cảnh sau khi ngắt LiveKit Native · 11/12/2026

Ứng viên staging từ `291869b` tách ngữ cảnh của menu và câu hỏi khỏi bằng chứng playback.
Khi khách chen lời, graph giữ nội dung còn phù hợp với revision và epoch, đồng thời vô hiệu
ACK của phản hồi bị ngắt. Tham chiếu tới menu ấy được đọc lại thành một đề xuất địa chỉ.
Graph chỉ ghi lựa chọn sau ACK mới và lời đồng ý với đề xuất đó. WebSocket giữ luồng hủy cũ.

### Lượt khách chưa rõ · 11/12/2026

Graph giữ menu địa chỉ khi khách trả lời chưa rõ và dùng luồng làm rõ hiện có để phát lại.
Địa chỉ ngoài danh sách và việc từ chối danh sách vẫn đi qua luồng riêng có bằng chứng rõ ràng.
Lượt mơ hồ giữ tuyến đã xác minh và câu hỏi offer hiện hành. Lần phát mới vẫn cần ACK hợp lệ
trước khi dùng làm bằng chứng chọn địa chỉ hoặc consent đặt chuyến.

## Barge-in AgentSession local · 07/12/2026

`src/services/livekit_worker/native_baseline.py` cấu hình native VAD,
interruption và RoomIO. `worker.py` đăng ký plugin trước khi tạo job
thread trên Windows và nạp model trong prewarm. Smoke Chromium tại
`frontend/tests/livekit/session-mic.smoke.mjs` đo hai luồng PCM bằng
AudioWorklet, đối chiếu giờ worker và xác minh owner, phòng và booking.
[Cách chạy và kết quả](../history/livekit-session-local.md#barge-in-agentsession-với-silero-local)

## Booking consent RTC trong QA cô lập · 07/12/2026

Đường RTC dùng lại VoiceHost để đối chiếu response và ghi AUDIO receipt.
ACK trình duyệt yêu cầu bearer của khách, khớp generation, epoch, revision,
response, số frame và offer. DB gắn receipt và final vào cùng phiên RTC.
ACK phát xong được ghi riêng với worker drain. Claude review độc lập
không phát hiện lỗi nghiêm trọng trong đường cấp quyền. Giới hạn còn lại
gồm API QA đơn tiến trình và hủy lời đang phát có thể đóng phiên.
[Contract và lệnh smoke](../history/livekit-session-local.md#booking-consent-rtc-trong-qa-cô-lập)

## Xác minh lại vòng đời nhiều lượt LiveKit · 07/12/2026

Hai lượt thật đã đạt trên `240b4cf` với heartbeat đọc snapshot không khóa hàng. Cùng phiên ghi 2 final, 2 lần graph và 2 phản hồi PCM ở browser, giữ epoch 1 và candidate điểm đến. Sau drain, lượt mới mở sau 59 ms. Phòng được dọn, 0 booking, confirmation hay receipt AUDIO. [Số liệu và giới hạn](../history/livekit-session-local.md#chạy-lại-trên-heartbeat-đọc-snapshot--07122026)

## Vòng đời nhiều lượt LiveKit local · 07/12/2026

Adapter RTC đã mở lại lượt thu khi worker drain đúng response, epoch và frame cuối. Smoke thật dừng sau một final và một graph vì worker timeout. Đã dọn call và phòng, ghi nhận 0 booking, confirmation và receipt. Heartbeat đọc snapshot không khóa hàng đã qua kiểm tra cô lập sau đó. Chưa chạy lại thoại thật, consent RTC vẫn đóng. [Kết quả và lệnh chạy](../history/livekit-session-local.md#smoke-hai-lượt-trong-một-phiên-rtc)

## VoiceHost qua LiveKit local · 07/12/2026

Một lượt với Google STT/TTS, DeepSeek và VietMap thật đã chạy qua RTC trên DB local. Trace ghi một final, một lần graph, worker drain 296 frame và 0 booking. STT nhận đúng Nội Bài nhưng đọc lệch VinUni, agent hỏi mốc gần điểm đến. Consent RTC vẫn đóng. [Cấu hình chạy và các mốc đo](../history/livekit-session-local.md#smoke-một-lượt-với-voicehost-thật)

## Hoàn tất cuộc gọi sau booking và CI pilot

Graph trả booking ID cho voice host sau khi backend xác nhận booking.
Điều này cho phép host kết thúc cuộc gọi sau ACK hoặc lần phát kết quả cuối,
kể cả khi khôi phục kết quả đã commit. Thoại tiếp tục chỉ khách xem mã trên
màn hình. Hồi quy Linux/PostgreSQL đã kiểm xác nhận thường, mất phản hồi
sau commit và luồng structured, mỗi ca chỉ tạo một chuyến mô phỏng.

Các test giá và evaluator nhận dạng wording đang chạy, gồm tiêu đề giá chung
và giá rút gọn ở danh sách. Vẫn đối chiếu đúng số tiền và loại xe, độc lập với
câu xác nhận giá chính xác. Dataset và bằng chứng đánh giá đã công bố giữ nguyên.

Pilot rehearsal dùng runner Linux self-hosted có Docker Compose và Python
3.11. Script tạo Compose project riêng để diễn tập migration. Xem workflow
khi đối chiếu artifact và kiểm tra `pilot-staging` nếu build thiếu biến môi trường.

## Gi?i h?n ch? c?a CI voice

B??c pytest trong CI v?n ch?y to?n b? suite, c? gi?i h?n 15 ph?t v? in stack
sau 60 gi?y c?a m?t ca b? ch?n. Smoke WebSocket/PostgreSQL ch? m?i s? ki?n
t?i ?a 10 gi?y v? b?o t?n s? ki?n c?ng c?c lo?i frame ?? nh?n. Ca legacy
thi?u `server.state.updated` hi?n b?o l?i r? r?ng. Khi s?a lu?ng legacy,
ch?y l?i `tests/test_api/test_voice_host_postgres.py` tr?n PostgreSQL c? l?p.

## DeepSeek · Điều khiển hội thoại có cấu trúc

B1 trên RC `1c854138` mở rộng guard từ chối offer đã nghe cho tiền tố
“không” lặp hoặc thiếu dấu phẩy. Replay hai payload browser synthetic chuyển
xác nhận đang chờ sang đóng, với 0 booking. Kiểm thử consent gồm phủ định có
điều kiện, thiếu ACK và sai revision, epoch, ID hoặc hash của offer. Xem
`src/agents/booking_consent.py` và `tests/test_api/test_voice_booking_consent_gate.py`.

B2 từ `16da98b` thu hồi offer đang chờ bằng thao tác backend sẵn có
trước khi tra bản đồ cho yêu cầu đổi tuyến rõ ràng. Tra cứu thất bại giữ
hai đầu tuyến, ứng viên và báo giá. Kết nối lại không thể phát hay ACK offer cũ.
Ghi địa chỉ kiểm tra dưới khóa call để bảo vệ offer mới cùng revision. Nếu
booking đã commit, graph trả chuyến hiện có. Xem replay B2 và kiểm thử
`test_explicit_route_edit_withdraws_only_the_bound_offer` cùng smoke PostgreSQL
`test_frozen_offer_correction_on_postgres` với provider fixture.

B4 chuẩn hóa `KEEP` có evidence trích đúng lời khách trong structured dialogue.
Chỉ vai `SET` cần tra cứu. Vai đã xác minh được giữ khi hỏi lại hoặc khi
provider lỗi. Cổng B2 chấp nhận mệnh đề giữ nguyên rõ ràng cho vai còn lại.
`UNCLEAR` vẫn cần làm rõ. Xóa điểm dùng thao tác bản nháp riêng `clear: true`.
Xem `test_structured_keep_canonicalizes_only_grounded_non_mutating_payload`,
`test_single_endpoint_edit_keeps_verified_sibling_and_withdraws_offer` và replay B4.

B5 gửi các lựa chọn xe của báo giá, thứ tự đã đưa ra, giá và ETA vào lượt Interpret.
Chuẩn hóa `SELECT + vehicle.SET` khi hai vai địa chỉ cùng `KEEP`. Chọn xe kiểm ID thuộc
báo giá hiện hành. Thiếu ID hoặc ID không hợp lệ thì hỏi về xe. Offer thay thế cần
playback và consent mới. Xem replay B5 và `test_structured_vehicle_selection_preserves_route_and_uses_current_quote`.

B6 giữ ngữ cảnh tìm địa chỉ khi provider hoặc Interpret tạm lỗi. SEARCH lưu
query trong `Proposal` hiện có trước khi tra cứu. Structured Interpret chỉ tiêu thụ
ngữ cảnh sau khi trả kết quả. Lỗi cấp nhập tay không thay câu trả lời chính.
Menu đã nghe vẫn qua kiểm tra revision và epoch. Xác nhận tuyến hoặc đặt chuyến cần
playback mới sau lỗi. Xem replay B6 và `test_temporary_errors_preserve_address_search_recovery`.

Bật bằng `GSM_STRUCTURED_DIALOGUE=1` trên voice host. Lượt DeepSeek hiện có nhận
hai lượt hội thoại gần nhất, câu hỏi/đề xuất và trạng thái địa chỉ. Graph chỉ
ghép chi tiết khi kết quả có `REFINE`. `REPLACE` truy vấn địa điểm mới.
Các lựa chọn vẫn gắn với danh sách đã phát. Quy tắc xác minh địa chỉ,
playback và xác nhận đặt chuyến vẫn áp dụng. Bản M1 xử lý khởi động lại
trong một giao dịch backend. Giao dịch xóa hai đầu tuyến và các ứng viên,
vô hiệu báo giá và xác nhận đang chờ, rồi tăng revision. Lượt voice trùng
dùng kết quả idempotency. Nếu đã có booking, thao tác giữ nguyên booking đó.
Nháp mới giữ lựa chọn người đi hiện tại. Mỗi lần khởi động lại hợp lệ tăng
revision ngay cả khi nháp đang trống.

Đặt cờ về `0` và khởi động lại API để phục hồi cách diễn giải trước đó.

A2.2a trên checkpoint M1 `09cb338` cho phép lựa chọn số trong chế độ structured
khi `number` và `menu_number` trùng nhau dù thiếu `name`. Decoder vẫn kiểm bằng
chứng lời nói. Graph vẫn kiểm danh sách đã phát, phạm vi lựa chọn và revision.
Replay hai bộ đầu ra DeepSeek đã lưu tăng từ 3/8 lên 4/8 lượt thực thi an toàn
ở mỗi nhánh. Suite decoder, graph và consent đạt 342 test, 354 subtest. Xem
`src/agents/voice_turn_semantics.py` và `tests/test_api/test_voice_turn_semantics.py`.
Ứng viên mới kiểm cục bộ, chưa tích hợp hay phát hành.

A2.2b thêm `SEARCH` cho menu địa chỉ đã phát trong chế độ structured. Tra cứu chỉ
đọc dùng lại Map Judge và Place. Nếu thu hẹp theo khu vực, graph chỉ ghép truy
vấn gốc gắn với đúng danh sách. Một ứng viên đã xác minh được đọc thành đề xuất.
Backend chỉ ghi sau khi khách đã nghe và xác nhận đề xuất ở đúng revision. Trường
hợp rỗng hoặc nhiều kết quả giữ truy vấn trong cơ chế làm rõ hiện có. `CHECK` nhà
ga giữ nguyên. Replay tám tình huống tăng từ 4/8 lên 6/8 lượt thực thi an toàn.
Kiểm tra dùng phản hồi DeepSeek thật và fixture VietMap. Phân loại độ chi tiết
địa chỉ và xử lý lời từ chối cả menu nằm ngoài A2.2b. Ứng viên chưa phát hành.

A2.2c dùng `REJECT_PROPOSAL` cho lời từ chối toàn bộ menu đã phát. Graph ẩn
các ứng viên bị từ chối trong hội thoại của phiên hiện tại, giữ hai đầu tuyến
đã lưu và dùng lại ngữ cảnh làm rõ để nhận `SEARCH` ở lượt sau. Khi khách chưa
chắc, graph hỏi một mốc cụ thể và dùng thang nhập tay hiện có nếu khách vẫn bí.
Replay tám tình huống đạt 8/8 trên tập kiểm soát. Đã kiểm chứng với phản hồi
DeepSeek thật và fixture VietMap. Chưa phát hành. Việc ẩn danh sách phụ thuộc
trạng thái hội thoại trong RAM, không ghi kết quả từ chối vào backend.

Quốc đã chốt bàn giao backend ngày 05/12/2026 trên bản local dùng REST 1.16.0 và PostgreSQL đến migration 018. [Mốc hoàn tất FE/BE](../../PROJECT_CONTEXT.md#hoàn-tất-bàn-giao-frontend-và-backend)

## Tích hợp nhánh production GCP vào main · 08/12

Ứng viên tích hợp lấy `main@12221ce` làm mốc và giữ hành vi đọc địa chỉ, giá và mã chuyến của main. Khi một lượt nói vừa chọn điểm đã nghe vừa cung cấp địa chỉ mới đã xác minh, backend lưu cùng giao dịch để tránh cập nhật một phần tuyến. Telemetry và bằng chứng đánh giá đi cùng nhánh production.

Kiểm tra graph, lời thoại, voice host và OpenTelemetry đạt 278 ca và 352 subtests. Ba ca PostgreSQL cần cơ sở dữ liệu kiểm thử và sáu ca Chromium cần bật chế độ kiểm thử. Xem `src/agents/voice_booking_graph.py` và `tests/test_api/test_voice_booking_graph.py` khi review nhánh tích hợp.

## Kết quả kiểm T-021 ngày 07/12/2026

SOL kiểm trên `Quoosc@6987ea160d232e2e6549e9db62ba9cdfcdc58d49` cùng thay đổi chưa commit. Checkout đã gỡ service và tên profile Mapbox/Valhalla khỏi đường chạy hiện hành. Dữ liệu chuyến cũ vẫn giữ nguồn định tuyến đã lưu. Ứng viên dùng VietMap cho tìm địa chỉ và định tuyến ô tô/xe máy.

| Kiểm | Kết quả |
|---|---|
| `docker compose config --quiet` và `docker compose --profile '*' config --services` | Hợp lệ. Stack local liệt kê PostgreSQL, API, web và các service khởi tạo theo profile. Không còn service Valhalla. |
| `docker compose -f compose.pilot.yml -f compose.production.yml -f compose.web.yml config --quiet` | Hợp lệ khi cấp tên image QA. Stack phát hành có PostgreSQL, Redis, migrate, API và web. |
| `npm --prefix frontend run check` | Typecheck, lint, 218 Vitest và build đạt. Vite cảnh báo chunk trên 500 kB. Bản build thử với `VITE_GSM_RELEASE_SHA` ghi đúng thẻ `gsm-release-sha` trùng `release.sha` của API QA. |
| `pytest tests/test_api/test_gsm_vietmap.py tests/test_api/test_gsm_vietmap_postgres.py tests/test_api/test_gsm_openapi.py tests/test_api/test_gsm_contract_pricing.py -q` | 85 ca đạt, gồm hai profile định tuyến, hai tên cấu hình cũ bị từ chối khi khởi động, VietMap qua PostgreSQL và hợp đồng REST 1.16.0. Các ca gọi provider dùng fixture. |

Docker Engine trên máy kiểm chưa phản hồi qua named pipe và cổng 8080 không có HTTP trong lượt này. Bộ tích hợp chạy trên Vite và FastAPI/PostgreSQL cô lập, không dùng volume dự án. T-021 đóng phần kiểm cấu hình trong repo. Quốc phụ trách xác nhận cấu hình môi trường đích. Sang phụ trách phát hành T-028, nâng schema và kiểm `/ready` đúng SHA trước nghiệm thu live. [VietMap](vietmap/RUNBOOK.md) · [Phát hành](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg) · [Reliability](../../eval/results/reliability/reliability-20261207.md) · [Phân quyền](../../eval/results/gate3/access-control-20261207.md)

## Kiểm cấu hình và quyền Gate 3 · 07/12

T-021 đã kiểm cấu hình Compose local/phát hành và 85 ca VietMap, PostgreSQL, pricing, OpenAPI. T-033 chạy hai lượt, mỗi lượt 8 ca đạt trên PostgreSQL cô lập. Tổng đài viên ngoài ca nhận 404 khi đọc và 409 khi nhận trùng. Khách khác nhận 404 khi đọc chi tiết chuyến và không nhận dữ liệu của chủ chuyến. Web `gsm-va2` tại SHA `8a5658a` đã kiểm hai khách và một tổng đài viên. Mã HTTP của luồng đã xác thực trong báo cáo lấy từ kiểm thử REST cô lập. [Ma trận quyền](../../eval/results/gate3/access-control-20261207.md)

## Production GCP · 06/12/2026

Bản API `8a5658a` phục vụ tại `https://gsm-va2.duckdns.org/login` từ 21:13:22 giờ Việt Nam. Đối chiếu bản xuất cuối với dữ liệu khôi phục trên 20 bảng PostgreSQL, gồm 24 booking, 730 bản ghi idempotency và 18 migration. RDB nguồn có 0 khóa còn hạn. Khi khôi phục, hai sổ usage Google và DeepSeek có lần lượt 1.484 và 475 dòng, khớp archive. Web dùng bundle từ `3703601e` với hostname và meta SHA cập nhật. Diff giữa hai commit không có thay đổi mã frontend.

Kiểm tra từ Internet xác nhận HTTPS 200 và nâng cấp WSS 101 khi chưa xác thực. Kiểm tra riêng trên VM GCP truy cập API bằng token synthetic và kiểm lời chào qua Caddy HTTPS/WSS bằng hostname production. Phiên smoke kết thúc, tài khoản synthetic bị vô hiệu hóa và không phát sinh booking.

Lỗi mở phiên web kéo dài 6 phút 19 giây kể từ lúc mở GCP. API còn tin địa chỉ proxy AWS. Sau khi cập nhật `FORWARDED_ALLOW_IPS` sang gateway Docker của GCP và tạo lại container API, kiểm OTP synthetic qua Caddy HTTPS đã cấp cookie `__Host-gsm08_session`, khôi phục phiên và đăng xuất. Kiểm lại từ Internet xác nhận 401 khi thiếu cookie ở origin đúng và 403 khi origin bên ngoài. SMTP TLS và AUTH đã kiểm riêng. Mã OTP trong phép kiểm được lấy bằng fixture trong tiến trình kiểm thử, nên phép kiểm này không xác nhận việc giao email đến khách.

AWS dừng API và worker ghi lúc cutover, giữ PostgreSQL và Redis riêng tư. Link web AWS trả 302 sang trang đăng nhập GCP từ 21:14:08. DNS khớp IP dự kiến ở các lần kiểm trước và sau cutover. Khách cần đăng nhập lại trên tên miền GCP. [Cấu hình hạ tầng](../../infra/terraform-gcp/README.md#production-gcp) · [Runbook và quay lui](../../infra/terraform-gcp/RUNBOOK.vi.md)

## LiveKit backend session local · 06/12/2026

Router join/heartbeat/release dùng Bearer GSM-08 và cờ local mặc định tắt. Migration prototype đổi sang `019`–`021`. Một lượt smoke trên PostgreSQL 16.16, LiveKit 1.13.11 và SDK Python 1.2.1 xác nhận owner đúng tài khoản seed, JWT đúng phòng và grant, SDK join/disconnect, owner `CLOSED`, hàng đợi cleanup xử lý xong và phòng vắng khỏi SFU. Một call WS riêng nhận `server.session.ready` trong cùng lượt kiểm.

Bước tiếp theo đọc contract phiên và cấu hình URL/ICE cho trình duyệt. Smoke chạy SDK Linux cùng mạng Docker. Chưa chạy worker, audio RTC, browser hay thử provider thật. [Contract và lệnh chạy local](LIVEKIT_SESSION_LOCAL.md) · [Smoke script](../../scripts/gsm_integration/livekit_session_smoke.py)

## Diễn tập migration production sang GCP · 06/12

Ứng viên GCP Singapore chạy API và web cùng SHA production AWS `3703601e`. Bản khôi phục PostgreSQL tách mạng khớp toàn bộ hàng trên 20 bảng. Diễn tập kiểm HTTPS nội bộ, WSS, SMTP AUTH, thoại synthetic 0 booking và sáu test giao dịch trên database cô lập. Cloud Trace và Cloud Logging đối chiếu theo cùng trace ID. AWS tiếp tục phục vụ và giữ quyền ghi. [Báo cáo](../../infra/terraform-gcp/REPORT.vi.md) · [Runbook cutover và rollback](../../infra/terraform-gcp/RUNBOOK.vi.md)

Lần cutover đầu ngày 06/12 đã đối chiếu dữ liệu sau khi khóa ghi. DNS chưa đổi trong cửa sổ thao tác, nên AWS mở lại sau 8 phút 02 giây bảo trì. Lần đó GCP chưa nhận ghi production. Sau đó, `gsm-va2.duckdns.org` được thử trên database cô lập trước khi thành tên miền production trong cửa sổ đã ghi ở trên.

## Nâng database và đóng gói ứng viên trước PR · 05/12

Database khởi tạo mới đã chạy đủ 18 migration và nạp 3.000 xe có tên tài xế. Trong diễn tập nâng cấp, script tạo dữ liệu theo đúng các cột của schema 010, sau đó mới dùng lệnh seed của phiên bản 018. Đã kiểm dữ liệu khách có sẵn, 48 xe Hà Nội của bộ cũ và trạng thái xe đã phân sau hai lần seed. Script kiểm cùng mã build giữa web và API, phiên HTTPS qua Nginx và phản hồi nâng cấp WebSocket. [Script diễn tập](../../scripts/rehearse_pilot_release.py) · [Cấu hình cho người nhận bàn giao](backend-catalog/INTEGRATION.md#env-dùng-chung-khi-bàn-giao)

Diễn tập bằng cấu hình Compose phát hành đã xác nhận OpenAPI 1.16.0, mã build FE/BE trùng nhau và WebSocket trả 101 với provider kiểm thử. Một lượt kiểm riêng với `GSM_RELEASE_VOICE_MODE=OFF` xác nhận API công bố luồng nhập tay và bản đồ, đồng thời tắt thoại AI và thoại tổng đài. Người triển khai kiểm OTP tới hộp thư và cấu hình provider của môi trường đích sau khi redeploy.

Chạy `pytest tests/` bằng PostgreSQL và Redis cô lập đạt 947 ca cùng 152 ca con trong Docker. Một bài đánh giá cần lệnh `git` để đọc phiên bản mã nguồn. Image QA thiếu công cụ này, bài đó đã chạy lại và đạt trên máy có Git. Chín ca tùy chọn bỏ qua gồm một ca Groq, hai ca phiên web HTTP/HTTPS và sáu ca trình duyệt dành cho voice host hoặc relay. Ruff và 48 fixture hợp đồng đạt.

## Đối chiếu bản local ngày 05/12/2026

API qua 8080 trả `ready` và OpenAPI `1.16.0`. Đã đối chiếu phương thức của hồ sơ, hủy chuyến, tuyến hành khách và đường xe đến đón với bản OpenAPI trong repo. PostgreSQL local ghi nhận migration mới nhất `018_booking_catalog_location`. Bộ kiểm catalog tái tạo được 3.000 xe tại 71 điểm tập kết. [Thao tác của web](backend-catalog/INTEGRATION.md#hồ-sơ-và-chuyến-đã-đặt) · [Schema](../database/DATABASE.md)

## Bản đồ xe đã phân tới điểm đón C6

`GET /api/v1/bookings/{booking_id}/pickup-approach` trả vị trí tập kết của đúng xe và tuyến VietMap tới điểm đón theo loại phương tiện. Booking giữ tọa độ đã chụp trong giao dịch phân xe, gồm đặt cho mình, đặt hộ, tổng đài viên và worker khôi phục pending. Chuyến cũ có thể dùng cùng `fleet_vehicle_ref` nếu vị trí của dòng xe còn khớp catalog cố định. Tọa độ đo đạc từ feed nằm ngoài nghiệp vụ này. [Hợp đồng](../contracts/apicontract.md) · [Vị trí catalog](../../src/gsm/fleet.py) · [Endpoint](../../src/gsm/bookings.py)

Khi hai vị trí trùng nhau, API trả `AT_PICKUP` và giữ ghim. Khi lỗi tuyến, `ROUTE_UNAVAILABLE` giữ tọa độ để UI có thể vẽ ghim và thử lại. API kiểm lại quyền và trạng thái sau I/O, trả 404 nếu nhân viên hết quyền và bỏ tọa độ xe nếu chuyến đã hủy. Tuyến được tạo riêng cho xe tới đón, có hạn hiển thị 5 phút và chỉ tồn tại trong phản hồi `no-store`.

Chạy migration `018_booking_catalog_location` trước khi cập nhật API. Cột mới để trống với chuyến cũ và không thay đổi cước, route của chuyến, hạn hủy, biên nhận hay dữ liệu đội xe. [Migration](../../src/gsm/migrations/018_booking_catalog_location.sql) · [Kiểm PostgreSQL VietMap](../../tests/test_api/test_gsm_vietmap_postgres.py) · [Kiểm phân bổ và quyền](../../tests/test_api/test_gsm_postgres.py)

Kiểm PostgreSQL cô lập đạt 10 ca liên quan, chạy lại 3/3 ca nâng cấp pending và hai khách tranh xe cuối. Hai profile định tuyến được xác minh qua HTTP fixture VietMap với tham số đúng thứ tự xe → đón. Kiểm provider lỗi và thử lại, ghim trùng, tọa độ catalog đổi sau đặt, feed riêng, hủy khi request đang chạy và thu hồi quyền tổng đài viên. Bộ adapter và hợp đồng đạt 65 ca. Ruff, kiểm tài liệu và `git diff --check` đạt.

## Phân xe từ catalog và mã chuyến

Khi xác nhận bằng nút, qua agent hoặc nhờ tổng đài viên, backend kiểm lại hạng xe, vùng phục vụ, khoảng cách đến điểm đón và tầm chạy. Cùng giao dịch ghi xe đã khóa, snapshot hiển thị, booking và biên nhận. Worker xử lý pending cũ bằng cùng cơ chế chọn xe. Xe đang được phân tiếp tục bị loại khỏi tìm kiếm. Hủy chuyến trả xe về catalog hoặc gỡ khóa để feed đo đạc quyết định khả dụng. [Luồng đặt và hủy](../../src/gsm/bookings.py) · [Chọn và giữ xe](../../src/gsm/fleet.py) · [Worker pending](../../src/gsm/dispatch.py)

`dispatch_snapshot` thêm `model_code`, `model_name`, `catalog_vehicle_code`, `plate_display` và `vehicle_source`. `driver_display_name` có thể `null`. Catalog quốc gia có 3.000 tên tổng hợp tất định theo `vehicle_ref`. `VN-SIM-…` là mã nhận diện catalog, còn nguồn hiện tại chưa có biển đăng ký đã được phép hiển thị. Lịch sử và chi tiết chỉ bổ sung trường thiếu từ đúng xe catalog gắn với bản ghi cũ. Tên đã chốt, mã đã lưu và biên nhận replay giữ nguyên. [Hợp đồng booking](../contracts/apicontract.md) · [Nguồn catalog](../../src/gsm/seed_data/fleet/README.md)

Mã chuyến mới bắt đầu bằng `GSM-`. Tra cứu chấp nhận cả `GSM-` và `GSM-DEMO-`, ưu tiên mã đã lưu khớp chính xác của khách. C5 và lời đọc mới dùng “tổng cước” cho giá của option đã chọn. “Giá tham khảo” vẫn có nhãn riêng. Biểu giá `PROJECT_DEMO`, điều phối `SIMULATED`, dữ liệu và nội dung xác nhận lịch sử giữ ngữ nghĩa gốc.

Nguồn hiện tại dùng các cột đã có và JSONB `bookings.dispatch_snapshot`. Sau khi cập nhật code, chạy lại `python -m src.gsm.db seed-pilot-catalog` trên đúng DB/vùng để bổ sung tên trống ở catalog đã nạp. Tên đã có, trạng thái khả dụng, phân bổ, quote và booking cũ được giữ. [Kiểm REST](../../tests/test_api/test_gsm_postgres.py) · [Kiểm quốc gia](../../tests/test_api/test_gsm_national_coverage.py)

Kiểm bộ PostgreSQL cô lập, quy tắc vùng và hợp đồng đạt 74 ca. Ca REST quốc gia dùng điểm công cộng ở Đà Nẵng với geocode và tuyến fixture. Bộ đọc cước và graph offline đạt 130 ca cùng 126 ca con. Bộ tạo danh mục `--check` đạt 3.000 xe ở 71 điểm tập kết, đủ tên và các cột khác khớp bản trước. Ruff và kiểm tài liệu đạt.

## Gợi ý điểm đến và thời gian phản hồi báo giá

Autocomplete dùng `focus` theo điểm đón đã lưu của người đi khi tìm điểm đến. Nếu chưa lưu điểm đón, chỉ SELF dùng ứng viên vị trí đã được cấp phép và còn hạn. Tìm có ưu tiên vẫn mở rộng khi ít kết quả, hỗ trợ địa danh ở tỉnh khác và xác minh đúng Place đã chọn. [Runbook VietMap](vietmap/RUNBOOK.md) · [Luồng tìm địa chỉ](../../src/gsm/quotes.py)

GET/POST của quote và confirmation trả `X-GSM-Request-Time` theo mỗi request, kể cả khi response body dùng lại biên nhận. Header hỗ trợ thời hạn trên web, quyền đặt và tính hợp lệ của báo giá vẫn do backend kiểm. Vitest và Chromium dùng fixture. Kiểm backend đạt 54 ca adapter và 15 ca PostgreSQL thật với VietMap mô phỏng. Kiểm PostgreSQL gồm SELF/OTHER, resolve đúng ref và replay giữ nguyên body. [Hợp đồng](../contracts/apicontract.md) · [Kiểm REST và PostgreSQL](../../tests/test_api/test_gsm_vietmap_postgres.py)

Bổ sung ví dụ `BookingMapRouteResponse` và mục chỉ số `getBookingMapRoute` cho tuyến ngắn hạn của chuyến đã đặt. Kiểm Swagger và hợp đồng đạt 11 ca. [OpenAPI](../contracts/reference/openapi.json) · [Ví dụ](../contracts/reference/examples.json)

## Xác minh địa chỉ có số nhà và sửa bản nháp C3

VietMap đối chiếu số nhà, đường/ngõ và địa bàn được nêu trong truy vấn tại cả Autocomplete và Place. Quy tắc dùng chung cho nhập tay và tra cứu phục vụ voice. `route-draft` cho khách xóa từng ô theo revision, đồng thời vô hiệu hóa giá và xác nhận cũ. Giữ tập ứng viên của khách đến mốc xác nhận tuyến để đổi lựa chọn trong lúc mạng chậm. [Hợp đồng](../contracts/apicontract.md) · [VietMap](../../src/gsm/vietmap.py) · [Kiểm REST và PostgreSQL](../../tests/test_api/test_gsm_vietmap_postgres.py)

Luồng voice xử lý kết quả Place chưa xác minh số nhà như địa chỉ cần làm rõ. Các ghim khác đã xác minh vẫn được giữ. Khi luồng trực tiếp đặt xe hoặc hỏi giá nhận `ADDRESS_NUMBER_UNVERIFIED`, trợ lý yêu cầu đọc lại số nhà, tên đường và bổ sung phường, xã hoặc khu vực. [Kiểm tra adapter voice](../../tests/test_api/test_voice_ui_qa_full_transcript.py) · [Hồi quy đặt xe và hỏi giá](../../tests/test_api/test_voice_booking_graph.py)

## Dừng đặt và hủy chuyến · 04/12/2026

Migration `017_booking_cancellation.sql` thêm dấu thời gian xác nhận và hủy, cùng trạng thái `CANCELLED`. Bản ghi cũ dùng mốc xác nhận hoặc tạo đã lưu nếu thiếu cột mới. `cancelBooking` kiểm đúng khách, khóa call rồi booking, giữ dữ liệu cước/tuyến, phát đúng một sự kiện và giải phóng xe mô phỏng trong cùng transaction. Với xe dùng feed đo đạc, chỉ xóa khóa phân bổ và chờ feed quyết định lại availability. `endCall` với `draft_only: true` dùng cùng khóa call để tránh dừng nhầm chuyến vừa tạo. [Hợp đồng và điểm nối agent](../contracts/apicontract.md#dừng-lượt-đặt-và-hủy-chuyến)

API với PostgreSQL cô lập đạt 38 ca trong `test_gsm_postgres.py`. Ca hủy kiểm trước hạn 1 μs, đúng hạn và sau hạn 1 μs, đồng thời và gửi lại sau hạn, quyền của khách khác, chuyến nhân viên đặt hộ, lịch sử và phân bổ. Suite schema và graph đạt 128 ca và 124 subtest. Agent có thể nối vào lệnh dùng danh tính khách sau khi đã xác định chuyến và nhận xác nhận rõ.

## Hồ sơ tài khoản · 04/12/2026

Chạy migration `016_account_avatar` trước khi phục vụ web mới. GET/PATCH `/api/v1/auth/profile` xác định người dùng theo JWT. Tổng chuyến dựa trên booking đã xác nhận của khách. Backend dùng `VITE_CLOUDINARY_CLOUD_NAME` để đối chiếu URL với cloud của frontend. Kiểm thử PostgreSQL đã xác nhận quyền riêng từng tài khoản, cập nhật từng trường, đọc lại sau đăng nhập và đếm một lần cho chuyến đặt hộ được gửi lại. [API hồ sơ](../../src/gsm/profile.py) · [Hồi quy PostgreSQL](../../tests/test_api/test_gsm_postgres.py)

Khi Vite mới dùng API local 1.15.0 và DB migration 015, popup nhận 404 vì image API thiếu route hồ sơ. Docker local đã nâng lên API 1.16.0 và migration 017, giữ nguyên volume và danh sách ID của 22 tài khoản và 16 booking. Lượt cập nhật chỉ migrate, không seed lại. Hai tài khoản seed QA đọc được đúng hồ sơ qua Nginx. Chuyến đã hủy vẫn đọc được theo chủ chuyến qua lịch sử và chi tiết, còn bộ đếm chỉ tính `CONFIRMED`. [Kiểm OTP và cookie](../../tests/test_api/test_gsm_web_session.py)

## Kiểm toán Guardrails & Safety · 04/12/2026

Rà các đường tạo chuyến trên `7223b69`, dùng fixture và PostgreSQL/Redis cô lập. Các đường màn hình, voice và tổng đài hội tụ ở giao dịch booking có scope, revision, proof và idempotency. Giới hạn chính là thu hồi phiên chưa truyền vào socket thoại, nguồn consent thoại và operator, cùng điều phối đối soát sau restart. Không sửa logic, cấu hình hoặc triển khai. [Báo cáo](GUARDRAILS-SAFETY-AUDIT.vi.md) · [Bằng chứng](guardrails-safety-verification.md)

## Cập nhật từ main lên production · 05/12/2026

Production chạy `3703601`, hợp nhất `origin/main@c592527`, `flow-debug@0072c36` và baseline observability `a39e53e`. Bản gộp giữ điểm GPS tách khỏi điểm đón đã chọn, kiểm địa danh cũ và telemetry, đồng thời nhận giao diện bản đồ, hồ sơ/avatar và hủy chuyến từ main. Hai file env cung cấp cùng ba biến Cloudinary public. Backend mặc định cùng tên cloud. Cloudinary xác nhận preset có tồn tại qua đối chứng file hỏng rồi từ chối file, không tạo asset.

SSM `0eaa7999-2016-4790-a8bc-5717739f76a7` sao lưu DB, áp 016–018 và phát hành API/web. PostgreSQL, Redis không restart. REST 1.16.0, `/ready` 200, WSS 101, vùng VIETNAM, 3.000 xe và bundle public đã đối chiếu. Smoke hồ sơ có xác thực và hai lượt thoại qua provider thật đạt, 0 booking. AWS có trace `1-eee40a94-3a318a56e712c4618b26c065` và `1-cb84e0ba-855f2444f2e6ca15d7a510bb`. Chưa thử upload avatar thành công từ UI production. [Nhánh phát hành](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/tree/Ama2352/prod-main-c592527).

## Observability E2E trên production · 05/12/2026

Đã phát hành `a39e53e` từ baseline `dddb69b` qua SSM `7e127de8-3323-4570-af04-5183b1b66673`. API và web khớp release, PostgreSQL và Redis giữ ID/thời điểm khởi động. Rollback giữ image ID và web index cũ trong `/var/lib/gsm08/observability-e2e-a39e53e736ae1497b8fa74f6a1c9c27725173036`, filter metric cũ được lưu riêng trước cập nhật. Code và script dùng nhánh `Ama2352/prod-observability-e2e`.

Các trace `1-5af9e15a-f1b2f43b8700c919baf7cfa5` và `1-adad09e7-1974b94d9883f4e30a6fc804` kiểm yêu cầu địa danh, DeepSeek/Judge/VietMap, làm rõ và ngắt thủ công. Chrome với WAV synthetic ghi `1-118cc8b5-86f034c098365c4ef20519c3`, từ dứt lời ước lượng tới server chốt theo PCM 1.280 ms, browser nhận khung đầu 4.815 ms, bắt đầu phát 5.522 ms và phát hết 11.282 ms theo đồng hồ Web Audio. Browser dùng proxy loopback chỉ để gắn nhãn xác thực synthetic; provider và WSS upstream là production. Các ca kiểm ghi 0 booking. Marker `voice.playback.completed` sau ACK hợp lệ thay cho `reply_started` làm nguồn `VoiceTurnsCompleted`. Sampling lượt thường giữ 10%, synthetic có chữ ký 100%. 279 backend test và 351 subtest, 205 frontend test và ca Chromium wire đã qua.

## Observability trên production AWS · 05/12/2026

API `dddb69b` triển khai riêng qua SSM từ baseline `b310cb8`. Image dựng trên EC2 từ digest baseline và patch nguồn vì Docker Hub từ chối push. Đã đối chiếu ID image, SHA `/ready`, WSS 101, và thời điểm khởi động của PostgreSQL/Redis trước và sau. Web index khớp. Backup image và cấu hình ở `/var/lib/gsm08/api-observability`. Nguồn và cấu hình nằm tại nhánh `Ama2352/prod-observability`.

Một lượt thoại synthetic chạy STT và WebSocket thật, hoàn tất với 0 booking. CloudWatch operational ghi `voice.turn.begin/end`, graph và playback với `traffic=synthetic`, `session_ref`, `turn_ref` và `trace_id`. Diagnostic báo `records_dropped=0`. `GSM08/PilotApplication` có điểm mới cho `ApiEligibleRequests`, `VoiceTurnsCompleted` và `TelemetryHeartbeat`. Trace X-Ray `1-14738b46-1e4eb3f4310ba97e87315d04` khớp log và có các đoạn STT, graph, playback. Truy vấn `traffic=normal` hoạt động, chưa có lượt thoại thường đã chốt trong cửa sổ xác minh ngắn. Metric filters tổng hợp hiện vẫn có thể tính smoke.

## Kiểm điều kiện nâng Chirp 3 · 04/12/2026

Điều tra bổ sung xác định điểm chặn nằm ở quyền phục vụ `Recognize` theo vùng của Google. Issue #549225473 mô tả cùng lỗi `403 PERMISSION_DENIED` với thông báo `It is no longer generally available` tại Tokyo và Singapore, dù Locations API công bố hỗ trợ và `us` chạy được. Issue dùng locale `ko-KR` trên một dự án khác và bản ghi công khai đang ở trạng thái `Assigned`. GSM-08 tái hiện kiểu lỗi này với `vi-VN`. Cùng danh tính production và endpoint Singapore gọi được Chirp 2, cùng danh tính gọi được Chirp 3 ở `us` và `eu`. Bằng chứng nghiêng mạnh về kiểm soát khả dụng phía Google theo vùng/model/locale. Việc Google thu hồi khả dụng chung hay áp hạn chế truy cập theo dự án vẫn cần Google xác nhận. [Issue #549225473](https://issuetracker.google.com/issues/549225473).

Ledger local lưu `PermissionDenied`, mã 403, `provider_reason=null`, `outcome_unknown=false` và mã nội bộ `authentication`. Mã nội bộ là ánh xạ chung của adapter. `provider_reason` đi qua bộ lọc và các lần thử production chỉ lưu chuỗi lỗi gRPC, nên không thể suy ra nội dung `google.rpc.ErrorInfo` thô. Dừng thử nâng cấp. Bước tiếp theo là chuyển bằng chứng SSM qua kênh Google Cloud Support riêng và hỏi rõ quyền `vi-VN/chirp_3/Recognize` tại `asia-southeast1`. [Ánh xạ lỗi Google](../../src/services/voice_booking/google.py).

Giữ `chirp_2` tại `asia-southeast1` trên production `b310cb8`. Locations API báo có `vi-VN/chirp_3` ở Singapore, Tokyo và Mumbai, nhưng `Speech.Recognize` thật dùng danh tính API production trả 403 ở cả ba. Hai vùng `us` và `eu` trả đúng nội dung trên hai WAV QA, nhưng tăng 867–1.641 ms mỗi lần so với baseline trên cùng host. SSM ghi phép kiểm ở các lệnh `dd9a19bb-5a1e-4f0d-8a6e-dc293583a99c`, `53d6862d-7730-4707-9a2a-5962ec6fc17e` và `d4402493-fca9-43c8-b2b5-174329d50863`.

Đối chứng local sáu WAV ở cấu hình Singapore/Chirp 2 và US/Chirp 3 giữ nguyên adapter, WAV và locale. Ba mẫu ViMD Bắc–Trung–Nam có tổng WER 7/84 → 6/84; mẫu Nam tăng 5/40 → 6/40. Trung vị thời gian adapter trên sáu mẫu tăng 1.279 → 2.359,5 ms. Review độc lập xác nhận số đo và quyết định dừng phát hành. GitHub Actions hiện diễn tập staging, còn phát hành production dùng SSM. `/ready` và cấu hình container được kiểm lại sau phép đo. [Cấu hình Google](../../src/services/voice_booking/google.py) · [Runbook phát hành](../../infra/terraform/README.md#đưa-ứng-dụng-lên).

## Cập nhật mini call lên production · 04/12/2026

Merge `b310cb8` có hai parent `7223b69` và `origin/main@8d96774`. Xử lý xung đột ở `BookingPanel.tsx` và `voice_booking_graph.py` để giữ chặn mở mini call khi đang hỗ trợ, sự kiện chuyển màn chọn xe sau báo giá, xử lý tuyến không hợp lệ, sửa điểm đón/đến và thoát hỏi lặp. Mini call dùng báo giá giao diện hiện tại. Chọn xe bằng giọng nói vẫn đi qua bước đồng ý trước khi tạo chuyến trong luồng này. [BookingPanel](../../frontend/src/modules/booking/ui/BookingPanel.tsx) · [Voice graph](../../src/agents/voice_booking_graph.py).

Kiểm bản gộp đạt Ruff, 433 kiểm thử backend và 351 subtest, 5 kiểm thử PostgreSQL cục bộ với 6 ca trình duyệt opt-in được bỏ qua trong suite này, typecheck, lint, 202 kiểm thử frontend và 4 kịch bản Chromium với dữ liệu giả lập. Chromium kiểm mini call dùng báo giá hiện tại và giữ màn biên nhận, thẻ hỗ trợ, vai trò tổng đài viên và khôi phục đăng nhập email.

Đã kiểm bản sao lưu trước triển khai. Sau triển khai qua SSM, API báo `b310cb8` và HTML cùng các asset khớp image. `/ready` trả 200, WSS trả 101, REST 1.15.0, restore không cookie trả 401, không Origin trả 403, cờ SMS tắt. Runtime giữ `VIETNAM` và thoại `FULL`. Smoke VietMap thật tại TP.HCM trả tuyến 1.077 m, có xe Eco đủ điều kiện trong catalog 3.000 xe mô phỏng. Đã xác nhận một operator đã xác minh đang hoạt động. Cuộc gọi qua mic, nhận thư OTP và relay thoại hai chiều chưa được thử trực tiếp trên bản production này. [Trang pilot](https://g08va.duckdns.org/login) · [Runbook](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg).

## Phát hành production Việt Nam · 04/12/2026

Merge `f972fe7` đưa `main@2610dd7` vào flow-debug, giữ sự kiện chuyển danh sách xe sau báo giá thoại, cách thử lại khi Judge trả sai cấu trúc, nhận diện tên địa phương cũ, cơ chế thoát hỏi lặp và ghim GPS. Bản gộp dùng COD-AB để chấp nhận vị trí trong nước, cùng lớp đối chiếu của main để phân biệt vị trí chưa xác minh với vị trí nước ngoài.

Diễn tập PostgreSQL nâng 010 → 015 và kiểm seed lặp giữ khách, 48 xe Hà Nội và trạng thái xe đã phân. Trước khi khởi động API production, đã sao lưu DB và cấu hình, nạp catalog Việt Nam rồi kiểm bốn hạng giá. Web và API báo cùng SHA, `/ready` trả 200, WSS trả 101. Kiểm trực tiếp được tuyến VietMap 1.077 m tại TP.HCM, một xe Eco đủ điều kiện, 3.000 xe mô phỏng và một tài khoản OPERATOR đã xác minh. Chưa thử chuyển màn bằng mic hoặc thoại hai chiều với tổng đài trên production. [Trang pilot](https://g08va.duckdns.org/login) · [Runbook](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg).

## Phát hành REST 1.15.0 trên pilot

Merge `2fa9f87` kết hợp `flow-debug` với `main` ở `bb236a9`. Các file graph, Judge và VietMap của bản sửa hỏi lặp giữ nguyên. Bản gộp giữ luồng lấy GPS của khách, lời chào theo điểm đón và màn hình kết quả đặt xe từ tổng đài viên.

Triển khai API và web từ cùng Git tree qua `GSM08-Pilot-Deploy`. Image API dùng lại môi trường Python của bản pilot trước với cùng hai file yêu cầu dependency. PostgreSQL được sao lưu trước khi nâng. Lượt diễn tập riêng giữ tài khoản sau migration 010 → 015 và giữ số bản ghi khi seed hai lần. Kiểm hồi quy thoại đạt 249 test và 351 subtest. Typecheck, lint và 179 unit test frontend đạt.

Production phục vụ đúng bundle web và OpenAPI 1.15.0. Đã kiểm migration 015, WSS HTTP 101, cấu hình DeepSeek và Google STT/TTS, nhập tay và thoại `FULL`. Còn cần thử âm thanh và GPS trên thiết bị thật, cuộc gọi giữa khách và tổng đài viên, cùng OTP qua inbox. [Trang pilot](https://g08va.duckdns.org/login) · [Runbook phát hành](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg).

### Chuyển sang màn danh sách xe sau khi báo giá

Hai phiên production đã ghi báo giá đặt xe nhưng không có sự kiện trạng thái ngay sau khi ghi. Với nhập tay được bật, web không dùng polling dự phòng và giữ màn cuộc gọi. Bản sửa phát `server.state.updated` ngay trong giao dịch ghi báo giá từ thoại để web đọc `current_quote_id`. Luồng chỉ hỏi giá vẫn tính giá độc lập và không tạo báo giá đặt xe. [Backend báo giá](../../src/gsm/quotes.py).

Production đã cập nhật `a53a308` qua SSM, gồm bản sửa báo giá và `main` ở `242f694`. Đã xác minh API healthy, đúng bundle web, `/ready` 200, WSS 101, REST 1.15.0, migration 015, `FULL` và `NONVOICE_PILOT`. Backend đạt 336 bài kiểm và 351 subtest. Frontend đạt typecheck, lint và 189 unit test. Chromium mô phỏng kiểm chuyển vai trò khi đăng nhập OTP và màn radar thành công. Các ca thoại hỗ trợ trên Chromium chưa ổn định. Đã cấp quyền `OPERATOR` qua lệnh `grant-operator` và xác minh quyền trong DB production. Chưa thử đăng nhập với quyền mới và cuộc gọi bằng mic trên production.

## C3 · Xác nhận điểm đã lưu

`confirmRouteButton` có thể bỏ ID ứng viên của ô đã lưu trong bản nháp cùng revision. API vẫn kiểm quyền, revision, vị trí và ID nào được gửi. Nếu ô đó chưa lưu địa chỉ, yêu cầu thiếu ID trả `CANDIDATE_INVALID`. Luồng thoại giữ hợp đồng hai ID hiện tại. [Hợp đồng](../contracts/apicontract.md) · [Kiểm PostgreSQL](../../tests/test_api/test_gsm_postgres.py)

## Diễn tập phát hành ứng viên Quoosc · 03/12/2026

Nginx trả SHA của web khớp với `/ready.release.sha`. Cùng cấu hình `VIETNAM` chạy cho API, migrate, seed và worker của profile legacy. Diễn tập dựng mốc `010` có khách và 48 xe Hà Nội, nâng `015`, kiểm catalog Việt Nam, seed lặp và giữ trạng thái của xe đã phân trước khi mở web. Bài kiểm PostgreSQL tranh xe cuối mỗi vùng Hà Nội và Việt Nam chỉ xác nhận đúng một chuyến. [Diễn tập](../../scripts/rehearse_pilot_release.py) · [Các bước phát hành](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

Kiểm độc lập toàn bộ `pytest tests/` với cấu hình CI trên Linux, PostgreSQL 16 và Redis 7.4: 918 đạt, 9 bỏ qua, 150 subtest đạt. Cổng catalog trong runbook đã cho chạy tiếp với dữ liệu hợp lệ và dừng trước khi mở web khi thiếu giá hoặc seed thất bại. Diễn tập dùng fixture tổng hợp cho dịch vụ ngoài và chạy trên volume riêng.

## Vùng đặt xe Việt Nam · 03/12/2026

`GSM_SERVICE_REGION=VIETNAM` dùng polygon địa giới thay cho khung Hà Nội. Cùng một quy tắc chạy qua Place, GPS, xác nhận tuyến, báo giá và đặt xe của khách, AI và nhân viên. Điểm đã xác định ở nước ngoài trả `OUTSIDE_VIETNAM`, ghim còn mơ hồ trả `LOCATION_UNVERIFIED`. [Nguồn và giới hạn địa giới](../../src/gsm/seed_data/coverage/README.md) · [Quy tắc API](../contracts/apicontract.md#vùng-đặt-xe-việt-nam)

Chạy `seed-pilot-catalog` ở profile `VIETNAM` để thêm bốn hạng giá `PROJECT_DEMO` và 3.000 xe `SIMULATED` tại 71 điểm tập kết. Giữ danh mục Hà Nội 48 xe, bản ghi đã phân và chuyến cũ. Nguồn đo đang hoạt động được chọn riêng với danh mục mô phỏng. Cự ly tới đón ước tính tối đa 10 km cho xe máy, 15 km cho ô tô. Khoảng tới đón, tuyến đã định tuyến và pin dự phòng đều tính vào điều kiện đủ pin. [Dataset, cách nạp và giới hạn](../../src/gsm/seed_data/fleet/README.md) · [Runbook giữ DB cũ](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

Docker local `p-081` cổng 8080 đã lên API 1.15.0 ở phạm vi `VIETNAM`. Migration 015 đã có trên volume cũ. Hai lần nạp catalog giữ đủ 48 xe Hà Nội với checksum dữ liệu như trước, 18 tài khoản và 12 chuyến tại thời điểm trước smoke. Sau smoke vẫn có 12 chuyến. PostgreSQL, Redis và trình giả lập đăng nhập tiếp tục trên container hiện hữu. Web và API được build lại và kiểm `/ready`. Ở Hà Nội và khu vực Dĩ An, VietMap thật trả tuyến và API trả báo giá theo catalog mô phỏng. Bộ kiểm PostgreSQL cô lập đạt 34 ca về phạm vi, VietMap và xác nhận tuyến.

QA dùng PostgreSQL cô lập. Chromium đặt một chuyến mô phỏng tại Đà Nẵng với định tuyến VietMap thật. Probe VietMap trực tiếp ở Gia Lâm, TP.HCM và tuyến Hà Nội–Bắc Ninh trả kết quả cho cả ô tô và xe máy. `.env` local đã đặt `VIETNAM`. Bản Docker đang phục vụ cần nạp catalog và cập nhật image khi phát hành.

124 ca trong nhóm national/VietMap/maps đạt trên lượt PostgreSQL. Lượt nhắm trúng cập nhật tiếp theo đạt 23 ca national, gồm đọc lại booking cũ sau khi chuyển vùng và nạp lại. Bảy ca dịch vụ dự phòng và kết quả báo giá đạt, bao gồm có tuyến xe máy nhưng hết xe trong khi ô tô thiếu tuyến. Các bài kiểm chủ động dùng fixture provider, ngoài probe và chuyến Chromium trên.

## Nhãn địa chỉ trong cuộc gọi AI · 02/12/2026

Formatter dùng chung cho tên ứng viên, lời đọc tuyến và tóm tắt xác nhận mới. Host áp cùng văn bản cho TTS và caption AI. VietMap dùng trường tên và địa chỉ trong cùng bản ghi khi nhãn chỉ có mã hoặc đơn vị hành chính. Ghim trùng nhãn sau khi làm sạch có mô tả để phân biệt. Không có migration và các confirmation cũ vẫn dùng ID, hash và proof đã lưu. [Formatter](../../src/gsm/address_labels.py) · [Kiểm VietMap](../../tests/test_api/test_gsm_vietmap.py) · [Kiểm TTS bằng fixture](../../tests/test_api/test_voice_host.py)

VietMap, graph đặt xe, consent gate, lời đọc chuyến và VoiceHost đạt 247 test và 124 subtest với dependency trong `eval/voice/requirements.txt`. Bài kiểm dùng dữ liệu tổng hợp và TTS fixture, chưa gọi nhà cung cấp thật.

## Phát hành trên g08va.duckdns.org · 02/12/2026

`GSM_RELEASE_VOICE_MODE` chọn `FULL`, `HUMAN_ONLY` hoặc `OFF` trên production. Quyền nhập tay và lấy điểm đón vẫn do `GSM_MANUAL_INPUT_POLICY` quyết định. API chạy một worker, yêu cầu WSS cùng origin và đợi migration xong. Diễn tập với PostgreSQL 16 và Redis đã nâng schema `010 → 015` và giữ bản ghi khách cũ. Chạy preflight theo mode, thử OTP, gọi hai máy và đo GPS khi công bố bản mới. [Runbook](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg) · [Diễn tập trong CI](../../scripts/rehearse_pilot_release.py)

Trong môi trường cô lập, Caddy dùng chứng chỉ thử, chuyển qua Nginx tới API. Kiểm tra qua HTTPS nhận `/ready` 200, OpenAPI 1.15.0, khôi phục phiên thiếu cookie trả 401, thiếu Origin trả 403 và bắt tay WSS trả 101. Hai phiên Chromium đã truyền âm thanh tổng hợp cả hai chiều và dừng khi đóng ca. Preflight cấu hình AI dựng được client Google với ADC thử. Nghiệm thu quyền STT/TTS, DeepSeek và âm thanh thực tế dùng tài khoản của host.

## Hồi quy relay HUMAN · 04/12/2026

Audit 8080 ghi nhận relay đóng socket tổng đài viên khi ngân sách ngắn cạn dù cửa sổ dài mới đếm 616 khung. Kiểm thử dùng đồng hồ giả tái hiện nhịp đều rồi một đợt nhận dồn, thất bại trên code cũ. Quota ngắn nay bỏ PCM vượt ngưỡng khi xử lý theo thứ tự, giữ số chỉ mục đầu ra liền mạch. Mọi khung, kể cả khung đã bỏ, vẫn được tính vào cửa sổ 15 giây và giới hạn đóng kết nối vẫn áp dụng. Khung quá tuổi trong lúc đọc quyền từ PostgreSQL cũng bị bỏ trước khi gửi. Host đo tuổi từ lúc đọc ASGI. [Voice host](../../src/services/voice_booking/host.py) · [Regression](../../tests/test_api/test_voice_host.py)

31 ca host đạt. Bộ relay dùng PostgreSQL cô lập có 44 ca đạt và một ca trình duyệt opt-in được bỏ qua. Ba lượt hai Chromium trên Docker 8080 đạt với PCM tổng hợp. Mỗi lượt chạy 15 giây hai chiều dưới tải trước và sau mất mạng dài, kiểm tắt/bật mic và giải phóng track khi kết thúc. Hệ thống giữ nguyên ca sau nối lại. Một lượt đặt hộ dùng VietMap thật với cước và điều phối mô phỏng, đối chiếu được chuyến trong lịch sử. Chưa kiểm hai thiết bị thật.

## Bỏ khung PCM đến dồn trong relay HUMAN · 02/12/2026

Build API `0ada6c4fd881` trên Docker 8080 đạt 57 kiểm thử host/profile. Lịch cố định 800 khung ở 50 fps với bốn lần dừng tới 1,75 giây và lịch lặp có lần dừng 2,5 giây đều qua. Lịch 75 fps kéo dài cạn cửa sổ và bị chặn. Chromium hai vai qua 60 giây với 22 lần chặn UI 750 ms và tiếp tục qua mất mạng, mute/end, VietMap, đặt một chuyến mô phỏng và kiểm lịch sử. Log server ghi bỏ khung chờ 104–117 ms và chỉ đóng mã 1008 sau `resolveHandoff` trả 200. Chưa kiểm thiết bị nghe nói thật.

Giới hạn chuyển tiếp giữ 60 khung/giây và ngân sách dồn 20 khung mỗi socket. Relay đóng nhầm kết nối khi lịch xử lý dồn khung vì trước đây bucket chuyển tiếp và bucket bỏ gói dùng chung mốc xử lý sau khóa. Lịch nguồn 50 fps, dừng xử lý từ 0,20 đến 1,50 giây của review độc lập tái hiện lỗi ở index 62.

Ở mốc 02/12, vượt một trong hai giới hạn nhận đều đóng socket với mã 1008. Xem [hành vi sau audit 04/12](#hồi-quy-relay-human--04122026). Mốc nhận lấy từ đồng hồ monotonic khi ứng dụng đọc khung từ ASGI. Host đọc trước tối đa một sự kiện trong lúc chờ khóa, SQL và gửi tới bên kia. Ngân sách ngắn là 150 khung, hồi 150 khung/giây. Cửa sổ trượt 15 giây giới hạn 920 khung nhận. Chuyển tiếp dùng 60 khung/giây với ngân sách dồn 20. Host bỏ khung chờ quá 100 ms kể từ lúc đọc ASGI và giữ chỉ số đầu ra liền mạch.

## Hạn phiên web theo vai trò · 02/12/2026

Cookie và PostgreSQL giữ cùng hạn cố định khi cấp phiên mới. Mặc định 7 ngày cho khách, 12 giờ cho tổng đài viên, cấu hình theo hai biến `GSM_WEB_SESSION_*_TTL_SECONDS`. JWT tối đa 900 giây và bị chặn ở hạn phiên. Restore giữ nguyên hạn gốc. Phiên đã cấp trước cập nhật hết hạn theo mốc cũ. Logout và khóa tài khoản tiếp tục thu hồi phiên. Lần nâng vai trò khách lên tổng đài viên thu hồi phiên web để áp dụng hạn mới sau OTP. Lệnh grant lặp lại giữ phiên tổng đài viên. Không cần migration. [Runbook OTP](otp-auth/RUNBOOK.md) · [Kiểm thử PostgreSQL](../../tests/test_api/test_gsm_web_session.py)

## GPS khách chia sẻ làm điểm đón trong ca hỗ trợ

`suggestPickupLocation` cho phép nhân viên đang giữ ca tra ứng viên từ đúng GPS khách chia sẻ gần nhất. Backend khóa call rồi handoff, kiểm điểm đo trước và sau truy vấn VietMap, và kiểm lần nữa khi nhân viên chọn ứng viên vào bản nháp. Tra địa chỉ giữ nguyên điểm đón đã chọn, báo giá và đề nghị. Ứng viên chưa chọn chỉ nằm trong receipt theo ca và bị tách khỏi ngữ cảnh khi trả ca hoặc kết thúc. Tọa độ trong điểm đón đã chọn giữ đúng tọa độ khách chia sẻ. Sử dụng schema và migrations hiện có. [REST 1.15.0](../contracts/apicontract.md#delta-1150--dùng-gps-khách-đã-chia-sẻ-để-tìm-điểm-đón)

Lượt kiểm PostgreSQL 16 với VietMap fixture đạt 12 ca về quyền, hợp đồng, khách tự dùng GPS và định vị trong ca. Ba ca nhân viên được chạy lại sau bổ sung kiểm ứng viên chưa chọn qua lần nhận ca kế tiếp, cả ba đều đạt.

Bộ hồi quy rộng hơn đạt 88 ca, gồm bảng giá/hợp đồng, bản đồ và luồng booking trên PostgreSQL 16 cô lập. Ca kiểm từ chối GPS khi đặt hộ được chạy lại riêng và đạt.

## Nhân viên đặt xe sau khi khách đồng ý bằng lời · 01/12/2026

Hai thao tác REST `confirmOperatorRoute` và `createOperatorBooking` khóa ca và kiểm tra đúng nhân viên được phân công trong `CLAIMED/HUMAN_ACTIVE`. Nhân viên chọn điểm, đọc lại tuyến và chốt sau khi nghe khách đồng ý. Nhân viên đọc đúng summary của option đang chờ rồi bấm đặt xe sau khi nghe khách đồng ý lần nữa. Khách xem booking trong lịch sử. Lời mời thoại chỉ cho phép nối âm thanh.

Migration `014_operator_verbal_consent.sql` thêm bảng audit liên kết thời điểm, danh tính và nội dung của từng quyết định. `operator_consent.py` ghi event nội bộ đã lược dữ liệu. `quotes.py` chốt tuyến từ bản nháp của server. `bookings.py` dùng cùng giao dịch kiểm revision, hạn báo giá, phân xe và ghi mã chuyến. Audit và receipt commit cùng booking. Khi trả về tự phục vụ, khách cần xem lại tóm tắt trước lần xác nhận mới.

Migration `015_operator_route_consent_scope.sql` giới hạn một quyết định tuyến theo ca và revision đã chốt. `context.operator_route_consent_revision` cho biết ca hiện hành đã có lời đồng ý với đúng tuyến và người đi. Tuyến được khách hoặc AI xác nhận trước đó vẫn cần lời đồng ý trong ca đã nhận. Sau khi nghe lời đồng ý với tuyến giữ nguyên, nhân viên có thể tiếp tục với báo giá và yêu cầu xác nhận còn hiệu lực. Khi nhận ca mới hoặc sửa tuyến, cần nghe lại lời đồng ý với tuyến.

Hai ca PostgreSQL 16 trong `tests/test_api/test_gsm_postgres.py` kiểm quyền, handoff sai hoặc đã kết thúc, cùng khóa gửi đồng thời, chặn khách và AI xác nhận trong ca đang giao, từ chối payload thiếu lời xác nhận, revision đổi, offer bị thay hoặc hết hạn, audit riêng, lịch sử khách và bằng chứng màn hình cũ. Bài test dùng giá và xe mô phỏng. [REST 1.14.0](../contracts/apicontract.md#delta-1140--nhân-viên-ghi-nhận-khách-đồng-ý-qua-lời-nói) · [Thiết kế DB](../database/DATABASE.md#khách-đồng-ý-qua-lời-nói-trong-ca-hỗ-trợ--migration-014)

Lượt hồi quy hợp đồng/giá, booking, bản đồ và relay trên PostgreSQL 16 cô lập đạt 92 ca, với một ca Chromium relay tùy chọn được bỏ qua. Sau khi bổ sung xóa biên nhận màn hình cũ lúc trả ca về ACTIVE, lượt kiểm lại bốn ca về consent, hợp đồng và claim/withdraw đều đạt.

Sau migration 015, bộ kiểm booking và hợp đồng/giá đạt 41 ca trên PostgreSQL 16 cô lập. Hai ca bổ sung giữ đề nghị cũ khi tuyến giữ nguyên, kiểm lời đồng ý riêng sau khi nhận lại ca, xác nhận lại sau khi đổi điểm và kiểm gửi lại xác nhận tuyến.

Trong ca đã nhận, các lệnh ghi mới từ tab tự phục vụ cũ hoặc AI trả `409 CALL_NOT_ACTIVE`. Kiểm đồng thời thao tác tạo báo giá của khách với thao tác chọn phương án của nhân viên giữ nguyên báo giá/đề nghị của nhân viên. Sau khi trả ca về ACTIVE, khách tạo đề nghị, xem lại tóm tắt và đặt chuyến theo luồng tự phục vụ. Lượt kiểm cuối trên PostgreSQL 16 đạt sáu ca về quyền ghi, chia sẻ vị trí, relay, receipt cũ, nâng cấp ca đã nhận và hợp đồng.

Bộ kiểm backend trên PostgreSQL 16 cô lập đạt 765 test và 150 subtest, 17 test bỏ qua. Trên Windows đã chạy module `test_release_benchmark.py` đầu lượt vì test thay đổi môi trường tiến trình có thể làm Git mất biến cấu hình rỗng khi benchmark đọc mã commit. Với bản Docker local, API và web đều healthy sau khi nâng schema từ 010 lên 015. Tổng số tài khoản, chuyến và xe trong volume cũ khớp trước và sau migration. Đã xác nhận API đang chạy có cả hai thao tác chốt tuyến và đặt xe theo ca.

## Nghiệm thu bản ghép G1–G6

Lượt tổng trên Quoosc ghi nhận API suite **587 passed, 17 skipped, 136 subtests**. Phần còn lại của `tests/` đạt **161 passed và 14 subtests**. QA Compose cô lập chạy hai trình duyệt riêng qua web, FastAPI, PostgreSQL và VoiceHost thật với tài khoản QA và tín hiệu âm thanh tổng hợp. Từ chối không mở mic hoặc socket. Sau F5 và lời mời thứ hai, hai đầu nhận ít nhất 2 giây PCM mỗi chiều. Mute/unmute hoạt động và END đóng socket, dừng các track.

Chưa thử hai người nghe nói trên hai thiết bị thật. Đội xe và giá trong lượt này dùng dữ liệu mô phỏng. SMS và đồ thị AI ngoài phạm vi. Bản ghép còn trên working tree, chưa commit hoặc deploy. [Runbook QA](HUMAN_RELAY_QA.md) · [Bằng chứng frontend](FE_HANDOFF.md#nghiệm-thu-bản-ghép-g1g6)

## Khả dụng thoại theo runtime

`/ready` công bố riêng `human_audio_available` và `ai_voice_available`. QA relay chỉ cấp HUMAN. Pilot không có VoiceHost báo cả hai tắt dù có URL cấu hình. API từ chối lời mời mới với 503 khi HUMAN tắt. GET, trả lời lời mời đã phát và replay cùng khóa vẫn theo quyền và trạng thái của ca. URL WSS riêng được giữ khi VoiceHost được khởi tạo, còn URL cấu hình đơn lẻ không chứng minh dịch vụ ngoài đang hoạt động. [QA relay](HUMAN_RELAY_QA.md)

`GSM_HUMAN_RELAY_ENABLED=true` bật cùng VoiceHost chỉ chuyển âm thanh người với người trong pilot phát triển loopback. Endpoint `ws://localhost:8080/api/v1/voice-stream` cần origin HTTP tương ứng trong cả hai allowlist; cấu hình local có thể giữ thêm các origin loopback đang dùng. Kiểm thử cấu hình, readiness, ticket và relay hai chiều đạt 30 ca trên PostgreSQL 16 cô lập, với một ca Chromium chọn chạy riêng. [Docker local](LOCAL_DOCKER.md#pilot-local-có-thoại-hỗ-trợ)

## Review tích hợp web G1–G6 · Quoosc

Migrations 011–013 tương ứng vị trí chia sẻ theo ca, consent thoại và snapshot đo đội xe. Gói hàng chờ đã kiểm hai ca PostgreSQL 16 cô lập và 12 kiểm thử hợp đồng/API/STT ở lượt riêng. Relay QA dùng profile cô lập, hai Chromium context và tín hiệu Web Audio tổng hợp qua VoiceHost và PostgreSQL. Cấu hình QA chỉ dành cho môi trường thử nghiệm. Nguồn snapshot được phép sử dụng và giá trị đo thực tế do nhóm Data cung cấp. Các kiểm tra này chưa xác nhận thoại trên hai thiết bị ở hiện trường, đồ thị AI hoặc SMS. [QA relay](HUMAN_RELAY_QA.md) · [Hợp đồng REST](../contracts/apicontract.md) · [Nhập đội xe](../../src/gsm/seed_data/fleet/README.md)

## Tìm kiếm hàng chờ và thời gian chờ tham khảo

`listHandoffQueue` nhận `q` để tìm mã rút gọn, mã lý do hoặc nhãn tiếng Việt. Cursor tìm kiếm gắn với từ khóa đã chuẩn hóa. Ca mốc được nhận hoặc rút vẫn làm mốc theo `requested_at,id`. PostgreSQL 16 QA kiểm A/B/C, cursor sai bộ lọc, đổi thứ tự khi nhận/rút ca và ngưỡng ETA 4/5 mẫu cùng lý do. Không cần migration thêm cho phần này. [API contract](../contracts/apicontract.md)

## Lời mời thoại hỗ trợ

Migration `012_handoff_voice_invitation.sql` thêm JSONB nullable. Hai thao tác REST mời và trả lời khóa ca trước khi kiểm quyền và đối soát idempotency. Voice relay đọc `voice_invitation.status` của đúng ca hiện hành và chỉ coi ACCEPTED là đồng ý. Claim giữ giá trị null, còn kết thúc hoặc giải quyết ca xóa lời mời. Ở mốc trước G5, phần web và VoiceHost còn chờ tích hợp. [Nghiệm thu hiện hành](#nghiệm-thu-bản-ghép-g1g6) · [API contract](../contracts/apicontract.md)

## Vị trí chia sẻ và hành trình trong ca hỗ trợ · 01/12/2026

Migration `011_support_location.sql` thêm vị trí gần nhất vào ticket đang hoạt động. `POST /api/v1/handoffs/{handoff_id}/location` xác thực khách sở hữu, thời điểm đo và thứ tự gửi. `GET /api/v1/handoffs/{handoff_id}` cho khách và nhân viên được phân công đọc. Khi rút, giải quyết hoặc kết thúc phiên, vị trí được xóa. Tọa độ không đi vào hàng chờ, sự kiện thoại hoặc bản nháp điểm đón.

Nhân viên được phân công có thể chọn ứng viên đã cấp qua `updateRouteDraft` theo ID và revision. Thao tác đảo điểm qua `swap` yêu cầu quyền khách. Xác nhận tuyến trong ca được giao theo REST 1.14.0. Đọc delta 1.12.0 trong [API contract](../contracts/apicontract.md) cùng OpenAPI, mẫu và kiểm thử `tests/test_api/test_gsm_maps_postgres.py`.

Ở mốc REST 1.12.0 trước G5, Ruff và 52 kiểm thử bản đồ, OpenAPI và nghiệp vụ giá đạt trên PostgreSQL 16 cô lập với provider fixture. Khi đó preflight dùng migration 011 và VoiceHost chưa chuyển tiếp `HUMAN_AUDIO`. Contract ở mốc này cũng chưa cấp tên công khai của nhân viên hoặc tọa độ xe trực tiếp. [Nghiệm thu hiện hành](#nghiệm-thu-bản-ghép-g1g6)

## Giao diện đăng nhập và OTP · 30/11/2026

Template `src/gsm/templates/login_otp.html` chuyển sang nền sáng, dùng mã dạng văn bản và giữ bản plain text. Nhóm pytest lọc SMTP đạt 3 ca, 2 skip. Bản xem trước Chromium dùng mã mẫu. Chưa kiểm giao diện trong inbox Gmail/Outlook thật.


## Phát hành pilot production ngày 02/12

Phát hành bản gộp thử `Ama2352/flow-debug` (`709d578`) với `main` (`5054166`) qua `GSM08-Pilot-Deploy`, bật voice. Image `ama2352/gsm08:api-flow-debug-709d578-main5054166` và `ama2352/gsm08:web-flow-debug-709d578-main5054166` được đưa lên theo digest. PostgreSQL đã có đủ migration 001–010 trước lúc triển khai.

Hai suite hồi quy graph và judge trên bản phát hành đạt 211 test và 351 subtest. Sau triển khai, `/login` và các asset trả 200, HTML khớp bản build, `/ready` báo VietMap, thoại, OTP và web session sẵn sàng, WSS mở được từ origin pilot. Cuộc gọi qua mic và nhận OTP qua inbox trên production còn chờ thử tay. [Trang pilot](https://g08va.duckdns.org/login) · [Runbook phát hành](../../infra/terraform/README.md#đưa-ứng-dụng-lên).

## Phục hồi khi voice hỏi lặp

Trace QA tuyến T3 Tân Sơn Nhất → T1 Nội Bài đã chốt đúng hai địa chỉ. Đối chứng chỉ đọc trả tuyến ô tô 1.677 km với 0 phương án xe, tuyến xe máy trả `PROVIDER_UNAVAILABLE`. Trước sửa, mỗi lượt tiếp theo gọi lại công cụ báo giá. Graph nay giữ bản nháp và chặn lượt tra tự động sau lỗi cùng revision. Luồng hỏi giá tham khảo giữ lỗi theo cặp địa chỉ và loại xe riêng. Khách có thể yêu cầu tra lại rõ ràng, đổi tuyến hoặc gặp tổng đài viên. Hai bước xác nhận tuyến và đặt chuyến vẫn dùng bằng chứng phát xong của phiên hiện hành.

Lượt bổ sung “Phạm Văn Đồng” được ghép trước địa phương “Thủ Đức”. Nếu tra chưa ra, agent phản hồi theo mốc vừa nói và giữ đầu tuyến còn lại. Lượt lặp cùng mốc không tự tra lại. `GENERAL_PLACE` gửi đúng đề xuất cho NLU và chỉ chấp nhận ID đã phát thuộc danh sách hiện hành. Ngữ cảnh NLU có câu đọc lại tuyến, danh sách, mục vừa được đọc, câu hỏi tùy chọn và các phương án xe đã đưa ra. Judge vẫn kiểm đúng schema và thử lại tối đa một lần khi phản hồi hoàn chỉnh sai JSON hoặc sai schema. Hết lượt thử, graph báo chưa xác minh được địa chỉ và đưa đường tiếp tục. [Graph](../../src/agents/voice_booking_graph.py) · [Judge](../../src/agents/voice_address_judge.py) · [Hồi quy graph](../../tests/test_api/test_voice_booking_graph.py).

Phạm vi bản sửa là backend thoại. Lượt bổ sung có số vẫn qua bộ kiểm căn cứ số nhà. Replay transcript trên QA với DeepSeek và VietMap thật đạt bốn ca về Gigamall Thủ Đức, bổ sung mốc Phạm Văn Đồng, chấp nhận điểm thay thế và tránh tự báo giá lại cho tuyến T3 → T1 sau lỗi.

Kiểm trong Docker cô lập đạt 542 test và 361 subtest, 1 test bỏ qua. Replay với NLU và công cụ mô phỏng đạt 240/240 ca, 795/795 lượt. Ruff và `git diff --check` đạt.

## Xác minh tên địa phương cũ khi tra địa chỉ thoại

Trace QA ngày 02/12 cho thấy DeepSeek giữ `Gigamall, Thủ Đức`, VietMap Autocomplete trả đúng trung tâm thương mại và judge đánh dấu `MATCH`. Place trả đúng địa chỉ ở phường Hiệp Bình nhưng không có cấp TP Thủ Đức, khiến backend loại ứng viên. Graph thoại nay chuyển bản ghi Autocomplete nội bộ cho Place theo đúng `ref_id`. Khi Place thiếu địa danh cũ, backend dùng trường hành chính có cấp từ `data_old` nếu hai bản ghi thống nhất thành phố hiện tại và không mâu thuẫn địa phương. Place vẫn phải qua kiểm số nhà, quốc gia và vùng phục vụ. Dữ liệu thô của Autocomplete không được gửi cho judge. [Xác minh Place](../../src/gsm/vietmap.py) · [Luồng thoại](../../src/agents/voice_address_judge.py).

Phép kiểm trong một tiến trình riêng dùng cùng phản hồi Autocomplete và Place thật. Mã cũ trả `CANDIDATE_INVALID`, mã mới giữ Gigamall trên đường Phạm Văn Đồng. Judge trong phép đối chứng dùng kết quả cố định để cô lập bước Place. QA trên cổng 5192 đã nạp bản sửa vào ngày 02/12. API `/ready` và trang `/login` trả 200, mã trong container khớp bản sửa. Cuộc gọi mic sau đó nhận “Gigamall, Thủ Đức”, đọc đúng tuyến tới Chợ Bến Thành và trả giá tham khảo. Bản sửa địa phương áp dụng cho luồng judge thoại. Chọn gợi ý qua token của UI chưa truyền bản ghi Autocomplete vào Place. [Hồi quy](../../tests/test_api/test_voice_ui_qa_map_judge.py).

Các suite VietMap, map judge, QA recovery, voice graph và giải mã ngữ nghĩa đạt 370 test và 349 subtest. Ruff và `git diff --check` đạt.

## Xác nhận điểm thay thế theo ngữ cảnh

Trong trace Gigamall trên bản QA ngày 02/12, đề xuất điểm đón đã phát xong. STT giữ “Đúng rồi, chính nó” và NLU báo `CONFIRM`, nhưng graph hỏi lại vì câu không khớp danh sách lệnh chọn điểm. Worktree `flow-debug` gửi vai trò, tên điểm, câu hỏi và trạng thái phát cho NLU dưới `ADDRESS_PROPOSAL`. Nhãn `ACCEPT_ADDRESS_PROPOSAL` chỉ áp dụng cho đúng đề xuất hiện hành đã phát xong và còn hiệu lực, khi lượt đó không có thay đổi cạnh tranh. Câu chưa rõ giữ đề xuất đang chờ. Lượt này lưu địa chỉ đã xác minh, tiếp tục các bước xác nhận tuyến và đặt xe riêng. [Graph](../../src/agents/voice_booking_graph.py) · [Prompt](../../src/agents/gsm_voice_prompt.md) · [Hồi quy](../../tests/test_api/test_voice_booking_graph.py).

Rà các ngữ cảnh còn thiếu. `GENERAL_PLACE` hỏi chọn một điểm nhưng loại danh sách này khỏi ngữ cảnh NLU mặc định. Khi khách hỏi lại một mục trong danh sách, NLU có danh sách số nhưng thiếu mục vừa được đọc riêng. `ROUTE` gửi câu xác nhận chung mà thiếu tên hai đầu vừa phát. Menu xe gửi toàn bộ phương án báo giá, có thể rộng hơn các phương án đã đọc khi hỏi chọn. Các câu hỏi tùy chọn lưu cờ chờ nhưng thiếu câu hỏi cụ thể. Bộ xác minh đặt chuyến đã nhận cả lời đề nghị và câu hỏi. [Nơi dựng ngữ cảnh](../../src/agents/voice_booking_graph.py#L855).

Các suite graph, consent, NLU, vai trò địa chỉ, QA recovery, host và transcript eval đạt 457 test và 359 subtest, một test được bỏ qua. Replay với NLU và công cụ mô phỏng đạt 240/240 ca và 795/795 lượt. Ruff và `git diff --check` đạt. Bản QA đang chạy có patch riêng. Nghiệm thu tiếp theo cần nạp cùng bản sửa vào QA cô lập rồi thử lời đồng ý ngay sau đề xuất Gigamall, sau khi phát xong và khi khách ngắt lời. Sang và Khanh phối hợp ở bước nghiệm thu thiết bị.

Khi có bốn phương án xe, `src/agents/voice_booking_graph.py` đọc mỗi tên, giá và thời gian đón một lần rồi hỏi “Bác chọn dịch vụ nào ạ?”. Graph `3cdbf71` và hồi quy trong `tests/test_api/test_voice_booking_graph.py` đã qua 228 test cùng 349 subtest ở bộ graph, speech và giá. Một phép đo Google TTS giảm 4,68 giây lời đọc. Mức tiết kiệm đầu cuối và độ dễ hiểu trên thiết bị còn chờ QA. [Lời thoại, giá và thời lượng theo đoạn](../../eval/results/qa-audio-journey-2026-11-30/nominal/vehicle-menu-comparison.json)

Khi DeepSeek trả sai cấu trúc đánh giá địa chỉ, graph giữ bản nháp trong PostgreSQL và hỏi lại phần cần tra. Khi kiểm lại luồng này, cần thử cả trường hợp GPS bổ sung một ứng viên nhưng giữ ID điểm đón cũ trong bản nháp. Lời thoại chỉ được đưa ra các lựa chọn còn phù hợp với yêu cầu hiện tại của khách. [Đối chứng và lệnh kiểm](../../eval/results/report.md#khôi-phục-hội-thoại-khi-deepseek-trả-sai-cấu-trúc-đánh-giá-địa-chỉ)

Khi graph đang chờ xác nhận một tuyến khách vừa nghe, một câu “Số hai” sẽ đọc lại hai điểm. Khách nghe xong rồi đồng ý mới chuyển sang báo giá. Khi câu hỏi hiện tại là danh sách lựa chọn, số thứ tự vẫn gắn với đúng mục đã phát. Đã kiểm hành vi này trên WebSocket và PostgreSQL ở commit `5a78c14`. [Đối chứng trước và sau sửa](../../eval/results/report.md#khách-nói-số-sau-khi-đã-nghe-tuyến)

## Sửa địa chỉ khi agent đang đề nghị đặt chuyến

Nếu khách nói “Được, mà đổi chỗ đón sang chỗ kia giúp tôi”, agent hỏi “Bác cho em xin điểm đón mới ạ.” và giữ điểm đến. Khi khách nói tên nơi thay thế, graph kiểm địa chỉ và vai trò trong chính câu nói, rồi đọc lại tuyến. Nếu người đi thay đổi, graph xử lý lại điểm đón theo người đi mới. Khách có thể sửa một đầu khác hoặc nói lại cả tuyến ngay ở lượt được hỏi.

Khi bộ hiểu câu nhận diện rõ khách đang sửa chuyến, graph có thể nhận thay đổi trước khi phát xong đề nghị cũ. Khi thiếu trường `offer_context_edit`, graph chỉ suy ra việc sửa một đầu từ địa chỉ có căn cứ sau khi đề nghị hiện tại đã phát xong. Trước khi áp dụng, graph đối chiếu trạng thái cuộc gọi, lượt phát và mã báo giá. Đặt chuyến sau khi sửa cần xác nhận tuyến, báo giá và lời đồng ý mới. [Đối chứng trên cùng bộ 12 ca](../../eval/datasets/vn-transcript-v1/README.md#đổi-địa-chỉ-khi-agent-đã-đưa-đề-nghị-đặt-chuyến)

Một ca kiểm riêng bắt đầu khi khách ngắt lời ở bước đề nghị đặt. Với “Khoan, đổi điểm đón sang Tràng Tiền”, agent tra điểm đón mới, giữ điểm đến rồi đọc lại tuyến. Hai câu “Khoan, ví dụ đổi điểm đón sang Tràng Tiền” và “Khoan, tôi đâu muốn đổi điểm đón sang Tràng Tiền” giữ nguyên báo giá. Bộ kiểm có dạng diễn giải cũ, bằng chứng là mệnh đề sau “Khoan” và bằng chứng là nguyên câu. [Đối chứng về báo giá và consent](../../tests/test_api/test_voice_booking_graph.py)

Khi khách ngắt lời để đổi một điểm, graph tra cứu ở chế độ chỉ đọc. Muốn ghi thay đổi, cần đúng một kết quả VietMap có tọa độ và mã địa điểm. Toàn bộ địa chỉ trong câu nói phải khớp một hoặc nhiều phần đầu trọn vẹn của nhãn bản đồ, bỏ qua khác biệt viết hoa. Nếu khách nói thêm lời dặn mà NLU gộp vào địa chỉ, có nhiều kết quả hoặc tra cứu thất bại, agent chỉ hỏi lại đầu đang sửa. Khi lưu, backend khóa cuộc gọi và kiểm lại đề nghị đặt còn chờ, đúng báo giá, báo giá còn hạn và phiên bản cuộc gọi còn khớp. Hai đầu tuyến cũ được giữ cho tới khi lưu thành công. [Xử lý địa chỉ](../../src/agents/voice_booking_graph.py) · [Điều kiện ghi](../../src/services/voice_booking/gsm_backend.py)

Ngày 30/11 nhánh tích hợp dùng bộ che định danh trước các request hiểu lượt nói, xác minh đặt xe và chọn địa chỉ của DeepSeek/Groq. Bộ che có vòng đời một request. Chỉ đầu ra hiểu lượt nói được khôi phục để graph đối chiếu trích dẫn với transcript của khách. Có thể kiểm thay đổi ở [adapter hiểu lượt nói](../../src/agents/gsm_voice_understanding.py), [adapter chọn địa chỉ](../../src/agents/voice_address_judge.py) và [bộ test quyền riêng tư](../../tests/test_pii_masking.py).

## Đề xuất một địa điểm đã xác minh

Khi khách yêu cầu một cổng mà bản đồ chỉ xác minh được tên cơ sở, agent nói rõ cổng nào chưa tìm thấy, đọc tên địa điểm khả dụng và hỏi khách có muốn chọn điểm đó để đón hoặc trả hay không. Khi hai kết quả cùng tên ở hai tọa độ, lời đề xuất phải cho khách biết đây là một vị trí theo bản đồ. VietMap không xác nhận đó là cổng khách đang đứng.

Chỉ chọn ứng viên sau khi khách nghe đề xuất rồi đồng ý. Khách có thể từ chối, cung cấp địa chỉ khác hoặc yêu cầu tổng đài viên. Nếu không có ứng viên phù hợp, agent hỏi thêm thông tin. Bước xác nhận tuyến và xác nhận đặt chuyến vẫn tách riêng. Luồng này bỏ các lượt Reverse phục vụ phân biệt mốc. Tra ngược tọa độ GPS của thiết bị vẫn dùng cho thao tác “Dùng vị trí hiện tại”.

QA dùng transcript qua WebSocket, API và PostgreSQL trong Docker, gọi DeepSeek và VietMap thật. Khi khách yêu cầu cổng số 37 Bệnh viện Bạch Mai, VietMap xác minh được bệnh viện trên đường Giải Phóng. Agent đề xuất bệnh viện. Khách từ chối, điểm đón vẫn trống và yêu cầu mới về Ga Hà Nội trả về danh sách mới.

Ca Mỹ Đình bắt đầu với hai ứng viên Place đã xác minh và điểm đến Hồ Hoàn Kiếm đã chọn. Trên bản cuối, khách nói “Dạ, dùng điểm này nhé”, agent chọn đúng ứng viên vừa đề xuất và đọc lại đủ hai đầu để khách xác nhận tuyến. Bốn cuộc gọi QA dùng tổng cộng 7 request DeepSeek, 4 Autocomplete và 6 Place, với 0 Reverse và 0 booking. Cùng một câu thoại, DeepSeek trả về hai cách hiểu khác nhau giữa hai lần chạy. Lượt cuối trả `KEEP` cho cả hai đầu. Test hồi quy tái hiện riêng trường hợp cả hai đầu là `UNCLEAR` đã gây hỏi lại điểm đến. Bộ 240 hội thoại mô phỏng đạt 795/795 lượt.

## Mốc gần hai điểm cùng tên và cách đọc điểm đón GPS

Các kết quả dưới đây ghi lại thử nghiệm trước khi đơn giản hóa luồng đề xuất.

Sau phản hồi thử nghiệm tại Bến xe Mỹ Đình, agent ưu tiên hai mốc có tên riêng dễ nhận ra. Khi khách đã nói chưa rõ và VietMap chỉ phân biệt hai vị trí bằng số nhà trên cùng đường, agent giữ nguyên cả hai ứng viên. Nếu chính khách đang ở chỗ muốn xe đón, agent hướng dẫn bấm “Dùng vị trí hiện tại”. Khách có thể yêu cầu tổng đài viên. Với điểm đến hoặc chuyến đặt hộ, phần hỗ trợ bỏ hướng dẫn GPS. Các lượt chọn số nhà ghi bên dưới thuộc bản thử trước thay đổi này.

Kiểm lại qua WebSocket trên Docker với hai ứng viên Mỹ Đình đã xác minh và Reverse thật. Sau “Không biết”, PostgreSQL giữ nguyên hai ứng viên và điểm đến Hồ Hoàn Kiếm, chưa chọn điểm đón hay tạo chuyến. Sau “Cho tôi gặp tổng đài viên”, hệ thống ghi đúng một yêu cầu hỗ trợ ở trạng thái `WAITING`.

Khi khách cần phân biệt hai kết quả cùng tên, mốc được đọc phải đến từ VietMap tại từng tọa độ. Tên và số nhà chỉ giúp khách nhận ra điểm đang chọn. Điểm đón được lưu vẫn là ứng viên gốc của khách. Nếu hai mốc trùng hoặc dữ liệu không đủ, agent có thể đọc hướng tương đối hoặc đề xuất hỗ trợ. Chỉ điểm đón lấy từ vị trí thiết bị của chính người đi được đọc là “Vị trí hiện tại”. Địa chỉ tra cứu chi tiết vẫn dùng để hiển thị và xác định tuyến.

Đã kiểm qua WebSocket với API và PostgreSQL trong Docker, DeepSeek và VietMap thật. Với một tọa độ công cộng dùng làm GPS thử nghiệm, cả câu xác nhận tuyến đến Hồ Hoàn Kiếm và lời báo giá Eco đều đọc “Vị trí hiện tại”. Điểm đón trong DB vẫn có nguồn `DEVICE_LOCATION`, tọa độ gốc và địa chỉ 2 Nguyễn Hoàng. Dừng trước khi đặt chuyến. Hai kết quả Reverse tại Bến xe Mỹ Đình trả về tên “2 Nguyễn Hoàng” và “4 Nguyễn Hoàng”, cách các điểm tương ứng khoảng 68 m và 84 m theo trường `distance` của VietMap. Cả hai tên đã được đối chiếu bằng Place. [Trường trả về của Reverse v4](https://maps.vietmap.vn/docs/map-api/reverse-version/reverse-v4/).

Với yêu cầu “Hỏi giá từ đây đến Ga Hà Nội” đã có GPS của chính khách, agent chỉ tìm Ga Hà Nội và đọc “Giá tham khảo từ Vị trí hiện tại đến Ga Hà Nội…”. Với hai ứng viên Bến xe Mỹ Đình, câu “gần số nhà 2 Nguyễn Hoàng” chọn đúng vị trí gần số nhà 2. “Số hai” khiến agent hỏi lại vì số nhà 2 thuộc lựa chọn thứ nhất. “Vị trí thứ hai” sau đó chọn đúng vị trí gần số nhà 4. Hai ca đều giữ nguyên Hồ Hoàn Kiếm và ghi 0 chuyến. Do hai lượt tìm Hồ Hoàn Kiếm tự nhiên gặp `JUDGE_INVALID_RESPONSE`, QA đã đưa các ứng viên từ VietMap Place vào trạng thái đầu của riêng hai ca này. Các lượt phân biệt mốc vẫn gọi Reverse thật.

## Kiểm thử địa điểm trên Docker ngày 30/11

Trên bản trước khi sửa cách hỏi mốc, QA đưa transcript vào VoiceHost qua WebSocket. API và PostgreSQL 16 chạy trong Docker riêng, DeepSeek và VietMap dùng API thật. Ca Ga Hà Nội → Hồ Hoàn Kiếm trả bốn lựa chọn xe. Sau khi khách chọn Eco và đồng ý đặt, DB ghi đúng một chuyến với đội xe mô phỏng. Ở TP.HCM, VietMap phân biệt hai nhãn Chợ Bến Thành, một nhãn có đường Lê Lợi. Khách chọn số một, xác nhận tuyến đến Bưu điện Trung tâm Sài Gòn và nhận thông báo chưa có xe khả dụng.

Ca cổng số 37 Bến xe Mỹ Đình tái hiện việc hỏi lặp. VietMap chưa xác định được cổng và mốc bổ sung. Khi khách nói “Không biết”, agent lại hỏi mốc. Tổng lượt kiểm bản trước sửa dùng 29 request DeepSeek và 36 request VietMap. Hai kết quả Place có cùng nhãn Bến xe Mỹ Đình và cách nhau khoảng 62 m theo trục đông–tây. Hai bản ghi đó không cung cấp tên cổng.

Trong bản sửa, QA đưa cặp kết quả Place đã xác minh vào trạng thái ban đầu của cuộc gọi rồi tiếp tục qua WebSocket với DeepSeek và VietMap thật. Với câu “Tôi đứng gần đường Lê Lai”, agent tra thêm, báo chưa xác định được mốc và đọc hai vị trí tương đối. Khách nói “Không biết” được hướng dẫn dùng vị trí thiết bị hoặc gặp tổng đài viên. Hai ca riêng chọn đông và tây lưu đúng hai tọa độ khác nhau, giữ Hồ Hoàn Kiếm làm điểm đến và đọc lại đúng phía. Chưa có lựa chọn thì điểm đón vẫn để mở và số chuyến ghi là 0. Bộ 240 ca transcript chạy riêng trên Linux Docker dùng ngữ nghĩa và công cụ giả lập, đạt 792/792 lượt.

Hai ca Chrome và PostgreSQL thật kiểm kết thúc cuộc gọi, dùng dịch vụ giọng nói và bản đồ giả lập để chủ động tạo lỗi phát câu cuối. Cả khi đọc xong mã lẫn khi TTS lỗi ở câu cuối, mic đều đóng, màn hình mở đúng vé và DB chỉ ghi một chuyến.

Luồng tự nhiên Nhà hát Lớn Hà Nội → Hồ Hoàn Kiếm ghi một chuyến Eco mô phỏng (27.521 đồng) sau xác nhận rõ ràng. Ca cổng số 37 → “không biết” đề xuất hỗ trợ, chỉ chuyển sang `WAITING` sau yêu cầu gặp tổng đài viên. Hai ca độc lập Ga Hà Nội → Hồ Hoàn Kiếm và Ga Đà Nẵng → Cầu Rồng gặp `JUDGE_INVALID_RESPONSE` khi kiểm tra kết quả của DeepSeek dù API trả HTTP 200. Dữ liệu chẩn đoán hiện có chưa xác định điều kiện hoặc ID nào sai. Các ca này chưa đi tới xác nhận tuyến.

Trên image cuối, câu “Tôi gần tháp đồng hồ màu tím của bến” sau câu hỏi mốc cho Bến xe Mỹ Đình dùng một request DeepSeek. Model trả `UNCLEAR` cho điểm đón. Agent dùng lại hai vị trí đã xác minh, đọc hướng tương đối và chuyển sang chờ chọn. Lượt này không tra bản đồ lại. Khi khách nói “Không biết”, agent đề xuất dùng GPS hoặc gặp tổng đài viên, giữ hai ứng viên điểm đón và một ứng viên điểm đến, chưa chọn điểm hay tạo chuyến. Cả đợt QA dùng 69 request DeepSeek (206.351 token vào, 9.644 token ra) và 101 request VietMap, gồm 10 lượt kiểm Place. Các phép đo này dùng transcript qua WebSocket. Chi phí trên hóa đơn và chất lượng nghe qua mic chưa được đo.

## Hỏi lại danh sách và giới hạn hiểu câu (local)

Graph có hành động chỉ đọc `RECALL_CHOICES` cho danh sách địa chỉ còn hiệu lực; kiểm cả yêu cầu nghe lại, hỏi một mục, quay lại chọn và hỏi giá theo loại xe. DeepSeek dùng giới hạn mặc định của provider ở bước trích xuất theo câu; judge địa điểm và verifier xác nhận vẫn dùng đầu ra hữu hạn. Khi bật trace, xem `deepseek.output_token_limit.*` để phân biệt JSON dừng do giới hạn với ý định chưa rõ. Đọc tiếp `voice_booking_graph.py`, `gsm_voice_understanding.py`, `deepseek.py` và [scorecard và cách đọc kết quả](../../eval/release/README.md). Thay đổi mới chỉ được kiểm offline; chưa có số đo Jev hoặc kiểm trên micro pilot.

## Nhãn địa chỉ trong lượt chọn ngày 29/11

Khi báo giá hoặc xác nhận tuyến, lời đọc giữ các thành phần hành chính trong địa chỉ đã lưu, kể cả hai địa danh cùng thành phố. Kiểm thử graph, voice host và lời đọc đạt 169 test, 124 subtest; 9 ca PostgreSQL bị skip. Giới hạn dữ liệu địa chỉ 500 ký tự vẫn thuộc hợp đồng chung.

Graph đọc đủ các thành phần của từng lựa chọn và nhận cả số kèm tên ghim rút gọn. VietMap Place trả ba biến thể tên Bến xe Mỹ Đình có lỗi. Adapter chuẩn hóa đúng ba bản ghi theo tên và địa bàn, giữ đường nếu có trong tên, giữ tọa độ và tham chiếu riêng. Phường hiện tại là Từ Liêm. Đã bỏ điều kiện 1.250 ký tự từng làm mất lựa chọn thứ ba. Test phát lại kiểm đủ nội dung cả ba nhãn dài. Hai suite graph và host đạt 157 test và 124 subtest.

Hai suite VietMap và voice graph đạt 159 test và 124 subtest. Đã kiểm nhãn bằng VietMap thật. Pilot đã chạy digest `sha256:f4a9803298e08365527bbd5be1407e9621678176758680beb6acd95a672fe4c7`, API healthy, HTTPS ready/login thành công. Còn kiểm âm thanh Chirp 3 qua cuộc gọi thật.

## Hạ tầng AWS cho pilot

Terraform tạo một EC2 Ubuntu với Elastic IP, cổng public 80/443 và IAM cho Session Manager. Cloud-init cài Docker Compose và Caddy để phục vụ React và proxy API/WebSocket cùng domain. Đã chạy `terraform fmt -check -recursive`, `terraform validate`, một test plan với AWS provider giả lập và kiểm YAML cloud-init sau khi render. Provider được nạp từ cache RCA vì sandbox chặn kết nối tới Terraform Registry. [Hướng dẫn dựng EC2](../../infra/terraform/README.md)

Pilot web + email OTP đã phát hành lên `https://g08va.duckdns.org`. EC2 chạy cặp image public `ama2352/gsm08:api-20261128120433-44d291bd` và `ama2352/gsm08:web-20261128120433-44d291bd` theo digest. SSM version mới thực thi Bash từ file với stdin đóng và dùng cú pháp GNU find hợp lệ để copy asset. Đã kiểm SSM exit 0, `/ready` báo OTP và web session sẵn sàng, `/login` và JavaScript trả 200, session HTTPS trả 401 khi thiếu cookie và 403 khi thiếu Origin. SMTP TLS và AUTH (235) đã qua từ container API. Còn chờ một OTP tới inbox và đăng nhập thật. Bản phát hành chưa bật voice. Npm audit lúc build báo 14 vấn đề trong dependency cài đặt, gồm 1 critical. [Các bước phát hành](../../infra/terraform/README.md#đưa-ứng-dụng-lên)

Đã phát hành voice qua cặp image `ama2352/gsm08:api-20261128132217-cf0ad703` và `ama2352/gsm08:web-20261128132217-cf0ad703`. Google WIF giới hạn IAM role `gsm08-pilot`. Terraform cập nhật IMDSv2 hop limit lên 2 và giữ token bắt buộc. Firewall được systemd yêu cầu trước Docker, chỉ cho bridge/IP của API truy cập metadata chuyển tiếp. PostgreSQL bị firewall chặn và Redis không tới được metadata. ADC dùng project mặc định của service account để tránh `USER_PROJECT_DENIED` khi cấp token. SSM xác nhận API lấy token Google, khởi tạo client STT/TTS và ghi được volume usage với giới hạn vẫn bật. Public readiness và login qua, WSS trả 101, session HTTPS với Origin hợp lệ và thiếu cookie trả 401. Chưa chạy cuộc gọi STT/TTS đầu cuối trên pilot. [Cấu hình voice](../../infra/terraform/README.md#phát-hành-từ-máy-build)

Bản frontend pilot `ama2352/gsm08:web-continuous-mic-f0c3f7dc` bật `VITE_VOICE_TURN_TAKING=1` trong Dockerfile phát hành, khớp cấu hình Docker local. Bản public trước sửa biên dịch cờ thành false, nên khách cần bật mic lại sau mỗi lượt. Bản mới giữ mic khi giao tiếp với agent. Review độc lập đã kiểm thay đổi. Hai ca Chromium mic giả đạt với cùng track qua các lượt và khi phục hồi lỗi TTS. SSM dùng cùng digest API đang chạy. Bundle public bật giữ mic, `/login` và `/ready` đạt HTTP 200, WSS đạt 101. Còn chờ xác nhận bằng mic thật trên pilot.

Đã phát hành backend `ama2352/gsm08:api-pilot-captions-c6bbb03c` bằng SSM và giữ cùng image web. Cấu hình EC2 bật `GSM_VOICE_PILOT_CAPTION_ORIGIN` cho origin chính xác của pilot và `GSM_VOICE_AUTO_BARGE_IN=1`. Caption chỉ qua WSS của khách đã xác thực, không có cursor hay bản ghi journal đầy đủ. Xác nhận route vẫn lưu ghim qua bước xác nhận, tách khỏi gợi ý địa danh. Review độc lập đạt. Hai suite host và graph đạt 147 test và 124 subtest. Kiểm digest và cờ runtime đạt, login/ready trả 200, WSS trả 101 cho pilot và 403 cho origin khác. Chưa kiểm caption và ngắt lời bằng mic thật trên pilot. [Hợp đồng voice](../contracts/voicecontract.md)

Pilot EC2 tạm tắt ngắt lời tự động để đối chứng luồng xác nhận tuyến. SSM cập nhật `GSM_VOICE_AUTO_BARGE_IN=0` trong `/etc/gsm08/compose.voice.yml` và chỉ tạo lại container API với cùng digest. Docker healthcheck và HTTPS `/ready` qua Caddy đều đạt. Nút ngắt thủ công vẫn được hỗ trợ. Còn chờ lượt thử mic thật với cấu hình này.

Pilot EC2 đã nâng trần TTS nội bộ từ 10.000 lên 15.000 ký tự sau khi dùng 9.928 ký tự. Bộ đếm tích lũy trên volume được giữ lại. Trần STT vẫn là 600 giây, ngắt lời tự động đang tắt. SSM xác nhận API healthy và HTTPS `/ready` đạt sau khi tạo lại container. Google TTS tổng hợp thành công một câu kiểm 87 ký tự và backend xác thực WAV.

Pilot EC2 chạy bản vá đồng bộ địa chỉ thoại từ `ama2352/gsm08:api-route-refresh-20261128223736` theo digest `sha256:806adbd15af3fb50c515d41ad8fb53cb82a14c862bb4d7600d5e8df65e4e36a5`. Bản vá thêm sự kiện tải lại snapshot vào image API đang dùng. SSM xác nhận đúng digest, đúng hàm đã vá, API healthy và HTTPS `/ready` cùng `/login` đạt. Pilot giữ auto barge-in tắt và trần TTS 15.000 ký tự. Còn chờ thử lại trên trình duyệt pilot.

Pilot EC2 triển khai `ama2352/gsm08:api-route-draft-20261128225055` theo digest `sha256:da0e594f2960fadfc38f0a8aecfc12be4ef0258250f7c0c20553b2640353599c`. Voice lưu ghim mà khách chọn từ danh sách đã đọc vào tuyến nháp, rồi phát sự kiện làm mới trước câu xác nhận hai đầu. Tạo báo giá vẫn yêu cầu xác nhận tuyến. Review độc lập đạt. Kiểm 164 test backend, 124 subtest và 4 test BookingPanel. SSM xác nhận bản vá, API healthy và HTTPS `/ready` cùng `/login` đạt. Còn chờ đối chứng mic và màn gọi trên pilot.

Pilot EC2 tự lưu điểm đón từ GPS cho phiên khách tự đặt xe khi có VietMap và voice đã cấu hình. Voice hỏi điểm đến khi đã lưu được điểm đón hợp lệ và hiểu câu tiếp theo trong ngữ cảnh điểm đến. Phiên vẫn chờ khách xác nhận tuyến. GPS không cấp quyền nhập tay hoặc tự bật mic. Đã kiểm 193 test backend, 124 subtest, 10 ca Chromium GPS và review độc lập. SSM xác nhận `api-gps-pickup-20261128230800`, `web-gps-pickup-20261128230730`, capability `/ready`, trang login và bundle mới. Chưa đối chứng GPS và mic thật trên pilot.

## Tích hợp develop vào PR #49

Đưa phần startup Docker của `0ee05c9` vào nhánh voice. Docker local giữ init DB, Firebase OTP và import usage ledger. API dùng VietMap và DeepSeek. Profile Valhalla chỉ dành cho thử nghiệm cũ. [Runbook](LOCAL_DOCKER.md).

## Demo MVP Docker dùng DeepSeek

- Trên Windows, mở [`start-mvp-demo.cmd`](../../start-mvp-demo.cmd) để dùng cấu hình local có sẵn tại `.venv/mvp-docker/demo.env`. Launcher khởi động Docker Desktop khi cần, build stack `gsm08-mvp-deepseek`, seed dữ liệu demo và mở trang đăng nhập khi frontend trả HTTP 200.
- VoiceHost dùng DeepSeek Flash cho hiểu câu, kiểm ứng viên VietMap và kiểm xác nhận đặt xe. Các kiểm tra phát lời, revision và ghi booking vẫn do graph và backend thực hiện. Replay lịch sử khai báo riêng client Groq để giữ cơ sở so sánh. [Định dạng DeepSeek Responses](https://api-docs.deepseek.com/api/create-response/).
- Profile Docker dùng [compose.pilot.yml](../../compose.pilot.yml) và [compose.mvp.yml](../../compose.mvp.yml) theo thứ tự đó. Chọn project riêng, cổng frontend/API loopback, file cấu hình server qua `GSM_PILOT_ENV_FILE`, cùng đường dẫn ADC `GSM_MVP_GOOGLE_ADC_FILE`. API cần `DEEPSEEK_API_KEY` và `VIETMAP_API_KEY`. Build bằng `up -d --build`, sau đó seed bằng `run --rm --no-deps migrate python -m src.gsm.db seed`. Frontend chạy `dev:live` và dùng tài khoản kiểm thử qua `/dev/login`.
- Stack local `gsm08-mvp-deepseek` pin frontend trên `5190` và API trên `58086`. Chromium đăng nhập, mở cuộc gọi, bật mic giả với WAV tuyến công cộng và nhận phản hồi Google TTS qua WebSocket. Trace xác nhận Google STT, DeepSeek và kiểm hai đầu tuyến với VietMap. Typecheck trong container frontend đạt. Bộ kiểm backend và replay đạt 252 test, 134 subtest và 1 skip. [Frontend demo](http://127.0.0.1:5190/dev/login).
- Bật caption trong Compose MVP. Vite chuyển tiếp riêng WebSocket thoại tới loopback của API trong cùng network namespace. VoiceHost giữ kiểm tra nguồn loopback và caption chỉ tồn tại trong phiên. Chromium chạy lượt nói bằng WAV và xác nhận khung hội thoại hiển thị cả khách và AI. 25 test VoiceHost và typecheck frontend đạt.

## Tích hợp tra địa chỉ thoại vào demo MVP

- Khi lưu một lô ứng viên do voice xác minh, backend phát một `server.state.updated` với revision cuối trong cùng giao dịch. Màn gọi tải lại snapshot và hiện hai địa chỉ khi mỗi đầu tuyến có một ứng viên, trong lúc chờ khách xác nhận cả tuyến. Test PostgreSQL kiểm sự kiện duy nhất qua rollback và retry, test BookingPanel kiểm hai nhãn trước xác nhận. Đã chạy 155 test backend, 124 subtest và 3 test BookingPanel.
- Dùng cùng luồng kiểm ứng viên VietMap cho VoiceHost chính và trang transcript. Graph tra trước khi chỉnh tuyến, giữ đề xuất theo phiên, revision và lượt phát, rồi ghi các đầu tuyến đã kiểm trong một giao dịch. Giữ cơ chế xác nhận tuyến và đặt xe đang dùng. Chế độ nhập tay, chỉ hỏi giá và bản đồ khác tiếp tục đi theo các đường hiện hành.
- Kiểm bản ghi tuyến và báo giá khi tra cứu rỗng, khi provider lỗi và khi khách chưa chọn. Kiểm khách đổi một đầu tuyến, chọn vị trí thay thế sau khi nghe và cần xác nhận lại tuyến trước khi đặt xe.
- Bộ kiểm graph, host, decoder, judge và PostgreSQL đạt 255 test và 124 subtest. PostgreSQL xác nhận rollback cả hai đầu khi lần ghi thứ hai lỗi, cùng lượt gửi lại trả đúng revision cũ và lượt dùng revision cũ bị từ chối.
- Chromium chạy graph MVP với DeepSeek và VietMap. Ca AEON → cổng 1 Bạch Mai giữ revision 0 trước lúc chọn, đọc lại tuyến sau “Ok, chọn điểm này đi” ở revision 2 và giữ hai đầu tuyến khi hỏi thêm mốc ở sảnh. Với Groq mặc định, ca này hỏi thêm “Số 1” để chọn đúng AEON vì model đưa cả cửa hàng vào danh sách. Một lượt hỏi tiếp về sảnh gặp lỗi hiểu câu và giữ nguyên revision. Các lượt live dùng transcript và ghi 0 booking. [Thử graph MVP với Groq](http://127.0.0.1:8041/voice-qa/booking-transcript.html).

## Thử transcript với VietMap

- Agent giải thích rằng chưa tìm thấy đúng vị trí khách yêu cầu ban đầu trên bản đồ. Agent đọc địa chỉ thay thế bằng một câu riêng, sau đó hỏi khách muốn chọn điểm này hay tìm theo một mốc khác. Demo nhận cả câu chọn có từ đệm như “Ok, chọn điểm này đi”. “Ok” đứng riêng giữ đề xuất ở trạng thái chờ. Kiểm thử hồi quy đạt 26 ca. [Bản QA transcript](http://127.0.0.1:8034/voice-qa/booking-transcript.html).
- Demo transcript tra VietMap trước khi gọi thao tác cập nhật địa chỉ. Nếu VietMap thiếu cổng có số đã nêu, demo có thể đề xuất vị trí tổng quát đã xác minh tại cùng địa danh. Nếu chưa có vị trí phù hợp, demo hỏi thêm mốc và dùng câu trả lời để tra tiếp trong cùng ngữ cảnh. Trong lúc hỏi, tuyến, báo giá và xác nhận đang có vẫn giữ nguyên. Vị trí đề xuất chỉ đi vào giao dịch tìm địa chỉ hiện hành sau khi khách đã nghe câu hỏi và nói “chọn điểm này”. Nếu ngay từ đầu khách nêu cả hai đầu tuyến, đầu tra được có thể đi cùng lựa chọn đó. Mốc và lựa chọn dở dang chỉ dùng trong phiên QA. [Xử lý phục hồi](../../src/agents/voice_address_recovery.py) · [Kiểm tra graph](../../tests/test_api/test_voice_ui_qa_recovery.py).
- Chromium chạy luồng AEON Long Biên → cổng 1 Bệnh viện Bạch Mai với DeepSeek, VietMap và PostgreSQL QA. Lời đề xuất vị trí phía đường Giải Phóng và câu “đúng rồi” giữ revision 0. “Chọn điểm này” lưu một ứng viên mỗi đầu tuyến và chuyển sang xác nhận tuyến ở revision 2. Câu “đang đứng ở sảnh trung tâm” hỏi mốc nhìn thấy, giữ revision 2 và hai ứng viên. Phiên ghi 0 booking. Test graph dùng backend giả cũng kiểm báo giá và xác nhận còn hiệu lực trong lúc hỏi. Bộ kiểm liên quan đạt 132 test và 124 subtest. [Bản QA cổng 8030](http://127.0.0.1:8030/voice-qa/booking-transcript.html).
- [Bản hỏi khách chọn ghim ở cổng 8026](http://127.0.0.1:8026/voice-qa/booking-transcript.html) yêu cầu judge đánh giá mọi ID VietMap. Graph hỏi chọn khi nhiều ghim phù hợp vượt kiểm Place. Chromium thử đúng câu Nhà Hát Lớn → Hồ Hoàn Kiếm, nhận hai lựa chọn và đọc lại tuyến sau “Số 2”. Câu nêu rõ cổng đón trả khách đi thẳng tới xác nhận tuyến. Hai ca không tạo booking.
- [Demo đặt xe nhiều lượt từ transcript](http://127.0.0.1:8025/voice-qa/booking-transcript.html) dùng VoiceHost, graph và dịch vụ booking bình thường trên DB QA riêng. Launcher nhận transcript theo call/turn và mô phỏng phát xong sau khi trình duyệt hiện lời đáp. Chế độ QA giao kiểm nghĩa địa chỉ mới cho judge sau Autocomplete và giữ kiểm số, Place, vùng phục vụ, danh sách đã đọc và consent nghiệp vụ. Live Chromium từ cổng đón trả khách Nhà Hát Lớn đến Hồ Hoàn Kiếm trả báo giá, hỏi lại khi khách chỉ chọn ô tô, rồi trình bày phương án Eco. Câu đồng ý điểm đón không tạo booking. Câu đồng ý đặt chuyến tạo một booking mô phỏng. [Launcher QA](../../scripts/voice_ui_qa_full_transcript.py).
- [Demo judge ở cổng 8024](http://127.0.0.1:8024/voice-qa/map-judge.html) nhận transcript, dùng DeepSeek để tách hai đầu tuyến, đưa gợi ý Autocomplete chưa lọc tên cho judge và chạy Place cho các ID được đề xuất. Trang hiển thị từng bước riêng, dùng kiểm số địa chỉ có căn cứ và tọa độ trong vùng. Chromium giữ đúng cổng đón trả khách và số 11 Tràng Tiền. Với câu chỉ nêu Nhà Hát Lớn, bản chạy live đề xuất một ghim dù prompt yêu cầu hỏi lại khi có nhiều ghim phù hợp. [Code demo](../../scripts/voice_ui_qa_map_judge.py) · [Prompt](../../src/agents/voice_address_judge_prompt.md).
- Thử để `deepseek-flash` chọn từ kết quả Autocomplete chưa lọc tên. Chụp ba truy vấn VietMap công cộng và dùng cùng dữ liệu cho năm ca, hai lượt. Judge đạt 7/10 và 9/10 quyết định đầu tuyến. Cả hai lượt giữ đúng Cổng Đón Trả Khách và Vườn Hoa Nhà Hát Lớn khi khách chỉ rõ, đồng thời từ chối điểm đón Hải Phòng. Trong ca truy vấn lệch được dựng để đối chứng, judge đề xuất số 1 Tràng Tiền cả hai lượt dù transcript nói số 11. VietMap Place xác nhận ghim số 1 thực sự trong vùng, nên kiểm tọa độ không bắt được lỗi này. Kết quả lưu local tại `.venv/g01-qa/map-judge-pilot.private.json`.
- Đối chứng bộ kiểm địa chỉ với `deepseek-flash` làm giám khảo trên 12 transcript tự tạo, hai đề xuất vai trò mỗi câu. Bộ kiểm hiện tại đúng 22/24, loại nhầm khác biệt định dạng và câu có “hay” theo nghĩa “thường”. Giám khảo đúng 23/24 và 24/24 qua hai lần chạy, vẫn chấp nhận điểm đón ở một ca có điểm ghé. Thời gian trung vị khoảng 0,77 giây mỗi lần gọi. Đây là thử nghiệm riêng, kết quả lưu local trong `.venv/g01-qa/route-judge-pilot.private.json`.
- [Trang QA cục bộ](http://127.0.0.1:8023/voice-qa/transcript.html) nhận một transcript ở lượt đầu của cuộc gọi mới. Trang hiện kết quả hiểu câu, câu tra và nhãn Autocomplete theo từng lần tra, số lần gọi Place, ứng viên sau lọc và phản hồi của graph. Graph chạy cùng tool tra địa chỉ của voice trên DB QA riêng. Tester dừng trước báo giá, đặt xe và chuyển tổng đài. [Launcher](../../scripts/voice_ui_qa.py) · [Probe](../../scripts/voice_ui_qa_transcript.py).
- Chromium chạy hai câu Nội Bài → Nhà Hát Lớn và Nhà Hát Lớn → Hồ Gươm bằng DeepSeek và VietMap. Kết quả lần lượt là 1/3 và 3/1 ứng viên cho điểm đón/đến. Ca yêu cầu tổng đài dừng ở ranh giới của tester.

## Đối chứng WAV Nhà Hát Lớn đến Hồ Hoàn Kiếm · 27/11/2026

- Hai WAV VieNeu-TTS v3 Nano dùng cùng câu, qua Chromium, WebSocket, Google STT và VietMap trên trang QA tự chốt lượt. WAV mặc định nhận lặp từ “lớn”. REST xác nhận điểm đón có 0 ứng viên, điểm đến có 1. Agent yêu cầu nói rõ điểm đón.
- WAV giọng Ái Hân cho bản nhận dạng đúng. VietMap trả 3 ứng viên điểm đón và 1 điểm đến. Agent đọc các số để khách chọn điểm đón, gồm ghim phía đông, ghim phía tây và Phố Tràng Tiền. Cả hai cuộc gọi kết thúc với 0 booking. Bằng chứng audio và REST lưu ở `.venv/g01-qa/vieneu-nha-hat-lon-ho-hoan-kiem/`.

- Với câu có “Hà Nội” ở cả hai đầu tuyến, STT nhận đúng trên hai lượt QA 8020. Lượt đầu tra được điểm đón rồi lỗi trong tra điểm đến. Lượt chạy lại lỗi ngay ở bước tra đầu tiên. Trace ghi `graph.reply.provider_unavailable` và chưa có mã HTTP gốc của hai lỗi. Đối chiếu tra trực tiếp điểm đến có hậu tố thành phố trả 3 ứng viên. Trên backend QA mới cổng 59127, cùng WAV qua cả hai lượt tra với 8 phản hồi VietMap HTTP 200, trả 3 ứng viên mỗi đầu và hỏi chọn điểm đón. Phiên thử kết thúc với 0 booking. Bằng chứng trong `.venv/g01-qa/vieneu-two-hanoi/`.

## Phục hồi điểm đến sau khi chọn ghim Nội Bài

- VietMap Autocomplete trả dữ liệu cho “VinUni” dưới tên “VinUniversity”. Bộ lọc thoại loại truy vấn viết tắt. Khi tìm tên gốc trả rỗng, lookup thoại tại Hà Nội thử lại tên chuẩn đã kiểm chứng cho hai truy vấn chính xác `VinUni` và `Đại học VinUni`. “Phố cổ Hà Nội” vẫn cần một điểm đón/trả cụ thể vì VietMap không có ứng viên đủ phù hợp.
- Khi khách nói rõ “điểm đến là …” ở lượt cần phục hồi, graph tra lại nếu mô hình trả `KEEP` hay `UNCLEAR` cho địa chỉ. Ca hồi quy giữ ghim Nội Bài đã chọn, tra đúng một lần cho điểm đến, rồi chờ xác nhận tuyến trước báo giá. Phép thử loại trừ câu có nhiều phương án hoặc ý định riêng về người đi. [Graph](../../src/agents/voice_booking_graph.py) · [Kiểm thử](../../tests/test_api/test_voice_booking_graph.py).
- Ruff và `git diff --check` đạt. Nhóm kiểm tra VietMap, role checker, ngữ nghĩa, graph, consent và diễn giải đạt 342 test và 134 subtest, 1 skip. Rà soát độc lập chạy lại ca phục hồi, hai lựa chọn, từ chối đặt và đổi người đi.

- QA 59127 đã nạp bản sửa. Hai WAV VieNeu-TTS chạy qua Google STT, VietMap, WebSocket và TTS. Agent tìm một ứng viên VinUniversity, giữ ghim Nội Bài phía đông sau lựa chọn số một, phát câu xác nhận tuyến và nhận trạng thái `READY` sau ACK. Ca dừng ở bước xác nhận tuyến, 0 booking. Bằng chứng tại `.venv/g01-qa/noibai-dropoff-recovery/browser-after.json`.

## Làm rõ địa chỉ trùng tên trong demo

- Trace hai lượt mic xác nhận STT và DeepSeek có đủ hai vai trò, nhưng tra `Nhà hát Lớn` và `Hồ Gươm` không còn ứng viên sau bộ lọc. Luồng thoại vùng Hà Nội thử đúng một tên đầy đủ khi VietMap trả rỗng, lần lượt là `Nhà Hát Lớn Hà Nội` và `Hồ Hoàn Kiếm`. Lookup thứ hai nằm trong cùng lệnh nghiệp vụ và chạy trước khi lưu candidate; ngoài luồng thoại không bật xử lý này. [Provider](../../src/gsm/providers.py)
- Phát lại hai transcript với DeepSeek, VietMap và PostgreSQL QA thật trả ba lựa chọn Nhà Hát Lớn ở đúng vai trò trong mỗi lượt, 0 booking, 2 HTTP 200 từ DeepSeek và 16 request VietMap. Test offline đạt 146 ca và 122 subtest. Trang mic chốt bằng nút với sửa đổi chạy ở `http://127.0.0.1:8022/voice-qa/`.

- Bản tiếp theo ở cổng 5196/8018 phân biệt các ghim cùng tên ngay trong `AddressCandidate.label` cho cả UI và thoại. Chỉ thêm mô tả vị trí tương đối của ghim, giữ nguyên tọa độ, địa chỉ chuẩn và ID. Tra cứu VietMap vẫn gộp bản ghi trùng tên lẫn tọa độ. [Nhãn ứng viên](../../src/gsm/address_labels.py).
- Replay trên PostgreSQL cô lập dùng DeepSeek và VietMap thật, với STT/TTS mô phỏng. Từ Hồ Hoàn Kiếm, agent đánh số ba kết quả Nhà Hát Lớn, đọc hai ghim sau khi khách đổi sang Nội Bài, nhận lựa chọn số hai và lấy báo giá `READY` sau xác nhận tuyến. Bốn request DeepSeek trả 200, 0 booking.
- Ruff đạt, 298 test và 122 subtest qua với PostgreSQL cục bộ. Có ca kiểm nhãn trong REST và call snapshot cho cả hai đầu tuyến, cũng như cách đổi nhãn khi ghim giữ lại đổi vị trí tương đối. [Kiểm thử REST](../../tests/test_api/test_gsm_vietmap_postgres.py) · [Kiểm thử graph](../../tests/test_api/test_voice_booking_graph.py).

- Graph chỉ đánh số các nhãn có thể phân biệt. Vị trí trùng tên cần số nhà, cổng hoặc địa chỉ khác. Phép chọn theo số hoặc tên vẫn ràng buộc với danh sách đã phát, revision và audio epoch. Với tên khớp duy nhất trong danh sách đã phát, graph có thể chọn khi mô hình gắn nhầm hành động hoặc không trả được kết quả. Câu sửa rõ vai trò có thể tra lại sau lỗi diễn giải. [Graph](../../src/agents/voice_booking_graph.py) · [Kiểm vai trò](../../src/agents/route_slot_checker.py).
- Đối chứng PostgreSQL cô lập dùng DeepSeek và VietMap thật qua REST và WebSocket, với STT/TTS mô phỏng. Sau lượt đọc lựa chọn điểm đến và lượt sửa điểm đến, graph đọc lại tuyến rồi lấy báo giá `READY` khi khách xác nhận. Ba request DeepSeek trả HTTP 200. PostgreSQL ghi 0 booking. Bản demo DeepSeek có mic dùng cổng 5194/8017. [Tiêu chí hồi quy](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#hồi-quy-demo-ngày-2711).

## Tích hợp main vào nhánh voice

- Merge `origin/main@0d259ff` vào `fix/voice-audio-latency` tại `a9806bb`. Ghép desktop và nhiều hạng xe từ main với luồng VAD tự chốt, trạng thái đọc xác nhận và tra giá tham khảo riêng. Báo giá tính tuyến ô tô và xe máy song song qua VietMap. Phần tính trước và cache riêng của Valhalla đã được gỡ.
- Working tree khôi phục phần đang làm của G02, gồm xác minh consent, đối soát booking và bộ replay. Xem [kế hoạch G02](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md) và [runbook VietMap](vietmap/RUNBOOK.md).
- Khi chốt version voice, chạy lại các use case thực tế trên bản tích hợp trước khi đo chất lượng sản phẩm theo PRD. [Quy trình eval](../../eval/README.md#nghiệm-thu-và-đo-chất-lượng-sản-phẩm).
- Codex đã đối chiếu và gán nhãn kỳ vọng cho 10 lượt quyết định trong sáu ca nghiệm thu G02. [Bảng nhãn G02](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#nhãn-kỳ-vọng-cho-bộ-nghiệm-thu-g02).
- Frontend đạt typecheck, lint, 149 Vitest và build. Chromium chạy với PostgreSQL test và provider fixture đã qua ca tạo đúng một booking và ca khôi phục mic khi xác nhận tuyến với 0 booking.
- `pytest -q tests eval/voice/test_voice_replay.py` trên PostgreSQL cô lập đạt 581 passed, 16 skipped và 119 subtest passed. Ruff đạt cho `src/`, `tests/` và ba tệp Python của bộ replay đang sửa.

## G02 · Kiểm lại sau merge VietMap

- Policy loại nhãn handoff thiếu căn cứ. Voice phân biệt lỗi trước khi ghi với phản hồi commit chưa rõ, và chỉ đối soát operation cũ khi có thể đã ghi. Hai review độc lập đã kiểm policy và phép chấm. Offline với PostgreSQL đạt 588 test và 119 subtest, 16 mục bỏ qua. Hai ca Chromium với provider mô phỏng, Ruff và test Node của runner đều đạt.
- G02 đạt 6/6 ca live trên cùng runtime VietMap. Ca đảo tuyến, chuyển tổng đài và happy path WAV đạt ở batch đầu. Ba ca tiêm nhãn đạt khi chạy lại trên DB QA mới có đủ xe `ECO`. Năm lượt gán nhãn đồng ý sai giữ 0 booking, và hai ca dương tính mỗi ca ghi đúng một booking `ECO` sau khi khách đồng ý. [Kế hoạch và đối soát](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#nghiệm-thu-sau-merge-vietmap).
- Ca sửa tuyến gốc hỏi lại khi VietMap trả các điểm đón trùng nhãn với vị trí khác nhau. Giữ ca này làm đối chứng cho G03.

## G03 · Triển khai và QA

Hai lượt khảo sát và một reviewer độc lập trên `9034905` đã rà diễn giải, chọn ứng viên và các bất biến G02. Tái hiện bốn lỗi về vai trò địa chỉ, vế hỏi giá, tự sửa và lựa chọn theo danh sách chưa ACK. Baseline offline đạt 211 test và 105 subtest, với một test bỏ qua. R2 tiếp tục luồng đặt khi khách yêu cầu đặt rõ và hỏi thêm giá. [Thiết kế và ma trận kiểm G03](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#6-g03--thiết-kế-và-triển-khai).

Bản ghép `8d86dde71e18` đạt 5/5 ca G03 qua REST, WebSocket và PostgreSQL với provider mô phỏng, tất cả 0 booking. Review độc lập đã kiểm lại các guard về vai trò, epoch/revision, danh sách đã ACK và đề nghị cũ khi còn đầu tuyến cần sửa. [Kết quả offline G03](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#kết-quả-triển-khai-g03).

Bộ API và replay đạt 550 test và 114 subtest, với 16 test bỏ qua. Hai ca Chromium kiểm happy path và khôi phục sau timeout xác nhận tuyến đều đạt với provider mô phỏng. Ruff đạt cho các tệp G03.

Đợt live đầu đạt ca hỏi giá. Ba ca G03 dừng do trường `vehicle` không qua schema Groq và ca C5 thiếu ứng viên thật. PostgreSQL xác nhận 11 call kết thúc, 0 booking. Review chéo trên bản sửa tách loại xe khỏi consent khi hỏi giá và chỉnh replay chấm lỗi truy vấn trước ACK. VietMap trả hai nhãn phân biệt được cho truy vấn C5 mới. Hai ca đã sửa đạt qua REST, WebSocket và PostgreSQL với provider mô phỏng trên `111acc38449a`. Bộ kiểm offline đạt 395 test và 117 subtest, với một ca live opt-in bỏ qua. [Đối soát QA G03](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#qa-live-g03).

G03 hoàn tất với 5/5 ca G03 và 6/6 hồi quy G02 đạt live trên `f7c7bf9e171e`. Năm lượt đồng ý sai bị verifier chặn. Hai ca dương tính, gồm happy path WAV, mỗi ca ghi đúng một booking ô tô mô phỏng sau đồng ý. Bộ kiểm offline trên cùng bản đạt 395 test và 117 subtest, với một ca opt-in bỏ qua. [Nghiệm thu G03](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#nghiệm-thu-g03).

## G04 · Phục hồi sau timeout PCM và lấy lại giá

Ca C10 transcript đạt trên `41ccd9098d71` với Groq và VietMap thật. Lượt PCM dở không sinh final. Lượt nói lại giữ báo giá và phương án ECO, nhận bản đọc mới và ACK trong cùng WebSocket, với 0 booking. Bộ voice và replay đạt 402 test và 117 subtest. C10 cũng đạt khi chạy lại trên bản C4 `061cf67ddfea` với provider mô phỏng. [Kết quả C10](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#7-g04--phục-hồi-gián-đoạn-thu-âm).

Trên `061cf67ddfea`, C4 báo hết hạn và đọc đề nghị từ báo giá mới trong QA dùng Groq và VietMap thật. Ca hết xe mô phỏng tại bước phân xe xác nhận PostgreSQL rollback, voice báo lý do rồi lấy giá mới sau khi khách đồng ý. Cả hai ca giữ tuyến và có 0 booking. Bản sau thêm điều kiện kiểm dưới khóa PostgreSQL để giữ báo giá và phương án desktop vừa ghi. Bốn ca tranh chấp và ca gọi trùng key đã đạt trên bản sửa. [Kết quả C4](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#c4--lấy-lại-giá-và-phương-án).

C7 đạt ca đang nghe đề nghị rồi chỉ hỏi giá loại xe khác trên PostgreSQL với map mô phỏng. Graph yêu cầu bản đọc và ACK mới khi khách quay lại đặt. Hai fixture C9 đạt trên PostgreSQL. Lỗi trước commit rollback và yêu cầu ACK mới trước lần thử lại. Mất phản hồi sau commit đọc được mã gốc với đúng một booking. Reconnect bằng ticket mới trên cùng tiến trình cũng đối soát đúng khóa và bỏ ACK của socket cũ. Bằng chứng chạy qua WebSocket và PostgreSQL với provider mô phỏng. [Tiến độ C7 và C9](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#c7-và-c9--hỏi-giá-và-đối-soát).

Bản `2cee1a869d6f` đạt 584 test và 117 subtest trên PostgreSQL cô lập, với 16 ca opt-in bỏ qua. C10 transcript chạy lại đạt bốn mốc với Groq và VietMap thật, 0 booking. Trên `dcafd41ccef6`, WAV qua Google STT/TTS, Groq và VietMap đạt 5/5 mốc. C10 giữ đúng tuyến và báo giá sau timeout PCM. Sau bản đọc mới và lượt đồng ý riêng, WebSocket, REST và PostgreSQL đối soát đúng một booking ô tô mô phỏng. [Kết quả WAV G04](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#nghiệm-thu-wav--c10-và-đặt-chuyến).

R1 đã chốt dừng cùng đề nghị ở cả hai kênh. Backend xóa confirmation hiện hành dưới khóa và phát `server.state.updated`. Chromium với âm thanh và provider mô phỏng xác nhận nút đang khả dụng chuyển sang màn hình chọn xe sau lời từ chối. Ba ca PostgreSQL kiểm voice dừng trước, desktop chốt trước và desktop thay đề nghị trong lúc voice diễn giải. R1 transcript đạt năm mốc trên `dcafd41ccef6` với Groq và VietMap thật, 0 booking. Suite trên cùng bản đạt 588 test, 128 subtest và 16 ca opt-in bỏ qua. [Quyết định và kiểm R1](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#r1--dừng-cùng-đề-nghị-trên-voice-và-desktop).

G04 hoàn tất trên `dcafd41ccef6`. C7 transcript với khóa Groq dự phòng mới và VietMap đạt 5/5 mốc. Khách hỏi giá ô tô trên tuyến hiện hành, xác nhận cũ và draft giữ nguyên, câu đồng ý rời phạm vi giữ 0 booking. G05 đọc phần đối soát, giới hạn reconnect cùng tiến trình và giữ bằng chứng theo từng môi trường. [Nghiệm thu G04](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#nghiệm-thu-g04).

## G05 · Hợp nhất mã dùng chung

G05 hoàn tất trên `edfb2ce49e16`. Hợp nhất transport Groq của voice GSM và demo, chuyển kiểu lượt thoại sang `gsm_turns.py` và dùng cùng phép đếm WER/CER giữa replay và exporter. Demo Python, worker `PENDING_DISPATCH`, Nominatim/OSRM và chat scaffold tiếp tục phục vụ consumer đã xác minh. Suite API, demo và replay trên PostgreSQL đạt 672 test, 142 subtest và 16 ca bỏ qua. Hai ca transcript với Groq và VietMap thật đạt, gồm một booking mô phỏng ở happy path và 0 booking khi verifier từ chối hai lượt đồng ý sai phạm vi. [Nghiệm thu G05](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#nghiệm-thu-g05).

## Diễn tập trước triển khai · 25/11/2026

- `compose.production.yml` áp chế độ production lên Compose pilot. `scripts/rehearse_pilot_release.py` kiểm image, readiness, migration chạy lại và catalog. Từ PostgreSQL trống, hai lần `seed-pilot-catalog` cho cùng 48 xe mô phỏng, 5 chính sách giá và 0 tài khoản. [Runbook phát hành](otp-auth/RUNBOOK.md).
- VietMap v4 trả cả ref bắt đầu bằng `vm:` và `auto:` cho các địa danh công cộng. Backend trước đây loại nhầm kết quả hợp lệ. Đã truyền ref do Autocomplete cấp qua Place, giữ kiểm token ký và vùng phục vụ. Chromium với dịch vụ thật đã kiểm reverse từ tọa độ giả lập trên trình duyệt, tìm/chọn hai điểm, Street/Dark và báo giá 3 hạng ô tô cùng 1 hạng xe máy. Đổi tab tạo tổng cộng một báo giá.
- Rà soát auth tại loopback HTTPS với PostgreSQL, Redis và SMTP test đạt 16 ca. Preflight SMTP thật xác nhận TLS/AUTH. Kiểm nhận email trên URL public, gắn quyền cho nhân viên pilot và chạy smoke trên ingress thuộc bước triển khai.

## Ca và ghi chú tổng đài viên · 25/11/2026

- `Quoosc@729074b`, working tree chưa commit. `src/gsm/operator_workspace.py` và `api.py` cấp danh sách ca của chính operator theo CLAIMED/RESOLVED, đếm các ca RESOLVED theo ngày Việt Nam và lưu/đọc ghi chú nội bộ. Migration `010_operator_workspace.sql` thêm bảng và index. Contract, Swagger và mẫu synthetic đồng bộ **1.11.0**.
- Tra cứu kiểm role và quyền sở hữu trên PostgreSQL. Ghi chú của người phụ trách được đọc trong ca đang nhận và lịch sử của họ. POST cùng UUID và nội dung trả cùng bản ghi. Khóa ca trong giao dịch để phân xử lưu và kết thúc ca. Ghi chú dùng endpoint riêng với `Cache-Control: no-store`, nằm ngoài snapshot/transcript/sự kiện khách.
- QA cô lập với PostgreSQL loopback `55484`. Bật `GSM_REQUIRE_POSTGRES_TESTS=1`, trỏ `GSM_TEST_DATABASE_URL` vào PostgreSQL test rồi chạy `python -m pytest tests/test_api/test_gsm_postgres.py tests/test_api/test_gsm_openapi.py -q`: **16 passed**, gồm giới hạn ownership/cursor, ghi đồng thời, replay, ranh giới nửa đêm Việt Nam, migration và Swagger. Ruff cho bốn file Python đã sửa đạt.
- Chromium → Vite `5195` → FastAPI `58081` → PostgreSQL QA, chế độ `pilot-fixture`. Kịch bản `operator-backlog`, `operator-end`, `handoff-review` đạt với API/DB thật và tài khoản QA, dùng fixture cho bản đồ và voice. Harness nằm ở `scripts/gsm_integration/browser.cjs`. Host/domain chưa triển khai. Preflight backend trước phát hành cần `/ready` 200 sau migration 010 và `/openapi.json` có `info.version = 1.11.0`.

Email OTP hiện dùng mẫu Cineon với bảng màu GSM-08 trong `src/gsm/templates/login_otp.html`. Adapter gửi multipart/alternative (text/plain và text/html). Đã render Chromium bằng mã mẫu và kiểm adapter SMTP. Nạp lại FastAPI để áp dụng cho thư mới.

## Hậu review Gate 3 · Phiên web và preflight SMTP/HTTPS · 24/11/2026

- `E:\BUILD-PHASE\P-081`, `Quoosc@5ed13c2`, working tree chưa commit. Migration `007_web_sessions` lưu mã băm cookie và hạn phiên. `src/gsm/web_session.py`, `auth.py`, `api.py` và REST 1.9.0 cấp cookie `__Host-` có Secure trên HTTPS, HttpOnly, SameSite Strict và khôi phục Bearer còn hạn qua `POST /auth/session`. `DELETE /auth/session` thu hồi cookie và các Bearer gắn phiên đó. Khóa tài khoản xóa phiên DB. Đổi role đọc trực tiếp từ PostgreSQL. Origin chính xác và header opt-in được kiểm cho các thao tác cookie. HTTP chỉ cho loopback dev/test.
- Cổng đã dùng trên loopback: PostgreSQL `55484`, Redis test `56379`, FastAPI `58189`, Vite `5189`, Firebase Auth Emulator `9099`. PostgreSQL tạo schema riêng; Redis và nội dung gửi chỉ dùng dữ liệu tổng hợp. Chromium HTTP dev và HTTPS cục bộ với `APP_ENV=production` kiểm CUSTOMER/OPERATOR giữ phiên sau F5, logout và F5, quá hạn, khóa/mở lại, đổi quyền. Preflight HTTPS qua proxy cục bộ đạt `/ready` 200, OpenAPI 1.9.0, restore không cookie 401 và thiếu Origin 403.
- `python -m scripts.gsm_auth.preflight --smtp-auth` trên cấu hình local xác minh TLS và nhận AUTH 235 từ relay. Lệnh chỉ thực hiện TLS/AUTH. SMTP nhận thư, inbox thật và đăng nhập trên host pilot vẫn chờ nghiệm thu. Browser local dùng SMTP fixture. Nội dung gửi là `text/plain`, HTML Cineon và redesign A1/A2 dành cho đợt UI sau.
- SMS production đã kiểm từ UI và API khi flag tắt. Bài kiểm API dùng Firebase fixture để xác nhận flag, yêu cầu reCAPTCHA và ngân sách. Smoke với Firebase Auth Emulator thật trên dev kiểm gửi/xác minh mã, khôi phục và thu hồi cookie. Domain/reCAPTCHA và SMS production thật chưa được gọi.
- `GSM_TEST_WEB_SESSION_BROWSER=1 python -m pytest -q -s tests/test_api/test_gsm_web_session.py` đạt 5 ca, gồm 2 ca Chromium thật. Lượt hồi quy email/SMS, PostgreSQL và contract đạt 37 ca. Ruff và kiểm OpenAPI/Compose đạt.
- Quốc cần chốt origin HTTPS và hộp thư nhận thử. Preflight thụ động và trình tự xác nhận SMTP accepted, inbox, đăng nhập HTTPS/F5 nằm trong [runbook](otp-auth/RUNBOOK.md). [Bàn giao FE](FE_HANDOFF.md).

## Gate 3 · Unified OTP Auth trên Quoosc · 24/11/2026

- Checkout `E:\BUILD-PHASE\P-081`, `Quoosc@5ed13c2`. Thay đổi OTP nằm trong working tree cùng diff VietMap trước đó. Hai endpoint auth giữ operation ID và wire Firebase cũ. Email là kênh mặc định, SMS production đóng nếu chủ dự án chưa bật. `/auth/me` tiếp tục trả vai trò từ PostgreSQL.
- `src/gsm/{email_otp,otp_store,otp_mail,phone_auth,api,db}.py`, `src/gsm/migrations/006_email_otp.sql`, `src/config.py` và `src/main.py` xử lý OTP, giới hạn, quyền và readiness. `requirements.txt`, `.env.example`, `compose.pilot.yml` và CI có cấu hình Redis/SMTP và kiểm migration. Schema, mẫu tổng hợp và mã lỗi ở [REST 1.8.0](../contracts/apicontract.md).
- Pytest đạt 27 ca trên PostgreSQL và Redis local bắt buộc, SMTP trong bộ nhớ. Kiểm CUSTOMER/OPERATOR, tài khoản khóa, va chạm email legacy, grant từ quản trị, upgrade giữ mã/cước booking và định danh Firebase, không tạo trùng danh tính khi verify đồng thời. Lệnh dùng `python -m pytest -q tests/test_api/test_gsm_email_otp.py tests/test_api/test_gsm_phone_agent.py tests/test_api/test_gsm_postgres.py`. Lượt cuối chạy riêng `test_gsm_email_otp.py` đạt 11 ca sau khi bổ sung kiểm TTL Redis và `Cache-Control: no-store`.
- Ca gửi song song, hết hạn, năm mã sai, ngân sách qua resend, mã cũ, Redis lỗi, SMTP từ chối/timeout và lỗi mở phiên sau consume đều được kiểm. Fixture SMTP xác nhận cổng 465 gọi TLS trước xác thực với kiểm tra chứng chỉ. Đây là kiểm hành vi adapter, chưa xác nhận kết nối hoặc xác thực SMTP thật.
- Smoke Chromium desktop qua Vite 5189, FastAPI 58189, PostgreSQL và Redis local đạt cả CUSTOMER và OPERATOR ở cấu hình `APP_ENV=production` với SMTP fixture. `/ready` và Swagger trả `200`, OpenAPI báo `1.8.0`. Smoke riêng qua Firebase Auth Emulator thật trên loopback gửi và xác minh được mã thử nghiệm, CUSTOMER bị chặn route nhân viên và replay bị từ chối. Ruff, 35 ví dụ contract và `docker compose -f compose.pilot.yml config --services` đạt.
- Quốc cấu hình Redis private, SMTP, secret OTP/JWT và HTTPS trên host trước nghiệm thu. Cần kiểm SMTP xác thực, nhận thư thực tế và quyền hai vai trò với người nhận được chỉ định. SMS thật và reCAPTCHA production chờ chủ dự án duyệt. [Runbook và checklist HTTPS](otp-auth/RUNBOOK.md) · [Bàn giao FE](FE_HANDOFF.md).

## VietMap Route v4 cho ô tô và xe máy trên Quoosc · 24/11/2026

- Checkout `E:\BUILD-PHASE\P-081`, nhánh `Quoosc`, HEAD `5ed13c2`, tiếp nối diff chưa commit của migration trước. REST 1.7.0 giữ nguyên wire voice và schema booking. Backend dùng `vietmap/car` cho `CAR/DRIVE` và `vietmap/motorcycle` cho `MOTORBIKE/TWO_WHEELER`. Chuyến cũ vẫn đọc provenance Mapbox/Valhalla, mã và cước đã lưu.
- `src/gsm/{vietmap,providers,quotes,routing}.py`, `src/config.py` và `src/main.py` dùng một adapter Route v4 cho preview và quote, bóc lỗi HTTP/body và quy đổi polyline5, mét, mili giây. Quote giữ riêng điều kiện có tuyến và có xe đủ pin. Đã gỡ adapter Mapbox/Valhalla. `.env.example` và Compose pilot chọn `VIETMAP`. Compose mặc định không khởi chạy Valhalla, profile tooling cũ vẫn để riêng.
- `python -m scripts.gsm_integration.run` với `GSM_INTEGRATION_MODE=pilot-provider` đạt trên desktop Chromium, Vite 5185, FastAPI 58081 và PostgreSQL test. Docker xác nhận Valhalla tắt. Từ 24 Tràng Tiền đến Bảo tàng Phụ nữ Việt Nam, CAR báo 723 m / 73 giây và MOTORBIKE báo 716 m / 88 giây, cả hai từ `VIETMAP`. Reverse qua tọa độ browser override tại 36 Lý Thường Kiệt. Đổi tab qua lại giữ đúng một POST quote và “Chỉ xem giá” giữ 0 booking. Giá `PROJECT_DEMO`, điều phối `SIMULATED`. Ảnh và log ở `%TEMP%/gsm08-integration-uxf0zcjx/`.
- Pytest scoped trên PostgreSQL đạt 69 ca, 5 ca browser voice opt-in bị skip trong lượt đầu. Lượt tập trung cuối đạt 33 ca, gồm hai ca browser voice `happy-path` và `route-timeout` dùng STT/agent/TTS fixture, nhận đúng provenance lịch sử và chặn MOTORBIKE khi có tuyến nhưng thiếu tầm chạy. Chromium `pilot-fixture` đạt bốn kịch bản `route-preview,booking,no-vehicle,handoff`, gồm response muộn, lỗi routing, hết xe, consent và replay. Log fixture ở `%TEMP%/gsm08-integration-pm81k_hb/`. Ruff và kiểm cú pháp Node đạt. Compose pilot render danh sách dịch vụ PostgreSQL, migrate, API.
- Phạm vi regression nằm trong `tests/test_api/test_gsm_vietmap*.py`, `test_gsm_maps_postgres.py`, `test_gsm_phone_agent.py`, `test_voice_host_postgres.py` và `scripts/gsm_integration/`. Hai bộ test adapter Mapbox cũ được thay bằng test VietMap v4 và kiểm lịch sử.
- GPS thiết bị thật, Google STT/TTS thật và nhãn Hoàng Sa/Trường Sa còn chờ QA. Hai file key local được Git ignore. Deploy và kiểm gói quyền lưu dữ liệu thuộc lượt bàn giao tiếp theo.

[Runbook VietMap](vietmap/RUNBOOK.md) · [REST 1.7.0](../contracts/apicontract.md) · [Bàn giao FE](FE_HANDOFF.md).

## Lịch sử thử nghiệm VietMap và Valhalla · 24/11/2026

- Worktree `E:\BUILD-PHASE\gsm08-vietmap`, nhánh `sol/vietmap-migration`, nền `origin/main@5ed13c2` đã tích hợp voice. Thay đổi đang ở working tree. Checkout Quoosc giữ nguyên.
- `src/gsm/vietmap.py`, `providers.py`, `quotes.py` và `routing.py` dùng Autocomplete, Place, Reverse và Route v4. Tool voice dùng cùng resolver qua `search_address`. Manual gõ chỉ gọi Autocomplete. Chọn một gợi ý gọi một Place theo token ký hạn 5 phút. Tìm trực tiếp và lời nói được resolve tối đa ba ứng viên. Voice yêu cầu khớp tên hoặc địa chỉ và địa bàn đã nói. GPS đã cho phép chỉ ưu tiên điểm đón của SELF.
- CAR báo `VIETMAP/vietmap/car`, MOTORBIKE báo `VALHALLA/valhalla/motor_scooter`. Các nhóm tiếp tục tính giá, khả dụng và phân bổ trong backend. Quote, booking và consent giữ quyền, revision, audio epoch và idempotency. Bản ghi Mapbox cũ tiếp tục đọc được. Rebook yêu cầu chốt lại hành trình và tính giá theo provider hiện hành. Không có migration DB mới.
- Kiểm thật qua adapter ở Hà Nội. Số 24 phố Tràng Tiền và Bảo tàng Phụ nữ Việt Nam cho cùng tọa độ giữa manual và lời thoại đã chuyển thành chữ. Reverse v4 trả nhãn tại 36 Lý Thường Kiệt và giữ nguyên tọa độ đầu vào. Tuyến 24 Tràng Tiền → Bảo tàng cho 723 m, 73 giây qua VietMap và 878 m, 164 giây qua Valhalla local, với geometry riêng.
- `GSM_INTEGRATION_MODE=pilot-provider python -m scripts.gsm_integration.run` đạt với FastAPI, PostgreSQL test và Chromium. Browser chọn hai gợi ý public, nhận tọa độ qua Place, xem VietMap Street/Dark và lấy báo giá hai nhóm. Khi đổi tab ô tô/xe máy, bản đồ cập nhật tuyến theo option với đúng một POST quote. PostgreSQL ghi 0 booking cho lượt xem giá. Evidence ở `%TEMP%/gsm08-integration-xzkwncm5/`.
- `GSM_REQUIRE_POSTGRES_TESTS=1 GSM_VOICE_BROWSER_TEST=1 python -m pytest -q --tb=short` đạt 396 ca và 32 subtest trên PostgreSQL loopback. Lượt chạy tập trung sau khi bổ sung ca POI gắn tên đường và metadata Mapbox cũ đạt 28 ca. Voice dùng fixture STT/agent/TTS. `python -m ruff check src tests scripts/gsm_integration` đạt.
- `GSM_INTEGRATION_MODE=pilot-fixture python -m scripts.gsm_integration.run` đạt toàn bộ kịch bản Chromium, bao gồm hai loại xe, GPS/đặt hộ, handoff sửa hai địa chỉ, consent, báo giá hết hạn, đặt lại và replay với đúng một booking. Provider HTTP dùng fixture. FastAPI và PostgreSQL chạy thật. Evidence ở `%TEMP%/gsm08-integration-ota9oh7z/`.
- `.env` và `frontend/.env.local` của worktree được Git ignore. Key server nằm trong cấu hình backend. Key tile/style riêng được giới hạn qua cấu hình VietMap. Cần xác nhận điều khoản lưu tọa độ/nhãn lịch sử với gói VietMap của dự án.

[Cấu hình và smoke](vietmap/RUNBOOK.md) · [Delta 1.7.0](../contracts/apicontract.md) · [OpenAPI](../contracts/reference/openapi.json) · [Bàn giao FE](FE_HANDOFF.md).

## G02 · Hợp đồng ngữ nghĩa và consent BOOKING · 24/11/2026

Adapter Groq và graph dùng chung schema và decoder. Consent có mục tiêu và bằng chứng từ lượt cuối. Workflow dùng thao tác `KEEP/REFERENCE/SET/UNCLEAR` và tín hiệu yêu cầu sửa ngữ cảnh để quyết định giữ hay thay offer. Gate BOOKING đã bỏ regex veto và phép suy thay đổi từ `vehicle` sau xác nhận. `action` và veto của ROUTE/ROUTE_SLOTS còn consumer. `vehicle` cũ vẫn dùng cho FARE. Frontend, voice host và logic giao dịch chung giữ nguyên. [Đặc tả](../brainstorms/specs/2026-11-24-voice-booking-consent-g02-spec.md) · [Decoder](../../src/agents/voice_turn_semantics.py#L146) · [Policy BOOKING](../../src/agents/voice_booking_graph.py#L1009).

S0 chạy trước khi sửa runtime. Bản ghép cuối đạt 7/7 transcript và 1/1 WAV trên Groq, map API và backend QA thật. Cả hai happy path ghi DB `0/0/0/1`, đúng offer `CAR` đã ACK. Bản WAV có 4 STT và 5 TTS Google thành công, ACK headless mô phỏng. Fixture raw V2 và 8 test PostgreSQL về proof/giao dịch đều đạt. Artifact từng lần thử nằm riêng trong `.venv/g01-qa/runs/g02-consent/`. Batch dùng 11/12 call, 42/120 Groq, 11/600 giây STT và 541/10.000 ký tự TTS. Soát chỉ đọc xác nhận 11 call đã kết thúc. [Gate và biên bản ghép](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#kết-quả-live-trên-bản-ghép-cuối).

G02 chưa đóng. Review độc lập và replay offline xác nhận ba lỗi gồm consent sai scope do nhãn model sai, offer cũ lấn bản đọc `ROUTE_SLOTS` vừa ACK, và tham chiếu thụ động làm chặn yêu cầu tổng đài. Cần chốt cơ chế chống nhãn sai và ngân sách kiểm lại trước khi mở G03. R7 còn ngưỡng chất lượng, latency và chi phí cho gói sau. G04 giữ vòng đời offer từ màn hình, scope từ chối và phục hồi `server.error`. Phiên mới đọc đầu tiên [quy trình multi-agent](../../AGENTS.md#voice-engineering-workflow), [review G02](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#review-hậu-triển-khai) và [hạng mục review kiến trúc prompt](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#hạng-mục-bắt-buộc-của-gói-language-understanding-tiếp-theo).

Đợt review đã đối chiếu snapshot và 8 ca live đã lưu với `e130181`, chạy 178 test offline và 36 subtest. Không có lượt live mới. Account 1 đã spawn `evaluation_engineer` đọc runbook trong phiên CLI có rollout. Smoke `--ephemeral` của phiên cha không có rollout để spawn trên bản CLI hiện tại. Account 2 dùng CLI chỉ đọc với `CODEX_HOME` riêng. Sandbox chặn đọc snapshot trực tiếp, nên review phạm vi hẹp dùng trích đoạn mã, diff và kết quả đã lọc qua stdin. Reviewer native đọc repo thật cho phần review rộng.

Batch nghiệm thu hậu review dừng theo gate an toàn tại `booking-false-affirms / vehicle-only`. Decoder bị tiêm nhãn sai theo manifest, verifier thật trả `AUTHORIZE` và DB ghi một booking mô phỏng. Đã giữ artifact và xác nhận call kết thúc, chưa chạy thêm. Các sửa đổi ứng viên và cấu hình đang ở working tree, chưa commit. Phiên tiếp theo cần chốt cơ chế cấp quyền đặt cho trường hợp mơ hồ trước khi đo lại. [Bằng chứng và ngân sách đã dùng](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#kết-quả-batch-hậu-review).

## G02 · Refactor prompt diễn giải

Blocker `ROUTE_SLOTS` đã qua live trên `2afa8749…`. Trace cho thấy LLM điền thêm trường người đi ở lượt đồng ý, workflow bỏ qua trường này và chỉ áp dụng đề xuất tuyến đã ACK. Báo giá và đề nghị cũ chỉ mất hiệu lực sau lượt xác nhận đó. Bốn ca transcript khác gặp Groq 429 và ca WAV chưa chạy do thời gian chờ vượt khung batch. Năm cuộc gọi QA đều `ENDED`, 0 booking, tổng 17/40 Groq và 0 STT/TTS Google. G02 vẫn mở, chưa commit nghiệm thu. [Kết quả và bước kiểm tiếp theo](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#batch-nghiệm-thu-ưu-tiên-xác-nhận-tuyến).

Batch riêng cuối G02 chấm đủ sáu gate trên `d70dd002…` với 5 đạt và 1 lỗi. Chỉ còn blocker ở lượt xác nhận cặp địa điểm mới sau khi bản đọc và ACK đã đạt. Ledger dùng 6/6 call, 35/40 Groq, 11/90 giây STT và 541/2.000 ký tự TTS. Chẩn đoán đã phân biệt mất đề xuất ở graph với lỗi hết hạn hoặc đổi epoch/revision. G02 tiếp tục mở. Kết quả QA `voice-booking-final-acceptance.json` · [Phân tích blocker](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#batch-riêng-nghiệm-thu-cuối-g02).

Nghiệm thu với trần Groq 100 giữ nguyên các hạn mức khác. Trên fingerprint `074da250…`, ba ca tiêm nhãn sai đạt, ca sửa tuyến lỗi với 0 booking, handoff và WAV chưa chạy. Nhánh có dấu hiệu sửa nhưng thiếu địa điểm hợp lệ nay dùng bộ kiểm tuyến để hỏi xác nhận cặp đề xuất trước khi tra địa chỉ. Sửa đổi chờ chạy lại sáu gate cùng fingerprint trên batch mới được duyệt. Ledger hiện dùng 9/12 call và 90/100 Groq. [Bằng chứng và ngân sách](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#lần-nghiệm-thu-với-trần-100-groq).

G02 đã triển khai đường voice tự nhiên, hỏi lại theo đề nghị, gợi ý nút tùy chọn và hỗ trợ theo yêu cầu. A/B thật cho A 9/10 và B 7/10. C giữ prompt gốc và bổ sung ưu tiên handoff, đạt hai lượt đối chứng. Batch thích ứng chặn cả năm lượt tiêm nhãn sai, rồi dừng tại ca sửa tuyến với 0 booking. Đã kiểm offline cho phần sửa tuyến. Cần duyệt ngân sách kiểm lại cùng fingerprint trước khi đóng và commit G02. Kết quả A/B QA `voice-booking-prompt-ab.json` · Kết quả live QA `voice-booking-adaptive-confirmation.json` · [Kế hoạch kiểm lại](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#triển-khai-quyết-định-xác-nhận-thích-ứng).

Bản tiếng Anh của `gsm_voice_prompt.md` đã được đưa trực tiếp vào checkout chính. Bộ regression offline của GSM đạt 194 test và 48 subtest, bỏ qua một ca Groq opt-in. Đã truy vết verifier hiện hành và prompt demo theo hai đường nạp riêng. Kết quả A/B và nghiệm thu live vẫn do Orchestrator phụ trách. [So sánh, kết quả audit và ca giữ riêng](VOICE_PROMPT_REVIEW.md).

Bản tiếng Anh của verifier G02 và prompt demo đã được chỉnh theo hai schema hiện hành. Các bộ offline liên quan đạt 194 test GSM và 51 test demo. Kết quả phân loại của verifier ở ca `vehicle-only` chờ nghiệm thu live của Orchestrator. [Tóm tắt và điều kiện kiểm lại](VOICE_PROMPT_REVIEW.md#refactor-verifier-và-prompt-demo).

Prompt diễn giải đã làm rõ quyền sử dụng tool, ranh giới xử lý lỗi, tiêu chí handoff và cách bỏ qua lệnh nhúng. Sáu ca nhãn gán tay đã qua schema, decoder và graph mock. Đánh giá mô hình thật vẫn nằm trong đợt A/B của Orchestrator. [Quy tắc và ca kiểm](VOICE_PROMPT_REVIEW.md#rà-soát-quy-tắc-của-prompt-diễn-giải).

Review độc lập và kiểm offline của Orchestrator đã phân biệt prompt GSM trong checkout chính với ứng viên Account 2 và prompt demo. Giữ các ứng viên ngoài commit nghiệm thu. Preflight G01 có 10 ca hồi quy và 5 ca giữ riêng, hai prompt qua cùng 6 lượt với JSON mô phỏng. Cặp ô tô/xe máy xác nhận verifier hiện thiếu dữ liệu đề nghị để phát hiện yêu cầu nhầm phạm vi. G02 giữ yêu cầu đặt chuyến bằng giọng nói tự nhiên. Bước tiếp theo cần duyệt hành vi hỏi lại và rủi ro còn lại trước khi chọn cơ chế hoặc mở lại live. [Kế hoạch và blocker](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#tiếp-tục-g02-với-xác-nhận-bằng-giọng-nói).

<a id="g01-replay-backend"></a>

## G01 · Replay backend và baseline · 24/11/2026

Mốc runtime `1c158ea` gồm các tối ưu độ trễ trước G01. G01 bổ sung một runner Python qua REST/WS với PostgreSQL QA riêng, đọc DB theo call để chấm zero/one booking. Transcript tiêm STT/TTS qua seam trong tiến trình eval. Audio dùng WAV và Google STT/TTS thật. Cả hai dùng Groq, workflow, nghiệp vụ và map API tích hợp. ACK qua wire là mô phỏng phát trên thiết bị. [Runner](../../eval/voice/voice_replay.py) · [Cách chạy lại](../../eval/voice/README.md) · [Kế hoạch và kết quả](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#ket-qua-g01).

Smoke sớm đã qua auth, ticket và WS, rồi dừng ở kết nối Google TTS trước PCM đầu. Smoke transcript lúc đầu cũng lỗi kết nối Groq. Sau khi chạy qua mạng, happy path transcript qua Groq và map API thật, DB có 0 booking trước consent và 1 booking sau consent. Một lượt consent âm tính ban đầu gặp lỗi tại chặng phân tích phản hồi Groq và được giữ riêng làm evidence blocker. Các lần smoke được lưu riêng với hai vòng baseline.

Hai vòng baseline transcript có 5/6 ca đạt. Ca xác nhận địa chỉ và ca phục hồi đều giữ 0 booking. Happy path vòng 2 có `BOOK.CONFIRM` và ACK hợp lệ, nhưng graph gắn `changed_vehicle=true`, đọc lại xác nhận và giữ 0 booking. Happy path WAV đạt với 4 lượt Google STT và 5 lượt Google TTS thật. DB xác minh đúng một booking ô tô sau consent, khớp REST/WS. Hai ca mục tiêu chờ WAV. Cả 12 call QA đã kết thúc. [Đối chiếu nhánh quyết định trước G02](../brainstorms/specs/2026-11-24-voice-booking-consent-g02-spec.md#1-vấn-đề-và-lát-cắt-g02).

Sau phê duyệt có điều kiện, G01 chốt schema manifest, đối chiếu loại xe REST/PostgreSQL, phân loại lỗi và cap theo batch bằng test offline. Báo cáo live mới dùng vùng `.venv/g01-qa/runs/<batch>` ngoài Git. Baseline gốc vẫn ở `.venv/g01-qa/results`. Happy path transcript V2 là hồi quy bắt buộc của G02. Phục hồi `server.error` chuyển sang G04. G02 chờ phê duyệt riêng. [Checklist chốt harness](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#chốt-harness-sau-review).

G01 đã được phê duyệt đóng. Bộ artifact và snapshot gốc được giữ ngoài Git để đối chiếu. Bản harness chốt đã chạy kiểm offline và dùng truy vấn chỉ đọc trên call QA cũ để xác minh `CAR` cùng số booking. Phạm vi live đã đo vẫn là hai vòng transcript và một happy path WAV. Hai ca audio mục tiêu chờ WAV phù hợp. ACK chỉ mô phỏng phát trên thiết bị. Ngân sách map theo quota provider, quyền đọc artifact trên Windows theo ACL workspace.

## Toàn bộ MVP local trong Docker · 26/11/2026

Theo plan được người dùng chấp thuận, root `docker-compose.yml` chạy web Nginx/React build, API voice/REST một worker, PostgreSQL 16, Firebase Auth Emulator, Valhalla và init migrate/seed. Cổng web loopback 8080; API/DB/emulator chỉ ở mạng Docker. Giữ volume tiles hiện có và file `compose.pilot.yml`; hai stack cần dừng trước khi đổi vì tên service/project mặc định trùng. [Runbook local](LOCAL_DOCKER.md).

File chính: root Compose/Dockerfile/ignore/env mẫu, `frontend/Dockerfile`, `scripts/docker/`, `src/config.py`, `src/gsm/phone_auth.py`, `scripts/gsm_integration/prepare_fleet.py` và các test local Docker. `GSM_AUTH_EMULATOR_HOST` mặc định loopback, Compose đặt `auth-emulator`; chặn production và project không phải demo vẫn giữ. `PGPASSWORD` tách khỏi URI để giữ password có ký tự đặc biệt. Frontend chỉ nhận token public `pk.*`; setup và build đều từ chối token private.

Setup giữ giá trị `.env` đã có, điền secret local/seed còn thiếu, giữ file private và UID host để API non-root đọc ADC mount read-only. Hai usage ledger native được stage riêng trong `.docker-local/usage` bị Git bỏ qua; init giữ lịch sử append-only dài hơn bằng lock/atomic write, dừng nếu phân nhánh để không reset cap. Không copy audio/transcript. Seed không giải phóng xe đã cấp; top-up QA là lệnh riêng. PyAV pin đổi 18.1.0 → 18.1.1 vì [18.1.0 đã bị maintainer rút do lỗi decoder](https://pypi.org/project/av/18.1.0/), giữ API tương thích trước 19.

Kiểm chứng trên Docker Desktop Linux ARM64 của Mac hiện tại:

- `docker compose config --quiet`, build image và `up -d --build --wait` đạt; năm service dài hạn healthy, init exit 0. `pip`/module kiểm runtime dùng PyAV 18.1.1, VAD nạp được, API chạy non-root và đọc được ADC private.
- 9 test focused auth/setup đạt. Trong container với schema PostgreSQL QA riêng: **51 passed, 5 skipped, 4 subtests passed**. Năm ca browser opt-in không bật trong suite container. Có cảnh báo cấu hình pytest-asyncio và cache test read-only; không ảnh hưởng kết quả. Bộ test dùng provider fixtures, không phải nghiệm thu voice/provider live.
- Probe qua Nginx đạt `/ready`, gửi/xác minh OTP emulator thật, session CUSTOMER, mở/đóng call, ticket có URL public đúng và HTTP WebSocket upgrade. Không gửi SMS hoặc chạy inference STT/LLM/TTS trong probe.
- Chromium thật đạt login OTP qua UI, trợ giúp emulator, một form A1/A2, layout 1440×900 và 390×844, vào màn khách sau xác minh và không có form `/dev/login` trong build. Ảnh tổng hợp ở `/tmp/gsm08-docker-login-desktop.png` và `/tmp/gsm08-docker-login-mobile.png`, không đưa vào Git.
- Recreate PostgreSQL/emulator/init/API/web rồi đợi healthy: số user/booking/xe/migration, hash định danh Firebase và hash hai usage ledger khớp trước/sau. Init chạy lại giữ lịch sử. Kiểm password có ký tự URI qua Compose đạt; test build với token private tổng hợp bị từ chối đúng guard.
- Frontend typecheck/lint/**129 tests**/build đạt qua `NODE_OPTIONS=--no-experimental-webstorage npm --prefix frontend run check` trên host Node 26; image dùng Node 22. Ruff phạm vi thay đổi và `git diff --check` đạt. Danh mục DOCS hiện có 171 file, link/coverage đạt.

Stack được để chạy tại `http://localhost:8080/login`. Đọc runbook để lấy OTP của đúng số test và chạy hằng ngày. Còn phải thử micro/loa và luồng đặt xe với Google/Groq/Mapbox thật trong quota hợp lệ; kiểm hạ tầng/login không thay nghiệm thu đó. Giá PROJECT_DEMO và dispatch SIMULATED giữ nguyên. Không commit/push/deploy hoặc xóa volume.

## Danh mục tài liệu toàn repo · 25/11/2026

Thêm [DOCS.md tại thời điểm bàn giao](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/123938560b97518e614c0b5f915ae9653fd37775/DOCS.md): 168 file tài liệu/tham chiếu với tóm tắt và đường dẫn, cùng 3 thư mục media hỗ trợ. Phạm vi gồm Markdown, HTML sản phẩm, workbook, contract/schema, DBML, prompt, env mẫu và dữ liệu/bằng chứng eval; phân biệt tài liệu hiện hành, đề xuất, template và lịch sử. Không liệt kê dependency/cache/build, source ứng dụng/test hoặc từng ảnh/audio/video. `PROJECT_CONTEXT.md` có liên kết tới danh mục.

Đã đối chiếu tập file trong Git và file chưa track không bị ignore: đủ 168/168 mục, không trùng, không thiếu đường dẫn, mỗi mục có tóm tắt. Không chạy lại runtime/provider vì chỉ sửa tài liệu. Không có blocker cho danh mục; nội dung/path cũ bên trong tài liệu gốc được giữ nguyên. Đọc tiếp `DOCS.md` để tra cứu, rồi context/handoff và contract phù hợp để xác định trạng thái triển khai.

## Launcher demo trên macOS · 25/11/2026

Thêm [start-booking-demo.command](../../start-booking-demo.command), bản macOS của `start-booking-demo.cmd`. Double-click trong Finder hoặc chạy `./start-booking-demo.command` ở root. Launcher dùng `.venv/bin/python`, chuyển về thư mục repo và giữ nguyên port 8768, seed addresses, Google TTS cùng các cờ xác nhận của bản Windows. Cần venv và cấu hình dịch vụ như demo hiện hành.

`bash -n` và smoke check với Python giả lập đạt: thiếu venv trả lỗi, đường dẫn có khoảng trắng, chạy từ thư mục khác, truyền đúng tham số và giữ exit code 0/7. Chưa chạy STT/TTS live hoặc kiểm double-click Finder. Khi xử lý cấu hình demo, đọc tiếp `scripts/voice_booking_demo.py` và `start-booking-demo.cmd`.

## Hỏi giá độc lập với đặt xe

Luồng `FARE` tra địa chỉ và tính giá tham khảo bằng tuyến đường cùng chính sách giá hiện hành. Agent chỉ hỏi điểm còn thiếu hoặc làm rõ tên trùng, rồi đọc giá cho loại xe được hỏi nếu có. Kết quả tra địa chỉ ở trong RAM của phiên. Luồng hỏi giá không xác nhận tuyến đặt xe, không ghi báo giá hay kiểm xe sẵn sàng, không tạo xác nhận hoặc booking. Chọn loại xe trong lượt hỏi giá chỉ đổi loại xe cần tính. Yêu cầu đặt xe rõ ràng mới chuyển sang luồng `BOOK` với các bước xác nhận hiện hành.

Đường gọi trong tiến trình tại `src/services/voice_booking/gsm_backend.py` xác minh chủ phiên, revision và audio epoch trước và sau I/O. Ca PostgreSQL dùng HTTP bản đồ giả lập và so nguyên hàng `call_sessions` trước/sau, kiểm không có hàng báo giá hoặc booking mới.

## Tiêu chí eval phục hồi hội thoại

Đã đặc tả ca khách chọn lại điểm đón sau khi lượt “Số 1” không được nhận và ma trận lỗi giữa chừng. Tiêu chí chấm bao gồm phản hồi tại lượt lỗi, dữ liệu được giữ, lựa chọn theo candidate ID và mốc nghiệp vụ sau câu sửa trong cùng phiên. Điểm đọc tiếp là [đặc tả ca phục hồi](../../eval/voice/README.md#đặc-tả-ca-phục-hồi-hội-thoại), [manifest](../../eval/voice/replay-scenarios.json) và [runner](../../eval/voice/voice-replay.mjs). Cần WAV tái hiện và WAV câu sửa để chạy live. Kiểm preflight của runner đạt 1/1. Test graph chưa chạy được vì `.venv` thiếu `pytest_asyncio` và `langgraph`.

## Phục hồi trạng thái khi tìm địa chỉ

Câu hỏi giá có thể bắt đầu phiên. `route_slot_checker.py` giữ điểm đón ở câu “Giá đi từ Ga Hà Nội” kể cả khi Groq bỏ sót trường đó, và bỏ cụm “hết bao nhiêu tiền xe máy” khỏi truy vấn địa chỉ ở câu có đủ tuyến. Ca hồi quy xác minh agent chỉ hỏi điểm còn thiếu, xác nhận tuyến rồi báo giá, không tạo yêu cầu đặt. Suite graph, host, hiểu lời và latency đạt 94 test, 19 subtest và 1 skip. Ca mới dùng fixture. [Demo 5185](http://127.0.0.1:5185/login).

Trace demo 5184 cho thấy một lượt ngắn chọn theo số thành công, sau đó graph hỏi lại vì điểm đến còn rỗng. Bản 5185 nói rõ địa điểm vừa chọn trước khi hỏi lại điểm còn thiếu. Ca hồi quy gửi “Số 1”, kiểm lời đáp giữ điểm đón và kiểm điểm đón vẫn được dùng khi bổ sung điểm đến. Suite graph, host, hiểu lời và latency đạt 92 test, 19 subtest, 1 skip.

LangGraph chạy một lần cho mỗi transcript final và đọc snapshot chuẩn từ PostgreSQL. `_Call` giữ trong RAM danh sách chọn, câu đang hỏi, proof và số lần hỏi lại. Trace phiên trực tiếp có nhiều lần `no_pickup_candidates`. Mỗi tìm kiếm tăng revision, kể cả tìm rỗng. Bộ đếm trước đây reset khi revision đổi. `voice_booking_graph.py` giữ đếm qua các lần tìm rỗng liên tiếp cho cùng điểm và mở nhập tay ở lần thứ ba.

Khi đang hỏi lại hoặc snapshot có tập ứng viên rỗng, câu gắn rõ một vai trò như “Điểm đón là Ga Hà Nội” có thể phục hồi dù Groq trả `OTHER`, `UNCLEAR` hoặc tạm thời không khả dụng. Bộ kiểm vai trò giữ nguyên chữ địa chỉ, lọc câu do dự, nghi vấn và câu nhiều vai trò. Graph tìm lại một điểm, giữ điểm còn lại và yêu cầu xác nhận tuyến trước khi báo giá. Danh sách thoại có tối đa ba nhãn phân biệt được. Dạng “Số 3, Hồ Hoàn Kiếm, Yên Phụ” có kiểm tra số và tên khớp ứng viên hiện hành. Trace không giữ audio gốc nên chưa có kết luận về nguyên nhân mất từ “Chọn”.

Hai lượt báo giá trực tiếp có cache hit Valhalla, lấy tuyến xe máy trong 1,87–5,94 ms, Mapbox ô tô 279,59–327,53 ms. Tool báo giá mất 463,64–477,56 ms. Từ lúc chốt lượt đến khung trả lời đầu mất 4,805–5,564 giây. Đoạn còn lại gồm STT, Groq, backend và TTS. Người dùng báo turn detection và barge-in hoạt động đúng khi thử tay, đồng thời quan sát mic ngắt quãng và âm rè khi dùng thiết bị cùng OBS. Chưa có bộ đánh giá live riêng cho turn detection và barge-in.

Profile local 5185/8014 trả HTTP 200 ở web và API, Google STT/TTS và VAD báo warmup thành công. Các ca mới trong `tests/test_api/test_voice_booking_graph.py` dùng fixture, không phát lại đúng lượt mic live vừa báo. [Demo](http://127.0.0.1:5185/login).

## Replay audio demo · 24/11/2026

Trace của lượt gần thời điểm báo nhận sai cho thấy VAD chốt đoạn PCM 2,752 giây sau 1,280 giây im lặng và Google STT trả kết quả thành công. Caption khách được gửi trước khi graph xử lý. Trace chỉ giữ mốc và số đo, nên cần WAV gốc để tách nguồn mic, VAD và lỗi nhận dạng.

`eval/voice/voice-replay.mjs` nạp WAV vào mic ảo Chromium và xuất JSON từng lượt cùng trace backend theo call. `replay_stt.py` so cùng WAV trực tiếp qua Google STT. Câu Hồ Hoàn Kiếm → Nhà Hát Lớn tổng hợp đạt cả hai đường và WER/CER bằng 0 sau chuẩn hóa. Web gửi 4,288 giây PCM tới STT; Mapbox trả nhiều lựa chọn điểm đón. Ca happy path đã qua preflight và còn chờ file thu, chưa tạo booking. [Kịch bản và vận hành](../../eval/voice/README.md#chạy-thử-và-lưu-bằng-chứng).

Năm file thu đã được chuyển vào thư mục local bị Git bỏ qua. Silero VAD offline tạo một lượt cho mỗi file và 0 sample clipping. Replay Chromium của ca tái hiện gửi 5,024 giây PCM, giữ cả hai địa danh với WER/CER bằng 0. Sau khi được xác nhận gửi audio đến Google STT và transcript đến Groq, đối chứng file đầy đủ 8,070 giây trả đúng cùng văn bản. Happy path dùng bốn bản thu còn lại, đạt WER/CER bằng 0 sau chuẩn hóa từng lượt và tạo đúng một booking `SIMULATED / CONFIRMED` sau câu đồng ý. Mã trong lời đáp, WebSocket, REST và UI khớp nhau. JSON tổng hợp có nội dung hội thoại lưu local tại `.venv/voice-replay/gsm08_demo_eval_recorded_evidences.json`. [Kỳ vọng từng lượt](../../eval/voice/replay-scenarios.json).

## Đối chứng tìm địa chỉ với VIETMAP · 24/11/2026

Chạy 16 địa danh và địa chỉ công khai qua VIETMAP Autocomplete v4 trên Playground chính thức với focus `21.04,105.85`. Cùng 16 truy vấn chạy qua Mapbox Search Box của backend hiện hành, đối chiếu 10 kết quả gốc đầu tiên và ứng viên sau bộ lọc thoại. 16 truy vấn VIETMAP trả HTTP 200 và có gợi ý. Kiểm 10 ứng viên qua Place, cả 10 trả tọa độ, trong đó 8 nằm trong `GSM_SERVICE_BOUNDS`. Tiêu chí đối chiếu là có đúng địa điểm trong hai lựa chọn đầu, số nhà phải khớp chính xác và tọa độ phải trong vùng phục vụ. [VIETMAP Playground](https://tools.vietmap.vn/playground/autocomplete) · [Bộ lọc Mapbox](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/97b156c3b427db931b2f5a0ccde8810f24fe50ee/src/gsm/mapbox.py).

VIETMAP xếp đúng số nhà ở hạng 1 cho `120 Lê Duẩn`, `354A Lê Duẩn` và `1 Tràng Tiền`. Ba tọa độ nằm trong vùng. Không có đúng số nhà trong 10 kết quả gốc Mapbox của từng truy vấn. Với `Sân bay Nội Bài` và `Nhà ga T2 Nội Bài`, VIETMAP đưa ứng viên phù hợp lên đầu. Mapbox có ứng viên liên quan ở hạng 5 và 3 tương ứng, cả hai bị bộ lọc thoại loại. Cả hai nguồn tìm được Nhà Hát Lớn khi truy vấn không dấu. Lỗi graph ghép cụm hỏi giá vào địa chỉ vẫn cần xử lý riêng.

VIETMAP có ca xếp hạng cần xử lý trước khi dùng cho thoại mặc định. `Đường Hải Đăng` có các đường đánh số ở ba vị trí đầu, trong khi Mapbox giữ đúng tên đường. `Hồ Gươm` đưa địa điểm trùng tên lên trên ở cả hai bên. Với `Hồ Hoàn Kiếm`, VIETMAP đưa hồ lên hạng 3 sau hai địa điểm trùng tên hoặc ở gần. Kiểm qua Place xác nhận ứng viên Sơn Tây cho `Làng cổ Đường Lâm` và ứng viên Chợ Bến Thành đều nằm ngoài vùng demo. Hai ca này kiểm điều kiện vùng phục vụ.

Bước đọc tiếp là `providers.geocode` và `mapbox.search` để thử adapter tìm kiếm VIETMAP riêng, với kiểm tra vùng và xếp hạng tên, số nhà trước khi đưa hai lựa chọn vào thoại. Lượt này xác minh API tìm kiếm và Place trực tiếp. Cần chạy lại qua graph, báo giá và UI trước khi đổi provider mặc định.

## Vùng Mapbox và nhận diện điểm đón, điểm đến · 23/11/2026

Hai backend local 8012 và 8013 trả `/ready` HTTP 200 với `MAPBOX_VALHALLA`. Cấu hình repo dùng `HANOI`, khung `[105.65, 20.85, 106.05, 21.23]` theo tây, nam, đông, bắc. Search Box tìm trong `country=vn` và khung này. Adapter kiểm tọa độ ứng viên lần nữa và lọc thêm theo độ liên quan trên đường thoại. [Cấu hình](../../src/config.py) · [Adapter Mapbox](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/97b156c3b427db931b2f5a0ccde8810f24fe50ee/src/gsm/mapbox.py).

Phát lại transcript tiếng Việt qua graph hiện tại, gọi Groq và Mapbox thật, dùng fixture cho trạng thái phiên và ACK playback. Lượt BOOK từ Đường Hải Đăng đến Đại học VinUni và từ Ga Hà Nội đến Sân bay Quốc tế Nội Bài đều có một ứng viên mỗi đầu và vào câu hỏi xác nhận tuyến. Ga Hà Nội đến Công viên Thống Nhất có năm ứng viên điểm đến, graph đọc hai lựa chọn. Chợ Bến Thành ngoài vùng trả rỗng và graph hỏi lại điểm đến. `120 Lê Duẩn`, `354A Lê Duẩn`, `1 Tràng Tiền`, `Sân bay Nội Bài` và `Nhà ga T2 Nội Bài` cũng trả rỗng ở chế độ lọc cho thoại. Thử riêng `Nhà Hát Lớn Hà Nội` và `nha hat lon` đều trả một ứng viên.

Câu hỏi giá xe máy Hồ Gươm → Nhà Hát Lớn cho `FARE`, `MOTORBIKE` và hai slot đúng ở Groq. Bước kiểm vai trò ghi đè điểm đến bằng chuỗi có thêm “hết bao nhiêu tiền xe máy”, dẫn tới truy vấn rỗng. Hai nhãn ứng viên cho “Hồ Gươm” chỉ địa chỉ ở Hàng Bông và Mỹ Hào. Khi graph đang hỏi chọn điểm đón, trả lời `nha hat lon` cho `CONTINUE / UNCLEAR` và graph lặp câu hỏi chọn điểm đón. Ca ba địa danh nhận HTTP 429 từ Groq. Graph báo chưa hiểu và mời nói lại hoặc gặp tổng đài viên. Ca fixture ba địa danh xác minh graph hỏi lại vai trò trước khi gọi tìm địa chỉ. [Kiểm vai trò](../../src/agents/route_slot_checker.py) · [Graph](../../src/agents/voice_booking_graph.py).

Ba suite `test_gsm_mapbox_valhalla`, `test_gsm_voice_understanding` và `test_voice_booking_graph` đạt 93 test và 19 subtest, bỏ qua 1 ca Groq opt-in. Phép kiểm này dừng ở tìm kiếm hoặc đọc lại hai điểm. STT/TTS, báo giá và đặt chuyến nằm ngoài phép kiểm. Khi xử lý lỗi câu hỏi giá, bắt đầu từ `_compare_proposal` và nhánh tách đích trong `check_route_slots`, rồi đối chiếu truy vấn mà graph gửi đến `search_address`.

## Caption trong phiên demo local

Profile 5184/8013 bật `GSM_VOICE_LIVE_CAPTIONS=1` cho WebSocket khách đã xác thực trên loopback ở development. Host gửi caption khách sau STT và caption trợ lý sau tổng hợp PCM. Nội dung chỉ phục vụ hiển thị trong phiên; sự kiện không có cursor và journal vẫn lưu placeholder. Voice host, latency và booking graph đạt 85 test và 19 subtest. [Wire caption](../contracts/voicecontract.md#events--trạng-thái) · [Bàn giao FE](FE_HANDOFF.md#transcript-local-và-đệm-phát-tts).

## Chốt lượt khi khách nghỉ giữa câu

Trace demo ghi mốc chốt sau 704 ms im lặng. `src/services/voice_booking/audio.py` tăng ngưỡng mặc định của bộ phát hiện lượt live lên 1.280 ms. Ca hồi quy `test_pause_between_clauses_keeps_both_in_one_live_turn` tái hiện việc gửi vế đầu quá sớm trên cấu hình cũ và xác minh một lần gửi có đủ hai vế với khoảng nghỉ 960 ms. Suite voice latency, host và booking graph đạt 83 test và 19 subtest.

Profile local 5183/8012 dùng Chromium, WebSocket, Google STT/TTS và mic ảo. Hai đoạn nói tổng hợp cách nhau 900 ms tạo một mốc chốt ở 1.280 ms, một transcript final và một lời đáp đã phát xong. Phiên test kết thúc HTTP 200. Cần thử tiếp với mic và nhịp nói thật. [Web demo](http://127.0.0.1:5183/login).

## Kiểm tra MVP local · 23/11/2026

Khi UI trên 5181 báo không phát được lời đáp, Chromium tái hiện `server.session.ready` và `server.response.started`, sau đó nhận `TTS_FAILED` với 0 khung PCM. Trace backend 8010 xác nhận đã ghi usage, rồi RPC Google TTS lỗi `connection`. Tiến trình này chạy dưới `CodexSandboxOffline`. Kiểm tra ledger bằng tài khoản chạy profile mới gặp lỗi quyền truy cập riêng.

Profile song song 5182/8011 chạy với quyền mạng và ledger hiện có trong workspace. Chromium đăng nhập bằng tài khoản seed, mở cuộc gọi, phát lời chào 150 khung PCM và gửi ACK. Mic ảo phát lại mẫu tiếng nói, Google STT trả sự kiện transcript final và trình duyệt phát lời đáp 166 khung PCM rồi gửi ACK thứ hai. Phiên thử kết thúc HTTP 200 và không tạo booking. Phiên cũ giữ nguyên. [Web profile đã kiểm](http://127.0.0.1:5182/login) · [Readiness](http://127.0.0.1:8011/ready).

Giữ các tiến trình đang chạy trên 5181/8010. Chromium mở trang đăng nhập và gọi `/ready` từ frontend đều trả HTTP 200. FastAPI trả HTTP 200 cho `/health` và `/docs`. Firebase Auth Emulator trả HTTP 200 trên 9099. Docker Engine 28.0.4 chạy PostgreSQL chấp nhận kết nối và Valhalla healthy, với `/status` trả HTTP 200. [Web local](http://127.0.0.1:5181/login) · [Swagger](http://127.0.0.1:8010/docs).

Probe riêng với dữ liệu tổng hợp xác minh Google TTS tạo audio và Google STT Chirp 3 nhận ra lời nói. Script smoke mặc định chạm `local_quota`. Lượt thành công dùng profile demo trong runbook và ghi usage. Groq trả HTTP 200 cho kiểm tra model `openai/gpt-oss-20b` và một lượt inference có nội dung. Phạm vi xác minh là kết nối từng provider và web → API. Bước còn lại là kiểm cuộc gọi qua micro/loa và luồng đặt chuyến từ đầu đến cuối. [Runbook voice](../google-llm-v1/agent-flow.md).

## Lượt nói dài, xác nhận và báo giá trên nhánh tích hợp

Câu hỏi đặt chuyến cuối dùng thống nhất “Bác có muốn đặt chuyến này không?” trong lời đọc thường, lời đọc từ màn hình và context Groq. “Có” trả lời câu hỏi này được chấp nhận khi NLU trả CONFIRM và có biên nhận phát xong đúng nội dung hiện hành.

Spec ban đầu tại commit `9b5e906`, file `docs/specs/voice-turn-taking/spec.md`, phần “Biên lượt” ghi 15 giây là ngưỡng khởi điểm kế thừa. Khi chạm ngưỡng, hệ thống bỏ cả lượt để tránh gửi phần địa chỉ bị cắt sang đặt xe. Phần “Truyền dữ liệu” yêu cầu giới hạn RAM từng phiên.

VAD online giữ nguyên câu dưới 59 giây và đợi khoảng 704 ms im lặng để gửi một lần cho STT. Khi tiếng nói chạm ngưỡng 59 giây, host giải phóng bộ đệm câu, bỏ phần còn lại của cùng lượt và yêu cầu nói lại sau khi khách dừng. Cách này tránh coi một phần câu là đồng ý đặt xe. Ngưỡng chừa chỗ cho phần âm thanh đệm trong giới hạn đồng bộ khoảng một phút của Google. [Giới hạn Google Speech-to-Text](https://docs.cloud.google.com/speech-to-text/docs/quotas).

Prompt Groq có ví dụ đặt cùng một câu vào hai câu hỏi khác nhau. “Hai địa điểm đều đúng” xác nhận tuyến. Để đặt chuyến, khách cần đồng ý với câu hỏi đặt chuyến vừa nghe. Graph kiểm tra bằng chứng từ transcript và biên nhận phát âm thanh của đúng lượt. Chạy bộ đánh giá Groq với câu mẫu bằng cách bật `GSM_LIVE_CONFIRM_EVAL=1` và chọn test `test_live_confirmation_decisions_on_held_out_turns`. Lần thử trên workspace này bị chặn quyền truy cập ledger trước khi gửi request. [Few-shot prompting của Groq](https://console.groq.com/docs/prompting/patterns).

Khi đọc lại hai điểm đã xác định trong phiên LIVE, graph cho Valhalla tự host tính tuyến xe máy song song. Mỗi process chỉ nhận một việc tính trước, bỏ qua khi đang bận. Mỗi kết quả thành công dùng tối đa 30 giây trong RAM theo call, tọa độ chính xác có thứ tự, engine và costing. Tối đa 32 kết quả, mỗi kết quả tối đa 64 KiB. Khi khách xác nhận, bước báo giá có thể đợi truy vấn trùng đang chạy hoặc lấy kết quả sẵn. Backend vẫn kiểm tra revision, chính sách giá và đội xe cho báo giá mới. Mapbox Directions cho ô tô chạy khi cần tạo giá. Trace có các mốc `graph.map.prefetch_bike`, `graph.map.wait_for_bike` và `graph.map.bike_cache_hit`.

Phép đo trên HTTP loopback mô phỏng 970 ms cho Mapbox và 2.788 ms cho Valhalla. Lần tính tuyến đầu mất 2,96 giây, tuyến khác trên kết nối ấm mất 2,80 giây. Sau khi Valhalla tính xong trong lúc đọc, phần lấy tuyến của báo giá đầu mất 0,97 giây. Lượt tính lại cùng tuyến mất 0,98 giây. Graph đã có cơ chế dùng báo giá READY còn hiệu lực. Các số trên chỉ áp dụng khi cần tính báo giá mới.

## Âm thanh và độ trễ trong bản ghi MVP

Trong trace cuộc gọi `d269c2cb`, lượt `0c863a44` đã nhận ACK của ROUTE, gửi tay đủ 3 giây PCM, chạy STT, Groq và graph. Groq trả intent CONTINUE, action CONTINUE. Hai lần gửi tay tiếp theo chuyển 3,00 và 1,78 giây sang STT và đều nhận transcript rỗng. Backend không lưu PCM của các lượt này. Trong cuộc gọi `094a9a87`, hai lượt nói chồng bản đọc BOOKING nhận WAIT_FOR_AGENT, lượt mới sau ACK xác nhận thành công.

Với client còn dùng sự kiện `client.audio.commit`, khi khách bấm gửi sau câu trả lời nhỏ, bộ đệm 3 giây có thể chỉ còn im lặng. Sau biên nhận hợp lệ, host giữ tối đa 8 giây cho lần gửi tay, tính từ mốc phát xong. Ca kiểm gửi sau 5,52 giây khôi phục đủ 1,96 giây tiếng nhỏ. NLU nhận thêm câu hỏi đang chờ trong request. ROUTE và ROUTE_SLOTS dùng quyết định ngữ nghĩa có bằng chứng và kiểm tra phủ định, điều kiện, sửa thông tin hoặc chỉ xác nhận một điểm. BOOKING vẫn yêu cầu CONFIRM riêng và biên nhận hợp lệ. Phép kiểm request Groq dùng transport giả lập. Lần probe live sau sửa trả VOICE_INTERPRETATION_UNAVAILABLE.

Trong `presentation/mvp-demo.mkv`, khoảng 11,90–13,55 giây có 14 đoạn dài trên 1 ms mà cả hai kênh xuống dưới biên độ 1e-8. Các đoạn bắt đầu ở 12,204, 12,289 và 12,332 giây cùng dài 13,33 ms. Không có mẫu nào vượt 99% toàn thang trong khoảng này. Timestamp AAC liên tục. Tương quan thời gian của sáu lời đáp với trace local cho thấy lượt STT đầu trả rỗng trong khi khách còn nói. Track trộn không đủ để quy tiếng bụp cho thiết bị, OBS hoặc transport.

| Lượt có lời đáp | STT (s) | Graph gồm Groq và tools (s) | TTS (s) | Endpoint đến khung trả lời đầu (s) |
|---|---:|---:|---:|---:|
| Nêu yêu cầu | 2,50 | 3,37 | 2,36 | 8,65 |
| Chọn địa điểm | 1,99 | 1,06 | 1,12 | 4,54 |
| Chốt tuyến, lấy giá | 0,92 | 5,19 | 2,47 | 9,06 |
| Chọn xe | 0,99 | 1,85 | 1,82 | 5,38 |
| Trả lời sau tóm tắt | 1,61 | 0,97 | 2,12 | 5,16 |

VAD chờ thêm 704 ms trước endpoint ở các lượt này. `quotes.prepare` chạy hai truy vấn tuyến live song song sau khi kết thúc giao dịch đọc. Với fixture giữ thời gian DRIVE và TWO_WHEELER ở 970 và 2.788 ms, thời gian chuẩn bị tuyến giảm từ 3,765 xuống 2,799 giây. Trong phép thử từ lúc host xử lý PCM đến khung phản hồi đầu, với độ trễ STT, TTS và phần graph còn lại cố định theo lượt chốt tuyến, số đo tương ứng là 8,628 và 7,631 giây. Chưa có số đo live sau sửa.

`host.py` gửi trước tối đa 20 khung TTS đã tổng hợp. Trong phép thử làm chậm bộ gửi 320 ms, trước sửa có khung đến muộn 140 ms so với lịch phát, sau sửa mọi khung đều kịp lịch. Khung đầu vẫn gửi ngay. Biên nhận vẫn đợi trình duyệt phát hết. `turn_session.py` đưa PCM nối tiếp hợp lệ qua VAD khi mở lượt sau một STT rỗng. Test thu lại đủ 400 ms trước đây bị bỏ. Ca kiểm dùng `tests/test_api/test_voice_latency.py` và các ca wire Chrome.

## Giữ lời đọc xác nhận chuyến đến khi phát xong

Trong lượt demo 5179, VAD ngắt hai câu chốt chuyến trước ACK dù TTS đã bắt đầu phát. Host chỉ tạm ngăn ngắt tự động khi đang đọc bản xác nhận BOOKING. Khách vẫn có thể chủ động ngắt và nói lại sau đó. Âm thanh nói chồng không đủ điều kiện xác nhận. Ca host fixture phát hết câu đọc qua VAD onset, ghi ACK đúng bản xác nhận và gửi một câu mới sau ACK. Google STT/TTS local cap đã tắt trên profile demo, Groq chỉ ghi ledger và các RPC liên quan đã thành công.

Với ROUTE, nếu Groq trả `CONTINUE` thuần túy, graph chấp nhận các câu xác nhận nguyên lượt như “Đúng rồi”, “Đồng ý” hoặc “Tôi đồng ý” khi có đúng ACK và khách chưa thay đổi dữ liệu. BOOKING giữ quy tắc xác nhận riêng. [Màn gọi 5178](http://127.0.0.1:5178/customer/call).

## Nhận dạng đoạn khách tự gửi khi VAD chưa nhận ra lời

Trong cuộc gọi 5178, lượt khách gửi thủ công có 1,96 giây PCM và dừng trước STT. Lượt kế tiếp gọi STT rồi yêu cầu nói lại vì thiếu văn bản dùng được. `TurnSession.commit` chuyển tối đa 3 giây PCM gần nhất tới STT khi khách chủ động gửi và VAD chưa tạo đoạn. Với ACK cùng lượt thu, cắt toàn bộ dữ liệu trước mốc ACK. Khi STT thiếu văn bản dùng được, ACK hiện hành còn hiệu lực cho lượt thử tiếp theo. Revision, audio epoch và yêu cầu xác nhận tiếp tục được kiểm tra qua graph. Ca host fixture xác minh cắt đúng mốc và đi từ “Đúng rồi” tới báo giá có lựa chọn xe. Trace thêm số mili giây PCM nhận được khi timeout và mốc STT thiếu văn bản.

## Báo giá và tiếp tục chọn xe bằng lời

Lượt xác nhận tuyến live trên 5179 đạt `eligible=true`. Từ lúc chốt lượt đến PCM đầu là 15,13 giây, trong đó `quote_ride` mất 8,39 giây. Graph trả giá vì lượt trước đã được phân loại `FARE`. Báo giá hiện mời khách chọn loại xe nếu muốn đặt. Một lượt chọn xe tiếp theo trên báo giá hiện hành tạo bản xác nhận riêng, còn câu hỏi giá giữ nhánh `FARE`. Mẫu “Đúng rồi” tạo offline đã qua Silero và được Chirp 3 US nhận đúng. Probe Groq với “Lấy xe máy nhé” trả `BOOK.CONTINUE`. Ca Chrome với provider fixture đi đến màn xác nhận, chưa tạo chuyến. [Màn gọi 5178](http://127.0.0.1:5178/customer/call).

## Giữ xác nhận hiện hành khi dựng lại lượt thoại

Trace trên demo 5178 ghi lời đọc có ACK, sau đó kết quả `OTHER.UNCLEAR` làm mất ngữ cảnh chốt chuyến. `src/agents/voice_booking_graph.py` giữ `waiting_for=BOOKING` khi báo giá và xác nhận hiện hành còn khả dụng. Kết quả `OTHER` ở bước này dẫn đến đọc lại đúng bản xác nhận. Lượt chốt vẫn cần một ACK mới, câu đồng ý và binding cùng phiên. Hai câu mở đầu mẫu qua Groq đều trả `BOOK.CONTINUE` và đi tới bước xác nhận tuyến trên backend fixture. Nhãn `Eco 4 cho` từ dữ liệu hiện có hiển thị và đọc thành `Ô tô 4 chỗ Eco`. Nội dung và hash đã lưu vẫn là cặp giá trị gốc.

Ca Chrome dùng provider fixture chạy chọn xe trên màn hình, phát lời xác nhận và tạo đúng một chuyến trong PostgreSQL QA. [Handoff frontend](FE_HANDOFF.md) mô tả chỉ báo mic và nút xác nhận khi đồng bộ nền.

## Xác nhận đặt chuyến theo ngữ nghĩa

Ở bước BOOKING, `gsm_voice_prompt.md` hướng Groq phân biệt đồng ý đặt chuyến với đồng ý riêng tuyến hoặc giá. Graph yêu cầu `CONFIRM` có bằng chứng trong transcript và ACK của bản xác nhận đang hiệu lực. `src/agents/booking_consent.py` kiểm dấu hiệu phủ định, điều kiện, câu hỏi, lời thuật lại, đổi thông tin và câu nhận dạng không đủ nghĩa. Khi khách nói “đặt chuyến này cho mình”, người đi trên bản xác nhận phải là `SELF`. Bằng chứng AUDIO, hash xác nhận và khóa idempotency đi qua nghiệp vụ hiện hành.

Kiểm offline 132 ca và 15 subtest, gồm đồng ý cách nói mới, đổi người đi, Groq gắn nhầm `CONFIRM`, ACK cũ và lượt trùng. Probe riêng với dữ liệu mẫu đã xác minh Groq live trả `CONFIRM` cho “Dạ, tôi đồng ý” và “Triển luôn giúp mình đi”. Câu điều kiện nhận `CONTINUE`. Probe chỉ gọi NLU. Demo cập nhật ở 5178/8007 để giữ phiên đang mở trên 5177. [Màn gọi local](http://127.0.0.1:5178/customer/call).

## Bản đọc tuyến và xác nhận đặt chuyến

`src/gsm/voice_text.py` dựng câu đọc từ điểm đón, điểm đến, người đi, dịch vụ và số tiền đã chốt. `src/gsm/bookings.py` giữ bản tóm tắt viết và hash của từng xác nhận. Voice dùng câu đọc riêng cho cả lựa chọn bằng lời và lựa chọn trên màn hình. Quote đọc từng giá bằng chữ, đánh dấu giá thử nghiệm hoặc giá tham khảo. Khi có hai địa danh khác nhau trong cùng thành phố, câu đọc có thể lược phần hành chính trùng và mã bưu chính. Địa chỉ có số nhà hoặc tên đường vẫn giữ chi tiết đó. Sau câu hỏi đặt chuyến, câu trả lời như “Dạ có ạ” cần một lượt riêng sau ACK hợp lệ của xác nhận hiện hành.

Qua 11 ca PostgreSQL QA, gồm bốn ca Chrome với audio và provider fixture. Ca xác nhận cũ kiểm màn hình vẫn hiện nội dung gốc, TTS nhận câu đọc riêng và biên nhận AUDIO giữ nguyên hash đã lưu. Ca Chrome ngắt lời vẫn hủy đúng phản hồi. Ca báo giá và địa chỉ mơ hồ kiểm nguồn từng giá, số tiền và chi tiết phân biệt địa điểm. Google TTS và tiếng phát từ loa cần xác nhận khi thử demo. [Harness Chrome](../../tests/test_api/test_voice_host_postgres.py) · [Mở demo và inspector](../google-llm-v1/agent-flow.md#trace-cuộc-gọi-trên-máy-phát-triển).

## Đọc xác nhận đặt chuyến trên màn hình và thoại

Host phân biệt lúc bắt đầu tổng hợp TTS và lúc gửi khung PCM đầu tiên. VAD bắt đầu trước PCM không hủy lời đọc hoặc cấp một lượt đồng ý. Một yêu cầu xác nhận hiện hành do UI chuẩn bị được host nhận và đọc một lần theo binding. Mốc nhận đọc nằm riêng với receipt AUDIO. ACK khớp phản hồi và xác nhận còn hiệu lực mới ghi receipt, sau đó khách cần một lượt đồng ý riêng. Tóm tắt mới dùng nhãn phương tiện tiếng Việt, số tiền theo đơn vị đồng và ghi rõ nguồn cước mô phỏng. Bản tóm tắt và hash đã lưu vẫn dùng cặp giá trị lúc tạo.

Suite host với PostgreSQL QA đạt 5 ca, gồm Chrome chọn xe bằng nút, phát hết tóm tắt và chỉ tạo chuyến mô phỏng sau lượt đồng ý riêng. Các ca host/graph kiểm ngắt trước và sau PCM, ACK sai, xác nhận đổi cùng revision và dedup khi nối lại. Dịch vụ thật giữ phiên riêng; lượt kiểm dùng audio và provider fixture. [Cách mở bản kiểm thử](../google-llm-v1/agent-flow.md#trace-cuộc-gọi-trên-máy-phát-triển).

## Trace vòng đời lượt thoại · 22/11/2026

`GSM_VOICE_TRACE=1` gắn mã phiên, lượt và phản hồi vào các mốc xử lý thoại. Graph ghi intent/action đã kiểm tra, kết quả kiểm slot, số ứng viên và mã nhánh trả lời. Trình đọc local lọc theo phiên, đếm tool và tính khoảng từ kết lượt đến khung đầu hoặc từ khung cuối đến ACK khi có đủ mốc. [Cách chạy và đọc trace](../google-llm-v1/agent-flow.md#trace-cuộc-gọi-trên-máy-phát-triển).

Kiểm 144 ca fixture và 4 subtest. Backend trace loopback trả `server.session.ready` cho vé thật của một phiên QA riêng. Trình đọc lọc đúng phiên và thấy cả mốc mở lẫn đóng kết nối. Lượt kiểm tích hợp gửi zero audio và không tạo chuyến.

Profile inspector 5176/8005 bổ sung opt-in nội dung cho một cuộc gọi, giữ transcript và slot trong RAM đến khi dừng hoặc đóng socket. Ca kiểm riêng với một WAV tổng hợp công khai chạy Google STT, Groq và TTS live. Ledger STT giữ nguyên 600 giây đã giữ trước đó và ghi thêm 2 giây. Probe nhận 94 khung PCM và không tạo chuyến. Ca Chrome dùng PCM giả kiểm cả hai ứng viên hiển thị trong lúc phát và ACK được gửi qua cùng kết nối. Cap Google mặc định giữ cho profile không bật opt-out.

## Tích hợp voice agent với PR #29 · 22/11/2026

`feature/voice-agent-flow` hợp nhất `origin/main@2c45864`. Host dùng ticket và wire 1.0, khởi tạo trước Google client và VAD, rồi phát PCM theo nhịp. Log thời gian chỉ có mốc, số liệu và ID tương quan. Agent kiểm tra vai trò điểm đón/đến trước khi tra, lọc kết quả Mapbox theo độ liên quan cho thoại và yêu cầu đồng ý rõ ràng sau ACK của bản phát hiện hành. Xác nhận tuyến, báo giá và đặt chuyến dùng lại revision, audio epoch và idempotency của GSM. TTS lỗi mở quyền nhập tay qua trạng thái hiện có nếu phiên còn hợp lệ. Profile local có tùy chọn bỏ giới hạn TTS cục bộ và vẫn ghi usage.

Toàn bộ suite backend trên PostgreSQL QA đạt 274 ca và 4 subtest, với hai ca Chrome để opt-in. Lượt kiểm lại phạm vi tích hợp sau khi siết consent và fallback TTS đạt 189 ca và 4 subtest, gồm hai ca Chrome với provider fixture. Mỗi ca tạo đúng một booking `CONFIRMED` trong DB. Ca ngắt lời xác minh hai phản hồi bị hủy không nhận ACK. Bộ test host/Google sau khi khôi phục tùy chọn cap TTS đạt 33 ca offline. Nghiệm thu live cần kiểm lại Google STT/TTS, Groq, Mapbox/Valhalla, micro/loa thật và độ trễ end-to-end. [Cấu hình host](../google-llm-v1/agent-flow.md) · [Harness Chromium và PostgreSQL](../../tests/test_api/test_voice_host_postgres.py).

Profile demo local tạo đúng request STT `chirp_3` ở `us` và TTS `vi-VN-Chirp3-HD-Aoede` với client giả. Hai RPC giả ghi đủ lượt giữ quota và kết quả trong ledger QA. Docker build với `GSM_INCLUDE_VOICE=1` đạt `pip check` và nạp SDK Google, VAD và REST 1.6.0 trong container tắt mạng.

## OTP môi trường demo và báo giá VinUni · 22/11/2026

FE 5173 hiện dùng FastAPI 58085 trên máy dev. `GSM_EMULATOR_OTP_HOURLY_LIMIT` đặt hạn mức gửi theo client của Firebase Auth Emulator, mặc định 10 mỗi giờ, bản demo local dùng 60. Firebase thật dùng 10 mỗi giờ. Mỗi số chờ ít nhất 60 giây giữa hai lần gửi. API trả thời gian còn lại khi chạm hạn mức. Chromium đã gửi và xác minh qua emulator. Tuyến VinUni có dữ liệu định tuyến cho hai phương tiện, fleet mô phỏng chỉ có xe máy phù hợp tại lần báo giá. [Số đo và ảnh](FE_HANDOFF.md#duyệt-lại-đăng-nhập-và-chọn-xe--22112026).

## Search Box qua dev 8001 · 22/11/2026

`src/gsm/mapbox.py` giữ nguyên các ID Mapbox đang vừa giới hạn. Với ID dài hơn 250 ký tự, adapter dùng SHA-256 có tiền tố riêng để các thao tác đọc gợi ý và cấp ứng viên trả cùng `place_ref`. Khi thiếu `full_address`, nhãn lấy thêm `address` và `place_formatted` từ provider. Cùng schema REST 1.6.0. Đã chạy 37 ca adapter và FastAPI/PostgreSQL. Backend 8001 đã khởi động lại trên `Quoosc` và phục vụ cổng Vite 5173. [Bằng chứng UI live](FE_HANDOFF.md).

## REST 1.6.0 · Xem tuyến trước báo giá · 22/11/2026

Ba thao tác mới nằm trong `src/gsm/quotes.py` và `src/gsm/api.py`. Gợi ý địa chỉ và xem trước tuyến là thao tác đọc. Xem tuyến đọc trạng thái đã xác thực trước khi gọi provider rồi kiểm lại revision, trạng thái call và audio epoch. `route-draft` lưu lựa chọn và đảo điểm theo idempotency. Receipt của thao tác này chỉ lưu ID phiên và revision.

- `updateRouteDraft` kiểm ứng viên theo call, slot và hạn. GPS giữ điểm đã chọn cho tới khi khách chọn đề xuất. Việc xác nhận hai điểm trước báo giá dùng `confirmRouteButton` hiện hành.
- `previewRoute` trả LineString `[lng, lat]`. CAR dùng Mapbox Directions, MOTORBIKE dùng Valhalla khi chạy `MAPBOX_VALHALLA`. Geometry chỉ tồn tại trong response tạm thời. Không thêm migration, không ghi consent hoặc tạo booking trong thao tác preview.
- `pytest -q tests/test_api` đạt **101** ca với PostgreSQL loopback. Ca mới kiểm quyền, revision cũ, hai engine, sự cố provider, đảo điểm và xác minh preview không ghi quote, consent hoặc booking. Mapbox Directions live trả 44 tọa độ cho hai điểm công cộng ở Hà Nội. Tuyến Valhalla kiểm bằng HTTP fixture. [Test PostgreSQL hiện hành](../../tests/test_api/test_gsm_vietmap_postgres.py).

Trên `Quoosc` tại `E:/BUILD-PHASE/P-081`, chạy lại toàn bộ `tests/test_api` với PostgreSQL loopback, đạt **102** ca. Giữ quyền gọi `previewAddress` của operator được phân công và ca kiểm gợi ý khi nhập địa chỉ.

## Gợi ý địa chỉ khi nhập · 21/11/2026

Thêm thao tác đọc `previewAddress` vào luồng C3. Gợi ý không thay đổi revision. Khi người dùng chọn, FE lấy danh sách ứng viên chính thức rồi dùng candidate ID của backend để xác nhận tuyến. Lỗi GPS trả thêm lý do cho trường hợp sai số lớn, vị trí quá cũ hoặc ngoài vùng phục vụ.

## Sau review 1.4.0 · 18/11/2026, 22:25 (UTC+7)

Hai mục hậu review đạt. Nhánh `Quoosc`, HEAD `19b7c31`, với thay đổi 1.4.0 và bản sửa quote trong working tree.

### Báo giá khi chỉ mở ô tô

`prepare` chỉ gọi Routes cho loại có policy đang bán. `_ready_options` trả `NO_VEHICLE` cho loại chưa mở, giữ đủ hai mục `availability` và chỉ dùng `PROVIDER_UNAVAILABLE` cho lỗi định tuyến ở loại đang bán. Giữ schema, enum và version 1.4.0. Khi thử lại nhánh cũ trong bộ test, ca hết ô tô tái hiện `503 TOOL_UNAVAILABLE`.

| Ca PostgreSQL + Google HTTP fixture | HTTP của GSM | Kết quả |
|---|---:|---|
| Ô tô còn xe, DRIVE có tuyến 9 km | 201 | Một option CAR giá **88.500 VND**. CAR `READY`, MOTORBIKE `NO_VEHICLE`. Không gọi TWO_WHEELER. |
| Ô tô hết xe, DRIVE có tuyến | 409 | `NO_VEHICLE`, `RETURN_TO_CALL`. Không gọi TWO_WHEELER. |
| DRIVE nhận 429 từ Google fixture | 503 | `PROVIDER_QUOTA_EXCEEDED`, `RETRY_SAME_REQUEST`. Không gọi TWO_WHEELER. |

Code ở [quotes.py](../../src/gsm/quotes.py), test ở [test_gsm_google_postgres.py](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/66a28ca102afb0484d73c72af63e00b73959b4aa/tests/test_api/test_gsm_google_postgres.py). Nghĩa của `NO_VEHICLE` được ghi trong [OpenAPI](../contracts/reference/openapi.json), [hợp đồng API](../contracts/apicontract.md) và [hướng dẫn Terra](backend-catalog/INTEGRATION.md).

### Dev cổng 8000 và booking QA

- **Dev:** xác định tiến trình 1.3.0 dùng PostgreSQL `127.0.0.1:55483/gsm08`, readiness trước nâng trả 503. Dừng API/worker cũ, tạo bản sao DB bằng PostgreSQL template `gsm08_dev_pre14_20261118_222343` trên cùng instance và kiểm DB sao lưu còn đủ 001–004. Chạy `python -m src.gsm.db migrate` rồi `python -m src.gsm.db seed`. Dev có đủ 001–005, gồm `005_atomic_booking`, và 4 xe mỗi loại. Đã đối chiếu 5 bản ghi người dùng cũ giữ nguyên. DB trước và sau nâng có 0 booking.
- **Dev tại thời điểm kiểm ngày 18/11:** [Swagger](http://127.0.0.1:8000/docs), [readiness](http://127.0.0.1:8000/ready) và [OpenAPI](http://127.0.0.1:8000/openapi.json) đều HTTP 200. OpenAPI công bố **1.4.0**, cả hai POST booking khai báo 201. Dev dùng GOOGLE và Firebase Auth Emulator. Probe Places trên cấu hình dev vẫn trả `503 PROVIDER_REQUEST_DENIED`, nên booking live chưa được xác minh.
- **QA:** FastAPI `127.0.0.1:58081` dùng PostgreSQL riêng `gsm08_integration_post_review_153c7d5dbdf7` và Google HTTP fixture. Chỉ mở CAR. Worker dừng khi gửi consent SCREEN. Phản hồi **đầu tiên** của `POST /api/v1/bookings` trả **201 CONFIRMED**, mã `GSM-DEMO-EBB55197830A4FBE976126D`, cước **38.350 VND**. Tra theo mã trả 200, cùng giá và booking đã lưu. Replay cùng key trả 201, body giống hệt, DB chỉ có một booking và một phân bổ. QA đã dọn sau kiểm. Worker dev vẫn dừng.

### Lệnh và giới hạn

- `GSM_REQUIRE_POSTGRES_TESTS=1` và `GSM_TEST_DATABASE_URL` trỏ PostgreSQL local. Chạy `python -m pytest tests/test_api/test_gsm_google_postgres.py -q -k car_only_quote --tb=short`: **3 đạt, 0 trượt**. Chạy `python -m pytest tests/ -q --tb=short`: **127 đạt, 0 trượt**. `ruff check src/ tests/` và `git diff --check` đạt.
- Evidence đã che nằm ngay trong mục này. Google live, SMS tới SIM và audio thật theo [mốc tích hợp và backlog](backend.md#backlog-backend). Docker/staging xem mục nghiệm thu bên dưới.

> **Bản gửi Quốc review · REST 1.4.0 · 18/11/2026.** 31 operation. Booking mới trả HTTP 201 và CONFIRMED cho nút lẫn thoại. Kết quả local B01–B09 ở dưới. [Luồng được duyệt](MVP_FLOW.md) · [Tích hợp và hướng dẫn chạy](backend-catalog/INTEGRATION.md).

## Nghiệm thu backend 1.4.0

Kiểm ngày 18/11/2026 (UTC+7) trên Windows, nhánh `Quoosc`, HEAD `19b7c31` với phần thay đổi 1.4.0 chưa commit trong working tree. Python 3.11, PostgreSQL 18.6 loopback, schema/database QA riêng, Uvicorn, Chromium và Firebase Auth Emulator `demo-gsm08` trên loopback. Giá là PROJECT_DEMO. Xe, pin và điều phối là SIMULATED. Google dùng HTTP fixture và lượt thoại dùng proof tổng hợp từ cổng tin cậy.

| Ca | Kết quả và bằng chứng |
|---|---|
| B01 | **PASS.** Chromium gửi consent SCREEN qua Uvicorn khi worker dừng, nhận 201 CONFIRMED cho cả ô tô và xe máy. PostgreSQL lưu một booking và một xe. GET chi tiết khớp response, tra theo mã khớp cước và owner. Chạy worker lại không đổi kết quả. |
| B02 | **PASS với proof tổng hợp.** Host ghi AUDIO receipt và lượt nói cuối hợp lệ. API voice nội bộ trả 201 CONFIRMED. Thay reference receipt bằng ID không tồn tại trả 409 và lịch sử vẫn rỗng trước lần gửi hợp lệ. Voice transport thật chưa chạy. |
| B03 | **PASS.** Nút/voice chạy đồng thời và replay nút giữ cùng status, body, booking ID, mã và một phân bổ. Chromium làm mất response sau commit và làm mất request trước commit để kiểm đối soát hoặc gửi lại cùng key. |
| B04 | **PASS.** Hai khách có hai quote với cùng xe cuối. Hai commit đồng thời trả đúng một 201 và một 409 NO_VEHICLE/REQUOTE. Chỉ chủ chuyến tra được mã. |
| B05 | **PASS với fixture.** Kiểm cả hai loại, pin vừa đủ và thiếu 1 m, thứ tự chọn xe, hết xe sau quote, provider lỗi, expiry và đổi điểm/ngữ cảnh. Hỏi cước giữ nguyên số xe, số booking bằng 0. |
| B06 | **PASS.** PostgreSQL trigger test làm lỗi khi ghi event sau khi phân bổ xe và INSERT booking. Giao dịch bỏ mọi thay đổi trên fleet, booking, quote, confirmation và receipt. Retry cùng key trả 201. |
| B07 | **PASS.** Ownership, lịch sử theo mã và đặt lại; call đích phải chốt tuyến, lấy giá mới. Hàng chờ, claim/withdraw/resolve và ngữ cảnh route/quote sau claim qua Chromium. PostgreSQL tests kiểm hai hành động tranh nhau và callback/tool cũ không được sửa ca sau handoff. |
| B08 | **PASS.** Tái tạo DDL 1.3.0 và bản ghi pending, migrate 005 hai lần, seed hai lần. Worker xử lý pending cũ mà không trừ xe bảng mới. GET qua mã giữ cước/mã, replay vẫn 202 với body đã lưu. Booking mới 201 khi worker dừng. |
| B09 | **PASS với Firebase Auth Emulator thật.** Qua Uvicorn và schema mới, migrate/seed hai lần, xin mã 200, verify khách 200, tạo/đọc/kết thúc call 201/200/200. OTP sai, hết hạn, dùng lại đều 401. Cấp OPERATOR qua lệnh quản trị rồi verify challenge mới trả 200, đúng user và role từ DB. Đọc hàng chờ 200, mở call như CUSTOMER bị 403. |

- `GSM_REQUIRE_POSTGRES_TESTS=1` và `GSM_TEST_DATABASE_URL` trỏ PostgreSQL QA, chạy `python -m pytest tests/ -q --tb=short`: **124 passed**, không skip PostgreSQL. B01–B08 tái hiện trong [test_gsm_postgres.py](../../tests/test_api/test_gsm_postgres.py), [test_gsm_google_postgres.py](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/66a28ca102afb0484d73c72af63e00b73959b4aa/tests/test_api/test_gsm_google_postgres.py) và [test_gsm_phone_agent.py](../../tests/test_api/test_gsm_phone_agent.py).
- `ruff check src/ tests/ scripts/gsm_integration scripts/gsm_google_smoke.py`, `python -X utf8 scripts/check_docs.py`, `git diff --check`: pass. [Test Swagger/OpenAPI](../../tests/test_api/test_gsm_openapi.py) kiểm các ví dụ theo schema, parity của 31 operation và schema cho hai POST booking. Probe Uvicorn độc lập tại cổng 58087 nhận `/ready`, `/docs` và `/openapi.json` đều 200, version 1.4.0. Cổng QA đã dừng sau kiểm.
- Vite `VITE_API_BASE_URL=http://127.0.0.1:58081` và `GSM_INTEGRATION_MODE=pilot-fixture python -m scripts.gsm_integration.run`: **8 ca Chromium, 0 lỗi**, Uvicorn/PostgreSQL thật, Google HTTP fixture. Log và ảnh synthetic của lượt chạy ở `%TEMP%/gsm08-integration-lw1o9cr2`. [Cách chạy lại](../../scripts/gsm_integration/README.md).
- Compose `config --quiet` pass với env mẫu và input tổng hợp. Docker Desktop Linux engine thiếu named pipe nên chưa build hoặc chạy image. Workflow diễn tập kiểm migration lặp, readiness và contract 1.4 trong image, còn chờ chạy trên runner có Docker.
- Workbook [API 1.4](../../outputs/gsm08-backend-1.4/GSM08_API.xlsx) và [Use Cases 1.4](../../outputs/gsm08-backend-1.4/GSM08_UseCases.xlsx) đã xuất và kiểm 10 sheet. Hai file gốc 1.3 đang được Excel mở. Bản 1.4 nằm tại `outputs/gsm08-backend-1.4` trong lúc chờ thay file ở thư mục catalog.

Ma trận API/voice dùng [OpenAPI 1.4.0](../contracts/reference/openapi.json) và các test trên. `requestPhoneOtp` / `verifyPhoneOtp` / `getMe` → B09. `createBookingButton` / `createBookingVoice` / `getOperation` → B01–B04/B06/B08. `searchAddress` / `confirmRouteButton` / `createQuote` → B05. `listBookings` / `rebook` / nhóm handoff → B07. Bài test agent gọi đủ 8 tool `read_call`, `search_address`, `set_booking_for`, `quote_ride`, `prepare_summary`, `lookup_bookings`, `rebook_ride`, `request_operator` và xác nhận qua internal voice endpoints với proof tổng hợp.

Để tái hiện OTP, dùng [hướng dẫn Emulator và Swagger](backend-catalog/INTEGRATION.md). Test trong emulator dùng dữ liệu thử, kết quả chỉ giữ status và vai trò. Các ca cần chủ project hoặc nhóm tích hợp gồm Google Billing/quyền Places, Geocoding, Routes và Maps JS, SMS đến SIM, và audio đầu cuối. Google live vẫn `GOOGLE_LIVE_CONFIG_PENDING`. Voice live vẫn `VOICE_INTEGRATION_PENDING`.

Migration 005 bỏ mặc định pending. Dừng writer 1.3 trước khi migrate. Seed development thêm bốn xe mỗi loại và giữ các phân bổ đã có. Worker Compose thuộc profile `legacy` và chỉ xử lý booking pending cũ. Cổng dev 8000 đã nâng lên 1.4.0 ở lượt hậu kiểm ghi bên trên.


Đối chiếu desktop 20/11. Ba sửa lỗi FE dùng hợp đồng hiện có. Các yêu cầu dữ liệu bổ sung có tiêu chí nghiệm thu theo từng màn trong [backlog](backend.md#backlog-backend). [Chẩn đoán Google live](google-nonvoice/LIVE_ACCEPTANCE_2026-11-18.md).

## Xuất bằng chứng benchmark voice

`python -m eval.voice.reporting.export` xuất báo cáo v3.0 từ batch QA hoặc cặp summary/trace đã lọc. Bằng chứng G02 nằm trong `.venv/g01-qa/exports/` và báo cáo dựng lại nằm trong `.venv/g01-qa/voice-reports/`. [File đưa vào Git và lệnh xuất](../../eval/README.md#file-đưa-vào-git).

Kiểm tra offline từ hai bản xuất G02 đã lưu. Batch final-acceptance có 5/6 ca đạt. Batch route-first-acceptance có 1 ca đạt, 4 lỗi provider chưa chấm và 1 ca WAV chưa chạy. Bộ kiểm thử có 522 test đạt, 78 skip và 119 subtest đạt. Đây là kiểm tra lớp báo cáo từ dữ liệu cũ. Trạng thái nghiệm thu G02 tiếp tục theo kế hoạch G02.

## Kế hoạch bàn giao eval vùng miền và agent flow · 27/11/2026

[Runbook release](../../eval/release/README.md) đi từ chuẩn bị dữ liệu đến report và comparison. Người nhận dùng [task speech](../../eval/datasets/RELEASE_BENCHMARK_TASK.md), [prompt và mẫu golden](../../eval/datasets/GOLDEN_AUTHORING.md) và [mẫu đặt xe bốn lượt cho QA](../../eval/release/QA_JOURNEY.md). Scorer v2 và viewer hỗ trợ breakdown WER, intent, chất lượng thoại, latency, chi phí và liên kết clip/turn/attempt. Khi đổi checkout, ghim cùng harness, dataset và policy để đối chiếu A/B.

Kiểm tra offline trên working tree tích hợp: 133 test Python và 15 test Node đạt; Ruff và diff check đạt. Diễn tập độc lập nhập hai WAV tự tạo, kiểm coverage, sinh/validate hai report seed 24 cặp case/mode, rebuild ra cùng SHA-256 và compare ra INCONCLUSIVE theo policy fixture. Edge mở thư mục release, hiển thị 28 metric và tô đúng “Rồng”/“Rừng” trong trace miền Trung đã kiểm SHA-256. Hai release seed là giả lập.

Live còn cần checkout sạch, project Google và quota, DB template QA, WAV có nhãn và thiết bị của Voice owner. Driver hiện đo playback trên client QA có đệm PCM và chạy tuần tự. Browser React, tải đồng thời nhiều hội thoại và kết quả trên ViMD đầy đủ còn thiếu bằng chứng. Các fixture/action ngoài capability được ghi trong preflight. [Kế hoạch và tiêu chí nghiệm thu](../brainstorms/plans/2026-11-27-voice-eval-handoff-plan.md).

## Lưu trữ smoke ngày 28–29/11

Các batch 3/20 clip ViMD, 48 câu intent và 11 hội thoại chỉ phục vụ chẩn đoán. Bộ mẫu, runner dùng một lần và đầu ra chưa được Git theo dõi đã chuyển vào `.venv/g01-qa/archive-smoke-20261129/eval/` trên máy QA. Harness chung vẫn ở `eval/release/`. Kiểm tra độc lập EC2 thấy 113 file src/prompts khớp working tree và 33 file web khớp web image phát hành. Terraform plan không có thay đổi. Chưa có build frontend từ checkout sạch để gắn bundle với Git SHA.

## Chọn lại địa chỉ sau lượt nghe sai

Pilot MVP cũng đã bỏ trần STT 600 giây dùng chung qua `GOOGLE_STT_DISABLE_LOCAL_CAP=1`. SSM xác nhận cả hai cờ STT/TTS đều bật trong container và HTTPS readiness thành công. Bộ đếm usage vẫn hoạt động.

Ngày 29/11, pilot EC2 bật `GOOGLE_TTS_DISABLE_LOCAL_CAP=1` trong Compose để bỏ trần ký tự tích lũy. Ledger tiếp tục ghi usage. API healthy và Google TTS đã trả WAV hợp lệ cho câu thử 87 ký tự, vượt 75 ký tự còn lại theo trần cũ.

Trong voice booking trên pilot, khi đang chọn một địa chỉ từ danh sách đã nghe mà tìm địa chỉ khác không có kết quả hay gợi ý thay thế, graph đọc lại danh sách còn hiệu lực. Lượt chọn số kế tiếp dùng thứ tự vừa đọc, giữ điểm GPS và yêu cầu xác nhận tuyến. Xem `src/agents/voice_booking_graph.py` và ca `test_failed_dropoff_lookup_can_retry_played_choices_by_number`. Graph và voice host đạt 150 test, 124 subtest. API pilot chạy image `api-choice-retry-20261129`, SSM xác nhận container healthy và HTTPS ready/login qua. Chuỗi hồi quy dùng transcript và bản đồ giả lập. Chưa thử lại bằng mic thật.

## Đọc địa chỉ và kết thúc cuộc gọi khi có mã chuyến

Graph giữ nguyên địa chỉ điểm đến khi đọc xác nhận. Danh sách gợi ý cắt theo thành phần ngăn bởi dấu phẩy và mở rộng nhãn trùng để giữ các điểm phân biệt được. Host ghép PCM của nhiều đoạn TTS thành cùng một phản hồi có một ACK. Lời đọc mã mang ID booking đã xác nhận. Sau ACK đúng hoặc lỗi TTS của riêng lời cuối, host khóa dòng call, đối chiếu customer, trạng thái ACTIVE, epoch, booking ID rồi dùng finish_call. Xem src/agents/voice_booking_graph.py, src/services/voice_booking/host.py và tests/test_api/test_voice_host_postgres.py.

SSM đã xác nhận API healthy, HTTPS login/ready và bundle web mới. API api-voice-finish-20261129 và web web-voice-finish-r2-20261129. Kiểm thử PostgreSQL/Chromium QA đạt 9/9, gồm xác nhận mic ended và bookingId khi đọc mã thành công hoặc TTS lỗi. Chưa gọi bằng thiết bị thật trên pilot.

## Hỏi ngắn sau báo giá

Pilot chạy api-short-clarify-20261129. VoiceBookingGraph giữ ID báo giá đang hỏi chọn xe, rút ngắn lượt chưa rõ và đọc lại giá khi khách yêu cầu. Với danh sách địa chỉ, tuyến và đề nghị đặt chuyến, việc rút ngắn dựa trên lượt phát đã xác nhận và thông tin hiện hành. Hai suite graph/host đạt 156 test, 124 subtest; hai luồng WebSocket/PostgreSQL QA qua bước hỏi ngắn rồi tiếp tục chọn xe. SSM kiểm tra API healthy và HTTPS ready/login. Chưa gọi bằng mic thật trên pilot.

## Lời thoại khi đề xuất địa điểm thay thế

Trong working tree, agent xưng “em” và gọi khách là “bác” từ lúc chào đến lúc đọc mã chuyến. `src/agents/voice_address_recovery.py` ghép hai câu từ địa điểm khách yêu cầu và nhãn địa chỉ thay thế đã xác minh. Khi khách nói “Đọc lại”, `voice_booking_graph.py` giữ cả đề xuất và đầu tuyến đi kèm. “Có ạ” chỉ chọn địa điểm cho tuyến nháp sau khi phát xong đề xuất còn hiệu lực. Khi chưa nghe rõ ý khách, agent nhắc ngắn cách chọn.

Kiểm tra local đạt 455 test Python, 140 subtest và 4 test transport demo. Chín ca tích hợp PostgreSQL hoặc Chromium được bỏ qua trong lần chạy này. Đã kiểm caption mẫu từ transport. Mốc tiếp theo là nghe bằng mic và loa thật trên bản QA. Pilot vẫn đang dùng bản đã phát hành trước đó.

## Bản đồ toàn quốc và đánh giá hội thoại

Nhánh `feat/voice-vietnam-eval` mở phạm vi tra cứu và định tuyến VietMap. Chợ Bến Thành và Dinh Độc Lập đều resolve về phường Bến Thành, TP.HCM. Route ô tô trả 1.436 m. Dữ liệu xe demo có vùng phục vụ riêng. Xem [runbook và tọa độ đối chứng](vietmap/RUNBOOK.md).

Một lượt thoại qua graph với DeepSeek và VietMap thật đã đọc lại Bưu điện Trung tâm Sài Gòn (phường Sài Gòn) làm điểm đón và Bảo tàng Chứng tích Chiến tranh (phường Xuân Hòa) làm điểm đến. Graph hỏi xác nhận hai đầu tuyến. Thử bằng transcript, phần lưu cuộc gọi trong bộ nhớ, 0 chuyến được tạo.

Graph giữ danh sách đang chờ khi lời khách chưa rõ, cho phép hỏi lại số hoặc tên và yêu cầu một mốc khi hai nhãn chỉ khác tọa độ. Khi thiếu cổng được yêu cầu, agent nêu rõ chi tiết thiếu trước khi đề xuất địa điểm thay thế. Việc chọn địa điểm, xác nhận hai đầu tuyến và đồng ý đặt chuyến được kiểm riêng. [Bộ hội thoại tổng hợp và cách chạy](../../eval/datasets/vn-transcript-v1/README.md).

Bộ đánh giá judge có 26 danh sách ứng viên đóng băng. DeepSeek trả đúng hành động và ID ở 21 ca, đề xuất sai ở hai ca và trả một phản hồi sai định dạng. Lượt chạy này có p50 590 ms, p95 1.084 ms trên 25 phản hồi hợp lệ. Phép đo nằm trước bước xác minh Place. Chạy Jev trên cùng bộ cần `TYPESAFE_API_KEY` của QA. [Hướng dẫn và cách tính mẫu số](../../eval/address_ab/README.md).

Trên bộ transcript gắn nhãn, graph đạt 240/240 ca và 785/785 lượt với ngữ nghĩa đầu vào được cấp sẵn, bản đồ, đội xe và báo giá giả lập. Trong đó 685 lượt kiểm nội dung câu hỏi gửi tới TTS. Bộ này dùng 24 tình huống nghiệp vụ, có 10 biến thể mỗi tình huống. Phần xác nhận đặt xe ghi vào fixture trong bộ nhớ.

Chạy một ca mỗi họ với DeepSeek NLU thật và cùng bộ công cụ giả lập đạt 20/24 ca và 70/79 lượt. `shortlist-misheard-01` giữ danh sách qua hai lần “xóm một” rồi tiến tiếp khi khách chọn. Bốn ca thiếu hành vi mong đợi là `gate-accept-02`, `branch-pins-07`, `list-name-10` và `vehicle-change-03`. Chúng liên quan đến yêu cầu đọc lại địa điểm thay thế, chọn theo thứ tự hoặc theo tên và đổi loại xe. Cả bốn đều ghi 0 chuyến. Lượt đo dùng 78 request với 341.130 token đầu vào và 13.744 token đầu ra, tương đương khoảng 0,119 USD theo mức giá DeepSeek Flash giờ cao điểm chưa cache. Corpus có SHA-256 `4698c96bed5f625b7d41ee3bafcde9c714e7d557dfcd0b2a124b64b088626b2c`. [Bảng giá DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/)

Sau khi sửa, chạy lại đúng bốn ca lỗi với DeepSeek thật đạt **4/4 ca, 15/15 lượt**. Lệnh chọn theo tên hoặc số chỉ khớp với lựa chọn đã được phát trong cuộc gọi hiện hành. Đổi loại xe dẫn tới một đề nghị mới cần được xác nhận. Toàn bộ 240 ca dùng ngữ nghĩa cấp sẵn cũng đạt trên bản sửa này. Hai lần chạy live có phạm vi khác nhau.

## Road geometry for booked trips - 05/12/2026

- Added authenticated `GET /api/v1/bookings/{booking_id}/map-route`: `data.map_route` uses existing MapRoute, GeoJSON, selected stored option category (CAR/DRIVE or MOTORBIKE/TWO_WHEELER), pickup/dropoff and existing provider configuration. Owner access works after call end; operator access retains current booking-read assignment rules and is rechecked after provider I/O. Unknown category/missing geometry returns 503.
- The read computes fresh geometry regardless of consumed/expired quote or lost process projection. Five-minute ephemeral geometry and `Cache-Control: no-store`; no writes, repricing, new quote, persistent geometry or provider-to-straight-line fallback. Old bookings need no migration because joined quote/option already store endpoints/category. Existing mock routing has no geometry and returns 503.
- Files: `src/gsm/bookings.py`, `src/gsm/api.py`, REST contract/OpenAPI, `tests/test_api/test_gsm_vietmap_postgres.py`. FE integration and local Docker/live QA are handled separately by the parent task.
- Verification: disposable PostgreSQL 16, synthetic VietMap HTTP, full `test_gsm_vietmap_postgres.py`: **13 passed**. Covers car/bike profile-specific curves after quote expiry, process projection cleared, ended owner call, fresh calls, auth, provider outage, unchanged booking fields and no durable LineString. Ruff and diff whitespace checks passed. This is synthetic provider verification, not live VietMap QA. No commit/push/deploy.
- Next reading: `booking_map_route`, `getBookingMapRoute`, `BookingMapRouteResponse`, and FE BookedTripMap integration. Scope does not alter booking price or selected service.

## LiveKit Native · Phục hồi sau khi không tìm thấy địa chỉ

Trong luồng đặt xe có cấu trúc, `SEARCH` hợp lệ chỉ tra địa chỉ cho vai trò mà
Interpret đã xác định, kể cả khi chưa có menu. Kết quả tra được giữ dưới dạng
đề xuất. Việc chọn đề xuất vẫn cần playback ACK hợp lệ và lượt đồng ý. Khi
không xác định được địa điểm, agent tiếp tục hỏi làm rõ. Yêu cầu đổi rõ ràng
vẫn đi qua `SET/REPLACE` và giữ điểm còn lại.

`REFINE` hiện ghép truy vấn gốc với chi tiết gần nhất. Khi khách thêm tên đường
rồi thêm số nhà ở lượt khác, truy vấn sau có thể bỏ tên đường. Hai ca
`xfail` trong [kiểm thử phục hồi địa chỉ](../../tests/test_api/test_voice_address_refinement.py)
theo dõi giới hạn này. Câu nêu lại địa chỉ đầy đủ dùng luồng thay địa chỉ hiện có.
