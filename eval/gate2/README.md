# Gate 2 · Bằng chứng đánh giá thủ công (voice)

Năm kịch bản đặt xe bằng giọng nói, chạy tay trên prototype voice dùng danh mục địa điểm seed. Mỗi lượt khách nói được phát từ một file audio, đi qua Google Cloud STT, LLM hiểu ý và workflow đặt xe, rồi agent trả lời bằng Google Cloud TTS. Bảng dưới ghi câu nói chuẩn, transcript STT thực tế và phản ứng của hệ thống.

| File | Nội dung |
|---|---|
| [gsm08_demo_eval_evidences.json](gsm08_demo_eval_evidences.json) | Kịch bản, điều kiện, kỳ vọng và kết quả từng ca (schema 2.1) |
| [gsm08_stt_eval_evidences.json](gsm08_stt_eval_evidences.json) | Chỉ số STT/NLU và dữ liệu từng lượt nói (schema 3.1) |
| [audio/](audio/) | 12 file MP3 đã phát cho 13 lượt nói (E2E-001 lượt 3 và 4 dùng chung `E2E-001-confirm.mp3`) |

## Phạm vi

- **Hệ thống được đo:** prototype voice `scripts/voice_booking_demo.py` (`src/services/voice_booking/`), chạy trước khi voice được tích hợp vào `main` qua PR #31, #32: mic Start/Stop → Google STT v2 (`chirp_2`) → LLM NLU + validator → booking workflow → `SeededAddressResolver` → `BookingRepository` → Google TTS.
- **Danh mục địa điểm:** seed tại TP.HCM (chợ Bến Thành, bưu điện trung tâm, nhà thờ Đức Bà, Vincom Đồng Khởi, Vincom Thảo Điền…). Booking là yêu cầu thử nghiệm, không có giá, xe hay tài xế.
- **Chưa đo:** luồng voice đã tích hợp (WebSocket `/api/v1/voice-stream`, Groq, agent tools) và luồng web (VietMap, PostgreSQL, vùng Hà Nội; trước PR #35 là Mapbox và Valhalla). Hai luồng này được kiểm bằng test tự động, xem [BE handoff](../../docs/project/BE_HANDOFF.md) và [FE handoff](../../docs/project/FE_HANDOFF.md).

## Kết quả từng ca

| Ca | Kịch bản | Kỳ vọng | Kết quả thực tế | Đánh giá |
|---|---|---|---|---|
| E2E-001 | Nói đủ điểm đón, điểm đến, loại xe rồi xác nhận | Xác nhận từng địa điểm, lưu đúng 1 yêu cầu sau xác nhận cuối | STT đúng cả 4 lượt; workflow qua resolve → confirm → done; `save_called` chỉ ở lượt cuối | ✅ Đạt chức năng |
| E2E-002 | "Vincom" có 2 chi nhánh, khách chọn Thảo Điền | Hỏi lại chi nhánh, lưu sau xác nhận | Resolver trả 2 ứng viên đúng kỳ vọng; STT nghe "Vincom Thảo Điền nha" thành "Viên cơm Thảo Hiền Ha", NLU trả `out_of_scope` | ❌ Chặn do STT |
| E2E-003 | Thiếu thông tin, bổ sung qua nhiều lượt | Giữ điểm đón, hỏi tiếp điểm đến và loại xe | Giữ đúng pickup, nhận destination; STT nghe "Xe bốn chỗ" thành "Xe buôn chở", agent hỏi lại loại xe | ❌ Chặn do STT |
| E2E-004 | Điểm đón ngoài danh mục (sân bay Tân Sơn Nhất) | Không tìm thấy, không tạo booking | STT đúng; resolver trả 0 ứng viên; không lưu | ✅ Đạt chức năng (nhánh lỗi) |
| E2E-005 | Từ chối và đổi điểm đến sang Vincom Thảo Điền | Resolve lại điểm mới, xác nhận lại trước khi lưu | NLU nhận đúng ý sửa (`act=correct`); STT nghe thành "viên con thỏ điên", resolver 0 ứng viên; không lưu sai địa điểm | ❌ Chặn do STT |

Hai ca đạt chức năng vẫn ở trạng thái `evidence_verification: pending`: chưa có request ID hoặc bản ghi để đối chiếu với kho lưu trữ.

## Transcript từng lượt

| Ca | Lượt | Câu nói chuẩn | Transcript STT | STT (ms) | Audio |
|---|---|---|---|---|---|
| E2E-001 | 2 | Tôi muốn đặt xe bốn chỗ từ chợ Bến Thành đến bưu điện trung tâm. | Tôi muốn đặt xe bốn chỗ từ chợ Bến Thành đến bưu điện trung tâm. | 1137 | [north](audio/E2E-001-north.mp3) |
| | 3 | Đúng rồi. | Đúng rồi. | 968 | [confirm](audio/E2E-001-confirm.mp3) |
| | 4 | Đúng rồi. | Đúng rồi. | 1090 | [confirm](audio/E2E-001-confirm.mp3) |
| | 5 | Đúng rồi, tôi đồng ý. | Đúng rồi, tôi đồng ý. | 1164 | [agree](audio/E2E-001-agree.mp3) |
| E2E-002 | 2 | Cho tui đặt xe bốn chỗ từ Vincom đến nhà thờ Đức Bà. | Cho tôi đặt xe bốn chỗ từ Vincom đến nhà thờ Đức Bà. | 1178 | [ambiguous](audio/E2E-002-ambiguous.mp3) |
| | 3 | Vincom Thảo Điền nha. | **Viên cơm Thảo Hiền Ha.** | 1180 | [select-branch](audio/E2E-002-select-branch.mp3) |
| E2E-003 | 2 | Tui muốn đặt xe, đón ở công viên bến Bạch Đằng. | Tôi muốn đặt xe đón ở công viên Bến Bạch Đằng. | 1548 | [missing](audio/E2E-003-missing.mp3) |
| | 3 | Đi bưu điện thành phố. | Đi bưu điện thành phố. | 1294 | [destination](audio/E2E-003-destination.mp3) |
| | 4 | Xe bốn chỗ. | **Xe buôn chở.** | 1288 | [vehicle](audio/E2E-003-vehicle.mp3) |
| E2E-004 | 2 | Cho tui đặt xe bốn chỗ từ sân bay Tân Sơn Nhất đến chợ Bến Thành. | Cho tôi đặt xe bốn chỗ từ sân bay Tân Sơn Nhất đến chợ Bến Thành. | 1295 | [unsupported](audio/E2E-004-unsupported.mp3) |
| E2E-005 | 2 | Đặt giúp tôi xe bốn chỗ từ nhà thờ Đức Bà đến Vincom Đồng Khởi. | Đặt giúp tôi xe bốn chỗ từ nhà thờ Đức Bà đến Vincom Đồng Khởi. | 929 | [request](audio/E2E-005-request.mp3) |
| | 3 | Đúng rồi. | Đúng rồi. | 1077 | [confirm](audio/E2E-005-confirm.mp3) |
| | 4 | Không đồng ý. Tôi muốn đổi điểm đến thành Vincom Thảo Điền. | **Không, tôi muốn đổi điểm đến thành viên con thỏ điên.** | 1276 | [correct](audio/E2E-005-correct.mp3) |

Lượt 1 của mỗi ca là câu chào của agent nên không tính.

## Chỉ số

13 lượt nói, 27,5 giây audio, Google STT `chirp_2`, không bật VAD.

| Chỉ số | Giá trị | Ngưỡng | Đạt |
|---|---|---|---|
| WER (micro) | 14,3% · 15 lỗi / 105 từ | – | – |
| CER (micro) | 5,5% · 24 lỗi / 436 ký tự | – | – |
| Intent accuracy | 92,3% · 12/13 | ≥ 90% | ✅ |
| Slot accuracy (slot có trong câu nói) | 82,4% · 14/17 | ≥ 85% | ❌ |
| Address exact match | 83,3% · 10/12 | ≥ 80% | ✅ |
| Lượt chứa thông tin then chốt nghe đúng | 66,7% · 6/9 | – | – |
| Thời gian gọi STT | TB 1186 ms · trung vị 1178 · max 1548 | – | – |
| STT + workflow (gồm LLM) + TTS, ước tính | TB 3044 ms · max 3518 | – | – |
| Real-time factor STT | 0,56 | – | – |

WER/CER chuẩn hóa Unicode NFC, chữ thường, bỏ dấu câu. "tui" → "tôi" được tính là lỗi dù không đổi nghĩa.

## Nhận xét

- **Lỗi chính là STT với tên riêng.** Cả 3 ca thất bại đều do nghe sai tên địa điểm hoặc cụm "bốn chỗ". NLU và workflow xử lý đúng phần còn lại: giữ slot đã có, hỏi lại khi chưa rõ, không lưu khi chưa xác nhận.
- **Workflow an toàn khi STT sai.** Không ca nào lưu booking sai địa điểm; `save_called` chỉ xảy ra sau xác nhận cuối ở E2E-001.
- **Hướng cải thiện:** thêm phrase hints / speech adaptation cho tên địa điểm và loại xe trong Google STT; cho khách chọn ứng viên bằng số thứ tự hoặc chuyển sang nhập tay khi STT không khớp.

## Giới hạn

- 13 câu từ 5 kịch bản là mẫu nhỏ, chưa suy rộng được cho từng giọng miền và độ ồn.
- Nhãn giọng miền (Bắc 7, Nam 3, Trung 3) và độ ồn là nhãn kế hoạch, chưa đo trên audio.
- Câu nói chuẩn do người chạy xác nhận khớp audio, chưa có người thứ hai nghe lại độc lập. File audio đã có trong [audio/](audio/); độ dài từng file khớp `input_duration_s` trong log (chênh 0,03–0,05 s do đệm của bộ mã hóa MP3).
- Thời gian gọi STT chưa phải độ trễ từ lúc khách nói xong đến lúc có transcript; tổng chuỗi là ước tính, chưa gồm mạng và UI.
- Address exact match so trên text slot, chưa có ID địa điểm chuẩn.
