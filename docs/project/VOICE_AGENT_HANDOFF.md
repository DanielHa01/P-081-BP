# Bàn giao Voice AI và Agent

## Hệ thống hiện hành

AI voice trên production dùng Native LiveKit với ChunkFormer, VieNeu và AgentSession. LangGraph và công cụ nghiệp vụ chạy ở API. DeepSeek xử lý diễn giải và Map Judge, VietMap trả địa chỉ và tuyến, Jev xác minh consent đặt xe. Khi chuyển sang tổng đài viên, host thu hồi phiên AI; khách và nhân viên trao đổi bằng relay WebSocket sau khi chấp nhận lời mời.

Khi sửa thoại, kiểm riêng transport, giữ ngữ cảnh, xác nhận đặt xe và chuyển ca. Dùng DB và provider QA riêng. Xem [Voice contract](../contracts/voicecontract.md), [QA Native](LIVEKIT_SESSION_LOCAL.md), [QA relay](HUMAN_RELAY_QA.md) và [hồ sơ runtime](production-runtime.md). Các mục theo T2–T4 và các ca dưới đây ghi nhận từng lần bàn giao, không mô tả tình trạng hiện tại.


[Kiến trúc hiệu lực](../architecture/effective-production-architecture.md) · [Đánh giá Optimize V2](../../eval/reports/optimized-v2/README.md). Bản hợp nhất PCM/RTP chưa đạt cổng triển khai production. Kết quả QA và các giới hạn runtime được ghi trong hồ sơ kiến trúc.

Hồ Nguyễn Minh Sang phụ trách Voice AI, luồng đặt xe bằng thoại trên LangGraph, dữ liệu và bộ công cụ benchmark thoại, tối ưu độ trễ và truy vết luồng thoại. Sang phối hợp tích hợp voice vào giao diện cùng chủ frontend và trực tiếp thực hiện các đợt triển khai AWS/GCP, chuyển hạ tầng và xác minh phát hành có hồ sơ. Khanh phụ trách nghiệp vụ agent chung, QA sản phẩm và pilot. Quốc phụ trách nền tảng web/API và phối hợp CI/CD. [Phạm vi đóng góp](../../PROJECT_CONTEXT.md#phân-công-ai-engineer--hồ-nguyễn-minh-sang)

Tra danh sách ca và kết quả chính trong [bảng manifest và artifact theo từng bài đo](../../eval/BENCHMARKS.vi.md). Xem [phương pháp đánh giá](../../eval/EVALUATION-METHODOLOGY.vi.md) để đối chiếu cấu hình, mẫu số và các lượt bị loại trước khi so sánh.

Dataset Card của Optimize V2 được liên kết từ bảng đánh giá README. Mỗi card dẫn tới file JSON ghép đầu vào với đáp án, file kết quả và manifest kỹ thuật của bộ.

## T4 · Khôi phục phiên Native LiveKit và nhập tay

Heartbeat lỗi tạm thời thử lại trên lease hiện có. Khi cần nối lại media, client đóng media cũ rồi lấy snapshot mới của cùng cuộc gọi và xin generation mới với `previous_session_id`. Backend giữ nguyên bản nháp và revision, cấp audio epoch mới và đưa room cũ vào hàng dọn dẹp. Sau F5, khách bật mic để nối lại. Tab chỉ lưu UUID so sánh owner, còn RTC token nằm trong bộ nhớ. Phiên đã kết thúc hoặc bàn giao dùng trạng thái REST để dừng client. Việc tự nối lại có giới hạn và dừng khi owner đã đổi.

Graph Native cấp fallback qua owner đã xác thực cùng revision và audio epoch. Cổng WebSocket cho các thao tác khác giữ nguyên. Nếu mất sự kiện playback sau khi ngắt, thông báo trạng thái từ worker có thể nhận diện phản hồi mới trong cùng epoch. Chỉ đường PCM hữu hạn kiểm đủ khung và thời điểm phát thực mới gửi ACK. Playback đã dừng hoặc hoàn tất bị loại khi gói cũ đến muộn.

T4 được kiểm local với PostgreSQL và media fixture. Nghiệm thu qua trình duyệt và SFU thật cần kiểm F5, mất mạng, hai tab, mở nhập tay, chuyển nhân viên và mất cả hai sự kiện playback. Staging vẫn chạy T3 trong lúc chờ duyệt.

## T3 · Sự kiện ứng dụng và điều khiển Native LiveKit

Kênh `gsm08.events` chỉ gửi đến participant được cấp quyền. Adapter kiểm agent, SID và audio epoch trước khi chuyển caption, trạng thái, thông báo hay vòng đời phản hồi vào reducer. Cấu hình exact HTTPS origin của T1 vẫn quyết định quyền nhận caption. `server.state.updated` chỉ yêu cầu UI đọc lại REST projection. Khi media đóng, snapshot đúng cuộc gọi phân biệt phiên thoại đã kết thúc hoặc giao cho nhân viên với lỗi kết nối.

Waveform dùng mức tín hiệu mic cục bộ. Điều khiển **Bật âm thanh** mở lại playback trong phiên đang chạy. Offer bị autoplay chặn giữ buffer có giới hạn và chờ thao tác người dùng. Audio ACK vẫn cần đủ khung, đúng binding và đã phát qua thiết bị. Ngắt phản hồi dừng queue cục bộ và dùng lại lệnh interrupt theo response và epoch.

Phạm vi T3 là kiểm thử local. Nghiệm thu mic, RTP, autoplay và đồng bộ UI trên staging thực hiện sau khi duyệt triển khai. Reconnect, phục hồi phiên và nhập tay dự phòng thuộc T4.

## T2 · Chuyển từ Native LiveKit sang thoại nhân viên trên cùng cuộc gọi

Khi yêu cầu hỗ trợ, backend khóa hàng cuộc gọi, thu hồi owner LiveKit, tăng `audio_epoch` và đưa room cũ vào hàng dọn dẹp. Backend giữ owner đã thu hồi để chặn lệnh AI cũ và giữ thế hệ cho lần `RESUME_AGENT`.

Relay WebSocket dùng lời mời đã được khách chấp nhận và đúng cặp khách/nhân viên. Cấp và nhận ticket đều kiểm quyền, epoch và trạng thái owner. Lệnh thoại và dữ liệu chuyển tiếp vẫn phải qua kiểm tra quyền của relay. `RESUME_AGENT` cho phép cấp thế hệ LiveKit mới trên cùng cuộc gọi và giữ bản nháp. `END_CALL` chặn cả hai transport. Không đổi hợp đồng API hoặc giao diện.

Kiểm thử same-call, relay hai chiều và kết thúc quyền được chạy với PostgreSQL cô lập và LiveKit dispatch fixture. Nghiệm thu trình duyệt, RTP thực và thời gian đóng room SFU còn chờ triển khai staging được duyệt.

## Kiểm tra chuyển tổng đài trên PostgreSQL

Đã đưa bốn ca vào suite và chạy lại cả bảy trên code sản phẩm `e498350`, PostgreSQL Docker cô lập, 7 đạt và 0 bỏ qua. Từ gốc repo, đặt `GSM_TEST_DATABASE_URL` tới DB QA có thể tạo schema và `GSM_REQUIRE_POSTGRES_TESTS=1`, rồi dùng venv chạy `python -B -m pytest -q tests/test_api/test_gsm_postgres.py tests/test_api/test_gsm_phone_agent.py tests/test_api/test_gsm_maps_postgres.py -k "resume_handoff_preserves or end_while_waiting or explicit_transcript_request or claim_and_withdraw_race or operator_workspace_ownership or handoff_context_privacy"`.

> Tài liệu bắt đầu từ lần bàn giao ngày 22/11. Giữ nguyên môi trường và số đo của từng lần nghiệm thu bên dưới. Với ứng viên REST 1.15.0, dùng [Docker local](LOCAL_DOCKER.md), [chế độ phát hành](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg) và [kiểm relay hai người](HUMAN_RELAY_QA.md). Địa chỉ và tuyến hiện dùng [VietMap](vietmap/RUNBOOK.md).

> Tài liệu bắt đầu từ lần bàn giao ngày 22/11. Giữ nguyên môi trường và số đo của từng lần nghiệm thu bên dưới. Với ứng viên REST 1.16.0, dùng [Docker local](LOCAL_DOCKER.md), [chế độ phát hành](otp-auth/RUNBOOK.md#phát-hành-lên-g08vaduckdnsorg) và [kiểm relay hai người](HUMAN_RELAY_QA.md). Địa chỉ và tuyến hiện dùng [VietMap](vietmap/RUNBOOK.md).

Nền web desktop và REST 1.6.0 được bàn giao trên nhánh `Quoosc`. Mốc mã chạy nghiệm thu là `3a696d8`. MVP kết thúc khi khách đồng ý, backend ghi booking và trả mã chuyến. Một người phụ trách Voice và Agent Flow, gồm kết nối, âm thanh, agent, tool và consent. Người còn lại phụ trách frontend và backend dùng chung.

| Thành phần | Điều nhóm có thể dùng ngay | Điều còn phải nghiệm thu |
|---|---|---|
| Đội xe | PostgreSQL chứa **xe mô phỏng do dự án cấp**. Backend lọc xe rảnh theo vùng, loại xe và tầm chạy đủ cho đường tới đón + hành trình + dự phòng. Booking phân bổ xe trong giao dịch. | Chưa có dữ liệu vận hành, GPS đội xe, pin thời gian thực hay kết nối điều phối của Xanh SM. Giá và ETA đội xe dùng dữ liệu dự án. |
| Bản đồ | Voice và nhập tay dùng VietMap. Graph đặt xe thoại đánh giá gợi ý trước khi xác minh với Place và cập nhật tuyến. FE dùng geometry VietMap do backend cấp theo loại xe. | Môi trường đồng đội cần key server và key tile/style riêng. |
| Số điện thoại | FE gửi và xác minh OTP qua FastAPI, Firebase Auth Emulator cấp mã thử, BE phát phiên đăng nhập. | SMS đến SIM thật còn chờ người phụ trách frontend và backend dùng chung cấu hình Firebase Phone Auth, reCAPTCHA, hạn mức gửi và kiểm trên thiết bị thật. |
| Voice và Agent | FE có adapter mic/WS, BE có ticket theo phiên, snapshot, revision và thao tác đặt xe có idempotency. | Người phụ trách Voice và Agent Flow nối WSS, mic/loa thật, STT/TTS tiếng Việt, ngắt lời và relay. Cùng phạm vi này gồm nối final turn với tool, trình bày đúng báo giá, ghi nhận đồng ý và đọc mã trả về. |

## Khởi động trên máy đồng đội · cấu hình của lần bàn giao

1. Checkout nhánh `Quoosc`, ghi lại `git rev-parse HEAD`. Dùng Python 3.11, Node theo `frontend/package.json`, chạy `pip install -r requirements.txt`, `npm --prefix frontend ci`. Trong thư mục frontend, cài Chromium bằng `npx playwright install chromium`.
2. Tạo `.env` ở root từ `.env.example`, tạo `frontend/.env.local` từ `frontend/.env.example`. Nhận giá trị cần thiết qua kênh riêng của nhóm. Root cấu hình PostgreSQL, JWT, `GSM_PHONE_AUTH_MODE=EMULATOR`, Firebase project demo, `GSM_MAP_PROVIDER=VIETMAP` và `VIETMAP_API_KEY`. FE cấu hình `VITE_API_BASE_URL` và `VITE_VIETMAP_TILEMAP_KEY`. Xem [bảng môi trường và OTP](backend-catalog/INTEGRATION.md) và [runbook VietMap](vietmap/RUNBOOK.md).
3. Bật PostgreSQL local và Auth Emulator 9099. Trong venv chạy `python -m src.gsm.db migrate`, `python -m src.gsm.db seed`, rồi `python -m scripts.gsm_integration.prepare_fleet`. Lệnh cuối bổ sung xe QA mới tới mức bốn xe rảnh đủ tuyến mẫu 17 km cho mỗi loại. Có thể chạy lại sau các buổi demo. Xe đã phân bổ và lịch sử booking vẫn truy được.
4. Chạy `python -m uvicorn src.main:app --host 127.0.0.1 --port 58085`; đặt FE trỏ `http://127.0.0.1:58085`. Chạy `npm --prefix frontend run dev:live -- --host 127.0.0.1 --port 5173`. Kiểm `GET /ready`, mở `/login`, lấy mã từ emulator, vào `/customer/call`. Cặp cổng này là lựa chọn local, hai phía phải khớp.

VoiceHost dùng `DEEPSEEK_API_KEY` phía API khi bật `VOICE_FIRST` và cấu hình WebSocket. DeepSeek Flash xử lý hiểu câu, kiểm ứng viên VietMap và kiểm xác nhận đặt xe. Google ADC tiếp tục cấp quyền nhận dạng và tổng hợp giọng nói. [Cấu hình demo Docker](../../compose.mvp.yml).

## Các ca xác nhận trước khi nối thoại

- Checkout nghiệm thu dùng `npm ci` từ lockfile. `npm run check` đạt typecheck, lint, 122 test và build. Vite còn cảnh báo kích thước bundle. Suite `pilot-fixture` chạy cả 10 kịch bản, 0 kịch bản lỗi.
- `python -m pytest -q tests/test_api` đạt 103 ca với PostgreSQL QA. Trong frontend, `npx playwright test -c playwright.voice.config.ts --workers=1` đạt 3 ca với mic giả và WebSocket loopback. Các phép thử này chỉ xác nhận adapter và vòng đời phiên thoại. Bước kiểm STT/TTS và relay thật thuộc phạm vi Voice và Agent Flow.
- **Đặt xe với provider thật.** Checkout sạch chạy Chromium → FE → FastAPI → PostgreSQL. OTP emulator xác minh thành công. Từ Đường Hải Đăng đến cổng Đại học VinUni, Mapbox trả 955 m và Valhalla trả 951 m. Báo giá có cả ô tô và xe máy. Chọn xe rồi xác nhận trả `201 CONFIRMED`. Mã trên UI khớp khi đọc lại booking.
- **Hai vai trò và tình huống lỗi.** Chạy chế độ `pilot-fixture` theo [hướng dẫn QA](../../scripts/gsm_integration/README.md). Harness tạo DB mới, migrate/seed và đăng nhập hai tài khoản dev riêng. Mapbox/Valhalla dùng HTTP fixture trong suite này. Kiểm khách vào hàng chờ, nhân viên nhận đúng ca và ngữ cảnh, sửa hai điểm, khách xác nhận giá mới. Có ca hết xe, giá hết hạn và mất phản hồi sau commit.
- **Phạm vi tổng đài viên.** MVP có chờ, nhận, rút, xử lý và kết thúc ca. Danh sách ca của tôi sau đăng nhập lại, thống kê toàn hàng chờ, vị trí/ETA trong hàng chờ và ghi chú nội bộ thuộc [backlog H1/O1/O2](backend.md#backlog-backend).

## Điểm nối Voice và Agent Flow

- Đường thoại dùng [hợp đồng voice](../contracts/voicecontract.md), [adapter trình duyệt](../../frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts) và [ticket backend](../../src/gsm/tickets.py). Đặt `GSM_VOICE_WS_URL` và `VITE_VOICE_WS_ORIGIN` theo gateway triển khai. Secret dịch vụ chỉ thuộc phía server. Kiểm reconnect, hủy audio epoch cũ, chuyển sang người thật và phục hồi phiên.
- Agent dùng [tool theo final turn](../../src/gsm/agent_tools.py) và [hợp đồng REST](../contracts/apicontract.md). Dùng cùng call, revision, báo giá và confirmation với thao tác nút. Backend quyết định cước, pin và phân bổ xe. Chỉ công bố đặt thành công khi có mã do backend trả. Nếu mất phản hồi, đối soát cùng yêu cầu trước khi thử lại.
- Lượt nghiệm thu chung tiếp theo dùng mic thật: khách nói hai địa chỉ → nghe và sửa địa chỉ → nghe giá đúng loại xe → đồng ý → nghe mã → tra lại cùng mã. Thử thêm ngắt lời, chuyển nhập tay giữa phiên và chuyển tổng đài viên kèm ngữ cảnh. Đối chiếu một booking cho mỗi lần đồng ý.

## Quy trình review và QA Voice

- Owner Voice điều phối contract, tích hợp, nghiệm thu và các lượt QA live. Ghi quyết định, phạm vi, tiêu chí nghiệm thu và điều kiện bỏ đường cũ trong spec hoặc plan của thay đổi. Xác minh consumer và đường chạy trước khi bỏ hành vi cũ.
- Khi chia việc, ghi mục tiêu, SHA, file được giao, điều kiện cần giữ và phép kiểm. Dùng một người sửa mỗi file và worktree riêng cho các chỉnh sửa song song.
- Dùng reviewer độc lập với người triển khai. Review trên snapshot chỉ đọc hoặc diff có SHA. Chia sẻ bằng chứng đã lọc và giữ credential, dữ liệu riêng cùng quyền chạy live trong phạm vi QA. Ghi bằng chứng cho từng blocker và kiểm lại các thay đổi ảnh hưởng kết luận.
- Dùng [runner replay](../../eval/voice/README.md) với DB QA riêng và hạn mức provider đã duyệt. Dùng transcript để khoanh vùng và WAV để kiểm tích hợp âm thanh. Giữ trace gốc, đối chiếu kết quả với manifest, consent và giao dịch trước khi chốt.
- Khi vượt giới hạn lượt sửa hoặc thời gian đã chốt trong plan, phân loại lỗi và ghi bằng chứng còn thiếu. Đưa thay đổi hợp đồng, rủi ro giao dịch hoặc ngân sách vượt phạm vi về owner tương ứng.

## G5 · Relay thoại hỗ trợ hai chiều

- Hai socket dùng ticket một lần gắn với khách, nhân viên đã nhận ca, audio epoch và lời mời đã được khách chấp nhận. Khi peer rời phiên, host bỏ trạng thái lượt và browser dừng thu/phát. Ghép lại cấp generation mới.
- Kiểm PostgreSQL riêng qua `python -m pytest -q tests/test_api/test_human_relay_postgres.py`. Bật `GSM_HUMAN_RELAY_BROWSER_TEST=1` sau khi chạy `npm --prefix frontend ci` và cài Chromium. Harness dùng Vite proxy nội bộ, API và VoiceHost thật với hai Chromium context và nguồn mic Web Audio 400 Hz/800 Hz. Mỗi browser phát tín hiệu của đầu bên kia hơn một giây. Sau khi resolve qua REST, cả hai dừng nhận PCM.
- Profile [Human Relay QA](HUMAN_RELAY_QA.md) chạy riêng với `GSM_HUMAN_RELAY_QA=1`, `NONVOICE_PILOT` và một worker. Profile không gọi Google/DeepSeek. Host giới hạn nhận 32 phòng nhằm chừa kết nối PostgreSQL cho các tác vụ khác. Phép thử Chromium kiểm một phòng. Đọc [relay và stream ticket](../contracts/voicecontract.md#relay-hỗ-trợ-hai-chiều) và [harness PostgreSQL](../../tests/test_api/test_human_relay_postgres.py) khi tích hợp.
