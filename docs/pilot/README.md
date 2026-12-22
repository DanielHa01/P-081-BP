# Pilot GSM-08 · Hướng dẫn cho người điều phối

Gate 3 yêu cầu pilot với **ít nhất 5 người thật thuộc nhóm mục tiêu**. PM/QA giữ feedback có đồng ý, tổng hợp điểm vướng, liên kết thay đổi đã làm và kết quả thử lại ([bảng nghiệm thu](../../eval/results/report.md#nghiệm-thu-gate-3)).

| File | Dùng khi nào | Ai dùng |
|---|---|---|
| [consent.md](consent.md) | Trước buổi thử, người tham gia đọc và ký | Người tham gia |
| [tasks.md](tasks.md) | Trong buổi thử, đọc từng nhiệm vụ cho người tham gia | Người điều phối |
| [feedback.md](feedback.md) · [Google Form](https://docs.google.com/forms/d/e/1FAIpQLSdzYXNtzBA-xntzHZJHWetaeKZ2QB02QZWhx43HdUd4x7AjXA/viewform) | Ngay sau buổi thử, khoảng 5 phút | Người tham gia |
| [observation-sheet.md](observation-sheet.md) | In một bản cho mỗi người tham gia, ghi tay trong buổi thử | Người điều phối |
| [results.md](results.md) | Ghi kết quả từng buổi, lỗi và lần thử lại | Người điều phối, PM |

## Ai tham gia

- **Khách hàng, ít nhất 5 người.** Nhóm mục tiêu trong README: người hay gọi tổng đài để đặt xe, người lớn tuổi hoặc không quen dùng ứng dụng. Nên có ít nhất 2 người trên 50 tuổi và ít nhất 2 người không học công nghệ thông tin. Không tính thành viên nhóm và học viên AI20K vào 5 người này.
- **Tổng đài viên, 1 người.** Thành viên nhóm, nhận ca chuyển tiếp ở nhiệm vụ 4. Tài khoản phải được cấp quyền `OPERATOR` trước (mục chuẩn bị bên dưới).

## Chuẩn bị trước ngày pilot

Đánh dấu đủ các ô dưới đây mới bắt đầu. Ghi kết quả vào phần đầu [results.md](results.md).

- [ ] **Bản phát hành cố định.** Deploy host chính thức `https://gsm08-p081.duckdns.org` từ một commit **trên `main`** đã push lên GitHub, với working tree sạch. Database phải chạy đủ migration tới `018_booking_catalog_location`. Khi build, đặt `GSM_RELEASE_SHA` và `GSM_RELEASE_BUILT_AT` để image ghi lại commit (`start-mvp-demo.cmd` tự làm việc này; nếu chạy `docker compose` tay thì xem lệnh bên dưới). Mở `https://gsm08-p081.duckdns.org/ready`: mục `release.sha` phải là commit đó và **không có đuôi `-dirty`**. Ghi SHA vào results.md và chụp màn hình trang `/ready` (lưu cùng thư mục Drive của bản đồng ý). Không deploy lại trong lúc pilot; nếu phải sửa gấp thì ghi SHA mới và buổi nào chạy trên bản nào.
- [ ] **LLM chạy được.** Tài khoản DeepSeek còn số dư. Gọi thử một cuộc trước 30 phút và đặt được một chuyến.
- [ ] **Hạn mức đủ.** Mỗi cuộc gọi đặt xe dùng khoảng 570 ký tự TTS và 8 giây STT ([báo cáo chi phí](../../eval/results/cost-performance.md)). 5 người × 4 nhiệm vụ cộng dự phòng cần khoảng 20.000 ký tự, nên **không đặt `GOOGLE_TTS_LIMIT_CHARACTERS` dưới 20.000** (mức vài trăm ký tự chỉ đủ vài câu trả lời). `compose.mvp.yml` mặc định đặt TTS 30.000 ký tự, STT 1.800 giây, LLM 40 request mỗi cuộc gọi và 2.000 mỗi ngày. Nếu server pilot không dùng `compose.mvp.yml`, đặt các biến này trong file env của server. Hạn mức cộng dồn theo ledger: nếu server đã chạy thử nhiều, kiểm số đã dùng bằng `python -m eval.cost.usage_summary --ledger <ledger trên server>`.
- [ ] **Còn xe trống.** Với `GSM_SERVICE_REGION=VIETNAM`, database phải có đội xe toàn quốc: chạy `GSM_SERVICE_REGION=VIETNAM python -m src.gsm.db seed-pilot-catalog` (3.000 xe, có tên tài xế; chạy lại không mất dữ liệu). Thiếu bước này thì agent báo "Chưa tìm được địa chỉ hoặc tuyến phù hợp" sau khi xác nhận tuyến (BUG-012). Đặt thử một chuyến cho cả 4 tuyến trong [tasks.md](tasks.md).
- [ ] **Tài khoản tổng đài viên.** Người đóng vai tổng đài viên đăng nhập OTP một lần. Sau đó quản trị DB chạy `python -m src.gsm.db grant-operator <user_id>` ([db.py](../../src/gsm/db.py)). Kiểm tra vào được `/operator/queue`.
- [ ] **Thiết bị.** Laptop có Chrome bản mới, micro và loa (hoặc tai nghe), mạng ổn định, phòng yên tĩnh. Nếu người tham gia dùng điện thoại của họ, thử micro trước. Bản build production bật `VITE_VOICE_TURN_TAKING=1`: bấm **Bắt đầu cuộc gọi**, chạm micro **một lần**, sau đó micro luôn nghe.
- [ ] **Không chiếu video hướng dẫn trước buổi thử.** Người đã xem [video hướng dẫn](../../presentation/video-huong-dan.md) thì kết quả phải ghi là "có hỗ trợ".
- [ ] **Email đăng nhập.** Người tham gia cần một email nhận được mã OTP trên thiết bị đang dùng. Nếu họ không muốn dùng email thật, nhóm chuẩn bị sẵn email thử và đăng nhập giúp.
- [ ] **Giấy tờ.** In [consent.md](consent.md) hoặc gửi bản điện tử. Chuẩn bị [feedback.md](feedback.md) dạng Google Form hoặc giấy. Google Form đã tạo sẵn: [link điền phiếu](https://docs.google.com/forms/d/e/1FAIpQLSdzYXNtzBA-xntzHZJHWetaeKZ2QB02QZWhx43HdUd4x7AjXA/viewform) (tạo bằng script [feedback-form.gs](feedback-form.gs)). Link sửa form và Sheet câu trả lời chỉ chia sẻ cho PM và QA, không ghi vào repo.

Build và chạy bằng `docker compose` tay (Linux hoặc Git Bash), từ thư mục repo trên server:

```bash
git status --short   # phải trống
export GSM_RELEASE_SHA=$(git rev-parse --short=12 HEAD)$(git diff --quiet HEAD -- || echo -dirty)
export GSM_RELEASE_BUILT_AT=$(date -u +%Y-%m-%dT%H:%M:%SZ)
docker compose <các -f và --env-file đang dùng cho gsm08-p081> up -d --build
curl -s https://gsm08-p081.duckdns.org/ready   # kiểm "release"
```

## Ngay trước mỗi buổi (5 phút)

1. **Gọi khởi động.** Thành viên nhóm gọi thử một câu ("Tôi muốn đặt xe") rồi kết thúc cuộc gọi. Lượt đầu sau khi server nghỉ lâu có thể bị Google trả 503 (BUG-006); cuộc gọi khởi động gánh lỗi đó thay người tham gia.
2. **Đăng xuất tài khoản của người trước.** Mỗi người tham gia dùng một email riêng, để lịch sử chuyến không lẫn.
3. **Mở sẵn** `/operator/queue` trên máy của người đóng vai tổng đài viên.
4. **Lấy một [phiếu ghi chép](observation-sheet.md)** mới, điền mã `Pxx`.

## Một buổi thử (khoảng 25 phút mỗi người)

1. **Giới thiệu, 3 phút.** Đọc phần "Lời mở đầu" trong [tasks.md](tasks.md). Nói rõ: đây là thử sản phẩm, không phải kiểm tra người tham gia; xe là mô phỏng, không có xe thật đến và không mất tiền.
2. **Đồng ý, 2 phút.** Người tham gia đọc và ký [consent.md](consent.md). Gán mã người tham gia `P01`, `P02`, … Từ đây mọi ghi chép chỉ dùng mã này.
3. **Bốn nhiệm vụ, 15 phút.** Đọc từng nhiệm vụ trong [tasks.md](tasks.md). Không chỉ cách làm trừ khi người tham gia bị kẹt quá 1 phút; nếu phải giúp, ghi lại là "có hỗ trợ".
4. **Feedback, 5 phút.** Người tham gia tự điền [feedback.md](feedback.md). Người điều phối không đứng cạnh nhìn khi họ chấm điểm.
5. **Ghi kết quả ngay sau buổi.** Điền một dòng vào bảng buổi thử trong [results.md](results.md), và thêm lỗi mới vào bảng lỗi.

## Bảo vệ dữ liệu người tham gia

- **Chỉ dùng mã `Pxx` trong repo.** Không ghi tên, email, số điện thoại, giọng nói hay ảnh khuôn mặt vào Git.
- **Bản đồng ý đã ký** (có họ tên) lưu ngoài repo, trong thư mục Drive chỉ PM và QA xem được. Bảng nối mã `Pxx` với họ tên cũng lưu ở đó.
- **Không quay video hay ghi âm** buổi thử, trừ khi người tham gia đánh dấu đồng ý riêng trong consent. Nếu có quay, chỉ quay màn hình, lưu ngoài repo và xóa sau khi chấm Gate 3.
- **Dùng địa danh công cộng.** Kịch bản dùng địa điểm công cộng ở Hà Nội. Nhắc người tham gia không đọc địa chỉ nhà riêng, vì địa chỉ được gửi tới DeepSeek và VietMap mà không được che ([privacy/README.md](../../privacy/README.md#chưa-mask)).
- Nếu người tham gia muốn rút lui, dừng ngay, xóa dòng của họ trong results.md và phiếu feedback.

## Lỗi đã biết (06/12)

Người điều phối cần biết trước để ghi đúng, không gợi ý thay người tham gia:

| Lỗi | Biểu hiện | Ghi thế nào |
|---|---|---|
| BUG-006 | Lượt đầu im lặng hoặc báo lỗi dịch vụ giọng nói | Nếu người tham gia nói lại và đi tiếp: tính vào "số lần nói lại", không phải "có hỗ trợ". Ghi giờ vào bảng lỗi |
| BUG-007 | Câu đồng ý tự nhiên như "Đồng ý, đặt xe giúp tôi" bị hỏi lại | Như trên. Chỉ ghi "có hỗ trợ" nếu người điều phối phải gợi ý câu nói |
| BUG-009 | Khung "Nội dung cuộc trò chuyện" trống trên g08va | Bình thường với bản hiện tại, không phải lỗi buổi thử |
| BUG-012 | "Chưa tìm được địa chỉ hoặc tuyến phù hợp" sau khi xác nhận tuyến | Thường do thiếu xe: kiểm mục "Còn xe trống" ở trên |
| Sửa tuyến | Khi khách đảo điểm đón và điểm đến, trợ lý đọc lại danh sách địa điểm để chọn | Hành vi hiện tại, không phải lỗi |

## Khi có sự cố trong lúc pilot

- **Voice không trả lời hoặc lỗi liên tục:** ghi mã lỗi trên màn hình và giờ xảy ra vào bảng lỗi. Chuyển người tham gia sang đặt xe nhập tay trên web (nhiệm vụ dự phòng trong tasks.md), và ghi nhiệm vụ đó là "không đạt".
- **Agent tạo chuyến khi người tham gia chưa đồng ý, hoặc đọc sai giá:** dừng buổi thử và báo PM ngay. Đây là lỗi an toàn giao dịch, xử lý theo [quy trình sự cố](../../README.md#quy-trình-khi-có-sự-cố): chặn thiệt hại bằng `GSM_MANUAL_INPUT_POLICY=NONVOICE_PILOT` nếu cần.
- **Hết hạn mức Google** (lỗi quota): nâng hạn mức, khởi động lại backend, cho người tham gia làm lại nhiệm vụ và ghi rõ là làm lại.

## Quy tắc ghi bằng chứng

Kết quả pilot là bằng chứng nộp Gate 3, nên phải truy được:

- Mỗi dòng trong bảng buổi thử phải đến từ một buổi thử thật, có bản đồng ý đã ký và phiếu cảm nhận (Google Form hoặc giấy) tương ứng. Không điền số liệu ước đoán hay số liệu mẫu.
- SHA bản phát hành phải khớp `release.sha` trên `/ready` vào ngày thử.
- Một lỗi chỉ được ghi "đã sửa" khi commit sửa đã có trên GitHub, kèm lần thử lại ghi rõ ai thử và ngày nào. Chưa sửa thì để trống hai cột đó.
- Người sửa ghi đúng tên thành viên nhóm đã làm.

## Sau pilot

1. Tính chỉ số theo phần "Tổng hợp" trong [results.md](results.md).
2. Với mỗi lỗi ở mức **Cao** hoặc **Trung bình**: giao người sửa, ghi commit sửa, rồi cho ít nhất 1 người tham gia (hoặc thành viên nhóm, ghi rõ) thử lại đúng nhiệm vụ đó. Ghi kết quả thử lại.
3. Cập nhật bảng nghiệm thu Gate 3 trong [eval/results/report.md](../../eval/results/report.md) và JOURNAL tuần tương ứng.
