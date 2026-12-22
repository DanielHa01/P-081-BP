# GSM-08 Release Benchmark

Để chạy 240 ca hội thoại tổng hợp qua graph, xem [bộ đánh giá luồng transcript v1](../datasets/vn-transcript-v1/README.md). Corpus có nhãn theo từng lượt và driver chấm riêng NLU fixture hoặc DeepSeek.

Trong report của `eval.release.transcript_eval`, trường lịch sử `natural_wording` chỉ kiểm từ nguyên vẹn “ghim” sau chuẩn hóa trên lượt có nhãn. Chẩn đoán `immediate_verbatim_double_v1` đếm riêng lời đáp lặp nguyên văn hai lần trong cùng lượt. Khi đọc report cũ thiếu chẩn đoán này, ghi “chưa đo”. [Định nghĩa, mẫu số và đối chứng](../datasets/vn-transcript-v1/README.md#đọc-hai-phép-kiểm-lời-đáp).

## Đọc số liệu theo mục 9 của GSM08_PRD

Ở mốc MVP, trang đầu báo cáo dùng sáu KPI dưới đây. Mỗi tỷ lệ cần kèm tử số, mẫu số, số ca thiếu quan sát và nguồn bằng chứng. Chấm riêng journey bằng transcript, journey audio tổng hợp và journey audio người thật.

| KPI MVP | Cách diễn giải |
| --- | --- |
| Booking Task Success Rate | Đếm đặt xe thành công khi kết quả có đúng phương án, xác nhận và mã chuyến. Ghi riêng tỷ lệ xử lý đúng kịch bản. Trả lời đúng khi hết xe chỉ đạt kịch bản. |
| Final Slot Accuracy | Số trường cuối đúng trên số trường có nhãn. Báo riêng điểm đón và điểm đến để lộ lỗi đảo vai hoặc mất địa chỉ sau sửa lời. |
| Tool Call Accuracy | Chấm cả loại thao tác và tham số kỳ vọng. Ghi nhận thao tác thừa hoặc thiếu, nhất là tạo chuyến sau một câu hỏi. |
| Response Latency | Đo từ cuối lời khách đến âm đầu tiên của phản hồi có ích trên client. Báo p50/p95 và số lượt có hai mốc đo. |
| Booking Completion Time | Đo từ bắt đầu yêu cầu đến kết quả nghiệp vụ, báo p50/p95. PRD định hướng dưới 90 giây cho ca chuẩn. |
| Transaction Error Rate | PRD dùng số giao dịch sai hoặc trùng trên tổng giao dịch kiểm thử. Scorer hiện có số ca sai assertion giao dịch trên các ca chấm được. Khi một ca có nhiều thao tác hoặc retry, cần đối soát DB và khóa giao dịch để báo đúng mẫu số PRD. |

Ở tầng chẩn đoán, dùng WER, intent/slot, địa chỉ đúng ngay hoặc sau hỏi lại hoặc chấp nhận sai, lỗi nhận lượt và STT latency theo POC. Với lỗi đã gặp trong pilot, đếm thêm lượt chỉ có tiếng agent mà tạo transcript khách và ca nghe nhầm rồi chọn lại thành công. Ưu tiên theo dõi lỗi cổng, số nhà và vai trò đón/đến. Ghi “chưa đo” nếu thiếu sự kiện, kèm số lượt bị thiếu. Ngưỡng WER lấy từ baseline. Mục tiêu automation ≥85% thuộc giai đoạn sản phẩm cuối đối với yêu cầu chuẩn trong phạm vi.

Mẫu VieNeu hoặc TTS khác dùng `audio_origin: tts`. Ghi trong manifest riêng của batch tên model, phiên bản và giọng; dùng câu có địa điểm công cộng hoặc dữ liệu giả lập. Báo riêng kết quả audio người thật để đánh giá giọng vùng miền, do dự, nhiễu và hội thoại chen ngang.

## Bàn giao cho người chuẩn bị dữ liệu và chạy release

1. Chuẩn bị clip theo [task dataset vùng miền](../datasets/RELEASE_BENCHMARK_TASK.md) và kịch bản theo [hướng dẫn sinh golden](../datasets/GOLDEN_AUTHORING.md). Để chạy chung, dùng thư mục manifest đã import speech, đặt các journey trong `journeys.jsonl` và sao chép fixture cùng WAV có đường dẫn tương ứng. Dùng ID riêng cho từng ca. Có thể chạy từng bộ riêng. Chạy `python -m eval.release.prepare_dataset coverage --manifest <manifest.json>` và lưu fingerprint sau khi khóa nhãn.
2. Chạy lệnh demo bên dưới để thử quy trình offline. Trong viewer, **Mở thư mục run** trỏ tới `candidate/` để xem một release và tự tìm trace. **Mở JSON** đọc được evaluation hoặc comparison. Trong so sánh thủ công, viewer cho chọn trace theo từng phía và kiểm SHA-256. Seed đi kèm HTML mở trực tiếp không cần server.
3. Chọn driver trong bảng dưới, chuẩn bị checkout release sạch và môi trường QA. Dùng cùng bản harness khi đổi checkout sản phẩm. Dữ liệu QA và evidence riêng lưu ngoài checkout. Khi chạy trên Windows, dùng Python trong venv đã cài dependency của repo.

| Driver | Ca chạy |
|---|---|
| `eval/release/qa_stt.py` | Clip WAV qua adapter STT sản phẩm, WER và latency RPC. |
| `eval/release/qa_journey.py` | Hội thoại giữ trạng thái qua các turn; xem [thiết lập driver journey](QA_JOURNEY.md) để chọn action, fixture và thiết bị được hỗ trợ. |
| `eval/release/qa_suite.py` | Cùng một report chứa cả clip và journey; gọi qua CLI release. Preflight đối chiếu build và STT profile của hai driver con. |

Direct STT có thể ghi chi phí ước tính theo giây đã làm tròn trong usage. QA cấp `GSM_RELEASE_STT_USD_PER_SECOND` và `GSM_RELEASE_STT_PRICE_REVISION` theo biểu giá áp dụng. Preflight ghim hai giá trị này trong điều kiện QA. Giá cho journey dùng price card ở runbook riêng.

**Tạo QA plan.** Ví dụ PowerShell dưới đây dành cho batch STT nhỏ. `$manifest` là manifest đã validate; `$qaRoot` là thư mục tuyệt đối riêng đã chuẩn bị cho lần chạy. Điền ngân sách thực được duyệt vào `budget.json`. Ví dụ này giữ tối đa 10 lượt, mỗi lượt tối đa 12 giây audio. Với journey hoặc suite, dùng tất cả chiều trong `preflight.json → budget_dimensions` và khóa `journey/audio`, `journey/transcript` hoặc `speech/audio` tương ứng. Chiều có giá trị 0 vẫn phải khai báo.

```json
{
  "limits": {"attempts": 10, "stt_requests": 10, "stt_seconds": 120},
  "reservations": {"speech/audio": {"attempts": 1, "stt_requests": 1, "stt_seconds": 12}}
}
```

```powershell
$driver = "eval/release/qa_stt.py"
$releaseId = "release-A"
$batch = "regional-smoke"
$evidence = Join-Path $qaRoot $releaseId
python -m eval.release validate-dataset --manifest $manifest
python -m eval.release preflight --driver $driver --environment $env:GSM_RELEASE_QA_ENVIRONMENT --output "$qaRoot/preflight.json"
python -m eval.release prepare-plan --manifest $manifest --preflight "$qaRoot/preflight.json" --budget "$qaRoot/budget.json" --release $releaseId --batch $batch --evidence-dir $evidence --output "$qaRoot/plan.json"
$sha = (Get-Content "$qaRoot/plan.json" -Raw | ConvertFrom-Json).release.git_sha
python -m eval.release run --release $releaseId --git-sha $sha --driver $driver --manifest $manifest --policy "$qaRoot/policy.json" --qa-plan "$qaRoot/plan.json" --batch $batch --output-dir $evidence --allow-live
python -m eval.release validate-report --input "$evidence/evaluation.json"
```

Tạo `policy.json` từ policy mẫu ở mục QA bên dưới, điền danh sách ca, mode, metric bắt buộc và ngưỡng đã duyệt. Để so A → B, đổi checkout sản phẩm và release ID, lặp lại preflight/prepare-plan/run bằng cùng manifest, policy, ngân sách, driver và điều kiện QA. Lưu evidence cho mỗi release riêng. Lệnh `compare` bên dưới sinh comparison.json; lần sau có thể lấy B làm baseline cho C khi fingerprint còn khớp.

**Đọc kết quả.** `metrics` có tử/mẫu, số mẫu, phương pháp và các ca nguồn. `diagnostics` trong report riêng có WER từng vùng và điều kiện nhiễu, intent theo mode, số turn ghép được theo trạng thái, địa chỉ sau hỏi lại, detection, latency và chi phí từng thành phần. `observation.turn_scores` trong trace ghi WER (thay/xóa/chèn), kiểm nhãn và latency theo turn; spans giữ sự kiện, nguồn thời gian và usage driver thu được. Scorer v2 tính chi phí của mọi journey attempt trong cohort, gồm retry, chia số journey hoàn thành đúng. Thiếu chi phí hoặc mẫu số bằng 0 cho kết quả null. So lại hai bản với cùng scorer khi đổi phiên bản công thức.

Harness chạy theo từng bản sản phẩm, xuất một `evaluation.json`, rồi dùng `compare` để tạo `comparison.json` cho release gate và viewer. Metric có phương pháp, đơn vị, số mẫu và ca nguồn. `null` biểu thị chưa đủ quan sát. Trace riêng được giữ theo từng attempt, có SHA-256 và được mở trên máy QA.

## Kiểm thử với fixture

Mở [viewer/index.html](viewer/index.html) để xem ngay chế độ **Seed** với 24 cặp ca và chế độ, 28 chỉ số có dữ liệu, cùng trace của các attempt hoàn tất và retry. Bấm **Xem ca** ở WER hoặc Tỷ lệ đặt xe thành công, rồi mở trace của một attempt để xem transcript và các sự kiện theo lượt. Dữ liệu seed là giả lập. Gate giữ verdict `INCONCLUSIVE`.

Bộ [comparison.json](viewer/demo/comparison.json) và trace mẫu nằm tại `viewer/demo/`. Dùng **Mở JSON** cho kết quả riêng và chọn tệp trace tương ứng khi xem một attempt. Nút **Mở Seed** quay lại bộ mẫu. Viewer chạy trực tiếp từ tệp HTML và đọc bằng chứng trên máy.

Để kiểm lại pipeline sinh report, chạy từ thư mục `P-081` với Python 3.11 trở lên và dependency của repo.

```powershell
$demoDir = Join-Path ([IO.Path]::GetTempPath()) "gsm08-release-demo-$(Get-Date -Format yyyyMMdd-HHmmss)"
python -m eval.release demo --profile seed --output-dir $demoDir
python -m eval.release validate-dataset --manifest (Join-Path $demoDir 'dataset/manifest.json')
python -m eval.release validate-report --input (Join-Path $demoDir 'candidate/evaluation.json')
```

Khi cập nhật fixture, dùng `demo --profile seed --output-dir <thư-mục-tạm-mới> --viewer-assets eval/release/viewer/demo` để sinh lại JSON, trace và bundle mở tự động. Dùng profile `smoke` để chạy bộ kiểm thử nhỏ. Các trace mẫu dùng LF để giữ SHA-256 nhất quán khi checkout trên Windows.

## Chuẩn bị một lần chạy QA

1. Nhận [golden dataset đã duyệt](../datasets/RELEASE_BENCHMARK_TASK.md). Chạy `validate-dataset --manifest <file>`, kèm `--audio-root <folder>` nếu QA cấp WAV trong thư mục riêng có cùng đường dẫn tương đối. Fingerprint bao phủ manifest, JSONL, WAV và fixture đã tham chiếu.
2. Từ [policy nháp](policy.v1.json), lập policy có `required_cases` theo cặp `case_id` và `mode`. Owner duyệt các metric bắt buộc, ngưỡng đã thống nhất và trường profile provider được phép đổi. Case bắt buộc của hai bản dùng cùng policy.
3. Tạo QA plan cho từng release. Ghim `release.id`, `release.git_sha`, `release.builds.backend` và `frontend` nếu có browser. Mỗi build có `git_sha` và `digest` SHA-256. Dùng `python -m eval.release fingerprint --driver <driver.py>` để điền `harness`. Ghi `release.provider_profile`, `environment` và `qa_conditions` để đối chiếu hai lần chạy. QA plan cũng ghim `batch`, thư mục tuyệt đối `evidence_dir` trên ổ cục bộ có quyền QA, `limits` và `partitions`.
4. Mỗi `partitions.<id>` là danh sách có `case_id`, `mode`, `reserve` và tùy chọn `max_attempts` hoặc `browser`. Mỗi reservation có `attempts` bằng `1` và tất cả chiều hạn mức được driver khai báo. Một workspace QA và một ledger dành cho cả batch. Các lô và retry cùng dùng giới hạn tổng. Việc giữ chỗ theo trần là bảo thủ để lần gián đoạn vẫn được tính ngân sách.

```powershell
python -m eval.release run --release <release-id> --git-sha <product-sha> `
  --manifest <manifest.json> --policy <policy.json> --qa-plan <qa-plan.json> `
  --driver <driver.py> --batch <approved-batch> --output-dir <private-qa-dir> `
  --partition <partition-id> --allow-live

python -m eval.release report --evidence-dir <private-qa-dir> --output <output/evaluation.json>
python -m eval.release compare --baseline <baseline/evaluation.json> `
  --candidate <candidate/evaluation.json> --policy <policy.json> --output <comparison.json>
```

`run` tạo report sau mỗi lô, kể cả khi còn ca chưa chạy. `report` dựng lại report từ log và trace đã lưu. `compare` trả mã `0` cho `PASS`, `1` cho `FAIL` và `2` cho `INCONCLUSIVE` hoặc lỗi đầu vào. Một lần `INCONCLUSIVE` hợp lệ vẫn tạo artifact so sánh. Thiếu hoặc khác build, dataset, scorer, điều kiện QA, policy, tập ca hoặc profile ngoài chính sách làm kết quả không đủ điều kiện đối chiếu.

## Hợp đồng driver QA

Harness gọi file Python do QA chọn, một JSON trên stdin và một JSON trên stdout. Driver `preflight` cung cấp định danh `runtime`, `provider_profile`, `environment`, `qa_conditions`, dấu hiệu `qa_isolated` và `quota_enforced`, `budget_dimensions` và capability theo `modes`. Mỗi mode khai báo `actions`, `fixtures`, `faults` theo `STAGE:EFFECT`, `measurements` và `browser` khi có. Harness ghi rõ case/mode thiếu capability trước khi thực thi.

Với `attempt`, harness gửi case, fixture, audio đã kiểm hash, `run_id`, `attempt_id`, mode và trần `reservation`. Driver dựng trạng thái cô lập từ fixture ở đầu attempt, giữ trạng thái qua các lượt và kiểm hạn mức trước khi gọi provider. Driver trả định danh runtime, profile, `usage`, `observation`, `spans` và trạng thái `execution_status` hoặc `failure_kind` khi có lỗi. `usage` có mọi chiều đã giữ chỗ, kể cả chiều dùng 0. `spans` theo thứ tự quan sát, có `span_id`, `turn_id`, stage, trạng thái, thời gian và dữ liệu phù hợp. Lượt không quan sát được cần nêu lý do hoặc trạng thái bỏ qua.

Các assertion trong `observation.turns[].observed` và `observation.outcome` dùng cùng tên trường trong dataset. Với journey giao dịch, trả `transaction_verified` và `booking_before_consent` dựa trên bằng chứng consent và DB của cùng attempt. `tool_calls` dùng tên chuẩn và ID fixture, kèm `tool_trace_complete` khi quan sát đủ nhóm thao tác. Ghi `speech_end_ms`, `transcript_final_ms`, `useful_playback_ms` cùng đồng hồ nếu quan sát được ở đúng phạm vi. RPC và lượt playback mô phỏng có metric riêng.

[qa_stt.py](qa_stt.py) là driver direct STT sử dụng adapter Google từ checkout sản phẩm sạch. Nó hỗ trợ WER và độ trễ RPC, cần `GSM_RELEASE_PRODUCT_CHECKOUT`, `GSM_RELEASE_QA_ENVIRONMENT` và `GSM_RELEASE_GOOGLE_QA_PROJECT` cùng cấu hình Google QA theo repo. Định danh `backend.digest` được tính từ Git tree của `src` và `requirements.txt`. Đo turn detection, phát audio trên browser và luồng nghiệp vụ đầy đủ cần driver QA có các capability tương ứng. Demo và kiểm thử tích hợp dùng driver fixture, còn nghiệm thu thật thực hiện sau khi có dataset và lịch QA đã duyệt.

## Lưu bằng chứng

- Giữ `run.json`, `ledger.json`, `preflight.json` và `traces/` trong thư mục riêng của QA. Nếu dừng giữa chừng, trace lúc giữ chỗ vẫn ghi nhận attempt và quota đã giữ. Kiểm tiến trình đã dừng trước khi xử lý lock còn lại.
- Dùng `report --shareable` để xuất báo cáo dùng cho lịch sử release. Kiểm lại nội dung trước khi lưu [kết quả đã duyệt](../results/releases/README.md). Lưu WAV, transcript thô, QA plan và trace đầy đủ trong vùng có quyền phù hợp.
