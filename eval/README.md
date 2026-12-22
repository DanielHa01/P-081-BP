# Đánh giá GSM-08


[Phương pháp đánh giá](EVALUATION-METHODOLOGY.vi.md) · [Manifest và artifact theo từng bài đo](BENCHMARKS.vi.md) · [Chỉ mục bằng chứng Demo Day](submission/EVIDENCE-INDEX.md) · [Optimize V2](reports/optimized-v2/README.md)

Optimize V2 gồm đánh giá nghiệp vụ trên văn bản đầu vào với giao dịch mô phỏng, đo TTFA audio riêng và phép thử cấp thành phần. Mẫu số, phương pháp và loại bằng chứng được ghi trong báo cáo của từng mốc.

## Đọc kết quả theo cấu hình

Production dùng Native LiveKit, ChunkFormer và VieNeu-TTS. [Readiness và cấu hình host](../docs/project/production-runtime.md) cho biết hệ thống đang chạy gì. Tập chỉ số đầu cuối cho cấu hình này chưa đủ để công bố.

- [Benchmark nhận dạng và tổng hợp](reports/voice-evaluation/README.md) đo thành phần với bộ mẫu và model ghi trong báo cáo. Giải mã offline, thử TTS riêng và cuộc gọi đầu cuối là các phép đo khác nhau.
- [Production Baseline](reports/production-baseline/README.md) lưu cấu hình cũ để đối chiếu. [Optimized V1](reports/optimized-v1/README.md) dùng VietNote và Aoede trong QA. [Pilot](../docs/pilot/results.md) ghi trải nghiệm hai buổi thử, gồm ca cần hỗ trợ.
- [Mục tiêu sản phẩm](../docs/product/GSM08_PRD.html) là ngưỡng mong muốn. Báo cáo nghiệm thu sau này cần ghi provider, profile, bộ ca và ranh giới đo. Báo riêng p50/p95, kết quả giao dịch, chi phí và số ca có sự hỗ trợ.

| Cần tìm | Vị trí |
|---|---|
| Runner, bộ ca có đáp án và test cho các G | [Voice replay](voice/README.md) |
| Baseline đo thật Gate 3 (27/11, 10 ca) | [Kết quả Gate 3](results/gate3/README.md) |
| Chi phí và hiệu năng (bản nháp, 28/11) | [cost-performance.md](results/cost-performance.md) · `python -m eval.cost.usage_summary` |
| Red-team prompt injection, lộ dữ liệu, vượt quyền | [Red-team](redteam/README.md) · [kết quả](../redteam/README.md) |
| Xuất báo cáo từ batch replay | [Công cụ reporting](voice/reporting/export.py) |
| Tóm tắt nghiệm thu G02 | [Bàn giao backend](../docs/project/BE_HANDOFF.md#g02--hợp-đồng-ngữ-nghĩa-và-consent-booking--24112026) |
| Đo chất lượng theo version | [Chỉ số sản phẩm trong PRD](../docs/product/GSM08_PRD.html#9-kế-hoạch-đánh-giá-chất-lượng-theo-giai-đoạn) |
| Chạy benchmark release, so sánh report và xem trace | [Release benchmark harness](release/README.md) |
| Chuẩn bị bộ ca chuẩn cho benchmark | [Hướng dẫn bàn giao golden dataset](datasets/RELEASE_BENCHMARK_TASK.md) |

## Nghiệm thu và đo chất lượng sản phẩm

1. **Nghiệm thu.** Chọn phép thử phù hợp trong lúc phát triển và chạy các ca bắt buộc khi chốt từng G. Sau khi các G trong phạm vi version hoàn tất, chạy lại bộ use case thực tế trên bản tích hợp, chấm đạt/chưa đạt theo kết quả của khách và trạng thái nghiệp vụ. [Roadmap G](../docs/brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#nghiệm-thu-g-và-đánh-giá-version-sản-phẩm).
2. **Đo chất lượng theo version.** Dùng bản đã qua nghiệm thu để đo tỷ lệ hoàn thành, tự động hóa, độ trễ, hỗ trợ và chi phí theo PRD. Khi so các version, dùng cùng bộ mẫu và cách chấm hoặc ghi rõ điều kiện thay đổi. Báo số mẫu, độ phủ và điều kiện chạy. Ca dự phòng đúng có thể đạt nghiệm thu, còn tỷ lệ AI tự hoàn thành chỉ tính những tác vụ do AI hoàn thành đúng. Báo riêng mốc ghi nhận trên wire và thời điểm khách nghe phản hồi hữu ích. [Chỉ số sản phẩm trong PRD](../docs/product/GSM08_PRD.html#9-kế-hoạch-đánh-giá-chất-lượng-theo-giai-đoạn).

| Nhóm | Dữ liệu | Kết quả |
|---|---|---|
| Smoke và chẩn đoán Google + LLM v1 | [google-llm-v1](datasets/google-llm-v1/README.md) | [google-llm-v1](results/google-llm-v1/report.md) |
| POC — kiến trúc Hybrid | [poc](datasets/poc/README.md) | [poc](results/poc/report.md) |
| Agent boilerplate | [template](datasets/template/README.md) | [template](results/template/README.md) |

Ghép input/output bằng cùng tên, không thêm parent legacy trong eval. Dataset có thể chỉ là chỉ mục scenario tests hoặc audit local; README từng nhóm phải nêu rõ độ phủ và file không có trong clone. Không biến scenario tests thành gold audio đã duyệt.

[Dependencies voice](voice/README.md) · [Công cụ eval template](template/README.md) · [Spec Google + LLM v1](../docs/brainstorms/specs/2026-11-20-google-llm-v1-spec.md) · [Runbook](../docs/google-llm-v1/runbook.md) · [Lịch sử kiến trúc](../docs/history/README.md)

Nhóm `poc` giữ bản POC Hybrid cuối cùng. Thử nghiệm local/Whisper/PhoWhisper và các bản trước Hybrid chỉ giữ trong `.archive/` ignored để audit; không còn là nhóm dataset/result độc lập trong cây hiện hành. `google-llm-v1` lưu đường thoại Google/LLM trước LiveKit production.

## File đưa vào Git

- **Commit** mã runner, bộ ca có đáp án, hai schema, test và hướng dẫn. Công cụ xuất báo cáo nằm trong `eval/voice/reporting/`. Tóm tắt điểm đạt và lỗi còn mở trong kế hoạch hoặc handoff.
- **Giữ local** WAV trong `eval/voice/recordings/` hoặc kho QA được cấp quyền. Dưới `.venv/g01-qa/`, `runs/` giữ batch gốc, `exports/` giữ summary và trace đã lọc, `voice-reports/` giữ báo cáo dựng lại. Mỗi mốc nghiệm thu giữ ID batch và fingerprint để truy về bằng chứng.

## Xuất báo cáo replay

`eval.voice.reporting.export` tổng hợp các lần thử đã lưu và validate JSON theo [schema v3.0](voice/reporting/export.schema.json). Chọn một tên đầu ra mới.

```powershell
$batch = 'your-batch-id'
$reportDir = '.venv/g01-qa/voice-reports'
New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
$report = Join-Path $reportDir "$batch.evaluation.json"
.\.venv\Scripts\python.exe -B -m eval.voice.reporting.export --batch $batch --output $report
```

Để chạy một ca và xuất báo cáo bằng cùng một lệnh, đặt tham số runner sau `--replay`. Lệnh giữ exit code của runner và vẫn xuất báo cáo khi ca có kết quả lỗi đã lưu. Các điều kiện QA và tham số `--allow-live` của runner tiếp tục áp dụng.

```powershell
.\.venv\Scripts\python.exe -B -m eval.voice.reporting.export --batch $batch --output $report `
  --replay --mode transcript --case consent-scope --allow-live
```

Cặp summary và trace trong `.venv/g01-qa/exports/` cũng dùng được làm đầu vào. Lệnh tự tìm file `.trace.json` cùng tên. Ví dụ sau dùng sáu ca dự kiến của batch G02.

```powershell
$suite = @('--expect', 'booking-route-slots-edit:transcript',
           '--expect', 'booking-false-affirms:transcript',
           '--expect', 'booking-false-affirms-route-fare:transcript',
           '--expect', 'booking-false-affirms-rejection-condition:transcript',
           '--expect', 'booking-passive-handoff:transcript',
           '--expect', 'happy-path:audio')
.\.venv\Scripts\python.exe -B -m eval.voice.reporting.export `
  --summary .venv/g01-qa/exports/voice-booking-route-first-acceptance.json `
  --output (Join-Path $reportDir 'g02-route-first.evaluation.json') @suite
```

- `run.cohorts` cho biết fingerprint runtime, dataset, mode và provider của từng nhóm đo.
- `sample` lưu độ phủ toàn batch và theo nhóm, gồm ca dự kiến, đã chấm, chưa chạy, lỗi provider và xung đột WAV. Bỏ `--expect` thì số ca dự kiến để `null`. Tỷ lệ đạt lấy lần thử cuối có baseline `VALID`. Tỷ lệ lỗi provider tính trên mọi lần thử trong suite.
- `metrics.<metric_id>.by_cohort.<cohort_id>` lưu giá trị, đơn vị, số mẫu và `evidence_refs` tới lần thử hoặc lượt thoại. `not_measured` ghi các chỉ số chưa có đủ bằng chứng. Các mốc RPC và wire có tên riêng.
- `cases[].attempts[]` giữ các lần thử, kết quả thực thi, bằng chứng booking và trace đã lọc. Nguồn QA cho phép tính micro WER/CER từ số đếm gốc. Bằng chứng lịch sử có thể thiếu cấu hình provider, hash WAV hoặc số đếm.

## Ước tính chi phí Google từ ledger QA

Từ thư mục gốc, truyền đúng một `--ledger` trỏ tới file JSONL của `GoogleVoiceUsage` cho đợt QA đã chọn. Ledger không có mã cuộc gọi hay mã lượt. Để ước tính theo cuộc gọi, dùng ledger riêng của phiên hoặc đối chiếu từng attempt với phiên từ một nguồn khác. Bỏ các tham số `--price-card` để chỉ báo cáo usage.

```sh
python -m eval.cost.usage_summary --ledger qa-google.jsonl --price-card chirp_2 stt-card.json --price-card vi-VN-Chirp3-HD-Aoede tts-card.json
```

Mỗi thẻ giá áp dụng cho đúng model đi kèm và dùng định dạng [QA Journey](release/QA_JOURNEY.md). Ví dụ giả lập: `{"currency":"USD","price_revision":"synthetic-v1","unit_prices":{"stt_per_second":0.01,"tts_per_character":0.01}}`. Kết quả ghi SHA-256 của ledger, model, đơn vị, đơn giá và phiên bản giá. Chỉ chia sẻ kết quả tổng hợp của cohort được phép.

Mỗi `attempt_id` tính một lần. Dòng lặp y hệt được bỏ qua; các dòng cùng pha nhưng mâu thuẫn làm lệnh báo lỗi. Một retry có ID mới là một lần gọi riêng. `completed` gồm cả thành công và lỗi. `pending` là reservation chưa có kết quả; `missing_reservation` là kết quả không có reservation. Với cặp thành công, STT dùng `billed_audio_seconds` từ provider, TTS dùng `requested_units` (ký tự) từ reservation. Lỗi hoặc thiếu một phần biên nhận chưa xác định được chi phí.

`known_subtotal_usd` chỉ cộng những lần có đủ cặp, số lượng và giá. `complete_estimate_usd` chỉ xuất số khi toàn bộ lần gọi trong cohort có đủ các dữ liệu này. Nếu không có phần nào tính được, cả hai là `null`. Số tiền là ước tính cho Google STT/TTS trong ledger.

`successful_adapter_attempt_ms` lấy thời lượng từ các biên nhận thành công có `latency_ms`. Với TTS, thời lượng này bao gồm chuẩn bị client và request, ghi reservation, gọi Google và kiểm tra WAV. Trace `google.tts.rpc` đo riêng thời gian gọi Google. Như `eval.release.report`, p50/p95 nội suy tuyến tính tại vị trí `p × (n − 1)` trên các mẫu đã sắp tăng dần, đánh số từ 0. Báo cáo làm tròn đến 0,1 ms và ghi số mẫu `n`. Chạy fixture tổng hợp bằng `python -m pytest -q tests/test_cost_usage_summary.py`.

Tra cứu nguồn audio, ground truth và tệp kết quả của benchmark STT tại [danh mục hiện vật STT](reports/stt-benchmark/ARTIFACT-INDEX.md).
