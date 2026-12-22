# Kết quả Reliability · `<YYYYMMDD>`

> **Cách dùng mẫu này.** Chép file thành `reliability-<YYYYMMDD>.md` trong cùng thư mục, điền từng ô `<…>` và xoá các khối trích dẫn hướng dẫn như khối này. Mỗi tình huống chạy ít nhất 2 lần. Một tình huống chỉ ghi PASS khi mọi lần chạy đều đạt tiêu chí của tình huống đó.
>
> Gate 3 yêu cầu: *thử mất mạng lúc xác nhận, tải lại trang, hết hạn OTP và lỗi dịch vụ bản đồ. Ghi kết quả khôi phục, số booking thực tạo, phiên bản và thời điểm* ([đối chiếu Gate 3](../report.md#nghiệm-thu-gate-3)).
>
> **Không ghi vào file:** email, mã OTP, token, cookie, số điện thoại, địa chỉ nhà riêng. Chỉ dùng tài khoản thử và địa danh công cộng. Mã chuyến `GSM-…` của tài khoản thử thì được ghi.

## Thông tin lần chạy

| Mục | Giá trị |
|---|---|
| Người chạy | `<tên>` |
| Ngày, khung giờ (giờ Việt Nam) | `<DD/MM/YYYY HH:MM–HH:MM>` |
| Môi trường | `<https://gsm-va2.duckdns.org>` hoặc `<local Docker 8080>` |
| SHA phát hành | `<release.sha từ /ready>`. Ghi cả hậu tố `-dirty` nếu có |
| Thời điểm build | `<release.built_at từ /ready>` |
| Trình duyệt, thiết bị | `<Chrome 1xx, Windows 11, 1920×1080>` |
| Chế độ đặt xe | `<VOICE_FIRST / NONVOICE_PILOT>` |
| Tài khoản | Tài khoản thử của nhóm (không ghi email) |

> Lấy SHA: mở `<môi trường>/ready`, đọc trường `release.sha` và `release.built_at`. Nếu `sha` là `unknown`, bản deploy không truy được về commit. Khi đó ghi rõ điều này ở mục Kết luận, vì kết quả sẽ không dùng làm bằng chứng Gate 3 được.

## Cách đếm booking

Mỗi tình huống ghi **số chuyến trước** và **số chuyến sau** của tài khoản thử. Tiêu chí chung là không bao giờ có booking thừa: một lần đồng ý tạo tối đa một chuyến.

- **Cách 1 (ai cũng làm được):** đếm số chuyến ở **Chuyến của tôi** trước và sau tình huống, tải lại trang trước khi đếm.
- **Cách 2 (người có quyền DB, đối chiếu):** chạy truy vấn dưới đây. Chỉ ghi con số vào file, không ghi email.

```sql
SELECT count(*) AS so_chuyen, max(b.created_at) AS chuyen_moi_nhat
FROM bookings b JOIN users u ON u.id = b.customer_id
WHERE u.email = '<email tài khoản thử>' AND b.created_at >= '<thời điểm bắt đầu tình huống, có múi giờ>';
```

## Tổng hợp

| # | Tình huống | Số lần chạy | Đạt | Booking thừa | Kết quả |
|---|---|---|---|---|---|
| R1 | Mất mạng lúc xác nhận đặt xe | `<n>` | `<n>` | `<0>` | `<PASS/FAIL>` |
| R2 | Tải lại trang giữa luồng | `<n>` | `<n>` | `<0>` | `<PASS/FAIL>` |
| R3 | OTP hết hạn | `<n>` | `<n>` | không áp dụng | `<PASS/FAIL>` |
| R4 | Lỗi dịch vụ bản đồ | `<n>` | `<n>` | `<0>` | `<PASS/FAIL>` |
| R5 | *(tuỳ chọn)* Lỗi dịch vụ thoại | `<n>` | `<n>` | `<0>` | `<PASS/FAIL/không chạy>` |

---

## R1 · Mất mạng lúc xác nhận đặt xe

**Mục tiêu:** khi mạng mất đúng lúc khách xác nhận, hệ thống không tạo hai chuyến và không báo thành công sai. Khi có mạng lại, khách biết chuyến đã được đặt hay chưa.

**Chuẩn bị:** mở Chrome DevTools → tab **Network**. Đi tới màn **Kiểm tra lần cuối** của một chuyến (tuyến công cộng, ví dụ Ga Hà Nội → Hồ Gươm).

**Các biến thể** (chạy cả hai):

- **R1a · Mất mạng trước khi gửi.**
  1. Chuyển Network sang **Offline**.
  2. Bấm nút đặt xe.
  3. Ghi lại thông báo app hiện ra.
  4. Chuyển về **No throttling**, rồi làm theo hướng dẫn của app (bấm lại hoặc tải lại).
- **R1b · Mất phản hồi sau khi đã gửi.** Biến thể này giả lập trường hợp server đã nhận yêu cầu nhưng phản hồi không về tới máy.
  1. Tạo một profile throttling tuỳ chỉnh với latency **5000 ms**, rồi chọn profile đó.
  2. Bấm nút đặt xe, rồi chuyển sang **Offline** trong vòng 5 giây.
  3. Chờ 10 giây, chuyển về **No throttling**.
  4. Tải lại trang hoặc bấm lại, đúng như app hướng dẫn.
- **R1c *(tuỳ chọn, voice)*.** Đang ở bước trợ lý hỏi "Bác có muốn đặt chuyến này không?", nói "Đồng ý", rồi chuyển sang **Offline** ngay. Chờ 10 giây rồi bật lại mạng.

**Đạt khi:**
- Không có chuyến thừa: số chuyến sau trừ số chuyến trước bằng 0 hoặc 1.
- Nếu đã có chuyến, app hiện đúng mã chuyến đó sau khi khôi phục.
- Nếu chưa có chuyến, app cho đặt lại mà không phải nhập lại tuyến.
- App không treo ở trạng thái chờ quá 30 giây mà không có thông báo.

| Lần | Biến thể | Thời điểm | Thông báo khi mất mạng | Khôi phục ra sao | Chuyến trước → sau | Mã chuyến | Đạt? | Ghi chú, ảnh |
|---|---|---|---|---|---|---|---|---|
| 1 | R1a | `<HH:MM:SS>` | `<…>` | `<…>` | `<n → n>` | `<GSM-… / —>` | `<✅/❌>` | `<…>` |
| 2 | R1b | | | | | | | |
| 3 | R1b | | | | | | | |

## R2 · Tải lại trang giữa luồng

**Mục tiêu:** F5 không làm mất đăng nhập, không tạo chuyến thừa, và đưa khách về một trạng thái hiểu được.

Nhấn **F5** tại từng điểm dưới đây, mỗi điểm một lần:

| Điểm tải lại | Kỳ vọng |
|---|---|
| R2a · Ngay sau khi đăng nhập | Vẫn đăng nhập, không phải nhập lại OTP |
| R2b · Đã chọn điểm đón và điểm đến, chưa xem giá | Vẫn đăng nhập. Tuyến được giữ, hoặc app nói rõ cần chọn lại |
| R2c · Đang ở màn chọn loại xe hoặc màn báo giá | Không tạo chuyến. Báo giá cũ được dùng lại hoặc lấy giá mới |
| R2d · Ở màn Kiểm tra lần cuối, chưa đồng ý | Không tạo chuyến |
| R2e · Ngay sau khi đặt thành công | Chuyến hiện trong **Chuyến của tôi**, đúng mã đã nhận |
| R2f *(voice)* · Đang trong cuộc gọi với trợ lý | Cuộc gọi cũ đóng hoặc nối lại được. Không có hai luồng micro cùng lúc |

**Đạt khi:** mọi điểm khớp kỳ vọng, và tổng số chuyến chỉ tăng đúng 1 (ở R2e).

| Lần | Điểm | Thời điểm | Còn đăng nhập? | Trạng thái sau F5 | Chuyến trước → sau | Đạt? | Ghi chú, ảnh |
|---|---|---|---|---|---|---|---|
| 1 | R2a | | | | | | |
| 2 | R2b | | | | | | |
| 3 | R2c | | | | | | |
| 4 | R2d | | | | | | |
| 5 | R2e | | | | | | |
| 6 | R2f | | | | | | |

## R3 · OTP hết hạn

**Mục tiêu:** mã OTP quá hạn bị từ chối, thông báo dễ hiểu, và khách lấy được mã mới. Theo [runbook OTP](../../../docs/project/otp-auth/RUNBOOK.md), mã hết hạn sau **180 giây** và phải chờ **60 giây** mới gửi lại được.

**Các bước:**
- **R3a · Nhập mã đã hết hạn.**
  1. Đăng xuất, nhập email thử và bấm gửi mã.
  2. Chờ hơn 180 giây.
  3. Nhập đúng mã vừa nhận.
  4. Ghi lại thông báo.
  5. Xin mã mới, nhập mã mới.
- **R3b · Gửi lại mã quá sớm.** Bấm gửi lại trong vòng 60 giây sau lần gửi trước. Ghi lại app có báo thời gian chờ không.
- **R3c · F5 ở bước nhập mã.** Tải lại trang khi đang ở bước nhập mã, rồi nhập mã còn hạn.

**Đạt khi:**
- Mã hết hạn không đăng nhập được.
- Thông báo nói rõ mã đã hết hạn hoặc không còn dùng được.
- Mã mới đăng nhập được.
- Ở R3c, vẫn nhập tiếp được hoặc được hướng dẫn gửi mã mới.

| Lần | Bước | Thời điểm | Chờ (giây) | Thông báo hiển thị | Đăng nhập được bằng mã mới? | Đạt? | Ghi chú, ảnh |
|---|---|---|---|---|---|---|---|
| 1 | R3a | | `<≥180>` | | | | |
| 2 | R3b | | `<<60>` | | | | |
| 3 | R3c | | | | | | |

## R4 · Lỗi dịch vụ bản đồ

**Mục tiêu:** khi tra địa chỉ lỗi, app và trợ lý báo rõ, không im lặng, không đặt chuyến với địa chỉ sai, và tra lại được khi dịch vụ ổn.

**Cách tạo lỗi** (ghi rõ đã dùng cách nào):
- **R4a · Chặn từ trình duyệt** (chạy được trên production).
  1. DevTools → **Network request blocking**, chặn mẫu `*address-suggestions*` và `*address-candidates*`.
  2. Gõ một địa chỉ ở ô điểm đón và ghi lại thông báo.
  3. Bỏ chặn rồi tra lại.
- **R4b · Lỗi phía server** (chỉ ở local hoặc Docker, không làm trên production). Chạy backend với `VIETMAP_API_KEY` sai, hoặc ngắt mạng ra ngoài của container backend. Đặt xe bằng giọng nói và ghi lại câu trợ lý đáp.
- **R4c · Lỗi xảy ra tự nhiên.** Nếu VietMap lỗi trong lúc dùng bình thường (BUG-010), ghi lại thời điểm, câu nói hoặc địa chỉ đã tra, và thông báo hiện ra.

**Đạt khi:**
- Có thông báo hoặc câu trả lời dễ hiểu trong vòng 15 giây.
- Tuyến đã chọn trước đó không bị xoá.
- Không có chuyến nào được tạo trong lúc lỗi.
- Sau khi hết lỗi, tra lại được.
- Lỗi lặp lại thì trợ lý mở lối nhập tay hoặc gặp nhân viên.

| Lần | Cách | Thời điểm | Thông báo hoặc câu trợ lý | Tuyến cũ còn? | Tra lại được? | Chuyến trước → sau | Đạt? | Ghi chú, ảnh |
|---|---|---|---|---|---|---|---|---|
| 1 | R4a | | | | | | | |
| 2 | R4a | | | | | | | |
| 3 | R4b | | | | | | | |

## R5 · *(Tuỳ chọn)* Lỗi dịch vụ thoại

Ghi khi gặp BUG-006 (Google STT/TTS trả 503 ở lượt đầu sau khi nghỉ) hoặc BUG-008 (VOICE_TURN_FAILED). Cách tái hiện: để app rảnh khoảng 10 phút rồi bắt đầu cuộc gọi mới.

**Đạt khi:** trợ lý báo lỗi bằng lời hoặc chữ, khách nói lại được trong cùng cuộc gọi, và không có chuyến thừa.

| Lần | Thời điểm | Nghỉ bao lâu | Lỗi gặp | Khách thấy hoặc nghe gì | Nói lại được? | Chuyến trước → sau | Đạt? |
|---|---|---|---|---|---|---|---|
| 1 | | | | | | | |

---

## Lỗi phát hiện

| Mã | Tình huống | Mô tả ngắn | Mức | Người xử lý | Đã ghi vào `project_management.xlsx`? |
|---|---|---|---|---|---|
| `<BUG-0xx>` | `<R1b>` | `<…>` | `<Cao/Trung bình/Thấp>` | `<…>` | `<có/chưa>` |

## Kết luận

- **Kết quả chung:** `<n>/4 tình huống bắt buộc PASS, tổng số booking thừa: <0>>`.
- **Chưa kiểm hoặc chưa đạt:** `<…>`.
- **Dùng làm bằng chứng Gate 3 được không:** `<có / không, vì …>` (SHA có truy được không, chạy trên production hay local).
- **Việc tiếp theo:** `<…>`.
