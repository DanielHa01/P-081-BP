# API & Business Logic — phần backend phải bảo vệ

> **Quyết định MVP · 18/11/2026.** Booking mới trả mã và CONFIRMED ngay trong phản hồi xác nhận sau khi kiểm lại xe. Các bước pending/worker bên dưới mô tả thiết kế hoặc dữ liệu cũ. Sol hoàn thành backend trước đợt UI của Terra. [Luồng được Quốc duyệt](MVP_FLOW.md).

## Quy tắc đặt xe hiện hành

Khách đặt cho mình (`SELF`) có thể dùng GPS sau khi cấp quyền. Đổi người đi giữa `SELF` và `OTHER` tăng revision và làm mất hiệu lực các điểm, báo giá và xác nhận trước đó. Khi có điểm đón, VietMap ưu tiên gợi ý điểm đến gần đó. Tuyến ô tô dùng `DRIVE`, xe máy dùng `TWO_WHEELER`. Báo giá đặt xe giữ tối đa bốn phương án và ít nhất một phương án cho mỗi nhóm `READY`. Khách chỉ chịu cước từ điểm đón đến điểm đến. Backend xét thêm quãng xe đến đón và dự phòng khi kiểm pin. [Hợp đồng REST](../contracts/apicontract.md)

Đọc cùng apicontract.md/reference/openapi.json. Đây là quy tắc hệ thống đồ án, không khẳng định là nội bộ Green SM. Không đưa công thức pricing vào prompt/FE; mọi số liệu nghiệp vụ đến từ tools xác định.

## Domain use cases

| Nhóm | Công việc / ràng buộc |
|---|---|
| Auth | OTP email và hồ sơ thuộc người đăng nhập. PostgreSQL giữ email đã xác minh, tên, ảnh và vai trò. SMS Emulator phục vụ các ca kiểm phát triển. |
| Call | Ownership, snapshot/schema version, context_revision/audio_epoch, fallback, transcripts/events; một trạng thái authoritative |
| Address | Tìm candidate từ provider theo slot, chuẩn hóa, chốt bằng khách; không tin lat/lng/địa chỉ do LLM tự bịa |
| Quote | Tuyến đã chốt, đúng revision và loại xe. Báo giá có tối đa bốn phương án đủ điều kiện và một hạn dùng do server cấp. |
| Confirmation | Option thuộc quote/call/customer; summary/hash bất biến; proof presentation không là consent |
| Booking | Kiểm consent, khóa xe và ghi phân bổ trong cùng transaction với booking CONFIRMED; replay cùng khóa trả kết quả đã ghi |
| Hủy chuyến | Chủ chuyến xác nhận trong 180 giây từ khi backend ghi nhận đặt thành công. Hết hạn, backend từ chối. Khi hủy thành công, lịch sử ghi `CANCELLED`. |
| Xem xe đến đón | Backend đọc đúng xe đã phân cho booking và dựng đường tới điểm đón theo loại xe. Cước đã chốt chỉ dùng chặng hành khách. |
| History/rebook | Chỉ dữ liệu khách sở hữu; rebook copy route chưa chốt, giá mới, chưa tự tạo booking |
| Handoff | Chuyển quyền AI→waiting→operator, context có quyền; withdraw WAITING, resolve chỉ assigned operator |

## Policy pilot không voice

`NONVOICE_PILOT` cấp quyền nhập địa chỉ qua REST cho CUSTOMER sở hữu phiên `ACTIVE` bằng token đăng nhập thông thường. Đây là capability do server tính tại thời điểm request. Khi trở về `VOICE_FIRST`, hệ thống dùng quyền fallback đã lưu cho phiên. Chọn candidate, chốt route, tạo quote và đặt xe vẫn dùng rule về ownership, revision, receipt và consent. UI dùng `manual_input_allowed` để hiển thị quyền, và có thể dùng `manual_input_policy` để chọn cách diễn đạt.

## Pricing / routing / pin

Policy version trong pricing_policies, basis PROJECT_DEMO cho đặt demo; cấu hình service/địa bàn/thời hạn/đơn vị/làm tròn minh bạch. Seed ví dụ không phải giá Green SM. PUBLIC_REFERENCE_ESTIMATE chỉ tham khảo và không dùng đặt xe. Khi quote phát hành, snapshot policy/fare bất biến; FE không gửi fare, LLM chỉ đọc kết quả.

Geocoding/routing adapter chạy thật khi đủ cấu hình; provider không sẵn trả lỗi thật. Không lấy khoảng cách chim bay rồi gắn nhãn quãng đường OSRM. Cache chỉ dùng trong TTL/địa bàn đúng. Energy feasibility tính xác định trên seed/provider input gồm quãng đường tới đón+hành trình+reserve theo policy; dữ liệu đội xe seed phải ghi SIMULATED. Chưa có pin/GPS live thì không nhận đó là telemetry thật.

Fleet mô phỏng được kiểm lại tại thời điểm khách xác nhận. Khi hết xe, backend trả lý do để khách chọn lại. Worker dành cho booking pending đã tạo trước REST 1.4.

## State và idempotency

Mỗi mutation có key và canonical request hash. CREATE_BOOKING key=confirmation_request_id, actor là customer hiệu lực cho cả voice/button; hash bỏ kênh vận chuyển nhưng proof vẫn phải kiểm tra ở lần thực thi mới. Same key/different body→409; replay có kết quả phải trả trước expiry/revision checks; processing/unknown→202 và reconcile.

Transaction: khóa call → quote → confirmation, kiểm owner, trạng thái phiên, revision, expiry và proof. Khóa xe còn khả dụng theo hạng, vị trí và pin, ưu tiên khoảng cách tới đón rồi mã xe. Kiểm lại expiry sau khi có khóa. Cùng commit: cấp xe, confirmation CONFIRMED, quote CONSUMED, booking CONFIRMED, snapshot, event và receipt. Lần tạo trả 201 với mã `GSM-` mới. Replay trả nguyên mã và body đã lưu. Worker phục hồi pending trước 1.4 theo cùng bảng đội xe và chỉ xác nhận khi ghi được phân bổ trong giao dịch.

Giữ idempotency ≥7 ngày hoặc lâu hơn khi pending/được FK tham chiếu. Có thể dọn payload theo retention đã chốt nhưng không phá FK/history. Booking không bị rollback bởi barge-in/end call. Mỗi call tối đa một booking active PENDING/CONFIRMED; sau definite failure mới bắt đầu lại quote/confirmation mới.

## Handoff và race đã bổ sung

Tối đa một WAITING/CLAIMED mỗi call; create ngừng agent mutation. Claim và withdraw khóa call→handoff cùng thứ tự. Claim WAITING→CLAIMED cấp quyền một operator, call HUMAN_ACTIVE. Withdraw owner customer WAITING→CANCELLED, call ACTIVE/audio_epoch mới; không khôi phục quote hết hạn. Chỉ một thao tác thắng; loser 409 và snapshot mới. Rút sau CLAIMED bị từ chối, không giật cuộc gọi.

Trong ca CLAIMED/HUMAN_ACTIVE, nhân viên đang phụ trách chọn tuyến và đọc lại hai điểm. Sau khi nghe khách đồng ý rõ ràng, nhân viên xác nhận tuyến. Nhân viên chọn phương án, đọc đúng bản tóm tắt của server và nghe khách đồng ý rõ ràng lần nữa trước khi bấm đặt xe. Khách trả lời bằng lời nói trong cả hai bước. Nếu khách sửa tuyến, đổi lựa chọn hoặc giá hết hạn, nhân viên đọc lại đề nghị mới và xin xác nhận lại. Lời mời thoại chỉ mở kết nối âm thanh.

Mỗi ca cần lời đồng ý với tuyến từ khách ngay cả khi tuyến đã chốt trước khi chuyển. Nhân viên có thể tiếp tục dùng báo giá và yêu cầu xác nhận còn hiệu lực sau khi nghe khách đồng ý với tuyến cũ. Khi đổi điểm, đổi người đi hoặc nhận một ca mới, cần nghe lại lời đồng ý với tuyến trước khi đặt chuyến.

Khi ca có người nhận, người đó giữ quyền sửa dữ liệu đặt chuyến. Khách vẫn có thể chia sẻ vị trí cho ca, trả lời lời mời thoại và kết thúc cuộc gọi. Sau khi phiên trở về ACTIVE, khách lấy lại quyền thao tác tự phục vụ theo chính sách đầu vào của phiên.

Server ghi nhận lời đồng ý do nhân viên xác nhận, gắn với ca và nội dung đã duyệt. Booking thuộc về khách và dùng cùng giao dịch kiểm giá và phân bổ xe mô phỏng như luồng tự phục vụ. Quyền xác nhận bằng nút của khách hoặc thoại AI áp dụng khi phiên trở lại ACTIVE. Nhân viên đang phụ trách có thể trả về AI hoặc kết thúc phiên. Khách cũng có thể kết thúc phiên. Khi chưa có người nhận, khách có thể tiếp tục chờ, rút khỏi hàng chờ hoặc kết thúc phiên. Booking đã commit được giữ khi chuyển ca hoặc kết thúc phiên.

## Voice / agent boundary

Application services gọi từ REST, typed tool hoặc trusted voice adapter phải cho cùng kết quả/quyền. Schema/structured output chặn LLM tự viết DB hoặc tự tính fare. Giới hạn vòng lặp/tool timeouts/retries; external prompts. Graph mẫu risky-tool approval không thay call center HITL.

Voice proof gắn final customer event, exact presentation, current epoch/revision/summary; chống dùng partial, lời agent, câu từ chối hoặc event cũ. Public HTTP không giả VOICE; service auth riêng nếu expose internal endpoints. Chưa có voice provider thì ghi blocker, hoàn thành core/ports/tests và trả unavailable thật; không tự fallback scripted answer ở LIVE.

## Bảo mật / lỗi

Cross-user resource trả404, operator chưa claim không đọc raw context. Persist operational addresses có quyền; transcript/log/tool args redacted, internal evidence không expose. Ghi âm mặc định tắt. Error envelope/recovery_action giúp FE xử lý; timeout mutation không bị đồng nhất với FAILED. CORS cho đúng FE origin; WS kiểm tra Origin/ticket, không JWT trong query string.
