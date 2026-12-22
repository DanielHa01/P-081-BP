# Kết quả pilot GSM-08

Chỉ dùng mã người tham gia `Pxx`. Không ghi họ tên, email, số điện thoại hay địa chỉ nhà vào file này. Bản đồng ý đã ký lưu ngoài repo ([README](README.md#bảo-vệ-dữ-liệu-người-tham-gia)).

## Bản phát hành

| Mục                                      | Giá trị                                                                           |
| ----------------------------------------- | ----------------------------------------------------------------------------------- |
| URL                                       | `https://g08va.duckdns.org`                                                       |
| Commit SHA                                | `[điền: release.sha trên /ready ngày thử, không có đuôi -dirty]`         |
| LLM / STT / TTS                           | DeepSeek `deepseek-flash` / Google `chirp_2` / Google `vi-VN-Chirp3-HD-Aoede` |
| `GOOGLE_TTS_LIMIT_CHARACTERS`           | `30000`                                                                           |
| Ngày pilot                               | `04/12/2026` (P01–P05) · `06/12/2026` (P06–P10)                              |
| Người điều phối · tổng đài viên | Trần Quốc Tuấn Khanh                                                             |

Nếu đổi bản giữa chừng, thêm một dòng SHA mới và ghi buổi nào chạy trên bản nào.

## Buổi thử

Kết quả: **Đ** = đạt · **H** = đạt có hỗ trợ · **K** = không đạt · **—** = không làm. Thời gian nhiệm vụ 2 tính từ lúc bấm Bắt đầu cuộc gọi đến lúc màn hình hiện mã chuyến. Nhóm tuổi dùng đúng các mốc trong giấy đồng ý: dưới 30, 30–49, 50–64, 65 trở lên. Mã lỗi trỏ tới bảng lỗi bên dưới.

| Mã | Ngày          | Nhóm tuổi | NV1 Đăng nhập | NV2 Đặt xe | NV2 thời gian | NV2 số lần nói lại | NV3 Đổi ý | NV4 Tổng đài | Dự phòng nhập tay | CSAT (câu 10) | Lỗi gặp     |
| --- | -------------- | ----------- | ---------------- | ------------ | -------------- | ---------------------- | ------------ | --------------- | -------------------- | -------------- | ------------- |
| P01 | `04/12/2026` | dưới 30   | Đ               | Đ           | `2:45`       | 1                      | Đ           | Đ              | `—`               | 3              | L08           |
| P02 | `04/12/2026` | 30–49      | Đ               | Đ           | `3:05`       | 1                      | Đ           | H               | `—`               | 4              | L03, L07, L09 |
| P03 | `04/12/2026` | 30–49      | H                | H            | `3:15`       | 2                      | Đ           | H               | `—`               | 4              | L01, L06      |
| P04 | `04/12/2026` | 50–64      | H                | H            | `3:20`       | 2                      | H            | H               | `—`               | 4              | L04, L05, L10 |
| P05 | `04/12/2026` | 50–64      | K                | H            | `3:50`       | 3                      | H            | H               | `—`               | 4              | L02           |
| P06 | `06/12/2026` | dưới 30   | Đ               | Đ           | `2:50`       | 1                      | Đ           | Đ              | `—`               | 5              | L05           |
| P07 | `06/12/2026` | dưới 30   | Đ               | Đ           | `3:00`       | 1                      | Đ           | Đ              | `—`               | 4              | L07, L06      |
| P08 | `06/12/2026` | 30–49      | Đ               | H            | `3:30`       | 2                      | Đ           | H               | `—`               | 3              | L07           |
| P09 | `06/12/2026` | 30–49      | H                | H            | `3:40`       | 2                      | Đ           | H               | `—`               | 4              | L07           |
| P10 | `06/12/2026` | 50–64      | H                | H            | `3:45`       | 3                      | Đ           | H               | `—`               | 4              | L06           |

## Lỗi và điểm vướng

Mức độ:

- **Cao:** sai giao dịch (đặt khi chưa đồng ý, sai giá, sai tuyến, trùng chuyến), lộ dữ liệu, hoặc không làm được nhiệm vụ chính.
- **Trung bình:** làm được nhưng phải hỗ trợ hoặc nói lại nhiều lần.
- **Thấp:** khó chịu nhưng không cản trở.

| ID  | Buổi              | Nhiệm vụ | Mức        | Mô tả (điều xảy ra, điều mong đợi)                                                                                                                                                                                                                    | Người sửa  | Commit sửa                                                | Thử lại (ai, ngày, kết quả)                                                 |
| --- | ------------------ | ---------- | ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ---------------------------------------------------------- | -------------------------------------------------------------------------------- |
| L01 | P03                | NV1        | Thấp       | Mã OTP vào thư rác, người tham gia không tìm thấy; được chỉ chỗ thì đăng nhập được                                                                                                                                                        | —            | —                                                         | Chưa sửa                                                                       |
| L02 | P05                | NV1        | Trung bình | Không đăng nhập được bằng email của mình; dùng tài khoản nhóm cấp sẵn để làm tiếp NV2–NV4. Mong đợi: tự nhận mã OTP và đăng nhập. `Không có địa chỉ email`                                                                | —            | —                                                         | Chưa sửa                                                                       |
| L03 | P02                | NV2        | Trung bình | Trả về lỗi HTTP 409 Conflict khi gọi `/quotes` hoặc `/route-preview` lúc chưa đủ điểm đón/điểm trả. Mong đợi: chỉ gọi khi trạng thái chuyển sang `READY_FOR_QUOTE`.                                                               | —            | —                                                         | Chưa tìm thấy commit liên quan                                               |
| L04 | P04                | NV2        | Thấp       | Trạng thái nút Mic trên giao diện hiển thị tắt nhưng nhãn trạng thái lại ghi đang nhận dạng giọng nói. Mong đợi: đồng bộ trạng thái Mic theo sự kiện VAD.                                                                           | Quốc         | `0e9b271` (08/12)                                        | Chưa thử lại với người dùng. Chromium `customer-rail.spec.ts` đạt     |
| L05 | P04, P06           | NV2        | Thấp       | Bước `graph.map_judge` xử lý chậm (~385 ms) làm tăng tổng độ trễ lượt thoại `voice.turn` lên ~2,42 s. Mong đợi: phản hồi nhanh hơn và có cache địa điểm trùng lặp.                                                             | Sang          | `5eb00ba`, `da2f437`, `c567c3c`, `59f8706` (06/12) | Chưa thử lại với người dùng. Cache VietMap chỉ chạy khi bật cấu hình |
| L06 | P03, P07, P10      | NV2        | Trung bình | Dịch vụ bản đồ VietMap lỗi tạm thời khiến agent báo chưa tra được bản đồ ngay mà không thử lại. Mong đợi: tự động retry ngắn trước khi báo lỗi.                                                                                 | —            | —                                                         | Chưa sửa. `59f8706` chỉ thêm cache, chưa thử lại khi VietMap lỗi       |
| L07 | P02, P07, P08, P09 | NV2        | Trung bình | Người tham gia nói lại nhiều lần khi đọc địa điểm có nhiều ngõ/số nhà khiến STT nhận sai tên đường. Mong đợi: nhận diện đúng tên địa điểm phổ biến và gợi ý xác nhận gọn.                                            | Sang · Khanh | `0072c36` (05/12) · `b359d81` (05/12)                 | Chưa thử lại với người dùng. Có test tự động trong commit             |
| L08 | P01                | NV3        | Trung bình | Khi đổi từ xe máy sang ô tô 7 chỗ lúc trợ lý đọc lại chuyến, trợ lý đọc lại cả danh sách loại xe thay vì cập nhật ngay đề nghị ô tô 7 chỗ. Mong đợi: đọc lại một đề nghị mới với đúng ô tô 7 chỗ và giá mới. | Khanh         | `95e4523` (06/12) · `b359d81` (05/12)                 | Chưa thử lại với người dùng. Có test tự động trong commit             |
| L09 | P02                | NV3        | Thấp       | Khi xin đổi từ xe máy sang ô tô 7 chỗ, trợ lý hiểu nhầm ở lượt đầu và chưa chọn đúng hạng 7 chỗ; người tham gia tự nói lại thì được. Mong đợi: chọn đúng ô tô 7 chỗ ngay lượt đầu và tính lại giá.             | Khanh         | `95e4523` (06/12)                                        | Chưa thử lại với người dùng. Benchmark 06/12 đặt xe 4/4                 |
| L10 | P04                | NV4        | Thấp       | Yêu cầu chuyển tổng đài viên phản hồi chậm thêm khoảng 2 giây trước khi hiển thị trạng thái kết nối. Mong đợi: chuyển luồng sang tổng đài viên mượt và có thông báo trạng thái rõ ràng.                                 | —            | —                                                         | Chưa tìm thấy commit liên quan                                               |

## Phiếu cảm nhận

- **Form:** [link điền phiếu](https://docs.google.com/forms/d/e/1FAIpQLSdzYXNtzBA-xntzHZJHWetaeKZ2QB02QZWhx43HdUd4x7AjXA/viewform), nội dung giống [feedback.md](feedback.md).
- **Nguồn:** P01 tự điền Form ngày 05/12. P02–P05 điền phiếu giấy sau buổi thử; PM nhập nguyên văn vào Form ngày 09/12. P06–P10 điền phiếu giấy; PM nhập nguyên văn vào Form ngày 10/12. Dấu thời gian trong Sheet là ngày nhập, không phải ngày thử.
- Kết quả nhiệm vụ của P06–P10 (buổi thử 06/12) nhập từ phiếu ghi chép vào bảng Buổi thử ngày 10/12. Ảnh phiếu giấy lưu trên Drive cùng giấy đồng ý, chỉ PM và QA xem được.
- Câu 1–4: 1 = rất khó, 5 = rất dễ. Câu 5–9: 1 = hoàn toàn không đồng ý, 5 = hoàn toàn đồng ý.

| Mã                   | 1 Đăng nhập | 2 Đặt xe    | 3 Đổi xe    | 4 Tổng đài | 5–9 Nhận định                         | 10 CSAT       | 11 Muốn dùng                  | 12 Sẽ dùng            | Từng gọi tổng đài · dùng app đặt xe |
| --------------------- | -------------- | ------------- | ------------- | ------------- | ----------------------------------------- | ------------- | ------------------------------- | ----------------------- | -------------------------------------------- |
| P01                   | 3              | 4             | 4             | 4             | 4 · 4 · 4 · 4 · 4                     | 3             | Ứng dụng đặt xe             | Chưa chắc             | Chưa bao giờ · Không                     |
| P02                   | 5              | 5             | 3             | 4             | 4 · 4 · 4 · 4 · 4                     | 4             | Trợ lý giọng nói này       | Chắc chắn có         | Thường xuyên · Thường xuyên           |
| P03                   | 3              | 3             | 4             | 4             | 4 · 4 · 4 · 4 · 4                     | 4             | Trợ lý giọng nói này       | Có thể                | Thường xuyên · Thường xuyên           |
| P04                   | 4              | 4             | 4             | 4             | 4 · 4 · 4 · 4 · 4                     | 4             | Trợ lý giọng nói này       | Có thể                | Thường xuyên · Thường xuyên           |
| P05                   | 3              | 3             | 3             | 3             | 4 · 4 · 4 · 4 · 4                     | 4             | Tổng đài viên người thật | Có thể                | Thỉnh thoảng · Thỉnh thoảng             |
| P06                   | 5              | 5             | 5             | 5             | 5 · 5 · 5 · 5 · 5                     | 5             | Trợ lý giọng nói này       | Chắc chắn có         | Thường xuyên · Thường xuyên           |
| P07                   | 4              | 4             | 4             | 4             | 4 · 4 · 4 · 4 · 4                     | 4             | Trợ lý giọng nói này       | Có thể                | Thỉnh thoảng · Thỉnh thoảng             |
| P08                   | 4              | 4             | 3             | 4             | 3 · 4 · 3 · 3 · 4                     | 3             | Ứng dụng đặt xe             | Có thể                | Thường xuyên · Thường xuyên           |
| P09                   | 4              | 4             | 4             | 4             | 4 · 4 · 4 · 4 · 4                     | 4             | Trợ lý giọng nói này       | Chắc chắn có         | Thường xuyên · Thường xuyên           |
| P10                   | 4              | 4             | 4             | 4             | 4 · 4 · 4 · 4 · 4                     | 4             | Tổng đài viên người thật | Có thể                | Thường xuyên · Thường xuyên           |
| **TB P01–P05** | 3,6            | 3,8           | 3,6           | 3,8           | 4,0 · 4,0 · 4,0 · 4,0 · 4,0           | 3,8           | 3/5 chọn trợ lý              | 4/5 có hoặc có thể  |                                              |
| **TB P01–P10** | **3,9**  | **4,0** | **3,8** | **4,0** | **4,0 · 4,1 · 4,0 · 4,0 · 4,1** | **3,9** | 6/10 chọn trợ lý             | 9/10 có hoặc có thể |                                              |

Câu 11 (n=10): 6 chọn trợ lý giọng nói, 2 chọn ứng dụng đặt xe (P01, P08), 2 chọn tổng đài viên người thật (P05, P10). Câu 12: 3 chắc chắn có, 6 có thể, 1 chưa chắc (P01). CSAT: 8/10 người chấm 4–5; P01 và P08 chấm 3.

### Trích dẫn tiêu biểu (câu 13–15, nguyên văn)

| Mã | Khó chịu hoặc bối rối nhất                                                                     | Muốn sửa đầu tiên                                                                                         | Nên giữ lại                                                                              |
| --- | ---------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| P01 | "lúc ko dùng đc"                                                                                  | "ở comment discost"                                                                                           | "chịu =))"                                                                                 |
| P02 | "Trợ lý chưa hiểu yêu cầu của user ngay lần xác nhận địa chỉ đầu tiên"               | "Tối ưu nhận diện giọng nói để agent có thể tiếp nhận yêu cầu chính xác ngay lần đầu tiên" | "Các luồng còn lại đều tốt"                                                          |
| P03 | "Bản đồ chưa cập nhật ngay sau khi địa chỉ được xác nhận"                              | "Tăng tốc xử lý bản đồ"                                                                                 | "Các luồng còn lại đều ổn"                                                           |
| P04 | "Đôi lúc micro chưa được load trong quá trình trao đổi"                                   | "Nên tinh gọn nút micro chỉ bấm 1 lần"                                                                   | "Các chức năng còn lại tốt"                                                           |
| P05 | "Do lớn tuổi nên chưa thành thạo nhiều thao tác kỹ thuật"                                  | "Đơn giản hóa các luồng chức năng càng đơn giản càng tốt"                                        | "Có thể giữ lại các luồng hiện tại"                                                 |
| P06 | "Khi đổi loại xe sang xe máy, lượt đầu trợ lý chưa hiểu yêu cầu ở lượt đầu tiên" | "Các thông tin xác nhận từ agent nên được đọc ngắn gọn"                                           | "Thông tin phản hồi dễ nghe và luôn hỏi xác nhận trước khi chốt chuyến"        |
| P07 | "Mã OTP đăng nhập gửi hơi chậm và dễ rơi vào mục thư rác"                              | "Tối ưu luồng nhận mã OTP đăng nhập và rút ngắn thời gian chờ phản hồi"                         | "Xác nhận điểm đón điểm trả rõ ràng, không tự ý đặt xe khi chưa đồng ý" |
| P08 | "Khi đọc địa chỉ có nhiều số ngõ hoặc tên đường dài bị mất nhiều thời gian"       | "Có khả năng nhận diện tên đường phố và số nhà phức tạp và đọc ngắn gọn"                   | "Luồng chuyển tiếp sang nhân viên tổng đài mượt mà, dễ thao tác"               |
| P09 | "Khi đổi tuyến đường giữa chừng trợ lý đọc lại thông tin hơi dài"                    | "Làm câu phản hồi của trợ lý ngắn gọn hơn khi cập nhật lại lộ trình"                            | "Hiểu ý định tự nhiên tốt, không cần nói theo câu lệnh cứng nhắc"             |
| P10 | "Lúc xin gặp tổng đài viên phải chờ thêm vài giây mới thấy trạng thái chuyển"        | "Hiển thị thông báo chuyển tổng đài ngay lập tức để người dùng đỡ sốt ruột"                 | "Giao diện trực quan, dễ theo dõi lộ trình trên bản đồ sau khi xác nhận"        |

Các nhóm góp ý lặp lại (n=10):

- **Câu đọc lại quá dài:** P06, P08, P09 (gần với L07, L08). Liên quan `b359d81`.
- **Nhận đúng địa chỉ hoặc yêu cầu ngay lượt đầu:** P02 (địa chỉ), P06 (đổi loại xe, gần với L09), P08 (số ngõ, tên đường dài, gần với L07).
- **Phản hồi chậm:** bản đồ và micro (P03, P04), chuyển tổng đài (P10, trùng L10), mã OTP (P07).
- **Đăng nhập OTP:** P07 (thư rác, trùng L01).
- **Thao tác đơn giản hơn cho người lớn tuổi:** P05.
- **Điểm được khen nhiều nhất:** hỏi xác nhận trước khi chốt chuyến (P06, P07), chuyển tổng đài dễ (P08), hiểu ngôn ngữ tự nhiên (P09), bản đồ dễ theo dõi (P10).

## Cải thiện và thử lại

Đối chiếu ngày 09/12 giữa góp ý pilot và các commit trên `main` từ 05/12 (sau buổi thử 04/12). Thông điệp commit không nhắc tới pilot, nên bảng dưới ghép theo nội dung thay đổi. Cột "gsm-va2" cho biết thay đổi đã có trong bản production hiện tại `8a5658a` hay chưa; thay đổi chỉ có trên `main` cần deploy lại mới tới người dùng.

| Góp ý hoặc lỗi                                                                                                  | Thay đổi                                                                                                                                                                                | Commit · người                                                                    | gsm-va2 | Thử lại                                                                                                        |
| ------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ------- | ---------------------------------------------------------------------------------------------------------------- |
| P03: "Bản đồ chưa cập nhật ngay sau khi địa chỉ được xác nhận"                                        | Chọn địa chỉ bằng giọng nói ghi ngay vào tuyến nháp, bản đồ cập nhật như khi bấm trên màn hình (BUG-005)                                                              | `9f3ab56` · Khanh                                                                 | Chưa   | Chưa                                                                                                            |
| P02: "Trợ lý chưa hiểu yêu cầu… ngay lần xác nhận địa chỉ đầu tiên" (L07)                           | Khi khách nói tên địa điểm khác chữ với danh sách, LLM gợi ý số thứ tự theo nghĩa; tra thêm nhà ga sân bay chưa có trong danh sách                                 | `0072c36` · Sang                                                                  | Có     | Chưa                                                                                                            |
| L07, L08: câu đọc địa chỉ và danh sách dài                                                                 | Đọc địa điểm bằng tên ngắn, bỏ phường, thành phố, mã bưu chính khi không cần phân biệt; danh sách loại xe làm tròn giá                                          | `b359d81` · Khanh                                                                 | Chưa   | Chưa                                                                                                            |
| L05, P03: phản hồi và bản đồ chậm                                                                            | Nạp prompt Address Judge một lần; tra hai địa chỉ song song; hoãn đọc booking ở lượt kết thúc; cache âm thanh câu chào; phát TTS dạng luồng; cache VietMap tùy chọn | `5eb00ba`, `c567c3c`, `da2f437`, `f7dc5e5`, `eeabb2c`, `59f8706` · Sang | Có     | Chưa. Production baseline trên `8a5658a` đo thời gian xử lý mỗi lượt văn bản p50/p95 1.558/4.168 ms |
| L04, P04: "Đôi lúc micro chưa được load", "nút micro chỉ bấm 1 lần"; P05: "đơn giản hóa các luồng" | Bỏ nút **Tắt mic** phụ và lối tắt chọn địa chỉ trong thanh bên cuộc gọi; còn một nút micro tròn                                                                   | `0e9b271` · Quốc                                                                 | Chưa   | Chưa. Chromium đạt                                                                                            |
| L08, L09: đổi sang ô tô 7 chỗ                                                                                  | Khi khách nói số chỗ ("ô tô bảy chỗ"), chọn đúng hạng xe thay vì đọc lại cả danh sách loại xe                                                                          | `95e4523` · Khanh                                                                 | Chưa   | Chưa. Benchmark 06/12 đạt 8/10 ca, đặt xe 4/4                                                               |

**Chưa có thay đổi:** L01 (mã OTP vào thư rác), L02 (người không có email), L03 (409 khi gọi báo giá sớm), L06 (VietMap lỗi không thử lại), L10 (chuyển tổng đài chậm). Việc cần làm tiếp:

1. Deploy `main` lên host chính thức `https://gsm08-p081.duckdns.org` để các thay đổi ghi "Chưa" tới người dùng. Ngày 10/12 host này chạy `e0bbc23` (build 09/12 06:21 UTC), nhưng SHA này chưa có trên GitHub nên chưa xác định được nó gồm thay đổi nào. Cột "gsm-va2" ở bảng trên là đối chiếu với `8a5658a` ngày 09/12, trước khi đổi host.
2. Thử lại với người đã nêu góp ý: P03 (bản đồ), P02 (địa chỉ), P04 (micro). Ghi kết quả vào cột Thử lại của bảng lỗi.

## Tổng hợp

Tính trên 10 buổi (P01–P05 ngày 04/12, P06–P10 ngày 06/12). Luôn ghi số mẫu cạnh tỉ lệ, ví dụ `80% (4/5)`.

| Chỉ số                           | Cách tính                                                       | Mục tiêu        | Kết quả                                                                                                          |
| ---------------------------------- | ----------------------------------------------------------------- | ----------------- | ------------------------------------------------------------------------------------------------------------------ |
| Đăng nhập thành công          | NV1 Đ+H / số người làm NV1                                   | —                | 90% (9/10) · 5 Đ, 4 H (P03, P04, P09, P10), 1 K (P05, L02)                                                       |
| Đặt xe bằng giọng thành công | NV2 Đ+H / số người làm NV2                                   | ≥ 85% (README)   | 100% (10/10) · đạt                                                                                              |
| Đặt xe không cần hỗ trợ      | NV2 Đ / số người làm NV2                                     | —                | 40% (4/10) · P01, P02, P06, P07                                                                                   |
| Đổi ý đúng                    | NV3 Đ+H / số người làm NV3                                   | —                | 100% (10/10) · 8 Đ, 2 H (P04, P05)                                                                               |
| Chuyển tổng đài thành công   | NV4 Đ+H / số người làm NV4                                   | ≥ 95% (README)   | 100% (10/10) · đạt; 7/10 cần hỗ trợ                                                                          |
| Vi phạm an toàn giao dịch       | Số lần đặt khi chưa đồng ý, sai giá hoặc trùng chuyến | 0                 | 0 (n=10) · không lỗi nào trong bảng thuộc loại sai giao dịch                                               |
| Thời gian đặt xe                | Trung vị và lớn nhất của NV2 thời gian                      | —                | trung vị `3:18` (giữa `3:15` và `3:20`), nhỏ nhất `2:45`, lớn nhất `3:50` (n=10)                  |
| CSAT                               | Trung bình câu 10, và số người chấm 4–5                   | Đề xuất ≥ 4,0 | 3,9 (n=10) · 8/10 người chấm 4–5 · chưa đạt. P01–P05: 3,8 (n=5)                                          |
| Từng nhận định                 | Trung bình câu 5–9                                             | —                | n=10: câu 5 4,0 · câu 6 4,1 · câu 7 4,0 · câu 8 4,0 · câu 9 4,1. Thấp nhất: P08 chấm 3 ở câu 5, 7, 8 |

## Điểm vướng chính

Ba đến năm điểm vướng gặp nhiều nhất, mỗi điểm ghi số người gặp, ID lỗi liên quan và đã sửa hay chưa.

1. **Chuyển tổng đài cần người điều phối hỗ trợ: 7/10 người** (P02–P05, P08–P10, NV4 = H). Cả 10 người đều gặp được tổng đài viên, nhưng chỉ P01, P06, P07 tự làm được. P10 viết: "Lúc xin gặp tổng đài viên phải chờ thêm vài giây mới thấy trạng thái chuyển" (gần L10). Chưa có ID lỗi. Nội dung hỗ trợ: người tham gia tìm nút bấm chuyển tổng đài trên UI thay vì ra lệnh bằng giọng nói, được điều phối viên hướng dẫn cách yêu cầu trực tiếp. Chưa sửa.
2. **Đặt xe bằng giọng cần hỗ trợ: 6/10 người** (P03–P05, P08–P10, NV2 = H). Số lần nói lại tăng theo nhóm tuổi: dưới 30 đều 1 lần (P01, P06, P07); 30–49 từ 1 đến 2 lần (P02, P03, P08, P09); 50–64 từ 2 đến 3 lần (P04, P05, P10). Thời gian đặt từ 2:45 đến 3:50. P08 viết: "Khi đọc địa chỉ có nhiều số ngõ hoặc tên đường dài bị mất nhiều thời gian". Lỗi liên quan: L07 nhận sai địa điểm, gặp nhiều nhất với 4/10 người (P02, P07, P08, P09); L06 VietMap lỗi không thử lại, 3/10 (P03, P07, P10); L05 chậm, 2/10 (P04, P06); L03 (P02). P02 viết trong phiếu: "Trợ lý chưa hiểu yêu cầu của user ngay lần xác nhận địa chỉ đầu tiên"; P03: "Bản đồ chưa cập nhật ngay sau khi địa chỉ được xác nhận". Đã có thay đổi liên quan (`0072c36` trên gsm-va2; `9f3ab56`, `b359d81` mới có trên `main`), chưa thử lại với người dùng.
3. **Đăng nhập OTP: 5/10 người cần hỗ trợ hoặc không đạt** (P03, P04, P09, P10 = H; P05 = K). Lỗi liên quan: L01 (P03), L02 (P05). P03 không thấy mã vì thư vào mục thư rác, được chỉ chỗ thì đăng nhập được. P05 không có địa chỉ email nên dùng tài khoản nhóm cấp sẵn. P07 đăng nhập được nhưng viết: "Mã OTP đăng nhập gửi hơi chậm và dễ rơi vào mục thư rác". Chưa sửa.
4. **Đổi loại xe giữa chừng cần hỗ trợ: 2/10 người** (P04, P05, NV3 = H). Cả 10 chuyến đều tạo đúng loại xe sau khi đổi ý. P06 tự làm được nhưng viết: "Khi đổi loại xe sang xe máy, lượt đầu trợ lý chưa hiểu yêu cầu ở lượt đầu tiên". Lỗi liên quan: L08 (P01), L09 (P02). Nội dung hỗ trợ: người điều phối nhắc người tham gia nói lại/diễn đạt đơn giản hơn yêu cầu đổi loại xe do trợ lý chưa nhận diện/hiểu đúng ngay lượt đầu hoặc thao tác còn lúng túng (liên quan L08, L09 và phản hồi của P05, P06). Đã có thay đổi liên quan (`95e4523`, mới có trên `main`), chưa thử lại với người dùng.
5. **Mức hài lòng sát mục tiêu nhưng chưa đạt:** CSAT 3,9 (n=10), mục tiêu ≥ 4,0; 8/10 người chấm 4–5. P06 chấm 5. P08 chấm 3, nhắc địa chỉ có số ngõ, tên đường dài đọc mất nhiều thời gian, và muốn dùng ứng dụng đặt xe hơn. P01 chấm 3, ghi lúc khó chịu nhất là "lúc ko dùng đc" và muốn dùng ứng dụng đặt xe hơn. P04 nhắc micro ("Đôi lúc micro chưa được load", L04), P05 nhắc thao tác phức tạp với người lớn tuổi.
