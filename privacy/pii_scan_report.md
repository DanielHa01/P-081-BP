# Báo cáo quét PII trong repo

Đây là bài tập 1 của [chương 11](../docs/guide/chapter-11.md#bài-tập-1--quét-pii-repo-pii_scan_reportmd). Lần quét ngày 27/11/2026 chạy trên nhánh `feat/guardrails-safety`, tách từ `main` `c22d9fb`.

**Kết quả: 0 HIGH.** Không có API key, private key, file credential hay số CCCD/thẻ thật nào bị commit. Có 3 việc cần làm: 2 việc đã sửa trong lần quét này (`.gitignore`, bộ nhận diện PII), còn 1 việc giao lại cho chủ code (số điện thoại có định dạng thật trong test frontend).

## Chạy lại

```powershell
.\.venv\Scripts\python.exe privacy\pii_scan.py --summary   # số lượng theo mức
.\.venv\Scripts\python.exe privacy\pii_scan.py             # từng phát hiện, dạng JSON
```

Mã thoát là `1` khi còn phát hiện mức HIGH. [pii_scan.py](pii_scan.py) chỉ quét file được git theo dõi (`git ls-files`), nên `.env` trên máy và các thư mục cache nằm ngoài phạm vi. Giá trị tìm được luôn được in dạng che (`0901…67`), để báo cáo không tự làm lộ dữ liệu.

| Phần | Cách quét |
|---|---|
| (a) Dữ liệu hardcode | Số điện thoại, email, CCCD/CMND, số thẻ: dùng chính bộ nhận diện của [src/agents/pii.py](../src/agents/pii.py), tức lớp mask trước LLM. Key Groq/OpenAI/Google/AWS/GitHub, private key, JWT và các phép gán `password/token/secret = "..."` dùng regex riêng. |
| (b) File không nên có trong git | Tên file đang được theo dõi: `.env*`, `*.pem`, `*.key`, credential JSON, file DB. Thêm bước gọi `git check-ignore` trên 8 đường dẫn mẫu để chắc chúng không thể bị commit. Ghi âm và quay màn hình được liệt kê riêng. |
| (c) Log input gốc | Lệnh `print`/`logger`/`console` có biến kiểu `transcript`, `email`, `phone`, `query`, `otp`… Sau đó rà tay các lệnh log trong `src/`. |

## Kết quả

927 file được quét, ra 74 phát hiện.

| Mức | Loại | Số lượng | Kết luận | Trạng thái |
|---|---|---:|---|---|
| HIGH | Key hoặc secret thật | 0 | 5 chuỗi giống key đều là giá trị mẫu: `sk-abc123...` trong giáo trình, `sk-abcdef…` trong test guardrail, `synthetic-key-never-log` và `synthetic-review-session` trong test. | Đã rà |
| HIGH | File credential hoặc key đang được theo dõi | 0 | Không có. | — |
| MED | `.gitignore` không chặn `*.pem`, `*.key`, `credentials.json`, file service account | 5 đường dẫn mẫu | Nếu lỡ đặt file service account của Google Cloud vào repo, `git add .` sẽ đưa nó lên. | **Đã sửa**: thêm 7 pattern vào `.gitignore` |
| MED | Số điện thoại có định dạng thật trong test frontend | 8 | `0901234567`, `0901234568`, `090 123 4567` và dạng `+84…`. Đây là số Mobifone hợp lệ, có thể là số của một người có thật. Các file: `PhoneOtpForm.test.tsx`, `tests/desktop/frames.spec.ts`, `tests/live/boundary.spec.ts`. | **Cần sửa** (chủ code frontend): đổi sang dải thử `09000000xx` của emulator |
| MED | Ghi âm và quay màn hình được commit | 13 | 12 file `eval/gate2/audio/*.mp3` là giọng thành viên đội dùng cho eval Gate 2, và 1 file `call-motion-fixture.webm` quay màn hình. | **Cần xác nhận**: người nói đồng ý để giọng mình nằm trong repo. Nếu repo công khai thì cân nhắc chuyển ra kho QA. |
| LOW | Log email | 2 | `scripts/log_manual.py` in email git của sinh viên ra stderr khi chưa cấu hình. Đây là công cụ dev chạy trên máy cá nhân, không phải dữ liệu khách. | Chấp nhận |
| LOW | Log nguyên văn chuỗi bị chặn | 1 (rà tay) | `src/agents/guardrails.py:90` ghi `match.group(0)` vào log. Chuỗi này có thể chứa PII. Module thuộc template, chỉ chạy cho route `/chat`, không chạy trong luồng voice của GSM-08. | Chấp nhận, ghi nhận để xóa khi gỡ template |
| — | Đã rà, là dữ liệu thử | 51 | Dải số `0900000xxx` của Firebase Auth emulator, PII mẫu trong test và tài liệu của lớp mask, ví dụ trong giáo trình. Mỗi mục có lý do ghi trong `REVIEWED_VALUES` và `REVIEWED_PATHS` của script. | Đã rà |

## Phát hiện phụ: bộ nhận diện PII của runtime che nhầm

Lần quét đầu ra 163 phát hiện, phần lớn là báo nhầm:
- tọa độ SVG (`d="M120 58c47 0 73 28…"`) bị nhận thành số điện thoại hoặc CCCD;
- mảnh UUID và số thập phân trong JSON số liệu bị nhận thành số thẻ;
- tên package kèm phiên bản (`react-toastify@10.0.6`) bị nhận thành email.

Bộ nhận diện này cũng chạy trên lời khách trước khi gửi LLM, nên trong runtime nó cũng sẽ che nhầm những chuỗi kiểu như vậy. Đã sửa trong [src/agents/pii.py](../src/agents/pii.py):
- Nhóm số phải dài 2–5 chữ số.
- CCCD phải bắt đầu bằng `0` (mã tỉnh).
- Số thẻ phải viết liền hoặc chia nhóm 4.
- Số không được dính với `-`, `/`, `.` như trong UUID, đường dẫn hay số thập phân. Dấu chấm cuối câu vẫn được chấp nhận.
- Email phải có tên miền cấp cao bằng chữ.

Có 5 ca âm tính mới trong [tests/test_pii_masking.py](../tests/test_pii_masking.py) giữ các quy tắc này. Sau khi sửa, số phát hiện giảm từ 163 xuống 74, và không còn báo nhầm loại CCCD/thẻ nào ngoài các mẫu đã rà.

## Cơ chế tốt đã có trong code

- Lời khách và lời agent không được lưu; DB chỉ ghi `[redacted]` ([src/gsm/voice.py](../src/gsm/voice.py)).
- Số điện thoại khi xác thực OTP được băm trước khi lưu (`_fingerprint` trong [src/gsm/phone_auth.py](../src/gsm/phone_auth.py)).
- Trace voice chỉ ghi số đo thời gian, số đếm và mã định danh mờ ([timing.py](../src/services/voice_booking/timing.py)).
