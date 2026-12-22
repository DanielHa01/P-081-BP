# Sinh và đóng băng golden journey

Dùng `golden-starter/` làm ví dụ có thể nạp trực tiếp. Mẫu chứa một hội thoại transcript với fixture tuyến, báo giá và phương tiện. Ca này có đáp án do agent gán, chưa có người duyệt. Người tạo bộ mới sao chép cả thư mục ra vùng QA riêng.

```powershell
Copy-Item -Recurse eval/datasets/golden-starter "$env:TEMP/gsm08-golden-v1"
python -m eval.release validate-dataset --manifest "$env:TEMP/gsm08-golden-v1/manifest.json"
python -m eval.release.prepare_dataset coverage --manifest "$env:TEMP/gsm08-golden-v1/manifest.json"
```

## Prompt golden-prompt-v1

Gửi prompt dưới đây kèm schema, ví dụ và danh sách tình huống cần sinh cho agent chuẩn bị dữ liệu. Ghi lại model thực dùng, phiên bản prompt, seed nếu nền tảng hỗ trợ và phiên bản nhãn. Đánh dấu `auto_labeled` cho tới khi người duyệt kiểm xong từng ca.

> Sinh một object journey và một fixture khớp dataset.schema.json cho mỗi tình huống được giao. Dùng địa điểm công cộng hoặc giả lập, giá VND và xe giả lập. Viết mục tiêu khách vào goal, mã tình huống vào scenarios, trạng thái đầu vào fixture.initial_state và lỗi chủ đích vào fixture.faults. Ghi tên trường và giá trị theo ví dụ. Với mỗi lượt, cho biết khách thực sự nói gì, thao tác gì, lời giải thích nếu agent hỏi lại, điều kiện quan sát được và mã lượt tiếp theo. Chọn lời khách tự nhiên bằng tiếng Việt. Gán expected_nlu khi có căn cứ. Ghi expected_tool_calls khi kiểm công cụ, kèm các tham số có thể đối soát. Ghi expected_outcome.booking_count kể cả khi bằng 0. Đối với ca đặt thành công, yêu cầu đúng một booking có mã, đúng phương án sau đồng ý. Ca từ chối cần 0 booking. Điền max_turns, toàn bộ metadata authoring và xuất các file JSON/JSONL UTF-8 theo mẫu. Để mode transcript khi chưa có WAV cho mọi nhánh có lời nói.

Intent gồm BOOK, FARE, LOOKUP, REBOOK, HANDOFF, CONTINUE và OTHER. Các slot chấm được gồm pickup_id, destination_id, vehicle_category (CAR hoặc MOTORBIKE) và vehicle_seats. Dùng ID địa điểm trong fixture, tách rõ điểm đón và điểm đến khi khách đổi ý. Đáp án vắng trường được bỏ qua, giá trị null biểu thị kỳ vọng trường đó trống.

Ví dụ trong starter, lượt `change-destination` dẫn tới `clarify-destination` khi quan sát `RECOVERY_PROMPT`. `next_by_reply` dùng tên reply_kind quan sát được. Đích null kết thúc, trường hợp thiếu ánh xạ đi tiếp theo thứ tự. Gắn giới hạn `max_turns` cho ca có nhánh. Muốn thêm audio, gắn `speech_case_id` hoặc WAV + SHA-256 cho mọi lượt SAY/VOICE_BUTTON_CONFIRM và ghi `audio_origin` (recorded, tts hoặc synthetic). Ghi model/phiên bản TTS vào mô tả nguồn trong sổ dữ liệu riêng.

## Duyệt và bàn giao

Dương và owner Voice kiểm ID fixture/xe/giá, từng điều kiện rẽ nhánh, tín hiệu đồng ý và kết quả cuối. Chạy coverage để đọc số ca cho từng tình huống, đặc biệt timeout sau ghi, retry gửi lặp và ca cần 0 booking. Điền các ô bằng 0 hoặc ghi rõ khoảng trống trước khi ký duyệt. Chỉ đặt human_reviewed trên các record đã đối chiếu. Đóng băng file, lưu fingerprint cùng revision dataset trước lần chạy đầu. Mỗi sửa đổi đáp án cần version mới và chạy lại cả cặp release. Driver giữ goal, expected_nlu, expected, expected_tool_calls và expected_outcome ở phía QA. Agent sản phẩm chỉ nhận input của khách và trạng thái sản phẩm được phép thấy.
