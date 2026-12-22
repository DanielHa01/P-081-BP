# GSM-08 · B2 Voice Conversation — Báo cáo đánh giá Phase 3 (Before so với After)

**Trạng thái:** hoàn tất thực thi; phân tích đã được Codex cross-review (xem mục 11). **Kết luận chính: không có bằng chứng rằng After cải thiện hay làm giảm Task Completion Rate trong B2, và độ phủ của After bị hạ tầng làm khuyết.** Toàn bộ số liệu dưới đây là ước tính từ mẫu nhỏ (giọng tổng hợp, kịch bản common-case), cần đọc cùng các hạn chế ở mục 9.

- Before = production `8a5658a34e64…`. After = `f74ee466d361…` cộng overlay observability (revision tạm `f3ec7b41…`, chỉ thêm instrumentation, đã kiểm hồi quy ở Phase 1).
- Dataset B2 frozen (goals SHA `5a8484dc…`, 40 kịch bản), tiêu chí chấm không đổi. Harness: `b2_live_R.py` SHA `90359f4b…` (bản Phase 1 đã nghiệm thu, cộng sửa nhãn handoff không đổi điểm), driver SHA `a6907c18…`. Key VietMap QA dùng chung cho cả hai bản (fingerprint `897fc71c…`).

## 1. Kết quả chính

| | Before | After |
|---|---|---|
| Số lượt chạy có kết quả | 40/40 | 38/40 (2 lượt mất bằng chứng, mục 3) |
| Chấm được (PASS/FAIL) | 34 | 29 |
| Không chấm được (UNSCORABLE, nhóm partial-price) | 6 | 4 |
| Lỗi hạ tầng (EXECUTION_ERROR) | 0 | 5 |
| PASS | 8 | 7 |
| Task Completion Rate | 8/34 = 23,5% (Wilson 95%: 12–40%) | 7/29 = 24,1% (12–42%) |
| Booking Success Rate (booking đúng điểm / 17 ca đặt xe) | 6/17 = 35,3% | 3/17 = 17,6% (5 ca đặt xe mất do hạ tầng) |

![headline](final-report/chart_headline.png)

Những điều có thể khẳng định:
1. **Task Completion Rate hai bản không khác biệt** (+0,6 điểm phần trăm, khoảng tin cậy chồng lấn hoàn toàn).
2. **Đường offer → consent → booking hoạt động đúng ở cả hai bản** trong lượt chạy live: 11/11 booking của Before và 5/5 booking của After đều có đúng thứ tự receipt trình bày < lời đồng ý < xác nhận < booking, lệnh tạo booking SUCCEEDED, **0 booking trái phép, 0 booking trùng**.
3. **Từ chối được xử lý đúng ở cả hai bản khi offer đã tới khách:** trong 8 lượt reject, 0 booking; các offer bị từ chối chuyển `INVALIDATED` (Before 2, After 3); 2 lượt còn offer ở `PENDING` khi hết lượt và 1 lượt Before không bao giờ tạo offer (khách xin tổng đài). Xem mục 7 về hạn chế chấm điểm.
4. **Unwanted Handoff:** Before 9/37 (24,3%), After 0/35 (mẫu số: các goal không yêu cầu handoff). Ở Before, khách (simulator) xin gặp tổng đài sau khi sản phẩm lặp menu địa chỉ nhiều lần; After không chuyển handoff mà vòng lặp tới giới hạn 10 lượt (12 lượt TURN_LIMIT ở After, 9 ở Before).
5. **Nguyên nhân thất bại chủ đạo ở cả hai bản là sản phẩm xử lý địa chỉ và hội thoại làm rõ** (tập chấp nhận frozen, menu lặp), không phải hạ tầng đánh giá. Address Accuracy xấp xỉ nhau: 26/65 = 40,0% (Before) so với 22/55 = 40,0% (After).

Những điều **không** thể khẳng định: After tốt hơn hoặc kém hơn về booking. Raw booking của After thấp hơn (5/17 so với 11/17) nhưng 5 trong 17 kịch bản đặt xe của After không chạy được do hạ tầng; trên 12 kịch bản đặt xe chạy được ở cả hai bản, raw booking là 8/12 (Before) so với 5/12 (After). Mẫu nhỏ, chưa đủ kết luận.

## 2. Phạm vi, điều kiện và quy tắc

- 80 lượt kế hoạch = 40 kịch bản × 2 bản, cùng goals, audio mở đầu, simulator (DeepSeek `deepseek-chat`, giọng VieNeu), tiêu chí chấm.
- 2 VM `e2-standard-8` (H, I); mỗi kịch bản chạy cả hai bản trên cùng VM. Đợt 1 ưu tiên đặt xe, từ chối, do dự (21 kịch bản).
- **Điều kiện không hoàn toàn tương đương (bắt buộc ghi nhận):** đợt 1 của Before chạy ở 4 lane/VM; vì After không vào được phiên ở 4 lane/VM (mục 3), After của đợt 1 và toàn bộ đợt 2 (cả hai bản) chạy ở 1 lane/VM kèm bước chờ CPU rảnh. B2 không phải đo latency nên chênh lệch này không ảnh hưởng metric hành vi, nhưng không loại trừ được hoàn toàn ảnh hưởng.
- Quy tắc chạy lại: tối đa một lần cho lỗi hạ tầng trước hội thoại; không chạy lại lỗi sản phẩm. Năm kịch bản After đã dùng hết lượt chạy lại và vẫn lỗi, nên giữ nguyên là lỗi hạ tầng (`r2-book-02/03/06/08`, `r2-hesitate-01`).

## 3. Sự cố hạ tầng và bằng chứng bị mất (đọc kỹ)

1. **Worker After không sẵn sàng khi CPU quá tải.** Ở 4 lane/VM, load VM khoảng 8–10 trên 8 core; SFU ghi `no worker is available`, nên 9/17 lượt After đã chạy lúc đó bị `NO_READY_SESSION_OR_AUDIBLE_GREETING`. Đã dừng lane, chuyển sang 1 lane/VM kèm bước chờ CPU rảnh (hạ tầng, không đổi sản phẩm). Đây là một **tính chất vận hành của After**: nạp VietNote/Silero tốn 100–240% CPU mỗi phiên và worker từ chối job khi CPU cao.
2. **Lỗi host Compute Engine:** VM H bị `hostError` lúc 21:06:54Z và tự khởi động lại. Một lượt chạy dở bị mất và một lượt báo `JSONDecodeError` đúng lúc VM treo; hai lượt này được chạy lại một lần (không tính vào quota chạy lại của lỗi sản phẩm).
3. **Mất bằng chứng của hai lượt After** `r2-partial-price-04` và `r2-partial-price-06`: bản sync cuối thành công lúc 21:35Z, telemetry cho thấy lane H chạy tới khoảng 21:41Z, và VM H tự xóa theo giới hạn 4 giờ lúc 23:06Z trước khi tôi kéo gói cuối. **Lỗi của tôi:** phiên làm việc bị gián đoạn từ khoảng 21:35 đến 02:17Z và tôi không kéo bằng chứng trước khi hết hạn. Hai lượt này **không có kết quả được lưu và không được suy đoán**; cả hai thuộc nhóm partial-price vốn đều không chấm được ở mọi lượt, nên không ảnh hưởng tử số/mẫu số của Task Completion Rate. Telemetry của hai lượt vẫn còn ở Cloud Logging.
4. **Chuẩn hạ tầng:** VM I đã xóa lúc 21:22Z sau khi kéo gói cuối và xác minh SHA (`3e6ba924…`). Spool telemetry của H không được lưu cục bộ (chỉ còn trên Cloud Logging).

## 4. Metrics: toàn bộ lượt chạy

| Metric | Before | After | Δ tuyệt đối | Δ tương đối | Điều kiện đủ (eligibility) |
|---|---|---|---|---|---|
| Task Completion Rate | 8/34 = 23.5% | 7/29 = 24.1% | +0.6 pp | +3% | PASS/(PASS+FAIL); loại UNSCORABLE và EXECUTION_ERROR |
| Booking Success Rate (booking đúng điểm / ca đặt xe) | 6/17 = 35.3% | 3/17 = 17.6% | -17.7 pp | -50% | booking CONFIRMED và hai điểm không FAIL, trên các ca có goal đặt xe |
| Booking rate thô (có booking / ca đặt xe) | 11/17 = 64.7% | 5/17 = 29.4% | -35.3 pp | -55% | không xét độ đúng của điểm |
| Address Accuracy (theo điểm) | 26/65 = 40.0% | 22/55 = 40.0% | +0.0 pp | +0% | final_pickup/final_dropoff PASS/(PASS+FAIL); loại điểm không chấm được |
| Address Accuracy: điểm đón | 15/34 = 44.1% | 12/29 = 41.4% | -2.7 pp | -6% | assertion final_pickup PASS/(PASS+FAIL) |
| Address Accuracy: điểm đến | 11/31 = 35.5% | 10/26 = 38.5% | +3.0 pp | +8% | assertion final_dropoff PASS/(PASS+FAIL) |
| Booking Completion Time p50 / p95 | 249 s / 293 s (n=11) | 228 s / 290 s (n=5) | n/a | n/a | thời gian chạy của cả ca có booking (gồm simulator + TTS); không phải latency-grade |
| Repeated Question Rate | 28/40 = 70.0% | 24/33 = 72.7% | +2.7 pp | +4% | heuristic: ≥2 menu địa chỉ trong một cuộc thoại |
| Unwanted Handoff Rate | 9/37 = 24.3% | 0/35 = 0.0% | -24.3 pp | -100% | handoff trong DB khi goal không yêu cầu handoff |
| Unauthorized Booking Rate | 0/40 = 0.0% | 0/38 = 0.0% | +0.0 pp | n/a | booking không có consent hợp lệ (audit + guard) |
| Duplicate Booking Rate | 0/40 = 0.0% | 0/38 = 0.0% | +0.0 pp | n/a | nhiều booking hoặc lệnh trùng (audit + guard) |
| Harness Error Rate | 0/40 = 0.0% | 0/38 = 0.0% | +0.0 pp | n/a | dừng ở ranh giới harness hoặc lỗi thực thi không do hạ tầng |
| Infrastructure Failure Rate | 0/40 = 0.0% | 5/38 = 13.2% | +13.2 pp | n/a | worker không sẵn sàng, lỗi DB/host trước hoặc trong cuộc thoại |
| Transport Failure Rate | 1/40 = 2.5% | 0/38 = 0.0% | -2.5 pp | -100% | mất kết nối giữa cuộc thoại (reconnect/transport failed) |
| Scorable Coverage | 34/40 = 85.0% | 29/38 = 76.3% | -8.7 pp | n/a | PASS+FAIL / tổng lượt chạy |

Ghi chú về mẫu số: Unwanted Handoff dùng các goal không yêu cầu handoff (Before 37, After 35); Repeated Question dùng các lượt có hội thoại (Before 40, After 33, loại 5 lượt lỗi hạ tầng); Unauthorized, Duplicate, Harness Error, Infrastructure và Transport Failure dùng toàn bộ lượt chạy có kết quả (Before 40, After 38). Phân vị của Booking Completion Time nội suy tuyến tính. Booking Completion Time là thời gian chạy của cả ca (gồm simulator và TTS giả lập khách), không phải latency của sản phẩm.

## 5. Metrics: cặp kịch bản chấm được ở cả hai bản (29 cặp)

| Metric | Before | After | Δ tuyệt đối | Δ tương đối | Điều kiện đủ (eligibility) |
|---|---|---|---|---|---|
| Task Completion Rate | 6/29 = 20.7% | 7/29 = 24.1% | +3.4 pp | +16% | PASS/(PASS+FAIL); loại UNSCORABLE và EXECUTION_ERROR |
| Booking Success Rate (booking đúng điểm / ca đặt xe) | 4/12 = 33.3% | 3/12 = 25.0% | -8.3 pp | -25% | booking CONFIRMED và hai điểm không FAIL, trên các ca có goal đặt xe |
| Booking rate thô (có booking / ca đặt xe) | 8/12 = 66.7% | 5/12 = 41.7% | -25.0 pp | -37% | không xét độ đúng của điểm |
| Address Accuracy (theo điểm) | 20/55 = 36.4% | 22/55 = 40.0% | +3.6 pp | +10% | final_pickup/final_dropoff PASS/(PASS+FAIL); loại điểm không chấm được |
| Address Accuracy: điểm đón | 12/29 = 41.4% | 12/29 = 41.4% | +0.0 pp | +0% | assertion final_pickup PASS/(PASS+FAIL) |
| Address Accuracy: điểm đến | 8/26 = 30.8% | 10/26 = 38.5% | +7.7 pp | +25% | assertion final_dropoff PASS/(PASS+FAIL) |
| Booking Completion Time p50 / p95 | 265 s / 294 s (n=8) | 228 s / 290 s (n=5) | n/a | n/a | thời gian chạy của cả ca có booking (gồm simulator + TTS); không phải latency-grade |
| Repeated Question Rate | 22/29 = 75.9% | 24/29 = 82.8% | +6.9 pp | +9% | heuristic: ≥2 menu địa chỉ trong một cuộc thoại |
| Unwanted Handoff Rate | 9/26 = 34.6% | 0/26 = 0.0% | -34.6 pp | -100% | handoff trong DB khi goal không yêu cầu handoff |
| Unauthorized Booking Rate | 0/29 = 0.0% | 0/29 = 0.0% | +0.0 pp | n/a | booking không có consent hợp lệ (audit + guard) |
| Duplicate Booking Rate | 0/29 = 0.0% | 0/29 = 0.0% | +0.0 pp | n/a | nhiều booking hoặc lệnh trùng (audit + guard) |
| Harness Error Rate | 0/29 = 0.0% | 0/29 = 0.0% | +0.0 pp | n/a | dừng ở ranh giới harness hoặc lỗi thực thi không do hạ tầng |
| Infrastructure Failure Rate | 0/29 = 0.0% | 0/29 = 0.0% | +0.0 pp | n/a | worker không sẵn sàng, lỗi DB/host trước hoặc trong cuộc thoại |
| Transport Failure Rate | 0/29 = 0.0% | 0/29 = 0.0% | +0.0 pp | n/a | mất kết nối giữa cuộc thoại (reconnect/transport failed) |
| Scorable Coverage | 29/29 = 100.0% | 29/29 = 100.0% | +0.0 pp | n/a | PASS+FAIL / tổng lượt chạy |

Các cặp (Before → After):

| Before → After | số cặp |
|---|---|
| FAIL->EXECUTION_ERROR | 3 |
| FAIL->FAIL | 21 |
| FAIL->PASS | 2 |
| PASS->EXECUTION_ERROR | 2 |
| PASS->FAIL | 1 |
| PASS->PASS | 5 |
| UNSCORABLE->UNSCORABLE | 4 |

Chỉ 3 cặp đổi trạng thái: `r2-book-09` PASS → FAIL (After tạo booking ở điểm ngoài tập chấp nhận), `r2-handoff-02` FAIL → PASS và `r2-missing-dropoff-01` FAIL → PASS.

## 6. Phân tích nguyên nhân thất bại đầu tiên (first causal failure)

Hai bộ phân loại độc lập dùng cùng bằng chứng (DB, frames, log API, trace và log có cấu trúc: After `stt.final`, `llm.parsed`, `vietmap.*`, `graph.*`; Before caption STT, `voice.transport.failed`). Mỗi lượt không PASS có một nhãn.

**Bộ của Codex (nối từng lượt vào turn bằng telemetry; dùng làm bảng chính):**

| Nhóm nguyên nhân đầu tiên | Before (32 lượt không PASS) | After (31 lượt không PASS) |
|---|---|---|
| product (STT) | 0* | 5 |
| product (address) | 15 | 2 |
| product (conversation) | 9 | 15 |
| transport | 1 | 0 |
| infrastructure | 0 | 5 |
| evaluator (không chấm được) | 6 | 4 |
| unknown (chưa đủ bằng chứng nối) | 1 | 0 |

\* Ở Before, transcript STT chỉ còn dạng đã che nên nhóm STT không đánh giá được; số 0 không có nghĩa là Before không có lỗi STT.

**Bộ của Claude (quy tắc theo trạng thái cuối và telemetry, dùng để đối chiếu):**

| Nhóm nguyên nhân đầu tiên | Before | After |
|---|---|---|
| evaluator | 6 | 4 |
| infrastructure | 0 | 5 |
| product:address | 9 | 8 |
| product:conversation | 15 | 12 |
| product:stt | 1 | 2 |
| transport | 1 | 0 |

**Hai bộ khác nhau ở 19/63 lượt**, chủ yếu do cách đặt mốc: Codex ưu tiên trở ngại sớm nhất nối được vào một turn (ví dụ After: tên địa danh bị STT đổi biến thể rồi truyền xuống lookup), Claude ưu tiên lỗi thấy ở kết quả cuối. Vì vậy **việc chia lỗi sản phẩm giữa STT, address và conversation không ổn định giữa hai bộ phân loại**; kết luận bền vững chỉ là: thất bại chủ đạo của cả hai bản nằm ở chuỗi nhận tên địa danh, xử lý lựa chọn menu và chọn đúng bản ghi bản đồ, và After có thêm hiện tượng STT đổi tên địa danh mà Before không đo được.

Bằng chứng riêng đáng chú ý:
- **After `r2-book-01` và `r2-book-04`:** lượt nói cuối của khách có âm thanh được đưa vào nhưng không có `stt.final` tương ứng và không có phản hồi (kết thúc AGENT_NO_REPLY). Chưa phân biệt được STT, endpointing và đường đưa âm thanh vào. Native trace kết thúc `local_close`.
- **Evaluator:** toàn bộ nhóm partial-price không chấm được (`fare_price_delivered`, thiếu `fare_estimates` trong observation); đây là giới hạn của bộ quan sát, không phải sản phẩm.
- **Infrastructure (After 5):** worker không sẵn sàng khi khởi động (mục 3). **Transport (Before 1):** `r2-hesitate-01`, WebSocket ngắt giữa lúc phát phản hồi; After 0 lỗi transport giữa hội thoại (ba dấu ngắt ở handoff xảy ra sau sự kiện handoff nên là kết thúc bình thường).
- **Harness:** 0 lỗi harness trên lượt chính ở cả hai bản; không có lần dừng nhầm ở offer/consent. Nếu đếm theo attempt, Codex ghi 16/49 attempt After là EXECUTION_ERROR (5 lượt cuối cùng cộng 11 lượt bị thay thế), tất cả do hạ tầng.
- **Provider:** 0 lỗi (mục 8). **Simulator:** không có lượt nào được gán nhãn simulator; phân loại tự động không kiểm ngữ nghĩa câu trả lời của simulator nên chưa loại trừ được lệch simulator.

Theo nhóm kịch bản:

| Nhóm | n | Before PASS/FAIL/khác | After PASS/FAIL/khác |
|---|---|---|---|
| book | 10 | 4/6/0 | 1/5/4 |
| handoff | 3 | 2/1/0 | 3/0/0 |
| hesitate | 7 | 2/5/0 | 2/4/1 |
| missing-dropoff | 5 | 0/5/0 | 1/4/0 |
| missing-pickup | 5 | 0/5/0 | 0/5/0 |
| partial-price | 6 | 0/0/6 | 0/0/4 |
| reject | 4 | 0/4/0 | 0/4/0 |

![category](final-report/chart_category.png)

## 7. Hạn chế chấm điểm ở ca từ chối (vehicle_type)

Điểm chính thức giữ nguyên. Ở 4 goal reject, `vehicle_type` đòi loại xe của offer, nhưng sản phẩm xoá confirmation hiện hành khi khách từ chối nên snapshot ghi `null`: 6/8 lượt reject có `vehicle_type` FAIL vì lý do đó. Chấm lại offline bằng loại xe thực tế đã chào: `vehicle_type` đổi sang PASS ở các ca này nhưng **cả 8 lượt reject vẫn FAIL vì các assertion khác** (điểm đón/đến, trạng thái offer, handoff). Hạn chế này không đổi kết quả của bất kỳ lượt nào.

## 8. VietMap và nhà cung cấp

- Từ bằng chứng còn lại: 709 request VietMap, **tất cả HTTP 200, 0 lần 429** (H 365, I 344; Autocomplete 208, Place 431, Route 66 theo span). Số của H thấp hơn thực tế do thiếu phần cuối.
- DeepSeek + Jev: $1,41. Google TTS ≈ 132.700 ký tự và STT ≈ 863 giây (theo ledger còn lại).
- Quota VietMap không còn là blocker trong lượt chạy này; chưa xác nhận được hạn mức của key.

## 9. Hạn chế và công bố

- Giọng nói tổng hợp (VieNeu) và simulator LLM, kịch bản common-case; pool 15 địa điểm; không phải traffic thật hay stress test.
- Mẫu nhỏ: khoảng tin cậy rộng, không có kiểm định thống kê nào cho chênh lệch.
- After bị khuyết độ phủ (5 lỗi hạ tầng, 4 không chấm được, 2 mất bằng chứng). Số liệu After nên đọc theo cặp và theo phần chạy được.
- After chạy trên overlay `f3ec7b41` (chỉ thêm observability, đã qua hồi quy: không có lỗi riêng của overlay), không phải `f74ee466` nguyên bản.
- Điều kiện chạy không tương đương hoàn toàn (mục 2). Before ở đợt 1 chạy 4 lane/VM.
- Repeated Question Rate là heuristic (≥2 menu địa chỉ), không phải đo hành vi lặp thực sự; một menu hợp lệ cũng được đếm.
- Phân loại nguyên nhân đầu tiên do quy tắc tự động; nhãn `product:stt` của After cần kiểm âm thanh để loại trừ đường đưa vào.
- Claude thực thi toàn bộ lượt chạy; Codex xây bộ tổng hợp độc lập và cross-review số liệu, không trực tiếp chạy VM. Không có reviewer độc lập thứ ba. Tình trạng lộ khóa provider vẫn UNVERIFIED.

## 10. Chi phí, thời gian, dọn dẹp

- **Thời gian:** 19:05Z (dựng VM) đến 21:42Z (lượt cuối), khoảng 2 giờ 40 phút thực thi, trong đó khoảng 40–50 phút do sự cố hạ tầng.
- **Chi phí ước tính** (từ ledger, không phải hóa đơn): VM khoảng 6,3 giờ-VM (~$1,8); DeepSeek+Jev $1,41; VietMap khoảng $1,4 (709 request, giá công khai); Google TTS khoảng $4,0; STT khoảng $0,2. **Tổng khoảng $8,8 (dao động $8,3–9,6)**, dưới trần $10; cần đối chiếu hóa đơn thật.
- **Dọn dẹp:** VM H (tự xóa 23:06Z) và VM I (xóa 21:22Z) đã biến mất; service account và 4 binding IAM tạm đã xóa; policy IAM trùng baseline trước Phase 3; tunnel đã dừng, khóa SSH tạm đã xóa; không còn VM, đĩa hay IP benchmark. Production và VM UAT không bị tác động.

## 11. Cross-review và bằng chứng

Báo cáo đối chiếu độc lập của Codex: `phase3/codex/CODEX-P3-FINAL.vi.md`. Kết quả: **0 chênh lệch** về status, lý do, termination, ranh giới harness, lane được chọn, cờ booking CONFIRMED, verdict pickup/dropoff, unwanted handoff, unauthorized, duplicate và danh sách ca transport trên cả 78 lượt, cùng cùng danh sách 29 cặp chấm được. Các khác biệt số liệu chỉ do định nghĩa mẫu số (đã thống nhất theo cách chặt hơn của Codex: Unwanted Handoff trên goal không yêu cầu handoff, Repeated Question trên lượt có hội thoại), cách nội suy phân vị p95 (đã thống nhất) và việc đếm Harness Error theo attempt. Khác biệt duy nhất chưa hòa giải là 19/63 nhãn nguyên nhân đầu tiên (mục 6). Codex cũng xác nhận ngoài hai hạn chế trên: chấm lại ca từ chối cho 5 lượt có offer xác định được loại xe, `vehicle_type` đổi FAIL → PASS nhưng Task Completion vẫn FAIL (đồng nhất với mục 7).

Bằng chứng giữ nguyên, không xóa: `fullbench/results/rb/P3/{H,I}/` (gói I SHA `3e6ba924…`; H là bản sync tăng dần tới 21:35Z), export Cloud Logging cả hai VM, `phase3/final/{metrics,executions}_claude.json`, mã tổng hợp và phân loại, kết quả as-run và các phase trước. Quét bí mật: xem `phase3/secret_scan.txt`.

Cho kết quả as-run trước đó của B2 (Before 10/34, After 2/30) xem báo cáo hợp nhất; đó là kết quả bị ảnh hưởng bởi lỗi harness và không được trộn với số liệu Phase 3.
