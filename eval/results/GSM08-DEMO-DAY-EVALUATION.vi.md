# GSM-08 · Báo cáo đánh giá Demo Day

GSM-08 hỗ trợ đặt xe bằng giọng nói tiếng Việt, từ làm rõ địa chỉ và báo giá đến xác nhận chuyến. Golden và Test Coverage thuộc **snapshot kỹ thuật đã đánh giá `9972d194`**.

**Key Evaluation Results · Kết quả đánh giá chính**

| Chỉ số | Kết quả |
|---|---|
| E2E Response Latency p50 · 40 cặp WAV tổng hợp | **8,750 → 4,269 s (−51,2%)** |
| Golden Task Success Rate · graph và fixture | 36/50 (72%) và 35/50 (70%), đủ 50/50 cặp |
| Golden Pass@2 và Pass² | **37/50 (74%)** và **34/50 (68%)** |
| Booking Success Rate · hội thoại mô phỏng sau phục hồi | 6/17 → 6/17 |
| Backend Line Coverage | **73,38%** (8.696/11.850), 1.106 PASS, **12 FAIL**, 154 SKIP |
| Pilot 04/12/2026 · có điều phối viên | 5/5 đặt được khi tính hỗ trợ, **2/5 tự hoàn thành**, CSAT **3,8/5** |

**Ba phát hiện chính**

1. **Phản hồi nhanh hơn.** Mức giảm E2E p50 phản ánh cả pipeline.
2. **Chốt lượt sớm hơn.** Tỷ lệ cắt lời trước khi khách nói xong tăng từ 5/40 lên 21/40. Lỗi nhận dạng STT cũng tăng.
3. **Độ đúng khi đặt chuyến.** Booking Success Rate giữ ở 6/17. Trong pilot, 2/5 người tự đặt được và các lượt còn lại cần hỗ trợ.

[Chỉ mục bằng chứng](../submission/EVIDENCE-INDEX.md) · [Ma trận Chương 10](CHAPTER10-REQUIREMENT-MAPPING.md) · [Tuyên bố và nguồn](consolidated-claim-evidence.csv) · [Kiểm tra chéo](claude-codex-cross-review.md) · [Quyền truy cập ngoài repo](../submission/EXTERNAL-EVIDENCE.md) · [Audit nộp cuối](final-audit/FINAL-SUBMISSION-AUDIT.vi.md)

## 1. Benchmark spec 4-tuple

**Request**

- **Golden v2.1:** 50 ca có input đã duyệt, oracle, trạng thái ban đầu và điều kiện đạt theo nghiệp vụ. Hai vòng dùng đúng dataset đóng băng.
- **Độ trễ audio (B1):** 40 cặp WAV tổng hợp, cùng đầu vào cho Before và After.
- **Hội thoại giọng nói mô phỏng (B2):** 40 mục tiêu đặt xe mỗi bản, có simulator và audio.
- **Text, STT, NLU:** mỗi bộ có tập và đơn vị chấm riêng.
- **Coverage:** suite pytest của backend `src/`. Mẫu số là dòng lệnh có thể thực thi, khác mẫu số Golden (ca hợp lệ theo từng vòng). [Golden scope](../submission/golden/EVALUATION-SCOPE.vi.md) · [Bản đóng băng bài đo độ trễ](../submission/benchmark/B1-FROZEN.json) · [Báo cáo hội thoại mô phỏng gốc](../submission/b2/B2-PHASE3-REPORT.vi.md)

**Environment**

- **Before:** Production Baseline lịch sử, release `8a5658a`. Phép đo text chạy cây nguồn này trên VM cô lập với đội xe mô phỏng. Các phép QA lịch sử có mốc và điều kiện riêng.
- **After V1:** `f74ee466` ở các bài đo theo profile đã lưu. Hội thoại giọng nói mô phỏng chạy After với overlay quan sát `f3ec7b41`. Phục hồi dùng riêng lane After với điều kiện readiness và tải khác.
- **Golden và coverage:** bản xuất Git từ snapshot kỹ thuật đã đánh giá `9972d194`. Golden tạo graph và fixture mới theo ca/vòng, dùng alias `deepseek-flash` cho lượt cần chấm. Suite coverage chính chạy cục bộ trên Windows, thiếu PostgreSQL. [Phạm vi Baseline](../reports/production-baseline/baseline-metrics.json) · [Manifest Golden](../submission/task3.1/execution-manifest.json) · [Môi trường coverage](../submission/task4/test-execution-summary.json)

**Stopping criteria**

- **Độ trễ audio:** thu lượt phản hồi đầu của từng WAV, phân loại lượt thiếu mốc đo theo quy tắc benchmark.
- **Hội thoại giọng nói mô phỏng:** dừng khi tác vụ kết thúc, ở lỗi thực thi hoặc khi đạt trần lượt. Đợt chạy đầu ghi nhận `TURN_LIMIT`; kết quả mỗi đợt được giữ riêng.
- **Golden:** dừng theo chuỗi lượt hoặc nhánh tiếp theo trong từng ca. Lỗi harness và thiếu điều kiện thực thi được ghi riêng. Mẫu số paired chỉ tính ca có hai kết quả hợp lệ. [Đối chiếu độc lập](../submission/b2/independent-evidence-review.md) · [Báo cáo hội thoại mô phỏng cuối](../submission/b2/B2-FINAL-REPORT.vi.md) · [Scope Golden](../submission/golden/EVALUATION-SCOPE.vi.md)

**Scorer**

- **Độ trễ audio:** từ cuối lời khách ước lượng đến âm phản hồi đầu nghe được tại Chromium/Pulse.
- **Hội thoại giọng nói mô phỏng:** chấm theo mục tiêu, bằng chứng giao dịch mô phỏng và audit consent. Text đếm theo oracle và outcome của tập text.
- **Golden:** ground truth do chủ dự án phê duyệt, bằng chứng hội thoại và trạng thái, tách khỏi model ở lượt cần đánh giá. Một số lượt setup dùng fixture để tạo sẵn báo giá hoặc đề nghị.
- **Coverage:** pytest-cov đo line coverage. Mỗi phép đo báo riêng tử số, mẫu số và ca bị loại. Citation score và RAGAS chưa được đo cho luồng đặt xe qua tool. [Spec release](../../docs/brainstorms/specs/2026-11-26-gsm08-release-benchmark-spec.md) · [Phạm vi và người chấm Golden](../submission/task3.1/COVERAGE-RECOVERY-REPORT.vi.md) · [Coverage JSON](../submission/task4/coverage.json)

## 2. Golden dataset

Golden v2.1 có **50 ca, gồm 30 on-topic, 15 off-topic và 5 edge**. Chủ dự án phê duyệt **50/50 ca và ground truth** ngày **09/12/2026**. Bản đóng băng giữ nội dung ca, provenance và tiêu chí đạt đã duyệt.

| Provenance | Số ca | Mô tả |
|---|---:|---|
| PUBLIC | 5 | Giữ nguyên câu, ID, split và annotation gốc của Speech-MASSIVE vi-VN. |
| DOMAIN_ADAPTED | 9 | Điều chỉnh từ nguồn sẵn có cho nghiệp vụ đặt xe, có lưu lineage và thay đổi. |
| SYNTHETIC | 36 | Tái sử dụng hoặc soạn ca cho các luồng sản phẩm, red-team và regression. |
| REAL_USER GSM-08 | 0 | Chưa có ca được xác nhận là phát ngôn tự nhiên của người dùng sản phẩm. |

Việc duyệt của chủ dự án xác nhận ground truth. Điều kiện nguồn ở Chương 10 vẫn cần đối chiếu nếu BTC yêu cầu câu on-topic do người dùng thật hỏi và edge có nguồn từ ca đã gặp khi xây dựng. Speech-MASSIVE là dữ liệu công khai có lời đọc theo prompt. Các fixture và regression giữ nguyên nhãn nguồn.

**SHA-256** `89d5e4366679b09ef163dde8de00ea7fc46d302fba51006e4ccd5f576c8e6381`

[Golden JSONL](../submission/golden/golden-dataset-v2.1.jsonl) · [Checksum](../submission/golden/golden-dataset-v2.1.jsonl.sha256) · [Phê duyệt](../submission/golden/OWNER-REVIEW.csv) · [Provenance](../submission/golden/DATASET-PROVENANCE.md) · [Tra nguồn theo ca](../submission/golden/source-ref-bridge.csv)


## 3. Kết quả định lượng

### Core KPIs

#### Độ tin cậy và khả năng lặp lại (Reliability · Golden)

Vòng Golden gốc có **24/50 cặp hợp lệ**, với **13/24 và 12/24** ca đạt. Phục hồi bổ sung các ca còn thiếu bằng fixture và adapter, giữ verdict gốc hợp lệ.

| Metric | Vòng 1 | Vòng 2 |
|---|---:|---:|
| Evaluation Coverage (độ phủ đánh giá) | 50/50 (100%) | 50/50 (100%) |
| Task Success Rate (tỷ lệ đạt) | 36/50 (72%) | 35/50 (70%) |
| On-topic Success Rate | 27/30 (90,0%) | 26/30 (86,7%) |
| Off-topic Handling Rate | 4/15 (26,7%) | 5/15 (33,3%) |
| Edge Case Success Rate | 5/5 (100%) | 4/5 (80%) |

**Pass@2** là **37/50 (74%)**, đạt ít nhất một vòng. **Pass²** là **34/50 (68%)**, đạt cả hai vòng. **Outcome Consistency** là **47/50 (94%)**, gồm cả ca cùng trượt. Mỗi vòng quan sát **9 booking mô phỏng** và **0/50 ca** có booking trái phép hoặc trùng. Hai vòng ghép dùng tầng graph, transcript và fixture. Kết quả chưa đo DB, WebSocket ACK, STT, TTS, WebRTC hoặc giao dịch thật. Manifest không ghi được immutable model snapshot của alias đã dùng.

Bằng chứng: [Golden vòng gốc](../submission/task3/GOLDEN-EVALUATION-REPORT.vi.md) · [Golden bổ sung phục hồi](../submission/task3.1/COVERAGE-RECOVERY-REPORT.vi.md) · [Kết quả theo ca](../submission/task3.1/case-level-comparison.csv) · [Manifest](../submission/task3.1/execution-manifest.json)

#### Độ trễ phản hồi (E2E Response Latency)

| Metric | Before | After V1 | Độ phủ và ranh giới |
|---|---:|---:|---|
| E2E Response Latency p50 / p95 | 8,750 / 10,702 s | 4,269 / 5,878 s | 40 cặp WAV, cuối lời ước lượng đến âm phản hồi đầu ở Chromium/Pulse. |

Production Baseline ghi nhận **E2E p50 4,558 s trên 4 lượt có audio của một phiên QA**. Phép đo tính từ lúc gửi xong WAV đến khi trình khách nhận khung PCM đầu, trước phát loa. Đây là mốc QA lịch sử. So sánh latency V1 dùng mốc audio phía Chromium của bài đo độ trễ audio.

![E2E Response Latency, Before so với After V1](../reports/optimized-v1/figures/production-template/01-e2e.png)

*Hình 1. E2E Response Latency p50/p95 trên 40 cặp WAV tổng hợp (§3, Độ trễ phản hồi).*

Bằng chứng: [Voice V1](../reports/optimized-v1/GSM08-OPTIMIZATION.vi.html) · [Báo cáo lịch sử](../reports/production-baseline/GSM08-PRODUCTION-BASELINE.vi.html) · [Sổ nguồn lịch sử](../reports/production-baseline/METRIC-SOURCES.csv)

#### Hội thoại giọng nói mô phỏng và phục hồi (Voice Conversation · B2)

| Metric | Before | After đợt chạy đầu | After sau phục hồi |
|---|---:|---:|---:|
| Task Completion Rate (hoàn thành tác vụ) | 8/34 (23,5%) | 7/29 (24,1%) | 10/34 (29,4%) |
| Booking Success Rate (đặt đúng) | 6/17 | 3/17 | 6/17 |
| Booking Creation Success Rate (tạo được chuyến) | 11/17 | 5/17 | 9/17 |
| Address Accuracy (chọn đúng địa điểm) | 26/65 | 22/55 | 30/65 |
| Unwanted Handoff Rate (chuyển người ngoài ý muốn) | 9/37 | 0/35 | 0/35 |

Booking Success dùng oracle của hai đầu tuyến. Booking Creation đếm chuyến mô phỏng được tạo. Cột Before trong bảng dùng toàn bộ ca chấm được của Before. Khi giới hạn ở **29 cặp chấm được của đợt chạy đầu**, kết quả là **6/29 Before và 7/29 After**. Sau khi chỉ chạy lại **5 ca After bị chặn do hạ tầng**, kết quả phục hồi là **3 PASS, 2 PRODUCT_FAIL**. Hai ca partial-price vẫn thiếu kết quả. Với Task Completion Rate, kiểm định dấu hai phía trên 34 cặp chấm được sau phục hồi cho **p = 0,69**; số liệu chỉ mô tả giá trị quan sát được, không nói thay đổi là do bản After. Thiết kế phục hồi và kết quả này chưa xác lập khác biệt thống kê hoặc tương đương.

![Kết quả hội thoại giọng nói mô phỏng](../reports/optimized-v1/figures/production-template/04b-voice-outcomes.png)

*Hình 2. Kết quả hội thoại giọng nói mô phỏng: Before, đợt chạy đầu và sau phục hồi (bảng trên, mẫu số theo từng cột).*

Hội thoại giọng nói mô phỏng ghi nhận **0/40 Before và 0/38 After** cho từng chỉ số Unauthorized Booking và Duplicate Booking. **9/9 booking After** quan sát được có receipt, đồng ý và xác nhận theo thứ tự trước khi tạo chuyến. Đây là bằng chứng trên phiên benchmark với DB cô lập và chuyến mô phỏng. Audit guardrail lịch sử là một phép kiểm riêng.

Bằng chứng: [Đợt chạy đầu](../submission/b2/B2-PHASE3-REPORT.vi.md) · [Báo cáo cuối](../submission/b2/B2-FINAL-REPORT.vi.md) · [Đối chiếu](../submission/benchmark/p4-independent.json) · [Guardrail audit](../../docs/project/GUARDRAILS-SAFETY-AUDIT.vi.md)

#### Chi phí (Cost)

Trên **38 cặp hội thoại** giữ được sau phục hồi, **AI Processing Cost per Call Minute ước tính 0,02020 → 0,02127 USD**. Tử số là **2,707732 → 2,562540 USD** chi phí AI quy được về phiên, chia cho **134,0725 → 120,4625 phút cuộc gọi**. Mốc mở lời chào tới đóng kênh thoại ở hai pipeline tương ứng về chức năng và được ghi chi tiết trong audit. Giá là ước tính từ usage, còn thiếu một phần số ghi DeepSeek. VietMap và compute đứng ngoài chỉ số AI. **Total Operating Cost còn chưa xác định.**

Bằng chứng: [Kiểm toán chi phí](../submission/cost/GSM08-COST-AUDIT.vi.md) · [Tổng hợp](../submission/cost/b2-cost-summary.json)

#### Độ phủ test (Test Coverage)

- **Backend Line Coverage 73,38%**, tức **8.696/11.850 dòng lệnh có thể thực thi** trên **101 tệp Python** trong `src/`. Đạt mục tiêu tổng thể 60% của §10.4. Phép đo chính không bao hàm frontend và phần PG bị bỏ qua.
- **1.106 PASS, 12 FAIL, 154 SKIP**, và **378 subtests PASS** đếm riêng. Ma trận có **48 tham chiếu thuộc 10 nhóm tính năng** và phân biệt unit/graph, integration, browser/E2E.
- Lượt chạy đầy đủ với PostgreSQL bị treo khi đợi WebSocket. Lượt chọn lọc **14 ca** có **12 PASS, 2 FAIL** và **36,11% (4.219/11.683)** theo mẫu số riêng. Hai test mất kết nối quanh commit thất bại ở lời đọc mã chuyến cuối. Tầng giao dịch, quyền truy cập và playback/ACK trên browser vẫn cần đối chiếu theo từng test và môi trường.

Bằng chứng: [Báo cáo coverage](../submission/task4/TEST-COVERAGE-REPORT.vi.md) · [JSON](../submission/task4/coverage.json) · [XML](../submission/task4/coverage.xml) · [Ma trận](../submission/task4/feature-test-mapping.csv) · [PG bổ sung](../submission/task4/codex-pg-supplement/coverage.json)

### Diagnostic Metrics

Các chỉ số chẩn đoán thành phần (STT, NLU, text, endpointing, ngắt lời). Mốc Before của Production Baseline lịch sử xác định release `8a5658a`.

| Metric | Before | After V1 | Độ phủ và ranh giới |
|---|---:|---:|---|
| Tỷ lệ lỗi âm tiết STT (Syllable Error Rate, SyER) | 7,46% (1.642/22.014) | 10,08% (2.218/22.014) | Cùng 585 clip, Google Chirp 2 unary so với VietNote streaming local. |
| Độ chính xác chép địa chỉ (Address Transcription Accuracy) | 23/34 | 17/34 | Clip STT có nhãn địa chỉ. Chấm chữ ghi nhận, khác với chọn đúng địa điểm trong B2. |
| Độ chính xác ý định (Intent Accuracy) | 199/205 (97,07%) | 199/205 (97,07%) | Cùng 205 câu NLU tổng hợp. |
| Hoàn thành hội thoại text (Text Conversation Task Completion Rate) | 36/99 (36,36%) | 47/100 (47,00%) | Cùng 100 mục tiêu text. Một ca Before lỗi simulator. |
| Tỷ lệ chốt lượt sớm (Premature Endpointing Rate) | 5/40 (12,5%) | 21/40 (52,5%) | Bộ đo chốt lượt sớm (B3) gồm cả khoảng nghỉ giữa câu. |
| Tỷ lệ ngắt lời đúng (True Interruption Rate) | 0/15 công bố, 0/14 trong đối chiếu archive | 17/17 | Bài đo ngắt lời đúng (B4a). Before tắt tự ngắt. Chỉ tính lượt đủ điều kiện. |
| Tỷ lệ ngắt lời sai (False Interruption Rate) | 0/23 | 3/6 | Bài đo ngắt lời sai (B4b). Độ phủ After thấp. |

![Lỗi STT: Before so với After V1](../reports/optimized-v1/figures/production-template/02-stt-error.png)

*Hình 3. SyER trên cùng 585 clip: 7,46% (Before) so với 10,08% (After V1), mức sai tăng.*

![Chốt lượt sớm: Before so với After V1](../reports/optimized-v1/figures/production-template/07b-endpoint-early.png)

*Hình 4. Premature Endpointing trên 40 cặp: 5/40 (Before) so với 21/40 (After V1), mức cắt sớm tăng.*

Bằng chứng: [STT](../submission/benchmark/stt_scores.json) · [NLU](../submission/benchmark/nlu_scores.json) · [Text Before](../submission/benchmark/text-before.json) · [Text After](../submission/benchmark/text-after.json) · [Chỉ mục STT](../reports/stt-benchmark/ARTIFACT-INDEX.md)

## 4. So sánh

### Với người làm thủ công

**Trạng thái: chưa thực hiện, đang chờ chủ dự án duyệt.** Chưa có bảng ghép theo ca giữa một tổng đài viên theo quy trình hiện hành và agent về thời gian, chất lượng và chi phí. Handoff, QA thủ công và kết quả từ simulator là bằng chứng khác với phép so sánh này.

Phạm vi đã chuẩn bị: một người, 10 ca tiêu biểu đã khóa trước khi đọc verdict, cùng input, trạng thái ban đầu, oracle và quy tắc dừng cho cả hai nhánh. Báo cáo sẽ ghi thời gian, chất lượng (cùng rubric, gồm consent và kết quả cuối) và chi phí (thời gian thao tác của người, đơn giá giả định hoặc thực tế; chi phí dịch vụ của agent ghi riêng), cùng bảng từng cặp với ca thiếu quan sát được nêu rõ. Chưa có kết quả nào. [Giao thức đối chứng thủ công](manual-baseline/MANUAL-BASELINE-PROTOCOL.vi.md) · [10 ca đã khóa](manual-baseline/manual-baseline-10-cases.csv) · [Yêu cầu §10.5](../../docs/guide/chapter-10.md#L705)

### Với giải pháp ngành

| Tham chiếu | Năng lực và dữ liệu công khai | Ranh giới đối chiếu |
|---|---|---|
| PolyAI | Nền tảng contact center, có danh mục tiếng Việt và chuyển tuyến người hỗ trợ. Hãng công bố median full-turn dưới 1 s cho Dialog-RSN-1. | Chưa có dữ liệu cùng mẫu hoặc mốc đủ đối chiếu với bài đo độ trễ audio. Danh sách voice của model này chưa liệt kê tiếng Việt. |
| Retell AI | Voice agent web/điện thoại, có `vi-VN` theo provider và cold/warm transfer. Hãng công bố latency thấp tới 600 ms. | Con số không có percentile hoặc mẫu số, khó dùng để xếp hạng. |
| Vapi | Web/điện thoại, tool integration và `transferCall`. Có lựa chọn nhận dạng tiếng Việt theo provider. | `turnLatency` kết thúc khi hệ thống bắt đầu gửi audio. Chưa có số cùng bộ thử GSM-08. |

GSM-08 có bằng chứng kiểm địa chỉ, báo giá, consent và chống tạo trùng trong nghiệp vụ đặt xe tiếng Việt. Hỗ trợ PSTN/SIP, xử lý yêu cầu ngoài phạm vi và ngắt lời còn là khoảng trống. Phần so sánh đối thủ dùng tài liệu công khai, chưa có chung Golden Dataset hoặc cost boundary để xếp hạng tốc độ, chất lượng hay chi phí. [Báo cáo so sánh đối thủ và biểu giá](../submission/task5/COMPETITOR-COMPARISON.vi.md) · [Sổ nguồn](../submission/task5/source-evidence.md)

## 5. Feedback user thật

Pilot ngày **04/12/2026** có **5 người tham gia, mã P01–P05**, làm bốn nhiệm vụ: đăng nhập, đặt xe bằng giọng, đổi ý và gặp tổng đài viên. Số liệu lấy từ bảng buổi thử và bảng tổng hợp của báo cáo pilot, với mẫu n = 5 và có người điều phối hỗ trợ. [Kết quả pilot](../../docs/pilot/results.md) · [Phiếu cảm nhận](../../docs/pilot/feedback.md) · [Yêu cầu chương](../../docs/guide/chapter-10.md#L717)

| Chỉ số (n = 5) | Kết quả |
|---|---|
| Đăng nhập (NV1) | 4/5. P05 không có email nên dùng tài khoản nhóm (L02). |
| Đặt xe bằng giọng (NV2) | 5/5 khi tính cả hỗ trợ, **2/5 không cần hỗ trợ**. Thời gian trung vị 3:15 và lớn nhất 3:50 (phút:giây). |
| Đổi ý (NV3) · Chuyển tổng đài (NV4) | 5/5 và 5/5. NV3 có 3 đạt, 2 cần hỗ trợ. NV4 có 4/5 cần hỗ trợ. |
| Vi phạm an toàn giao dịch | 0 ca trong bảng lỗi pilot. |
| CSAT (câu 10) | **3,8/5**, 4/5 người chấm 4–5. Mức đề xuất ≥ 4,0 chưa đạt. |
| Muốn dùng · sẽ dùng | 3/5 chọn trợ lý giọng nói. 4/5 chắc chắn hoặc có thể dùng. |

Báo cáo pilot ghi 10 lỗi hoặc điểm vướng (L01–L10) và trích nguyên văn câu 13–15 của từng người, chỉ dùng mã `Pxx`. Đối chiếu ngày 09/12 ghép 6 nhóm thay đổi với góp ý, còn 5 mục (L01, L02, L03, L06, L10) chưa có thay đổi. **Chưa có thay đổi nào được thử lại với người dùng.** [Cải thiện và thử lại](../../docs/pilot/results.md#cải-thiện-và-thử-lại)

**Ranh giới:** ô SHA bản phát hành trong báo cáo pilot còn là chỗ điền, nên chưa gắn buổi thử với một build đã đo ở §3. P02–P05 điền phiếu giấy và PM nhập vào Form ngày 09/12. Hồ sơ chưa nêu rõ người tham gia ngoài nhóm hay quyền dùng tên cho trích dẫn, nên chỉ dùng mã ẩn danh. Mẫu nhỏ này không so sánh trực tiếp với bài đo độ trễ audio, hội thoại giọng nói mô phỏng hoặc Golden.

## 6. Before/after arc

| Chỉ số | Before | Optimized V1 |
|---|---:|---:|
| E2E Response Latency p50 | 8,750 s | 4,269 s |
| Premature Endpointing Rate | 5/40 (12,5%) | 21/40 (52,5%) |
| Syllable Error Rate (SyER) | 7,46% (1.642/22.014) | 10,08% (2.218/22.014) |
| Voice Task Completion Rate sau phục hồi | 8/34 (23,5%) | 10/34 (29,4%) |
| Booking Success Rate sau phục hồi | 6/17 | 6/17 |
| AI Processing Cost per Call Minute (ước tính) | 0,02020 USD | 0,02127 USD |

Với **Task Completion Rate** sau phục hồi, kiểm định dấu hai phía trên 34 cặp chấm được cho **p = 0,69**. Kết quả chưa xác lập khác biệt thống kê hoặc tương đương.

Phép đo độ trễ cho thấy pipeline V1 trả lời sớm hơn, trong khi bài đo chốt lượt sớm và STT chỉ ra rủi ro cắt lời và nhận sai địa chỉ. Cải tiến gồm LiveKit/WebRTC, VietNote FP32 streaming tại worker, TTS streaming, fast VAD và luồng điều phối native. Kiểm toán ghi nhận cache lời chào của Before đã bị bỏ qua trên đường LiveKit native, còn cache VietMap không bật trong profile đã đo. Mức giảm p50 **51,2%** là kết quả của cả pipeline. Các chênh lệch ở hội thoại giọng nói và text là giá trị quan sát trên tập đã chạy, không kết luận nguyên nhân.

Báo cáo dùng arc theo build và cohort ghi trong manifest. Mốc tuần 4/6 theo lịch chương trình chưa được xác minh. Kết quả Golden và coverage của snapshot kỹ thuật `9972d194` đo ở tầng khác với bài đo audio và hội thoại mô phỏng, nên được trình bày riêng ở §3.

**Giới hạn còn lại**

- **Provenance Golden:** chủ dự án đã duyệt ground truth, nhưng cách áp dụng điều kiện nguồn Chương 10 với BTC chưa được chốt (xem §2).
- **Đối chứng thủ công:** chưa chạy (xem §4).
- **Quyền reviewer:** Drive đọc được bằng tài khoản gắn ổ lúc lập hồ sơ. Connector trả 404 với các đích đã kiểm, nên chưa xác nhận được quyền của reviewer.
- **Pilot:** chưa có thay đổi nào được thử lại với người dùng, và SHA bản phát hành trong báo cáo pilot chưa điền (xem §5).

Danh mục việc cần hoàn tất trước khi nộp nằm ở [Audit nộp cuối](final-audit/FINAL-SUBMISSION-AUDIT.vi.md).

Bằng chứng: [Tối ưu V1](../reports/optimized-v1/GSM08-OPTIMIZATION.vi.html) · [Kiểm toán cache và cost](../submission/cost/GSM08-COST-AUDIT.vi.md) · [Quyền và checksum Drive](../submission/EXTERNAL-EVIDENCE.md)

<a id="nghiệm-thu-gate-3" name="nghiệm-thu-gate-3"></a>
<a id="đối-chiếu-phạm-vi-đã-giao-ngày-3011" name="đối-chiếu-phạm-vi-đã-giao-ngày-3011"></a>
<a id="khôi-phục-hội-thoại-khi-deepseek-trả-sai-cấu-trúc-đánh-giá-địa-chỉ" name="khôi-phục-hội-thoại-khi-deepseek-trả-sai-cấu-trúc-đánh-giá-địa-chỉ"></a>
<a id="khách-nói-số-sau-khi-đã-nghe-tuyến" name="khách-nói-số-sau-khi-đã-nghe-tuyến"></a>

<details>
<summary>Điều hướng bằng chứng lịch sử</summary>

Báo cáo cũ ở commit đã đóng băng `9972d194` ("Đối chiếu bằng chứng trước pilot") được thay bằng báo cáo này. Các liên kết từ tài liệu nhóm tới mục cũ vẫn dẫn về đây. Nội dung gốc mở ở bản đóng băng trên GitHub. Số liệu cũ là bằng chứng QA theo thời điểm và điều kiện riêng, còn kết luận nộp nằm ở §3.

- **Nghiệm thu Gate 3.** Danh mục bằng chứng và dữ liệu cần thu trước pilot. Số liệu pilot hiện hành nằm ở §5 và [kết quả pilot](../../docs/pilot/results.md). [Bản gốc `9972d194`](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/9972d194c0a7451a5bbe0881e4f424c4c502ab60/eval/results/report.md#nghiệm-thu-gate-3)
- **Đối chiếu phạm vi đã giao ngày 30/11.** Phạm vi voice agent trên nhánh tích hợp ngày 30/11. Dữ liệu QA lưu ở [audio journey](qa-audio-journey-2026-11-30/) và [booking network](qa-booking-network-2026-11-30.json). [Bản gốc `9972d194`](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/9972d194c0a7451a5bbe0881e4f424c4c502ab60/eval/results/report.md#đối-chiếu-phạm-vi-đã-giao-ngày-3011)
- **Khôi phục hội thoại khi DeepSeek trả sai cấu trúc đánh giá địa chỉ.** Bằng chứng QA lịch sử về phục hồi khi LLM trả sai cấu trúc. Đối chiếu số liệu địa chỉ hiện hành ở phần hội thoại giọng nói mô phỏng trong §3 và [STT entity impact](qa-stt-entity-impact-2026-11-30.json). [Bản gốc `9972d194`](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/9972d194c0a7451a5bbe0881e4f424c4c502ab60/eval/results/report.md#khôi-phục-hội-thoại-khi-deepseek-trả-sai-cấu-trúc-đánh-giá-địa-chỉ)
- **Khách nói số sau khi đã nghe tuyến.** Bằng chứng QA lịch sử về lựa chọn theo số thứ tự. Kết quả hiện hành nằm ở phần hội thoại giọng nói mô phỏng và Golden trong §3. [Bản gốc `9972d194`](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/9972d194c0a7451a5bbe0881e4f424c4c502ab60/eval/results/report.md#khách-nói-số-sau-khi-đã-nghe-tuyến)

</details>
