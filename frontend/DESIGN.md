# GSM-08 desktop

## Trạng thái đặt xe · 05/12/2026

- Sidebar nổi trên bản đồ ở các màn có bản đồ nền. C4 giữ bản đồ trong thẻ báo giá. Nút thu/mở chừa chỗ cho nội dung và điều khiển bản đồ. Vùng hội thoại co theo chiều cao còn lại. Thu sidebar giữ phiên gọi và trạng thái mic.
- C4 chọn sẵn xe hợp lệ rẻ nhất trong nhóm đang xem. Nhãn **Giá thấp nhất** mô tả mức giá. Dấu chọn và nút **Tiếp tục** thể hiện phương án sẽ được đưa sang tóm tắt. Khi báo giá hết hạn, cụm thao tác cho phép lấy giá mới.
- Sau popup tìm thấy xe, C6 dùng nhãn **Xe đang đến**, **Đường xe đến đón** và **Xe tại điểm đón** nếu hai vị trí trùng nhau. Ghim ô tô hoặc xe máy và nét đứt màu hổ phách phân biệt đường tới đón với tuyến hành khách màu xanh. C9 có nút **Xem vị trí tài xế** khi chuyến đủ điều kiện.
- Nút trên giao diện sáng và tối dùng chuyển động hover của header trong phạm vi bo góc của từng nút. [Bàn giao và kiểm thử](../docs/project/FE_HANDOFF.md)

**Thông báo báo giá C3 · 03/12.** Hộp thoại giữ icon cạnh tiêu đề, lý do ngắn và nút theo cách xử lý. CTA sáng chuyển teal sang cyan, CTA tối dùng teal đặc. Native dialog quản lý Tab, Escape và hoàn trả focus. Hộp thoại dùng chuyển động 220 ms khi người dùng cho phép. Công cụ UI mới dùng Tailwind `gsm:` với token hiện hữu và tắt Preflight.

**Chọn xe C4 · 03/12.** Giá dùng chữ số tabular cùng cỡ, căn phải. Dưới tên xe là ETA đón, tiếp theo là thời gian đi và quãng đường nếu có. Nhãn **Giá thấp nhất** chỉ phân biệt các phương án đủ điều kiện trong cùng nhóm khi có chênh lệch giá. Radio giữ ngữ nghĩa bàn phím. Dấu tích trượt giữa phương án trong 180 ms, viền có nhịp phản hồi 140 ms và panel xuất hiện trong 220 ms. Chế độ giảm chuyển động cập nhật ngay bằng dấu tích, nhãn và viền. Nút chính dùng token theme của workspace. Khi giá hết hạn, đồng hồ, lời báo và nút lấy lại giá nằm cùng cụm. Chấm vàng đi cùng nhãn điểm đón trong tóm tắt C4.

**Quét xe C5.5a · 02/12.** Trên desktop, thẻ hành trình ở trái và bản đồ radar ở phải trong cả lúc gửi lẫn lúc chờ hiển thị kết quả. Màn quét sử dụng bản đồ minh họa trong lúc chưa có dữ liệu nền. Kết quả mới trong luồng tự đặt chỉ xuất hiện sau khi màn quét đã hiển thị ít nhất 5 giây và backend xác nhận.

**Cuộc gọi AI C2 · 08/12.** Thanh bên giữ tiêu đề, micro, nhập tay và kết thúc trong khung bản đồ trên desktop. Vùng giữa dành chỗ cho hội thoại, rồi đến nhóm ứng viên địa chỉ khi có. Có thể cuộn xuống hoặc dùng Tab để tới lựa chọn. Hội thoại tự theo lượt mới khi đang ở cuối. Biểu tượng mic và trục sóng dùng cùng một tâm, chú thích nằm phía dưới. Gradient xanh biển dành cho lượt khách và teal–cyan dành cho trợ lý.

**Cuộc gọi hỗ trợ H1/O2 · 01/12.** Nút micro, sóng âm và trạng thái bên đang nói dùng chung cho khách và nhân viên. Bản thu gọn nằm trong sidebar trái O2, ngay trên ghi chú nội bộ. Hai ô địa chỉ của O2 dùng cùng combobox với C3, hỗ trợ gợi ý khi gõ và chọn bằng bàn phím. Ghim vị trí khách chia sẻ và điểm đón đã chọn có nhãn riêng.

**Họa tiết desktop · 30/11.** Light Mode dùng mạng ô phố và viền liền. Dark Mode dùng cụm đường đồng mức teal tĩnh ở hai góc đối diện, viền nét đứt và hai mốc hành trình rỗng. Nền login, thẻ giới thiệu và sidebar dùng kích thước cụm riêng. `UrbanMapArtwork` dùng chung cho các màn khách, tổng đài viên và trang hệ thống. Ở C5 có bản đồ live, phần trang trí chuyển sang mép header để vùng bản đồ và nguồn dữ liệu luôn dễ đọc.

**Màu workspace · 30/11.** A1/A2 là đối chứng. `workspace-palette.css` cấp màu nền, form, thẻ kính, chữ, viền, focus, hover, lựa chọn và CTA cho desktop khách lẫn tổng đài. Gradient bạc hà dành cho rail chính, thẻ hành trình và lớp nổi dùng nền có chữ rõ. CTA sáng dùng chữ xanh mực trên gradient teal–cyan. CTA tối dùng teal đặc với chữ mực theo login. Các stylesheet màn sở hữu phần áp màu cụ thể và giữ màu nghiệp vụ của điểm đón/đến, cảnh báo, nút kết thúc và mic.

**Phản hồi thao tác desktop · 26/11.** Toast dùng nền xanh mực, dấu kiểm bạc hà vẽ một nhịp, vào từ phía trên và tự đóng sau 4 giây. O2 xác nhận kết thúc bằng hộp thoại native: nét sóng thu về biểu tượng gác máy màu san hô, Hủy nhận focus đầu tiên. Khi server xác nhận, toast trên O1 nêu đúng kết quả kết thúc hoặc trả về AI. Mở panel, chuyển thẻ và hover trên các màn dùng chung ưu tiên dịch chuyển ngắn. Chế độ giảm chuyển động giữ nguyên nội dung, focus và thời gian đọc.

**Login Docker · 26/11.** Bản build dùng capability OTP từ `/ready` cùng origin để hiển thị hướng dẫn lấy mã emulator chính xác. Giữ layout A1/A2, thao tác, theme và focus hiện hành; bản build không bật route đăng nhập dev hoặc chọn vai trò.

**Lối quay về sau khi xác nhận.** C5.5b và C6 có nút Đặt chuyến mới trong nhóm hành động của thẻ. Logo khách về màn gọi ban đầu, kể cả khi đang đứng trên cùng URL. Khi phiên cũ đóng, focus trở lại nút bắt đầu cuộc gọi.

Màn đặt xe dùng trọn chiều cao còn lại dưới header. Bé Xanh mở thoại bên cạnh hành trình đang xử lý. Thanh cuộn được ẩn ở vùng nội dung dài nhưng nội dung vẫn tiếp cận được bằng cuộn và bàn phím. Sidebar sáng dùng nền chuyển sắc theo từng bước. Toast đặt xe nằm ở lớp phủ phía trên, có khoảng cách với các nút điều khiển.

**Đăng nhập A1/A2 desktop · 25/11.** Hai thẻ giữ bố cục và bảng màu cyan, teal, navy của `Gsm08AuthScreen`. Lỗi nằm ngay dưới ô liên quan. Khung và nút chính giữ vị trí khi chuyển bước. Toast dùng `ToastContainer` với hiệu ứng vào/ra của GSM-08, đặt giữa ngay dưới cạnh dưới của header thực tế. Host giữ một thông báo và dùng màu theme hiện tại. Đăng nhập thành công xuất hiện khi phiên đã xác lập và người dùng đã vào đúng workspace.

**C1/C2 desktop · 25/11.** Dock tròn, Bé Xanh, transcript và phản hồi âm thanh nằm trong rail 440 px bên trái bản đồ. Trạng thái quyền, kết nối, thu âm, tạm dừng và lời đáp lấy từ phiên hiện tại. Vòng mic chỉ phản ứng theo PCM khi đang thu. Phản hồi lời đáp nằm cạnh điều khiển của phiên. Reduced motion giữ vòng tĩnh và bỏ hiệu ứng khi đổi nhãn. Ghim điểm đón và điểm đến lấy từ snapshot cùng phiên, kể cả điểm đón đã điền qua GPS.

**C3/C4 và đăng nhập · 22/11.** Ô tô dùng nét xanh, xe máy dùng nét tím và tên phương tiện trong toast. Ở C4 live, bản đồ đứng đầu cột trái cạnh các lựa chọn xe. Hiện lý do thiếu phương tiện cùng danh sách giá. Nút “Cuộc gọi” thu gọn điều khiển thoại ở các bước chọn và xác nhận. Hai thẻ A1 có nhịp vào riêng theo chuyển động Movie Booking và áp dụng tuỳ chọn giảm chuyển động. [Ảnh duyệt desktop](../docs/project/FE_HANDOFF.md#duyệt-lại-đăng-nhập-và-chọn-xe--22112026).

**Cách nhận mã trên A1/A2 · 24/11.** Email là lựa chọn đầu tiên. Radio SMS chỉ mở khi backend báo khả dụng. Hai kênh dùng cùng bước A2, bộ đếm từ server và ô nhập mã cho phép dán. Sau refresh, khách có thể xác minh challenge hiện tại hoặc nhập lại nơi nhận để xin mã mới.

**A1/A2 và chuyển động dùng chung · 22/11.** Bé Xanh ở góc trên phải của thẻ giới thiệu trong cả hai theme. Ở bố cục một cột, phần nhận diện và Bé Xanh đứng trên form, các lợi ích vẫn xuất hiện phía dưới. Stepper giữ vị trí, nút xác thực giữ chiều cao qua chờ và lỗi, vùng phản hồi có chỗ cố định. Sáu ô biểu diễn giá trị và caret của một input OTP. Đổi bước chuyển focus ngay, chỉ tiêu đề cũ tồn tại trong lúc thoát. Easing, enter/exit, spring, hover, pulse, spinner và cuộn dùng lại code Movie Booking `49ae2b9`. Chuyển động áp dụng cho nội dung phù hợp của C1–C5, lịch sử, O1 và O2. Reduced motion tắt các chuyển động trang trí và giữ trạng thái nhìn thấy. Vòng chuyển Sáng/Tối dùng theme hiện hành. [Bảng mã nguồn và bằng chứng](../docs/project/FE_HANDOFF.md#otp-và-chuyển-động-movie-booking-trên-quoosc--22112026).

**Chuyển động trên C1–C3.** Dock giữ cùng kích thước khi đổi lượt nói. Biên độ vòng micro lấy từ PCM trình duyệt, biểu cảm linh thú theo phát âm thanh. Mỗi điểm mới làm sáng ghim và đúng dòng Đón hoặc Đến trong thẻ chuyến. Khi xem tuyến, thẻ bản đồ giữ trạng thái chờ, lỗi và số liệu. GeoJSON mới hiện dần trong 200 ms. Reduced motion cập nhật tức thì.

**C1–C3 · 22/11.** Theo `Gsm08VoiceScreen`, `Gsm08RoutePlannerScreen` và `HanoiMap` trong Figma Make. Rail thoại 440 px tại 1440×900 dùng chung dock gồm nhập tay, nút micro và nhãn thao tác. Transcript cuộn độc lập. VietMap GL JS hiển thị nền VietMap Street lúc sáng và Dark lúc tối và giữ hai nhãn Đón, Đến đọc được khi ghim ở sát nhau. C3 đặt nút linh thú cạnh tiêu đề. Gợi ý và lỗi địa chỉ đi cùng ô nhập. Đề xuất GPS hiện dưới ô đón và cần khách chọn. Trạng thái đọc tuyến nằm trong vùng bản đồ. Toast nằm ngoài bố cục. Một dialog phụ trách đối soát booking và chặn điều hướng.

Thiết kế desktop lấy source Figma làm chuẩn. C3 mở bản đồ trước báo giá. Trạng thái provider, đăng nhập và luồng đã nghiệm thu được ghi trong [bàn giao Voice Agent](../docs/project/VOICE_AGENT_HANDOFF.md).

Phạm vi là 12 frame desktop 1440×900 trong bản export được Quốc duyệt tại `E:/BUILD-PHASE/UIFIGMA_GSM08`. Các route phục vụ khách và tổng đài viên dùng chung nhận diện, theme và trạng thái điều khiển. Xem [luồng nghiệp vụ](../docs/project/MVP_FLOW.md).

| Thành phần | Quyết định |
|---|---|
| Màu | Cyan `#00D2D3` cho hành động chính, teal `#008B8C` và ice `#E0FAFA` cho lựa chọn, midnight `#071928` cho khung thoại, ink `#052026` cho chữ trên cyan. Yellow `#FFB800` dùng ở điểm đón và minh họa. |
| Chữ | Plus Jakarta Sans cho tiêu đề, Inter cho nội dung. Font tự lưu trữ, có tập ký tự tiếng Việt và giấy phép OFL. |
| Bố cục | A1/A2 dùng hai thẻ và header Sáng/Tối. Cuộc gọi dùng rail thoại và map. Nhập tay và báo giá có rail riêng. Consent là thẻ giữa bản đồ. Trong lúc gửi booking, rail teal đi cùng radar. Sau khi xác nhận, thẻ mã chuyến mở sang rail kết quả trên cùng booking. Lịch sử có danh sách gọn và timeline chi tiết. Tác vụ hỗ trợ có điều hướng hàng chờ và workspace ba vùng. |
| Hình minh họa | Mascot, nét bản đồ, xe và radar lấy từ export. Preview có nhãn minh họa. Phần live dùng projection và snapshot được server cấp trong phạm vi phiên. |
| Tương tác | Focus 3 px, vùng bấm tối thiểu 44 px cho điều khiển độc lập, chữ thông thường đạt mục tiêu tương phản 4.5:1. Chuyển động mascot tôn trọng reduced motion. Ở zoom cao, các pane xếp dọc trong container. |
| Điều khiển cuộc gọi | C2 dùng dock chung cho mic và nhập tay. C3 ngừng thu mic, giữ kết nối và transcript, đặt nút linh thú bên tiêu đề. C4–C6 dùng thanh gọn dưới header. Trong lúc đặt xe, tắt mic vẫn dùng được còn kết thúc phiên chờ kết quả đối soát. |
| Trạng thái | Thông báo tại nơi thao tác cho phiên, quyền, unavailable, lỗi và chưa có dữ liệu. Mã chuyến xuất hiện ngay sau CONFIRMED. Các CTA cập nhật theo kết quả REST, receipt, kỳ hạn và trạng thái phân công. |

Kiểm tra màu, font và thiết bị theo [review desktop sau correction](../docs/project/FE_DESKTOP_CORRECTIONS_REVIEW.md).

Đối chiếu desktop 20/11. Chênh lệch vị trí thanh thoại, cụm xác nhận và hàng chờ đang chờ Quốc duyệt. Ảnh chuẩn của hai theme và số đo từng frame nằm trong [review desktop](../docs/project/FE_DESKTOP_CORRECTIONS_REVIEW.md).
