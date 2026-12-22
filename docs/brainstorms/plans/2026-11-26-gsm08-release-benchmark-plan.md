# GSM-08 Release Eval Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal**

Chạy cùng một bộ benchmark qua các release GSM-08 và dùng kết quả có trace để quyết định bản ứng viên đủ điều kiện phát hành hay cần kiểm lại.

**Architecture**

Dataset được ghim phiên bản trong Git, harness chạy từng bản sản phẩm và chấm kết quả theo cùng một bộ quy tắc. Lệnh so sánh đọc hai báo cáo đã validate để tạo artifact mà viewer local có thể mở trực tiếp. Trace đầy đủ được lưu theo quyền truy cập QA, với tham chiếu và SHA-256 trong báo cáo.

**Tech Stack**

Python 3.11, pytest, JSON Schema Draft 2020-12, runner FastAPI/WebSocket/PostgreSQL hiện có, HTML/CSS/JavaScript local. Dùng browser QA của repo khi kiểm mốc phát audio và hành trình có thao tác client.

**Spec**

[Spec triển khai GSM-08 Release Eval Harness](../specs/2026-11-26-gsm08-release-benchmark-spec.md) · [Phạm vi và quy tắc runner hiện có](../../../eval/voice/README.md)

## Global Constraints

- Đơn vị báo cáo là một release hoặc release candidate đã ghim tag/commit, cấu hình và dataset. Các batch phát triển là bằng chứng lịch sử của từng lần thử.
- Mỗi release đã chọn làm mốc có một `evaluation.json`. Chỉ giữ trong Git dataset đã duyệt, policy, báo cáo đã lọc và chỉ mục các mốc. Trace riêng, transcript thô và retry nằm trong kho QA.
- Giữ `description` ở cấp báo cáo, dataset, metric và case. Metric có đơn vị, phương pháp, giá trị hoặc lý do thiếu, số mẫu, độ phủ và tham chiếu bằng chứng. Giá trị chưa đo dùng `null`.
- Một báo cáo phải truy tới mọi lần thử của case, kể cả lỗi và retry. Trace có correlation theo `run_id`, `case_id`, `attempt_id`, `turn_id`, `span_id` và giữ nguyên thứ tự sự kiện.
- So sánh trực tiếp khi hai bản dùng cùng hash dataset, phiên bản bộ chấm, điều kiện QA và tập ca được chọn. Ghi rõ khác biệt provider/profile được chủ ý đưa vào phép đối chiếu.
- Giữ ranh giới QA DB riêng, giới hạn provider và quyền đọc artifact hiện có. Báo cáo ghi rõ mock, mô phỏng hoặc live ở từng adapter. Mốc wire và ACK mô phỏng được báo riêng với trải nghiệm audio thực tế.
- Ghép bằng chứng từng attempt với backend build thực tế và frontend build khi có browser. Ghim định danh harness độc lập. Một release chạy nhiều lô vẫn dùng chung kế hoạch case/mode và ngân sách đã duyệt.
- UI chỉ đọc artifact local, mở trace theo quyền của người dùng và dùng kết luận đã được CLI tính. Thực hiện viewer ngoài `frontend/` của sản phẩm.

## Review Focus

| Rủi ro | Kiểm chứng bắt buộc |
|---|---|
| Dataset cùng tên đã đổi WAV hoặc fixture giữa hai lần chạy | Task 1 từ chối hash sai. Task 4 trả `INCONCLUSIVE` nếu hash dataset khác. |
| Adapter bỏ qua thao tác hoặc gặp build sai | Task 2 kiểm khả năng và định danh trước khi chạy. Task 4 không cho bằng chứng đó đủ điều kiện release. |
| Chấm tool đúng dù dùng sai tham số hoặc trace thiếu | Task 1 buộc nhãn per-turn cho ca đo. Task 3 kiểm tham số, thao tác thừa và trạng thái thiếu quan sát. |
| Retry hoặc chia lô làm tăng trần đã duyệt | Task 2 giữ chỗ trên ledger dùng chung. Task 6 duyệt trước lịch lô và hạn mức tổng cho từng release. |
| 429 hoặc timeout che mất regression vì mẫu số chỉ tính ca đã chấm | Task 3 vẫn giữ ca chưa chấm. Task 4 chặn kết luận `PASS` khi thiếu ca bắt buộc. |
| Khách retry sau khi response bị mất và tạo hai chuyến | Task 2 giữ trace cả hai lần thử và kết quả DB. Task 4 đánh `FAIL` khi phát hiện booking trùng, kể cả batch còn thiếu ca. |
| Nhầm thời lượng RPC với mốc khách đã nghe phản hồi | Task 3 dùng test độc lập cho mốc RPC, wire và client. `response_latency_ms` để `null` khi thiếu mốc phát hữu ích. |
| Người xem bấm metric nhưng trace trỏ nhầm ca hoặc mất quyền truy cập | Task 2 kiểm tham chiếu và hash trace. Task 5 hiển thị trạng thái không mở được artifact và giữ thông tin case. |

## Thứ tự triển khai harness

Lộ trình kỹ thuật là **1 → 2 → 3 → 4 → 6**. Viewer ở Task 5 bắt đầu sau khi schema được khóa ở Task 1 và dùng output thật từ Task 4. Task 1–5 dùng fixture kiểm thử. Task 6 nhận golden dataset đã được nghiệm thu như đầu vào bên ngoài harness.

CLI, scorer, gate và viewer đã được kiểm xuyên suốt với fixture. Test hợp đồng dataset, runner và comparison hiện nằm chung trong `tests/test_release_benchmark.py`. Driver direct STT có sẵn để đo WER và RPC khi QA cung cấp cấu hình. Journey live cần driver có khả năng dựng fixture và thao tác được khai báo trong phạm vi chạy. Xem [lệnh demo, driver và lưu bằng chứng](../../../eval/release/README.md).

## Task 1 — Triển khai schema đầu vào, schema đầu ra và validator

**File**

- Tạo `eval/release/dataset.schema.json`, `eval/release/report.schema.json`, `eval/release/trace.schema.json` và `eval/release/comparison.schema.json`.
- Tạo loader `eval/release/dataset.py` và điểm gọi `eval/release/__main__.py`.
- Tạo fixture nhỏ qua `eval/release/demo.py` và kiểm contract trong `tests/test_release_benchmark.py`.

**Interface**

`load_dataset(manifest_path)` trả tập speech, journeys và fingerprint. `validate-dataset --manifest <path>` kiểm manifest, JSONL, hash, audio/fixture refs, ID duy nhất và nhãn theo phạm vi mục tiêu. Fingerprint dataset bao phủ manifest, nội dung nhãn, hash audio và fixture theo thứ tự quy định.

Report schema `1.0`, `artifact_type: gsm08_release_evaluation`, có `description`, `run`, `release`, `dataset`, `environment`, `harness`, `scorer_version`, `policy`, `sample`, `metrics`, `cases`, `traces` và `verdict`. `release` lưu ID, Git SHA, build dự kiến theo thành phần và profile provider đã lọc. Mỗi attempt lưu định danh runtime đã đối chiếu. `harness` lưu định danh mã/build của bộ chạy và `policy` lưu phiên bản cùng SHA-256. Trace và comparison có artifact type riêng. Các record metric và case tham chiếu các ID được kiểm ở tầng ứng dụng.

- [ ] Viết test `test_valid_dataset_has_stable_fingerprint` và `test_invalid_dataset_rejects_changed_wav_and_duplicate_case_id`. Fixture đổi byte WAV hoặc lặp ID phải bị từ chối.
- [ ] Viết test `test_report_requires_descriptions_counts_and_trace_references`. Xóa `description` của một metric hoặc để một case dẫn tới trace ID không tồn tại phải thất bại.
- [ ] Kiểm ví dụ bàn giao dataset và từ chối ca khai báo `tool_call_accuracy` mà thiếu toàn bộ nhãn `expected_tool_calls` theo lượt. Chấp nhận danh sách rỗng khi kỳ vọng không gọi tool trong phạm vi đo.
- [ ] Chạy `python -m pytest -q tests/test_release_benchmark.py` để kiểm contract.
- [ ] Viết schema, loader và validator. Chốt một fixture gồm hai release nhỏ với cùng dataset và một số ca khác verdict để UI dùng.
- [ ] Chạy lại test. Dùng manifest do `python -m eval.release demo` sinh để kiểm `validate-dataset` và lỗi tham chiếu đầu vào.

## Task 2 — Thực thi release và lưu trace

**File**

- Tạo `eval/release/runner.py`, `eval/release/evidence.py` và kiểm runner trong `tests/test_release_benchmark.py`.
- Dùng adapter release riêng để nạp fixture và điều phối thao tác. Tái sử dụng điểm gọi QA và phần xuất trace phù hợp của `eval/voice/`. Giữ interface và test hồi quy của replay G01/G02.

**Interface**

`run --release <id> --git-sha <sha> --manifest <path> --policy <path> --qa-plan <path> --driver <path> --batch <id> --output-dir <path> --allow-live` dùng cấu hình QA có manifest build, kế hoạch lô và ngân sách đã ghim. Preflight kiểm input, phạm vi adapter và định danh runtime trước khi dùng quota. Mỗi attempt dựng lại fixture, giữ trạng thái giữa các lượt và lưu `execution_status`, `failure_kind`, định danh build đã quan sát, kết quả giao dịch và trace. Cùng một lần chạy release có thể chia lô qua `--partition`. Mọi lô và retry dùng chung ledger và được tổng hợp vào một report. Baseline và candidate có thể chạy ở hai checkout/môi trường riêng rồi so sánh offline.

- [ ] Viết `test_run_rejects_wrong_release_sha_before_adapter_call` và `test_attempt_trace_keeps_retry_and_db_commit_under_separate_ids` với adapter QA giả lập.
- [ ] Chạy `python -m pytest -q tests/test_release_benchmark.py` để kiểm runner.
- [ ] Khai báo khả năng theo case/mode, thao tác, trạng thái ban đầu, lỗi và mốc quan sát. Kiểm bằng fixture tối thiểu một ca WAV, một ca chỉ có tiếng nền, một journey có tác nhân hoặc thao tác client, một lần mất phản hồi sau commit và một ca xác nhận đồng thời. Mốc phát âm thanh hữu ích phải đến từ client được quan sát.
- [ ] Kiểm chung ngân sách giữa lô và retry, sai build frontend/backend và capability còn thiếu. Lưu trace theo thời gian và stage, ghi rõ phần được mô phỏng, dừng hoặc bỏ qua. Giữ transcript thực nhận và trace thô trong vùng QA theo quyền truy cập hiện có.
- [ ] Kiểm các trace ref có `attempt_id`, đường dẫn artifact hợp lệ và hash khớp. Sau một lượt timeout hoặc 429 vẫn xuất record có nguyên nhân và các span đã ghi.
- [ ] Chạy `python -m pytest -q tests/test_release_runner.py eval/voice/test_voice_replay.py`. Kiểm tích hợp bằng fixture trước khi chạy batch provider đã được cấp quyền.

## Task 3 — Tính metric theo PRD và xuất JSON nhất quán

**File**

- Tạo `eval/release/scoring.py`, `eval/release/report.py` và `tests/test_release_scoring.py`.
- Tái sử dụng quy tắc chuẩn hóa và số đếm WER từ exporter voice khi chúng khớp metric contract. Giữ script chấm dùng chung cho mọi phiên bản sản phẩm.

**Interface**

`score_run(dataset, attempts)` trả `metrics`, `sample` và kết quả theo case. `report --evidence-dir <path> --output <path>` dựng một report từ bằng chứng đã lưu và validate trước khi công bố. Task 4 điền verdict release từ policy đã ghim trong bằng chứng. Dựng lại hai lần từ cùng bằng chứng phải giữ nguyên metric, mẫu số, verdict và tham chiếu, kể cả khi metadata lúc xuất thay đổi.

- [ ] Viết `test_micro_wer_uses_total_words_instead_of_mean_turn_rates` với 2 lỗi trên 10 từ, `test_no_vehicle_can_pass_scenario_without_counting_as_successful_booking` và `test_response_latency_requires_useful_client_playback_marker`.
- [ ] Viết `test_report_rebuild_keeps_scoring_identical` cho metric, mẫu số và tham chiếu. Thêm `test_quality_uses_first_scorable_attempt_and_provider_counts_use_all_attempts` với ba lần thử theo thứ tự lỗi provider, ca chấm `FAIL`, ca chấm `PASS`. Điểm chất lượng lấy `FAIL` và lỗi provider vẫn có mẫu số 3.
- [ ] Chạy `python -m pytest -q tests/test_release_scoring.py` để xác nhận các phép tính cần triển khai.
- [ ] Triển khai WER và intent/slot/address theo gold per-turn. Dùng mốc hết lời và transcript cuối cho STT Latency. Tách duration RPC và wire thành metric chẩn đoán. Thêm phép đo thực trên client cho Response Latency khi xác minh được âm thanh hữu ích.
- [ ] Triển khai Booking Task Success Rate, độ đúng slot/tool, lỗi giao dịch và độ phủ. Công bố thêm Automation, Handoff, Cost và Reliability khi có bằng chứng phù hợp. Với các metric thiếu bằng chứng, luôn có `status: not_measured`, `value: null` và `reason`.
- [ ] Kiểm Tool Call Accuracy với tham số fixture được ánh xạ, tham số sai, thao tác thiếu/thừa, danh sách kỳ vọng rỗng và trace mất quan sát. Ghim danh mục thao tác và các quy tắc chuẩn hóa theo scorer version.
- [ ] Chạy lại test và validate hai báo cáo fixture theo report schema. Mở metric và truy về ít nhất một phép đếm theo lượt, một kết quả giao dịch và một trace lỗi provider.

## Task 4 — So sánh baseline/candidate và áp policy

**File**

- Tạo `eval/release/compare.py`, `eval/release/policy.v1.json` và kiểm comparison trong `tests/test_release_benchmark.py`.
- Nối subcommand qua `eval/release/__main__.py` và sinh `comparison.json` theo comparison schema ở Task 1.

**Interface**

`compare --baseline <file> --candidate <file> --policy <file> --output <file>` đối sánh theo `(case_id, mode)`, profile và phương pháp đo. Artifact đủ để viewer hiển thị giá trị hai bản, chênh lệch, số mẫu, độ phủ, ca thay đổi, verdict và lý do. Cùng dataset version nhưng khác hash hoặc scorer là `INCONCLUSIVE`. Áp policy đã ghim cho candidate và kiểm metadata policy khớp file đầu vào. Trả exit code `0` khi `PASS`, `1` khi `FAIL`, `2` khi `INCONCLUSIVE` hoặc tham số không hợp lệ. Artifact so sánh phân biệt `INCONCLUSIVE` hợp lệ với lỗi CLI.

- [ ] Viết `test_compare_flags_dataset_and_scorer_mismatch`, `test_compare_cannot_pass_with_missing_required_case`, `test_duplicate_booking_fails_even_with_unscored_cases`, `test_compare_deltas_match_paired_case_ids` và `test_compare_allows_only_declared_provider_changes`. Dựng lại report từ cùng evidence và policy hai lần để kiểm verdict ổn định.
- [ ] Chạy `python -m pytest -q tests/test_release_benchmark.py` để kiểm comparison.
- [ ] Cấu hình policy bản đầu với điều kiện bắt buộc cho giao dịch sai/trùng và consent. Owner release duyệt danh sách case/mode và metric bắt buộc cùng các trường provider được phép khác trong phép so sánh. Đánh `INCONCLUSIVE` khi thiếu mục bắt buộc hoặc khác cấu hình ngoài khai báo. Vi phạm sản phẩm xác định được trong bằng chứng hợp lệ nhận `FAIL` kể cả khi thiếu ca. Các ngưỡng định lượng như WER, latency và automation ở chế độ theo dõi cho đến khi có baseline và được owner release duyệt làm điều kiện chặn.
- [ ] Chạy lại test. Dùng hai artifact fixture để kiểm cả ba verdict. Đối chiếu bảng so sánh có mẫu số và hiển thị rõ ca chưa chạy.

## Task 5 — Viewer local theo release, metric và case

**File**

- Tạo `eval/release/viewer/index.html`, `eval/release/viewer/app.js`, `eval/release/viewer/styles.css` và `eval/release/viewer/app.test.mjs`.
- Mô tả cách mở và đọc quyền trace trong `eval/release/README.md`.

**Interface**

Mở HTML local và chọn `comparison.json`. UI hiển thị hai release, chất lượng và độ phủ. Mở một metric để xem ca liên quan, rồi xem kỳ vọng, quan sát, kết quả theo lượt và trace đã chọn. Nếu trace riêng không mở được, UI vẫn hiển thị kết quả ca và trạng thái artifact. UI đọc cùng một report schema và verdict từ CLI.

- [ ] Viết test `renders missing coverage and the computed verdict` và `keeps null metrics distinct from zero` với fixture comparison. Kiểm đầu vào sai artifact type hoặc schema version.
- [ ] Chạy `node --test eval/release/viewer/app.test.mjs` để xác nhận các yêu cầu mới.
- [ ] Dựng bảng so sánh, bộ lọc theo case/mode/kết quả và màn chi tiết theo lượt. Dùng dữ liệu đã lọc cho bản chia sẻ. Khi người dùng chọn trace riêng, chỉ đọc file local và đối chiếu hash nếu artifact cung cấp. Hiển thị transcript dưới dạng text.
- [ ] Chạy lại test Node. Kiểm trong browser local bằng một cặp report fixture và một trace fixture. Xác minh từ metric mở được đúng ca, và các trạng thái thiếu trace/metric được hiển thị.

## Task 6 — Chốt lần chạy release đầu tiên

**File**

- Tạo `eval/results/releases/README.md` và báo cáo đã duyệt tại `eval/results/releases/<release-id>/evaluation.json`.
- Cập nhật `eval/README.md` và bàn giao QA để chỉ được đường dẫn từ release tới dataset, report và trace.

- [ ] Sau khi hoàn thiện Task 1–5 bằng fixture, nhận manifest `gsm08-v1` đã duyệt để nghiệm thu. Ghim định danh build baseline/candidate, provider profile, các lô case/mode và ngân sách tổng cho mỗi release. Xác nhận QA đọc được WAV và fixture.
- [ ] Chạy `validate-dataset`, sau đó dùng `run` theo lịch đã ghim. Tổng hợp các lô thành một `evaluation.json` mỗi release và giữ trace từng attempt. Xác minh ledger chung, số lượt dùng và ca chưa chạy do hết ngân sách.
- [ ] Chạy `compare` và kiểm verdict, độ phủ, metric theo PRD và ca thay đổi. Với metric không đủ quan sát đầu cuối, giữ trạng thái tương ứng và đánh giá theo policy.
- [ ] Gắn exit code của `compare` vào bước kiểm ứng viên. Bản đầu có thể chạy trong quy trình release QA. Khi nối CI, dùng cùng lệnh và giữ artifact so sánh khi verdict là `FAIL` hoặc `INCONCLUSIVE`.
- [ ] Mở viewer với artifact thật. Kiểm đường đi từ ít nhất một metric thoại và một metric nghiệp vụ tới đúng case/trace.
- [ ] Chạy `python -m pytest -q tests/ eval/voice/test_voice_replay.py`, `node --test eval/release/viewer/app.test.mjs` và `git diff --check`. Ghi kết quả và số ca chưa chạy/skip.
- [ ] Chuẩn bị báo cáo chia sẻ cho các release được chọn, bảng so sánh và đường dẫn trace theo quyền. Sau khi có xác nhận của owner, đưa policy, chỉ mục và báo cáo chính thức vào Git theo quy trình repo.

## Tiêu chí hoàn thành

1. Dataset từ checkout sạch xác minh được hash và nạp lại được đầu vào release.
2. Baseline và candidate thực tế có cùng bộ ca cùng bộ chấm, mỗi bản có một JSON hợp lệ và một bộ trace đầy đủ.
3. Khi đổi phiên bản, gate đưa kết luận từ policy đã ghim, thể hiện bằng chứng cho cả ca lỗi sản phẩm lẫn ca chưa chấm.
4. Người review mở viewer local, thấy số mẫu và chênh lệch, bấm vào metric để kiểm được một case và trace mà không cần dựng lại provider call.
