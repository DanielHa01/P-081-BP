# Backend — hoàn thiện API/DB và điểm tích hợp voice

Mã hiện hành định nghĩa REST 1.16.0 và chuỗi migration 001–021. Native LiveKit dùng hợp đồng riêng cho phiên thoại, media và biên nhận phát. Các mốc dưới đây ghi theo lần thiết kế hoặc triển khai. [Điểm tích hợp REST](backend-catalog/INTEGRATION.md) · [Schema hiện hành](../database/DATABASE.md) · [Bàn giao backend](BE_HANDOFF.md)

Các API hồ sơ, hủy chuyến, tuyến hành khách và đường xe đến đón đều đọc danh tính đã xác thực. Migration 018 lưu vị trí xe trong cùng giao dịch phân xe. [Các thao tác sau khi đăng nhập](backend-catalog/INTEGRATION.md#hồ-sơ-và-chuyến-đã-đặt)

> **Quyết định MVP · 18/11/2026.** Booking mới trả mã và CONFIRMED ngay trong phản hồi xác nhận sau khi kiểm lại xe. Worker chỉ xử lý booking pending từ bản cũ. [Luồng được Quốc duyệt](MVP_FLOW.md).

REST 1.14.0 hỗ trợ nhân viên chốt tuyến và tạo booking cho khách trong ca được giao. Mỗi thao tác yêu cầu đã nghe khách đồng ý với đúng nội dung đang hiển thị. Giao dịch ghi audit `OPERATOR_VERBAL`, allocation mô phỏng và booking theo customer ID của ca. [Hợp đồng REST](../contracts/apicontract.md#delta-1140--nhân-viên-ghi-nhận-khách-đồng-ý-qua-lời-nói) · [Quy tắc nghiệp vụ](business-logic.md)

<a id="backlog-backend"></a>
## Tính năng backend đề xuất sau review desktop · 19/11/2026

Mốc ban đầu ngày 19/11 dùng OpenAPI 1.4.0 và catalog 20 use case. Đối chiếu ngày 25/11 dùng REST 1.11.0. Các dòng 1, 6, 7 ghi rõ phạm vi đã triển khai. [OpenAPI](../contracts/reference/openapi.json) · [Bàn giao backend](BE_HANDOFF.md)

| Thứ tự / màn / UC | Backend đang cung cấp | Phần cần chốt với FE và tiêu chí nghiệm thu |
|---|---|---|
| 1 · O1 mở lại ca của tôi · UC-16 | Đã có GET `/operator/handoffs/assigned` phân trang theo CLAIMED hoặc RESOLVED của nhân viên hiện tại. | Chromium với hai tài khoản và PostgreSQL đã kiểm mở lại đúng O2 sau khi đóng tab hoặc đăng nhập lại, lịch sử theo người xử lý và cách ly dữ liệu. |
| 2 · H1/O2 hiểu lý do chuyển · UC-15/16 | Handoff có reason, missing slots, revision, route và tham chiếu quote/booking tùy quyền; summary hiện dùng câu chung. | Dựng ngữ cảnh tiếng Việt từ snapshot thực: khách muốn gì nếu đã biết, còn thiếu điểm nào, đã chốt bước nào, vì sao chuyển. Trước claim chỉ metadata an toàn, sau claim mới cung cấp ngữ cảnh cần cho ca. Kiểm với call trống, có quote và handoff vì nhận dạng kém. |
| 3 · C4 nghe lại giá · UC-07/09/19 | Quote có ID, option, giá và hạn. Wire voice có cơ chế phát âm thanh và interrupt. | Sang/Khánh và Sol chốt event hoặc cơ chế phát lại theo quote_id, option_id, revision. Đổi xe phải nghe đúng giá mới; giá hết hạn thì yêu cầu quote mới. Nghe lại không tạo booking và không làm bằng chứng đồng ý của khách. |
| 4 · C5.5b/C6 giải thích xe đủ tầm chạy · UC-07/10/11 | Fleet mô phỏng lọc remaining_range_m ≥ approach_m + distance_m + reserve_m và khóa phân bổ khi đặt. Snapshot hiện có vehicle_ref, nhãn xe, ETA và provider. | Mở rộng snapshot theo giao dịch đã commit với kết luận đủ tầm chạy và các số mét cần trình bày tại thời điểm phân bổ, kèm nguồn mô phỏng. Kiểm hai khách tranh xe, booking cũ thiếu trường, quyền đọc của chủ chuyến. Nếu cần % pin, phải có nguồn đo riêng. |
| 5 · H1 chờ bao lâu · UC-15 | Có trạng thái và created_at để FE tính thời gian đã chờ. | Nếu cần thứ tự, trả theo ticket của khách tại thời điểm đọc; estimated_wait_s cho phép null khi chưa có cơ sở dự báo. Kiểm rút/nhận đồng thời, ETA thiếu và không lộ thông tin khách khác. |
| 6 · O1 thống kê tổng đài · UC-16 | GET `/operator/handoffs/today` trả số ca của chính nhân viên đã hoàn tất trong ngày theo Asia/Ho_Chi_Minh. | Đã kiểm ranh giới ngày và quyền xem. Thống kê toàn tổng đài, số chờ và ETA là phạm vi mở rộng riêng. |
| 7 · O2 ghi chú nội bộ · UC-16 | REST 1.11.0 và migration 010 lưu ghi chú theo ca và tác giả. GET/POST `/operator/handoffs/{handoff_id}/notes`. | Đã kiểm reload, retry cùng UUID, phân trang và phân quyền. Người phụ trách đọc lại được ghi chú khi ca kết thúc. Khách và nhân viên khác không thấy nội dung. |
| Sau MVP · C3 chọn tuyến thay thế · mở rộng UC-06/07/09/10 | Có tuyến theo loại xe, FE preview đổi nét minh họa. | Khi có nhu cầu, cấp danh sách tuyến có ID và thời hạn, mang cùng route_id xuyên suốt chọn tuyến, quote, consent và booking. Kiểm phí, số mét, pin và loại xe đều tính trên đúng tuyến được chọn. |

**Điều kiện nghiệm thu dịch vụ thật.** OTP đã có request/verify; cần thử SMS tới SIM. GPS, tìm địa chỉ và tính tuyến đã có operation; cần kiểm quyền Google cùng Maps JS ở origin sử dụng. Đặt bằng giọng nói đã có API xác nhận theo voice; cần Sang/Khánh nối host, STT/TTS, tool và bằng chứng trình bày. Ca cuối là mic thật → agent → backend ghi đúng một booking → đọc mã. Với nhân viên, thử audio hai chiều sau claim và ngắt relay khi trả về AI. Xem [điểm nối trong FE_HANDOFF](FE_HANDOFF.md).


Đối chiếu 20/11. Ba sửa lỗi FE đã có ca kiểm trên contract hiện hành. Danh sách đề xuất bên trên vẫn cần Sol, Sang và Khánh chốt từng schema hoặc event trước khi FE sử dụng. [Ca kiểm và giới hạn](FE_HANDOFF.md).
