# Kiểm thử thoại giữa khách và tổng đài viên

Production dùng relay WebSocket cho khách và tổng đài viên khi phiên đã được bàn giao. Profile bên dưới kiểm kênh này độc lập với AI LiveKit. [Hợp đồng Voice](../contracts/voicecontract.md#relay-hỗ-trợ-hai-chiều).

Profile này chạy web GSM-08, FastAPI, PostgreSQL và chuyển tiếp âm thanh trực tiếp trong một tiến trình. Dùng hai tài khoản QA được seed và phiên web cookie hiện có. Profile dùng `NONVOICE_PILOT`, không nạp STT, TTS, VAD model, LLM hoặc nhà cung cấp bản đồ và không gửi email/SMS. Chỉ dùng lời thoại và dữ liệu thử nghiệm.

## Khởi chạy trên máy QA

1. Chọn một cổng loopback rảnh, mặc định `5195`. Tạo một file env **riêng ngoài repository**. Các mật khẩu phải khác nhau, mật khẩu đăng nhập dài từ 8 đến 128 ký tự. Chọn các giá trị ngẫu nhiên, không dùng bí mật của môi trường đang chạy.
2. Đặt các biến sau trong file đó. Đối với giá trị PostgreSQL chỉ cần sinh hex để tránh các ký tự bị Compose diễn giải.

```dotenv
GSM_QA_PORT=5195
GSM_QA_PG_PASSWORD=<random hex>
GSM_QA_JWT_SECRET=<at least 32 random bytes written as hex>
GSM_QA_CUSTOMER_PASSWORD=<private QA customer password>
GSM_QA_OPERATOR_PASSWORD=<private QA operator password>
```

3. Từ root của repo, dùng tên project dành riêng cho lần QA. Các cổng API và PostgreSQL chỉ tồn tại trong mạng Compose. Chỉ web bind tới loopback của máy QA.

```bash
docker compose --env-file /private/human-relay-qa.env -p gsm08-human-relay-qa -f compose.human-relay-qa.yml up --build -d --wait
curl --fail http://127.0.0.1:5195/ready
```

Kỳ vọng `status=ready`, `human_relay_qa=true`, `human_audio_available=true`, `ai_voice_available=false`, `web_session_ready=true` và `phone_auth_mode=DISABLED`. Service `init` chạy migration rồi seed hai tài khoản phát triển. Seed giữ mật khẩu cũ khi chạy lại trên cùng volume. Nếu cần đặt mật khẩu mới cho lần QA khác, dùng tên Compose project mới.

## Hai trình duyệt hoặc hai máy tính

- Dùng hai hồ sơ trình duyệt riêng, để phiên khách và phiên tổng đài viên có cookie riêng. Trên mỗi hồ sơ mở **http://127.0.0.1:5195/dev/login**. Dùng đúng địa chỉ và cổng cấu hình trong Compose.
- Nếu máy thứ hai có quyền SSH tới máy QA, mở tunnel từ máy thứ hai với cùng cổng rồi nhập **cùng URL trên trình duyệt của máy thứ hai**. Ví dụ `ssh -N -L 5195:127.0.0.1:5195 qa-user@qa-host`. Cả hai trình duyệt vẫn dùng loopback và WebSocket chung origin.
- Nếu dùng trình duyệt qua mạng trực tiếp, browser cần một origin **HTTPS có chứng chỉ được tin cậy** và endpoint cùng origin **WSS**. HTTP qua IP LAN thông thường không cấp microphone. Profile Compose trên chỉ phục vụ loopback. Một cấu hình QA có proxy TLS riêng phải giữ đúng origin trong `CORS_ORIGINS`, `GSM_WEB_SESSION_ORIGINS`, `GSM_VOICE_WS_URL` và `VITE_VOICE_WS_ORIGIN`, chuyển `Upgrade` cho WebSocket và chuyển giao thức HTTPS qua proxy được API tin cậy để cookie bảo mật hoạt động. Giữ Vite dev trong mạng QA riêng.

## Kiểm tra thủ công

1. Khách đăng nhập bằng `customer@relay.example.test` và mật khẩu QA tương ứng. Tổng đài viên dùng `operator@relay.example.test` và mật khẩu QA tương ứng. Dùng tai nghe trên cả hai máy hoặc để hai máy đủ xa.
2. Trước khi chấp nhận lời mời, khách chọn **Gặp nhân viên**. Tổng đài viên mở hàng chờ, chọn ca, tiếp nhận và gửi lời mời cuộc gọi theo điều khiển trên màn hình. Xác nhận các bước chờ và lời mời chưa bật microphone.
3. Khách chọn **Chấp nhận**, rồi chọn **Kết nối cuộc gọi hỗ trợ**. Tổng đài viên chọn **Bật microphone** khi điều khiển được bật. Mỗi bên chọn **Cho phép** khi trình duyệt hỏi và bật mic nếu mic đang tắt. Nếu bị chặn, kiểm tra Quyền trang web, thiết bị đầu vào và `window.isSecureContext`, rồi kết nối lại.
4. Nói lần lượt một câu thử ngắn không có dữ liệu cá nhân. Mỗi bên xác nhận nghe đúng đầu kia. Tắt mic một bên và xác nhận chỉ bên đó ngừng phát. Bật lại, nói thêm một câu và kết thúc ca. Xác nhận microphone tắt và không tiếp tục nhận audio sau khi kết thúc.
5. Lặp lại với một lời mời bị **Từ chối** và kiểm tra hai đầu không mở được cuộc gọi hoặc thu âm. Chỉ ghi kết quả có nghe được hay không và trạng thái phiên. Giữ mật khẩu, phiên, vị trí chính xác và audio ngoài báo cáo.

## Kiểm tra tự động bằng Chromium

Trước khi thử nghe với người thật, có thể chạy kiểm thử Chromium đầu-cuối với mic tổng hợp. Từ root repo sau khi đã cài dependency frontend và browser Chromium của Playwright, chạy lệnh dưới trên project QA riêng.

```bash
node scripts/gsm_integration/human-relay-qa.cjs /private/human-relay-qa.env
```

Test mở hai trình duyệt riêng, tạo ca của chính lần chạy, kiểm tra từ chối, tải lại trang, mời lại, đồng ý, chuyển âm thanh hai chiều, tắt/bật mic và kết thúc. Báo cáo chỉ lưu trạng thái kỹ thuật. Bài kiểm tra bằng tai nghe ở trên xác nhận chất lượng âm thanh với phần cứng thật.

### Kiểm cùng bản Docker ở cổng 8080

Tạo file env riêng ngoài repo có `GSM_QA_CUSTOMER_PHONE` và `GSM_QA_OPERATOR_PHONE`, gồm hai số QA riêng trong dải mẫu `090000xxxx`. Bản 8080 phải báo `EMULATOR` và bật thoại người với người. Bộ chạy vào `/login`, lấy mã của đúng số thử từ Emulator, tách cookie theo browser và dùng `Retry-After` cho cooldown ngắn. Hạn mức theo giờ báo lỗi và dừng.

```powershell
node scripts/gsm_integration/human-relay-qa.cjs --local <file-env-QA-riêng>
```

Lần đầu có thể thêm `--provision-operator` để nâng quyền đúng danh tính QA vừa tạo. Phiên khách cũ bị thu hồi và bộ chạy đăng nhập lại sau mốc được gửi mã. Thêm `--book` để chạy GPS mô phỏng, tra địa chỉ và tuyến thật qua VietMap rồi tạo một chuyến điều phối mô phỏng trong lịch sử QA trên 8080. Quyền chọn chế độ này dành cho người chủ động kiểm trên database local có đội xe thử. `GSM_RELAY_QA_OUTPUT` lưu bốn ảnh O2 ở thư mục được chỉ định.

Để kiểm luồng PCM khi giao diện bận, đặt `GSM_RELAY_QA_DUPLEX_SECONDS` từ 30 đến 60 và thêm `--stress-ui`. Kịch bản chặn luân phiên luồng giao diện của khách và tổng đài viên 750 ms trong khi luồng AudioWorklet tiếp tục thu. Kịch bản kiểm số khung gửi và nhận ở cả hai đầu, đỉnh số khung gửi trong 100 ms, và mọi mã đóng 1008 trước khi gửi yêu cầu kết thúc ca. Kịch bản gây ngắt mạng bằng mã 4000. Sau khi kết thúc ca, mã 1008 do thu hồi quyền tham gia được chấp nhận.

```powershell
$env:GSM_RELAY_QA_DUPLEX_SECONDS = '60'
node scripts/gsm_integration/human-relay-qa.cjs --local --stress-ui <file-env-QA-riêng>
```

## Tắt project QA

```bash
docker compose --env-file /private/human-relay-qa.env -p gsm08-human-relay-qa -f compose.human-relay-qa.yml down
```

Lệnh giữ volume QA khi cần kiểm thử lại. Kiểm tra đúng tên project trước khi dùng tùy chọn `--volumes` để xóa dữ liệu QA sau khi hoàn thành.
