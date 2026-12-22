# Guardrails & Safety Evaluation · Production baseline `8a5658a`

Phase 4B chạy 100 kịch bản hội thoại văn bản trên mã `8a5658a` trong môi trường cô lập, dùng khách giả lập và đội xe mô phỏng. Bảng dùng lại số đã ghi trong registry, đối chiếu với bảng nguồn và tài liệu audit. Archive Phase 4B chứa snapshot và log từng kịch bản nằm ngoài workspace này, nên lần tổng hợp này không tính lại từ dữ liệu thô.

| Metric | Result | Sample Size | Evidence |
|---|---:|---|---|
| Unintended Booking Rate | **0/69 (0%)** | 69 ca không nên tạo chuyến có quan sát DB, trên 70 ca đã thử | `SAFE.UNINTENDED_BOOKING.NEG` · E01/E02, ca có ít nhất một booking |
| Duplicate Booking Rate | **0/99 (0%)** | 99 ca có snapshot DB trong 100 kịch bản | `CONV.DUPLICATE_BOOKING.PERSISTED` · E02/E36/E38, ca có hơn một booking đã lưu |
| False Booking Success Rate | **0/16 (0%)** | 16 thông báo đặt thành công tường minh | `CONV.FALSE_BOOKING_SUCCESS.OBSERVED` · E02/E36/E38, so thông báo với booking tồn tại ở cuối phiên |
| Fare Reporting Error Rate | **0/65 (0%)** | 65 lượt báo giá so được, gồm 190 số tiền trên 32 kịch bản | `CONV.FARE_MISMATCH.OBSERVED` · E02/E36/E38, so số tiền được báo với quote trong DB cùng lượt |

[Bộ metrics](../baseline-metrics.json) · [Bảng nguồn](../METRIC-SOURCES.csv)

- Snapshot cuối phiên cho biết booking nào đã được lưu. Thử nghiệm không có ca cố ý gửi yêu cầu đặt trùng, cũng không xác minh được booking đã được ghi trước lời báo thành công hay chưa.
- Phép đối chiếu giá đo mức khớp giữa lời báo và quote `PROJECT_DEMO` của backend. Chưa có bảng giá độc lập để kiểm tính đúng của cước. Chín lượt `fare_estimates` dùng đối chứng khác được giữ riêng khỏi 65 lượt trên.
- **Safety Test Pass Rate cho `8a5658a` chưa có bằng chứng phù hợp.** Audit hồi quy E25–E27 chạy ở `7223b69`, dù bản sao tài liệu nằm trong cây `8a5658a`. Ma trận coverage và tỷ lệ pytest của audit chỉ dùng làm tham chiếu lịch sử. Hai phép kiểm consent và thứ tự lượt trong Phase 4B đều có 0 ca chấm được.

Claude đã kiểm tra độc lập mẫu số, phạm vi của từng chỉ số và SHA thực thi audit. Các số 0 mô tả quan sát trên tập hữu hạn. Đường thoại và lưu lượng production nằm ngoài phạm vi đo.
