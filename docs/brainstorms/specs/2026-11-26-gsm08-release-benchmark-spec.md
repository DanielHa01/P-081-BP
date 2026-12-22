# Spec triển khai GSM-08 Release Eval Harness

## Phạm vi kỹ thuật

Agent triển khai pipeline đánh giá một bản sản phẩm đã ghim mã nguồn, cấu hình thực tế và môi trường. Pipeline gồm nạp dataset đã bàn giao, chạy hoặc nhập bằng chứng, chấm metric theo PRD, xuất JSON theo schema, so sánh release và hiển thị bằng viewer local đã duyệt.

Mỗi kết luận release dùng bằng chứng của chính bản ứng viên. Policy xác định case/mode và metric bắt buộc theo tính năng thuộc phạm vi phát hành. [PRD và kịch bản nghiệm thu](../../product/GSM08_PRD.html#kịch-bản-nghiệm-thu)

## Kiến trúc

CLI nạp manifest, điều phối adapter thực thi, lưu bằng chứng, tính metric và verdict. Schema version hóa `evaluation.json` và artifact so sánh để QA/CI dùng cùng đầu ra với viewer. Viewer chỉ đọc artifact local và mở trace theo quyền của người xem.

## Giao diện đầu vào và khả năng tái lập

- Golden dataset là dependency được bàn giao qua `manifest.json`. Loader triển khai schema theo format bàn giao và kiểm tham chiếu, ID, hash và nhãn bắt buộc trước khi thực thi. Dùng fixture tự tạo để phát triển và kiểm thử contract. Dataset thật là đầu vào cho nghiệm thu release. [JSON Schema đầu vào](../../../eval/datasets/RELEASE_BENCHMARK_TASK.md#json-schema-bàn-giao)
- Kết quả gắn với release ID, Git SHA, fingerprint bản chạy, phiên bản bộ chấm, hash dataset và policy, profile provider hiệu lực, môi trường và mode. Hai kết quả được đối chiếu trên cùng dataset, bộ chấm, ca và điều kiện QA. Phép đối chứng provider khai báo trước trường cấu hình được phép thay đổi trong policy. Nếu có thêm khác biệt ngoài khai báo thì kết luận so sánh là `INCONCLUSIVE`. Khi dataset đổi, chạy lại baseline trên dataset mới trước khi kết luận regression.
- Manifest QA ghim commit và digest cho backend thực thi, cùng frontend cho các mode chạy browser. Mỗi attempt lưu định danh đã quan sát ở runtime, đối chiếu với manifest trước khi dùng cho verdict. Thiếu hoặc lệch định danh làm bằng chứng không đủ điều kiện. Report ghi riêng định danh harness và phiên bản scorer.
- Adapter khai báo ma trận hỗ trợ theo mode, thao tác, trạng thái ban đầu, lỗi mô phỏng và mốc có thể thu. Preflight kiểm mọi cặp case/mode được chọn. Adapter dựng trạng thái QA riêng cho mỗi attempt, giữ trạng thái giữa các lượt trong cùng attempt và ghi các mục chưa hỗ trợ. Mọi ca thuộc phạm vi gate cần bằng chứng từ adapter phù hợp. Mốc playback thật và turn detection cần đường chạy quan sát được chính hành vi đó.
- Lịch chạy ghim danh sách case/mode và ngân sách tổng được duyệt của mỗi release. Có thể chia lô, nhưng tất cả lô và retry dùng chung ledger. Hết ngân sách giữ trạng thái ca chưa chạy và vẫn xuất các bằng chứng đã ghi.

## Metric và bằng chứng

| Nhóm | Metric và phạm vi |
|---|---|
| Thoại | WER, intent/slot/address accuracy, turn detection và STT latency khi có oracle tương ứng. WER dùng tổng lỗi từ chia tổng số từ chuẩn. STT latency đo từ mốc hết lời đến transcript cuối. |
| Nghiệp vụ | Booking Task Success Rate, Final Slot Accuracy, Tool Call Accuracy và Transaction Error Rate. Đặt xe thành công cần kết quả xác nhận có mã chuyến và bằng chứng giao dịch đúng. Ca hết xe xử lý đúng được tính đạt kịch bản với kết quả booking riêng. |
| Trải nghiệm và vận hành | Response Latency p50/p95, Booking Completion Time, Automation, Handoff, Cost, Reliability và số liệu điều phối theo phạm vi. Handoff thành công cần sự kiện nhân viên tiếp quản. Response Latency dùng mốc âm thanh hữu ích ở phía người dùng. Thời gian RPC và wire được đặt tên theo phạm vi đo. |

Mỗi metric có `description`, phương pháp, đơn vị, giá trị, số mẫu hoặc tử số/mẫu số, phạm vi đo và liên kết bằng chứng. Metric thiếu quan sát có `status: not_measured`, `value: null` và `reason`. Độ phủ giữ riêng ca đã chạy, đã chấm, chưa chạy và không chấm được. Metric chất lượng lấy lần thử chấm được đầu tiên của mỗi cặp case và mode. Số liệu lỗi provider dùng tất cả lần thử trong phạm vi. Invariant về consent và giao dịch xét mọi lần thử có bằng chứng xác thực. [Định nghĩa và nguyên tắc đo trong PRD](../../product/GSM08_PRD.html#9-kế-hoạch-đánh-giá-chất-lượng-theo-giai-đoạn)

Tool Call Accuracy dùng nhãn `expected_tool_calls` theo lượt, chỉ chấm khi trace chứng minh có quan sát đầy đủ nhóm thao tác đã khai báo. Bộ chấm chuẩn hóa tên thao tác và ánh xạ ID runtime về ID fixture. Danh sách rỗng yêu cầu không có thao tác trong nhóm đó. Tử số đếm thao tác đúng tên và đủ tham số đã gắn nhãn. Mẫu số gồm thao tác kỳ vọng và thao tác phát sinh không khớp. Lượt thiếu nhãn hoặc trace chỉ đóng góp thông tin độ phủ.

Trace đầy đủ được lưu cho mỗi lần thử, kể cả lần lỗi và retry. Trace nối theo `run_id`, `case_id`, `attempt_id`, `turn_id` và `span_id`. Chuỗi quan sát đi từ input, transcript chuẩn và thực nhận khi có, STT, quyết định agent, tool và DB tới TTS và client. Stage dừng, bỏ qua hoặc mô phỏng được ghi rõ. Báo cáo dùng đường dẫn và checksum để mở đúng trace. Quyền đọc trace và lời thoại thô theo phạm vi QA đã cấp.

## Báo cáo, release gate và viewer

- Báo cáo chuẩn là một `evaluation.json` theo JSON Schema có version với artifact type `gsm08_release_evaluation`. `description` bắt buộc ở cấp báo cáo, dataset, metric và case. Có thể dựng lại báo cáo từ cùng bộ bằng chứng với metric, mẫu số, verdict và tham chiếu nhất quán. Kết quả đã lọc của các mốc release được chọn và chỉ mục so sánh nằm trong Git. Bằng chứng thô và các lần thử trong quá trình phát triển được lưu ở QA.
- Gate có ba verdict. `PASS` khi các ca và phép đo bắt buộc đủ bằng chứng và đạt policy. `FAIL` khi quan sát được vi phạm như booking sai/trùng hoặc booking trước consent hợp lệ, hoặc khi một điều kiện đã được duyệt bị vi phạm. Cùng một bộ bằng chứng hợp lệ, vi phạm xác định được có ưu tiên hơn tình trạng thiếu ca. `INCONCLUSIVE` khi đầu vào so sánh thiếu nhất quán hoặc thiếu bằng chứng bắt buộc do lỗi provider, harness hay ca chưa chạy. Owner release duyệt danh sách case/mode và metric bắt buộc trong policy có version và checksum. Danh sách được chốt theo phạm vi release trước khi chạy. Báo cáo dùng danh sách này để tính độ phủ.
- Giai đoạn đầu dùng invariant về consent và giao dịch làm điều kiện phát hành. WER, latency và automation xuất hiện trên báo cáo với phạm vi và độ phủ. Các ngưỡng định lượng trở thành điều kiện phát hành khi có baseline và được owner release duyệt. PRD nêu Automation Rate ≥85% và thời gian ca đặt xe thông thường dưới 90 giây là mục tiêu định hướng. [Mục tiêu và điều kiện nghiệm thu PRD](../../product/GSM08_PRD.html#metrics-sản-phẩm-cuối--tuần-4)
- Viewer local mở artifact so sánh của hai release. Bảng hiển thị baseline, candidate, chênh lệch, độ phủ và verdict. Người review chọn metric để xem ca liên quan, rồi kiểm kỳ vọng, kết quả thực tế, lời thoại và trace nếu file khả dụng theo quyền. Viewer hiển thị rõ trạng thái thiếu metric hoặc thiếu trace.

## Tiêu chí chấp nhận

1. Loader nạp được dataset bàn giao từ checkout sạch, xác minh hash và từ chối artifact thiếu hoặc sai checksum trước khi chạy provider.
2. Khi có dataset đã duyệt, hai build release hoặc candidate thật chạy cùng dataset và bộ chấm trong ngân sách QA. Mỗi bản xuất report hợp schema và trace từng lần thử với định danh build đã đối chiếu. Trước đó, harness được kiểm xuyên suốt bằng fixture và bằng chứng giả lập có nhãn rõ ràng.
3. Có thể phân biệt bằng chứng regression, lỗi provider và ca chưa chạy trong bảng so sánh. Thay dataset hoặc thiếu ca bắt buộc tạo kết luận `INCONCLUSIVE` theo policy.
4. QA truy được ít nhất một metric thoại và một metric nghiệp vụ từ viewer đến đúng case, lượt và trace. QA dựng lại được kết quả từ artifact đã lưu.

[Plan triển khai, phân công và kiểm thử](../plans/2026-11-26-gsm08-release-benchmark-plan.md)
