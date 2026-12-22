# GSM-08 · Chỉ mục bằng chứng Demo Day


## Optimize V2

[Báo cáo và biểu đồ](../reports/optimized-v2/README.md) · [Tổng hợp bằng chứng đã lọc](../reports/optimized-v2/EVIDENCE.vi.md). Kết quả 30 phiên dùng văn bản đầu vào và booking mô phỏng. TTFA là phép đo audio riêng trên 15/40 lượt hợp lệ. Đối chứng TTS cấp adapter và các smoke test chen lời có phạm vi riêng.

Bộ hồ sơ này nối từng kết quả chính với báo cáo, dữ liệu gọn trong repo và dữ liệu đối chiếu ngoài repo. Có ba phạm vi riêng: **Production Baseline lịch sử**, **Before/After V1 trên benchmark ghép** và **kiểm thử bản nộp `9972d194`**. Khi cần tài sản lớn hoặc tài sản chưa xác minh quyền, xem danh mục ngoài repo trước khi tải.

| ID | Tuyên bố và phạm vi | Bằng chứng để kiểm |
|---|---|---|
| PROD | Production Baseline mô tả các lần đánh giá lịch sử. Các mốc nhận, phát hay nghe audio thay đổi theo phép đo. | [Báo cáo Production Baseline](../reports/production-baseline/GSM08-PRODUCTION-BASELINE.vi.html) · [Metrics](../reports/production-baseline/baseline-metrics.json) · [Sổ nguồn](../reports/production-baseline/METRIC-SOURCES.csv) |
| V1 | Với 40 cặp WAV, E2E p50 8,750 → 4,269 s. Before dùng `8a5658a`; V1 đóng băng ở `f74ee466`. Các lane B2 có overlay đã ghi trong báo cáo. | [Optimized V1](../reports/optimized-v1/GSM08-OPTIMIZATION.vi.html) · [Metrics](../reports/optimized-v1/consolidated-metrics.csv) · [Đối chiếu B1](benchmark/b1_results_R.json) · [Các tệp ghim B1](benchmark/B1-FROZEN.json) |
| STT | Benchmark standalone và so sánh hai pipeline V1 dùng những tập và ranh giới đo riêng. Ở phép so sánh thành phần V1, SyER 7,46% → 10,08%. | [Chỉ mục STT đã sửa đường dẫn](../reports/stt-benchmark/ARTIFACT-INDEX.md) · [Đối chiếu đường dẫn cũ](stt/link-crosswalk.csv) · [Điểm STT V1](benchmark/stt_scores.json) |
| NLU | Intent Accuracy 199/205 ở cả hai vế của lần đo thành phần V1. Slot scores có ghi phạm vi và cách chuẩn hóa trong báo cáo. | [Báo cáo NLU lịch sử](../reports/nlu-research/gsm08-nlu-report.html) · [Kết quả NLU V1](benchmark/nlu_scores.json) |
| TXT | Text Conversation và Voice Conversation là hai phép đo khác nhau. Bằng chứng text có tổng hợp riêng theo bản. | [Tổng hợp text Before](benchmark/text-before.json) · [Tổng hợp text After](benchmark/text-after.json) · [Định danh lần chạy After](benchmark/text-after-identity.json) |
| B2 | Giữ riêng Phase 3 và tập sau phục hồi. Trên tập sau phục hồi, Task Completion 8/34 → 10/34, booking đúng 6/17 cả hai bản và p = 0,69. Chỉ ca After bị chặn do hạ tầng được chạy lại dưới điều kiện khác. | [Phase 3 gốc](b2/B2-PHASE3-REPORT.vi.md) · [Kết quả phục hồi](b2/B2-FINAL-REPORT.vi.md) · [Đối chiếu độc lập](benchmark/p4-independent.json) · [Kho cuộc thoại](EXTERNAL-EVIDENCE.md) |
| VOICE | B3/B4 đo endpointing và interruption với mẫu số đạt chuẩn theo từng phép thử. Báo cáo V1 ghi khác biệt mẫu số của B4a. | [Tổng hợp B3](benchmark/b3_results_R.json) · [Tổng hợp B4](benchmark/b4_results_R.json) · [Báo cáo Voice Evaluation](../reports/voice-evaluation/GSM08-VOICE-EVALUATION.vi.html) |
| GOLD | Golden v2.1 có 30 on-topic, 15 off-topic, 5 edge. Chủ dự án đã duyệt 50 ca. Có 36 ca SYNTHETIC và 0 ca REAL_USER của sản phẩm. | [Dataset nguyên byte](golden/golden-dataset-v2.1.jsonl) · [SHA-256](golden/golden-dataset-v2.1.jsonl.sha256) · [Ledger duyệt](golden/OWNER-REVIEW.csv) · [Nguồn gốc](golden/DATASET-PROVENANCE.md) · [Hồ sơ đọc duyệt](golden/GOLDEN-DATASET-REVIEW.vi.md) · [Phạm vi](golden/EVALUATION-SCOPE.vi.md) · [Tra nguồn 7 ca](golden/source-ref-bridge.csv) |
| REL | Kết quả 24 cặp ban đầu được giữ riêng. Sau phục hồi đủ 50 cặp ở tầng graph/transcript và fixture, Pass@2 37/50, Pass^2 34/50. Off-topic Handling là 4/15 và 5/15. Phạm vi Golden này chưa bao phủ voice transport hoặc DB integration. | [Kết quả ban đầu](task3/GOLDEN-EVALUATION-REPORT.vi.md) · [Kết quả 50 cặp](task3.1/COVERAGE-RECOVERY-REPORT.vi.md) · [Metrics](task3.1/reliability-metrics.json) · [Manifest](task3.1/execution-manifest.json) · [Đối chiếu theo ca](task3.1/case-level-comparison.csv) |
| COV | Suite cục bộ trên `9972d194` đo 8.696/11.850 statements, 73,38%, có 12 lỗi và 154 ca skipped. Lượt PG đầy đủ bị treo. PG bổ sung có mẫu số riêng, không gộp với 73,38%. | [Báo cáo coverage](task4/TEST-COVERAGE-REPORT.vi.md) · [Thống kê](task4/test-execution-summary.json) · [Dữ liệu coverage](task4/coverage.json) · [Ma trận 10 nhóm tính năng](task4/feature-test-mapping.csv) |
| COMP | So sánh theo tài liệu chính thức của PolyAI, Retell AI và Vapi, với ngày truy cập và giới hạn so sánh riêng. | [Báo cáo](task5/COMPETITOR-COMPARISON.vi.md) · [CSV](task5/competitor-comparison.csv) · [Sổ nguồn](task5/source-evidence.md) |
| SAFE | B2 và Golden ghi lại consent và tạo trùng ở các tầng khác nhau. B2 ghi nhận 0/40 Before và 0/38 After cho từng chỉ số unauthorized/duplicate. Golden ghi 0/50 mỗi vòng ở tầng fixture. Audit guardrail lịch sử dùng build `7223b690`. | [An toàn Production Baseline](../reports/production-baseline/evidence/guardrails-safety.md) · [Guardrail audit lịch sử](../../docs/project/GUARDRAILS-SAFETY-AUDIT.vi.md) · [Ma trận](../../docs/project/guardrails-safety-coverage-matrix.csv) · [B2 cuối](b2/B2-FINAL-REPORT.vi.md) · [Golden tạo chuyến mô phỏng](task3.1/reliability-metrics.json) |
| COST | Kiểm toán B2 ghép 38 cặp ước tính AI cost 0,02020 → 0,02127 USD/phút cuộc gọi. Chi phí vận hành tổng thể chưa xác định. | [Kiểm toán chi phí](cost/GSM08-COST-AUDIT.vi.md) · [Tổng hợp](cost/b2-cost-summary.json) · [Dữ liệu theo phiên](cost/per-session-cost.csv) |

[Danh mục file và SHA-256](evidence-manifest.csv) · [Kết quả kiểm liên kết](link-validation-report.json) · [Báo cáo bàn giao](SUBMISSION-EVIDENCE-REPORT.vi.md) · [Kiểm tra chéo](claude-codex-cross-review.md)

<a id="kiem-chung-phuong-phap"></a>
## Kiểm chứng phương pháp đánh giá

Đọc [Phương pháp đánh giá](../EVALUATION-METHODOLOGY.vi.md) để hiểu cách đo và tính. Bảng này dành cho người cần đối chiếu cách chấm, dữ liệu và kết quả.

| Cần kiểm chứng | Nguồn đối chiếu |
|---|---|
| Cách đọc và tái kiểm | [README](../../README.md#đánh-giá) · [Danh mục đánh giá](../README.md) · [Bằng chứng ngoài repo](EXTERNAL-EVIDENCE.md) · [Hồ sơ production](../../docs/project/production-runtime.md) · [Kiến trúc hiệu lực](../../docs/architecture/effective-production-architecture.md) |
| Nhận dạng giọng nói | [Chuẩn chấm](stt/METHOD.md) · [Báo cáo 600 clip](stt/chunkformer-benchmark/REPORT.vi.md) · [Bộ đếm](stt/chunkformer-benchmark/summary.json) · [Hồ sơ STT](../reports/stt-benchmark/ARTIFACT-INDEX.md) · [Phân tập](../reports/optimized-v2/OPTIMIZATION-REPORT.vi.md) |
| Hiểu yêu cầu | [Danh mục dữ liệu](../datasets/README.md) · [Nguồn và quy ước chấm NLU](../reports/production-baseline/METRIC-SOURCES.csv) · [Đối chứng NLU dùng bộ chấm khác](benchmark/nlu_scores.json) |
| Nghiệp vụ đặt xe | [Bộ ca hội thoại](../datasets/vn-transcript-v1/README.md) · [Nguồn Golden Dataset](golden/DATASET-PROVENANCE.md) · [Cách chấm release](../release/README.md) · [Chấm transcript](../release/transcript_eval.py) · [Bộ chấm release](../release/scoring.py) · [Tiêu chí luồng chuẩn và cách tính Passᵏ](../reports/optimized-v2/EVIDENCE.vi.md#nghiep-vu) · [Sổ nguồn nghiệp vụ lịch sử](../reports/production-baseline/METRIC-SOURCES.csv) |
| Phản hồi và ngắt lời | [Báo cáo đối chứng 40 cặp](../reports/optimized-v1/GSM08-OPTIMIZATION.vi.md) · [Manifest](benchmark/B1-FROZEN.json) · [Kết quả ghép cặp](benchmark/b1_results_R.json) · [Hai lượt ngắt lời](../../docs/history/livekit-session-local.md#kết-quả-qa-local-ngày-07122026) · [Cách ghép waveform và sổ lượt](../reports/optimized-v2/EVIDENCE.vi.md#ttfa) |
| Chi phí | [Chi phí và nhật ký sử dụng QA](../reports/performance-cost-baseline/gsm08-baseline-metrics.csv) · [Cơ sở ước tính luồng chuẩn](../reports/optimized-v2/EVIDENCE.vi.md) · [Chi phí theo phút kết nối và theo chuyến](../reports/optimized-v2/EVIDENCE.vi.md#nghiep-vu) |
| An toàn và pilot | [Đối soát an toàn](../reports/production-baseline/evidence/guardrails-safety.md) · [Bộ ca red-team](../redteam/redteam-cases.json) · [Runner](../redteam/redteam.py) · [Báo cáo đợt thử](../../redteam/report.md) · [Kết quả từng ca](../../redteam/results.json) · [Nhiệm vụ pilot](../../docs/pilot/tasks.md) · [Phiếu hỏi](../../docs/pilot/feedback.md) · [Quan sát pilot](../../docs/pilot/results.md#tổng-hợp) |

### Bộ dữ liệu và kết quả đi kèm README

[Danh mục benchmark](../BENCHMARKS.vi.md) nối từng phép đo với manifest và kết quả. Dataset Card giải thích nguồn và nhãn. Manifest giữ mã mẫu, phân tập, điều kiện chấm và hash nguồn. Results ghi kết quả quan sát được và phần thiếu. Mục hạn chế công bố cần quyền đọc kho gốc.

| Phép đo | Dataset Card | Kết quả |
|---|---|---|
| Nhận dạng | [STT](../datasets/optimize-v2/stt/DATASET.md) | [STT](../benchmark/readme/stt-v2.results.json) |
| Hiểu yêu cầu và tìm địa điểm | [NLU](../datasets/optimize-v2/nlu/DATASET.md) · [VietMap](../datasets/optimize-v2/vietmap/DATASET.md) | [NLU](../benchmark/readme/nlu-v2.results.json) · [VietMap](../benchmark/readme/vietmap-v2.results.json) |
| Nghiệp vụ, an toàn và chi phí | [Đặt xe](../datasets/optimize-v2/booking/DATASET.md) | [Đặt xe](../benchmark/readme/booking-v2.results.json) |
| Thoại và ngắt lời | [TTFA](../datasets/optimize-v2/voice-latency/DATASET.md) · [Dừng RTP](../datasets/optimize-v2/rtp-cancel/DATASET.md) | [TTFA](../benchmark/readme/ttfa-v2.results.json) · [RTP](../benchmark/readme/rtp-cancel.results.json) |
| TTS và nhận lại thực thể | [Văn bản](../datasets/optimize-v2/tts/DATASET.md) · [Thực thể](../datasets/optimize-v2/tts-entity/DATASET.md) | [TTS](../benchmark/readme/tts-v2.results.json) |
