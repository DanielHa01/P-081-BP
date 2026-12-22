# Dữ liệu cá nhân trong GSM-08

Tài liệu này mô tả cơ chế bảo vệ dữ liệu cá nhân đang chạy trong code. Mỗi dòng đều chỉ ra file hoặc test làm bằng chứng. Trang `/privacy` của web được viết từ nội dung này.

Kết quả quét PII trong repo (bài tập 1 chương 11): [pii_scan_report.md](pii_scan_report.md). Chạy lại bằng `python privacy/pii_scan.py --summary`.

## Mask PII trước khi gửi LLM

Lời khách sau STT được gửi tới LLM để phân loại ý định, trích địa chỉ và chọn địa điểm. Từ `c22d9fb`, runtime dùng DeepSeek Flash (`api.deepseek.com`); Groq chỉ còn dùng cho replay và POC. Trước khi request rời backend, [src/agents/pii.py](../src/agents/pii.py) thay các định danh cá nhân bằng placeholder. Khi LLM trả kết quả, placeholder được đổi lại thành giá trị gốc, nên graph vẫn kiểm `evidence` trên câu nói gốc như trước.

| Loại | Ví dụ | Gửi LLM |
|---|---|---|
| Số điện thoại Việt Nam (di động, máy bàn, `+84`, có dấu cách hoặc dấu chấm) | `0912 345 678` | `<PHONE_1>` |
| Email | `a@gmail.com` | `<EMAIL_1>` |
| CCCD 12 số; CMND 9 số khi có chữ "CMND" hoặc "căn cước" đứng trước | `001 203 004 567` | `<ID_1>` |
| Số thẻ thanh toán 13–19 số (kiểm Luhn) | `4111 1111 1111 1111` | `<CARD_1>` |

Cả ba luồng gọi LLM trong runtime đều được mask:
- Hiểu ý định và verifier xác nhận câu đồng ý, trong [gsm_voice_understanding.py](../src/agents/gsm_voice_understanding.py). Phần này dùng chung cho DeepSeek và Groq.
- Chọn địa điểm trong danh sách VietMap, trong [voice_address_judge.py](../src/agents/voice_address_judge.py).

Phần mask áp lên toàn bộ dữ liệu gửi đi, gồm cả ngữ cảnh hội thoại. Đường gọi LLM của `booking_understanding.py` chỉ dùng cho POC cũ, không chạy trong runtime.

**Fail closed.** Nếu model làm méo placeholder (ví dụ trả `PHONE_1` thay vì `<PHONE_1>`), giá trị gốc sẽ không được khôi phục. `evidence` khi đó không khớp câu nói, graph từ chối kết quả, và không có booking nào được tạo từ một kết quả sai.

**Trace.** Mỗi lần mask ghi sự kiện `groq.pii_masked` với số lượng theo loại, ví dụ `phone=1`. Sự kiện không ghi nội dung.

**Bằng chứng:**
- [tests/test_pii_masking.py](../tests/test_pii_masking.py):
  - 10 mẫu PII phải bị mask.
  - 8 mẫu dữ liệu đặt xe không được mask: số nhà, giá tiền, giờ, ngày, mã chuyến, số thứ tự lựa chọn, số điện thoại kiểu cũ `01…`.
  - Payload gửi LLM (cả luồng chọn địa điểm) không chứa số thật, và câu đồng ý có kèm số điện thoại vẫn qua phép kiểm whole-turn.
  - Placeholder bị méo thì fail closed.
- Thử với Groq thật ngày 27/11/2026 (trước khi chuyển sang DeepSeek), 3 request có số điện thoại. Groq chỉ nhận `<PHONE_1>`. Địa chỉ vẫn được trích đúng, câu đồng ý được khôi phục nguyên văn và giải mã thành `AFFIRM`, verifier trả `AUTHORIZE`.
- Thử với DeepSeek thật (`deepseek-flash`) ngày 04/12/2026, 5 request, chặn bắt body gửi đi:
  - hiểu câu đặt tuyến có số điện thoại;
  - câu đồng ý có số viết dạng chấm;
  - verifier với email và số điện thoại;
  - câu có số căn cước 12 số;
  - bước so địa chỉ.

  Không request nào chứa số, email hay số căn cước thật; DeepSeek chỉ nhận `<PHONE_1>`, `<EMAIL_1>`, `<ID_1>`. Địa chỉ vẫn được trích đúng, câu đồng ý giải mã thành `AFFIRM` với câu trích nguyên văn, verifier trả `AUTHORIZE`, và trace ghi `deepseek.pii_masked`.

## Chưa mask

| Dữ liệu | Lý do | Rủi ro còn lại |
|---|---|---|
| Địa chỉ đón và đến | Đây là dữ liệu nghiệp vụ: LLM phải trích được địa chỉ, và VietMap phải tìm được địa chỉ đó | Địa chỉ nhà riêng đi qua DeepSeek và VietMap |
| Tên người | Regex không nhận diện tên tiếng Việt một cách đáng tin. LLM chỉ nhận `booking_for` dạng `SELF` hoặc `OTHER`, không nhận tên. | Nếu khách tự nói tên trong câu, tên đó đi qua DeepSeek |
| Số điện thoại đọc bằng chữ ("không chín một hai…") | STT Chirp thường trả về chữ số. Dạng đọc bằng chữ chưa được nhận. | Hiếm gặp, chưa có test |

## Lưu trữ và nơi xử lý

| Dữ liệu | Cơ chế | Bằng chứng |
|---|---|---|
| Hồ sơ cá nhân | PostgreSQL lưu tên hiển thị và URL ảnh. Khi người dùng chọn lưu, trình duyệt thu nhỏ ảnh, bỏ siêu dữ liệu gốc và gửi ảnh trực tiếp đến Cloudinary với preset unsigned. | [Xử lý ảnh](../frontend/src/modules/auth/api/account-profile.ts) · [API hồ sơ](../src/gsm/profile.py) |
| Lời khách và lời agent | Không lưu nội dung, DB chỉ ghi `[redacted]` | [src/gsm/voice.py](../src/gsm/voice.py), [host.py](../src/services/voice_booking/host.py) |
| Trace voice | Chỉ có số đo thời gian, số đếm và mã định danh mờ | [timing.py](../src/services/voice_booking/timing.py) |
| Audit log | Mỗi lượt một dòng JSONL trên máy chủ (`.venv/voice-booking/audit.jsonl`, không vào Git). Lời khách và lời agent chỉ lưu dạng SHA-256; mã cuộc gọi cũng được băm. Có lưu mã chuyến khi đặt thành công. Chưa có job xoay vòng hay xóa log. | [audit.py](../src/services/voice_booking/audit.py) |
| Kết quả tìm địa chỉ | Hết hiệu lực sau 5 phút. Job dọn chạy mỗi 10 phút (`GSM_PROVIDER_RESULT_PURGE_INTERVAL_S=600`), nên dữ liệu bị xóa trong vòng khoảng 15 phút | [src/gsm/retention.py](../src/gsm/retention.py) |
| STT | Google Cloud Speech, vùng `asia-southeast1` | `.env.example` (`GOOGLE_STT_LOCATION`) |
| TTS | Google Cloud Text-to-Speech, endpoint toàn cầu mặc định (chưa khóa vùng). Chỉ nhận câu trả lời theo template của agent. | [google.py](../src/services/voice_booking/google.py) |
| Hiểu ý định, chọn địa điểm | DeepSeek (`api.deepseek.com`). Theo chính sách quyền riêng tư của DeepSeek, dữ liệu được xử lý tại Trung Quốc. Chỉ nhận lời khách đã mask PII, không nhận audio. | Phần đầu tài liệu này, [deepseek.py](../src/services/voice_booking/deepseek.py) |
| Bản đồ | VietMap (Việt Nam), chỉ nhận chuỗi địa chỉ | [src/gsm/vietmap.py](../src/gsm/vietmap.py) |
