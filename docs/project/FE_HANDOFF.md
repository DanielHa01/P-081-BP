# Bàn giao frontend GSM-08

## Duy trì giao diện hiện hành

Web React dùng chung API cho khách và tổng đài viên. Trang gọi đọc `/ready` để chọn Native LiveKit cho AI. Relay tổng đài viên vẫn dùng WebSocket sau lời mời đã chấp nhận. Khi sửa giao diện cuộc gọi, kiểm capture, playback, reconnect, nhập tay, chuyển ca và hiển thị mã chuyến. Lỗi kết nối cần đọc lại snapshot trước khi đề nghị thao tác lại.

[Hợp đồng Voice](../contracts/voicecontract.md) · [Tích hợp REST](backend-catalog/INTEGRATION.md) · [QA Native](LIVEKIT_SESSION_LOCAL.md) · [QA relay](HUMAN_RELAY_QA.md). Các mốc bên dưới phản ánh cấu hình và kiểm thử của lần bàn giao tương ứng.

Quốc đã chốt bàn giao frontend ngày 05/12/2026 cho bản Docker 8080 và bản Vite 5173. [Mốc hoàn tất FE/BE](../../PROJECT_CONTEXT.md#hoàn-tất-bàn-giao-frontend-và-backend)

## Sidebar cuộc gọi Bé Xanh · 08/12

Màn C2 bỏ nút **Tắt mic** phụ và lối tắt tới nhóm chọn địa chỉ để nhường chỗ cho hội thoại. Nút tròn vẫn bật/tạm dừng mic khi đến lượt khách và ngắt phản hồi khi trợ lý đang phát. Các lựa chọn địa chỉ nằm dưới hội thoại, tiếp cận bằng cuộn hoặc Tab. [Điều khiển C2](../../frontend/src/modules/voice/ui/VoicePanel.tsx) · [Kiểm thử Chromium](../../frontend/tests/voice/customer-rail.spec.ts)

Chromium dùng mic, WebSocket và API fixture với 22 lượt thoại và 5 gợi ý. Vùng danh sách hội thoại còn khoảng 73 px ở 911×512 và 140 px ở 960×600 trong cả hai theme. Tab tới lựa chọn đầu tiên, chọn được ghim cuối và gửi xác nhận tuyến đúng ứng viên. Hồi quy sidebar, 10 ca wire, 218 Vitest, typecheck, lint và build đều đạt.

Lượt thoại mới nhất của khách từng có viền trái 1 px trong `TranscriptItem`. Biến màu của sóng âm chỉ có trong cụm mic, nên viền lấy màu chữ. Thay viền bằng đệm 1 px để giữ vị trí nhãn và bong bóng. Chromium ở hai theme xác nhận viền biến mất, kích thước và vị trí avatar, nhãn, bong bóng giữ nguyên, nội dung vẫn chọn được. [Mã transcript](../../frontend/src/modules/voice/ui/TranscriptPanel.tsx)

## Tải lại giữa lượt đặt · 07/12

Lượt đặt mở bằng thao tác tay đã lưu ID phiên theo khách trong tab, cùng cơ chế khôi phục khi mở từ GPS. Khi khách về Home, app xóa ID. Chromium kiểm hai vòng F5 từ đăng nhập qua hai điểm, báo giá, đồng ý đặt và lịch sử. Mỗi lượt chỉ ghi một chuyến sau thao tác xác nhận. Bộ tự động kiểm OTP qua HTTP fixture và đồng hồ mô phỏng. Phạm Trấn Quốc xác nhận đã đăng nhập bằng OTP email, chờ mã hết hạn, yêu cầu gửi lại và đăng nhập thành công bằng mã mới. Frontend typecheck, lint, 218 Vitest và build đạt. [Báo cáo Reliability](../../eval/results/reliability/reliability-20261207.md) · [Kịch bản Chromium](../../scripts/gsm_integration/browser.cjs)

## Nghiệm thu quyền trên web · 07/12

Trên `gsm-va2.duckdns.org` tại SHA `8a5658a`, khách B mở được chuyến mô phỏng vừa đặt. Phiên khách A không thấy chuyến của B trong kết quả tra mã và không xem được chi tiết qua liên kết trực tiếp. Tổng đài viên nhận đúng ca QA mới, mở đúng hành trình và kết thúc ca. Kết quả này ghi nhận qua giao diện với ba phiên OTP email thật. [Ma trận và bằng chứng](../../eval/results/gate3/access-control-20261207.md)

## Task 5B.2a · Ngắt phiên RTC khi chờ ACK lượt hai · 07/12/2026

Lần điều tra tiếp theo bắt được `ConnectionQuality=LOST` cho Chromium lúc
02:12:25.714. Heartbeat vẫn trả 200 và ICE còn kết nối. Sau 10 giây, SDK
báo mất chất lượng và kích hoạt reconnect. Chính sách QA trả `null` cho
reconnect, nên SDK đóng signaling với mã 1000. Frontend nhận
`Disconnected` rồi gửi DELETE. Thời hạn lease và xác thực ACK giữ nguyên.

Chất lượng đi từ LOST lên GOOD khi khách nói lượt hai và rớt lại lúc mic
im lặng. Thử tắt Opus DTX cho mic QA vẫn gặp lỗi. ACK lượt một trả 200
sau 1.120 frame. Lượt hai drain 480 frame nhưng SFU lại báo LOST liên tục,
SDK đóng phiên lúc 02:15:55.533 trước ACK. Đã bỏ thay đổi DTX. Cần đối
chiếu số liệu RTP từng chiều để xác định track khiến SFU chấm LOST.

QA cô lập ghi nhận ACK 200 cho lượt đọc danh sách điểm đón. Lượt chọn số 1 phát hết 458 frame. Trình duyệt nhận `RoomEvent.Disconnected`, hiện cảnh báo và gửi DELETE sau 24 ms. API ghi DELETE 200 rồi heartbeat worker 409. Bàn giao QA ghi 0 booking và 0 receipt AUDIO cho lượt hai. Chưa có lý do ngắt từ SDK hoặc signaling để xác định nguyên nhân gốc.

Từ `frontend/`, chạy `node tests/livekit/session-mic.smoke.mjs --voice-pipeline --two-acks` với cấu hình QA và fixture theo runbook. Dùng cùng tuyến Nhà Hát Lớn–Hồ Hoàn Kiếm và câu chọn số 1. Tiêu chí trước cleanup là hai ACK 200 khớp phản hồi, receipt `ROUTE`, call `ACTIVE`, RTC `READY`, phòng còn tồn tại và 0 booking. Smoke thu thêm mã đóng WebSocket signaling và cảnh báo SDK. [Cấu hình LiveKit QA](LIVEKIT_SESSION_LOCAL.md)

`node --check` cho script smoke đã đạt. Tài khoản thực thi khi tiếp quản bị từ chối truy cập Docker. Timebox kết thúc với một ACK đã quan sát và chưa có bản sửa runtime.

## LiveKit audio hai chiều local · 07/12/2026

Trang QA chỉ subscribe track audio của đúng agent do backend cấp. Một smoke nhận PCM mic trên Python và phát lại fixture WAV qua queue 100 ms tới Chromium. Envelope nhận khớp 0,966 và không ghi nhận gói mất. Audio element tiến 3,719 giây. Đã xác minh release và WS ready trên call riêng. Chưa đo loa vật lý. [Mốc đo, giới hạn và lệnh chạy](../history/livekit-session-local.md#smoke-audio-hai-chiều)

## LiveKit frontend microphone local · 06/12/2026

Route khách `/dev/livekit` chỉ xuất hiện ở Vite development khi bật `VITE_QA_LIVEKIT=1`. Một smoke qua đăng nhập seed tạo đúng phòng, publish mic Chromium với AEC, NS, AGC bật và nhận 50 frame PCM ở probe Python. ICE chọn UDP, release dọn phòng, call riêng qua WS nhận `server.session.ready`. Màn gọi khách giữ transport WebSocket. [Cấu hình local, phép kiểm và số liệu](../history/livekit-session-local.md#smoke-microphone-trên-frontend)

## Nghiệm thu luồng nhập tay và tổng đài trước PR · 05/12

Chromium đã đặt ô tô trên Docker 8080 và xe máy trên Vite 5173 qua cùng API local, PostgreSQL và VietMap. Mỗi chuyến tạo một booking sau thao tác xác nhận. Đã kiểm đường khách đi và đường xe tới đón sau khi tải lại, đặt lại từ lịch sử để lấy báo giá mới, hủy chuyến và đăng nhập lại. Khách thứ hai tra cứu được lịch sử của mình và nhận 404 với tài nguyên của chuyến thuộc khách thứ nhất. Ca này dùng tài khoản kiểm thử và Firebase Emulator.

Hai phiên khách và tổng đài viên đã kiểm rút yêu cầu khi đang chờ, nhận ca, tải lại màn hình, trả về trợ lý, nhận yêu cầu tiếp theo và kết thúc. Hai tổng đài viên cùng nhận một ca cho kết quả HTTP 200/409. Sau khi kết thúc, quyền đọc ca của người nhận được thu hồi. [Hướng dẫn chạy và kiểm thử frontend](../../frontend/README.md)

Với PostgreSQL cô lập, tổng đài viên đã nhập tuyến cho khách, sửa địa chỉ, lấy lại giá và ghi nhận đồng ý. Gửi lại lệnh đặt có cùng khóa trả về đúng chuyến đã tạo. Khách mở lại biên nhận sau đăng nhập. Ghi chú riêng vẫn có trong ca sau F5 và trong lịch sử của đúng tổng đài viên. Bộ kiểm đã đối chiếu số ca xử lý trong ngày theo giờ Việt Nam.

Trước bản sửa, sau F5 khách có thể mở bản đồ khi yêu cầu hỗ trợ đang tải, rồi bị đóng bản đồ ngay khi phản hồi tới. `CallPage` dùng mã yêu cầu đã lưu để giữ cùng `SupportJourney` trong lúc khôi phục. Ca hồi quy trong `scripts/gsm_integration/browser.cjs` chủ động giữ phản hồi, mở bản đồ rồi mới trả dữ liệu và kiểm vị trí khách đã chia sẻ. Bản đồ đóng khi nhân viên kết thúc ca.

Ở màn chi tiết chuyến, chuyển từ sáng sang tối khi tuyến đã vẽ từng làm cả trang báo cần tải lại. Bản đồ cũ đã bị VietMap GL giải phóng, trong khi hiệu ứng vẽ tuyến còn đọc nguồn trên bản đồ đó. `useVietMapGL` chỉ trả về bản đồ khớp cấu hình đang hiển thị. Ca hồi quy trong `RouteMap.test.tsx` kiểm tuyến xuất hiện trên bản đồ mới và số lần gọi API lấy tuyến.

Trên cả 8080 và 5173, Chromium đã đổi sáng/tối bốn lần ở chi tiết chuyến và hai lần ở bản đồ xe đến đón, với hiệu ứng giao diện bật ở 1366 × 768. Luồng khách đi tiếp đến hủy và tải lại lịch sử. Bản cuối đạt typecheck, lint, 218/218 Vitest và build. Vite báo hai chunk trên 500 kB. Trên cùng bản sửa cuối, bộ Chromium demo đạt 77/77 trong 4,9 phút và bộ Chromium dùng API fixture đạt 63/63 trong 2,7 phút.

Sau khi khách rút yêu cầu hỗ trợ, thông báo xác nhận xuất hiện ở vùng thông báo chung. Thẻ điểm đón và phần tóm tắt hành trình trở lại vị trí trên bản đồ. Chromium đã kiểm thao tác này trên 5173 và 8080 ở khung 1440 × 800.

## Đặt lại từ chi tiết chuyến

Khi quay về **Gọi trợ lý** sau khi hủy, web kiểm trạng thái booking của phiên đã lưu. Với chuyến đã hủy, web xóa trạng thái đặt xe của phiên đó và mở màn bắt đầu. Chi tiết chuyến hủy vẫn xem được trong lịch sử. Ca hồi quy nằm trong `frontend/tests/live/booking-cancellation.spec.ts`.

CallPage truyền yêu cầu mở màn nhập tay qua BookingPanel khi khởi tạo useBookingController cho phiên đặt lại. Chromium đã kiểm luồng từ lịch sử qua màn lập hành trình đến báo giá mới trên 5173 và 8080 với API local. Hai ô địa chỉ khớp chuyến gốc, API tạo báo giá trả HTTP 201.

## Tiếp nhận bản local ngày 05/12/2026

Chạy bản tích hợp ở **8080** và Vite ở **5173** với cùng API. Để kiểm lại luồng nhập tay, đăng nhập bằng email, chọn hai địa chỉ, kiểm xe chọn sẵn, xác nhận giá rồi mở bản đồ sau popup tìm được xe. Từ chi tiết dùng **Xem vị trí tài xế**, so lại mã chuyến và thử hủy trong hạn. Lần kiểm tài liệu xác nhận cả hai trang đăng nhập trả HTTP 200. Các ca Chromium đã thực hiện có kết quả ở mục kế tiếp. [Cấu hình hai cổng](LOCAL_DOCKER.md#dùng-vite-5173-với-api-docker-8080) · [Luồng sản phẩm](MVP_FLOW.md)

## Bản đồ xe đến điểm đón ở C6 · 05/12/2026

Ghim xe hiển thị **Xe đang đến** và chú giải ghi **Đường xe đến đón**. Khi tọa độ xe trùng điểm đón, ghim hiển thị **Xe tại điểm đón**. Tên ghim cho trình đọc màn hình còn cho biết đó là ô tô hay xe máy. Thẻ xác nhận, chi tiết chuyến và biên lai dùng nhãn **Dòng xe** cho tên mẫu xe.

`BookedTripMap` bật tùy chọn `showPickupApproach` ở màn xác nhận C6. Web đọc vị trí đội xe đã lưu qua `GET /bookings/{booking_id}/pickup-approach`. Biểu tượng ô tô hoặc xe máy giữ vị trí lúc phân xe. Tuyến đường tới điểm đón vẽ nét đứt màu hổ phách riêng với tuyến hành trình. Chú giải và nhãn bản đồ phân biệt hai tuyến. Khi có vị trí xe, khung nhìn mặc định C6 bao gồm xe, đường tới điểm đón và ghim điểm đón, kể cả khi hành trình dài hơn nhiều. Tuyến hành trình vẫn vẽ trên bản đồ, và C9 giữ khung nhìn toàn tuyến. Khi chưa có vị trí xe, C6 giữ khung nhìn hành trình.

Khi vị trí xe trùng điểm đón, biểu tượng và nhãn tách theo chiều dọc và dùng cùng tọa độ nguồn. Khi thiếu tuyến, hành trình và ghim xe hợp lệ vẫn hiển thị cùng nút thử lại. Khi chuyến hủy hoặc chưa có dữ liệu vị trí hợp lệ, bản đồ bỏ lớp đường đến điểm đón và biểu tượng xe. Web chỉ gọi theo lượt mở màn và khi người dùng bấm thử lại.

Nút **Xem vị trí tài xế** ở phần Hành trình của chi tiết chuyến mở lại cùng màn xác nhận qua `/customer/trips?bookingId=<id>&view=driver`. Màn này đọc booking theo quyền của phiên hiện tại. Khách có thể quay lại chi tiết bằng liên kết trên sidebar. Trên điện thoại, khi mở lại từ chi tiết, màn hình cuộn tới bản đồ.

Điểm đọc tiếp là `frontend/src/pages/customer/TripPage.tsx`, `ConfirmedBookingScreen.tsx`, `BookedTripMap.tsx`, `PlannerMap.tsx`, `vietmap-gl.ts` và `ride.gateway.ts`. Kiểm thử GL giả lập bảo vệ hai nguồn geometry, vị trí xe khi lỗi định tuyến, trạng thái hủy và ca trùng điểm.

`npm run check` đạt typecheck, lint, Vitest và build. Bộ bản đồ đạt 20/20 và gateway đạt 13/13. Vite cảnh báo hai chunk JavaScript vượt 500 kB. Chromium đã kiểm luồng đặt ô tô trên Docker 8080 và xe máy trên Vite 5173, đối chiếu tọa độ xe với PostgreSQL và hai lớp đường với dữ liệu VietMap. Cả hai cổng đã qua kiểm tra mở lại bản đồ từ lịch sử, F5, đăng nhập lại và mở liên kết cũ sau khi hủy chuyến. Kiểm tra trên khung 390 × 844 xác nhận nút và ghim xe nằm trong vùng nhìn thấy khi chuyển từ chi tiết sang bản đồ.

## Thông tin xe đã phân bổ · 05/12/2026

C5.5b, C6, lịch sử, chi tiết, biên lai, H1 và O2 đọc cùng trường hiển thị từ snapshot booking. Giao diện hiển thị tên tài xế đã lưu nếu có, kèm mẫu xe và mã xe từ catalog hoặc biển số khi API cung cấp đúng trường. Hệ thống báo đang chờ thông tin xe nếu booking đã xác nhận nhưng chưa có bản ghi phân xe. Radar biểu thị tiến trình xử lý và bản đồ chuyến chỉ hiển thị hành trình.

Màn tìm xe, xác nhận chuyến, hỗ trợ và lịch sử dùng mã `GSM-…` đầy đủ. Sao chép lấy đúng mã hiển thị. Tìm chuyến gửi mã người dùng nhập sau khi chuẩn hóa khoảng trắng, dấu gạch và chữ hoa. API chịu trách nhiệm tra cả mã cũ lẫn mã mới trong dữ liệu lưu. Màn báo giá bỏ hậu tố demo của tên phương tiện cũ. Màn đồng ý giữ nguyên văn bản nguồn và nội dung trình bày đã được server gắn hash.

Điểm đọc tiếp là `frontend/src/modules/booking/model/public-booking.ts`, `BookingPanel.tsx`, `TripPage.tsx`, `SupportJourney.tsx` và `CallWorkspacePage.tsx`. Kiểm thử frontend cập nhật ca snapshot thiếu xe, tên tài xế và mã cũ. Các ca Chromium dùng fixture đã cập nhật kỳ vọng cho mã hiển thị mới.

Typecheck, lint và build đạt. Sau khi khôi phục thời gian đón dự kiến trên popup, Vitest đạt 212/212. Build còn cảnh báo kích thước hai chunk JavaScript.

Chromium đã kiểm ô tô trên Docker 8080 và xe máy trên Vite 5173 với VietMap và PostgreSQL local. Đã đối chiếu tài xế, dòng xe và mã xe với đúng bản ghi phân bổ, kiểm ETA trên popup ở 1366 × 768, sao chép mã, tìm mã cũ, xem biên lai, tải lại, đăng nhập lại và hủy chuyến. Luồng đặt qua nhân viên được kiểm riêng trên PostgreSQL cô lập với VietMap fixture. Kiểm email OTP trên hai giao diện dùng hộp thư kiểm thử trong bộ nhớ, Redis và PostgreSQL cô lập.

## Chọn xe mặc định và thời hạn báo giá

C4 chọn phương án có thể đặt rẻ nhất trong nhóm đang dùng. Nếu giá bằng nhau, giữ thứ tự backend. Khi báo giá mới không còn xe trong nhóm cũ, C4 chuyển sang nhóm còn xe. Khách vẫn có thể mở tab hết xe để đọc lý do. Lựa chọn tay còn hợp lệ được giữ khi đổi tab hoặc nhận báo giá mới có cùng hạng xe. Nút **Tiếp tục với [tên xe]** chuyển sang xác nhận với đúng option. Lệnh đặt vẫn cần xác nhận riêng. [Luồng chọn xe](../../frontend/src/modules/booking/ui/BookingPanel.tsx) · [Quy tắc chọn phương án](../../frontend/src/modules/booking/model/service-option.ts)

Đồng hồ C4/C5 neo thời hạn backend theo `X-GSM-Request-Time` và thời gian request đo bằng `performance.now()`. Cùng ID chỉ giữ hoặc rút ngắn hạn đã nhận trong phiên, kể cả khi bản chiếu hoặc biên nhận được trả lại. Khi quay về tab, trang đọc lại thời hạn của đúng tài nguyên hiện tại. Môi trường demo và API cũ thiếu header neo theo `expires_at` và giờ máy tại lúc nhận. [Đồng hồ](../../frontend/src/modules/booking/model/ride-deadline.ts)

`npm run check` đạt 209 ca Vitest, typecheck, lint và build. Chromium C4 đạt 9 ca fixture gồm hai theme, bàn phím, nhóm hết xe, đổi từ ô tô sang xe máy và ngược lại sau khi lấy báo giá mới. Fixture thoại kiểm cùng phiên Bé Xanh khi hỏi giá, chọn xe và xác nhận. Vitest dùng đồng hồ kiểm thử cho phản hồi trễ 38 giây, đổi giờ hệ thống, replay cùng ID, mở lại trong phiên và báo giá mới. [Chromium C4](../../frontend/tests/live/c4-fare.spec.ts) · [Chromium thoại](../../frontend/tests/voice/desktop-flow.spec.ts) · [Kiểm thời hạn](../../frontend/src/modules/booking/model/ride-deadline.test.tsx)

Nghiệm thu Chromium trên Vite 5173 và Docker 8080 dùng API local. Từ C5, mở lại C4 giữ đúng hạng xe đã chọn cho cả ô tô và xe máy. Tiếp tục lần nữa trả về xác nhận cho đúng phương án và không tạo thêm chuyến hoặc báo giá. Ở C9, vùng bấm phủ cả hàng, hiệu ứng hover nằm trong nhãn và bàn phím mở/đóng được ở cả hai chế độ màu. Ca kiểm thời hạn dùng phản hồi trễ và mô phỏng lùi giờ máy hai phút.

Kiểm gợi ý C3 với VietMap thực tế trên cả hai cổng. Với từ khóa “bệnh viện đa khoa”, 5 gợi ý đầu đều ở Hà Nội khi điểm đón tại Gia Lâm và đều ở TP.HCM khi điểm đón tại TP.HCM. Từ Gia Lâm, truy vấn có tên “Thủ Đức” vẫn trả về kết quả ở TP.HCM.

## Tuyến đường sau khi đặt xe và nút Sửa hành trình

C4 và C5 dùng cùng kiểu nút phụ. Bấm Sửa hành trình mở lại hai địa chỉ đã chọn. Kiểm Chromium trên 5173 và 8080 với cả ô tô và xe máy, gồm F5 ở C9. API map-route trả đúng profile VietMap và tuyến theo đường phố. Khi dịch vụ chưa sẵn sàng, người dùng có thể thử lại. Typecheck, lint và 205 test frontend đạt. Bộ kiểm PostgreSQL/VietMap đạt 13 test với provider kiểm thử.

## Sidebar desktop và bản đồ chuyến đã đặt

### Bản đồ sát mép và nút thu mở desktop

C1/C2, C3, radar, C6 và O2 kéo chính lớp bản đồ đang dùng qua lề ngoài sidebar. Khung nhìn của ghim, tuyến và điều khiển vẫn theo cột lộ ra. Thu mở cập nhật padding của camera mà giữ tâm địa lý và mức zoom. Khi đổi kích thước cửa sổ và chưa có thao tác pan/zoom, bản đồ căn tuyến lại sau khi kích thước ổn định. C5 vốn đã có nền bản đồ toàn màn. C4 và C9 giữ bản đồ trong thẻ. Vùng trống của C4, C8/C9 và O1 dùng nền workspace. H1 dùng nền và họa tiết của trang hỗ trợ.

Nút 44 px nằm trong khoảng riêng cạnh sidebar và đứng yên khi cuộn nội dung C4, radar hoặc O2. Với C6 và radar, khi nút **Cuộc gọi** xuất hiện ở góc dưới phải, cụm điều khiển và nguồn bản đồ được nâng lên 68 px. Radar giữ tâm tại vị trí đón khi chỉnh zoom. Chi tiết chuyến dùng một cột ở breakpoint mà danh sách ẩn. [Lớp bản đồ](../../frontend/src/modules/booking/ui/map-stage.css) · [Camera](../../frontend/src/modules/booking/ui/vietmap-gl.ts) · [Khoảng cho nút thu mở](../../frontend/src/shared/ui/sidebar-controls.css)

Ở desktop từ 961 đến 1100 px, C4 cuộn toàn cột phương tiện để hiển thị trọn thẻ xe và tiếp cận các nút phía dưới. [Bố cục C4](../../frontend/src/modules/booking/ui/fare-screen.css)

Kiểm lại bằng Chromium ở 1440×900, 1366×768 và 1024×768. Luồng demo sáng/tối kiểm thẻ xe hiển thị đủ ở 1024 px, CTA bấm được và bản đồ minh họa kéo đủ bốn cạnh tại C3/radar/C6. Ca bàn phím kiểm H1 và cả hai nút O2. Ca C2 dùng mic và WebSocket fixture để kiểm cùng phiên khi thu mở. Typecheck, lint và build đạt. Bản cuối đạt 207/207 ca Vitest trên 43 file, gồm hồi quy camera khi radar chưa có ghim hoặc chỉ có một ghim.

Trên Vite `5173` và Docker `8080`, Chromium đã kiểm luồng nhập địa chỉ → chọn xe → xác nhận → radar → mã chuyến → chi tiết chuyến. Tuyến VietMap vẫn hiển thị sau F5 trong ca dùng API local và điều phối mô phỏng. Ở 1024×768 đã bấm chọn xe bằng chuột và cuộn tới nút **Tiếp tục**. Ở C6 và radar, cả hai nút zoom nhận click, cách nút **Cuộc gọi** 38 px trong khung đã đo. Khi thu mở H1/O2, hai trình duyệt dùng mic tổng hợp tiếp tục trao đổi âm thanh qua relay local.

### Khung sidebar và tuyến sau đặt xe

Sidebar nổi bo 30 px dùng chung nút thu mở, chuyển cột 290 ms bằng Tailwind `gsm:` và bỏ chuyển động khi hệ điều hành yêu cầu. Áp dụng cho C1/C2, C3, C4, radar, C6, danh sách ở C8/C9, H1, O1 và hai panel ở O2. C5 dùng hộp xác nhận trên bản đồ và giữ thao tác theo modal. Rail thu gọn dùng biểu tượng chức năng, riêng C2 có Bé Xanh với trạng thái mic từ `VoicePanel`. Nội dung chính vẫn được mount và tạm bỏ khỏi vòng focus bằng `inert`. Bản đồ chỉ resize khi đổi kích thước cột. [Khung dùng chung](../../frontend/src/shared/ui/SidebarControls.tsx) · [CSS](../../frontend/src/shared/ui/sidebar-controls.css)

C6 và C9 dùng chung `BookedTripMap`. Chỉ dùng tuyến hợp lệ theo đúng chuyến, call, quote và phương án xe. Cache một tuyến còn hạn trong RAM của phiên đăng nhập để giữ tuyến khi mở chi tiết ngay từ C6. Sau khi hết hạn hoặc tải lại trang, C6/C9 gọi GET /bookings/{booking_id}/map-route để tính lại đường theo loại xe đã đặt. Khi dịch vụ lỗi, khách có thể bấm Thử lại. Chuyến chỉ có một tọa độ vẫn thấy điểm đã biết. [Bản đồ chuyến](../../frontend/src/modules/booking/ui/BookedTripMap.tsx) · [Bộ nhớ theo phiên](../../frontend/src/modules/booking/api/RideProvider.tsx)

Các ca kiểm nằm ở `RouteMap.test.tsx`, `customer-rail.spec.ts` (âm thanh tổng hợp và WebSocket fixture), `workspace.spec.ts` và `p1-keyboard.spec.ts` (demo). Không yêu cầu migration hoặc thay đổi hợp đồng.

Trước bản sửa tuyến hết hạn, QA độc lập trên Vite 5173 và Docker 8080 đã kiểm thu mở H1/O2 qua API và relay thật với hai trình duyệt dùng nguồn mic tổng hợp. Mỗi bên giữ một socket, ticket và track, PCM hai chiều chạy xuyên các lần thu mở và được giải phóng khi kết thúc. C2 giữ mic, âm thanh và hội thoại khi thu mở với fixture; phần này chưa dùng AI provider thật. Trên 5173, tuyến VietMap C6 → C9 giữ đủ 40 tọa độ theo xe. Sau F5, báo giá đã dùng và màn chi tiết chuyển sang nét đứt có nhãn. Hai ghim, bước xác nhận, radar, sao chép mã và booking mô phỏng được kiểm qua một POST 201.

`npm run typecheck`, `npm run lint`, `npm run build` và `npx vitest run --pool=threads --maxWorkers=2` đã đạt, gồm 205 test trên 43 file. Chromium `customer-rail.spec.ts` đã đạt. Ở 1366×768 khi đang chọn địa chỉ, vùng đọc hội thoại cao 90 px, footer còn trong viewport ở hai theme. Rail thu gọn rộng 70 px ở 1440×900. Demo Chromium đạt 19/22 ở lượt gộp và cả ba ca còn lại đạt khi chạy riêng. Ca khôi phục báo giá dùng nút Back của trình duyệt. Link **Gọi trợ lý** chủ động đưa khách về màn chính. `python -X utf8 scripts/check_docs.py` và `git diff --check` đã đạt.

Lượt nghiệm thu sidebar trước bản sửa tuyến hết hạn chạy chung `workspace.spec.ts` và `p1-keyboard.spec.ts` với `--workers=1 --retries=0`. Cả 22/22 ca Chromium đạt trong khoảng 2 phút. Trên Docker 8080, luồng đặt thử C3 → C9 giữ tuyến VietMap khi mở chi tiết, sau F5 hiện đường tham khảo có nhãn. Trên cả 5173 và 8080, sidebar mở lại đúng ở màn trợ lý, danh sách chuyến và hàng chờ. Tại 1440×900, vùng bản đồ màn trợ lý rộng từ 1066 lên 1348 px khi thu sidebar trong cả hai giao diện sáng và tối.

## Popup hồ sơ sau đăng nhập OTP

Vite cổng 5173 dùng API Docker cổng 8080. Bản API cũ ở 1.15.0 trả 404 cho `/api/v1/auth/profile` trong khi `/api/v1/auth/me` trả 401 khi thiếu Bearer. Cơ sở dữ liệu đang ở migration 015 tại thời điểm tái hiện. Bản web hiển thị lỗi phiên bản riêng và giữ **Thử lại** để đọc hồ sơ thật sau khi API được cập nhật. [Cách chạy local](LOCAL_DOCKER.md)

Docker local đã đồng bộ API và web lên bản REST 1.16.0 với DB giữ nguyên volume, 22 tài khoản và 16 booking theo cùng ID. GET hồ sơ qua Nginx trả 200 với tài khoản seed QA của cả hai vai. [Bàn giao backend](BE_HANDOFF.md#hồ-sơ-tài-khoản--04122026)

Ngày 05/12/2026, trên `g08va.duckdns.org`, yêu cầu GET chưa đăng nhập tới `/api/v1/auth/me` trả 401, còn `/api/v1/auth/profile` trả 404. Khi redeploy, chạy migration đến 017 trên database hiện có và phát hành API cùng phiên bản với web. Kiểm lại bằng tài khoản OTP thử nghiệm qua tên miền thật, mở **Tài khoản → Thông tin cá nhân** và đối chiếu email.

Chromium HTTP và HTTPS chạy OTP email qua FastAPI, PostgreSQL, Redis và hộp thư SMTP QA. Kiểm thông báo khi API trả 404 và nút thử lại, email chỉ đọc, lưu tên và avatar qua Cloudinary fixture, link lịch sử, đăng xuất và đăng nhập lại giữ đúng ID. Khách B nhận hồ sơ riêng và tổng đài viên không có bộ đếm chuyến. Tám ca Chromium hủy chuyến dùng HTTP fixture đạt. [Kịch bản OTP](../../tests/test_api/test_gsm_web_session.py) · [Kịch bản hủy chuyến](../../frontend/tests/live/booking-cancellation.spec.ts)

## Chọn và xác minh địa chỉ C3

C3 giữ thao tác mới nhất theo từng ô khi một lệnh đang chờ mạng. Lệnh ghi chạy lần lượt theo revision của phiên. Khi revision đã đổi, C3 tra lại token theo cùng `place_ref`. Khi người dùng sửa điểm đã lưu, C3 xóa điểm cũ ở server trước khi mở lại bước định tuyến hoặc tính giá. Kết quả đến muộn không thay nội dung ô đang sửa. Ô vẫn nhận thao tác trong lúc xác minh và giữ focus sau khi chọn bằng chuột hoặc bàn phím.

Khi thiếu số nhà, C3 hướng dẫn thêm khu vực hoặc bấm **Tìm theo tên đường** để xem ghim đường. Người dùng vẫn phải tự chọn ghim. Lỗi tuyến, timeout và lỗi xác minh có toast kèm bước tiếp theo. [Controller](../../frontend/src/modules/booking/model/useBookingController.ts) · [Ô địa chỉ](../../frontend/src/modules/booking/ui/AddressField.tsx)

Chạy `customer-route.spec.ts` và `google-nonvoice.spec.ts` với `playwright.live.config.ts` để kiểm lỗi theo ô, bấm lặp, lỗi đến muộn, định tuyến và GPS. Với FastAPI và PostgreSQL QA, chọn `GSM_INTEGRATION_SCENARIO=address-intent,route-preview,address-identity` ở profile `pilot-fixture` để kiểm số nhà, click/Tab/Enter, ghim trùng tên, hai thao tác mới trong lúc phản hồi ghi ghim cũ còn treo, cùng `place_ref` từ snapshot đến C4. Cước và điều phối trong ca QA là mô phỏng. [Cách chạy bộ tích hợp](../../scripts/gsm_integration/README.md)

## Bố cục desktop hội thoại C2

Quốc duyệt chỉnh bố cục desktop trước khi sửa tìm và xác minh địa chỉ. Hạng mục lưu địa điểm quen thuộc đã được rút khỏi phạm vi.

Lượt kiểm độc lập dùng mức zoom tab Chromium thật 100%, 125% và 150%, với bốn kích thước cửa sổ từ 1366×768 đến 2560×1440, hai theme và hội thoại rỗng, ngắn, dài. Cả 72 tổ hợp đều truy cập được nút nhập tay và kết thúc, giữ một phiên thu âm mô phỏng và không tràn ngang. Khi có hội thoại dài, vùng đọc đo được 76 CSS px ở 1366×768/150% và 757 CSS px ở 2560×1440/100%. SDK VietMap chạy với dữ liệu bản đồ tổng hợp ở bốn kích thước đều giữ tâm Hà Nội, zoom 13 khi chưa có GPS hoặc điểm đã chọn.

Trước đây cột thoại dừng ở 440 px và danh sách hội thoại có trần 190 px. Cột C1–C2 giờ lấy khoảng 26% trong giới hạn 320–720 px. Khi đang gọi, danh sách lấp phần còn lại giữa cụm điều khiển và nút kết thúc. Khi có gợi ý địa chỉ, cụm chọn cuộn riêng cùng với thẻ hội thoại. Khi khung ngang thấp, Bé Xanh và cụm micro thu gọn để nhường chỗ cho nội dung. `TranscriptPanel` giữ cuối hội thoại khi đang theo dõi lời mới và giữ vị trí nếu khách đã cuộn lên đọc. [Điểm vào C1–C2](../../frontend/src/pages/customer/CallPage.tsx) · [Bố cục](../../frontend/src/pages/customer/voice-call-screen.css) · [Cuộn hội thoại](../../frontend/src/modules/voice/ui/TranscriptPanel.tsx)

Bản đồ khi chưa có điểm dùng tâm Hà Nội ở zoom 13. Chromium chạy SDK VietMap WebGL với lớp bản đồ tổng hợp, API và PostgreSQL QA. Ca C1 chưa có GPS/điểm không tái hiện khung nhìn châu lục. Ca C3 kiểm sửa nhanh, đổi loại xe, lỗi tuyến, thử lại và quay về C2 cùng bản nháp. [Khởi tạo bản đồ](../../frontend/src/modules/booking/ui/vietmap-gl.ts) · [Kịch bản bản đồ](../../scripts/gsm_integration/README.md)

Ca [Chromium C1–C2](../../frontend/tests/voice/customer-rail.spec.ts) kiểm hai theme với hội thoại rỗng, ngắn và 22 lượt. Kích thước gốc 1366×768, 1440×900, 1920×1080 và 2560×1440 được đo theo viewport CSS tương đương 100%, 125% và 150%. Ở 2560×1440, cột trái rộng 666 px và danh sách hội thoại khi gọi cao 757 px. Ở hai khung tương đương zoom 150% trên laptop (911×512 và 960×600), danh sách cao 73 và 158 px. Cả hai nút Nhập bằng tay và Kết thúc cuộc gọi nằm trong khung nhìn. Đổi kích thước khi đang thu giữ focus và phiên mic. Kiểm phần thoại dùng WebSocket và PCM tổng hợp.

Ba spec Playwright đạt 23/23. Frontend đạt typecheck, lint, 202 ca Vitest và build production. Chạy lại từ `frontend/` bằng `npm exec -- playwright test -c playwright.voice.config.ts customer-rail.spec.ts desktop-flow.spec.ts wire.spec.ts`. Đặt `GSM_CALL_REVIEW_DIR` trỏ đến một thư mục kết quả cục bộ đã tạo để lưu ảnh và số đo.

## Dừng đặt và hủy chuyến

Hai nút trong hộp xác nhận chia đều hàng thao tác. **Giữ chuyến** dùng màu CTA của popup theo theme và biểu tượng khiên. **Hủy chuyến** dùng gradient hồng đỏ và dấu ×. Hai nhãn vẫn nằm trên một dòng ở 390 px. Tám ca Chromium kiểm hai theme, focus ban đầu và khi đóng, giữ chuyến không phát POST, gửi lặp, hết hạn và đối soát khi mất mạng. [Component và trạng thái nút](../../frontend/src/modules/booking/ui/BookingCancellation.tsx) · [Kiểm thử](../../frontend/tests/live/booking-cancellation.spec.ts)

`BookingPanel` gọi `endCall` với `draft_only: true` ở bước sửa tuyến, báo giá hoặc xác nhận trước khi gửi. Khi radar đã chờ, dùng operation và booking hiện tại để đối soát. Nếu đang chờ kết quả thì giữ màn và không gửi lại lệnh tạo chuyến khi khách chọn dừng. Khi xác nhận thất bại thì kết thúc nháp. Khi đã đặt thành công thì mở xác nhận hủy trên kết quả chuyến. `BookingCancellation` tái sử dụng native dialog, dùng thời hạn của API và đọc lại cùng chuyến khi mất phản hồi. TripPage cập nhật đồng thời chi tiết và hàng lịch sử theo phản hồi `CANCELLED`. [Dialog](../../frontend/src/modules/booking/ui/BookingCancellation.tsx) · [Kiểm Chromium](../../frontend/tests/live/booking-cancellation.spec.ts)

Chromium chạy HTTP fixture cho ba ca hủy, bảy ca C4 và bốn ca đặt/đối soát radar. Kiểm bàn phím, giao diện Tối 390 px, reload giữ hạn và mất phản hồi hủy. Vitest đạt 200 ca. Lượt này kiểm riêng API với PostgreSQL thật và web với fixture. Chưa chạy chung trình duyệt và backend trong một ca có thiết bị thật.

Lượt rà UX giữ dòng “Đã hết thời gian hủy chuyến” sau khi hết hạn. Khi đóng dialog, focus về nút gốc hoặc dòng trạng thái nếu nút đã hết hiệu lực. Đồng hồ tính từ lúc gateway nhận phản hồi GET đúng chuyến, trừ thời gian đã trôi khi khách còn ở radar, cập nhật theo ranh giới giây và dừng ở 0. Trạng thái mất phản hồi giữ thao tác kiểm tra chuyến. Nút hủy ở C6 dùng màu nguy hiểm và hover chung. Trên desktop, nút xem chi tiết đứng riêng và hai nút còn lại ở hàng kế tiếp. Sáu ca Chromium dùng fixture kiểm reload, địa chỉ dài ở 390 px, hết hạn, lỗi từ server và mất kết nối. Frontend check đạt 202 Vitest, typecheck, lint và build. [Đồng hồ](../../frontend/src/modules/booking/model/booking-cancellation-clock.ts)

Ca `booking-cancellation` chạy Chromium → FastAPI → PostgreSQL cô lập ở 1366 × 768. Hủy thành công từ cả màn nhận mã và màn chi tiết, mỗi mã giữ đúng một bản ghi chuyển sang `CANCELLED`. Ba nút C6 nằm hoàn toàn trong viewport và nút hủy có màu nghỉ riêng, hover chung trong hai theme. Bản đồ dùng fixture VietMap và đội xe mô phỏng. [Lệnh chạy tích hợp](../../scripts/gsm_integration/README.md)

Khi khách yêu cầu dừng và đối soát tạo chuyến trả 404, chạy `END_CALL` với `draft_only: true`. Nếu booking thắng trước, đọc đúng chuyến và mở xác nhận hủy. Khi mất phản hồi của lệnh dừng, đối soát hoặc gửi lại đúng `END_CALL` với cùng khóa. Nếu operation báo thành công mà thiếu ID, kiểm chuyến theo call và ID xác nhận trước khi hiển thị. C6 sau khi hủy chuyển tới chi tiết đúng mã và tập trung vào tiêu đề chuyến. [Kịch bản hồi quy radar](../../frontend/tests/voice/desktop-flow.spec.ts)

Bảy ca đặt và đối soát radar đã qua Chromium fixture. Các ca chọn dừng giữ đúng một POST tạo chuyến và không phát POST hủy. Kịch bản tích hợp chạy lại sau khi đổi điều hướng C6, xác nhận URL, focus tiêu đề và trạng thái `Đã hủy` tại cả hai đường vào.

## Hiệu ứng hover của nút

Header dùng dải màu quét 550 ms và phóng nhẹ trong 170 ms. Các nút trong luồng đăng nhập, đặt xe, hỗ trợ và hồ sơ dùng lại hiệu ứng này. Hàng trong menu phóng ít hơn để vừa khoảng cách giữa hai mục. Khi bật giảm chuyển động, phản hồi màu vẫn hiển thị. [CSS dùng chung](../../frontend/src/shared/styles/workspace-palette.css)

Các hàng mở rộng **Thông tin xe và người đi**, **Chi tiết hành trình** và **Xem hội thoại** tô gradient bo tròn quanh nhãn. Cả hàng vẫn nhận chuột và bàn phím qua `<summary>`. Ca demo C9 kiểm hover từ khoảng trống của hàng, Enter mở/đóng và không chạy dải quét khi bật giảm chuyển động. [Hồi quy Chromium](../../frontend/tests/e2e/workspace.spec.ts)

Chromium đã kiểm tra hover hai theme trên header, menu Tài khoản và popup hồ sơ. Sáu kịch bản báo giá và hai kịch bản lịch sử chuyến đều đạt. Kiểm tra nút tiếp tục ở màn báo giá đợi hiệu ứng kết thúc trước khi so vị trí và kích thước với trạng thái ban đầu.

Đã kiểm tra nút phóng to và thu nhỏ bằng VietMap GL với bản đồ kiểm thử ở cả hai theme. Biểu tượng vẫn hiện và thao tác bấm đổi đúng mức zoom. Luồng demo khách và tổng đài viên, bộ kiểm thử chuyển động và đổi theme đều đạt trên Chromium.

## Popup Thông tin cá nhân

Nút Tài khoản dùng avatar đã lưu của phiên đăng nhập, với vùng hình cố định 32 px và bánh răng dự phòng. Đã đo tâm popup bằng Chromium tại 1366×850, 360×568 và 390×568, kiểm tra cập nhật header sau khi lưu, tải lại trang và URL ảnh lỗi.

Popup dùng chung cho khách và tổng đài viên. Hai nút camera và đổi ảnh cùng mở bộ chọn tệp. Khi lưu thất bại, người dùng có thể thử lại với ảnh đã chọn. Ở màn hình thấp, phần nội dung cuộn riêng để nút đóng và lưu luôn dễ tiếp cận. [Component](../../frontend/src/pages/account/AccountProfileDialog.tsx) · [Kiểu hiển thị sáng và tối](../../frontend/src/pages/account/account-profile.css) · [Biểu tượng](../../frontend/src/shared/ui/DesktopIcon.tsx)

Đã kiểm trên Chromium ở cả hai theme, gồm chiều rộng 360 và 390 px, focus bàn phím, xem trước ảnh, thử lại sau lỗi tải ảnh hoặc lưu hồ sơ và mở lịch sử chuyến. Kiểm tra này dùng phản hồi API hồ sơ và Cloudinary mô phỏng. Frontend qua 200 bài kiểm thử và build thành công.

## Hồ sơ cá nhân · 04/12/2026

Menu có hai mục **Thông tin cá nhân** và **Đăng xuất**. Popup hiển thị email đăng nhập, tên và ảnh. Khách mở lịch sử bằng số chuyến đã đặt. Các biến public lúc build gồm `VITE_CLOUDINARY_CLOUD_NAME`, `VITE_CLOUDINARY_UPLOAD_PRESET` và `VITE_CLOUDINARY_FOLDER`. Preset cần cho phép unsigned upload. Web gửi ảnh khi bấm lưu rồi cập nhật URL và tên qua API. Khi thử lại việc lưu hồ sơ, web tái sử dụng URL đã tải thành công. [Popup](../../frontend/src/pages/account/AccountProfileDialog.tsx) · [Cấu hình frontend](../../frontend/.env.example)

Chromium HTTP/HTTPS đã kiểm đăng nhập OTP, sửa tên và ảnh, thử lại sau lỗi upload, tải lại trang, mở lịch sử và đăng xuất với PostgreSQL và Redis cô lập. Phản hồi Cloudinary và ảnh CDN dùng fixture. [Kiểm thử hồ sơ trên trình duyệt](../../frontend/tests/live/account-profile-check.mjs)

## Menu Tài khoản · 04/12/2026

Trước khi sửa, mở menu trên Chromium ở chiều rộng 1440 px làm header tăng từ 89 lên 115 px. Ở 390 px với vai trò tổng đài viên, nút đổi vai trò tràn mép trái 36 px. [WorkspaceLayout](../../frontend/src/app/layouts/WorkspaceLayout.tsx) đặt nút và liên kết chính sách vào cùng một bảng bên dưới Tài khoản. [CSS header](../../frontend/src/shared/styles/workspace-palette.css) căn bảng vào cạnh phải và cho từng mục vùng bấm cao ít nhất 44 px. Escape đóng bảng và trả focus về Tài khoản.

Chromium local đã kiểm hai vai trò ở 9 chiều rộng từ 320 đến 1440 px. Header giữ nguyên chiều cao khi mở và cả hai mục nhận được click. Hai bộ workspace và bàn phím đạt 22/22, gồm [ca hồi quy menu](../../frontend/tests/e2e/workspace.spec.ts). Ca OTP qua HTTP fixture đạt cả bước đăng xuất. Ảnh sáng và tối ở `frontend/test-results/account-menu/`. Bản sửa đã kiểm trên mã nguồn local.

## Đăng nhập công khai qua email · 04/12/2026

`/login` chỉ hiển thị Email ở cả hai theme, kể cả khi API báo `EMULATOR`. Form bỏ qua challenge điện thoại cũ ở bước khôi phục. Cấu hình Firebase, API SMS và test riêng của form điện thoại vẫn được giữ. Kịch bản QA relay dùng API Emulator trên loopback để tạo phiên thử nghiệm. Đã kiểm giao diện đóng gói trên cổng 8080, 37 ca Chromium về OTP, báo giá và ranh giới phiên, cùng ba lượt chạy ca thoại mini dùng fixture.

## Thanh Cuộc gọi tại bước đặt xe · 04/12/2026

Trong `/customer/call`, thanh Cuộc gọi mở ngang tại góc phải của panel báo giá C4. C5 xác nhận, C5.5a quét/đối soát, C5.5b tìm thấy xe và C6 kết quả dùng vị trí nổi góc phải dưới. Một VoicePanel sở hữu transport và đưa cùng bộ điều khiển tới vị trí của màn hiện tại. Mở, thu gọn và Escape chỉ đổi giao diện. Nút micro dùng phiên hiện tại, còn cúp máy ngắt âm thanh mà giữ dữ liệu chuyến. Profile HUMAN_ONLY thông báo Bé Xanh chưa sẵn sàng, H1/O2 giữ luồng thoại người–người.

Lời chọn một phương án phù hợp đi qua graph và xuất hiện ở bước xác nhận với đúng xe. Giá hỏi trên tuyến hiện tại lấy từ quote còn hiệu lực. Graph giữ điều kiện xác nhận bằng lời hoặc xác nhận trên màn hình trước khi đặt. Khi đã có booking, cùng phiên dùng để hỏi hoặc tra cứu và các lệnh đổi/đặt tiếp chịu khóa booking hiện có. Kịch bản Chromium dùng mic/PCM, đồng hồ phát và WebSocket fixture. Kiểm thử graph thực thi ý định từ transcript fixture riêng. [Ca Chromium](../../frontend/tests/voice/desktop-flow.spec.ts) · [Ca graph](../../tests/test_api/test_voice_booking_graph.py)

`npm run check` đạt typecheck, lint, 201 Vitest và build. Bộ graph/consent đạt 161 ca và 124 subtest. Chromium C4 đạt 6/6, bộ voice đạt 17/17 ở lượt cuối. Ca thanh mini xác nhận giá và xe trên cùng phiên, không tạo booking trước đồng ý, giữ kết quả sau khi cúp máy và kiểm các nút ở 1.024 × 768. Chưa nghiệm thu với STT/TTS thật và thiết bị thật.

Nút C4 thu gọn nằm cùng hàng badge. Khi mở, thanh đi xuống 60 px rồi nở sang trái trong tổng cộng 240 ms. Khoảng dưới badge mở cùng nhịp trượt và co về 0 px khi đóng, đưa bản đồ, đồng hồ báo giá và thẻ hành trình về bố cục thu gọn. Reduced motion chuyển trực tiếp. Tại C5–C6 thanh dùng góc phải dưới và nở ngang. Ba cột Tailwind `gsm:` giữ nút cúp 44 × 44 px và nút Bé Xanh 72 × 44 px, cách 10 px. Nút chỉ nhận focus khi hiện. Ca Chromium kiểm từng khung ở Sáng 1.440 × 900 và Tối 1.024 × 768, mở/thu liên tiếp, Tab/Escape, báo giá trên cùng phiên, CTA C5 và các nút xem chuyến C5.5b/C6.

## Hồi quy đặt xe và hỗ trợ · 04/12/2026

Ca đặt lại kiểm hai điểm lưu sẵn và yêu cầu báo giá mới. Ca radar giữ kết quả server cho tới khi đo bố cục cả hai kích thước desktop, vẫn đo tối thiểu năm giây và kiểm một POST đặt xe. Ca sự kiện đặt xe của AI vẫn kiểm trường hợp server báo thành công ngay. Kịch bản hai vai đọc trạng thái mic từ nút và địa chỉ từ snapshot phiên đã lưu. Mỗi lượt local có kiểm duplex dưới tải trước và sau lần mất mạng dài. [Kiểm demo](../../frontend/tests/e2e/workspace.spec.ts) · [Kiểm radar](../../frontend/tests/voice/desktop-flow.spec.ts) · [Hai trình duyệt](../../scripts/gsm_integration/human-relay-qa.cjs)

Bộ Chromium voice đạt 17/17. Demo đạt 74/75, gồm ca đặt lại. Ca trace linh vật sau đổi visibility hết thời gian khi chạy cả bộ và đạt khi chạy riêng. Typecheck và lint đạt.

## Header và lối tắt Cuộc gọi

Menu Tài khoản dùng biểu tượng bánh răng. Điều hướng, Gặp nhân viên, Tài khoản và nút giao diện dùng cùng hiệu ứng hover của workspace. Chế độ giảm chuyển động vẫn có phản hồi màu và focus.

Ở mốc 03/12, hai vị trí nút Cuộc gọi dùng luồng về trang chính theo logo. Từ 04/12, xem [thanh Cuộc gọi tại bước đặt xe](#thanh-cuộc-gọi-tại-bước-đặt-xe--04122026).

`npm run check` đạt 201 Vitest và build. Chromium C4 đạt 6/6, gồm hover Sáng/Tối, giảm chuyển động và về trang chính khi thoại tắt. Ca C6 kiểm một phiên mới sau khi phiên cũ kết thúc qua HTTP/WebSocket fixture và mic Chromium giả lập.

## C3 · Tuyến với điểm đã lưu

Khi mở nhập tay sau GPS hoặc thoại, một đầu tuyến có thể còn trong `state_snapshot.route` dù tập ứng viên trống. C3 nhận điểm đã lưu để hiển thị dấu chọn, yêu cầu `route-preview` và mở nút xem giá. Nếu điểm đã lưu thiếu ID ứng viên hoặc tập ứng viên hết hạn, thao tác xác nhận gửi revision và để API dùng địa chỉ lưu của ô đó. Chromium kiểm cả hai đầu tuyến và thử lại báo giá trên revision đã chốt. [Kiểm C3](../../frontend/tests/live/customer-route.spec.ts)

C3 ghi lỗi tại đúng ô và dùng một toast cho kết quả xác minh mới nhất. Lỗi phạm vi cũ, ngoài Việt Nam, thiếu tọa độ, gợi ý hết hạn và dịch vụ tra cứu có nội dung riêng. GPS dùng cùng phân loại, O2 giải thích lỗi địa chỉ từ ca được phân công. Chromium trên bản Docker 8080 và Vite 5173 đã chọn hai địa danh công cộng cho từng tuyến ở khu vực Dĩ An và Hà Nội, xem trước cả hai loại xe và nhận HTTP 201 với bốn phương án mỗi lượt qua VietMap thật và danh mục giá mô phỏng. Ca ngoài Việt Nam và tọa độ biển chưa xác minh dùng GPS tổng hợp gọi API thật. Bộ kiểm C3 bổ sung phản hồi giả lập cho lỗi cụ thể, bấm lặp và kết quả về muộn.

Chromium đạt 12 ca C3/GPS và một ca O2 với fixture. Typecheck, lint và build web Docker đều đạt.

## Rà luồng desktop C2–C9, A1–A2 và hỗ trợ · 03/12/2026

| Mã | Xử lý và bằng chứng |
| --- | --- |
| 2A, 3B–3C | Radio C2 và combobox C3 giữ nguyên nhãn, thứ tự và ID. Phần khác nhau của các nhãn gần nhau được in đậm. Transcript C2 dùng tên Bé Xanh và mép màu theo vai ở lượt mới nhất. Ghim VietMap có nhãn Điểm đón/Điểm đến. C2 rail và hai ca HTTP C3 đã qua Chromium. |
| 2B–2C, 5A–5C | Nhịp dòng và ghim lấy từ điểm đã lưu của cùng phiên, ưu tiên snapshot khi ứng viên cũ còn trong danh sách. C2 chỉ yêu cầu `route-preview` khi có bản đồ cấu hình và đủ hai điểm đã lưu. C2/C3 dùng geometry đúng revision, hủy phản hồi cũ, chạy vệt một lần và để tuyến tĩnh ở reduced motion. Trình duyệt bỏ qua tự căn khung trong lúc kéo. |
| 4B | Ba ca Chromium xác nhận luồng đặt tay, sự kiện booking AI và thử lại sau mất phản hồi. Radar chờ đủ năm giây và trạng thái server. C6 dùng mã, xe và giá từ booking. Unit hiện có kiểm copy thành công và trường hợp trình duyệt từ chối clipboard. |
| 4A | Bốn ca OTP với HTTP fixture kiểm focus, dán mã có số 0 ở đầu, cooldown/gửi lại và vị trí thao tác trên desktop. Dùng lại giao diện đang có. |
| 4C | C8/C9 giữ đúng booking khi phản hồi về trễ, khôi phục focus và cuộn danh sách. Khi có bản đồ thật, hai nút Điểm đón/Điểm đến căn camera về đúng tọa độ. Đổi chuyến dựng lại chi tiết theo ID mới. |
| 4D | Tải nền O1 giữ thứ tự hiển thị. Nút Có ca mới nhận thao tác bàn phím. Hàng vắng trong phản hồi phân trang vẫn được giữ đến khi có kết quả đầy đủ, thao tác cập nhật hoặc xác nhận xung đột khi nhận. |
| 4E | H1/O2 giữ ghim vị trí chia sẻ riêng với điểm đón đã chốt. Ghim chia sẻ hết tuổi theo cấu hình từ `/ready` và tự ẩn. Ca mất quyền vẫn gỡ dữ liệu qua cơ chế phân công hiện có. Hai ca Chromium hỗ trợ và ca 403/404 với HTTP fixture đạt. |

Giữ nền hiện tại và quyền microphone. Chromium dùng tài khoản, HTTP/WebSocket và PCM tổng hợp. Bài chạy WebGL dùng VietMap GL với style GeoJSON thử. C4 đã có đối chiếu kỹ thuật, trạng thái duyệt mỹ thuật vẫn ghi riêng.

Ca WebGL C2 dùng cùng một phiên, ticket và socket khi mic đang gửi PCM và khách kéo bản đồ. Sau hai lần đổi điểm đến, có đúng một yêu cầu xem tuyến cho mỗi revision. Phản hồi đầu bị giữ đến khi tuyến cuối lên bản đồ. Dọn vệt khi hủy hoặc tháo map, kể cả lúc đổi theme. Đã lưu video và ảnh Sáng/Tối trong thư mục QA ngoài repo. Ca bổ sung C8/C9 dùng WebGL thử để nhấn Điểm đón bằng Enter, nhấn Điểm đến bằng chuột, rồi kiểm focus đúng khi quay lại danh sách.

Tailwind `gsm:` được dùng cho nhấn nhãn địa chỉ, mép lượt thoại mới, focus và trạng thái nhấn của nút C9/O1. Các stylesheet quét đúng component bằng `@source` và giữ Preflight tắt. Chuyển cảnh và vệt tuyến dùng Framer Motion/VietMap GL. A1/A2 và C5/C6 tiếp tục dùng các điều khiển đã có.

Kiểm bản cuối bằng `npm --prefix frontend run check`: typecheck, lint, 200 Vitest và build đều đạt. Build có cảnh báo kích thước chunk. Chromium đã kiểm có chọn lọc theo từng màn, gồm C2/C3 reduced motion và C9 có bản đồ. Thay đổi nằm ở Quoosc local.

## Kiểm ứng viên phát hành · 03/12/2026

Build web dùng Vite same-origin và đóng dấu `gsm-release-sha`. Hộp thoại trạng thái có tên riêng, trả focus và dùng token Light/Dark. Suite Chromium đọc mã chuyến trong phiếu xác nhận hoặc trang kết quả để tránh đếm trùng toast. Phép đo tương phản kiểm các điểm màu và mẫu giữa chúng khi nền là gradient. Ca zoom dùng viewport CSS 720×450 ở tỷ lệ điểm ảnh 2 cho màn hình 1440×900.

Khi phiên mất hiệu lực trong lúc đặt, workspace được dựng lại nhưng tham chiếu đối soát vẫn ở bộ nhớ của tab. Chỉ phiên của cùng tài khoản nhận lại tham chiếu. Chromium kiểm đổi tài khoản rồi đăng nhập lại đúng người, đọc operation, lấy mã chuyến và gửi đúng một POST đặt xe. Tài khoản khác gửi 0 lượt đọc operation đó. [Ca kiểm](../../frontend/tests/live/boundary.spec.ts)

Gateway demo áp dụng cùng quyền đọc chi tiết chuyến theo ca đang phân công như API. Sau khi khách đã đặt xe rồi yêu cầu hỗ trợ, tổng đài viên được phân công thấy cùng mã chuyến trước và sau khi đổi Sáng/Tối. Danh sách lịch sử vẫn thuộc khách. [Kiểm quyền](../../frontend/src/modules/booking/api/demo-ride.gateway.test.ts) · [Ca Chromium](../../frontend/tests/e2e/theme.spec.ts)

O2 có một bộ polling cho ca theo nhịp 2,5 giây. Nếu lượt đọc chi tiết trả 403/404, dữ liệu và thao tác của ca được gỡ ngay. Kết quả cũ bị loại theo phiên phân công. Fixture Chromium xác nhận bản cũ gửi thêm sáu lượt đọc ca trong 400 ms dù đồng hồ trình duyệt đứng yên. Bản sửa chờ nhịp kế tiếp và chỉ khôi phục mã chuyến khi API cho đọc lại. [Hồi quy O2](../../frontend/tests/live/boundary.spec.ts)

Node 22 trên Linux đạt typecheck, lint, 196 Vitest và build. Bộ Chromium demo đạt 75/75. Sau bản sửa polling O2, cả bốn ca demo liên quan được chạy lại và đạt. Chromium cấu hình live với HTTP fixture đạt 51/51 trên bản cuối, gồm C3/C4, đối soát booking và đọc lại ca O2. Các kích thước desktop/mobile đến từ suite hiện có.

## Chọn xe và báo giá C4 · 03/12/2026

- **Hover C4.** Thẻ xe có viền và bóng theo theme. Hình xe nhích lên và phóng nhẹ trong 150 ms. Tab loại xe sáng viền trên, các nút thao tác phản hồi qua độ sáng. Tailwind `gsm:` dùng phạm vi C4. Reduced motion bỏ dịch chuyển hình xe và giữ phản hồi tĩnh. Ca Chromium kiểm cả hai theme, xe hết và vị trí giá/nút khi đổi lựa chọn.

- **Căn tâm dấu chọn C4.** Vòng viền và nền chọn nằm trên cùng một phần tử 26×26 px. Flex căn dấu tích vào tâm. Radio và chuyển động 180 ms giữ hành vi hiện có. Kịch bản HTTP C4 đo tâm trên thẻ 281.696 đ ở cả hai theme sau khi đổi lựa chọn, và kiểm lại ở 390×844 với chế độ giảm chuyển động. Ảnh Dark nằm tại `frontend/test-results/c4-centering/C4-281696-dark.png`.
- **1A–1D.** Chọn xe bằng chuột và phím mũi tên. Giá 98.000 đ và 128.000 đ giữ cùng cỡ, số tabular và vị trí khi đổi xe. CTA giữ vị trí và gửi đúng mã xe cuối cùng. ETA đón và thời gian đi đọc ở hai dòng. Kiểm nhãn giá với hai xe hợp lệ, một xe, xe rẻ nhất hết xe, các xe đồng giá và lựa chọn bị khóa. Kiểm trường dữ liệu thiếu ở component.
- **3A, 3C, 5A–5C.** CTA dùng token Light/Dark, chấm điểm đón trong tóm tắt dùng vàng `#FFB800`. Cụm hết hạn gọi `POST /calls/{id}/quotes` đúng revision qua gateway, sau đó yêu cầu xác nhận dùng mã báo giá mới. Chromium kiểm màn 390×844, tên xe dài và chế độ giảm chuyển động. So sánh bốn cặp ảnh Login và màn bản đồ minh họa sáng/tối ở 1440×900 bằng SHA-256, cả bốn cặp khớp. Màu nền đã duyệt của trang, sidebar, thẻ và họa tiết dùng CSS hiện có.
- **Nguồn Cineon `49ae2b9`.** `src/components/movies/MovieCard.jsx` áp dụng `group`, transition, nâng thẻ và đổi bóng khi hover. `src/components/promotions/PromoHighlight.jsx` áp dụng cặp hover/active trên CTA và đổi trạng thái dot theo index. C4 giữ mẫu biến thể hover/active, thu hiệu ứng về viền hàng và phản hồi độ sáng nút. Giá trị màu lấy từ token GSM-08. Chuyển dấu tích bằng Framer Motion `layoutId`, focus của radio và tiêu chí gắn nhãn giá là phần viết mới. Đích là [FareScreen](../../frontend/src/modules/booking/ui/FareScreen.tsx), [CSS C4](../../frontend/src/modules/booking/ui/fare-screen.css) và [utility C4](../../frontend/src/modules/booking/ui/fare-utilities.css). Tailwind 4.1.18 quét riêng `FareScreen.tsx`, dùng tiền tố `gsm`, token `data-theme` hiện có và bỏ Preflight. Cấu hình nằm trong `frontend/vite.config.ts`, `package.json` và lockfile.
- **Kết quả.** `npm run check` đạt typecheck, lint, 196 Vitest và build. Chromium đạt 5/5 ca C4 với HTTP fixture, 4/4 ca hồi quy HTTP cho C3 và đặt xe desktop. Nhóm demo chọn lọc đạt 4/5. Ca cũ `no vehicle` trông đợi vùng `alert` và nút bắt đầu lại ở C3, snapshot cho thấy popup **Không tìm được xe** theo luồng đang chỉnh ở C3. Backend local ở 8000 và 8080 không phản hồi `/ready` trong lượt này. Phản hồi REST cho C4 đến từ fixture có schema, địa chỉ và tài khoản tổng hợp.
- **Xem lại.** Từ `frontend/`, chạy `npx playwright test -c playwright.live.config.ts c4-fare.spec.ts --workers=2` khi cổng 5174 trống. Đặt `GSM_C4_RECORD=1` để lưu ảnh và video. Bản bàn giao nằm trong `frontend/test-results/c4-review/`, gồm `C4-light.png`, `C4-dark.png`, `C4-tuong-tac.webm` và các ảnh đối chứng. Có thể mở demo ở `/dev/login`, chọn khách, nhập tay hai địa chỉ demo rồi bấm **Xác nhận hành trình & xem giá**. Demo mặc định có thể chỉ có một gói cho mỗi loại xe. Dùng [kịch bản HTTP C4](../../frontend/tests/live/c4-fare.spec.ts) để kiểm hai xe cùng nhóm.

Sau khi Quốc duyệt C4, thứ tự dự kiến là C2–C3 (2A–2C, 3B–3C), C5–C6 (4B), A1–A2 (4A), C8–C9 (4C), O1 (4D), H1/O2 (4E). Mỗi đợt áp dụng 5A–5C.

## Chọn địa chỉ và lấy báo giá C3 · 03/12/2026

Cấu hình `VIETNAM` kiểm điểm đón và điểm đến theo polygon quốc gia. Địa chỉ xác định ở nước ngoài hiển thị một toast và lỗi tại đúng ô. Vị trí chưa đủ căn cứ được yêu cầu chọn địa chỉ cụ thể hơn. Khi đang xác minh, ô vẫn gõ được và danh sách khóa yêu cầu trùng. Đổi nội dung trong lúc chờ loại kết quả chọn cũ. [Cấu hình vùng](RUN_LOCAL.md)

- `RouteQuoteDialog` lấy bố cục icon, thông điệp và nhóm nút gọn từ `WarningModal.jsx` của Cineon, dùng lại dialog native và `DesktopIcon` GSM-08. `NO_VEHICLE` hiển thị **Không tìm được xe** với **Sửa hành trình** và **Tìm xe lại**. Dịch vụ gián đoạn có **Thử lấy giá lại**, hết hạn có **Lấy báo giá mới**, còn thiếu tuyến hướng sửa địa chỉ. Kết quả chưa xác định dùng luồng đối soát. Escape đóng hộp thoại và trả focus về nút xác nhận. Tailwind có tiền tố `gsm`, nạp `theme.css`, quét component cần thiết và giữ Preflight tắt.

- Phát hiện ban đầu trên cấu hình Hà Nội trả `422 OUTSIDE_SERVICE_AREA` khi Place trả địa danh ngoài khung đó. Bản mới dùng `OUTSIDE_VIETNAM` khi xác định ở nước ngoài. Chromium kiểm cả hai ô, bấm đúp, bàn phím, thay nội dung trong lúc phản hồi cũ đang chờ, giữ điểm còn lại và thử lại trên revision đã chốt.
- Xác nhận tuyến lưu hai điểm vào phiên. Bản xem trước gọi `route-preview` và có thể thử lại theo loại xe. Tạo báo giá gọi `quotes` và chỉ hiển thị giá khi API có phương án hợp lệ. HTTP fixture xác nhận tuyến thành công rồi trả `503 PROVIDER_TIMEOUT` ở báo giá. C3 báo lỗi định tuyến, giữ hai điểm và lần thử lại gửi đúng revision đã chốt. Lần thử lại chỉ bỏ qua xác nhận khi cả hai lựa chọn hiện tại còn khớp bản đã chốt trên máy chủ.
- VietMap Route v4 trả HTTP 200 cho hai địa danh công cộng thử ở Gia Lâm với cả `vietmap/car` (1.415 m) và `vietmap/motorcycle` (1.307 m). Production `/ready` báo VietMap đã cấu hình. Chưa có mã lỗi từ yêu cầu gốc trong ảnh thứ hai để quy nguyên nhân cụ thể trên production.
- `npm run check` đạt 196 Vitest, typecheck, lint và build. Chromium đạt 8/8 ca C3/C4 và lượt kiểm lại 2/2 ca C3 chọn gợi ý hoặc gửi bằng Enter. Chạy popup qua `npx playwright test -c playwright.live.config.ts boundary.spec.ts customer-route.spec.ts --grep 'quote conflict|C3'`. `GSM_POPUP_REVIEW_DIR` lưu ảnh desktop cho cả hai theme. Một chuyến QA tại Đà Nẵng qua Vite, API và PostgreSQL thật đã nhận giá ô tô và xe máy, gửi một yêu cầu đặt và nhận `CONFIRMED` với đội xe mô phỏng.

[Controller](../../frontend/src/modules/booking/model/useBookingController.ts) · [Kịch bản Chromium C3](../../frontend/tests/live/customer-route.spec.ts)

## Màn quét xe C5.5a · 02/12/2026

Khung đặt xe trải toàn bộ lưới cho các bước sau cuộc gọi, gồm cả `searching` sau khi API trả xác nhận. Trong C5.5a trên desktop, bản đồ lấp cột phải và thẻ tóm tắt ở cột trái. Radar co theo kích thước bản đồ, dùng cùng ghim điểm đón với luồng đặt xe. Bản đồ minh họa hiện trong lúc chờ tile hoặc khi chưa cấu hình VietMap. Tiêu đề hành trình và ghim dùng chung định dạng địa chỉ.

Một đồng hồ dùng chung cho đặt tay, đối soát và booking quan sát từ sự kiện AI. Đồng hồ bắt đầu sau lần màn quét xuất hiện và cho phép hiển thị kết quả mới sau tối thiểu 5.000 ms cùng xác nhận từ backend. Trạng thái lỗi/đối soát vẫn phản hồi ngay và giữ khóa đặt xe khi gửi lại. Chuyến đã xác nhận được đọc trong lần khôi phục và biên nhận hỗ trợ trực tiếp giữ luồng riêng. [Kịch bản Chromium](../../frontend/tests/voice/desktop-flow.spec.ts) · [Kiểm đồng hồ](../../frontend/src/modules/booking/model/use-scan-reveal.test.tsx)

Chromium kiểm desktop 1366×768 sáng và 1440×900 tối bằng API/WebSocket fixture và bản đồ minh họa. Ba ca trên bản desktop cuối đều đạt. Màn kết quả xuất hiện sau 5.096 ms khi đặt tay, 5.090 ms khi AI phát sự kiện và 5.436 ms khi gửi lại cùng khóa. Ca gửi lại nhận kết quả sau 117 ms kể từ lúc fixture trả phản hồi chậm. Tải lại ca đã lưu mở biên nhận trực tiếp. Đặt `GSM_SCAN_REVIEW_DIR` thành thư mục riêng ngoài repo để lưu ảnh.

Kiểm độc lập VietMap GL bằng style và GeoJSON fixture ở 1366×768 thấy canvas 949×679 và kết quả chậm chuyển thẳng qua bước xác nhận. Các lượt này dùng dữ liệu tổng hợp, chưa nghiệm thu tile VietMap từ nhà cung cấp hoặc điều phối thật.

Hai ca [demo workspace](../../frontend/tests/e2e/workspace.spec.ts) đều đạt. Chỉ tăng timeout ở bước kiểm mã trong popup lên 10 giây và đối chiếu đúng mã đó trong lịch sử. Hai ca [HTTP boundary](../../frontend/tests/live/boundary.spec.ts) desktop sáng/tối đều đạt, giữ ngưỡng tương phản 4,5:1 và đối chiếu mã với fixture, đúng phương án xe, revision, khóa xác nhận và một POST đặt xe.

Ca HTTP đối soát sau hết phiên vẫn thất bại ở bước chủ chuyến đăng nhập lại vì nút **Kiểm tra kết quả** biến mất. Đã tái hiện đúng bước trên commit gốc `4b00279` với sửa locator địa chỉ trong bản sao tạm. `PendingProvider` lưu thông tin đối soát trong bộ nhớ và được tạo mới khi phiên đổi sang ẩn danh. Ca đăng nhập và đối soát này cần xử lý riêng. [Phạm vi phiên](../../frontend/src/app/providers/AppProviders.tsx) · [Thông tin đối soát](../../frontend/src/shared/lib/PendingProvider.tsx)

Kết quả cuối trên working tree là 21/22 ca Chromium đã chọn, gồm `customer-rail` + `desktop-flow` + `wire` 17/17, demo 2/2 và HTTP 2/3. Ca đối chứng trên commit gốc tính riêng.

## Bố cục cuộc gọi AI và nhãn địa chỉ · 02/12/2026

Trên C2, tiêu đề, cụm micro và nút kết thúc nằm ngoài vùng cuộn của hội thoại và địa chỉ. Lối tắt theo từng điểm đưa focus tới nhóm ứng viên. Hội thoại giữ vị trí khi khách đang đọc lại. Sóng và nút mic dùng một tâm, với gradient xanh biển của khách và teal–cyan của AI. Nhãn trên bản đồ, các lựa chọn, tóm tắt, chuyến đã lưu và caption AI bỏ Plus Code hoặc cặp tọa độ. Khách vẫn chọn được các ghim trùng tên theo ID riêng. [Thiết kế](../../frontend/DESIGN.md) · [Kịch bản Chromium](../../frontend/tests/voice/customer-rail.spec.ts)

Kịch bản dùng 22 lượt nói, năm lựa chọn nhiều dòng và API/WebSocket fixture. Kiểm sáng/tối tại 1366×768 và 1440×900, gồm kích thước vùng hội thoại, nút tắt mic, ngắt lời, cuộn, chọn ứng viên, xác nhận và kết thúc cuộc gọi.

`npm run check` đạt 186 bài Vitest và build. Từ `frontend/`, `npx playwright test -c playwright.voice.config.ts customer-rail.spec.ts desktop-flow.spec.ts wire.spec.ts --workers=2` đạt 15/15. Đặt `GSM_CALL_REVIEW_DIR` thành đường dẫn riêng ngoài repo để lưu ảnh của kịch bản C2.

## Chuyển giao diện Sáng/Tối

Hiệu ứng chuyển theo vị trí bấm và chuyển màu dự phòng đều dùng 750 ms. Header trang QA giữ menu **Giao diện** ở trên thẻ giới thiệu. Chromium kiểm đủ ba ca trong `theme-transition.spec.ts`, gồm bấm bằng chuột, bàn phím, chế độ giảm chuyển động và thời điểm dọn lớp dự phòng. `npm run check` đạt. [ThemeProvider](../../frontend/src/shared/theme/ThemeProvider.tsx) · [Kiểm thử](../../frontend/tests/e2e/theme-transition.spec.ts)

## Phạm vi ứng viên REST 1.15.0

Khách chủ động chia sẻ GPS và chấp nhận lời mời trước khi mở mic hỗ trợ. Nhân viên có thể nhập hai địa chỉ, chọn **Đặt hộ người khác**, đọc lại tuyến và giá rồi đặt xe sau khi khách đồng ý bằng lời. Gợi ý điểm đón từ GPS của khách chỉ dùng khi **Đặt cho mình**. Lịch sử và chi tiết đọc chuyến từ tài khoản khách. Kịch bản hai trình duyệt dùng âm tổng hợp và điều phối mô phỏng. Nghiệm thu nghe nói và GPS trên hai thiết bị thật vẫn mở. AI booking do nhóm Voice/Agent phụ trách và chạy theo chế độ phát hành. [Kiểm relay](HUMAN_RELAY_QA.md) · [Chế độ phát hành](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

## Bản web đi cùng API 1.15.0 trên g08va.duckdns.org · 02/12/2026

Dockerfile web và workflow phát hành build với origin thoại `wss://g08va.duckdns.org`. Compose phát triển truyền cấu hình loopback riêng. Artifact chứa thư mục web đã build và cấu hình Nginx cho refresh route, API, OpenAPI và WebSocket. Trên Docker cô lập đã kiểm `/login`, `/customer/call`, `/operator/queue`, phiên cookie qua proxy và phản hồi WebSocket `101`. Sau redeploy, kiểm OTP, mic và GPS bằng trình duyệt trên hai thiết bị. [Quy trình phát hành](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg)

## Nhịp PCM trong cuộc gọi với tổng đài viên · 02/12/2026

Worklet của kênh HUMAN chỉ giữ một thông báo PCM chờ luồng giao diện xác nhận. Khi giao diện bận, worklet tiếp tục thu và thay mẫu chưa gửi. Transport bỏ gói quá 80 ms, giới hạn nhịp gửi ở 50 khung/giây với tối đa hai khung dồn, và dừng đưa PCM vào WebSocket khi bộ đệm vượt ngưỡng 4 KiB. Gói bị bỏ trước khi đánh số. Tắt mic, ẩn tab hoặc đổi relay generation hủy worklet hiện tại để chặn gói đến muộn. [Transport](../../frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts) · [Worklet](../../frontend/src/modules/voice/transport/pcm-capture.worklet.js) · [Kịch bản tải](HUMAN_RELAY_QA.md#kiểm-cùng-bản-docker-ở-cổng-8080)

Bản cũ đóng cuộc gọi với mã 1008 `relay_frame_rate` khi trình duyệt bận 750 ms. Hai lượt 60 và 30 giây trên bản sửa trung gian đã đạt, nhưng lần kiểm độc lập tiếp theo vẫn bắt được một lần ngắt phía khách. Khi máy chủ đọc dồn các khung đã chờ, bộ đếm dùng thời điểm xử lý sau khóa và đánh giá sai một luồng phát đúng 50 khung/giây.

Bản sửa cuối đo nhịp nhận trước khi chờ khóa và giới hạn riêng nhịp chuyển tiếp. Kiểm độc lập với 800 khung, bốn lần đọc trễ từ 1,1 đến 1,75 giây, giữ kết nối đến hết và chuyển tiếp 603 khung có số thứ tự liền nhau. Bộ kiểm frontend đạt 177 bài, Playwright desktop/wire đạt 14 bài và bộ kiểm voice host/profile đạt 57 bài trong Docker. [Giới hạn và bằng chứng phía máy chủ](BE_HANDOFF.md#bỏ-khung-pcm-đến-dồn-trong-relay-human--02122026)

Lượt nghiệm thu độc lập trên Docker 8080 lúc 16:25 ngày 02/12 (UTC+7) đạt qua hai phiên Chromium với âm thanh và GPS tổng hợp. Hai bên duy trì thoại trong 60 giây với 22 lần chặn giao diện 750 ms, phục hồi sau hai lần mất mạng và dùng được nút tắt/bật mic. Nhân viên đặt đúng một chuyến với VietMap và đội xe mô phỏng. Khách tải lại vẫn mở được hành trình, loại xe và cước đã đặt. Máy chủ chỉ đóng kết nối do thu hồi quyền sau khi API kết thúc ca đã trả 200.

## Làm mới đăng nhập và kiểm tổng đài 8080 · 02/12/2026

Web giữ JWT trong bộ nhớ. Trước yêu cầu cần JWT sắp hết hạn, client dùng cookie để xin JWT mới và gộp các yêu cầu làm mới đồng thời. Để xử lý máy sleep, client kiểm cả đồng hồ hệ thống. Nếu server trả 401 sớm, client có thể khôi phục cùng tài khoản và vai trò. Chỉ GET/HEAD được gửi lại tự động sau 401. [HTTP client](../../frontend/src/shared/api/http.ts) · [Auth gateway](../../frontend/src/modules/auth/api/auth.gateway.ts)

Kiểm trực tiếp bản web 8080 với từng vai trò. Sau khi mô phỏng đồng hồ hệ thống tiến 16 phút, mỗi trình duyệt chỉ gọi khôi phục phiên một lần rồi đọc được lịch sử chuyến hoặc hàng chờ. Lượt kiểm API xác nhận thời hạn cookie tương ứng 7 ngày và 12 giờ. Sau đăng xuất, cả cookie và JWT cũ đều nhận 401.

`human-relay-qa.cjs --local --book` chạy hai phiên OTP Emulator, Back/Forward/F5 của tổng đài viên và quay lại ca từ header khách. Ca đạt chấp nhận sau từ chối, PCM tổng hợp hai chiều sau mất mạng ngắn, mute/end, hai vị trí GPS tổng hợp tới O2, tra và định tuyến qua VietMap, một chuyến điều phối mô phỏng, lịch sử và chi tiết sau tải lại. Trong lượt đầu, một kết nối đóng với mã 1008 khi đang truyền âm thanh. Lượt kiểm tải sau đã tái hiện `relay_frame_rate` và xác minh bản sửa ở mục Nhịp PCM phía trên. [Kịch bản và cách chạy](HUMAN_RELAY_QA.md#kiểm-cùng-bản-docker-ở-cổng-8080)

Ca mất mạng 3,5 giây trên 8080 buộc lần xin ticket tự động thất bại. Sau khi online, **Kết nối lại cuộc gọi hỗ trợ** phục hồi PCM hai chiều trong cùng ca, không tạo cuộc gọi, yêu cầu hỗ trợ hay booking mới. Ca mất mạng ngắn tự kết nối lại. Lượt gộp cả hai ca với tùy chọn `--book` thoát 0. Máy chủ cũng có thể ghi mã 1008 ngay sau khi API kết thúc ca trả 200 vì lúc đó quyền tham gia đã bị thu hồi.

`npm run check` đạt 177 kiểm thử, kiểm kiểu, lint và build. Hai file kiểm thử auth đạt 19 ca trên PostgreSQL và Redis cô lập, có Chromium HTTP/HTTPS. Harness cấp cổng riêng cho FastAPI và chờ tín hiệu tiến trình Vite đã lắng nghe. Hai suite host và relay profile đạt 52 ca trong Docker.

## Đối chứng tổng đài trên Docker local và QA cô lập · 02/12/2026

Đã build lại riêng service web ở cổng 8080. PostgreSQL giữ migration 015 và dữ liệu cũ. `/ready` báo VietMap và thoại người với người khả dụng. Hai phiên Chromium đăng nhập bằng SMS Emulator. Khi đăng nhập lại cùng số, bộ chạy chờ hết giới hạn OTP rồi tiếp tục.

Trên chính cổng 8080, ca relay kết thúc với exit 0. Khách từ chối khi chưa mở mic, tải lại, nhận lời mời mới và hai trình duyệt phát/nhận PCM đồng thời ít nhất hai giây. Tắt mic chỉ dừng hướng gửi tương ứng. Khi kết thúc, hai socket đóng và browser giải phóng track. Đã chụp O2 sáng/tối ở 1366×768 và 1440×900. Âm thanh là tín hiệu tổng hợp.

Hai ca `handoff` và `support-live-location` đạt trên FastAPI/PostgreSQL QA riêng với nhà cung cấp bản đồ giả lập. Đã kiểm rút/nhận/đóng ca, chỉnh tuyến và vô hiệu giá cũ, đặt một chuyến khi phát lại cùng lệnh, quyền đọc lịch sử, quyền GPS, cập nhật ghim và dừng theo dõi. Hai viewport 1366×768 và 1440×900 vừa khung ở O1/O2 sáng và tối. Relay Compose QA đạt với hai phiên thật và mic tổng hợp, gồm từ chối, F5, mời lại, truyền hai chiều, tắt/bật và giải phóng mic. [Cách chạy tích hợp](../../scripts/gsm_integration/README.md) · [Cách chạy relay](HUMAN_RELAY_QA.md)

## Danh sách hỗ trợ của tổng đài viên · 02/12/2026

Header, sidebar và tiêu đề nội dung dùng chung nhãn điều hướng. Mở **Cuộc gọi đang hỗ trợ** ở `/operator/queue?view=assigned` và **Lịch sử hỗ trợ** ở `/operator/queue?view=history`. Danh sách đang hỗ trợ vẫn đọc tất cả ca `CLAIMED` của nhân viên, kể cả khi kênh thoại chưa kết nối. [Điều hướng](../../frontend/src/modules/handoff/model/operator-navigation.ts)

Hai danh sách dùng chung thẻ và nút **Làm mới**. UI phân biệt đang tải, lỗi và danh sách rỗng. Khi làm mới, UI tải lại các trang đã mở theo cursor mới và giữ ghi chú đang xem nếu ca còn tồn tại. Nếu yêu cầu thất bại, dữ liệu cũ vẫn hiện cùng nút **Thử lại**. [Danh sách hỗ trợ](../../frontend/src/pages/operator/OperatorAssignments.tsx) · [Kịch bản Chromium](../../frontend/tests/voice/desktop-flow.spec.ts)

`npm run check` đạt 170 kiểm thử, kiểm kiểu, lint và build. Build vẫn cảnh báo hai gói trên 500 kB. Hai spec `desktop-flow` và `wire` đạt 14/14 với dữ liệu kiểm thử. Đã mở trực tiếp cả hai URL qua đăng nhập, kiểm điều hướng bàn phím, làm mới giữ ghi chú, giao diện 390 px và chụp bốn ảnh ở 1440×900. Lượt này dùng API fixture và âm thanh tổng hợp trong Chromium.

## Micro ở sidebar Gọi trợ lý · 02/12/2026

Trong C1/C2, nút micro dùng bóng tĩnh khi thu âm. Sóng vẫn đổi biên độ theo tiếng khách và dùng dải màu của màn hỗ trợ. Khi AI trả lời, sóng chuyển sang teal–cyan và Bé Xanh nhấp môi theo tiếng phát. Kiểu bóng nằm trong `voice-call-screen.css`, giới hạn ở dock micro của trợ lý. Kịch bản Chromium `customer-rail.spec.ts` đã chạy đạt với âm thanh tổng hợp.

Khi bấm **Gọi trợ lý** trong lúc ca hỗ trợ còn mở, phần xem trợ lý dùng cùng `VoiceControlDock` với C1/C2. Sóng ở trạng thái nghỉ và **Nhập bằng tay** nằm dưới micro. Chromium fixture kiểm đường quay lại từ H1 ở cả hai theme, giữ khóa điều khiển trong ca hỗ trợ và giữ số lần mở kết nối thoại.

## Micro, địa chỉ và lịch sử chuyến trong ca hỗ trợ · 01/12/2026

H1 và sidebar O2 dùng chung nút micro, sóng âm và trạng thái bên đang nói. Khi nhân viên nhận ca, hai phía hiển thị hành trình và các thao tác hỗ trợ. Nhân viên có thể lưu ghi chú riêng. C3 và O2 dùng cùng hai ô gợi ý địa chỉ, hỗ trợ chọn bằng chuột hoặc phím mũi tên và Enter. [Cụm micro](../../frontend/src/modules/voice/ui/VoicePanel.tsx) · [Ô chọn địa chỉ](../../frontend/src/modules/booking/ui/AddressField.tsx)

Khách có thể gửi GPS một lần hoặc bật chia sẻ trực tiếp sau khi nhân viên nhận ca. H1 gửi mẫu đầu ngay khi nhận được, rồi cách ít nhất 5 giây giữa các lần gửi. O2 đọc vị trí mỗi 2,5 giây khi tab đang hiển thị. Dừng chia sẻ hoặc rời màn hỗ trợ sẽ dừng theo dõi. Vị trí cuối còn hiển thị cho nhân viên phụ trách đến khi ca kết thúc. Nhân viên bấm **Tìm địa chỉ từ vị trí khách**, xem gợi ý rồi chọn địa chỉ để đổi điểm đón. Nếu ghim đã thay đổi, màn hình yêu cầu tra lại. [Chia sẻ vị trí](../../frontend/src/pages/customer/useLiveSupportLocation.ts) · [Bàn xử lý ca](../../frontend/src/pages/operator/CallWorkspacePage.tsx)

Đã đối chiếu ca đặt xe qua tổng đài với PostgreSQL và Chromium. Sau lần đăng nhập mới và tải lại, **Chuyến của tôi** hiển thị cùng mã, điểm đón, điểm đến, dịch vụ, giá và trạng thái **Đã xác nhận**. Tài khoản khách thứ hai có danh sách riêng và nhận 404 khi mở mã chuyến của khách thứ nhất. Khoảng cách và thời gian hiển thị là ước tính theo tuyến đã đặt. [Chi tiết chuyến](../../frontend/src/pages/customer/TripPage.tsx)

`npm run check` đạt 170 kiểm thử frontend, kiểm kiểu, lint và build. Hai spec `desktop-flow` và `wire` đạt 13/13. Backend đạt 768 kiểm thử, 17 bỏ qua và 150 subtest đạt. Hai trình duyệt với FastAPI/PostgreSQL xác nhận chia sẻ hai vị trí, dừng chia sẻ, chọn điểm đón từ GPS, phân biệt địa chỉ trùng tên và đọc lại lịch sử. Ca âm thanh dùng hai nguồn âm tổng hợp. VietMap thật trả nhãn cho một tọa độ công cộng và năm gợi ý tìm kiếm trong lần kiểm riêng. Docker local cổng 8080 chạy REST 1.15.0 và schema 015. Đã đăng nhập và mở hàng chờ nhân viên cùng lịch sử khách trên bản web này. [Kịch bản tích hợp](../../scripts/gsm_integration/README.md) · [Kiểm tra âm thanh](HUMAN_RELAY_QA.md) · [Bàn giao backend](BE_HANDOFF.md)

## Đặt xe qua lời nói với tổng đài viên · 01/12/2026

Trong ca đã nhận, nhân viên nhập địa chỉ, đọc lại hai điểm và bấm **Khách đã xác nhận hai điểm** sau khi khách đồng ý. Nhân viên chọn xe, đọc giá và bấm **Khách đã đồng ý · Đặt xe**. Khi đổi điểm, nhân viên phải chốt lại hành trình và lấy báo giá mới. Khi nhận một ca đã có tuyến từ trước, nhân viên vẫn phải đọc lại tuyến. Server chỉ ghi một chuyến nếu gửi lại cùng yêu cầu đặt.

Màn khách tự hiển thị hai địa chỉ, giá của phương án đang chọn và mã chuyến sau khi đặt. Khi tab đang mở, giao diện đồng bộ theo sự kiện và kiểm tra ca mỗi 3 giây. Biên nhận hiển thị ngay trong cuộc hỗ trợ. Khách có thể tiếp tục trao đổi hoặc mở **Xem chuyến đã đặt**. Việc nhận cuộc gọi và cấp quyền micro độc lập với hai lần xác nhận đặt xe.

Hàng chờ, danh sách ca của tôi và lịch sử dùng cùng thanh điều hướng và thẻ thống kê. Bàn xử lý ca có khu hội thoại, bản đồ hành trình và cột thao tác. Nút đặt và giá đang chốt nằm cùng nhau, các danh sách dài cuộn trong từng vùng. Đã kiểm hai giao diện sáng/tối ở 1366×768 và 1440×900, kể cả báo giá có bốn lựa chọn. [Hàng chờ](../../frontend/src/pages/operator/QueuePage.tsx) · [Bàn xử lý](../../frontend/src/pages/operator/CallWorkspacePage.tsx) · [Màn khách](../../frontend/src/pages/customer/SupportJourney.tsx)

`npm run check` đạt 155 kiểm thử frontend, kiểm kiểu, lint và build. Hai spec Playwright `desktop-flow` và `wire` đạt 13/13. Trên Chromium, FastAPI và PostgreSQL, 17 kịch bản tích hợp đạt với nhà cung cấp bản đồ thử nghiệm và điều phối mô phỏng. Hai phiên khách và nhân viên kiểm việc sửa tuyến, đọc lại tuyến cũ, chốt giá, gửi lại cùng lệnh và đối chiếu mã chuyến với lịch sử khách. [Cách chạy](../../scripts/gsm_integration/README.md) · [API đặt xe và bằng chứng backend](BE_HANDOFF.md#nhân-viên-đặt-xe-sau-khi-khách-đồng-ý-bằng-lời--01122026)

Docker local cổng 8080 đã cập nhật API 1.14.0, web và PostgreSQL đến migration 015. Sau cập nhật, Chromium đã đăng nhập bằng tài khoản thử theo từng vai trò, mở hàng chờ và lịch sử chuyến qua cổng này. `/ready` báo thoại người với người khả dụng và AI voice tắt. Hai trình duyệt trên bản Compose QA của cùng mã nguồn đã kiểm từ chối trước khi mở mic, tải lại và nhận lời mời mới, phát âm thanh tổng hợp hai chiều, tắt/bật mic và giải phóng mic khi kết thúc. Đối thoại bằng micro của hai người trên hai thiết bị vẫn cần nghiệm thu. [Chạy local](LOCAL_DOCKER.md) · [Quy trình kiểm âm thanh](HUMAN_RELAY_QA.md)

## Nghiệm thu bản ghép G1–G6

`npm run check` đạt **154/154** kiểm thử. Build thành công và cảnh báo một số chunk trên 500 kB. Hai spec `desktop-flow` và `wire` đạt **13/13**. Chromium hai vai trò đạt **4/4** ca hỗ trợ, GPS, quay về màn trợ lý và báo giá cũ, với exit code 0.

QA Compose dùng hai trình duyệt riêng, web/API thật và microphone tổng hợp. Ca xác minh từ chối, F5, mời lại, nhận ít nhất 2 giây PCM mỗi chiều, mute/unmute và END đóng socket, dừng track. Chưa kiểm nghe nói bằng mic của hai người trên hai thiết bị. Đội xe và giá dùng dữ liệu mô phỏng, SMS ngoài phạm vi. Bản ghép chưa commit hoặc deploy. [Kết quả backend](BE_HANDOFF.md#nghiệm-thu-bản-ghép-g1g6) · [Runbook QA](HUMAN_RELAY_QA.md)

## Khả dụng thoại theo runtime

H1 và O2 dùng query `/ready` chung, đọc lại khi tab lấy focus hoặc có mạng và cho kiểm tra thủ công. Khi đáp ứng điều kiện origin và capability HUMAN, O2 mới gửi lời mời và H1 mới kết nối. Khi dịch vụ gián đoạn, khách vẫn có thể xem hoặc từ chối lời mời cũ. AI đọc cờ riêng và mặc định đóng nếu response lỗi hoặc thiếu cờ.

## Review tích hợp web G1–G6 · Quoosc

Web khách và tổng đài viên dùng REST 1.13.0 để đồng bộ ca, hành trình, vị trí riêng, hàng chờ và consent thoại. Reload đọc trạng thái lời mời từ server, quyền mic vẫn cần thao tác chủ động. Bằng chứng trước review gồm 153 unit test và build ở lượt hàng chờ, Chromium kiểm tìm ngoài trang đầu, đổi bộ lọc giữa hai phản hồi và hai vai trò qua UI. QA relay chạy với giao diện trình duyệt và tín hiệu microphone tổng hợp. Chưa xác nhận nghe nói bằng thiết bị thực địa hoặc dữ liệu đội xe của nhóm Data. Đồ thị AI và SMS theo dõi riêng. [Runbook relay](HUMAN_RELAY_QA.md) · [Kết quả backend](BE_HANDOFF.md) · [Nguồn đội xe](../../src/gsm/seed_data/fleet/README.md)

## Hàng chờ O1 · Tìm kiếm toàn bộ ca đang chờ

`QueuePage.tsx` gửi từ khóa qua gateway sau 250 ms, bỏ cursor khi đổi từ khóa và bỏ mọi phản hồi từ bộ lọc cũ. Xóa tìm kiếm tải lại trang đầu. Gateway demo cũng lọc trước khi phân trang. H1 ghi rõ ước lượng lấy từ các ca cùng lý do trong 30 ngày gần nhất. Chromium `desktop-flow.spec.ts` kiểm tìm mã ở trang sau, xóa lọc và tiếp tục nhận ca qua fixture.

## Lời mời thoại chủ động · REST 1.13.0

O2 gửi lời mời riêng sau khi nhận ca. H1 và badge của header đọc `voice_invitation` từ chi tiết ca. Claim chỉ báo “Nhân viên đã tiếp nhận”. Chỉ PENDING hiện lời mời. Từ chối được lưu và ca hỗ trợ vẫn hoạt động. Khi ACCEPTED được xác nhận từ server, khách bấm “Kết nối cuộc gọi hỗ trợ” để bắt đầu mic, kể cả khi đọc lại ca sau tải trang. Khoá gửi được dùng lại khi kết quả chưa xác định, còn trạng thái hiển thị được đối chiếu bằng GET. UI cần backend REST 1.13.0 với migration 012. Chromium dùng HTTP/WebSocket fixture và mic giả.

## Gặp nhân viên · Thẻ thoại, đồng bộ hành trình và chia sẻ vị trí · 01/12/2026

Trong `handoff-screen.css`, khi khách nói, hai nét cầu vồng chính dày 2,8 px, có bóng mảnh và hiện đủ độ đậm. Ba nét phụ dày 2 px. Ảnh Chromium 1440×900 hai theme ở `frontend/test-results/handoff-sidebar/direct-wave-bold-{light,dark}.png` dùng tín hiệu mic tổng hợp.

Sóng của khách dùng đúng các màu của thanh đếm ngược toast, sóng của nhân viên dùng gradient teal–cyan của GSM-08. Khi cả hai nói, sóng ưu tiên màu nhân viên và hiển thị “Đang trao đổi”. `CallPage.tsx` đọc lại snapshot sau sự kiện mới đến trong lúc một lần đọc đang chạy. Backend ghi sự kiện trạng thái cho thao tác tìm/lưu địa chỉ và đổi người đi của nhân viên. Sidebar và bản đồ dùng cùng snapshot. Nhãn thiếu đi theo từng điểm và tự mất khi điểm có địa chỉ. Hai ca Chromium thoại đạt với fixture, kể cả cập nhật lúc một phản hồi cũ bị giữ lại. Năm ca PostgreSQL liên quan handoff đạt.

Trên working tree Quoosc, nền `16eb65c`. `WaitingContext.tsx`, `SupportJourney.tsx`, `CustomerHandoff.tsx` và `handoff-screen.css` giữ nền chung và gradient dọc ở cột trái. Thẻ trái dùng timeline, báo thiếu ở đúng điểm, hiển thị người đi/giá và nhấn nhẹ địa chỉ vừa đổi. Thẻ phải dùng chung ngôn ngữ bề mặt cho màn chờ và cuộc gọi. `CallPage.tsx` bắt đầu bộ đếm từ lúc kênh HUMAN xác nhận sẵn sàng, giữ mốc qua cập nhật, đổi theme và mở bản đồ. Sóng dùng mức thu mic và mức phát PCM nhận từ kênh HUMAN, có chế độ gần phẳng khi im lặng và ưu tiên tương tác với reduced motion.

`GET /handoffs/{id}` cung cấp revision, sequence, hành trình và liên kết quote/booking. Giao diện đọc lại khi có sự kiện trạng thái, khi mạng hồi phục và theo chu kỳ, từ chối snapshot cũ/sai phiên. `RouteMap` dùng cùng điểm với thẻ trái, chỉ vẽ tuyến đúng option/revision còn hiệu lực và có nút đưa bản đồ về hành trình. Nút gửi vị trí dùng geolocation một lần và chỉ hiện biên nhận sau HTTP 200. REST **1.12.0** và migration 011 cấp vị trí riêng theo ca cho nhân viên được phân công. O2 có nút lưu ứng viên trong đúng slot, giữ bước xác nhận phía khách.

`npm --prefix frontend run check` đạt typecheck, lint, 152 Vitest và build. Chromium đạt 11 ca `boundary.spec.ts`/`long-handoff.spec.ts` và ba ca tập trung trong `desktop-flow.spec.ts`: giữ một phiên qua luồng đặt xe, khách nhận lời mời và điều khiển thoại, nhân viên đồng bộ ngữ cảnh và đối soát. Ca cuộc gọi kiểm sóng hai phía, khoảng im, tắt mic khách, lỗi quyền/lấy/gửi vị trí, phục hồi đọc dữ liệu, snapshot cũ và mở bản đồ trong cùng phiên.

Chromium → Vite `5196` → FastAPI `58081` → PostgreSQL QA chạy `python -m scripts.gsm_integration.run` với `GSM_INTEGRATION_MODE=pilot-fixture`, `GSM_INTEGRATION_SCENARIO=handoff-review` và `GSM_VERIFY_MAP_CANVAS=1`. Khách gửi tọa độ công cộng do trình duyệt giả lập, nhân viên được phân công thấy biên nhận, nhân viên khác nhận 404. Hai điểm do nhân viên lưu xuất hiện trong sidebar và bản đồ khách đang mở, cùng kết quả tranh ca/rút yêu cầu và không tạo booking. Tile VietMap tải thật trong hai theme, Places/Routes dùng fixture. Khung bản đồ có ba ghim riêng và không vẽ tuyến khi chưa có dữ liệu. Kết quả DB xem [bàn giao backend](BE_HANDOFF.md).

Ảnh QA tại `frontend/test-results/handoff-sidebar/`: `direct-waiting-{light,dark}.png`, `direct-connected-{light,dark}.png` và `direct-map-{light,dark}.png` ở 1440×900, cùng ảnh ở 1366×768 và 390×844. Ảnh thoại dùng fixture HTTP/WebSocket và âm thanh tổng hợp. Relay thoại giữa hai máy và GPS thiết bị chưa được nghiệm thu. Giao diện dùng tên vai trò GSM-08 và chỉ hiển thị vị trí xe khi có nguồn dữ liệu tương ứng.

## Gặp nhân viên · Hai thẻ trên nền chung

Thẻ thông tin bên trái dùng chung gradient dọc `urban-map-card` với sidebar Chi tiết chuyến đi ở cả hai theme. Ảnh sau chỉnh màu nằm trong cùng thư mục với tiền tố `gradient-`.

`CallPage.tsx` đặt một lớp `UrbanMapArtwork` dưới cả hai cột. `handoff-screen.css` căn giữa bố cục rộng tối đa 1280px, cột trái 328px và khoảng cách 26px. Trên điện thoại, thẻ trạng thái lên trước và nền kéo dài theo nội dung. `WaitingContext.tsx` dùng cùng một thẻ ở cả hai trạng thái và chỉ hiện dòng “Cần bổ sung” khi snapshot có trường thiếu nhận diện được. `CustomerHandoff.tsx` giữ các thao tác hỗ trợ trong cột phải.

`npm --prefix frontend run check` đạt 152 test và build. Chromium đạt 2/2 ca khung desktop Sáng/Tối và 1/1 ca hỗ trợ, gồm đổi theme trên cùng phiên, địa chỉ dài ở cỡ chữ 125% và lớp nền phủ hết nội dung cuộn. Ảnh đối chiếu tại 1440×900, 1366×768 và 390×844 nằm ở `frontend/test-results/handoff-sidebar/` với tiền tố `unified-`. Ảnh dùng fixture HTTP/WebSocket và tín hiệu mic tổng hợp.

## Gặp nhân viên · Tinh gọn màn chờ và màn thoại

Màn chờ giữ ngữ cảnh, hành trình và thao tác rút yêu cầu hoặc cập nhật trạng thái. Nhãn Điểm đón và Điểm đến in đậm, giá trị thiếu hiển thị tại từng mục. Màn thoại giữ nút mic và chỉ hiện Kết thúc cuộc gọi khi kênh đã kết nối ít nhất một lần trong ca. Nhập bằng tay được ẩn ở ca hỗ trợ, còn bước xác nhận hành trình và báo giá từ nhân viên vẫn dùng luồng hiện có.

Kiểm tra qua 2 ca Chromium voice và 11 ca Chromium HTTP fixture về hỗ trợ, cùng `npm --prefix frontend run check`. Ảnh Sáng/Tối 1440×900 dùng dữ liệu kiểm thử tại `frontend/test-results/handoff-sidebar/*-compact-*.png`.

## Sidebar Gặp nhân viên và Chi tiết chuyến đi

Hai màn dùng chung `UrbanMapCardArtwork` và lớp `urban-map-card` để đồng bộ gradient, bo góc 22px và họa tiết Sáng/Tối. Sidebar hỗ trợ tách khỏi nền trang bằng khoảng lùi 24px trên desktop và cao theo nội dung.

`npm --prefix frontend run check` đạt 152 test và build. Ca hỗ trợ Chromium trong `playwright.voice.config.ts` đạt, đối chiếu trực tiếp gradient, bán kính và lớp vân với Chi tiết chuyến đi ở cả hai theme, đồng thời kiểm màn thoại ở 1366×768 và 390×844. Ảnh dùng fixture trong `frontend/test-results/handoff-sidebar/`.

## H1 · Thẻ thoại hỗ trợ và kết quả đặt xe · 01/12/2026

Working tree `Quoosc` trên `16eb65c`. Sau Chấp nhận, `CallPage` giữ route `/customer/call?view=support` và trình điều khiển thoại hiện có. Cột trái `WaitingContext` mở sẵn hành trình, nêu đúng dữ liệu thiếu và giữ thông tin riêng tư bên dưới. Bên phải dùng chung họa tiết phố và đường đồng mức của `UrbanMapArtwork`. Chấm xanh chỉ hiện sau tín hiệu sẵn sàng của kênh thoại, sóng theo mức PCM thật sự đi qua worklet.

`useBookingController` đối chiếu mã booking và phiên với snapshot trước khi đưa kết quả lên UI. `BookingPanel` dùng lại nội dung popup C5.5b của `VehicleScanScreen`, rồi tới `SuccessScreen` và link C9 theo `bookingId`. Booking chờ xử lý chưa mở popup. Một booking đã được tải khi phục hồi phiên đi thẳng vào kết quả. Khách vẫn là người xác nhận theo hợp đồng. Nhân viên có thể chuẩn bị hành trình và báo giá.

`npm --prefix frontend run check` đạt 152 test và build. Chromium đạt 2/2 ca `desktop-flow.spec.ts` trong `playwright.voice.config.ts`, 3/3 ca `long-handoff.spec.ts` trong `playwright.live.config.ts` và 1/1 ca demo `operator prepares an assisted ride and customer gives consent` tại cổng 5194. Đã kiểm đúng URL sau Chấp nhận, giữ một kết nối khi tắt/bật mic, popup chỉ xuất hiện sau `CONFIRMED`, và nút chi tiết mở đúng mã và giá. Lượt đọc trạng thái không gửi POST tạo chuyến. Ảnh Sáng/Tối 1440×900 cùng ảnh 1366×768 và 390×844 nằm tại `frontend/test-results/handoff-assisted-trip/`. Bằng chứng dùng HTTP/WebSocket fixture, tín hiệu micro tổng hợp và bản đồ fallback. VoiceHost hiện bỏ qua audio khi phiên ở `HUMAN_ACTIVE`, vì vậy lượt này chưa xác minh thoại hai chiều với nhân viên thật.

## H1 · Badge sau khi từ chối lời mời

Từ chối đóng toast, giữ ca hỗ trợ và badge 1. Có thể dùng badge để mở lại cùng lời mời. Chấp nhận xóa badge và điều hướng tới `/customer/call?view=support`, giữ cùng component phiên gọi. Nếu khách đang ở màn chính, mở lại toast vẫn giữ màn chính cho đến khi khách chấp nhận.

## H1 · Đồng bộ toast với đăng nhập và đăng xuất

Toast lời mời dùng chung nền, viền, bóng, ô icon, hiệu ứng xuất hiện và thanh đếm ngược trong `shared/ui/feedback/feedback.css`. Vẫn ở góc phải, vừa nội dung, đóng sau 4 giây và giữ thao tác qua badge. OTP 4/4, ca chụp lại đăng nhập/đăng xuất 1/1, hai ca lời mời hỗ trợ qua fixture 2/2. `npm run check` đạt 152 test và build. Ảnh đối chiếu tại `frontend/test-results/feedback-consistency/`.

## H1 · Toast kính mờ và điều khiển micro · 01/12/2026

Toast dùng nền kính mint/petrol và giữ hạn hiển thị 4 giây, hành động Chấp nhận/Từ chối, cùng badge mở lại lời mời. Trong phiên đã chấp nhận, H1 chỉ còn dòng trạng thái, khung micro tròn với năm đường sóng SVG, hướng dẫn mic và nút kết thúc. Sóng lấy RMS từ luồng PCM hiện hữu. Khi tắt mic, transport vẫn commit lượt đã thu rồi báo mic tắt cho controller HUMAN. Giữ socket và phát âm thanh, vẫn dùng polling của ca hỗ trợ.

Hạ tầng local hiện định tuyến WebSocket theo controller HUMAN nhưng VoiceHost bỏ qua audio của phiên ngoài ACTIVE. Chưa có bằng chứng relay hai chiều và chưa thêm relay hoặc VAD trong lượt chỉnh FE. Giao diện ghi “Đã kết nối kênh thoại hỗ trợ” khi phiên WebSocket sẵn sàng. Kiểm UI và giao thức khách bằng Chromium với mic giả lập.

Chromium voice đạt 2/2 ca khách. Kiểm 5 đường sóng và biên độ tăng theo tín hiệu mic giả lập, tắt mic gửi đúng một commit, bật lại trên cùng socket, đổi theme và resize 390 px. HTTP long-handoff đạt 3/3. Ảnh tại `frontend/test-results/handoff-mic-final/` gồm toast Sáng/Tối và card mic bật/tắt.

## H1 · Lời mời thoại và card trao đổi · 01/12/2026

Khi ticket chuyển sang `CLAIMED`, `CallPage` hiện toast góc trên phải trong 4 giây. Hết giờ giữ badge 1 tại Gặp nhân viên. Chấp nhận mới mở kết nối và xin mic. Từ chối ẩn lời mời, giữ ticket. Header Gặp nhân viên mở lại lời mời chưa trả lời. Sau khi lời mời được trả lời hoặc khi đang chờ, bấm header Gặp nhân viên chuyển giữa màn gọi và màn hỗ trợ. Tab Gọi trợ lý luôn có đường về màn chính khi mở H1. Việc về màn chính giữ ticket và tạm dừng audio. Đáp án lời mời lưu trong phiên React theo ticket.

Card H1 giữ cùng vị trí trước/sau khi nhân viên nhận ca. Trạng thái mic, thao tác thoại và hội thoại nằm trong card. UI đổi từ kết nối sang đang trao đổi sau tín hiệu sẵn sàng của phiên thoại. Booking vẫn có thể tiếp tục khi nhân viên chuẩn bị hành trình hoặc báo giá. Các thao tác đóng cuộc gọi, nhận ca và polling dùng hợp đồng hiện có.

`npm --prefix frontend run check` đạt 152 Vitest và build. Playwright HTTP kiểm 11/11 ca liên quan. Demo workspace kiểm 3/3 ca rút yêu cầu, điều hướng khi còn ca và khách xác nhận chuyến do nhân viên chuẩn bị. Desktop journey Sáng/Tối đạt 2/2. Chromium voice kiểm toast đếm ngược, badge, mở lại lời mời, accept, mic trong card và kết thúc cuộc gọi. Ảnh ở `frontend/test-results/handoff-conversation/`. Kiểm thoại dùng HTTP/WebSocket fixture và mic giả lập, chưa kiểm âm thanh với nhân viên thật.

## H1 · Mic, chi tiết ngữ cảnh và đường về Gọi trợ lý · 01/12/2026

Khi chờ hỗ trợ, ẩn nút bật mic đang bị khóa và mở sẵn chi tiết ngữ cảnh. Người dùng có thể thu gọn, thao tác này được giữ qua polling. Khi nhân viên nhận ca, UI hiện “Nhân viên đã tiếp nhận” và mở khung “Cuộc gọi hỗ trợ” nếu đang ở bước đặt xe. Chỉ thao tác bật mic của khách mới bắt đầu kết nối thoại phía khách. Tab “Gọi trợ lý” trên cùng màn dùng chung đường về màn đầu với logo sau lỗi. Khi ca đang chờ hoặc đã có nhân viên, bấm lại tab giữ ca. Đi từ “Chuyến của tôi” vẫn khôi phục ca.

Khi API từ chối tạo yêu cầu, hiển thị lỗi và mở lại các thao tác. Khi phản hồi thiếu hoặc không xác định được kết quả, giữ idempotency key để kiểm tra trước khi đóng cuộc gọi. Ca HTTP 409 và 500 kiểm tab Gọi trợ lý về màn đầu khi đã biết kết quả, chỉ một yêu cầu đóng cuộc gọi.

`npm --prefix frontend run check` đạt 152 test và build. Playwright `long-handoff.spec.ts` đạt 3/3, 8 biến thể nhận và giải quyết ca của `boundary.spec.ts` đạt 8/8. Hai ca demo rút yêu cầu và giữ ca khi đổi trang đạt 2/2. Ca khách `voice controls stay available` đạt 1/1, kiểm khung thoại đang đóng tự mở khi nhận ca và chỉ tạo kết nối sau thao tác bật mic. Ảnh chờ, nhận ca và mic thu trong `frontend/test-results/handoff-follow-up/voice/`, dùng HTTP/WebSocket fixture và mic giả lập. Chưa có phép thử âm thanh hai chiều với nhân viên thật. Audit UI strict còn cùng 19 phát hiện hiện diện ở HEAD, ngoài các file vừa chỉnh.

`npx playwright test -c playwright.desktop.config.ts --grep "product routes render"` đạt 2/2 ở hai theme. H1 giữ hai thao tác hỗ trợ trong khung nhìn tại 1440×900, 1366×768 và 390×844.

## H1 · Màn chờ nhân viên hỗ trợ · 01/12/2026

Working tree trên `Quoosc`, nền `16eb65c`. `CustomerHandoff.tsx` và `handoff-screen.css` đưa thẻ chờ lên đầu cột phải, gom tiêu đề và trạng thái, bỏ tiến trình trang trí, thêm vân đường phố Sáng và vân đồng mức Tối. `WaitingContext.tsx` thu gọn cột trái, giữ chi tiết hành trình và hội thoại có thể mở. Trên mobile, thẻ chờ nằm trước ngữ cảnh. `CallPage.tsx` chỉ đổi dữ liệu trình bày và nhãn của nút đọc lại trạng thái. Giữ handler, polling, WebSocket và điều khiển thoại hiện có.

Chromium demo trước/sau ở `frontend/test-results/handoff-card/` với hai theme tại 1440×900, 1366×768 và 390×844. Desktop đo thẻ từ 667 xuống 392 px, khoảng cách từ header từ 113 xuống 32 px và trang không cần cuộn khi nội dung mặc định. Mobile đo chiều cao trang từ 1.913 xuống 1.137 px, hai nút nằm trong khung nhìn đầu. Đã chuyển Sáng → Tối → Sáng, kiểm focus và mở hành trình/hội thoại bằng bàn phím ở 390 px với chữ 200%. Vẫn cuộn được tới nút kết thúc và không tràn ngang.

`npm --prefix frontend run check` đạt typecheck, lint, 152 Vitest và build. Contract Handoff hiện chưa có vị trí hàng chờ hoặc thời gian dự kiến, nên cả hai dòng hiện “Chưa có thông tin”. Ảnh và kiểm thử H1 dùng demo, HTTP/WebSocket fixture và mic giả lập. Chưa kiểm phiên thoại với nhân viên thật.

- `npm run test:e2e:live -- long-handoff.spec.ts --workers=1` đạt 1/1. Kiểm cập nhật đang tải, khôi phục sau mất mạng, kết quả đọc cũ và rút yêu cầu đúng lúc nhân viên nhận ca.
- `npx playwright test -c playwright.desktop.config.ts --workers=2` đạt 8/8 trên bản cuối, gồm H1 cả hai theme và kiểm kích thước 1366×768, 390×844 trong luồng sản phẩm.
- `npm run test:e2e:live -- boundary.spec.ts --grep "live operator claims" --workers=1` đạt 8/8. Kiểm nhận ca, kết thúc và trả về trợ lý trên desktop/mobile ở cả hai theme.
- `npm run test:e2e -- workspace.spec.ts --grep "customer can withdraw|operator claims a waiting|waiting handoff" --workers=1` với `GSM_DEMO_PORT=5193` đạt 3/3. Ca giọng nói khách `npx playwright test -c playwright.voice.config.ts --project=voice-desktop desktop-flow.spec.ts --grep "voice controls stay available" --workers=1` đạt 1/1.
- Lượt kiểm rộng phát hiện hai ca đặt xe demo ngoài H1 còn trông đợi mã hiển thị `GSM-DEMO-` và tên link thương hiệu bắt đầu bằng `GSM-08`. Ca voice O2 còn báo hai alert khi fixture ghi chú không có phản hồi thành công. Trace các ca này ở `frontend/test-results/demo/` và `frontend/test-results/voice/`.

## Chuyến của tôi · tìm mã và phân trang 2 chuyến

Ô tìm mã nằm gọn trong khung. Form chuẩn hóa khoảng trắng ngoài, chữ thường và dấu gạch nhập tay trước khi gửi bộ lọc mã chính xác. Sidebar hiển thị hai chuyến mỗi trang. Hàng nút tròn dùng các trang đã tải và giữ thao tác tải tiếp qua cursor. Mục thông tin xe/người đi đã bỏ dòng điều phối. Nút hỗ trợ dùng chung gradient, độ phóng và thiết lập giảm chuyển động của nút Gặp nhân viên.

## Danh sách gọn và bản đồ lớn cho Chuyến của tôi · 01/12/2026

`TripPage.tsx` và `trips-screen.css` giới hạn 3 chuyến mỗi trang, rút gọn địa chỉ bằng CSS, giữ mã và địa chỉ đầy đủ ở chi tiết. API lịch sử dùng cursor và không trả tổng số. Các nút số chỉ điều hướng qua dữ liệu đã tải, “Tải thêm” tiếp tục lấy cursor. Mobile hiển thị từng màn danh sách hoặc chi tiết. Card chi tiết gom mã/sao chép, cước và trạng thái vào đầu thẻ, đặt bản đồ toàn chiều ngang, thu thông tin xe/người đi vào disclosure.

`PlannerMap.tsx` cập nhật kích thước SDK trước khi căn ghim. Tuyến tiếp tục dựa trên projection của đúng option; khi thiếu, hiển thị thông báo và giữ ghim có tọa độ. Kiểm frontend đạt 152 test và build. Playwright desktop 8/8 qua fixture. Đã chụp trước/sau tại 1440×900 và ảnh sau sửa ở 1366×768, 390×844 cho hai theme trong `frontend/test-results/trips-compact/`. Chưa nghiệm thu hình học lịch sử qua dịch vụ thật.

## Thẻ chi tiết chuyến đi · 01/12/2026

`TripPage.tsx` và `trips-screen.css` gom nội dung C8/C9 vào một thẻ nổi trên nền chuyển sắc có lưới chấm. Chỉ header hiển thị badge trạng thái, còn thẻ hành trình giữ số liệu. Trên bố cục hai cột, nút “Về danh sách” ẩn, và hiện lại khi bố cục thu về một cột. Các hành động hỗ trợ, xem biên lai và đặt lại nằm trong thẻ.

`npm --prefix frontend run check` đạt 151 test và build. Playwright `history.spec.ts` đạt 2/2 qua fixture Chromium, gồm trạng thái badge, nút quay lại ở 900 px và 1440 px, biên lai và zoom 200%. Ảnh toàn trang Sáng/Tối ở `frontend/test-results/trip-master-card/`.

## Làm mới Chuyến của tôi và chi tiết chuyến · 30/11/2026

CSS chung ẩn thanh cuộn trên các trang, giữ thao tác cuộn. C8/C9 đổi nền danh sách theo theme và làm rõ chuyến đang chọn. Thẻ hành trình hiển thị quãng đường, thời lượng và trạng thái ở một vị trí. Mini-map dùng tọa độ trong booking và geometry của đúng option nếu GET quote còn trả projection. Nếu projection hết hạn hoặc thiếu, chỉ hiện các ghim khả dụng và thông báo. Thẻ xe tách tên và biển số khi snapshot có định dạng tên · biển. Biên lai đọc tổng cước đã lưu, không suy ra trạng thái thanh toán. Nút hỗ trợ đưa về màn gọi và focus vào Gặp nhân viên, khách tự gửi yêu cầu.

Ảnh Chromium Sáng/Tối ở `frontend/test-results/trips-refresh/`. `npm --prefix frontend run check` đạt 151 Vitest và build. Playwright desktop kiểm biên lai, Escape và trả focus, nút hỗ trợ, biển số, ẩn scrollbar và thao tác bàn phím ở zoom 200%. Lượt này kiểm qua fixture, chưa xác nhận tiles và hình học lịch sử trên dịch vụ thật.

## Bố cục đặt xe C3–C5.5 · 30/11/2026

Luồng khách tính chiều cao theo header thực tế. `CallPage` bỏ vùng trạng thái mic ngoài panel thoại. C3 bỏ dòng báo mic tạm dừng và đặt CTA ngay dưới vùng nhập. C4 chuyển nút mở panel thoại vào đầu rail báo giá. C5 bỏ badge ngoài hộp thoại, thu gọn phần đọc và ẩn scrollbar, giữ khả năng cuộn nội dung dài. Ảnh ô tô và xe máy do Quốc cung cấp được thu về 480×320 và dùng chung qua `ServiceVehicleArt` ở C3, C4 và C5.5.

Ảnh Sáng/Tối 1440×900 ở `frontend/test-results/booking-viewport/`. Ca `tests/voice/desktop-flow.spec.ts` chạy qua giao diện sản phẩm với HTTP/WebSocket fixture và mic giả lập. VietMap và thiết bị thật chưa được kiểm lại trong lượt này. `npm --prefix frontend run check` đạt typecheck, lint, 151 Vitest và build.

Playwright desktop đạt 8/8 với `playwright.desktop.config.ts`. Ca voice desktop cuối đạt sau khi kiểm thêm C3 ở 1280×720, CTA trong khung và trang không cuộn. C5 kiểm focus CTA ở 1100×760. Ca rail C1/C2 đạt với `playwright.voice.config.ts`.

Sau review, ảnh xe 480×320 lưu PNG giữ alpha gốc và nút đầu rail C4 dùng avatar Bé Xanh cùng nhãn “Cuộc gọi”. Đã chạy lại ca voice desktop với fixture và xem ảnh C4/C5.5a Sáng/Tối ở `frontend/test-results/booking-viewport/xe-trong-suot-va-be-xanh.jpg`.

Lượt chỉnh C4–C6 ẩn scrollbar danh sách xe, bỏ nhãn giá mẫu lặp và giữ nguyên nội dung xác nhận do server trả. C6 hiển thị mã rút gọn màu trắng ở theme tối, sao chép nguyên mã và hiện mã đầy đủ nếu clipboard bị chặn. Nhãn “Chuyến thử nghiệm” chỉ xuất hiện khi backend báo điều phối thử nghiệm. Chromium kiểm CTA C6 ở 1280×720 và gradient/scale của nút “Gặp nhân viên” ở cả hai theme, gồm chế độ giảm chuyển động. FE check 151 test, desktop 8/8, voice flow và 5 ca HTTP liên quan đạt qua fixture. Ảnh ở `frontend/test-results/booking-viewport/bao-gia-xac-nhan-ket-qua.jpg`.

## Header kính mint và petrol

Login, QA login và workspace sử dụng màu kính trong `frontend/src/shared/ui/header-brand.css`. Tab đang chọn lấy từ route trong `WorkspaceLayout.tsx`. Header C5 khi có bản đồ thật dùng cùng nền kính; quy tắc cũ trong `urban-map-artwork.css` và kỳ vọng trong `frames.spec.ts` đã cập nhật. Ảnh trước và sau ở `frontend/test-results/glass-header/`. Chrome xác nhận header workspace cao 89 px ở 1440×900, có phản hồi hover ở hai theme, mở được menu tài khoản và dùng được focus bàn phím. Ở 390 px trang không tràn ngang. Header login vẫn bám mép khi cuộn.

## Đường đồng mức Dark Mode · 30/11/2026

Các vùng desktop đã dùng `shared/ui/UrbanMapArtwork.tsx` chuyển giữa mạng phố sáng và đường đồng mức tối theo theme hiện hành. `shared/ui/TopographicContours.tsx` vẽ hai cụm SVG ở hai góc; `shared/ui/urban-map-artwork.css` giữ tỉ lệ nét trên rail và áp viền nét đứt. `pages/auth/LoginPage.tsx` và `auth-screen.css` đặt cụm ngoài trang riêng với thẻ giới thiệu, trong thẻ có tuyến giữa hai mốc rỗng. Hình ảnh địa lý của hành trình vẫn do renderer bản đồ phụ trách.

Ảnh trước/sau ở `frontend/test-results/night-contours/` (1672×941): ảnh PNG Light của login trên Vite 5173 và sidebar khách trên Vite demo có cùng hash với mốc trước sửa. Đã xem ảnh Dark, kiểm tra email đang nhập khi đổi theme, khôi phục Dark sau tải lại và chiều rộng 390 px. Các ảnh sidebar dùng phiên demo. `frontend/tests/desktop/frames.spec.ts` kiểm tra ở từng theme chỉ một loại vân xuất hiện và việc ẩn artwork không đổi kích thước hoặc vùng cuộn.

- Các file triển khai trong `frontend/src/`: `shared/ui/TopographicContours.tsx`, `shared/ui/UrbanMapArtwork.tsx`, `shared/ui/urban-map-artwork.css`, `pages/auth/LoginPage.tsx`, `pages/auth/auth-screen.css`, `pages/customer/voice-call-screen.css`. Các file còn lại là `frontend/tests/desktop/frames.spec.ts`, `frontend/DESIGN.md` và tài liệu bàn giao này.
- Kiểm tra: 151 Vitest, typecheck, lint, build, 8 ca desktop và 3 ca phục hồi khi hết xe đạt. Sau tinh chỉnh nét hành trình C2, ở 1440×900 mép trên SVG cách đáy nút kết thúc 39 px. Ảnh `rail-call-dark.png` chụp sau tinh chỉnh.

## Login A1/A2 · nền bản đồ theo ảnh tham chiếu 2 · 30/11/2026

`frontend/src/pages/auth/LoginCityMap.tsx` vẽ mạng đường và vòng xuyến ở hai lề phía dưới header. `LoginPage.tsx` dùng lớp nền này ở cả hai bước OTP. Trong `auth-screen.css`, thẻ giới thiệu dùng lại `UrbanMapArtwork` với màu nét theo theme, viền 11 px, hai vòng sau Bé Xanh và hành trình ngắn ở góc dưới phải. Các chỉnh sửa chỉ áp dụng cho login.

Đã đối chiếu ảnh thật từ Vite ở 1672 × 941 (Sáng/Tối) và 390 × 844 (Sáng), lưu vào `frontend/test-results/login-urban/`. Login vừa khung desktop và cuộn dọc trên điện thoại. Build frontend, lint hai component, 2 test form và 4 test Playwright trong `tests/live/otp.spec.ts` đạt. Các bài OTP kiểm tra bằng phản hồi API kiểm thử.

## Urban Map Pattern desktop · 30/11/2026

Ảnh QA trong thư mục `frontend/test-results/urban-sidebar/` được ghi theo đường dẫn của lần chạy gốc. Các tệp ảnh này không có trong bộ hồ sơ hiện có.

Trên `Quoosc@8553964`, mẫu `VoiceRailArtwork` đã duyệt được chuyển thành `shared/ui/UrbanMapArtwork.tsx` và `urban-map-artwork.css`. Nét phố dùng ô SVG user-space liên tục, đường hành trình 6/6 và viền lồng 11 px. Nền trắng dùng nét teal nhẹ. Lớp tuyệt đối, có `aria-hidden`, bỏ qua con trỏ và tự clip. C1/C2 giữ vòng sóng riêng ở Bé Xanh. Login thay đường nét và viền cũ trong thẻ hero, giữ nền toàn trang, bố cục hai cột và radar của Bé Xanh.

| Nhóm desktop | Sáng | Tối | Vùng áp dụng và nguồn |
| --- | --- | --- | --- |
| A1/A2 | Đã xem A1 và A2 | Đã xem A1 và A2 | Hero chung của `LoginPage`, OTP HTTP fixture |
| C1/C2 | Đã xem C1 và C2 | Đã xem C1 và C2 | Rail Bé Xanh của `CallPage`, phiên và transcript demo |
| C3 | Đã xem | Đã xem | Rail nhập địa chỉ `RoutePlanner`, nét hành trình phía trên footer cố định |
| C4 | Đã xem | Đã xem | Rail tóm tắt `FareScreen`, quote demo |
| C5 | Đã xem | Đã xem | Nền mờ ngoài modal `ConsentScreen` khi dùng bản đồ minh họa. `WorkspaceLayout` dùng mép header khách khi có renderer VietMap live |
| C5.5a | Đã xem | Đã xem | Rail tóm tắt `VehicleScanScreen` trong khi quét xe demo |
| C5.5b | Đã xem | Đã xem | Cùng rail của `VehicleScanScreen`, nằm sau modal tìm thấy xe |
| C6 | Đã xem | Đã xem | Rail `SuccessScreen`, nét hành trình đặt trên CTA xem chuyến |
| C8/C9 | Đã xem C8 và C9 | Đã xem C8 và C9 | Nền cột danh sách `TripPage`, kể cả khi mở chi tiết, kiểm thêm HTTP fixture nhiều chuyến |
| H1 | Đã xem | Đã xem | Rail ngữ cảnh chờ của `CallPage`, yêu cầu hỗ trợ demo |
| O1 | Đã xem | Đã xem | Sidebar `QueuePage`, dời nét hành trình lên khỏi badge bảo mật |
| O2 | Đã xem | Đã xem | Cột phiên `CallWorkspacePage`, tách khỏi bản đồ và nội dung hộp thoại |

`/dev/login` dùng thẻ giới thiệu QA của `QaLoginPage`. `/forbidden`, 404 và route error dùng nền hệ thống từ `ForbiddenPage`, `NotFoundPage` và `router.tsx`. Đã kiểm cả hai theme, gồm route error được tạo bằng cách chặn tải chunk trong Chromium. `/`, `/customer` và `/operator` chuyển hướng khi đủ điều kiện. Tài khoản dùng menu chung trong header. Các trang chẩn đoán `/voice-qa/` do launcher Python phục vụ riêng. Artwork desktop ẩn ở chiều rộng từ 960 px trở xuống.

- Ảnh Sáng/Tối của 15 trạng thái ở bảng tổng hợp (tệp QA gốc: `frontend/test-results/urban-sidebar/desktop-matrix.jpg`), ảnh gốc 1440×900 và phép đo ở `frontend/test-results/desktop/`. Ảnh route error ở `frontend/test-results/urban-sidebar/route-error-*.png`. Các màn sản phẩm chuyển Sáng → Tối → Sáng trên cùng trạng thái. Ca desktop kiểm lớp tuyệt đối, `aria-hidden`, `pointer-events`, kích thước và vùng cuộn trước/sau khi ẩn lớp. Kiểm focus và hộp thoại O2 ở 1200×900. Nhánh đặt họa tiết C5 khi có renderer live được kiểm bằng DOM trong harness.
- `npm --prefix frontend run check` đạt typecheck, lint, 151 Vitest và build. `npm --prefix frontend run build` sau lần chỉnh vị trí cuối đạt. Từ `frontend`, `npx playwright test -c playwright.desktop.config.ts --workers=2` đạt 8/8 trên build cuối. `npx playwright test -c playwright.live.config.ts otp.spec.ts boundary.spec.ts --workers=3` đạt 27/27 qua HTTP fixture. `git diff --check` đạt. Audit tĩnh còn 14 mục nút, form, select và textarea đã ghi nhận ở lượt palette.
- Lượt này dùng demo hoặc HTTP fixture cho OTP, booking, cuộc gọi và hàng chờ. Tile VietMap thật, hộp thư OTP và audio thật chưa được kiểm trong lượt artwork.

### Hai nhánh hết xe trên desktop · 30/11/2026

Trên `Quoosc@8553964`, Chromium tái hiện mất họa tiết ở cả màn báo giá bị từ chối và màn kết quả điều phối cũ. `BookingPanel.tsx` dùng `UrbanMapArtwork` sau thẻ lỗi báo giá hoặc trên nền vùng kết quả bên dưới snapshot. `desktop-frames.css` đặt nét tuyến ở nhánh kết quả phía trên nút Cuộc gọi. Khi thao tác vừa dùng biến mất và trình duyệt trả focus về `body`, focus chuyển đến tiêu đề lỗi. Tab tới **Bắt đầu yêu cầu mới** rồi Enter kết thúc phiên bằng một yêu cầu có `Idempotency-Key`, trở về C1 và đưa focus về nút bắt đầu cuộc gọi.

| Phản hồi HTTP fixture trên giao diện thật | Kết quả | Ảnh Sáng/Tối 1440×900 |
| --- | --- | --- |
| `POST /calls/{call_id}/quotes` trả `409 NO_VEHICLE` | PASS. Hiện lý do hết xe và không gửi `POST /bookings` | Sáng (tệp QA gốc: `frontend/test-results/urban-sidebar/no-vehicle-quote-conflict-light.png`) · Tối (tệp QA gốc: `frontend/test-results/urban-sidebar/no-vehicle-quote-conflict-dark.png`) |
| `GET /bookings/{id}` trả snapshot `NO_VEHICLE` sau `202 PENDING_DISPATCH` | PASS. Hiện “Không có xe”, địa chỉ, loại xe và giá từ snapshot. Một `POST /bookings` | Sáng (tệp QA gốc: `frontend/test-results/urban-sidebar/no-vehicle-legacy-no-vehicle-light.png`) · Tối (tệp QA gốc: `frontend/test-results/urban-sidebar/no-vehicle-legacy-no-vehicle-dark.png`) |
| `GET /bookings/{id}` trả snapshot `FAILED` sau `202 PENDING_DISPATCH` | PASS. Hiện “Không thành công”, giữ dữ liệu snapshot. Một `POST /bookings` | Sáng (tệp QA gốc: `frontend/test-results/urban-sidebar/no-vehicle-legacy-failed-light.png`) · Tối (tệp QA gốc: `frontend/test-results/urban-sidebar/no-vehicle-legacy-failed-dark.png`) |

Mỗi ca trong `tests/live/boundary.spec.ts` xác nhận đúng một lớp trang trí nhìn thấy, nút thao tác trong khung và tiêu đề lỗi đạt tương phản tối thiểu 4,5:1 trước khi tính nét trang trí. `npm --prefix frontend run check` đạt typecheck, lint, 151 Vitest và build. Từ `frontend`, `npx playwright test -c playwright.live.config.ts boundary.spec.ts --workers=3` đạt 26/26, gồm ba ca mới. Đã xem sáu ảnh. API, đội xe và dữ liệu điều phối của các ca này đều là fixture, chưa có kết quả live cho hai nhánh lỗi.


## Logo và điều hướng desktop · 30/11/2026

Login/OTP, QA login và workspace khách/tổng đài dùng `frontend/src/shared/ui/HeaderBrand.tsx` và PNG nội bộ. `WorkspaceLayout.tsx` dùng cùng một thanh chỉ báo Framer Motion cho tab đang mở. Mục Tài khoản nằm trong header workspace. Kiểm tra Chrome ở 1440×900 cho thấy thanh rộng 93 px ở Gọi trợ lý và 137 px ở Chuyến của tôi, khớp tab trong cả hai theme. Logo cao 48 px và hover scale 1,1. Bản build Vite đã đóng gói PNG.

## Đồng bộ palette desktop theo login · 30/11/2026

Working tree `Quoosc@8553964`. Lấy computed style từ `/login` trên Vite 5173 trước khi sửa. Palette nằm ở `shared/styles/workspace-palette.css`. Các màn áp token tại CSS sở hữu cho bề mặt, text, focus, hover, lựa chọn, CTA và disabled. A1/A2 giữ nguyên source. CTA workspace dùng chữ mực trên gradient sáng (5,81:1 và 5,96:1 ở hai đầu) và teal đặc ở dark (7,29:1). Màu các trạng thái lỗi, kết thúc, ghim và mic tiếp tục mang ý nghĩa riêng.

| Nhóm desktop | Sáng | Tối | Dữ liệu |
| --- | --- | --- | --- |
| A1/A2 | Đã xem, từng bước | Đã xem, từng bước | UI thật qua `/login`, OTP fixture |
| C1/C2 | Đã xem, từng bước | Đã xem, từng bước | Demo, transcript mẫu |
| C3 | Đã xem | Đã xem | Tuyến và địa chỉ demo |
| C4 | Đã xem | Đã xem | Quote và phương án demo |
| C5 | Đã xem | Đã xem | Consent demo |
| C5.5a | Đã xem | Đã xem | Quét xe demo |
| C5.5b | Đã xem | Đã xem | Xe và mã demo |
| C6 | Đã xem | Đã xem | Kết quả demo |
| C8/C9 | Đã xem, từng bước | Đã xem, từng bước | Demo và HTTP fixture nhiều chuyến |
| H1 | Đã xem | Đã xem | Khách chờ trong demo |
| O1 | Đã xem | Đã xem | Hàng chờ demo |
| O2 | Đã xem | Đã xem | Nhận ca, sửa tuyến, hội thoại trống và hộp thoại demo |

Ảnh và computed styles sau sửa ở `frontend/test-results/desktop/`. Harness chuyển sáng → tối → sáng trên cùng trạng thái, kiểm CTA trong 1440×900, focus và popup O2 ở 1200×900, và lịch sử ở zoom 200%. Lượt này dùng bản đồ minh họa/fixture. Chưa kiểm tile VietMap thật, inbox OTP hoặc thoại thật. Audit tĩnh còn 14 mục ngoài phạm vi màu thuộc nhóm nút, form, select và textarea.

- `npm --prefix frontend run check` đạt, build lại sau chỉnh CSS cuối đạt. Từ `frontend`, `npx playwright test -c playwright.desktop.config.ts --workers=2` đạt 8/8.
- HTTP fixture. `google-nonvoice.spec.ts` đạt 10/10 ở lượt palette.
- **Khép lỗi toast A2.** Chromium 1440×900 đo đáy header 80 px, toast cũ y=90 và cao 58 px, mép trên thẻ A2 y=146,796875 px. Khoảng chồng là 1,203125 px. `feedback.css` chỉnh riêng độ lệch toast ở login từ 10 xuống 4 px. Sáng và tối cùng kết quả y=84, đáy toast 142 px, khe tới A2 **4,796875 px**, kích thước thẻ 560×655 px. Hộp toast đăng xuất ở 1024×900 cũng có khe **4,796875 px**, thẻ 472×655 px. Toast tiếp tục nằm trên nhãn giới thiệu dưới header trong thời gian hiển thị.
- `FeedbackProvider.tsx` theo dõi header thay thế và kích thước thực để đo lại khi chuyển trang đăng nhập/đăng xuất. Header workspace đo 83 px và toast sau ổn định bắt đầu ở y=93 px. Giữ màu, icon nhỏ và timer 4 giây. Ảnh và JSON số đo ở `frontend/test-results/login-review-1130/toast-*`.
- Từ `frontend`, dùng `GSM_LOGIN_EVIDENCE=1` và chạy `npx playwright test -c playwright.live.config.ts otp.spec.ts --workers=2`: **4/4** cùng lượt, giữ assertion mép A2 và kiểm thêm logout ở viewport 1024 px. Fixture email/OTP, chưa kiểm inbox thật.
- `npx playwright test -c playwright.live.config.ts boundary.spec.ts --workers=3`: **23/23** trong một lượt sau sửa provider.
- `npm run build` và `npx playwright test -c playwright.desktop.config.ts --workers=2` trên bản cuối đạt, desktop **8/8**. ESLint hai file TS/TSX đã sửa và `git diff --check` đạt.

## Giao diện đăng nhập và OTP · 30/11/2026

Header đăng nhập và cặp thẻ dùng chung chiều rộng. Đã kiểm mép trái/phải trên Chromium 1440×900, sai lệch 0 px ở hai theme. Build và 4 ca OTP Playwright đạt. Ảnh tại `frontend/test-results/login-review-1130/`.


## Trang kiểm thử cuộc gọi trực tiếp với backend

- [Launcher QA](../../scripts/voice_ui_qa.py) phục vụ trang độc lập tại `http://127.0.0.1:8020/voice-qa/`. Trang mở cuộc gọi `LIVE` bằng tài khoản seed, gửi PCM16 qua WebSocket từ mic hoặc WAV, hiện caption và nhật ký sự kiện. TTS phát khi đủ khung, rồi browser gửi ACK sau khi Web Audio báo phát xong. Trang chờ `READY` ở các lượt đọc xác nhận và đọc trạng thái/booking từ backend.
- Để chạy lại, chuẩn bị DB loopback `gsm08_eval_*` đã migrate/seed và cấu hình provider theo [hướng dẫn QA voice](../../eval/voice/README.md#chạy-thử-và-lưu-bằng-chứng). Chạy `python -B scripts/voice_ui_qa.py --port 8020`. Lượt kiểm DeepSeek dùng adapter QA local từ pilot provider. Màn hình kiểm chuỗi hội thoại và ACK browser; phát khi đã nhận đủ audio là lựa chọn của trang này nên số thời gian phát không đại diện cho streaming ở giao diện chính.
- Chromium gửi bốn WAV happy path qua UI, nhận năm phản hồi audio và gửi năm ACK sau playback. Google STT/TTS, DeepSeek và VietMap chạy thật. Hai lần đọc xác nhận nhận `READY`. Chỉ lượt đồng ý cuối tạo đúng một booking `CONFIRMED/SIMULATED`, khớp WebSocket, REST và DB. Mic giả lập khởi tạo được frame, track đóng khi kết thúc call. Test PCM, lint launcher và kiểm origin đạt.
- Trang `http://127.0.0.1:8021/voice-qa/` chạy profile QA `--manual-endpoint` để đối chứng khi lượt mic bị chốt sớm. Backend giữ PCM đến `client.audio.commit`. Chromium gửi WAV có thêm khoảng nghỉ 1,8 giây, backend chốt qua `voice.endpoint.manual_pcm` với 11,02 giây PCM và Google STT nhận cả hai địa danh trong cùng một lượt. Trang `8020` dùng VAD tự chốt sau 1,28 giây.

## Hiển thị ghim VietMap cùng tên

- Giao diện dùng `AddressCandidate.label` từ backend cho cả điểm đón và điểm đến. Chromium nạp lại kết quả thật từ một ca QA, xác nhận ba nhãn Nhà Hát Lớn và hai nhãn Nội Bài hiển thị riêng, rồi kiểm mỗi thao tác chọn mục thứ hai gửi đúng `candidate_id` trong request mô phỏng. [Danh sách trên màn hình cuộc gọi](../../frontend/src/modules/booking/ui/BookingPanel.tsx).

## Tự điền điểm đón GPS khi mở màn gọi

- Khi `/ready` hỗ trợ GPS, vị trí hiện tại hợp lệ của khách tự đặt xe được tra và lưu làm điểm đón trước khi mở điều khiển thoại. Ghim thiết bị và ô điểm đón tách riêng trong lúc chờ địa chỉ. GPS đến muộn nhường chỗ cho địa chỉ khách đã nhập và ứng viên agent đã tìm. [Controller](../../frontend/src/modules/booking/model/useBookingController.ts).
- Mười ca GPS Chromium với fixture qua, gồm quyền đã cấp, không cấp, tra chậm và `VOICE_FIRST` tự lưu khi khóa nhập tay. Ca `voice-auto` kiểm khi Reverse đang chờ, khi địa chỉ đã hiện, một lần tạo phiên, một Reverse, một lưu điểm đón và không tự bật mic. Chưa thử bằng GPS thiết bị thật. [Ca kiểm](../../frontend/tests/live/google-nonvoice.spec.ts).

## Tích hợp main vào nhánh voice · 27/11/2026

Merge `origin/main@c70d162` (PR #45) vào `fix/voice-audio-latency` tại `4cdb6e6`. `CallPage.tsx` tự gộp phần hiển thị toast với phần voice hiện có. Giữ cả hai mục bàn giao desktop từ main và hai mục local về GPS và ghim VietMap.

Trên working tree đã gộp, `npm --prefix frontend run check` đạt typecheck, lint, 149 Vitest và build. Vite cảnh báo kích thước chunk. Pytest chọn lọc cho graph, consent, độ trễ, host, VietMap và benchmark đạt 240 test và 122 subtest.

Playwright với Chrome cài trên máy và cổng riêng đạt 27/37 ca HTTP fixture, gồm đủ 10 ca GPS. Tám ca kết thúc hỗ trợ vướng phép đo tương phản trên nền gradient. Ca `END_CALL` tái hiện cùng lỗi trên `main@c70d162`. Hai ca còn lại vướng focus nút cập nhật booking và vị trí toast OTP.

Bộ WebSocket với mic giả đạt 6/10. Ba ca thiếu trạng thái mic đang thu và một ca sai khoảng phát TTS. Ca thử lại trên `29b6777` dừng ở nút bật lại mic, nên chưa xác định được nguyên nhân các lỗi voice sau merge. Lượt này dùng fixture và trace local trong `frontend/test-results/merge-main-4cdb6e6/`. Đọc tiếp `boundary.spec.ts`, `otp.spec.ts` và `wire.spec.ts` để đối chiếu các ca đỏ.

## Chuyển động và kết thúc hỗ trợ · 26/11/2026

Diff FE sau bản nghiệm thu `277b22a`. Provider thông báo nằm ở `frontend/src/shared/ui/feedback/`. O2 dùng dialog native với phím Escape, focus ban đầu ở Hủy và trả focus khi đóng. Sau khi backend xác nhận, O1 hiện toast theo kết quả END_CALL hoặc RESUME_AGENT. Toast gọi xe dùng chung màu và dấu kiểm. Các preset dùng cho đăng nhập, chọn xe, panel và lịch sử đã giảm khoảng dịch chuyển; chế độ giảm chuyển động giữ thời gian đọc thông báo.

Kiểm trên Chromium với HTTP fixture và demo: 27 ca boundary/OTP, 19 ca workspace/bàn phím. Typecheck, lint, 150 Vitest và build đạt. Clip thao tác desktop, popup sáng/tối và toast tại `frontend/test-results/o2-motion-2026-11-26/`. Kết quả với production build của SHA trước đó ở mục dưới.

## Nghiệm thu desktop production build · 26/11/2026

FE và BE cùng SHA `277b22a024952332491ef812073769952649901c` trên Quoosc. Diff README đội xe từ trước chỉ là tài liệu. Không đổi source sản phẩm sau QA. Dùng `VITE_API_BASE_URL=''`, `VITE_GSM_WEB_SESSION=1` và `npm --prefix frontend run check` để tạo `dist`. Chromium 1440×900 chạy cùng origin HTTPS loopback `58443` trên FastAPI `APP_ENV=production`, PostgreSQL cô lập `55486`, Redis cô lập `56386`, REST 1.11.0, `NONVOICE_PILOT`, SMS và voice tắt. `/ready` trả 200. Dùng VietMap server và tile key local. SMTP thay adapter gửi bằng hộp nhận trong bộ nhớ cho các địa chỉ synthetic. Browser harness tạm dựa trên `scripts/gsm_integration/browser.cjs`; luồng UI đi qua `/login`, không dùng dev login.

| Luồng | SHA | Dịch vụ thật / fixture | Kết quả | Bằng chứng trong `frontend/test-results/production-desktop-2026-11-26/` | Còn lại |
| --- | --- | --- | --- | --- | --- |
| Email OTP khách và nhân viên | `277b22a` | FastAPI, PostgreSQL, Redis và cookie HTTPS local; SMTP fixture | PASS mã sai 401, cooldown, bấm đôi một request, vai trò đúng, F5 giữ phiên, đăng xuất rồi F5 về login. Toast xuất hiện một lần dưới header, còn thấy sau 1,4 giây, không lặp sau F5. | `toast-OPERATOR-f26.png`, `toast-CUSTOMER-h26.png`, đoạn đầu hai clip | Chưa có hộp thư được chỉ định cho lượt này. SMTP relay và inbox thật chưa kiểm. |
| GPS và đặt tay | `277b22a` | VietMap Reverse, Places, Route v4 và Street/Dark thật; browser tọa độ công cộng/denied fixture; giá PROJECT_DEMO, điều phối SIMULATED | PASS auto lưu điểm đón và hiện ghim trên `/customer/call` khi đã cấp quyền, không dropdown hoặc xác nhận lần hai. Khi tạo phiên lưu GPS, frame chuyển C1 → C2 trong cùng màn gọi. Denied vẫn nhập tay được. Tìm hai địa danh công cộng, sửa điểm đến, đổi ô tô ↔ xe máy giữ một POST quote. Sau chỉnh, ô tô 1.820 m / 337 s và xe máy 1.005 m / 126 s. Bấm đôi xác nhận gửi một POST, nhận `201 CONFIRMED`, quét ít nhất 4,8 s, mã UI khớp phản hồi và DB có đúng một booking. | `gps-granted.png`, `vietmap-*.png`, `booking-confirmed-p26.png`, `booking-motion-p26.webm` | GPS thiết bị thật chưa kiểm. Ca live này có cả hai loại xe. VietMap trả hai gợi ý trùng nhãn cho một truy vấn, QA chọn theo vị trí trong danh sách; khả năng phân biệt nhãn trùng còn hạn chế. |
| Tổng đài O1/O2/H1 | `277b22a` | Hai operator và một customer trên API/DB thật; VietMap Places/Routes/Tiles thật ở ca sửa tuyến; ngắt phản hồi bằng Chromium | PASS nhận ca, ghi chú bấm đôi một POST, khách và operator khác bị từ chối, mở lại cùng ca sau đóng tab, reload đọc lại note. O2 có canvas/tuyến và hai ghim, sửa điểm đến gỡ tuyến và ghim cũ. Kiểm lịch sử và số trong ngày theo tài khoản. Hủy popup trả focus bằng Escape và chuột. Mất phản hồi sau resolve, cùng key đối soát được và mất quyền đọc ca. | `operator-before-edit.png`, `operator-after-edit.png`, `operator-modal-f26.png`, `operator-modal-r26.png`, `operator-motion-r26.webm` | Voice engine và hạ tầng public ngoài đợt. |

Review sáng/tối 1440×900 đối chiếu export Figma `Gsm08AuthScreen`, `Gsm08FareScreen`, `Gsm08OperatorWorkspaceScreen` và Cineon `src/main.jsx` cùng `shared/motion/movie-motion.ts`/CSS của GSM-08. Bản build thể hiện toast top-center dưới header, phản hồi rê/chọn xe và tuyến đổi theo tab, nền mờ popup cùng vòng focus ở nút Hủy. CTA và attribution hiện trong viewport; C4 xe máy còn khoảng trống dưới danh sách một thẻ. Lượt giảm chuyển động kiểm thao tác đăng nhập, GPS và O1/O2 sửa tuyến/lưu/mở lại. Clip dùng tài khoản QA, che ô và chữ số OTP khi nhập. Vite có cảnh báo kích thước chunk.

Bản build đủ để đưa lên host pilot kiểm tiếp. Nghiệm thu phát hành còn cần OTP qua inbox được chỉ định trên origin HTTPS của host. Lượt này chưa deploy.

## Build trước triển khai · 25/11/2026

`npm run check` đạt typecheck, lint, 150 Vitest và build với API cùng origin và `VITE_GSM_WEB_SESSION=1`. Kiểm thử gateway chọn rõ chế độ Bearer cho client cũ và kiểm DELETE kèm cookie cho web. Vite vẫn cảnh báo một số chunk vượt 500 kB. Bản đồ khách đã kiểm với Places/Routes/Tiles VietMap thật. Phạm vi fixture của từng ca tổng đài ghi riêng bên dưới.

## Ca và ghi chú tổng đài viên · 25/11/2026

- `Quoosc@729074b` với diff đang chờ review. `QueuePage.tsx` nối số ca đã xử lý hôm nay từ server. `OperatorAssignments.tsx` cấp danh sách **Phiên của tôi** và **Lịch sử hỗ trợ**, có tải lại và tải thêm. Mở đúng workspace theo ID ca còn được giao. Lịch sử xem được ghi chú của chính nhân viên.
- `CallWorkspacePage.tsx` và `OperatorNotes.tsx` lưu bằng gateway REST 1.11.0. Khóa gửi đồng thời, giữ UUID khi cần thử lại cùng ghi chú và đọc lại từ server sau reload. Ghi chú chỉ hiện trong ngữ cảnh operator được phép.
- Kịch bản `operator-backlog` cũng dùng cửa sổ đăng nhập lại độc lập để xác nhận tìm được ca đang sở hữu. Log Uvicorn của lượt QA cuối ở `%TEMP%\gsm08-integration-s51gugwz\uvicorn.log`; đã kiểm nội dung ghi chú synthetic không xuất hiện trong log.
- `npm --prefix frontend run check` đạt typecheck, lint, 149 Vitest và build. Vite có cảnh báo về kích thước chunk. Chạy Chromium với `GSM_INTEGRATION_MODE=pilot-fixture`, `GSM_INTEGRATION_UI=http://127.0.0.1:5195`, `GSM_INTEGRATION_SCENARIO=operator-backlog` và PostgreSQL QA qua `python -m scripts.gsm_integration.run`. Kiểm mở lại ca sau khi đóng tab, reload, ghi chú bấm đôi, phân quyền hai operator, khách không thấy ghi chú, lịch sử và số ca trong ngày. `operator-end` và `handoff-review` cũng đạt trong lượt hồi quy. FastAPI/PostgreSQL thật, bản đồ/voice dùng fixture. Host/domain chưa nghiệm thu.

## Desktop O2 và khép H1/O1 · 25/11/2026

Working tree `Quoosc@729074b`, tiếp nối diff đang chờ review. Phạm vi desktop, giữ voice engine, đội xe và REST contract.

- H1/O1. `QueuePage.tsx` tìm theo nhãn lý do tiếng Việt, reason_code và ID (có thể dán tiền tố kèm `#`). GET operation 404 cho phép gửi lại đúng key. Khi operation đã tồn tại, quyền gửi lại được xóa, kể cả PROCESSING. Nếu operation SUCCEEDED mà GET ticket trả 403/404 hoặc ca đã đổi người, quay về hàng chờ mới và thông báo. `WaitingContext.tsx` chỉ dịch chính xác câu mặc định `Customer requested assistance.` ở lớp hiển thị. Các nội dung đã che từ backend giữ nguyên.
- O2. `E:/BUILD-PHASE/UIFIGMA_GSM08/src/App.tsx` (`Gsm08OperatorWorkspaceScreen`) và `src/index.css` → `CallWorkspacePage.tsx` và `workspace-screen.css`, giữ ba cột thoại/hành trình/thao tác. Hai vùng hội thoại/công cụ cuộn riêng, ngữ cảnh và footer thao tác giữ trong tầm nhìn. Cineon `components/shared/WarningModal.jsx` → nền mờ, cặp hủy/xác nhận, dùng dialog native để giữ focus, Escape và trả focus. `app/(admin)/orders/page.jsx` → viền/ring khi focus input và chuyển màu ngắn. Dùng token GSM-08 và reduced motion.
- O2 chỉ hiển thị khi ticket đúng ID, CLAIMED và operator_id trùng phiên. Đọc 403/404 đóng ngữ cảnh đã cấp. Giữ journal phân trang + live theo seq và khử trùng. Đề xuất từng slot theo revision, giữ ID cho ứng viên trùng nhãn, hiển thị địa chỉ chi tiết khi có. `updateRouteDraft` thuộc CUSTOMER theo contract, nên khách chọn candidate ID và xác nhận hai điểm. Operator chuẩn bị quote/confirmation, khách tự đồng ý đặt. POST resolve mất phản hồi đối soát bằng operation cùng key, kiểm loại và ID tài nguyên; sau resolve quyền đọc ticket của operator có thể đã bị thu hồi.
- Kiểm thử FE `npm --prefix frontend run check` đạt 149 Vitest. Chromium `boundary.spec.ts long-handoff.spec.ts` 20/20 và voice desktop `customer-rail.spec.ts desktop-flow.spec.ts` 3/3. HTTP/WS fixture kiểm journal nhiều trang, loại trùng theo seq, response tìm địa chỉ chậm, nhãn trùng có ID riêng, mất quyền và reduced motion.
- Chromium → Vite `5195` → FastAPI `58081` → PostgreSQL QA `55484`, migrate/seed; `GSM_INTEGRATION_MODE=pilot-fixture`, `GSM_INTEGRATION_SCENARIO=handoff-review,handoff,operator-end`, `GSM_INTEGRATION_RESTORE_WEB=1`, `GSM_INTEGRATION_RECORD=1`, chạy `.venv/Scripts/python.exe -X utf8 -m scripts.gsm_integration.run`. Đạt claim 200/409, lọc O1 qua UI, mở O2 trực tiếp/refresh với cookie dev, hết phiên về đăng nhập, mất quyền sau resolve. Cả hai slot được đề xuất rồi khách chọn đúng ID, xác nhận và lấy quote mới; DB ghi một booking sau khách đồng ý. Trả về AI cập nhật H1/O1. Escape hủy kết thúc và trả focus; bấm đôi chỉ gửi một POST END_CALL. Khi làm mất phản hồi sau commit, GET operation cùng key đối soát SUCCEEDED và DB cho thấy call ENDED. Places/Routes fixture, cookie/FastAPI/PostgreSQL chạy thật tại QA.
- Ảnh O2 và O2 đang sửa địa chỉ 1440×900 sáng/tối, ảnh H1/O1 sau sửa và clip `operator-workspace.webm` tại `frontend/test-results/o2-2026-11-25/`.
- Chốt desktop O2. `RouteMap` dùng cùng renderer VietMap của booking, lấy 0/1/2 ghim từ snapshot và giữ khu vực bản đồ riêng với thẻ hành trình. Sau POST quote đọc projection bằng GET, chỉ vẽ geometry đúng ca/revision/option còn hiệu lực. Chỉnh điểm bỏ tuyến cũ và mất quyền gỡ cả bản đồ. Lượt QA bổ sung dùng Vite 5194 (tile key local), FastAPI 58081, PostgreSQL 55484, `pilot-fixture`, `GSM_INTEGRATION_SCENARIO=handoff`, `GSM_VERIFY_MAP_CANVAS=1` và `GSM_INTEGRATION_RESTORE_WEB=1`. Đạt Street/Dark với tiles VietMap thật, thử lại sau style 403 giả lập, 0/1/2 ghim, trước/sau báo giá, gỡ canvas khi hết quyền và O1 → O2 → H1. Places/Routes dùng fixture; ảnh 1440×900 tại `frontend/test-results/o2-final-2026-11-25/`.
- Đối soát O2 khóa trong lúc đọc operation và chỉ bật gửi lại cùng key sau 404. PROCESSING xóa nút gửi lại; SUCCEEDED replay đúng lệnh; FAILED cho thao tác mới. Bỏ phản hồi đến sau khi mất quyền. Chromium `desktop-flow.spec.ts --project=voice-desktop -g "operator follows"` đạt 1/1, gồm bấm đôi và các nhánh đối soát. FE check đạt 149 test và build.
- Các nhóm màn desktop đã bàn giao gồm đăng nhập A1/A2, gọi và đặt xe C1–C6, lịch sử C8/C9, khách chờ H1, hàng chờ và workspace O1/O2. Bốn API được ghi vào backlog ở mốc O2 đã hoàn thành trong REST 1.11.0, xem mục mới nhất bên trên.
- Tại mốc O2, `listHandoffQueue` chỉ trả WAITING. Chưa kiểm âm thanh thực giữa hai máy hoặc VietMap live trong lượt O2.

## Desktop H1 và O1 · 25/11/2026

Working tree `Quoosc@729074b` tiếp nối C8/C9, giữ các diff của nhóm. O2 chỉ kiểm điểm vào, giữ voice engine và nghiệp vụ đội xe.

- C8/C9. `TripPage.tsx` khóa nút về danh sách và Back trong lúc CREATE_CALL/REBOOK hoặc đối soát đang chạy. Hai lần bấm chỉ ghi một yêu cầu. Phản hồi sau unmount không tự mở màn gọi. Kết quả chưa rõ được đọc theo operation và cho phép gửi lại thủ công cùng payload/key sau 404. C8 desktop tự xem trước chuyến đầu của danh sách hợp lệ, giữ URL C8 và không giành focus. C9 mở theo ID rõ ràng và giữ lỗi truy cập thay vì chọn chuyến khác. `trips-screen.css` đặt badge dưới mã để mã 32 ký tự vừa một dòng trong ảnh QA hai chuyến.
- Figma `E:/BUILD-PHASE/UIFIGMA_GSM08/src/App.tsx` và `src/index.css`: `Gsm08HumanWaitingScreen` → `WaitingContext.tsx`, `CustomerHandoff.tsx`, `handoff-screen.css` với rail ngữ cảnh và thẻ chờ. `Gsm08OperatorQueueScreen` → `QueuePage.tsx`, `queue-screen.css` với rail, số liệu trang đã tải và bảng. Cineon `src/app/(admin)/orders/page.jsx` → nút tải có disabled khi yêu cầu đang chạy và phản hồi hover dòng bảng. GSM-08 mở rộng hover cho focus bàn phím, giảm chuyển động theo hệ điều hành. Thao tác rút/nhận xử lý ngay trong màn.
- H1 lấy WAITING/CLAIMED/CANCELLED/RESOLVED từ API, khóa nút rút khi đang gửi, đưa focus về heading khi trạng thái chờ kết thúc trong vùng đang thao tác. Claim chỉ xác nhận đã có nhân viên nhận ca. Trạng thái âm thanh đọc riêng từ cuộc gọi. Refresh của WS và polling cùng đi qua đọc snapshot; cùng ticket không quay từ CLAIMED về WAITING. O1 làm mới nền mỗi 10 giây ở trang đầu, hoặc khi tab hoạt động/kết nối lại. Khi đã tải thêm trang, giữ các hàng cho đến khi bấm tải lại. Chỉ vào O2 khi response CLAIMED khớp ticket và operator ID đang đăng nhập.
- QA `GSM_INTEGRATION_MODE=pilot-fixture`, `GSM_INTEGRATION_SCENARIO=handoff-review,booking`, `GSM_INTEGRATION_RECORD=1`, chạy `.venv/Scripts/python.exe -X utf8 -m scripts.gsm_integration.run`. Vite `5197`, FastAPI `58081`, PostgreSQL loopback cô lập `55484` migrate/seed. H1 bấm rút 2 lần chỉ có 1 POST. Hai operator cùng claim một ticket nhận 200/409, chỉ người được phân ca truy cập O2. Sau claim, khách rút bị 409, và ca claim/withdraw đồng thời trả đúng một 200 và một 409. Polling thấy CLAIMED rồi RESOLVED. Ca hỗ trợ không tạo booking. C8/C9 dùng hai booking QA, đặt lại tạo quote mới và không tạo booking mới. Places/Routes là fixture, chưa thử âm thanh live giữa hai máy.
- `npm --prefix frontend run check` đạt typecheck, lint, 146 Vitest và build. Chromium `boundary.spec.ts long-handoff.spec.ts` đạt 20/20, chạy lại 2/2 ca history/long-handoff sau khi thêm CREATE_CALL chậm, browser Back, reconnect, tab hiện lại và snapshot WAITING cũ. Voice config `customer-rail.spec.ts desktop-flow.spec.ts` đạt 3/3 và ca `wire.spec.ts -g "bounded reconnect"` đạt 1/1. WS, PCM và mất mạng dùng fixture. Ca tranh ca, claim/withdraw và quyền mở O2 đối chiếu server/DB QA thật.
- Bằng chứng 1440×900 và clip ghép hai cửa sổ `handoff-two-windows.webm` ở `frontend/test-results/h1-o1-2026-11-25/`. Có ảnh H1 WAITING và CLAIMED cùng O1 sáng/tối, C8/C9 mã 32 ký tự và ảnh entry O2.

## Desktop C8 và C9 · 25/11/2026

Working tree từ `Quoosc@729074b`. Giữ các diff C1–C6 và README đội xe đang chờ review.

- C5.5b/C6. `BookingPanel.tsx` dùng `dispatch_snapshot.vehicle_ref` làm bằng chứng phân xe. `VehicleScanScreen.tsx` thống nhất lời xác nhận ở popup và nền khi thiếu phân xe. `SuccessScreen.tsx` phân biệt đã phân xe, đã phân xe mô phỏng và đang chờ thông tin. Nhãn phương tiện không dùng để suy ra xe đang di chuyển.
- Figma `E:/BUILD-PHASE/UIFIGMA_GSM08/src/App.tsx` (`desktop-c89`, `Gsm08MyTripsScreen`) và `src/index.css` → hai cột master/detail trong `TripPage.tsx` và `trips-screen.css`. Cineon `account/account-history/page.jsx` → hover bóng thẻ và mở mục theo booking ID. Cineon `account/account-history/[bookingId]/page.jsx` → effect đọc theo ID và phản hồi hover ở hành động phụ, dùng màu GSM-08 và thêm focus tương đương. Giữ chuyển động về danh sách hiện có và bỏ hoạt ảnh theo reduced motion.
- C6 và thẻ C8 cùng mở `/customer/trips?bookingId=…`. C9 chỉ áp dụng phản hồi đúng ID, phiên điều hướng và lần thử. Focus đến tiêu đề chi tiết, quay về mục vừa chọn khi về C8. Giữ điều kiện ownership từ API, cursor server, bộ lọc mã chính xác, lỗi tải/thử lại và khôi phục hành trình qua rebook. Giờ hiển thị theo Việt Nam. C9 đọc thông tin cước từ booking đã lưu.
- QA `GSM_INTEGRATION_MODE=pilot-fixture`, `GSM_INTEGRATION_SCENARIO=booking`, `GSM_INTEGRATION_RECORD=1`, chạy `.venv/Scripts/python.exe -X utf8 -m scripts.gsm_integration.run`. Vite live `5197` → FastAPI `58081` → PostgreSQL cô lập `55484` đã migrate/seed. C6 → C9 → C8 → C9 bằng Enter → reload/đăng nhập lại → đặt lại đạt. Cước lịch sử khớp booking gốc, quote mới có ID mới và giá hiển thị khớp option mới. Network có một POST tạo booking cho chuyến gốc, DB một booking gốc và 0 booking cho hành trình đặt lại. Giá `PROJECT_DEMO`, điều phối `SIMULATED`, Places/Routes fixture. Chưa đánh dấu provider hoặc thoại live.
- Kiểm thử `npm --prefix frontend run check` đạt 143 Vitest, typecheck, lint và build. `playwright.live.config.ts boundary.spec.ts google-nonvoice.spec.ts --workers=2` đạt 28/28 với HTTP fixture. Ca mới kiểm chọn nhanh, phản hồi ngược thứ tự, Back, hết phiên và backend từ chối chuyến ngoài quyền, không gửi mutation từ C8/C9. `playwright.voice.config.ts desktop-flow.spec.ts --project=voice-desktop --workers=1 -g "voice controls stay"` đạt 1/1 với PCM/HTTP/WebSocket fixture.
- Ảnh C8/C9 hai theme 1440×900 và clip `c6-c9-c8-rebook.webm` ở `frontend/test-results/c8-c9-2026-11-25/`.

## Desktop C5.5b và C6 · 25/11/2026

Working tree `Quoosc@729074b` tiếp nối C3–C5.5a và giữ riêng thay đổi tài liệu đội xe. Phạm vi là desktop.

- C5/C5.5a. `CallPage.tsx` và `voice-call-screen.css` giữ một live region mic từ VoicePanel trong cụm góc phải, bỏ hàng chiếm chiều cao và chỉ báo lặp trong C5 desktop. Cụm đáy C5.5a nằm ngoài vùng dock khi mở ở 1440×900. Hồi quy kiểm DOM, focus và điều khiển mic trên cùng phiên với PCM giả.
- C5.5b. `E:/BUILD-PHASE/UIFIGMA_GSM08/src/App.tsx` (`desktop-c55b`, nhánh `found` của `VehicleScanScreen`) và `src/index.css` → `VehicleScanScreen.tsx` / `vehicle-scan-screen.css`. `WarningModal.jsx` của Cineon → nền mờ, popup giữa màn và phản hồi hover. Tiêu đề popup nhận focus, tiếp tục bằng bàn phím; dock Bé Xanh vẫn truy cập được. Giữ thời gian quét và điều kiện backend CONFIRMED, hiện rõ điều phối mô phỏng.
- C6. Figma `Gsm08SuccessScreen` → `SuccessScreen.tsx` / `success-screen.css`. Cineon `src/app/(public)/checkout-success/page.jsx` → nguyên tắc xác định đúng ID rồi đọc kết quả và transition hover của CTA; dùng lại `panelMotion` từ `MembershipDetail.jsx` cho tiêu đề vì trang checkout của Cineon không có animation vào popup. C6 chỉ đọc địa chỉ, hạng xe, cước và mã của booking đã xác nhận. Bản đồ ưu tiên projection của đúng quote/option, hoặc ghim từ snapshot. Cước mô phỏng và điều phối mô phỏng có nhãn riêng; thiếu dữ liệu tài xế hiện đúng trạng thái. Clipboard thành công sau khi ghi xong; nếu bị chặn thì focus và bôi chọn mã để sao chép thủ công.
- `npm --prefix frontend run check` đạt typecheck, lint, 139 Vitest và build. Unit test có mã dài, địa chỉ dài, thiếu tài xế và clipboard bị chặn. Chromium `desktop-flow.spec.ts` kiểm focus popup, thao tác Enter, clipboard bị chặn/cấp lại, mic vẫn cùng một socket và khóa kết thúc cuộc gọi khi POST.
- Từ `frontend/`, `npm exec -- playwright test -c playwright.live.config.ts boundary.spec.ts google-nonvoice.spec.ts --workers=2` đạt 27/27. `npm exec -- playwright test -c playwright.voice.config.ts desktop-flow.spec.ts --project=voice-desktop --workers=1 -g "voice controls stay"` đạt 1/1 với `GSM_RECORD_CALL_MOTION=1` để xuất ảnh/clip và 1/1 khi bỏ biến để chạy reduced motion.
- QA qua Vite live `5197`, FastAPI `58081`, PostgreSQL `55484` đã migrate/seed và worker dừng. `GSM_INTEGRATION_MODE=pilot-fixture`, `GSM_INTEGRATION_SCENARIO=booking,reconcile,motorbike-booking`, chạy `.venv/Scripts/python.exe -X utf8 -m scripts.gsm_integration.run`. Ca ô tô kiểm booking 201, replay cùng key, bấm sao chép liên tiếp vào clipboard Chromium, mở chi tiết, tải lại, đăng nhập lại theo cấu hình QA rồi mở lại đúng mã. Trình duyệt chỉ có một POST booking và PostgreSQL có một hàng. Ca mất phản hồi sau commit kiểm đối soát qua GET operation và một hàng. Giá `PROJECT_DEMO`, điều phối `SIMULATED`, Places/Routes fixture. Ảnh riêng `C6-postgresql-qa.png` và `booking-recovery-qa.png`.
- Bằng chứng fixture tại `frontend/test-results/c55b-c6-2026-11-25/` gồm ảnh C5/C5.5a sáng/tối đang thu âm, ảnh C5.5b/C6 sáng/tối tại 1440×900 và clip `c5-to-c6.webm`. Mic vật lý và dịch vụ thoại/provider live chưa được kiểm trong lượt này.

## Desktop C5 và C5.5a · 25/11/2026

Working tree từ `Quoosc@729074b`, tiếp nối diff C3/C4. Phần tài liệu seed đội xe vẫn tách riêng.

- C2. `BookingPanel.tsx` và `PlannerMap.tsx` đưa thông báo fallback cùng nút thử lại vào thanh khu vực đón. Hai ghim nằm giữa thanh này và thẻ hành trình khi đổi kích thước. `customer-rail.spec.ts` kiểm 1440×900 và 1200×760 cùng instance bản đồ, microphone và socket. Bỏ toast “Đã hiển thị tuyến” khi mới nhận projection.
- C3/C4. Chromium qua Vite live `5196`, FastAPI `58081`, PostgreSQL QA `55484` migrate/seed và VietMap GL JS với tiles thật Street/Dark. Places/Routes trả dữ liệu fixture qua backend thật. Kiểm trực quan hai ghim, attribution, polyline và viewport ở C3/C4. C4 giữ đúng giá và tuyến theo option, một POST quote ở cả ca `ECO/CAR5/CAR7/BIKE` và `ECO`. Giá `PROJECT_DEMO`, điều phối `SIMULATED`.
- C5. Figma `Gsm08ConsentScreen` và `ConsentSummaryRows` → `ConsentScreen.tsx` và `consent-screen.css`. Cineon `WarningModal.jsx` → nền mờ, thẻ xác nhận và cặp hành động, dùng CTA và màu GSM-08. `MembershipDetail.jsx` và `MembershipHighlight.jsx` → `panelMotion` và `pressMotion` đã port. Dialog đặt focus ở tiêu đề và giữ điều khiển cuộc gọi truy cập được. Phần nội dung theo receipt có vùng cuộn bằng bàn phím, CTA nằm ngoài vùng cuộn. Khách có thể đổi xe hoặc sửa hành trình theo quyền phiên.
- C5.5a. Figma `VehicleScanScreen` từ `beginVehicleScan("desktop")` → `VehicleScanScreen.tsx` và `vehicle-scan-screen.css`. Tâm radar theo vị trí đón, xe minh họa theo loại xe đã chọn. Nội dung phân biệt gửi yêu cầu, chờ điều phối, đối soát và chuẩn bị hiển thị kết quả đã nhận. Giữ `VEHICLE_SCAN_MIN_MS`, không trì hoãn báo lỗi mới. Vẫn dùng quyền, receipt, idempotency và đối soát của controller hiện có.
- Kiểm thử. `npm --prefix frontend run check` đạt typecheck, lint, 138 Vitest và build, còn cảnh báo kích thước chunk Vite. Từ `frontend/`, `npm exec -- playwright test -c playwright.voice.config.ts customer-rail.spec.ts desktop-flow.spec.ts --project=voice-desktop --workers=1` với `GSM_RECORD_CALL_MOTION=1` đạt 3/3. Chạy riêng luồng khách với reduced motion đạt 1/1.
- `GSM_INTEGRATION_MODE=pilot-fixture`, `GSM_VERIFY_MAP_CANVAS=1` và `.venv/Scripts/python.exe -X utf8 -m scripts.gsm_integration.run` đạt `route-preview,quote-four,quote-one,booking,motorbike-booking`; lượt kiểm lại đạt `quote-four,quote-one,reconcile,motorbike-booking`. Ô tô và xe máy tạo `201 CONFIRMED` với worker dừng, mỗi ca có một booking QA. Lượt ô tô kiểm receipt trước consent và replay cùng key. Ca `reconcile` làm mất phản hồi sau commit, giữ một booking khi UI đối soát; ca voice kiểm không kết thúc cuộc gọi trong lúc POST và vẫn thu/xử lý lượt nói trên cùng socket.
- HTTP harness `npm exec -- playwright test -c playwright.live.config.ts boundary.spec.ts google-nonvoice.spec.ts --workers=2` đạt 26/27. Ca desktop sáng bị race giữa hiệu ứng đổi theme và polling tự hoàn tất làm nút cập nhật biến mất. Sau khi sửa test để focus nút và kích hoạt bằng Enter, chạy lại `boundary.spec.ts --workers=1 -g "live customer flow"` đạt 4/4 trên hai theme và hai viewport. Bao gồm double-click, receipt lỗi rồi thử lại và xác nhận sau phản hồi điều phối.
- Bằng chứng 1440×900 tại `frontend/test-results/c5-c55a-2026-11-25/`. Bốn ảnh C5/C5.5a và video dùng HTTP/WebSocket fixture, mic giả và dữ liệu mẫu. Ảnh C3/C4 dùng tiles thật với geometry fixture. Phép kiểm viewport thu nhỏ mô phỏng phần diện tích còn lại khi phóng to, chưa đo bằng zoom trình duyệt vật lý.

## Desktop C2 marker, C3 hành trình và C4 chọn xe · 25/11/2026

- C2. Bản đồ minh họa đặt nhãn điểm đến ở 69% chiều cao nên đè lên thẻ chuyến khi có hai điểm. `PlannerMap.tsx` đo khoảng giữa thanh khu vực và thẻ chuyến, tính cả chiều cao nhãn và cập nhật khi resize. `customer-rail.spec.ts` đạt tại 1440×900 và 1200×760, giữ cùng map/mic/socket. Renderer VietMap live giữ đường `fitBounds` và watcher padding hiện hành. Chưa kiểm tiles thật trong lượt này.
- C3. Khung rail và bản đồ theo `Gsm08RoutePlannerScreen` trong Figma. `TextInput.jsx` của Cineon → `RoutePlanner.tsx` và `route-planner.css` với trạng thái lỗi, focus và nhãn cạnh ô. `MembershipHighlight.jsx` → `pressMotion` trên nút xem giá desktop. Gợi ý, đổi hai điểm, chọn engine và quay về thoại giữ luồng hiện hành. Harness `route-preview` qua FastAPI và PostgreSQL đạt ca hai engine, lỗi tuyến, timeout, retry và đổi điểm cùng phiên.
- C4. Bố cục `Gsm08FareScreen` → cột bản đồ và cột phương án giữ chiều cao màn hình. `MovieCard.jsx` → scale hình xe 1,05 khi hover hoặc focus ở desktop. `MovieCarousel.jsx` → giữ `carouselVariants` trên nội dung option của `FareScreen.tsx`. Danh sách cuộn riêng và giữ vùng CTA ngoài vùng cuộn. Địa chỉ dài được ngắt dòng. Hiệu ứng tôn trọng reduced motion.
- Baseline trước sửa C4 qua Chromium/Vite live, FastAPI và PostgreSQL QA cô lập đã migrate/seed. Với bản đồ VietMap HTTP fixture, backend trả `ECO/CAR5/CAR7/BIKE`, nhưng CTA ngoài viewport 1440×900. Ca chỉ còn `ECO` đạt. Sau sửa, hai ca `quote-four` và `quote-one` kiểm ID option, tên, giá, ETA, km và profile tuyến khớp backend, CTA trong viewport và đúng một POST quote. Fixture không gọi Google hoặc VietMap live. Dữ liệu đội xe ngoài QA giữ nguyên.
- `npm --prefix frontend run check` đạt 137 test và build. Playwright `google-nonvoice.spec.ts` đạt 9/9 và `customer-rail.spec.ts` đạt 1/1. Harness `scripts.gsm_integration.run` chạy `pilot-fixture` với Vite `5197`, FastAPI `58081` và PostgreSQL QA `55484`. Ca `booking` hồi quy hai hạng đạt, gồm receipt, booking 201 khi worker dừng, replay một dòng và rebook lấy giá mới. Ca này tạm tắt hai hạng trong DB QA để giữ đúng mục tiêu hồi quy.
- Ảnh sáng/tối C2, C3 và C4 ở 1440×900 cùng clip `c3-c4.webm` nằm trong `frontend/test-results/c3-c4-2026-11-25/`. C2 dùng HTTP/WebSocket fixture và PCM giả. C3/C4 dùng backend và DB QA thật với địa chỉ tổng hợp, giá `PROJECT_DEMO`, tiles VietMap chưa được kiểm.

## Review A1/A2 và UI/UX C1/C2 desktop · 25/11/2026

Working tree `Quoosc@67bb1e8`. Tiếp nối diff A1/A2. C1 mở phiên qua **Bắt đầu cuộc gọi**, rồi **Bật microphone** ở C2 mới yêu cầu mic. Giữ nút nhập tay theo quyền phiên, ngắt lời theo điều khiển hiện hành, transcript, điểm đón GPS và hai ghim từ snapshot. Trên C1/C2 desktop, phản hồi mic nằm ở rail trái để trạng thái thoại không dịch bản đồ. Các trang ngoài phạm vi vẫn dùng vị trí trạng thái hiện hành.

| Nguồn đối chiếu | Đích và điều chỉnh |
|---|---|
| Cineon `src/main.jsx` và `LoginFields.jsx` | Dùng `react-toastify@10.0.6`, stylesheet, `ToastContainer` và `toast.success` trong `LoginFeedbackProvider.tsx`. Host ở ngoài vùng remount do định danh. Toastify quản lý thời hạn và Bounce vào/ra. CSS lấy màu GSM và giới hạn chuyển động dưới cạnh header thực tế. Reduced motion dùng animation không dịch chuyển để Toastify vẫn dọn node khi thoát. |
| `UIFIGMA_GSM08/src/App.tsx` (`Gsm08VoiceScreen`) và `src/index.css` | `CallPage.tsx`, `VoicePanel.tsx`, `CallControls.tsx` và `voice-call-screen.css` dùng rail Bé Xanh, badge trạng thái, dock mic tròn, transcript và bản đồ bên phải. `BookingPanel` và `PlannerMap` tiếp tục hiển thị địa chỉ và tọa độ từ phiên. |
| Cineon `src/components/membership/MembershipHighlight.jsx` | Dùng lại `pressMotion` từ `shared/motion/movie-motion.ts` cho mic và nút nhập tay ở desktop C1/C2. |
| Cineon `src/components/membership/MembershipDetail.jsx` | Dùng lại `panelMotion` cho nhãn trạng thái đổi trong badge. Nút mic và bản đồ giữ node khi phiên cập nhật. Vòng mic dùng mức PCM từ transport hiện có. |

- `GSM_LOGIN_EVIDENCE=1` với `playwright.live.config.ts otp.spec.ts` đạt 4/4. Kiểm một vùng thông báo, header không bị che hoặc đổi kích thước, Bounce thoát và toast còn thấy sau redirect khách/tổng đài viên. Reduced motion giữ đủ 4 giây hiển thị. Clip `login-toast.webm` dài 11,56 giây. Clip `login-toast-operator.webm` ghi ca tổng đài viên với reduced motion.
- `GSM_RECORD_CALL_MOTION=1` với `playwright.voice.config.ts customer-rail.spec.ts --project=voice-desktop` đạt 1/1. Đi từ `/login` qua OTP Email vào `/customer/call`. Mô phỏng cấp/từ chối quyền, dùng PCM từ oscillator, kiểm tắt/bật lại theo bàn phím, ngắt lời, transcript và từng ghim. Sau một lần từ chối và một lần thử lại có đúng một REST call, một ticket và một WebSocket. Ghim xuất hiện trong cùng map, tạm dừng/tiếp tục giữ cùng nút mic.
- Playwright `google-nonvoice.spec.ts` đạt 9/9. Điểm đón GPS vẫn tự điền trên màn gọi, F5 và callback muộn tiếp tục theo các ca hồi quy hiện có.
- `npm --prefix frontend run check` đạt typecheck, lint, 135 test và build. `npm exec -- playwright test --config=playwright.voice.config.ts --workers=1 --reporter=list` đạt 11/11. `npm exec -- playwright test --config=playwright.desktop.config.ts frames.spec.ts --workers=1 --reporter=list` đạt 6/6, gồm OTP dev/preview và luồng desktop sáng/tối. Các lệnh Playwright chạy từ `frontend/`.
- Bốn ảnh 1440×900 `c1-light.png`, `c1-dark.png`, `c2-light.png`, `c2-dark.png` và các clip `customer-call.webm` (7,24 giây), `login-toast.webm`, `login-toast-operator.webm` nằm trong `frontend/test-results/c1-c2-ui-2026-11-25/`. Chromium dùng HTTP/WebSocket fixture, dữ liệu QA công cộng và nền bản đồ minh họa. Chưa nghiệm thu mic vật lý, voice host/STT/TTS, VietMap live tiles hoặc giao OTP thật trong lượt này.

## UI/UX đợt 1 · A1/A2 desktop · 25/11/2026

Thực hiện trên `Quoosc@67bb1e8`. `/login` mặc định Email, đọc khả dụng SMS qua `/ready` và dùng các operation OTP hiện hành. A1 có lỗi ngay dưới ô và giữ chỗ phản hồi khi chờ. A2 dùng một input cho sáu ô hiển thị, giữ số 0 đầu khi gõ hoặc dán và dùng thời gian gửi lại do server cấp. Khi đổi nơi nhận, focus về ô nhập. Desktop giữ vị trí thẻ và nút chính giữa hai bước.

| Nguồn đọc trực tiếp | Đích và điều chỉnh |
|---|---|
| `UIFIGMA_GSM08/src/App.tsx` (`Gsm08AuthScreen`) và `src/index.css` | `LoginPage.tsx`, `auth-screen.css` và `PhoneOtpForm.tsx` giữ cặp thẻ 1040 px, bố cục, Bé Xanh, nét bản đồ, màu cyan/teal/navy và giao diện sáng/tối. Form dùng Email/SMS và OTP theo API GSM-08. |
| Cineon `src/layouts/AuthLayout.jsx` | Giữ cấu trúc form và thẻ giới thiệu độc lập trong `LoginPage.tsx`. Layout desktop dùng kích thước và màu Figma GSM-08. |
| Cineon `src/components/shared/TextInput.jsx` | `PhoneOtpForm.tsx` và `auth-screen.css` dùng label và ô nhập native, viền `focus-within`, trạng thái lỗi và phản hồi sát ô. `aria-describedby` nối lỗi với trường. |
| Cineon `src/components/auth/login/LoginForm/LoginFields.jsx` | `PhoneOtpForm.tsx` áp dụng submit có kiểm tra, xóa lỗi khi sửa, trạng thái chờ trên nút và khóa thao tác lặp. GSM-08 giữ challenge OTP, cooldown, phiên và quyền trả từ server. |
| Cineon `src/main.jsx` | `LoginFeedbackProvider.tsx` và `login-feedback.css` port vị trí toast trên giữa. `AppProviders.tsx` đặt host phía ngoài vùng remount khi đổi danh tính. `LoginPage.tsx` báo thành công sau xác lập phiên và chuyển đúng route, ở cả workspace khách và tổng đài viên. |
| Cineon `src/components/home/HeroSlider.jsx` | Dùng lại `slideVariants` đã port trong `shared/motion/movie-motion.ts` cho tiêu đề A1/A2 và giữ stepper trong cùng khung. Reduced motion tắt chuyển động trang trí. |

Ảnh và clip Chromium dùng HTTP fixture với dữ liệu QA ẩn danh. Chưa nghiệm thu giao thư hoặc SMS thật. Bốn ảnh 1440×900 và clip 6,4 giây của luồng focus → gửi → A2 → xác minh → toast sau chuyển trang nằm trong `frontend/test-results/login-ui-2026-11-25/` (`a1-light.png`, `a1-dark.png`, `a2-light.png`, `a2-dark.png`, `login-otp.webm`).

- `npm --prefix frontend run check` đạt typecheck, lint, 135 test và build.
- Trong `frontend`, đặt `$env:GSM_LOGIN_EVIDENCE='1'` rồi chạy `npm exec -- playwright test --config=playwright.live.config.ts otp.spec.ts --workers=1 --reporter=list`. Đạt 4/4 ca HTTP fixture qua `/login`. Các ca kiểm dán và sửa mã bằng bàn phím, mã sai hoặc hết hạn, cooldown từ server, khóa gửi lặp, đúng vai trò sau `/auth/me` và toast duy nhất sau redirect.
- `npm exec -- playwright test --config=playwright.desktop.config.ts frames.spec.ts --grep 'OTP is the only product form' --workers=1 --reporter=list` đạt 4/4 trên Vite dev và build preview ở cả hai theme. Các ca kiểm clipboard, đổi số, focus về A1 và một form ở mỗi bước.

## GPS desktop · Tự điền điểm đón tại chỗ · 24/11/2026

- `useBookingController.ts`, `pickup-position.ts`, `BookingPanel.tsx`, `RoutePlanner.tsx` và `CallPage.tsx` dùng một lần định vị đang chạy, hiện ghim nháp khi nhận fix và tự lưu ứng viên `DEVICE_LOCATION` đầu tiên có nhãn hợp lệ và tọa độ khớp thiết bị. Khi backend chưa cho lưu hoặc Reverse thiếu nhãn phù hợp, UI giữ ghim nháp. Đổi điểm đón, đặt hộ, chuyển hỗ trợ hoặc rời màn bỏ kết quả GPS đến muộn. GPS giữ màn gọi hoặc planner đang mở và chỉ ghi điểm đón. Ô nhập địa chỉ tiếp tục có autocomplete.
- Khi trình duyệt báo `prompt`, FE thử xin quyền tự động một lần trong tab và để nút **Dùng vị trí hiện tại** cho trường hợp cần thao tác người dùng. Chọn nhập tay ghi nhớ quyết định bỏ qua trong tab. FE giữ mã tham chiếu của phiên mở bằng GPS để khôi phục sau F5. FastAPI kiểm quyền sở hữu phiên. Không lưu tọa độ hay địa chỉ GPS trong browser storage.
- `src/main.py` thêm `capabilities.pickup_location_can_start_call` vào `/ready`. Phiên mới chỉ mở qua GPS khi policy `NONVOICE_PILOT` cho phép và đã có fix hợp lệ. Phiên hiện có dùng quyền nhập từ snapshot. Call, Reverse và lưu ứng viên giữ revision và idempotency của các operation hiện hành.
- Lượt VietMap thật dùng FastAPI và PostgreSQL QA `55484`, Chromium desktop với tọa độ công cộng và quyền giả lập. `python -m scripts.gsm_integration.gps_benchmark --provider vietmap --profile prompt --samples 1` đạt. Một lần lấy fix, một Reverse, một lần lưu điểm đón. Bấm lại và F5 phát sinh 0 Reverse, giữ màn gọi. Từ khi bắt đầu yêu cầu quyền đến khi thấy điểm đón đã lưu là 1.374 ms, riêng VietMap Reverse là 601 ms (n=1). SDK tile và GPS thiết bị thật chưa được kiểm trong lượt này.
- Đã khởi động lại FastAPI local `58085` trên cùng database đang dùng ở PostgreSQL `55484`. `/ready` trả HTTP 200 với VIETMAP và `pickup_location_can_start_call=true`. Origin Vite `127.0.0.1:5173` qua kiểm CORS, Vite đang phục vụ source mới. Quốc có thể đăng nhập khách và thử lại tại [màn Gọi trợ lý local](http://127.0.0.1:5173/customer/call).
- Kiểm trên working tree `Quoosc@5ed13c2`. `npm --prefix frontend run check` đạt 135 test. Trong `frontend`, `npm exec -- playwright test --config=playwright.live.config.ts google-nonvoice.spec.ts --workers=1 --reporter=list` đạt 9/9. Bộ này dùng HTTP fixture và kiểm quyền GPS, fallback cần thao tác, bỏ qua qua reload, giữ stage, sửa tay khi Reverse đang chờ, F5/phiên cũ theo các ca fixture và smoke thật ở trên, autocomplete, timeout, đặt hộ và đổi xe không tạo quote mới. `python -m pytest -q tests/test_api/test_gsm_maps_postgres.py -k 'location or late_provider or gps or core_ready'` đạt 14/14 trên PostgreSQL QA. Ảnh Chromium với tọa độ công cộng nằm trong `frontend/test-results/gps-desktop-2026-11-24/`, dùng nền minh họa vì bộ fixture tắt VietMap tiles.

## GPS desktop · Lời mời và đo theo từng đoạn · 24/11/2026

- Khi quyền vị trí còn `prompt`, màn khách desktop hiện “Dùng vị trí hiện tại làm điểm đón?” với hai lựa chọn. “Dùng vị trí của tôi” gọi geolocation từ chính thao tác bấm. “Nhập tay” đi qua luồng nhập địa chỉ hiện có. Thiết bị đã cấp quyền chuẩn bị fix sớm. Khi bị chặn quyền, màn hình hướng dẫn cấp lại trong cài đặt trang. Việc chưa trả lời hoặc từ chối yêu cầu GPS không tự tạo phiên đặt xe.
- `pickup-position.ts` bắt đầu ngân sách lấy fix khi quyền được cấp nếu trình duyệt cung cấp trạng thái quyền. FE hiện riêng chờ cấp quyền, chờ fix, mở phiên và tra địa chỉ. `useBookingController.ts` tái dùng gợi ý còn hạn khi fix, phiên và revision vẫn khớp. Bấm lại trong tình huống này dùng dữ liệu đã hiện và không gọi Reverse thêm. Chọn địa chỉ vẫn do khách xác nhận. Không mở sớm phiên để chạy song song với bước xin quyền; quyền, revision, tính hợp lệ của fix và idempotency tiếp tục được kiểm.
- `670827b` và `652da9a` đều làm một lệnh Mapbox Reverse cho yêu cầu GPS mới. Cả hai kiểm replay cùng key trước provider và dùng HTTP client mới cho mỗi lệnh. VietMap hiện cũng dùng một lệnh Reverse v4, không thêm Place. Không có số đo Mapbox cùng điều kiện nên chưa thể kết luận nhà cung cấp nào nhanh hơn. Số đo trực tiếp Quốc đã thực hiện với VietMap là trung vị 429 ms, khoảng 401–626 ms, n=3 tại adapter.
- Browser regression `google-nonvoice.spec.ts` kiểm prompt/granted/denied, chọn nhập tay không gọi GPS, cache, đặt hộ, callback muộn, hai lần timeout và bấm liên tiếp. `npm --prefix frontend run check` đạt 135 test và build. Playwright đạt 5/5.
- [Mở màn khách local](http://127.0.0.1:5173/customer/call), đăng nhập và chọn một trong hai hành động trên thẻ điểm đón. Đã xác nhận Vite `5173` phục vụ component có lời mời mới. API local `58085` trả ready và provider VIETMAP, hiện vẫn là tiến trình cũ chưa có trường `pickup_location`. Hồ sơ QA khởi chạy API mới và kiểm policy từ `/ready`. GPS thiết bị thật vẫn cần thử tại máy của Quốc.

### Đo trước và sau trên cùng stack

Chromium desktop 1440×900, FastAPI mới, PostgreSQL QA `55484`, cùng mạng, cùng điểm công cộng, mỗi biến thể n=2. Trình duyệt giả lập quyết định quyền sau khoảng 90 ms và thiết bị trả fix sau khoảng 35 ms. Lượt VietMap chạy qua API thật bằng reverse adapter hiện hành, Vite `63007` và FastAPI `63008`. `/ready` trả `pickup_location` 120 giây, 200 m, sai lệch tương lai 30 giây. Lượt fixture thay đoạn provider bằng độ trễ 80 ms. Quan sát thời điểm gợi ý vào DOM và đo phần render từ khi nhận response header. Thời gian khôi phục đo khi điều hướng từ lịch sử về màn khách trong cùng SPA.

| Giai đoạn VietMap thật | Trước, ms | Sau, ms |
|---|---:|---:|
| Màn GPS sẵn sàng → thấy gợi ý đầu | 945 (916–974) | 924 (856–991) |
| Bấm → thấy gợi ý đầu | 917 (884–949) | 889 (822–956) |
| Chờ quyết định cấp quyền | 95 (93–98) | 96 (94–98) |
| Cấp quyền → có fix | 39 (39–40) | 42 (36–48) |
| POST tạo phiên | 72 (62–82) | 83 (78–88) |
| Có fix → gửi `/location-candidates`, gồm tạo phiên | 91 (83–98) | 104 (96–112) |
| HTTP `/location-candidates` | 676 (634–718) | 630 (584–675) |
| VietMap Reverse, nằm trong thời gian HTTP trên | 565 (541–589) | 519 (492–547) |
| Nhận response header → gợi ý vào DOM | 15 (14–17) | 17 (12–23) |
| GET khôi phục phiên khi quay lại màn | 116 (94–138) | 111 (98–125) |
| Bấm lại khi gợi ý và fix vẫn hợp lệ | 666 (665–667), 2 lệnh Reverse cho 2 mẫu | Gợi ý có sẵn, 0 lệnh Reverse cho 2 mẫu |

Giá trị là trung vị và khoảng quan sát. Hai lượt đầu ở mỗi biến thể gọi thiết bị/reverse 1/1. Bấm lại trên cùng revision gọi 0/1 trước sửa và 0/0 sau sửa. Tổng cộng dùng sáu request VietMap thật. Số mẫu nhỏ và khoảng thời gian lượt đầu chồng lấn. Cải thiện xác nhận được là bỏ lượt Reverse khi gợi ý đang có vẫn hợp lệ.

Đo với provider fixture, n=2 mỗi biến thể. Lần đầu ở profile `prompt` là 400 (396–404) → 497 (486–508) ms. Lần đầu ở profile `prepared`, tọa độ đã có trước khi bấm, là 290 (258–322) → 336 (323–350) ms. Bấm lại là 231 (157–304) → 0 ms ở `prompt` và 189 (179–198) → 0 ms ở `prepared`. Các số fixture phục vụ đối chiếu luồng. Độ trễ GPS vật lý và đối chiếu tốc độ Mapbox vẫn chưa được đo.

Tái hiện với `scripts/gsm_integration/gps_benchmark.py` và `frontend/tests/live/measure-pickup.cjs` theo [README tích hợp](../../scripts/gsm_integration/README.md). Bản FE trước sửa của lượt đo nằm tại `%TEMP%/gsm08-gps-followup-before-1124`. Báo cáo chỉ ghi thời gian và số lần gọi.

## GPS điểm đón desktop · 24/11/2026

- `pickup-position.ts` và `useBookingController.ts` dùng ngay fix còn hạn, đo vị trí thường trước nếu cần, và chỉ thử một lần với độ chính xác cao sau timeout hoặc khi fix cũ/thiếu chính xác. Hai profile dùng chung ngân sách chờ tối đa 12 giây ở FE. Chuẩn lấy từ `/ready.capabilities.pickup_location` nếu có, với mặc định 120 giây/200 m và sai lệch đồng hồ tương lai 30 giây. Backend tiếp tục kiểm quyền, hạn, sai số và vùng trước reverse.
- Sau login chỉ chuẩn bị vị trí tự động nếu đã được cấp quyền. Bấm nút khi đang lấy tọa độ chỉ gắn ý định dùng chung lần đang chạy. `BookingPanel.tsx` và `RoutePlanner.tsx` hiển thị riêng chờ tọa độ và chờ địa chỉ; khách vẫn có thể gõ điểm đón. Sửa điểm đón, rời màn, đổi phiên, đặt hộ và handoff bỏ kết quả đến muộn. Reverse giữ revision và khóa đối soát hiện hành.
- `git log -S` truy cấu hình cũ `enableHighAccuracy: true, timeout: 10000, maximumAge: 0` tới `8417c94` và cấu hình này đã có ở `HEAD`. Code 3 có thể xảy ra hoàn toàn ở bước lấy tọa độ, trước khi gửi `/location-candidates`.
- Playwright `google-nonvoice.spec.ts` chạy Chromium với vị trí và HTTP fixture. Lượt thông thường gọi thiết bị/reverse 1/1, timeout rồi thành công 2/1, dùng lại cache 0/1, click liên tiếp khi đang lấy fix sau login 1/1. Denied/unavailable 1/0, timeout cả hai và fix cũ/sai số cao 2/0. Nhập tay hoặc rời màn khi chờ bỏ callback muộn. Bộ test cũng kiểm ngoài vùng, lỗi reverse và đặt hộ.
- `npm --prefix frontend run check` đạt typecheck, lint, 133 test và build. `google-nonvoice.spec.ts` đạt 2/2. PostgreSQL QA cổng `55484` chạy `test_gsm_maps_postgres.py -k 'location or late_provider or gps or core_ready'` đạt 14 ca, gồm metadata GPS mới ở `src/main.py`. Ruff và `git diff --check` đạt.
- Một lượt đo fixture theo thứ tự bấm đến fix và fix đến khi thấy gợi ý. Fix thường 16 ms / 51 ms, cache có sẵn 0 ms / 51 ms, timeout mô phỏng rồi đổi profile 415 ms / 41 ms (fixture cố ý chờ hai lần 200 ms). Các số này đo trên Chromium với HTTP fixture, chưa đo GPS vật lý hoặc thời gian reverse VietMap thật.
- Mở [màn khách local](http://127.0.0.1:5173/customer/call). Vite trả 200 và API local `58085` báo VietMap sẵn sàng. Tiến trình API đang chạy chưa trả metadata chính sách mới; frontend dùng ngưỡng mặc định trong lúc chờ lần khởi động API tiếp theo. Khi kiểm máy thật, dùng tài khoản khách và chỉ ghi thời gian, số lần gọi cùng kết quả đã che dữ liệu vị trí.

## Hậu review Gate 3 · F5 giữ phiên web · 24/11/2026

- `auth.gateway.ts` lấy Bearer ngắn hạn từ cookie HttpOnly khi trang tải lại, sau đó kiểm `/auth/me`. `http.ts` giữ Bearer trong memory. `AuthProvider` loại phản hồi 401 của phiên trước trong lúc đăng nhập mới. Form chờ khôi phục phiên xong trước khi cho nhập để việc dựng lại workspace không xóa nội dung đang gõ. Logout chỉ xác nhận sau khi backend thu hồi phiên. Role từ DB áp dụng ở route guard sau reload.
- `VITE_GSM_WEB_SESSION=1` là profile live. Fixture HTTP cũ tiếp tục chạy profile Bearer riêng. Chromium thật với FastAPI `58189`, Vite `5189`, PostgreSQL `55484` và Redis `56379` kiểm HTTP loopback lẫn HTTPS cục bộ. Cả CUSTOMER và OPERATOR giữ phiên sau reload. Đã kiểm logout, hết hạn, khóa/mở lại, đổi quyền và SMS đóng. OTP email dùng SMTP fixture. `otp.spec.ts` đạt 3/3.
- A1/A2 giữ bố cục hiện tại. Copy lỗi phân biệt sai mã với browser chặn cookie hoặc origin sai. HTML Cineon thuộc đợt UI sau. [Runbook](otp-auth/RUNBOOK.md) · [Bàn giao BE và trạng thái SMTP](BE_HANDOFF.md).
- `npm --prefix frontend run check` đạt typecheck, lint, 130 test và build. Vite vẫn cảnh báo kích thước chunk.

## Gate 3 · Đăng nhập desktop bằng email hoặc SMS · 24/11/2026

- `/login` dùng A1/A2 hiện có, chọn email mặc định, và hiển thị “SMS chưa mở” khi `/ready` báo vô hiệu. `PhoneOtpForm.tsx` dùng chung bước nhập mã, cho dán và giữ số 0 đầu. Sau refresh, form chỉ lưu ID, kênh, hạn và mốc gửi lại. Gửi qua Firebase thật vẫn cần reCAPTCHA. `/auth/me` quyết định vào đặt xe hoặc workspace nhân viên.
- Gateway và AuthProvider nối hai kênh với REST 1.8.0. Login desktop giữ light/dark và reduced motion. Live HTTP harness cố định origin fixture để tránh dùng cấu hình local. `npm --prefix frontend run check` đạt typecheck, lint, 128 test và build. Vite còn cảnh báo kích thước bundle.
- `npx playwright test --config=playwright.live.config.ts otp.spec.ts boundary.spec.ts --workers=2` đạt 17/21, gồm cả 3 ca OTP và ca khôi phục booking sau đăng nhập. Bốn ca còn lại dừng ở giới hạn bộ đo gradient `.scan-sidebar p` đã ghi ở mục VietMap. Báo cáo cục bộ `frontend/playwright-report/live/index.html`. Smoke riêng Chromium desktop qua FastAPI, PostgreSQL và Redis đạt CUSTOMER và OPERATOR dùng SMTP fixture. [Runbook OTP](otp-auth/RUNBOOK.md) · [Bàn giao backend](BE_HANDOFF.md).

## Desktop VietMap cho cả hai nhóm xe · Quoosc · 24/11/2026

- `PlannerMap` và `RoutePlanner` nhận `vehicle_category` từ bản xem trước để chọn nét xanh của ô tô và nét tím của xe máy. `RouteMap` dùng loại xe của option. C3 ràng buộc response với phiên, revision, hai candidate ID và loại xe. C4 đọc hai projection tách biệt theo option, đổi tab giữ quote. `BookingPanel` truyền theme vào bản đồ nền của `ConsentScreen` và `VehicleScanScreen`.
- Smoke live desktop 1440×900 kiểm địa chỉ, reverse bằng browser override, nền Street/Dark, ghim, attribution và tuyến của cả hai nhóm. C4 chuyển qua lại hai loại xe và “Chỉ xem giá”, giữ một quote và 0 booking. `vietmap-gl.ts` cập nhật màu tuyến theo loại xe ngay và giữ hiệu ứng fade hiện có của C3. Ảnh C4 hai xe ở `%TEMP%/gsm08-integration-uxf0zcjx/`.
- `npm --prefix frontend run check` đạt typecheck, lint, 128 test và build. Vite cảnh báo kích thước chunk của bundle ứng dụng và SDK bản đồ.
- Bốn lỗi contrast trước đây là hai theme khởi tạo × hai nhóm viewport trong `frontend/tests/live/boundary.spec.ts`. Hai ca desktop tái hiện khi chạy trên Quoosc, ca liên quan `google-nonvoice.spec.ts` đạt. Ca contrast luôn đo Sáng trước và dừng ở `.scan-sidebar p` của C5.5a. Hàm `textContrast` từ chối `backgroundImage` có gradient trước khi tính tỉ lệ. Từ ba CSS stop, chữ trắng có tỉ lệ thấp nhất khoảng 5,47:1, một ước lượng tĩnh. Phần đo gradient chưa được nghiệm thu bằng bộ test đó.

[Hướng dẫn chạy trên desktop](vietmap/RUNBOOK.md) · [Bàn giao backend](BE_HANDOFF.md).

## Lịch sử chuyển nguồn bản đồ VietMap · 24/11/2026

- `PlannerMap`, `RouteMap` và `vietmap-gl.ts` dùng VietMap GL JS. Nền Street/Dark đến từ VietMap theo theme của khách và tổng đài viên. Renderer và CSS tải khi cần. Web Worker đi cùng SDK. Hai ghim, attribution và tuyến backend theo xe tiếp tục dùng cùng bố cục. Mất key hoặc tải lỗi vẫn giữ trạng thái rõ ràng và cho đi tiếp bằng địa chỉ.
- MapLibre nhận được style với key local nhưng báo lỗi khi giải mã tile vector VietMap. SDK chính thức v6.0.1 đã render được đường phố, nhãn và ghim. UI chờ có dữ liệu nền được vẽ trước khi báo bản đồ sẵn sàng.
- `RoutePlanner`, gateway và controller gửi token của gợi ý đã chọn để resolve tọa độ, đối chiếu `place_ref` và ghi candidate ID vào đúng slot. Khi gõ tiếp, kết quả cũ bị bỏ. Nút Tìm và Enter khi chưa chọn mục vẫn cho tìm trực tiếp.
- `npm --prefix frontend run check` đạt 128 test, typecheck, lint và build khi chạy riêng. Một lượt chạy cùng browser gặp lỗi timing focus trong test OTP, lượt chạy riêng đạt. Bundle renderer riêng phát cảnh báo ngưỡng kích thước Vite. Playwright `google-nonvoice.spec.ts` đạt với HTTP fixture, gồm GPS, đặt hộ và đổi xe dùng lại quote.
- Smoke trên Vite live cổng 5187 dùng VietMap thật và Valhalla local. Desktop 1440×900 hiện Street/Dark, attribution, hai ghim và đúng tuyến theo xe. C4 đổi tab giữ một quote. Ở rộng 390 px, khung C4 căn lại và giữ hai ghim trong canvas. Ảnh và log ở `%TEMP%/gsm08-integration-xzkwncm5/`. Việc xác nhận nhãn Hoàng Sa/Trường Sa theo zoom thuộc lượt QA vùng.
- Playwright live diện rộng đạt 18/22. Bốn biến thể `boundary.spec.ts` dừng ở bộ đo contrast gặp gradient trên màn xử lý booking. Đã tái hiện cùng điểm dừng ở ca light mobile trên `5ed13c2`. Audit frontend tĩnh cho cùng 12 finding như baseline.

[Hướng dẫn chạy với tile thật](vietmap/RUNBOOK.md) · [Bàn giao backend](BE_HANDOFF.md).

## Login của bản Docker build · 26/11/2026

`frontend/Dockerfile` build React với canonical reference JSON và chỉ key tile VietMap public. Nginx phục vụ SPA, `/ready`, REST và WebSocket cùng origin tại `http://localhost:8080/login`. `LoginPage` đọc capability OTP của backend trong build, không chỉ Vite DEV, để chỉ đúng cách lấy mã emulator. Giữ layout, theme, focus và gateway thật; `/dev/login` vẫn bị loại khỏi bản build. Thiết kế có ghi chú trong `frontend/DESIGN.md`.

Hai regression test login đạt. Typecheck/lint/129 test/build đạt với `NODE_OPTIONS=--no-experimental-webstorage npm --prefix frontend run check` trên Node 26; lần chạy không có flag gặp lỗi localStorage trong test theme hiện có. Image build Node 22 đạt. Vite còn cảnh báo bundle lớn như trước. Chromium dùng build Docker thật kiểm trợ giúp OTP, A1/A2, đăng nhập vào màn khách, label/form hiện hành và layout 1440×900/390×844 không tràn ngang. Ảnh test tổng hợp ở `/tmp/gsm08-docker-login-*.png`.

Audit premium strict trả lại 13 finding đã có trong baseline (select/form/textarea/Button), ngoài thay đổi capability login; artifact baseline được giữ nguyên, kết quả local ở `/tmp/gsm08-ui-audit.json`. Không mở rộng nhiệm vụ thành sửa thiết kế các màn khác. [Chạy và lấy OTP](LOCAL_DOCKER.md) · [Kết quả Docker/giới hạn provider](BE_HANDOFF.md#toàn-bộ-mvp-local-trong-docker--26112026).

## Transcript local và đệm phát TTS

Khi người dùng vẫn nghe rè, mẫu A/B tổng hợp cùng một lời chào cho WAV Google 24 kHz và PCM demo 16 kHz cùng dài 2,800 giây, RMS −17,08 dBFS và 0 mẫu clipping. So sánh này kiểm chuyển đổi ở backend. Cần nghe hai WAV ngoài cuộc gọi rồi đối chiếu khi bật mic và khi qua OBS để xác định phần đường ra thiết bị. Mẫu nằm riêng trong `.venv/voice-replay/diagnostic`.

Happy path với bản thu của người dùng ghi 0 khoảng hở hoặc frame lên lịch muộn trong Chromium headless. Có 13 sample PCM chạm biên ở lời đọc lại tuyến và 1 sample ở lời báo đã đặt. Phép đo kết thúc ở trình duyệt, chưa tái hiện thiết bị đầu ra của người dùng.

`VITE_VOICE_LIVE_CAPTIONS=1` mở sẵn phần hội thoại ở bố cục thu gọn của demo. Transport hiển thị caption đúng audio epoch trong state của phiên và bảng hội thoại bỏ placeholder `[redacted]`. Profile 5184/8013 đã hiển thị một lượt khách và hai lượt trợ lý qua Chromium với mic ảo. [Demo](http://127.0.0.1:5184/login).

Trước chỉnh, một lời chào có 10 khoảng hở lịch phát, lớn nhất 600 ms. Đệm bắt đầu và nạp lại của TTS tăng lên 650 ms. Sau chỉnh, hai mẫu không có khoảng hở lịch phát hoặc sample clipping, kể cả khi cố tình chặn luồng chính Chromium 550 ms ở mẫu đầu. Google TTS xuất 24 kHz, wire PCM mono 16 kHz, AudioContext mặc định và OBS đều đo được 48 kHz. Các phép đo dừng ở lịch phát của trình duyệt. Còn kiểm nghe qua loa và OBS monitor nếu vẫn có tiếng rè.

## Trạng thái xác nhận bằng giọng nói

Mic có thể thu khi trợ lý còn đọc. Trong lúc đó UI hiển thị “Chờ trợ lý đọc xong để xác nhận”. Sau khi phát hết và server ghi nhận biên nhận đúng phiên bản, UI mới hiện “Mời bác trả lời xác nhận” khi mic thực sự gửi PCM. Ở màn hình chốt chuyến, bảng trạng thái này nằm ngay cạnh nút đặt xe. Khi STT chưa nghe rõ và biên nhận còn hiệu lực, khách có thể nói lại với mic đang bật. Lỗi xử lý làm mất biên nhận sẽ xóa lời mời xác nhận.

## Khôi phục đoạn nói tiếp trong khi chờ STT

`WebSocketVoiceTransport.ts` chỉ nhận lời mời nối tiếp khi UUID của lượt trùng với mic đang thu liên tục. Lỗi STT sau đó mở lượt mới với `continuation_of`. Tắt mic hoặc ẩn tab kết thúc lượt hiện tại. Ca Chrome trong `frontend/tests/voice/wire.spec.ts` kiểm việc gửi UUID ở lượt thu liên tục và bỏ UUID khi khách tắt rồi bật lại mic.

Để phân lập tiếng bụp trong video, thu cùng một câu qua mic mặc định, dùng tai nghe và tách Mic/Aux với desktop thành hai track OBS. So sánh thời điểm hụt mẫu trên track mic với PCM 16 kHz trước VAD của một phiên kiểm thử được phép. Bản video hiện có trộn hai nguồn vào một track stereo.

## Tự chốt lượt khi khách dứt lời

Khi mic bật, trình duyệt gửi âm thanh liên tục. VAD trên server tự chốt lượt sau khoảng lặng. Khách chỉ cần trả lời bằng giọng nói ở bước xác nhận địa điểm và xác nhận đặt chuyến. **Tắt mic** dừng thu. Khi nối lại WebSocket hoặc trở về tab, transport chỉ khôi phục nếu khách đã để mic bật.

## Trạng thái mic và xử lý trên màn gọi

Thanh cố định của 5178 hiển thị độc lập việc gửi PCM và quá trình nhận dạng, xử lý, chuẩn bị hoặc phát lời đáp. `server.input.started` báo đã nghe tiếng nói. Transcript cuối của lượt hiện hành báo đã nhận câu và đang xử lý. Tab ẩn tạm dừng thu, tab mở lại thử khôi phục theo lựa chọn mic của khách. Khi mic không có khung đầu hoặc bị gián đoạn, giao diện hiện trạng thái và nút bật lại. Màn chọn xe và xác nhận vẫn thấy thanh này khi bảng cuộc gọi thu gọn. Ca Chrome fixture đi qua gián đoạn, xác nhận tuyến, chờ giá và chọn xe đến C5. [Màn gọi 5178](http://127.0.0.1:5178/customer/call).

## Khôi phục mic sau gián đoạn khi xác nhận tuyến

`WebSocketVoiceTransport.ts` giữ lựa chọn bật mic khi host báo `INPUT_TIMEOUT`, tạo lượt thu mới và báo khách nói lại. Ca Chrome `route-timeout` tái hiện khoảng ngừng gửi khung PCM sau ACK, sau đó dùng STT fixture “Đúng rồi” và đi tới chọn xe. Bản local 5179/8008 dùng bản sửa. Phiên đang mở trên 5178 được giữ riêng. [Màn gọi 5179](http://127.0.0.1:5179/customer/call).

## Micro và nút xác nhận trên C5

C5 hiển thị trạng thái thu âm từ phiên thoại ngay trong màn xác nhận. Khi đã có biên nhận SCREEN hợp lệ, việc đọc lại trạng thái cuộc gọi chạy riêng để nút xác nhận vẫn bấm được. Lượt đọc cũ được bỏ khi khách bắt đầu đặt chuyến hoặc đổi phương án. Bấm đặt chuyến vẫn dùng mã xác nhận và revision hiện tại, để backend kiểm tra lại trước khi tạo chuyến.

13 ca component đạt, gồm trạng thái mic trong lúc trợ lý phát, khóa nút trước khi có biên nhận và bấm nút khi yêu cầu đọc còn đang chờ. Typecheck và lint các file runtime đã sửa đạt.

## Thông tin xe trên màn xác nhận

C5 tìm phương án theo `confirmation.selected_option_id` trong đúng báo giá và lấy người đi từ xác nhận của server. Nếu báo giá tải chậm, C5 hiển thị loại xe và cự ly sẵn có từ xác nhận. ETA xuất hiện khi phương án tương ứng đã tải. Nội dung đồng ý dùng nguyên văn `summary_text`, cùng hash khi ghi nhận SCREEN. 14 ca frontend, typecheck và lint đạt. Hai ca kiểm lại xác nhận đến từ thoại và khi khôi phục phiên. Chrome fixture xác minh luồng chọn xe bằng nút và một kết nối thoại xuyên qua C5. Bản chạy riêng cho kiểm thử ở cổng 5177.

## Tích hợp transport thoại với PR #29 · 22/11/2026

`feature/voice-agent-flow` lấy giao diện và điều hướng từ `origin/main@2c45864`. C1/C2 có tùy chọn `VITE_VOICE_TURN_TAKING=1` để tự kết lượt và giữ mic khi agent phát. Hai trạng thái mic và phát âm thanh vẫn cập nhật trên điều khiển cuộc gọi hiện có. Ở chế độ mic liên tục hiện tại, VAD chốt lượt. Tắt mic dừng thu và bỏ phần đang nói. Khi nhập tay hoặc ẩn tab, phần audio đang chờ bị bỏ. Playback ACK chỉ đến sau khi audio đã phát hết trên thiết bị và bị hủy nếu phản hồi mất hiệu lực.

Playwright đạt 8 ca desktop, 74 ca demo fixture và 8 ca voice với thiết bị âm thanh giả và WebSocket fixture. Ca voice kiểm chỉ báo đang phát, hai thứ tự hủy audio/đổi epoch, giữ lượt mic, nhịp nhận chunk và ACK sau khi đồng hồ đầu ra đến mốc đã lên lịch. [Cấu hình browser voice](../../frontend/playwright.voice.config.ts) · [Test wire](../../frontend/tests/voice/wire.spec.ts).

## Đặt chuyến mới và về trang gọi · 22/11/2026

C5.5b và C6 có nút **Đặt chuyến mới**. Nút và logo khách dùng luồng END_CALL hiện tại để đóng phiên trước khi trở về C1, đặt focus tại nút bắt đầu cuộc gọi. Chuyến xác nhận vẫn tra cứu được trong Chuyến của tôi. Logo xử lý cả khi URL đang là `/customer/call` và từ lịch sử. Nếu booking đang đối soát, modal giữ nguyên yêu cầu và khóa cũ.

`npm run check` đạt 122 unit/component test và build. Hai ca desktop sáng/tối kiểm nút nằm trong khung, C1, focus và lịch sử. Ba ca workspace kiểm đối soát, hết xe và resume báo giá, ca đối soát chạy lại với thao tác logo. Chromium trên 5173 → 58085 tạo hai cuộc gọi khác nhau qua HTTP 201 và kết thúc mỗi phiên qua logo với HTTP 200. Nút Đặt chuyến mới sau booking được kiểm trong luồng demo Chromium.

## Kiểm lại chiều cao, quyền vị trí và Bé Xanh · 22/11/2026

Đã bỏ khoản trừ 58 px của thanh mic cũ ở các bước sau nhập tay. C3 có icon Bé Xanh quay lại thoại, C4 đến kết quả dùng Bé Xanh mở điều khiển cùng phiên. Nội dung dài của màn xác nhận vẫn cuộn được. Toast sau OTP và sau booking đã xác nhận dùng chuyển động PromoHighlight của Movie Booking.

Chromium trên 5173 đã gửi và xác minh OTP qua emulator, thấy toast đăng nhập và ghi nhận lời gọi geolocation ngay khi vào trang khách. Ca này mô phỏng phản hồi từ chối của trình duyệt. Playwright ở 1440×900 kiểm cạnh dưới của màn chọn xe, hiển thị linh thú, toast thành công và một kết nối thoại xuyên suốt đến mã chuyến. Ba ca voice đạt với fixture và mic giả. Môi trường thật còn phụ thuộc quyền GPS và thiết bị của khách.

## Duyệt lại đăng nhập và chọn xe · 22/11/2026

- Vite 5173 dùng cấu hình local trỏ FastAPI 58085. Chromium đăng nhập từ A1 qua A2 bằng Firebase Auth Emulator 9099 và tới trang gọi. Hai panel A1 dùng chuyển động từ Movie Booking. Khi gặp giới hạn gửi mã, A1 dùng thời gian đợi từ API. [Ảnh A1](evidence/ride-review-2026-11-22/login.png).
- C3, tuyến Đường Hải Đăng → cổng Đại học VinUni. Mapbox driving trả 955 m, 172 giây. Valhalla motor_scooter trả 951 m, 168 giây. Mỗi phản hồi có 64 cặp tọa độ. Chuyển phương tiện đổi nét tuyến và hiện toast khi nhận dữ liệu.
- C4, lần kiểm trên đội xe mô phỏng trả một phương án xe máy 10.000 đ và ô tô hết xe phù hợp. Ở 1440×900, bản đồ có hai ghim và tuyến xe máy tại x=26, y=162, rộng khoảng 553 px, cao 344 px. Bản đồ, thẻ giá, lý do thiếu ô tô và nút tiếp tục cùng nằm trong khung nhìn. Nút nổi “Cuộc gọi” mở lại điều khiển thoại. [Ảnh C4](evidence/ride-review-2026-11-22/fare.png).
- Kiểm tra frontend bằng `npm run check` gồm lint, 122 test và build. Ba ca Playwright voice đạt với thiết bị giả lập. Vite còn cảnh báo kích thước chunk. Đã kiểm đến bước báo giá bằng API thật. Ca thoại và xác nhận booking dùng harness riêng. SMS đến SIM và audio dịch vụ thật cần nghiệm thu riêng.

## OTP và chuyển động Movie Booking trên Quoosc · 22/11/2026

Bản duyệt chạy từ `E:/BUILD-PHASE/P-081`, nhánh `Quoosc`. [Mở /login trên 5173](http://127.0.0.1:5173/login). Vite gọi API 8001 và `GET /ready` trả 200, mode `EMULATOR`, project `demo-gsm08`. Mã kiểm thử lấy tại Firebase Auth Emulator cổng 9099. Hướng dẫn đọc mã cho đúng số test nằm trong [tích hợp backend](backend-catalog/INTEGRATION.md#đăng-nhập-otp).

### OTP qua Network trên 5173 → 8001

| Thời điểm | Request | Kết quả |
|---|---|---|
| Trước sửa, số kiểm thử mới | `POST http://127.0.0.1:8001/api/v1/auth/otp/request`, rồi `POST /api/v1/auth/otp/verify` trên cùng host | 200, 200, vào `/customer/call`. Vite và CORS hoạt động, Firebase web config trống phù hợp với emulator. |
| Trước sửa, gọi lại ngay từ trang mới với cùng số | `POST /api/v1/auth/otp/request` | 429 `OTP_RATE_LIMITED` ở A1. Form cũ chỉ hiện lời nhắc chờ chung, giao diện có thể khiến người thử đợi SMS. |
| Sau sửa, gửi và xác minh nhanh | Hai operation trên cùng cặp cổng | Gửi 200 và xác minh mã từ clipboard 200, redirect CUSTOMER vào `/customer/call`. Năm submit liên tiếp cho mỗi thao tác tạo đúng một request. |
| Sau sửa, mã sai và đổi số | `POST /api/v1/auth/otp/verify`, rồi `POST /api/v1/auth/otp/request` sau đổi số | 401 `UNAUTHORIZED` gắn lỗi vào input. Đổi số trả focus về A1. Số mới được cấp challenge 200. |
| Sau sửa, mã hết hạn sau 5 phút | `POST /api/v1/auth/otp/verify` kiểm tại API sau khi UI khóa nút | 401 `UNAUTHORIZED`. UI thông báo hết hạn và khóa xác minh. |
| Sau sửa, cùng số và giới hạn client | `POST /api/v1/auth/otp/request` | 429 `OTP_RATE_LIMITED`, form hiện thông báo và thời gian chờ theo `retry_after_s`. Khi thử gửi lại qua 8001, client loopback đã có 10 lượt trong một giờ. Ca gửi lại thành công, mã bắt đầu bằng 0 và OPERATOR theo `GET /auth/me` đã kiểm bằng fixture Chromium. |

Nguyên nhân tái hiện được là giới hạn gửi tại bước `request`. Hai lần thử số mới qua emulator xác minh thành công. Lượt báo lỗi ban đầu của Quốc chưa có Network log để đối chiếu. Backend dev trả mode `EMULATOR` và dùng mã thử. SMS tới SIM thuộc cấu hình Firebase thật và chưa được kiểm ở lượt này. Khi đã chạm giới hạn chung, thử tiếp sau thời gian backend trả. [Bản ghi chỉ có trạng thái HTTP](evidence/login-movie-motion-2026-11-22/otp-network.json).

`PhoneOtpForm` giữ challenge, kỳ hạn và quyền redirect từ server. Nút gửi, gửi lại và xác minh giữ chiều cao khi hiện spinner. Một input OTP nhận dán và autofill, giữ số 0 đầu và theo dõi caret ở sáu ô. Tiêu đề cũ thoát bằng animation, còn điều khiển bước mới và focus đổi ngay. Bé Xanh dùng một instance, nằm góc trên phải của thẻ giới thiệu. Màn hẹp đặt phần đầu của thẻ giới thiệu ngay trên form.

### Mã nguồn đã tái sử dụng

Nguồn Movie Booking ở `D:/UIT/HK5 UIT/Phát triển ứng dụng web/movie-booking-frontend`, commit `49ae2b9`. Đã quét toàn bộ `src/` cho Framer Motion, keyframes, CSS, Tailwind và cuộn. Runtime đích pin `framer-motion@11.18.2` theo lockfile nguồn. Variants, SVG loading và CSS chuyển vào `frontend/src/shared/motion/`.

| File Movie Booking | Đoạn port và nơi dùng trong GSM-08 | Cách kiểm |
|---|---|---|
| `src/components/home/HeroSlider.jsx` | `slideVariants` x ±40, scale 1.02, enter 0,6 s, exit 0,5 s và ease [0.16, 1, 0.3, 1]. A1 ↔ A2 dùng AnimatePresence, tiêu đề thoát song song với tiêu đề mới. | Clip OTP, focus tức thì, reduced motion. |
| `src/components/promotions/PromoHighlight.jsx`, `src/components/movies/MovieCarousel.jsx` | Enter/exit x ±40 và fade 0,35 s cho Trợ giúp. Variants carousel 0,25 s gắn vào phần mô tả xe đổi theo tab C4. | Đóng/mở trợ giúp, đổi tab và giữ radio được chọn. |
| `src/components/membership/MembershipDetail.jsx`, `src/app/(public)/game/page.jsx` | Fade từ y 18 trong 0,3 s cho nội dung C1/C3–C5, lịch sử, O1/O2. Fade từ y 14 trong 0,25 s, stagger 0,05 s chỉ áp dụng phần tóm tắt bốn chuyến đầu. | C1–C6, lịch sử, hàng chờ và workspace, không đợi animation để click. |
| `src/components/membership/MembershipHighlight.jsx` | Hover y −5, tap scale 0.99, spring 300/22 trên nút OTP, Tiếp tục báo giá và Nhận hỗ trợ. | Clip, thao tác hover/press và bộ desktop reduced motion. |
| `src/components/common/Navbar.jsx`, `src/components/common/NotificationBell.jsx`, `src/components/shared/WarningModal.jsx` | Gạch điều hướng 0,3 s đổi chiều dài bằng scaleX để tránh layout lại; account popup đi từ x −100%, fade và transition màu 0,15 s. Nút trong dialog có transition màu/brightness nguồn. | Kiểm menu ở 360/768/1024 px, dialog đối soát, Escape và trả focus trong workspace. |
| `src/components/movies/MovieCard.jsx`, `src/components/movies/ReviewSection.jsx` | Hover y −4 và fade affordance trong thẻ chuyến. Keyframes `cv-fade-down` −5 px, 0,2 s cho phản hồi OTP, gợi ý C3, ngữ cảnh chuyến/hỗ trợ và toast. | Video lịch sử, kiểm bàn phím chọn địa chỉ, luồng voice và handoff. |
| `src/components/auth/login/LoginForm/LoginFields.jsx`, `src/components/shared/TextInput.jsx`, `src/components/shared/LoadingIcon.jsx`, `src/components/shared/AdminTableSkeleton.jsx` | Transition nút 0,3 s, ring khi focus, SVG spin 1 s, pulse 2 s. Dùng ở form OTP và loading hàng chờ. | Ảnh focus/pending, duplicate submit, mobile và reduced motion. |
| `src/components/common/ScrollToTop.jsx`, `src/app/(public)/home/page.jsx` | `animate(window.scrollY, target)`, easing nguồn, 0,9 s và dừng playback khi rời màn. Dùng ở nút Về danh sách khi tiêu đề đã khuất khỏi viewport. | Clip lịch sử, focus trở lại tiêu đề; lịch sử trình duyệt giữ nguyên hành vi cuộn. |

Chuyển động nội dung chỉ gắn vào các phần tương ứng. Poster và overlay tương tác phim, kết quả trò chơi và hiệu ứng vòng quay không có màn tương ứng trong GSM-08. Bộ chuyển theme tròn trong `ThemeProvider.tsx` giữ hiệu ứng hiện hành.

### Ảnh và video duyệt

| Cảnh | Sáng | Tối |
|---|---|---|
| A1 desktop 1440×900 | `A1-desktop-light.png` (bản QA lưu trên máy) | `A1-desktop-dark.png` (bản QA lưu trên máy) |
| A2 desktop 1440×900 | `A2-desktop-light-input.png` (bản QA lưu trên máy) | `A2-desktop-dark-input.png` (bản QA lưu trên máy) |
| A1 / A2 hẹp 390×844 | `A1-narrow-light.png` (bản QA lưu trên máy) · `A2-narrow-light.png` (bản QA lưu trên máy) | `A1-narrow-dark.png` (bản QA lưu trên máy) · `A2-narrow-dark.png` (bản QA lưu trên máy) |

Ảnh chụp Chromium tại 5173. Ảnh A2 hẹp dùng fixture cấp challenge để chụp lại bố cục cuối sau khi hết quota dev. Ảnh desktop pending giữ phản hồi HTTP thật trong chốc lát để chụp được spinner. Đã che số nhập và nội dung OTP. `A1-desktop-pending.png` (bản QA lưu trên máy) · `A2-desktop-pending.png` (bản QA lưu trên máy) · `A2-desktop-error.png` (bản QA lưu trên máy) · `C1-real-emulator-session.png` (bản QA lưu trên máy).

Video khoảng 30 giây ghép OTP trên 5173 với phần chuyển màn gọi, nhập tay, báo giá, consent, lịch sử và hỗ trợ trên Vite demo. `login-and-workspace.webm` (bản QA lưu trên máy).

### Kiểm thử

- `npm run check` đạt typecheck, lint, 122 test unit/component và build. Build còn cảnh báo kích thước chunk. Audit thiết kế báo 13 mục đã có, detector trên phần OTP và CSS motion không có phát hiện mới.
- Chromium desktop đạt 8/8 ca sáng/tối gồm OTP development/production, C1–C6, lịch sử, H1 và O1/O2. Chromium OTP fixture đạt 2/2 ca. Chromium motion và theme đạt 9/9 ca.
- Bộ workspace/final-acceptance cùng motion/theme đạt 28 ca ở lượt đầu. Lượt chạy lại sau khi sửa lớp popup đạt cả ba ca 360/768/1024 px. A2 được kiểm thêm tới 320 px, có focus OTP và vừa chiều rộng.
- Hai operation OTP trên 8001 được kiểm trực tiếp với Firebase Auth Emulator và có kiểm hết hạn theo đồng hồ server. Thay đổi lần này nằm ở frontend và tài liệu.

## Định tuyến live trên cổng 5173 · 22/11/2026

Quốc duyệt trên `Quoosc`, working tree `E:/BUILD-PHASE/P-081`. Vite 5173 đã chạy đúng thư mục và ở mode development. Tiến trình Uvicorn cũ trên 8001 đã nạp REST 1.5.0. Khởi động lại backend 8001 từ working tree hiện tại, dùng lại cấu hình database, OTP và các nhà cung cấp. Bản QA 5180 → 58084 vẫn còn để đối chiếu. `GET /ready` trên 8001 trả 200 và `/openapi.json` công bố 1.6.0. Chromium đăng nhập được, nhận CORS đúng origin 5173 và thấy `POST http://127.0.0.1:8001/api/v1/calls` trả 201 với `voice_mode: LIVE`. [Mở bản duyệt](http://127.0.0.1:5173/customer/call).

Trong C3, gõ **Nhà hát Lớn Hà Nội** ở ô đón rồi chọn **1 Tràng Tiền**. Gõ **Chợ Đồng Xuân** ở ô đến rồi chọn dòng **168 Đường Ven Sông Lừ**. Các dòng live còn có `Dong xuan market, Hà Nội, 11000, Việt Nam` và `Chợ đêm Đồng Xuân - ngành hàng ẩm thực, Đồng Xuân Market, Hà Nội, 11000, Việt Nam`. Tên, thứ tự và số liệu phía nhà cung cấp có thể đổi.

| Ca | Kết quả |
|---|---|
| Gõ địa chỉ đầy đủ | **UI live.** `168 Đường Ven Sông Lừ` từng trả 503 `PROVIDER_UNAVAILABLE` vì một số ID đường phố của Mapbox dài hơn giới hạn 250 ký tự. Adapter dùng định danh ổn định cho ID dài và lấy thêm trường địa chỉ Mapbox cấp riêng. Truy vấn trả 200 với 5 gợi ý sau khi sửa. |
| Nhà hát Lớn, 1 Tràng Tiền → Chợ Đồng Xuân, 168 Đường Ven Sông Lừ | **UI live.** CAR HTTP 200 `mapbox/driving`, 6.708 m, 1.534 giây, 196 tọa độ. MOTORBIKE HTTP 200 `valhalla/motor_scooter`, 6.712 m, 1.077 giây, 201 tọa độ. |
| Dong xuan market → Văn Miếu Quốc Tử Giám, 2 P. Văn Miếu | **UI live.** CAR HTTP 200 `mapbox/driving`, 2.508 m, 624 giây, 102 tọa độ. MOTORBIKE HTTP 200 `valhalla/motor_scooter`, 2.797 m, 489 giây, 100 tọa độ. |
| Kết quả cùng tên | **Fixture Chromium–FastAPI–PostgreSQL.** Phím mũi tên và Enter chọn dòng thứ hai. Đảo danh sách chính thức vẫn ghi đúng candidate ID, ghim và đầu tuyến. Khi lựa chọn biến mất, ô giữ câu tìm, hiện yêu cầu chọn lại và mở danh sách mới. |
| Giao dịch | **UI live.** Hai tuyến đã vẽ trước bước báo giá, với 0 POST booking, consent và quote. Sau khi bấm xác nhận hành trình, luồng trả quote 201 với phương án backend có thể phục vụ tại lúc thử. |
| Địa chỉ mơ hồ qua thoại | **Fixture.** Snapshot chưa chốt hiển thị hai ứng viên, trạng thái cần làm rõ và 0 ghim đón. Chọn trong C3 ghi đúng slot và revision. `tools_for_turn.search_address` trả các ứng viên. Xác nhận tuyến thoại tại `/internal/voice/route-confirmations` nhận cả hai ID, còn `tools_for_turn` chưa có tool ghi riêng một điểm sau lượt xác nhận. Khánh cần nối câu hỏi phân biệt và bước chốt theo final turn. Sang cần cấu hình host để kiểm WSS, STT và TTS thật. |

Đã chạy 37 ca adapter Mapbox/Valhalla và FastAPI/PostgreSQL, gồm ngoài vùng, không có đường, timeout và từng engine mất kết nối.

### Hiệu ứng và ảnh lượt duyệt 5173

- Dock giữ kích thước khi đổi lượt. Vòng micro phản ánh PCM đã thu. Linh thú đổi biểu cảm khi có audio phát ra và trở về ngay khi hết phát. Ca loopback kiểm âm nhỏ, âm lớn, im lặng, TTS và ngắt.
- Điểm mới phát một vòng sáng và nhấn đúng dòng Đón hoặc Đến. Ca ghi hình kiểm 0 → 1 → 2 ghim, đếm mỗi hiệu ứng một lần và kéo bản đồ. Đọc lại snapshot cùng revision giữ nguyên vị trí sau khi kéo.
- C3 giữ hai ghim khi đổi phương tiện. Trạng thái chờ và nút thử lại nằm trong thẻ bản đồ. Khi phản hồi đúng phiên về, tuyến GeoJSON hiện dần 200 ms. Reduced motion giữ nhãn và vẽ tức thì.

| Cảnh 1440×900 | Sáng | Tối |
|---|---|---|
| C1 live trên 5173, chưa tạo call | [Ảnh](evidence/customer-call-5173-2026-11-22/C1-live-light.png) | [Ảnh](evidence/customer-call-5173-2026-11-22/C1-live-dark.png) |
| C2 voice loopback, bản đồ minh họa trong bộ hồi quy | [Ảnh](evidence/customer-call-5173-2026-11-22/C2-voice-fixture-light.png) | [Ảnh](evidence/customer-call-5173-2026-11-22/C2-voice-fixture-dark.png) |
| C3 Nhà hát Lớn → Ven Sông Lừ · CAR live | [Ảnh](evidence/customer-call-5173-2026-11-22/opera-car-light.png) | [Ảnh](evidence/customer-call-5173-2026-11-22/opera-car-dark.png) |
| C3 Nhà hát Lớn → Ven Sông Lừ · MOTORBIKE live | [Ảnh](evidence/customer-call-5173-2026-11-22/opera-motorbike-light.png) | [Ảnh](evidence/customer-call-5173-2026-11-22/opera-motorbike-dark.png) |
| C3 Chợ Đồng Xuân → Văn Miếu · CAR live | [Ảnh](evidence/customer-call-5173-2026-11-22/other-car-light.png) | [Ảnh](evidence/customer-call-5173-2026-11-22/other-car-dark.png) |
| C3 Chợ Đồng Xuân → Văn Miếu · MOTORBIKE live | [Ảnh](evidence/customer-call-5173-2026-11-22/other-motorbike-light.png) | [Ảnh](evidence/customer-call-5173-2026-11-22/other-motorbike-dark.png) |

Video 24 giây dùng tile Mapbox thật cùng mic, WebSocket, transcript và tuyến fixture. Số liệu tuyến thật nằm trong bảng live ở trên. Hai khung Figma dùng rail và dock cố định. Bản chạy giữ điều khiển Mapbox, chuyển hỗ trợ qua header, giữ linh thú ở C3 và dùng nhãn từ phản hồi provider. Ca reflow kiểm vùng CSS 720×450 tương đương zoom 200%, giữ địa chỉ dài và CTA trong luồng cuộn. [Clip 1440×900](evidence/customer-call-5173-2026-11-22/call-motion-fixture.webm).

Các file chính là `src/gsm/mapbox.py`, `RoutePlanner.tsx`, `BookingPanel.tsx`, `PlannerMap.tsx`, `mapbox.ts`, `route-planner.css` và `voice-call-screen.css`. Các ca mới nằm trong `test_gsm_mapbox_valhalla.py`, harness `address-identity` và bộ test voice.

`npm run check` đạt typecheck, lint, 122 test và build. Chromium đạt 2 ca desktop C1–C6 sáng/tối, 6 ca boundary/GPS, 3 ca voice, cùng 4 kịch bản FastAPI/PostgreSQL về định danh, tuyến trả muộn, GPS và đối soát. Ca đối soát ghi đúng một booking. Build vẫn báo kích thước chunk. Design audit còn 13 mục từ trước và detector báo hai font đã chốt theo Figma.

## Nghiệm thu desktop trên Quoosc · 22/11/2026

Bản để Quốc duyệt chạy tại `E:/BUILD-PHASE/P-081`, nhánh `Quoosc`. Vite cổng 5173 lúc bắt đầu gọi Uvicorn cổng 8001, công bố REST 1.5.0 và thiếu `route-draft` cùng `route-preview`. Bản duyệt chạy Vite development cổng **5180** với backend cổng **58084** từ chính working tree. `GET /openapi.json` của backend mới công bố 1.6.0 và khớp bảy operation hành trình trong OpenAPI repo sau khi thêm prefix `/api/v1`. [Mở bản duyệt](http://127.0.0.1:5180/customer/call) · [OpenAPI](../contracts/reference/openapi.json).

Bản xuất Figma dùng `Gsm08VoiceScreen` cho C1/C2 và `Gsm08RoutePlannerScreen` cho C3, với `PetMascot` và `HanoiMap`. Đối chiếu dùng bốn tình huống Quốc mô tả trong yêu cầu.

| Màn và thao tác | Tái hiện và kết quả |
|---|---|
| C1, vào trang sau đăng nhập | **Đạt.** Dock và transcript ở rail 440 px. Tile Mapbox cấp qua mạng hiển thị ở Hà Nội trước khi tạo call. Lỗi thiếu token nằm trong khu bản đồ. Nút nhập tay và nút headset trên header hoạt động theo quyền của phiên. |
| C2, nói điểm đón rồi nói điểm đến | **Đạt với fixture.** Hai lượt PCM giả phát sự kiện và snapshot lần lượt cho Ga Hà Nội và Công viên Thống Nhất. Ghim tăng từ 0 lên 1 rồi 2. Ghim sát nhau tách nhãn Đón và Đến. Badge lấy trạng thái thoại, nút tròn nhận Enter/Space và đổi sang ngắt khi TTS phát. |
| C3, sửa hai ô khi đang tải hoặc đang ghi nháp | **Tái hiện và đã sửa.** Ô bị `readOnly` khi controller giữ khóa ghi. Giờ vẫn gõ được trong khi lưu nháp và phản hồi cũ giữ nguyên chữ gõ sau đó. Chromium trì hoãn tuyến A–B rồi đổi điểm đón và điểm đến, kiểm tuyến mới giữ đúng khoảng cách sau khi thả phản hồi cũ. Đã kiểm đảo điểm, CAR → MOTORBIKE, không có tuyến, timeout và thử lại. |
| GPS, mở ô đón và xử lý quyền | **Đạt.** Quyền granted chuẩn bị vị trí trong bộ nhớ trước khi có call, rồi REST lấy đề xuất khi phiên cho phép. Ca prompt kiểm chưa gọi GPS chỉ do render. Đã thử chọn candidate, denied, timeout, sai số cao, ngoài vùng, đặt hộ và phản hồi đến sau khi gõ. GPS trả muộn giữ chữ đang gõ. |
| C2 → C3 → C2, giữ phiên | **Đạt với fixture.** Một call ID, một stream ticket và một WS cho hai màn. Nút linh thú đưa khách về đúng transcript và nháp đã sửa. Mic giữ tạm dừng cho tới lần khách tự bật. Chuyển sang nhân viên dùng handoff của phiên. |
| C5/C6, đi qua đối soát | **Đạt với fixture.** Chỉ xem giá giữ 0 booking. Khi mất mạng sau commit, đóng modal trả focus về nút mở lại. Vào Chuyến của tôi mở cùng một modal và giữ vị trí bản đồ. Nối mạng lại nhận đúng mã. Ca replay dùng cùng key và payload, backend ghi 1 booking. Quét demo giữ 5 giây. |
| Voice host | **Phụ thuộc dịch vụ.** Máy duyệt chưa cấu hình voice host. Chromium đã kiểm thông báo tại dock, đường nhập tay và handoff. Các ca mic, STT event, TTS và ngắt lời dùng PCM giả và WS loopback. Sang/Khánh còn cần xác nhận mic thật, WSS, nhận diện và tool cập nhật điểm cùng TTS thật. |

Các phần sửa chính nằm ở `CallPage`, `VoicePanel`, `CallControls`, `BookingPanel`, `useBookingController`, `RoutePlanner`, `PlannerMap`, `mapbox` và `useRoutePreview`. Hành vi mới dùng REST và wire hiện hành. `ReconciliationDialog` tiếp tục dùng chung cho đối soát. Toast kết nối lại dùng portal, tự ẩn sau 4 giây và giữ nguyên tọa độ vùng bản đồ.

Chênh lệch có chủ ý so với Figma gồm bản đồ và zoom control của Mapbox, nhãn hai ghim từ dữ liệu phiên và tuyến thực tế. Header giữ link Gọi trợ lý và tài khoản của phiên. C2 có nút kết thúc và CTA xác nhận khi đủ dữ liệu. C3 có linh thú quay về thoại, dropdown tại ô, trạng thái nhà cung cấp trong map và CTA cố định. Cards tuyến thay thế trong bản minh họa đã bỏ theo yêu cầu.

### Ảnh và kiểm thử lượt duyệt

| Màn | Nguồn dữ liệu | Sáng | Tối |
|---|---|---|---|
| C1 | Mapbox tiles thật, REST 1.6.0, chưa có call | [Ảnh](evidence/customer-call-desktop-review-2026-11-22/C1-live-light.png) | [Ảnh](evidence/customer-call-desktop-review-2026-11-22/C1-live-dark.png) |
| C2 | Mapbox tiles thật, PCM và WS fixture, hai điểm công cộng tại Hà Nội | [Ảnh](evidence/customer-call-desktop-review-2026-11-22/C2-voice-fixture-light.png) | [Ảnh](evidence/customer-call-desktop-review-2026-11-22/C2-voice-fixture-dark.png) |
| C3 · Ô tô | Mapbox Search Box và Directions thật qua REST | [Ảnh](evidence/customer-call-desktop-review-2026-11-22/C3-car-live-light.png) | [Ảnh](evidence/customer-call-desktop-review-2026-11-22/C3-car-live-dark.png) |
| C3 · Xe máy | Valhalla 3.9.3 local, costing `motor_scooter`, tiles Việt Nam | [Ảnh](evidence/customer-call-desktop-review-2026-11-22/C3-motorbike-live-light.png) | [Ảnh](evidence/customer-call-desktop-review-2026-11-22/C3-motorbike-live-dark.png) |

Ảnh trên chụp tại 1440×900. C3 cũng kiểm chiều rộng CSS 720×450, tương đương bố cục khi zoom 200% từ 1440×900. Hai vùng xếp dọc, địa chỉ dài giữ nguyên và có thể cuộn đến CTA. Chuyến từ Ga Hà Nội đến Công viên Thống Nhất trả 1.130 m, 334 giây và 40 tọa độ cho CAR. MOTORBIKE trả 1.117 m, 254 giây và 38 tọa độ. [C3 ở bố cục zoom 200%](evidence/customer-call-desktop-review-2026-11-22/C3-zoom200-live.png) · [Mẫu Figma sáng/tối](evidence/figma-desktop-corrected/sol-flow/figma/).

- `npm run check` đạt typecheck, lint, 121 unit/component test và build. Build cảnh báo kích thước chunk. Audit thiết kế vẫn báo 13 mục có từ trước. Detector báo hai cảnh báo ở font đã chốt theo Figma.
- Chromium desktop **8 ca** qua A1/A2, C1–C6, lịch sử và bàn giao ở hai theme. Workspace demo **4 ca** qua đặt xe, đối soát, sửa địa chỉ và gợi ý mơ hồ. Voice **3 ca** qua quyền mic, PCM với âm nhỏ/to/im lặng, TTS, ngắt lời, mất kết nối, đồng bộ, focus và một luồng từ hai ghim đến mã chuyến. Một lượt voice fixture bổ sung dùng tile thật để chụp C2.
- Chromium HTTP fixture đạt **21 ca** qua lượt chính và lượt chạy lại bốn customer flow sau khi sửa fixture về pending và phân biệt POST chỉ đọc với POST ghi. Chromium–FastAPI–PostgreSQL fixture đạt **4 kịch bản** gồm xem tuyến và sửa nháp khi trả muộn, GPS, đối soát sau commit, và replay sau GET operation 404. Các test giữ assertion về revision, số lần gọi, số dòng booking và mã trả về. [Ảnh modal khi mất mạng](evidence/customer-call-desktop-review-2026-11-22/booking-recovery-fixture.png) · [Kiểm thử Chromium](../../frontend/tests/) · [Harness](../../scripts/gsm_integration/README.md).

Để mở lại bản duyệt, chạy Uvicorn từ root dự án trên cổng 58084 với `CORS_ORIGINS` cho phép `http://127.0.0.1:5180`. Chạy `npm run dev:live -- --port 5180` trong `frontend` với `VITE_API_BASE_URL=http://127.0.0.1:58084`.

## Lượt triển khai desktop trước nghiệm thu · 22/11/2026

C1/C2 dùng rail thoại và bản đồ của frame `Gsm08VoiceScreen`. C3 dùng `Gsm08RoutePlannerScreen` và nút linh thú quay về thoại. Bản đồ Mapbox nằm cùng chỗ từ trước cuộc gọi đến C2. Bản đồ chỉ hiển thị đường từ GeoJSON mà backend trả. C3 mặc định xem tuyến ô tô khi chưa chọn loại xe, có thể đổi sang xe máy.

- `CallPage.tsx`, `VoicePanel.tsx` và `WebSocketVoiceTransport.ts` giữ một chủ sở hữu WS/mic. C3 tạm dừng thu trên stream hiện tại. Mức mic lấy từ PCM đã thu và linh thú đổi trạng thái theo hàng đợi phát audio. Trạng thái giảm chuyển động dùng biến và media query CSS.
- `BookingPanel.tsx`, `useBookingController.ts`, `RoutePlanner.tsx` và `useRoutePreview.ts` chia sẻ nháp chung. Thay đổi địa chỉ mở gợi ý ở đúng ô. Chọn địa chỉ hoặc đảo điểm ghi nháp theo revision. GPS chỉ lấy sau thao tác của khách và phải chọn gợi ý để dùng. Hộp thoại đối soát dùng lại khóa đặt xe và giữ bản đồ tại chỗ.
- Cài đặt local dùng `VITE_MAPBOX_TOKEN` từ cấu hình FE hiện có. Dịch vụ định tuyến dùng `GSM_MAP_PROVIDER=MAPBOX_VALHALLA`, `MAPBOX_ACCESS_TOKEN` và `VALHALLA_BASE_URL` ở BE. Chính sách nhập tay lấy từ phiên. Đọc tiếp [REST 1.6.0](../contracts/apicontract.md#lịch-sử-160--hành-trình-trước-báo-giá--22112026) và [BE handoff](BE_HANDOFF.md).

Mapbox GL đã tải lớp nền thật trong Chromium. Hai tuyến và lỗi thử lại chạy qua Vite, FastAPI, PostgreSQL và HTTP fixture provider. Mapbox Directions thật trả 44 tọa độ trong phép thử độc lập. Ca thoại chạy với WebSocket loopback, PCM từ mic giả và gói audio tổng hợp. Sang/Khánh cần xác nhận WSS với mic thật, nhận diện địa chỉ, tool của agent, ngắt phát từ host và TTS thật. Valhalla local trên cổng 8002 chưa chạy trong môi trường kiểm thử.

Trên `Quoosc` tại `E:/BUILD-PHASE/P-081`, kiểm lại typecheck, lint, 120 unit/component test và 4 ca Chromium dùng demo hoặc thoại giả. Giữ xử lý `Retry-After` cho OTP và thời gian quét xe 5 giây ở chế độ dev.

### Ảnh đối chiếu 1440×900

Ảnh trước chụp từ HEAD `877e739`. Sau sửa, C1 và C3 dùng lớp nền Mapbox thật, với tuyến Valhalla tổng hợp ở C3. C2 dùng hội thoại mẫu để đối chiếu dock, linh thú và transcript. Nguồn so sánh là hai frame desktop trong `E:/BUILD-PHASE/UIFIGMA_GSM08/src/App.tsx` và `src/index.css`.

| Màn | Sáng | Tối |
|---|---|---|
| C1 · Trước cuộc gọi | [Trước](evidence/customer-call-desktop-2026-11-22/before-light-C1.png) · [Sau](evidence/customer-call-desktop-2026-11-22/after-light-C1.png) | [Trước](evidence/customer-call-desktop-2026-11-22/before-dark-C1.png) · [Sau](evidence/customer-call-desktop-2026-11-22/after-dark-C1.png) |
| C2 · Trợ lý thoại | [Trước](evidence/customer-call-desktop-2026-11-22/before-light-C2.png) · [Sau](evidence/customer-call-desktop-2026-11-22/after-light-C2.png) | [Trước](evidence/customer-call-desktop-2026-11-22/before-dark-C2.png) · [Sau](evidence/customer-call-desktop-2026-11-22/after-dark-C2.png) |
| C3 · Lập hành trình | [Trước](evidence/customer-call-desktop-2026-11-22/before-light-C3.png) · [Sau](evidence/customer-call-desktop-2026-11-22/after-light-C3.png) | [Trước](evidence/customer-call-desktop-2026-11-22/before-dark-C3.png) · [Sau](evidence/customer-call-desktop-2026-11-22/after-dark-C3.png) |

### Kiểm thử

- `npm run typecheck`, `npm run lint`, `npm run build` và **120** unit/component test đạt. Build vẫn báo chunk Mapbox GL vượt 500 kB. Audit thiết kế strict báo 13 mục ở select từ trước, form, nút dùng chung và một fixture test. Detector Impeccable báo hai cảnh báo cho font Inter và Plus Jakarta Sans đã chốt trong Figma.
- Chromium desktop qua cả hai theme từ C1 đến biên nhận, lịch sử và bàn giao hỗ trợ. Ca zoom 200%, đổi theme, giá hết hạn và chỉ xem giá đã chạy trong demo. Năm ca hồi quy đối soát đã qua sau cập nhật focus.
- Ba ca Chromium voice qua WebSocket fixture. Đã kiểm quyền mic bị từ chối, PCM, im lặng, tắt mic, phát audio, ngắt lời, mất kết nối và trở lại C2 với cùng một ticket/kết nối trước khi bàn giao nhân viên. [Test thoại](../../frontend/tests/voice/).
- Chromium HTTP fixture đã qua các ca biên API và GPS theo từng lần chạy. Harness PostgreSQL đã kiểm 0–1–2 ghim, cả hai engine, thử lại, đảo điểm, chỉ xem giá và GPS từ C1. GPS trả muộn giữ nguyên ô vừa sửa. Vị trí ngoài vùng có lý do riêng. Unit kiểm gợi ý địa chỉ trả muộn.
- Hai ca PostgreSQL mô phỏng mất phản hồi sau commit và mất request trước khi đến server. Ca sau commit mở lại đúng một dialog khi bấm **Chuyến của tôi**, giữ vị trí bản đồ và trả đúng mã từ backend. Ca trước commit dùng GET operation 404 rồi gửi lại cùng body và khóa. Mỗi ca ghi đúng một booking. [Harness](../../scripts/gsm_integration/README.md).
- Chín ca `pilot-fixture` đạt qua các lượt chạy mục tiêu. Gồm xem tuyến, booking/lịch sử/đặt lại, handoff, hết xe, giá hết hạn, đối soát sau commit, đặt xe máy, GPS và gửi lại sau GET operation 404.

## Lập hành trình và quét xe · 21/11/2026

C3 hiển thị một danh sách ngay dưới ô đang nhập sau 350 ms với ít nhất hai ký tự. Chọn bằng chuột hoặc phím mũi tên và Enter. GPS điền nhãn gần nhất và yêu cầu khách chọn điểm đón. Bản dev giữ màn quét tối thiểu 5 giây khi xác nhận thành công. Booking được gửi ngay, lỗi trả về ngay.

Đã kiểm trên cổng 5173 với FastAPI, PostgreSQL và Mapbox. Chromium cấp tọa độ thử tại Ga Hà Nội, nhận được gợi ý trên đường Lê Duẩn, chọn điểm đến và nhận báo giá. Luồng đặt xe trả 201 CONFIRMED. Bộ kiểm frontend đạt 120 unit/component và 21 ca HTTP fixture.

**Mốc review của Quốc · 20/11.** Bản desktop đã review chưa đạt thiết kế. Dùng trực tiếp JSX/CSS các component desktop của export Figma. C3 phải mở bản đồ nền trước báo giá. Các ảnh và test bên dưới thuộc mốc trước refactor. [Task desktop 20/11](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/877e739afa41dabafc9b0ef7d6320c6d9e66d483/docs/project/SOL_DESKTOP_FIGMA_GOOGLE_MAPS.md).

Review ngày 20/11. Mentor chạy lại 84 unit/component test và đối chiếu ảnh với bản export. Các suite Chromium và PostgreSQL dưới đây do Sol chạy ngày 19/11. [Kết luận thị giác](FE_DESKTOP_CORRECTIONS_REVIEW.md) · [Chạy FE demo, live và voice](../../frontend/README.md).

## Kiểm thử vòng đời lượt nói trên C1/C2 · 21/11/2026

Nền tích hợp `main@877e739` dùng Mapbox. Profile `VITE_VOICE_TURN_TAKING=1` mở lượt mới ngay sau final khi khách còn bật mic. Hủy phát và cập nhật epoch giữ nguyên đoạn đang thu. Tắt mic hoặc ẩn tab bỏ đệm cục bộ. Với mic liên tục, VAD tự chốt lượt. Sau reconnect, mic tắt cho đến khi khách bật lại. Các ca desktop và operator giữ profile mặc định. Suite fixture để trống token Mapbox.

Baseline wire trên `main@90cc079` đạt 1 ca. Suite voice đạt 6 ca bằng Chrome đã cài, mic giả và WebSocket fixture. Hai ca kiểm cả hai thứ tự `server.audio.cancelled` và `server.state.updated`, chặn audio đến muộn và giữ lượt đang thu. Một ca giả lập thiết bị chưa phát hết dù node đã `ended`, rồi kiểm hủy trước khi phát hết. Client chỉ gửi playback acknowledgement cho phản hồi còn hiệu lực sau khi đồng hồ đầu ra đến mốc đã lên lịch, hoặc sau độ trễ do trình duyệt báo nếu không có đồng hồ. Kết nối ticket/backend, tiếng vọng từ loa và chất lượng mic thật cần bằng chứng riêng. [Test wire](../../frontend/tests/voice/wire.spec.ts) · [Cấu hình](../../frontend/playwright.voice.config.ts).

## Lượt Sol · voice, handoff và desktop · 19/11/2026

Phạm vi FE và bộ kiểm hồi quy. Bản sửa chạy trên các route hiện hành của nhánh `Quoosc` tại HEAD `666df4b` cùng delta working tree. [Bảng 12 frame, hai theme và sai khác còn lại](FE_DESKTOP_CORRECTIONS_REVIEW.md#lượt-sol--voice-handoff-và-12-frame).

| Lỗi | Hành vi sau sửa và ca kiểm |
|---|---|
| Điều khiển thoại khuất khi chuyển bước | `CallPage` và `VoicePanel` giữ một transport. C2 đặt mic cùng vùng nhập tay, C3–C6 dùng thanh điều khiển 58 px. Ca browser ngắt TTS bằng Enter ở C3/C4/C5, tắt mic giữa POST chậm, đếm một call, một WS trước handoff và một POST booking. C55b/C6 đọc cùng mã. Khi quyền chuyển sang HUMAN, transport mở kết nối mới cho cùng call và bỏ TTS của AI. [Ca WebSocket](../../frontend/tests/voice/desktop-flow.spec.ts). |
| Chọn nhầm ứng viên sau khi nhân viên chỉnh tuyến | O2 lưu revision mới theo call và slot, giữ ứng viên của điểm kia và đọc snapshot lại theo quyền. Khách chỉ chọn khi snapshot đã bắt kịp revision của ca. Kiểm hai ứng viên mỗi slot, đổi slot lúc phản hồi đang chờ, refresh, provider lỗi và mất phân công. Harness REST kiểm sửa hai điểm rồi khách dùng đúng ID mới, chốt hai điểm, nhận báo giá mới và tự đồng ý. [Ca O2](../../frontend/tests/voice/desktop-flow.spec.ts) · [Harness booking/handoff](../../scripts/gsm_integration/browser.cjs). |
| Chờ lâu và hội thoại nhiều trang | H1 đọc theo backoff 5–30 giây, dừng khi ẩn tab, offline hoặc ca kết thúc và đọc lại khi quay về. Đọc theo một luồng, nhường xử lý tranh rút/claim cho server. Browser dùng đồng hồ giả vượt 100 giây, kiểm quay về tab/mạng, mất quyền rút và resume AI. O2 ghép lịch sử với WS theo ID/cursor, chặn trang lặp cursor và cho thử lại. Unit kiểm đổi ca khi trang trước còn chờ và lỗi trang sau. [H1 HTTP fixture](../../frontend/tests/live/long-handoff.spec.ts) · [Kiểm journal](../../frontend/src/modules/voice/transport/voice-journal.test.ts). |

Điểm đọc tiếp gồm `pages/customer/useHandoffPolling.ts`, `pages/customer/CallPage.tsx`, `modules/booking/ui/BookingPanel.tsx`, `pages/operator/CallWorkspacePage.tsx`, `modules/voice/transport/voice-journal.ts` và `shared/styles/desktop-frames.css`. Tất cả đường dẫn tính từ `frontend/src/`.

### Kết quả lượt Sol

Các lệnh FE chạy trong `frontend/` trên Windows với Node 22, Chromium và hai theme khi suite có ma trận giao diện. Harness chạy từ gốc repo với Vite loopback, FastAPI và PostgreSQL 18.6 trên cơ sở dữ liệu tạm.

| Lệnh | Kết quả | Môi trường và bằng chứng |
|---|---|---|
| `npm run check` | Typecheck, lint, 84 unit test và build đạt · 0 skip | Vite cảnh báo chunk chính 535,66 kB sau minify. |
| `npm run test:e2e` | 74 đạt · 0 skip | Demo, Chromium. Bao gồm Tab ở luồng consent/claim, reduced motion và CSS zoom 200%. |
| `npm run test:e2e:live` | 21 đạt · 0 skip | HTTP fixture. Có OTP, GPS/OTHER, claim conflict và H1 chờ hơn 100 giây với WS tắt. |
| `npx playwright test -c playwright.desktop.config.ts` | 8 đạt · 0 skip | 1440×900, DPR 1, cả hai theme. Kiểm OTP ở dev/production, hành trình desktop, lịch sử cũ có địa chỉ dài và điều hướng bàn phím ở CSS zoom 200%. |
| `npx playwright test -c playwright.voice.config.ts` | 3 đạt · 0 skip | Chromium với mic giả và WebSocket fixture. Thêm một smoke riêng đạt với máy chủ WebSocket loopback, mic Chromium giả, PCM và transcript partial/final. |
| `.venv/Scripts/python.exe -m scripts.gsm_integration.run` | 8 kịch bản đạt · 0 skip | `GSM_INTEGRATION_MODE=pilot-fixture`. REST và PostgreSQL thật trên loopback, Google giả lập, thoại tắt. Kiểm sửa hai slot cùng nhãn vẫn chọn đúng ID mới, SCREEN trước BUTTON consent, trả mã từ 201 và đối soát mỗi thao tác chỉ tạo một hàng. [Hướng dẫn harness](../../scripts/gsm_integration/README.md). |

Sau khi sửa lần đọc trạng thái đầu tiên khi khách quay lại, ca demo trả cuộc gọi về AI vượt qua 5 lần liên tiếp với `npx playwright test tests/e2e/workspace.spec.ts --grep 'returns it to AI' --repeat-each=5`.

### Đầu nối còn mở

- **Sang** phụ trách xác minh origin WSS, mic thật → STT/TTS, ngắt phát thật và relay hai chiều sau CLAIMED. Browser hiện có bằng chứng mic giả, WS fixture và loopback PCM.
- **Khánh** phụ trách xác minh báo giá/consent khi đọc thành tiếng. Cần event phát lại đúng option, AUDIO receipt sau playback ACK và lượt xác nhận cuối gắn cùng revision.
- **Sol** lưu backlog API vị trí/ETA H1, tổng hàng chờ và lịch sử/phiên của tôi ở O1, ghi chú nội bộ O2 và kiểm provider Google/SMS thật. Lượt này dùng trạng thái thiếu dữ liệu đúng vị trí và chỉ chạy Google HTTP fixture. [Backlog backend](backend.md#backlog-backend).

## Từ cuộc gọi thoại sang chi tiết chuyến

BookingPanel theo dõi call LIVE đang mở và chỉ điều hướng sau khi nhận snapshot ENDED, BOOKING_CONFIRMED và ID chuyến từ server. Việc đặt chuyến thành công tự nó chưa điều hướng vì host còn phải đọc mã. Trang gỡ phiên mic rồi mở /customer/trips với bookingId. Nếu sự kiện cuối bị lỡ, màn hình còn đồng bộ trong khi chờ call kết thúc. Kiểm thử trình duyệt tại frontend/tests/voice/real-peer-check.mjs.

## Toast tự co theo nội dung · 27/11/2026

Toast đăng nhập và thông báo màn gọi co theo nội dung, giới hạn theo viewport và giữ thanh đếm ngược gradient. `feedback.css` cũng giảm đệm dọc ở màn OTP để toast không chạm thẻ xác minh. Chromium `otp.spec.ts` đạt 4/4.

### Điều hướng từ hỗ trợ về Gọi trợ lý · 01/12
WorkspaceLayout và CallPage mở lại bản đồ cùng tóm tắt hành trình của BookingPanel khi khách chọn Gọi trợ lý trong lúc chờ hoặc đã được tiếp nhận. Gặp nhân viên mở lại yêu cầu hiện tại. Các thao tác đổi hành trình và khởi động mic AI vẫn tuân theo quyền điều khiển của phiên. Kiểm tra hồi quy tại workspace.spec.ts và desktop-flow.spec.ts.
