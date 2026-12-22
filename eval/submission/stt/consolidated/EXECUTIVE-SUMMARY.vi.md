# Tóm tắt điều hành benchmark STT GSM-08

## Kết quả bổ sung trên tiếng nói thật

Trên **400 cặp tiếng nói thật mở rộng**, SyER của Chirp 3 là **7,41%**, của FP32 là **9,70%**. CER lần lượt là **5,36%** và **6,29%**. SyER FP32 trừ Chirp 3 là **+2,29 điểm phần trăm** (CI 95% **+1,47 đến +3,09**). CER FP32 trừ Chirp 3 là **+0,93 điểm phần trăm** (CI 90% **+0,35 đến +1,49**). Khoảng tin cậy giữ nguyên phân tầng và nhóm nguồn đã khóa. Nhóm GigaSpeech2 dựa trên mã đóng gói, chưa được xác minh thành nhóm nguồn ghi âm. Chỉ diễn giải các khoảng này có điều kiện theo cách phân nhóm đó. Đầu ra FP32 của 400 đoạn được lấy từ lần chạy local nạp audio nhanh đã lưu. Trong 85 đoạn tổng hợp có cả hai chế độ cấp audio, transcript FP32 trùng giữa hai chế độ trên cả 85 đoạn. Mốc thời gian của lần chạy nhanh chưa đủ điều kiện đối chiếu p95 với Chirp 3 streaming. Dữ liệu mới hỗ trợ so sánh nhận dạng theo cùng âm thanh và tham chiếu. Kết luận thay thế vẫn **INCONCLUSIVE** theo tiêu chí đã khóa. Chưa xác lập được suy luận theo các cụm nguồn đã xác minh, so sánh latency có pacing trên tiếng nói thật và đủ điều kiện reliability của cặp chính. Chưa có kết quả đối chiếu cho 15 đoạn tổng hợp có giọng người ở nền. Giữ Chirp 3 cho cấu hình GSM-08 hiện tại.

So sánh đầy đủ (kho gốc)

## Nội dung trước lần bổ sung

**Giữ Chirp 3 cho luồng hiện tại. Giữ VietNote FP32 để nghiên cứu tiếp. Kết luận thay thế STT là INCONCLUSIVE.**

| Bằng chứng | Kết quả có ý nghĩa quyết định |
|---|---|
| 100 clip GigaSpeech2 lịch sử dùng chung | SyER Chirp 3 / INT8 / FP32 lần lượt **9,68% / 11,77% / 10,71%**. FP32 trừ Chirp 3 là **+1,03 điểm**, CI 95% **[−2,77; +4,21]**, giao biên +3. FP32 có ít lỗi hơn INT8 trên cùng tập. |
| Hiệu chỉnh latency lịch sử | Sáu ca Chirp thiếu đoạn chuyển từ quy ước 0 ms sang **latency N/A**, vẫn tính trong SyER/CER của 100 clip. Trên cùng **94** clip, p95 **1.925 ms Chirp 3 và 740 ms FP32**, giảm **61,55%**. |
| 500 clip mở rộng chấm FP32 local | Trên **400 clip thật**, FP32 fast-feed đạt **SyER 9,70%, CER 6,29%**. Toàn panel đạt **9,98% / 6,31%**, 0/500 failed/empty quan sát. Có 24/400 cờ nội dung chưa phân loại trên tiếng nói thật. |
| 85 cặp TTS có pacing | Chirp 3 đạt **SyER 6,48% / CER 3,08%**, FP32 **13,37% / 6,56%**. Chirp giữ đúng **28/34** địa chỉ và **60/85** thực thể thiết yếu, so với **17/34** và **38/85** của FP32. |
| Latency và tài nguyên | Trên **81 cặp TTS** đủ timing ở cả hai arm, FP32 giảm p95 **27,69%**, từ **1.728 xuống 1.250 ms**. Cấu hình CPU local một stream có RTF gộp **0,2093**, p95 theo clip **0,3351**. Peak working set **651 MiB** được báo riêng, chưa có log đo RAM để đối soát độc lập. |

**Vì sao giữ Chirp 3.** Trên các cặp TTS đã đo, Chirp giữ đúng địa chỉ và thực thể nhiều hơn. FP32 có lợi thế latency, trong khi cận trên SyER lịch sử vẫn vượt biên sàng lọc. Đợt mở rộng có **415 clip chỉ chạy local** gồm 400 tiếng nói thật và 15 bản TTS có tiếng người ở nền. Vì vậy các tiêu chí ghép cặp trên tiếng nói thật và tiêu chí triển khai vẫn chưa xác định.

**Giới hạn cần giữ khi trình bày.** 100 clip lịch sử được dùng lại cho cả INT8 và FP32. Sáu final sớm đã xác nhận triệu chứng thiếu lời, còn nguyên nhân giữa transport và endpointing/decoder của dịch vụ chưa xác định. TTS dùng lời dự kiến và 45/50 câu sạch có khác biệt khi đối chiếu bằng ASR độc lập. Các lát nhiễu có mẫu nhỏ. Kết quả local chưa đo % CPU hay tải đồng thời.

[Báo cáo hợp nhất](../../../reports/stt-benchmark/STT-BENCHMARK-FINAL.vi.md) · [Bảng lịch sử](../followup-fp32/comparison.json) · Audit Chirp 3 (kho gốc) · [Tổng hợp mở rộng](../final-acceptance/saved-captures/owner-scoped-01/summary.json) · Nội dung trình bày (kho gốc)
