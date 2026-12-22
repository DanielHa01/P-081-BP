# Kế hoạch triển khai và bàn giao eval giọng nói GSM-08

**Mục tiêu** — Người nhận có thể chuẩn bị hai dataset theo mẫu, kiểm tra đầu vào, chạy benchmark trên QA và mở kết quả trong HTML mà không phải viết driver, tự gán ý nghĩa cho metric hay nhờ tác giả ghép JSON.

**Thiết kế** — Mở rộng Python CLI `eval.release`, JSON Schema và viewer HTML/JS hiện có. Một clip là một attempt STT. Một hội thoại là một attempt có trạng thái xuyên suốt. Một batch có thể chạy riêng từng loại dữ liệu. Dùng Superpowers Executing Plans khi triển khai.

**Tài liệu gốc** — [PRD mục 8–10](../../product/GSM08_PRD.html), [spec release benchmark](../specs/2026-11-26-gsm08-release-benchmark-spec.md), [hợp đồng dataset](../../../eval/datasets/RELEASE_BENCHMARK_TASK.md), [CLI và quy trình QA](../../../eval/release/README.md).

## 0. Một benchmark dùng lại qua các phiên bản sản phẩm

- [ ] Gói benchmark có phiên bản độc lập với sản phẩm. Người chạy chọn checkout hoặc bản triển khai QA trong cấu hình từng release. Preflight xác minh release ID, Git SHA, build digest và provider/model thực tế. Lưu mỗi run trong thư mục riêng để một release có thể làm candidate hôm nay và baseline cho lần sau.
- [ ] Dùng giao thức driver preflight/attempt hiện có. Trong cùng bản harness, driver chọn adapter theo phiên bản giao thức và capability mà sản phẩm thực sự hỗ trợ. Adapter chuyển sự kiện của từng release về cùng schema quan sát, giữ nghĩa và đơn vị. Với trường mới như playback chỉ có ở bản sau, report của bản cũ ghi thiếu capability. Bổ sung adapter trước khi chạy cả hai release nếu giao thức thay đổi; ghim cùng digest harness/driver cho cặp chạy.
- [ ] Đối chiếu bằng CLI compare hiện có. Ghim cùng fingerprint dataset/fixture/audio, scorer, policy, harness, cohort và điều kiện QA. Cho phép khác build sản phẩm và những thay đổi provider đã khai báo trong policy. Khi cập nhật dataset hoặc phương pháp chấm, tạo mốc benchmark mới và chạy lại baseline cùng candidate. Giữ artifact lịch sử.
- [ ] Viewer mở comparison.json, hiển thị hai release/build, metric gốc và chênh lệch theo đơn vị (điểm phần trăm cho tỷ lệ, ms cho latency), số mẫu đủ điều kiện/thực đo ở mỗi bên. Từ vùng/intent có hồi quy, mở case và trace tương ứng của cả hai release. Metric thiếu ở một bên hiển thị lý do, bỏ delta; giữ verdict INCONCLUSIVE khi thiếu bằng chứng bắt buộc hoặc cặp chạy không tương thích.
- [ ] Nghiệm thu bàn giao bằng hai product build định danh riêng trên cùng bộ mẫu: chạy A, chạy B, xuất hai evaluation.json và một comparison.json, kiểm delta bằng tay và mở đúng trace. Test thêm release thiếu capability, fingerprint khác và thay đổi provider ngoài policy. Ghi lệnh chạy lại với release C dùng B làm baseline vào runbook.

## 1. Chốt hợp đồng bàn giao bằng bộ mẫu nhỏ

- [ ] Trong `eval/datasets/RELEASE_BENCHMARK_TASK.md`, quy định đầu ra của người chuẩn bị dữ liệu: manifest, JSONL speech/journey, fixture xe/giá/địa chỉ giả lập, WAV hoặc audio root riêng, revision và fingerprint. Cung cấp mẫu hợp lệ, mẫu lỗi cùng thông báo mong đợi.
- [ ] Mở rộng `eval/release/dataset.schema.json` và `dataset.py`. Với nguồn Hugging Face như ViMD, cung cấp lệnh import với mapping cột, revision, split, ID nguồn, transcript, vùng, điều kiện ghi âm và nguồn audio. Ghi điều kiện sử dụng và cách cấp audio cho QA. Bảo toàn nhãn nguồn, thống kê giá trị unknown, phát hiện trùng ID/audio và thiếu WAV hoặc transcript chuẩn.
- [ ] Với golden dataset, bàn giao mẫu prompt sinh ca và gán nhãn, danh mục intent/slot khớp sản phẩm, mục tiêu khách, trạng thái đầu, nhánh trả lời khi hỏi lại, giới hạn lượt và kết quả cuối. Ghim model/prompt/seed nếu có, phiên bản nhãn, trạng thái auto_labeled/human_reviewed. Đóng băng đáp án trước run. Driver chỉ gửi lời khách và dữ liệu sản phẩm được phép thấy vào agent. Gắn nguồn audio thật/TTS riêng.
- [ ] Dương và owner Voice đối chiếu checklist tình huống PRD: thành công, mơ hồ, thiếu hoặc đổi địa chỉ, chọn xe, từ chối, báo giá hết hạn, hết xe/API lỗi, timeout sau ghi và gửi lặp. Liệt kê coverage theo vùng, người nói nếu có, nhiễu, địa chỉ khó, tự sửa; ghi rõ ô thiếu. Dữ liệu đầy đủ do người nhận chuẩn bị sau bàn giao.
- [ ] Trong `tests/test_release_benchmark.py`, kiểm bộ mẫu nhỏ qua validate-dataset, fingerprint thay đổi khi nhãn/audio đổi, dữ liệu cũ vẫn đọc được, lỗi chỉ đúng record cần sửa.

## 2. Cung cấp driver chạy được trên QA

- [ ] Tái dùng `qa_stt.py` cho direct STT; kiểm preflight, thời lượng, provider/model, transcript cuối, latency RPC, lỗi provider và usage. Đầu ra transcript rỗng khi nhận dạng thành công được chấm là xóa toàn bộ từ chuẩn.
- [ ] Bổ sung driver journey trong `eval/release/` theo giao thức preflight/attempt của `runner.py`. Transcript chạy qua host/graph sản phẩm; audio E2E chạy qua voice session và client QA có playback. Dùng một phiên qua các turn, chọn lời tiếp theo từ nhánh golden theo hành vi quan sát được. Ghi nguyên nhân khi vượt giới hạn lượt.
- [ ] Cấp fixture cô lập theo attempt, đối soát DB sau consent và cả sau timeout/retry: đúng phương án, đúng một booking có mã; từ chối hoặc hết xe tạo 0 booking. Kiểm bàn giao qua sự kiện nhân viên nhận ca. Kiểm service rate, ETA, ràng buộc và thời gian phân xe trên cùng fixture với baseline. Có workload xác định số request, mức đồng thời và chuỗi tuần tự cho reliability.
- [ ] Ghi mỗi span với turn, stage, start/end, nguồn đồng hồ, trạng thái/retry, usage và model. Thu mốc cuối lời nói và playback có thể đối chiếu trên cùng trục thời gian. Sự kiện thiếu, lỗi từng phần và chi phí chỉ biết ở cấp phiên phải giữ đúng phạm vi. Nếu cần instrument host/backend hay client, thống nhất với owner trước khi sửa file dùng chung.
- [ ] Test deterministic qua runner với nhánh hỏi lại, provider lỗi, retry sau khi ghi DB và hết quota. QA preflight phải chỉ ra capability thiếu và trần ngân sách trước batch.

## 3. Hoàn thiện report và trace theo PRD

- [ ] Mở rộng `scoring.py`, `report.py`, `evidence.py`, schemas trace/report và `compare.py`. Version hóa method và artifact. Mỗi metric có đơn vị, tử/mẫu hoặc phân vị, eligible/scored, nguồn case/attempt/turn và trạng thái thiếu evidence hoặc không áp dụng. So release theo dataset, scorer và điều kiện tương thích.
- [ ] POC: WER bằng tổng thay+xóa+chèn chia tổng từ chuẩn, theo vùng và điều kiện âm thanh; intent, slot, địa chỉ đúng lần đầu/đúng sau hỏi lại/sai vẫn chấp nhận; turn bỏ sót/cắt/nhận nhầm tiếng ồn; STT latency cuối lời đến transcript cuối. Ghi quy tắc chuẩn hóa tiếng Việt có phiên bản.
- [ ] MVP: booking success, final slot, tool và tham số, response latency đến playback hữu ích, completion time, transaction error. Báo p50/p95 và mẫu nguồn. Ca hết xe trả lời đúng có thể pass kịch bản; tử số booking success yêu cầu giao dịch xác nhận đúng.
- [ ] Cuối kỳ và vận hành: automation, human handoff, handoff success, voice quality qua các thành phần, latency từng bước và đầu cuối, cost per successful request, reliability, service rate, ETA đón, constraint violations, computation time. Giữ mục tiêu PRD theo đúng cohort; ngưỡng WER lấy từ baseline sau POC.
- [ ] Cost gồm STT/LLM/TTS/tool/hạ tầng của mọi attempt thuộc cohort kể cả thất bại và retry, chia số yêu cầu hoàn thành đúng duy nhất. Ghi currency, price revision, measured/estimated, coverage; thiếu giá thành phần hoặc mẫu số 0 thì tổng là null có lý do. Phân biệt với công thức cũ khi compare.
- [ ] Trace riêng giữ transcript/ref, lỗi từ, expected/observed intent-slot-tool, reply, state trước/sau, spans, cost và outcome có bằng chứng. So hai mode theo case/nhánh/trạng thái trước lượt, đánh dấu điểm rẽ đầu tiên. Report shareable loại dữ liệu riêng và dùng ID giả. Mở lại từ evidence phải tái tạo được số liệu.
- [ ] Trong `tests/test_release_scoring.py`, dùng ví dụ tính tay cho corpus WER có độ dài clip khác nhau, mẫu thiếu vs transcript rỗng, nhánh rẽ, cost có retry, thiếu playback và booking sai sau consent. Đối chiếu đủ từng mục PRD trong report kể cả khi chưa đo được.

## 4. Mở kết quả và truy ngược từ HTML

- [ ] Sửa `eval/release/viewer/{index.html,app.js,styles.css}` để mở evaluation.json của một run, comparison.json của hai release và thư mục kết quả kèm traces. Giữ luồng chọn trace bằng tay. Kiểm SHA-256 trước khi hiển thị.
- [ ] Bảng vùng cho drill-down xuống clip và diff từng từ; bảng intent cho drill-down xuống lượt sai đầu tiên và lượt đối chứng. Hiển thị timeline, usage, nguồn giá, coverage và kết quả cả ca. Metric cấp phiên dẫn tới outcome và lượt liên quan. Phân biệt demo, QA, dữ liệu không áp dụng và dữ liệu thiếu.
- [ ] Chạy `node --test eval/release/viewer/app.test.mjs`; mở HTML trên browser với seed, report đơn, comparison cũ, thư mục QA giả lập, trace thiếu hoặc sai hash. Kiểm bằng mắt đường đi từ WER xuống clip và từ booking success xuống giao dịch.

## 5. Diễn tập như người nhận bàn giao

- [ ] Đóng gói fixture nhỏ tái tạo được trong `eval/release/seed.py` và `demo.py`, manifest và QA plan mẫu, driver có sẵn, ví dụ report/trace không có dữ liệu riêng. Bộ nhỏ có đủ clip vùng miền, ca thành công, ca phục hồi và ca kết thúc không booking để minh họa.
- [ ] Cập nhật `eval/release/README.md` và task dataset thành runbook có lệnh PowerShell chạy được từ checkout sạch: cài dependency, chuẩn bị audio/manifest, validate, smoke offline, preflight, run batch theo mode, dựng lại report, validate-report, mở viewer, export shareable và compare khi có baseline. Ghi cách xử lý thiếu credential, quota, lỗi từng ca, retry và vị trí artifact.
- [ ] Chạy `python -m pytest tests/test_release_benchmark.py tests/test_release_scoring.py` và suite viewer. Một người ngoài nhóm implement dùng đúng gói bàn giao để tạo một dataset mẫu mới, chạy từ đầu và lần từ metric về evidence. Ghi lệnh, artifact, lỗi và sửa các bước buộc người nhận phải đoán.
- [ ] Owner Voice tổ chức smoke live trong QA cô lập và budget đã duyệt, tối thiểu một clip và một cặp journey transcript/audio qua cùng fixture. Đối soát DB, mốc playback và nguồn usage. Ghi rõ phần đã chạy fixture, phần live đã xác nhận và metric còn thiếu evidence. Review độc lập trước nghiệm thu, cập nhật PROJECT_CONTEXT và Voice/BE handoff sau triển khai.

**Điểm bàn giao** — Người triển khai chịu trách nhiệm về công cụ, bộ mẫu, driver và runbook đã diễn tập. Người nhận chọn nguồn dữ liệu được phép sử dụng, hoàn thiện manifest/nhãn/fixture, chạy validate và batch QA theo hướng dẫn, trả về fingerprint, evaluation.json, bảng coverage và vị trí trace riêng. Kết quả trên dataset đầy đủ thuộc đợt chạy của người nhận. Không suy số liệu release từ seed.
