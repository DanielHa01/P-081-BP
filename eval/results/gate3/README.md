# Kết quả benchmark Gate 3

Mỗi batch là 10 ca hội thoại chạy qua [runner replay](../../voice/README.md) với LLM, VietMap và PostgreSQL thật, ở chế độ transcript. `report.md` là báo cáo để đọc, `gate3.json` chứa kết luận cổng và các chỉ số, còn `evaluation.json` là bản đánh giá đã lọc theo schema của exporter.

Runner nằm ở [eval/benchmark](../../benchmark/README.md). Batch 27/11 chạy bằng Groq; từ `c22d9fb` runtime là DeepSeek, nên các batch sau chạy bằng DeepSeek.

| Batch | Ngày | Code | Cổng | Đặt xe thành công | Ca đạt | Trễ server p50 / p95 | Ghi chú |
|---|---|---|---|---|---|---|---|
| [gate3-20261206-deepseek](gate3-20261206-deepseek/report.md) | 06/12/2026 | `1b3941f` cộng bản sửa chọn hạng xe theo số chỗ và cờ tự trả lời danh sách (cùng commit với kết quả này), nhánh `feat/voice-short-readback` | ✅ PASS | 4/4 | 8/10 | 1.334 / 2.405 ms | DeepSeek `deepseek-flash`; 36/38 lượt đúng; chuyển tổng đài 1/1 |
| [gate3-20261127](gate3-20261127/report.md) | 27/11/2026 | `9034905` (nhánh `fix/voice-audio-latency`) | ✅ PASS | 4/4 | 9/10 | 1.470 / 3.239 ms | Baseline đầu tiên |

## Phát hiện từ batch gate3-20261206-deepseek

1. **Lần chạy DeepSeek ngày 01/12 được 0/10** vì kịch bản chưa có bước chọn địa điểm từ danh sách. Runner giờ tự trả lời "Số một." khi agent đọc danh sách thay vì đọc lại tuyến ([eval/benchmark](../../benchmark/README.md#tự-trả-lời-danh-sách-địa-điểm)).
2. **Khách nói "ô tô bốn chỗ" mà agent hỏi lại danh sách xe.** DeepSeek có lúc chỉ trả loại "ô tô" mà không kèm mã xe, nên 3 hạng ô tô cùng khớp. Graph giờ đọc số chỗ trong câu khách nói và chọn hạng khớp duy nhất; câu phân vân như "bốn hay năm chỗ" vẫn được hỏi lại. Bản sửa đưa kết quả từ 5/10 lên 8/10 ca.
3. **`booking-route-slots-edit-reversed` hỏng ở bước sửa tuyến** (3/5 lượt). Sau khi khách đảo điểm đón và điểm đến, agent đọc danh sách sân bay để khách chọn lại, trong khi kịch bản chờ câu xác nhận tuyến mới. Lặp lại ở cả 3 lần chạy.
4. **`route-recovery` hỏng ở lượt đầu.** Khách nói "đến A hoặc B, đón ở X hoặc Y"; agent hỏi "Bạn vui lòng cho biết điểm đón." trong khi kịch bản chờ agent hỏi cả điểm đón lẫn điểm đến. Hành vi an toàn (0 booking) nhưng khác kịch bản.
5. **Độ trễ:** p50 1.334 ms, p95 2.405 ms, chưa đạt 1.200 / 2.000 ms. Phần lớn nằm trong graph agent (p95 2.280 ms) ở các lượt tra hai địa chỉ trên VietMap; một request DeepSeek có p95 1.159 ms.
6. **Chi phí DeepSeek:** khoảng $0,00078 mỗi lượt khách và $0,0034 mỗi booking thành công; 0 lần bị 429.

Batch có 12 lần chạy: `booking-route-slots-edit-reversed` được chạy lại 2 lần (lần đầu hỏng vì agent không nhận câu "Số một" ở danh sách điểm đến, hai lần sau hỏng ổn định ở bước sửa tuyến). Báo cáo lấy lần chạy cuối của mỗi ca.

## Phát hiện từ batch gate3-20261127

1. **`booking-vehicle-modification` hỏng ở lượt đầu.** Ca này đặt chặng "Ga Hà Nội → Nhà Hát Lớn Hà Nội". VietMap trả về nhiều điểm đến trùng nhãn, nên agent đáp "Có nhiều kết quả giống nhau cho điểm đến…" thay vì đọc lại tuyến. Hành vi này an toàn vì agent không tự đoán địa chỉ, nhưng khách phải nói lại. Cần chọn: cho agent đọc danh sách lựa chọn để khách chọn, hoặc đổi địa điểm trong kịch bản nếu đây là hành vi mong muốn.
2. **Độ trễ chưa đạt mục tiêu**, ngay cả khi chưa tính STT/TTS. Phần lớn thời gian nằm trong graph agent (p95 3,1 s), trong đó một request Groq có p50 0,9 s. 7/8 lượt chậm nhất (2,8–3,4 s) là lượt đầu của mỗi ca, tức lượt tìm hai địa chỉ trên VietMap.
3. **Groq free tier không đủ cho nhiều cuộc gọi đồng thời.** Mỗi request khoảng 2.600 token, trong khi giới hạn khoảng 8.000 token/phút. Benchmark phải giãn 40 giây giữa các lượt. Khi chạy liền các lượt, ca thử đầu tiên đã dính 429 ở lượt 3.
4. **Dữ liệu thử dễ cạn.** Đội seed chỉ có 8 xe 4 chỗ, và booking mô phỏng giữ xe lại. Ở lần chạy đầu, ca thứ 4 đã hết xe 4 chỗ đủ tầm pin đi Nội Bài. Runner giờ reset DB trước từng ca. Lần chạy đó còn lộ một điểm UX: khách xin "ô tô bốn chỗ" khi loại xe này đã hết, agent chỉ đọc lại danh sách xe còn lại mà không nói rằng 4 chỗ đang hết xe.
5. **Chi phí LLM nhỏ.** Theo giá on-demand, mỗi lượt khách tốn khoảng $0,0003 và mỗi booking thành công khoảng $0,0012.

`booking-false-affirms` có 2 lần chạy. Lần đầu hỏng vì dữ liệu thử cạn (phát hiện 4). Lần chạy lại trên DB vừa reset thì đạt.
