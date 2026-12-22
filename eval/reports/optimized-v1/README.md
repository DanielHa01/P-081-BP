# GSM-08 · Đánh giá Optimize V1

Thử nghiệm tối ưu với VietNote FP32 và Aoede streaming. Các phép đo và đánh đổi giữ nguyên theo cấu hình QA, tách khỏi Native LiveKit với ChunkFormer và VieNeu-TTS trên production.

- [HTML tiếng Việt, có hình nhúng](GSM08-OPTIMIZATION.vi.html) · [Markdown xem trực tiếp trên GitHub](GSM08-OPTIMIZATION.vi.md)
- [Số liệu theo phép đo](consolidated-metrics.csv) · [Đối chiếu 182 chỉ số của Production Baseline](baseline-metric-mapping.csv)
- [13 hình SVG, PDF và PNG](figures/production-template/) · [Ấn bản Production Baseline](../production-baseline/README.md)

Optimize V1 là mốc LiveKit với VietNote và Aoede. [Optimize V2](../optimized-v2/README.md) có hồ sơ và cohort riêng. Tình trạng triển khai được đối chiếu tại [kiến trúc hiệu lực](../../../docs/architecture/effective-production-architecture.md#10-từ-optimize-v1-đến-production-và-phần-chờ-duyệt).

Tải HTML và mở bằng trình duyệt để xem báo cáo với mục lục, thẻ KPI, biểu đồ và phụ lục mở rộng. Mã nguồn Before được ghim ở `8a5658a` và Optimized V1 ở [`f74ee466`](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/commit/f74ee466d361a0271eef795a3419fc91a5a8cf6d). Báo cáo mô tả cấu hình thực sự được đo ở từng bài thử.

## Kết quả chính

- **Tốc độ phản hồi.** E2E Response Latency p50 giảm từ 8,750 xuống 4,269 giây (−51,2%) trên 40 cặp phát ngôn đặt xe tổng hợp. Đây là kết quả của cả cấu hình.
- **Nhận dạng và chốt lượt.** SyER tăng từ 7,46% lên 10,08% trên 585 đoạn; tỷ lệ chốt sớm tăng từ 5/40 lên 21/40 trong bài thử endpointing.
- **Hội thoại thoại sau phục hồi.** Task Completion Rate 8/34 → 10/34; chuyến xác nhận đúng hai địa chỉ 6/17 → 6/17; số chuyến tạo được 11/17 → 9/17. Address Accuracy 26/65 → 30/65; Unwanted Handoff Rate 9/37 → 0/35. Cả chín chuyến After có đúng trình tự đồng ý và xác nhận. Không quan sát thấy chuyến trái phép hoặc trùng.
- **Chi phí.** Chi phí B1 ước tính trên mỗi phút audio khách tăng 19,5% khi tính lời chào. Phạm vi này khác mẫu số phút hội thoại của Production Baseline.

Phase 3 gốc được giữ trong phụ lục. Chỉ năm ca After bị chặn do hạ tầng được chạy lại và điều kiện chạy bổ sung khác với lượt gốc; hai ca hỏi giá từng phần vẫn thiếu kết quả. Kiểm định dấu chính xác hai phía p = 0,69, chưa xác lập ưu thế hay tương đương. Phép thử Chirp 2 Streaming theo lịch sử của mốc này chưa có kết quả đã xác minh.

Trong các bảng nguồn, `repo:` là đường dẫn từ gốc repo, `archive:` là locator bằng chứng trong kho nội bộ. CSV chỉ gồm số liệu tổng hợp, phạm vi đo, trạng thái và vị trí bằng chứng.
