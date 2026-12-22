# Chạy host thoại và workflow đặt xe

Host WebSocket chạy cùng FastAPI với REST và kho ticket dùng một lần. Luồng dùng Google STT V2 → DeepSeek Flash → LangGraph và nghiệp vụ GSM → PostgreSQL → Google TTS. Giá, quyền, proof và mã chuyến đến từ backend. Bắt đầu với [Docker local](../project/LOCAL_DOCKER.md) hoặc [chạy riêng FastAPI và Vite](../project/RUN_LOCAL.md#bật-voice). Tài liệu này ghi thêm cách chạy trace và các mốc tích hợp trước đây. [Hợp đồng voice](../contracts/voicecontract.md)

> Từ PR #35 (24/11/2026), địa chỉ và tuyến của voice đi qua adapter VietMap như web. Đoạn dưới ghi lại lần tích hợp trên REST 1.6.0.

Nhánh `feature/voice-agent-flow` tích hợp `origin/main@2c45864` (PR #29). REST 1.6.0 dùng Mapbox Search Box cho địa chỉ, Mapbox Directions cho ô tô và Valhalla cho xe máy. Hình học tuyến dùng GeoJSON. Backend chạy job dọn dữ liệu Mapbox tạm thời cùng vòng đời FastAPI. Voice dùng wire 1.0. Xem [hợp đồng REST](../contracts/apicontract.md).

## Chạy tại máy phát triển

1. Tạo môi trường Python cô lập, cài `requirements.txt` và `eval/voice/requirements.txt`. Chuẩn bị PostgreSQL test, migration và seed theo hướng dẫn backend.
2. Đặt `GSM_MANUAL_INPUT_POLICY=VOICE_FIRST` và `GSM_VOICE_WS_URL` trỏ đến `/api/v1/voice-stream` ở cùng tiến trình FastAPI. Dùng đúng origin của frontend trong `CORS_ORIGINS`. Chạy một worker để nơi cấp và dùng ticket chia sẻ cùng kho. Với uvicorn, cấu hình `--ws-max-size 4096 --ws-max-queue 16` cho khung wire.
3. Trước khi khởi động API với `VOICE_FIRST` và WebSocket, cấp `DEEPSEEK_API_KEY` cho tiến trình backend, cùng Google ADC và các cap Google. Với profile local đã duyệt xử lý giọng ở Mỹ, đặt `GOOGLE_STT_MODEL=chirp_3` và `GOOGLE_STT_LOCATION=us`. Mặc định ứng dụng dùng `chirp_2` ở `asia-southeast1`. Cả hai cấu hình dùng `vi-VN`. `GSM_VOICE_USAGE_DIR` trỏ tới thư mục dữ liệu bền vững cho `voice-booking/google-usage.jsonl` và `deepseek-nlu-usage.jsonl`. Replay lịch sử chọn Groq riêng với `GROQ_API_KEY` và `nlu-trial-usage.jsonl`. Các lượt kiểm tra offline dùng fixture provider.
4. Chạy frontend đặt xe với `VITE_VOICE_TURN_TAKING=1`. Khách bật mic một lần, chờ “Mời bác trả lời xác nhận” khi xác nhận tuyến hoặc đặt chuyến, rồi nói và dừng. VAD tự chốt lượt sau khoảng lặng. Nút “Tắt mic” dừng thu. Giá trị `0` dành cho client cần chế độ kết thúc lượt bằng tay. `GSM_VOICE_AUTO_BARGE_IN=1` bật ngắt lời tự động ở host. Mặc định, nút ngắt thủ công theo wire 1.0 vẫn khả dụng. Kiểm tiếng vọng và nói chồng bằng micro/loa trước khi bật ngắt lời tự động cho người dùng.

Khi đóng gói bằng [Dockerfile](../../Dockerfile), tùy chọn build `GSM_INCLUDE_VOICE=1` cài dependency audio. Mount thư mục ghi được qua `GSM_VOICE_USAGE_DIR` để ledger tồn tại qua lần khởi động tiếp theo. [Profile pilot](../../compose.pilot.yml) hiện bật `NONVOICE_PILOT`; môi trường thoại cần cấu hình `VOICE_FIRST` cùng tiến trình cấp ticket. Dùng [profile web VietMap](../project/vietmap/RUNBOOK.md) và cấu hình `VITE_VIETMAP_TILEMAP_KEY` ở môi trường trình diễn bản đồ. Readiness backend chỉ báo sự hiện diện của cấu hình provider.

## Trace cuộc gọi trên máy phát triển

Bật `GSM_VOICE_TRACE=1` trong môi trường của tiến trình backend trước khi chạy. Profile trace local dùng UI `127.0.0.1:5175`, API `127.0.0.1:8004` và ghi vào `.venv/voice-turn-trace/backend.err.log`. Đăng nhập qua `/dev/login` bằng tài khoản CUSTOMER local, bắt đầu cuộc gọi và bật mic. Profile tích hợp ở `5174` dùng tiến trình backend cũ.

Từ root repo, mở một PowerShell riêng và chạy:

```powershell
.\.venv\Scripts\python.exe scripts\voice_trace.py --follow
```

Dùng `--call` với prefix từ cột `call=` để lọc một phiên. Bỏ `--follow` để đọc log hiện có. Với backend chạy từ launcher khác, thêm `--log` và đường dẫn log backend. Trình đọc chỉ lấy dòng trace, in ID phiên/lượt/phản hồi rút gọn, thời gian STT, Groq, tool, bản đồ, TTS, mốc khung đầu và nhánh agent. `repeated=True` đánh dấu cùng loại câu làm rõ ở cùng revision. Trace giữ số đếm và mã cố định. Transcript, địa chỉ, truy vấn và audio giữ ngoài trace.

Trên lượt có mốc kết thúc lời nói, `voice.endpoint.* wait_ms` là thời gian chờ theo số mẫu đến khi phát hiện kết lượt. `endpoint_to_first_chunk_ms` bắt đầu từ quyết định kết lượt và dừng khi server gửi khung PCM đầu tiên. Thời điểm trình duyệt lên lịch phát và tiếng từ loa cần đo riêng. Các span như `voice.graph` đã bao gồm Groq và tool. Dùng các span con để phân rã tổng thời gian.

`voice.playback.ack` là ACK đã được host chấp nhận. Các mốc `voice.cancel.*` cho biết phản hồi bị hủy. `client_requested=True` nghĩa là browser yêu cầu ngắt, bao gồm trường hợp bộ giám sát phát audio gửi yêu cầu.

Trang [trace local](http://127.0.0.1:8005/local-voice-inspector) hiển thị các lượt của hai màn gọi 5176 và 5177. Bản local tự thu ngay khi cuộc gọi chạy. Chọn phiên, mở lượt để xem transcript, state trước NLU, intent/action và JSON, mốc mới nhất ở trên. Mỗi backend giữ tối đa 2.000 mốc trong RAM, gồm các lượt đã kết thúc. Transcript cũ chỉ xem được khi còn trong bộ đệm. Dữ liệu nhập lại từ log chỉ có số đo.

Để cập nhật các tiến trình demo Windows đang chạy, từ root P-081 dùng `.\.venv\Scripts\python.exe scripts\restart_local_voice_inspector.py` trong tài khoản đã mở demo. Lệnh giữ số đo cũ, bỏ qua backend đang có cuộc gọi và có thể chạy lại sau khi kết thúc cuộc gọi.

Bản kiểm thử xác nhận đặt chuyến dùng màn gọi `http://127.0.0.1:5177/customer/call`. Khi giao diện chuẩn bị một xác nhận mới và voice đang kết nối, host đọc tóm tắt hiện hành một lần. Graph vẫn yêu cầu lượt đồng ý rõ ràng sau ACK AUDIO hợp lệ. Tín hiệu mic bắt đầu trước khung PCM đầu không ngắt phản hồi đang tổng hợp. Ngắt thủ công hoặc nói đè sau khi host bắt đầu gửi audio vẫn được xử lý.

Câu đọc được dựng từ điểm đón và điểm đến đã chốt, người đi, dịch vụ đã chọn và số tiền của xác nhận. Hai địa danh khác nhau trong cùng thành phố có thể bỏ phần hành chính trùng và mã bưu chính. Số nhà, tên đường và chi tiết cần phân biệt vẫn được đọc. Báo giá đọc số tiền bằng chữ và nêu giá thử nghiệm hoặc giá tham khảo theo từng lựa chọn. Cùng một binding kiểm ACK AUDIO và lượt đồng ý cho xác nhận hiện hành. Màn hình hiển thị `summary_text` đã lưu với `summary_hash` gốc, kể cả khi mở lại xác nhận cũ.

## Kiểm chứng với fixture

- `python -m pytest tests/test_api/test_gsm_phone_agent.py -k bound_agent_quote_then_consent_and_history -q` đối chiếu giao dịch nền.
- `python -m pytest tests/test_api/test_voice_booking_graph.py tests/test_api/test_voice_host.py tests/test_api/test_voice_host_postgres.py -q` chạy đường transcript, handshake và giao dịch. Ca PostgreSQL cần `GSM_TEST_DATABASE_URL` trỏ tới database test cô lập. Các ca tích hợp dùng provider doubles; không tiêu quota.
- Từ `frontend/`, `npm run test:e2e -- -c playwright.voice.config.ts wire.spec.ts` kiểm tra lifecycle browser. Bài này dùng WS peer kiểm thử. Xem [hướng dẫn frontend](../../frontend/README.md) cho cấu hình Node và kiểm tra tĩnh.
- Với Chrome, Playwright và PostgreSQL test đã sẵn sàng, đặt `GSM_VOICE_BROWSER_TEST=1` rồi chạy `python -m pytest tests/test_api/test_voice_host_postgres.py -k browser -q`. Ca này chạy frontend thật với REST, WebSocket và PostgreSQL, nạp tín hiệu tổng hợp vào AudioWorklet và thay STT/Groq/TTS/map bằng doubles. [Kịch bản trình duyệt](../../frontend/tests/voice/real-peer-check.mjs).

Trên nền `877e739`, 18 ca scoped đạt, gồm cuộc gọi Chrome qua socket thật, REST 1.5.0, PostgreSQL và HTTP doubles ở ranh giới Mapbox/Valhalla. Ca trình duyệt hủy hai phản hồi, đổi điểm đón sang Tràng Tiền và xác minh không có receipt cho hai phản hồi cũ. Sau khi nghe hết bản tóm tắt hiện hành, khách tạo đúng một chuyến `CONFIRMED` với điểm đón từ Mapbox và tuyến xe máy từ fixture Valhalla. Mã trên UI trùng đầu vào TTS và record PostgreSQL. Transcript gốc dùng trong bộ nhớ để xử lý lượt. Journal và sự kiện final hiển thị nội dung đã che.

Host sở hữu cuộc gọi của khách và có thể đưa yêu cầu vào hàng chờ hỗ trợ. Cần kiểm riêng relay giữa khách và operator trước khi công bố bàn giao thoại hai chiều. Nghiệm thu cuối cần bản triển khai HTTPS/WSS, micro/loa thật, Google/Groq trong quota được cấp và hai chuyến kiểm chứng Mapbox/Valhalla với đúng option, mã UI/TTS và record PostgreSQL.
