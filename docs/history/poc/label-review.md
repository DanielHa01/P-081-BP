# Duyệt nhãn text hybrid

> **Tài liệu lịch sử:** runtime POC/Hybrid đã xóa ngày 2026-11-19 theo yêu cầu người dùng. Các lệnh/code path bên dưới là lịch sử, không còn chạy trên cây hiện tại. Luồng hiện hành dùng Google STT/TTS + LLM; kết quả eval cũ không thay thế nghiệm thu luồng mới.

40 câu do assistant tự soạn, địa chỉ mẫu/giả; chưa có audio, chưa được người dùng duyệt. `label_status=proposed` được giữ nguyên. Bảng này phục vụ rà nhãn; development/evaluation đã chạy với trạng thái proposed, không phải gold được duyệt. Quyết định kiến trúc sau test thủ công không tự duyệt các nhãn này.

Cần kiểm tra ý định, slot có thật trong câu, giá trị null khi thiếu/mơ hồ, trường hợp sửa lời và decision answer/clarify. Nếu đồng ý hoặc muốn sửa, xác nhận danh sách với agent; không tự gọi cờ proposed là gold. Case evaluation không dùng để tinh chỉnh grammar/prompt.

| ID | Câu | Intent | Điểm đón | Điểm đến | Xe | Decision |
|---|---|---|---|---|---|---|
| hybrid-development-01 | Đặt xe máy từ số 12 đường Mẫu A đến số 34 đường Mẫu B | booking | số 12 đường Mẫu A | số 34 đường Mẫu B | motorbike | answer |
| hybrid-development-02 | Gọi ô tô từ số 44 phố Thử C tới số 56 phố Thử D | booking | số 44 phố Thử C | số 56 phố Thử D | car | answer |
| hybrid-development-03 | Đặt taxi từ số 67 đường Giả E đến số 89 đường Giả F | booking | số 67 đường Giả E | số 89 đường Giả F | car | answer |
| hybrid-development-04 | Tìm xe máy từ số 90 phố Mẫu G tới số 15 phố Mẫu H | booking | số 90 phố Mẫu G | số 15 phố Mẫu H | motorbike | answer |
| hybrid-development-05 | Tôi muốn đi từ bến Mẫu I đến cổng Mẫu J | booking | bến Mẫu I | cổng Mẫu J | null | clarify |
| hybrid-development-06 | Cho tôi đặt xe đến Big C | booking | null | Big C | null | clarify |
| hybrid-development-07 | A lô ạ bây giờ em muốn đặt xe từ hà nội ra hcm | booking | hà nội | hcm | null | clarify |
| hybrid-development-08 | Đến khu Thử K nhé, đón tôi ở cổng Thử L bằng taxi | booking | cổng Thử L | khu Thử K | car | answer |
| hybrid-development-09 | Đặt ô tô từ ga Mẫu M tới hồ Mẫu N, à không đổi đến hồ Mẫu O | booking | ga Mẫu M | hồ Mẫu O | car | clarify |
| hybrid-development-10 | Đặt xe từ cổng Mẫu P hoặc cổng Mẫu Q đến bến Mẫu R | booking | null | bến Mẫu R | null | clarify |
| hybrid-development-11 | Cho xe máy đón tôi tại công viên Thử S | booking | công viên Thử S | null | motorbike | clarify |
| hybrid-development-12 | Tới cổng Thử T bằng xe máy, điểm đón là bến Thử U | booking | bến Thử U | cổng Thử T | motorbike | answer |
| hybrid-development-13 | Taxi từ ga Thử V đến hồ Thử W giá bao nhiêu? | fare_inquiry | ga Thử V | hồ Thử W | car | answer |
| hybrid-development-14 | Từ bến Thử X tới chợ Thử Y đi xe máy hết bao nhiêu tiền? | fare_inquiry | bến Thử X | chợ Thử Y | motorbike | answer |
| hybrid-development-15 | Đi ô tô tới khu Thử Z từ ga Thử AA thì cước thế nào? | fare_inquiry | ga Thử AA | khu Thử Z | car | answer |
| hybrid-development-16 | Kiểm tra trạng thái chuyến xe giúp tôi | trip_lookup | null | null | null | answer |
| hybrid-development-17 | Xe đã đặt của em đang ở đâu vậy? | trip_lookup | null | null | null | answer |
| hybrid-development-18 | Tra cứu chuyến vừa đặt cho tôi | trip_lookup | null | null | null | answer |
| hybrid-development-19 | Dự báo thời tiết ngày mai ở Huế | out_of_scope | null | null | null | clarify |
| hybrid-development-20 | Đừng đặt xe từ Hà Nam đến Hải Dương | out_of_scope | null | null | null | clarify |
| hybrid-evaluation-01 | Thuê xe máy từ số 21 đường Thử BA đến số 43 đường Thử BB | booking | số 21 đường Thử BA | số 43 đường Thử BB | motorbike | answer |
| hybrid-evaluation-02 | Tìm taxi từ số 65 phố Giả BC tới số 87 phố Giả BD | booking | số 65 phố Giả BC | số 87 phố Giả BD | car | answer |
| hybrid-evaluation-03 | Gọi ô tô từ số 19 đường Mẫu BE đến số 31 đường Mẫu BF | booking | số 19 đường Mẫu BE | số 31 đường Mẫu BF | car | answer |
| hybrid-evaluation-04 | Đặt xe máy từ số 53 phố Thử BG tới số 75 phố Thử BH | booking | số 53 phố Thử BG | số 75 phố Thử BH | motorbike | answer |
| hybrid-evaluation-05 | Tôi cần đi từ khu Mẫu BI đến bến Mẫu BJ | booking | khu Mẫu BI | bến Mẫu BJ | null | clarify |
| hybrid-evaluation-06 | Đặt xe tới hồ Thử BK | booking | null | hồ Thử BK | null | clarify |
| hybrid-evaluation-07 | Anh cần một xe từ Huế vào Đà Nẵng | booking | Huế | Đà Nẵng | null | clarify |
| hybrid-evaluation-08 | Đón chị ở chợ Mẫu BL, đi tới ga Mẫu BM, xe máy nhé | booking | chợ Mẫu BL | ga Mẫu BM | motorbike | answer |
| hybrid-evaluation-09 | Gọi taxi từ bến Thử BN đến cổng Thử BO, nhầm, tới cổng Thử BP | booking | bến Thử BN | cổng Thử BP | car | clarify |
| hybrid-evaluation-10 | Đặt ô tô từ ga Thử BQ đến hồ Thử BR hay hồ Thử BS đều được | booking | ga Thử BQ | null | car | clarify |
| hybrid-evaluation-11 | Cần một xe máy đến đón tại bến Mẫu BT | booking | bến Mẫu BT | null | motorbike | clarify |
| hybrid-evaluation-12 | Điểm đến là cổng Mẫu BU, xuất phát ở chợ Mẫu BV bằng ô tô | booking | chợ Mẫu BV | cổng Mẫu BU | car | answer |
| hybrid-evaluation-13 | Tính cước taxi từ chợ Thử BW tới ga Thử BX giúp tôi | fare_inquiry | chợ Thử BW | ga Thử BX | car | answer |
| hybrid-evaluation-14 | Đi xe máy từ cổng Thử BY đến bến Thử BZ tốn bao nhiêu? | fare_inquiry | cổng Thử BY | bến Thử BZ | motorbike | answer |
| hybrid-evaluation-15 | Muốn biết giá ô tô tới hồ Mẫu CA từ ga Mẫu CB | fare_inquiry | ga Mẫu CB | hồ Mẫu CA | car | answer |
| hybrid-evaluation-16 | Chuyến xe tôi đã gọi được nhận chưa? | trip_lookup | null | null | null | answer |
| hybrid-evaluation-17 | Xem hộ trạng thái chuyến đặt lúc nãy | trip_lookup | null | null | null | answer |
| hybrid-evaluation-18 | Tài xế của chuyến tôi đặt đến nơi chưa? | trip_lookup | null | null | null | answer |
| hybrid-evaluation-19 | Mở nhạc cho tôi nghe | out_of_scope | null | null | null | clarify |
| hybrid-evaluation-20 | Tôi không muốn gọi xe đến Vũng Tàu nữa | out_of_scope | null | null | null | clarify |

Các cờ sửa lời/mơ hồ và số nhà chi tiết ở [manifest](../../../eval/datasets/poc/ride_booking_hybrid_text.jsonl). [Spec](spec.md) và [plan](plan.md) giữ điều kiện gate.
