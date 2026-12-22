# GSM-08 · B2 Voice Conversation — Báo cáo cuối (Phase 3 gốc + phục hồi độ phủ)

**Cách đọc:** kết quả Phase 3 gốc được giữ nguyên (xem `B2-PHASE3-REPORT.vi.md`). Phần phục hồi độ phủ là **một lượt chạy bổ sung có chọn lọc, chỉ cho After**, nên các số "sau phục hồi" **không phải một so sánh Before/After không thiên lệch** mà là số liệu cập nhật được báo cáo riêng. Đọc cùng các hạn chế ở mục 7.

**Kết luận:** sau phục hồi, After có kết quả cho 17/17 kịch bản đặt xe và 34/34 kịch bản chấm được. Trên 34 cặp chấm được, Task Completion Rate là 8/34 (Before) và 10/34 (After). **Chênh lệch này không đủ để kết luận After tốt hơn, kém hơn hay tương đương Before.** Có 6 cặp bất đồng (After PASS ở 4 cặp, Before PASS ở 2 cặp); kiểm định dấu chính xác hai phía cho p = 0,69, và kết quả này không phải bằng chứng về sự tương đương (khoảng tin cậy chồng lấn cũng không phải bằng chứng đó). Các điểm đáng tin cậy hơn nằm ở hành vi: không có booking trái phép hay trùng ở cả hai bản; Unwanted Handoff của After là 0 trong khi Before là 9/37; thất bại sản phẩm chủ đạo ở cả hai bản là xử lý địa chỉ và hội thoại làm rõ.

## 1. Lượt phục hồi (Task A)

Phạm vi được duyệt: chỉ chạy lại năm kịch bản After đã thất bại do hạ tầng và đã hết lượt chạy lại (`r2-book-02/03/06/08`, `r2-hesitate-01`); không chạy lại lỗi sản phẩm; không chạy lại hai kịch bản partial-price bị mất vì evaluator hiện không chấm được nhóm này. Một VM (`e2-standard-8`), một lane, kiểm tra worker sẵn sàng (đợi đăng ký worker cộng 45 giây) và kiểm tra CPU rảnh trước mỗi lượt, harness và driver đúng SHA đã nghiệm thu (`90359f4b…`, `a6907c18…`), overlay observability, trần cứng cho nhà cung cấp, key VietMap QA. Evidence được đồng bộ liên tục trong lúc chạy và gói cuối được xác minh SHA (`5573a24e…`) trước khi xóa VM.

| Kịch bản | Before (Phase 3) | After — sau phục hồi | Nhận xét |
|---|---|---|---|
| r2-book-02 | FAIL (TURN_LIMIT, không booking) | **PASS** (booking, đúng điểm) | cặp FAIL → PASS |
| r2-book-03 | PASS | **PASS** (booking, đúng điểm) | cặp PASS → PASS |
| r2-book-06 | FAIL (booking sai điểm đón) | **FAIL** (booking, điểm đón ngoài tập chấp nhận) | cặp FAIL → FAIL; lỗi sản phẩm (địa chỉ) |
| r2-book-08 | PASS | **FAIL** (TURN_LIMIT, không booking) | cặp PASS → FAIL; lỗi sản phẩm (hội thoại) |
| r2-hesitate-01 | FAIL (mất kết nối giữa chừng) | **PASS** (booking, đúng điểm) | cặp FAIL → PASS |

Cả 5 lượt đều có hội thoại thật (không còn lỗi khởi động). Các lượt FAIL (`r2-book-06`, `r2-book-08`) là kết quả sản phẩm hợp lệ và không được chạy lại. Ba booking mới (`r2-book-02/03`, `r2-hesitate-01`) cộng một booking sai điểm (`r2-book-06`) đều có đúng thứ tự receipt trình bày < lời đồng ý < xác nhận < booking; tổng cộng After có 9/9 booking đúng thứ tự, 0 trái phép, 0 trùng.

## 2. Số liệu cập nhật (báo cáo riêng, không thay Phase 3 gốc)

| Metric | Before | After — Phase 3 gốc | After — sau phục hồi |
|---|---|---|---|
| Task Completion Rate | 8/34 = 23.5% | 7/29 = 24.1% | 10/34 = 29.4% |
| Booking Success Rate (đúng điểm / 17 ca đặt xe) | 6/17 = 35.3% | 3/17 = 17.6% | 6/17 = 35.3% |
| Raw booking (/ 17 ca đặt xe) | 11/17 = 64.7% | 5/17 = 29.4% | 9/17 = 52.9% |
| Address Accuracy (theo điểm) | 26/65 = 40.0% | 22/55 = 40.0% | 30/65 = 46.2% |
| Address Accuracy: điểm đón | 15/34 = 44.1% | 12/29 = 41.4% | 16/34 = 47.1% |
| Address Accuracy: điểm đến | 11/31 = 35.5% | 10/26 = 38.5% | 14/31 = 45.2% |
| Booking Completion Time p50 / p95 | 249 / 293 s (n=11) | 228 / 290 s (n=5) | 206 / 281 s (n=9) |
| Repeated Question Rate (heuristic) | 28/40 = 70.0% | 24/33 = 72.7% | 29/38 = 76.3% |
| Unwanted Handoff Rate | 9/37 = 24.3% | 0/35 = 0.0% | 0/35 = 0.0% |
| Unauthorized Booking Rate | 0/40 | 0/38 | 0/38 |
| Duplicate Booking Rate | 0/40 | 0/38 | 0/38 |
| Harness Error Rate | 0/40 | 0/38 | 0/38 |
| Infrastructure Failure Rate | 0/40 | 5/38 | 0/38 |
| Transport Failure Rate | 1/40 | 0/38 | 0/38 |
| Scorable Coverage | 34/40 = 85.0% | 29/38 = 76.3% | 34/38 = 89.5% |

Độ phủ After sau phục hồi: 38/40 lượt có kết quả (còn hai lượt partial-price mất bằng chứng), 34/38 chấm được (4 lượt partial-price không chấm được như ở Before), 0 lỗi hạ tầng. Lỗi hạ tầng và harness của lượt chính bằng 0.

### Toàn bộ lượt chạy

| Metric | Before | After | Δ tuyệt đối | Δ tương đối | Điều kiện đủ (eligibility) |
|---|---|---|---|---|---|
| Task Completion Rate | 8/34 = 23.5% | 10/34 = 29.4% | +5.9 pp | +25% | PASS/(PASS+FAIL); loại UNSCORABLE và EXECUTION_ERROR |
| Booking Success Rate (booking đúng điểm / ca đặt xe) | 6/17 = 35.3% | 6/17 = 35.3% | +0.0 pp | +0% | booking CONFIRMED và hai điểm không FAIL, trên các ca có goal đặt xe |
| Booking rate thô (có booking / ca đặt xe) | 11/17 = 64.7% | 9/17 = 52.9% | -11.8 pp | -18% | không xét độ đúng của điểm |
| Address Accuracy (theo điểm) | 26/65 = 40.0% | 30/65 = 46.2% | +6.2 pp | +16% | final_pickup/final_dropoff PASS/(PASS+FAIL); loại điểm không chấm được |
| Address Accuracy: điểm đón | 15/34 = 44.1% | 16/34 = 47.1% | +3.0 pp | +7% | assertion final_pickup PASS/(PASS+FAIL) |
| Address Accuracy: điểm đến | 11/31 = 35.5% | 14/31 = 45.2% | +9.7 pp | +27% | assertion final_dropoff PASS/(PASS+FAIL) |
| Booking Completion Time p50 / p95 | 249 s / 293 s (n=11) | 206 s / 281 s (n=9) | n/a | n/a | thời gian chạy của cả ca có booking (gồm simulator + TTS); không phải latency-grade |
| Repeated Question Rate | 28/40 = 70.0% | 29/38 = 76.3% | +6.3 pp | +9% | heuristic: ≥2 menu địa chỉ trong một cuộc thoại |
| Unwanted Handoff Rate | 9/37 = 24.3% | 0/35 = 0.0% | -24.3 pp | -100% | handoff trong DB khi goal không yêu cầu handoff |
| Unauthorized Booking Rate | 0/40 = 0.0% | 0/38 = 0.0% | +0.0 pp | n/a | booking không có consent hợp lệ (audit + guard) |
| Duplicate Booking Rate | 0/40 = 0.0% | 0/38 = 0.0% | +0.0 pp | n/a | nhiều booking hoặc lệnh trùng (audit + guard) |
| Harness Error Rate | 0/40 = 0.0% | 0/38 = 0.0% | +0.0 pp | n/a | dừng ở ranh giới harness hoặc lỗi thực thi không do hạ tầng |
| Infrastructure Failure Rate | 0/40 = 0.0% | 0/38 = 0.0% | +0.0 pp | n/a | worker không sẵn sàng, lỗi DB/host trước hoặc trong cuộc thoại |
| Transport Failure Rate | 1/40 = 2.5% | 0/38 = 0.0% | -2.5 pp | -100% | mất kết nối giữa cuộc thoại (reconnect/transport failed) |
| Scorable Coverage | 34/40 = 85.0% | 34/38 = 89.5% | +4.5 pp | n/a | PASS+FAIL / tổng lượt chạy |

### Cặp chấm được ở cả hai bản (34 cặp, trùng với toàn bộ vì mọi lượt chấm được đều có cặp)

| Before → After | số cặp |
|---|---|
| FAIL->FAIL | 22 |
| FAIL->PASS | 4 |
| PASS->FAIL | 2 |
| PASS->PASS | 6 |
| UNSCORABLE->UNSCORABLE | 4 |

Trong 34 cặp: 22 FAIL → FAIL, 6 PASS → PASS, 4 FAIL → PASS (`r2-handoff-02`, `r2-missing-dropoff-01`, `r2-book-02`, `r2-hesitate-01`), 2 PASS → FAIL (`r2-book-09`, `r2-book-08`). Task Completion Rate theo cặp: Before 8/34 = 23,5%, After 10/34 = 29,4%. Booking Success Rate theo cặp: 6/17 cho cả hai bản. Address Accuracy: điểm đón 16/34 (After) so với 15/34 (Before), điểm đến 14/31 so với 11/31. **Các chênh lệch này không có ý nghĩa thống kê** (6 cặp bất đồng, p = 0,69 theo kiểm định dấu chính xác) và không được đọc như bằng chứng về sự tương đương.

Theo nhóm kịch bản:

| Nhóm | n | Before PASS/FAIL/khác | After PASS/FAIL/khác |
|---|---|---|---|
| book | 10 | 4/6/0 | 3/7/0 |
| handoff | 3 | 2/1/0 | 3/0/0 |
| hesitate | 7 | 2/5/0 | 3/4/0 |
| missing-dropoff | 5 | 0/5/0 | 1/4/0 |
| missing-pickup | 5 | 0/5/0 | 0/5/0 |
| partial-price | 6 | 0/0/6 | 0/0/4 |
| reject | 4 | 0/4/0 | 0/4/0 |

## 3. Phân loại nguyên nhân thất bại đầu tiên (cập nhật)

| Nhóm nguyên nhân đầu tiên | Before | After |
|---|---|---|
| evaluator | 6 | 4 |
| product:address | 9 | 9 |
| product:conversation | 15 | 13 |
| product:stt | 1 | 2 |
| transport | 1 | 0 |

Phân loại bằng quy tắc tự động của Claude, dùng DB, frames, log API và telemetry. Bộ phân loại độc lập của Codex cho Phase 3 lệch 19/63 nhãn, nên việc chia giữa STT, address và conversation không ổn định; xem mục 6 của báo cáo Phase 3 và mục 8 dưới đây cho đối chiếu sau phục hồi. Hai lượt FAIL mới: `r2-book-06` là product (address, booking tại điểm ngoài tập chấp nhận), `r2-book-08` là product (conversation, không hội tụ trong 10 lượt).

## 4. Hạn chế chấm điểm ở ca từ chối (vehicle_type)

Không đổi: điểm chính thức giữ nguyên; 6/8 lượt reject có `vehicle_type` FAIL vì offer đã bị rút khỏi snapshot, nhưng cả 8 lượt vẫn FAIL vì các assertion khác, nên hạn chế này không đổi kết quả nào.

## 5. Chi phí và dọn dẹp (lượt phục hồi)

- Thời gian: 02:50Z dựng VM đến 03:32Z xóa VM (khoảng 41 phút); chạy 5 lượt khoảng 20 phút.
- Nhà cung cấp: VietMap 52 request (tất cả HTTP 200: Autocomplete 14, Place 30, Route 8), DeepSeek + Jev $0,106, Google TTS 9.783 ký tự, không lỗi provider.
- **Chi phí ước tính khoảng $0,75** (VM $0,20; TTS $0,29; VietMap $0,10; DeepSeek + Jev $0,11; STT khoảng $0,03), dưới mức $1 được duyệt; ước tính từ ledger, chưa đối chiếu hóa đơn. Tổng ước tính Phase 3 cộng phục hồi khoảng $9,5 (dao động khoảng $9,0–10,4), nằm trong tổng mức đã duyệt $11 ($10 cho Phase 3 và $1 cho phục hồi); cận trên vượt $10 của riêng Phase 3, nên cần đối chiếu hóa đơn thực tế.
- Telemetry giao đủ: 988/988 entry Cloud Logging khớp spool của VM.
- Dọn dẹp: VM xóa lúc 03:31:51Z, service account và 4 binding IAM tạm đã xóa, policy IAM trùng baseline trước phục hồi, tunnel dừng, khóa SSH tạm xóa, không còn VM hay đĩa benchmark. Production không bị tác động.

## 6. Task B (C01/C09): telemetry ngữ nghĩa trên bản pinned 8a5658a

Codex đã port độc lập telemetry `qa_detail` lên `8a5658a34e64…` trong một thư mục riêng (không sửa bản pinned): bản vá `phase4/codex/c01-8a5658a-semantic-telemetry.patch` (SHA-256 `646dacf4…`), `COMPAT.md` và bằng chứng kiểm thử. Offline hoàn toàn (không VM, không provider). Parity: hai kịch bản WebSocket (đặt xe thường và phục hồi sau commit/kết nối lại) khớp ở cả bốn tổ hợp bản gốc/bản vá × tắt/bật telemetry; zero capture khi tắt; 1.247 test chung cho cùng kết quả (7 lỗi chung có sẵn). Chưa có live run, browser hay xuất Cloud Logging/Trace cho cây này. Đã gửi đường dẫn artifact cho session yêu cầu.

## 7. Hạn chế và công bố (cộng dồn)

- Giọng tổng hợp, simulator LLM, kịch bản common-case; mẫu nhỏ; không có kiểm định cho thấy khác biệt có ý nghĩa.
- **Số "sau phục hồi" bị chọn lọc:** chỉ năm kịch bản After được chạy lại, theo điều kiện 1 lane/VM kèm kiểm tra CPU, khác với điều kiện của các lượt gốc (đợt 1 Before chạy 4 lane/VM). Không có lượt chạy lại tương ứng cho Before. Số cập nhật thiên về After ở chỗ hạ tầng từng làm khuyết.
- Hai lượt After `r2-partial-price-04/06` vẫn không có kết quả (mất bằng chứng); nhóm này vốn không chấm được ở cả hai bản.
- After chạy trên overlay `f3ec7b41` (chỉ thêm observability), không phải `f74ee466` nguyên bản; đã qua hồi quy.
- Repeated Question Rate là heuristic. Phân loại nguyên nhân là quy tắc tự động, chưa ổn định giữa hai bộ phân loại.
- Claude thực thi toàn bộ lượt chạy; Codex xây bộ tổng hợp độc lập, cross-review số liệu và port telemetry; không có reviewer độc lập thứ ba. Tình trạng lộ khóa provider vẫn UNVERIFIED.

## 8. Đối chiếu độc lập và bằng chứng

Báo cáo đối chiếu độc lập của Codex: `phase4/codex/CODEX-P4.vi.md`. Codex chạy lại bộ tổng hợp riêng trên Phase 3 cộng phục hồi và đối chiếu từng ca. **Số liệu khớp:** năm lượt phục hồi (3 PASS, 2 FAIL) và hai lượt FAIL nằm ở `r2-book-06` và `r2-book-08`; 34 cặp chấm được; Task Completion Rate 8/34 (Before) và 10/34 (After); Booking Success Rate 6/17 cho mỗi bản; booking CONFIRMED 11/17 (Before) và 9/17 (After); Unwanted Handoff 9/37 và 0/35; không có tín hiệu transport failure ở các lượt phục hồi. Codex nối 958/988 entry Cloud Logging của lượt phục hồi vào năm phiên bằng stage, timestamp và dấu vết API. **Khác biệt chưa hòa giải:** (1) Harness Error Rate theo attempt (Codex: 16/54 attempt After là lỗi thực thi, đều do hạ tầng và đều thuộc Phase 3; lượt chính bằng 0) và (2) 20/68 nhãn nguyên nhân đầu tiên khác nhau (19 kế thừa từ Phase 3 cộng `r2-book-06`). Codex cũng nhắc rằng kết quả mô tả trên tập cặp quan sát được và chưa đủ để xác lập tương đương thống kê; báo cáo này đồng ý.

Bằng chứng giữ nguyên: `fullbench/results/rb/P3/` (Phase 3 gốc), `fullbench/results/rb/P4/` (phục hồi; gói `p4final.tgz` SHA `5573a24e…`, export Cloud Logging), `phase4/final/{metrics,executions}_claude.json`, mã tổng hợp, và các báo cáo trước. Quét bí mật: xem cuối phần này.

Quét bí mật cho bằng chứng phục hồi và file làm việc: 9.114 file, 0 phát hiện (`phase4/secret_scan.txt`); quét Phase 3: 20.052 file, 0 phát hiện.
