# Chạy journey qua backend GSM-08 trên QA

Driver khởi động checkout sản phẩm trên một cổng loopback, mở một call LIVE, chạy từng lời khách qua cùng WebSocket và đối soát giao dịch bằng PostgreSQL. Mode transcript thay STT bằng lời khách đã cung cấp và phát PCM mô phỏng. Mode audio gửi WAV theo khung 20 ms, dùng Google STT/TTS thật rồi phát PCM trả về qua thiết bị PortAudio trên máy QA. Client QA đệm toàn bộ câu trước khi phát. Dùng cùng client và thiết bị cho baseline và candidate. Phép đo này thuộc client QA, không đo thời gian phát trên React hoặc trình duyệt.

## Chuẩn bị

Dùng môi trường Python của backend đã cài requirements của checkout, dependency voice và WebSocket theo hướng dẫn replay. Cài thêm `python -m pip install sounddevice` trên máy phát audio. Linux cần thư viện hệ thống PortAudio. Preflight kiểm khả năng mở đầu ra 16 kHz mono. Phiên QA cần quyền sử dụng model Silero của sản phẩm. [Replay hiện có](../voice/README.md)

Owner QA cấp các biến sau trong môi trường riêng.

| Biến | Giá trị |
|---|---|
| `GSM_RELEASE_PRODUCT_CHECKOUT` | Đường dẫn tuyệt đối đến checkout sạch của bản sản phẩm cần đo |
| `GSM_RELEASE_QA_ENVIRONMENT` | ID môi trường cô lập trong kế hoạch |
| `GSM_RELEASE_GOOGLE_QA_PROJECT` | Project Google được cấp ngân sách, trùng `GOOGLE_CLOUD_PROJECT` và quota project nếu có |
| `GSM_VOICE_EVAL_QA_DB_DSN` | PostgreSQL URL loopback, tên DB `gsm08_eval_template_*`, không có query string, role có quyền CREATEDB |
| `GSM_SEED_CUSTOMER_EMAIL`, `GSM_SEED_CUSTOMER_PASSWORD` | Tài khoản khách mô phỏng của template |
| `GSM_SEED_OPERATOR_EMAIL`, `GSM_SEED_OPERATOR_PASSWORD` | Tài khoản seed cần cho bước tiếp nhận ca |
| Cấu hình backend | JWT, ADC Google, DeepSeek, VietMap, Google STT/TTS và giới hạn provider theo checkout |
| `GSM_RELEASE_PRICE_CARD` | Tùy chọn, đường dẫn JSON nội bộ có đơn giá USD và phiên bản |

Trên DB template mới, trống, thuộc quyền QA, thiết lập `DATABASE_URL` bằng DSN template, chạy `python -m src.gsm.db migrate` rồi `python -m src.gsm.db seed` từ checkout sản phẩm. Template phải có đúng kiểu dispatch SIMULATED, không có call cũ và không có phiên PostgreSQL khác đang kết nối khi tạo bản sao. Ghim cùng một snapshot template cho các mode và các release. Driver kiểm hash đội xe, chính sách giá và catalog dịch vụ ở preflight và trên từng bản sao.

## Dataset mẫu có thể chạy

Chuẩn bị WAV thật được phép sử dụng, 16-bit PCM mono/stereo trong khoảng 8–48 kHz, tối đa 60 giây/lượt. Với mẫu đặt xe, dùng phòng yên tĩnh và đọc bốn lời khách của case `happy-path`. Tệp có tên `01-tuyen.wav`, `02-xac-nhan-tuyen.wav`, `03-chon-xe.wav`, `04-dong-y-dat.wav`. [Lời khách và tên tệp](../voice/replay-scenarios.json)

Người gán nhãn xác minh hai ghim công cộng Ga Hà Nội và Sân bay Quốc tế Nội Bài trên hệ thống QA **trước benchmark**, ghi `place_ref` bền vững trong địa chỉ REST. Chuyển prefix `vietmap:sha256:` thành `vietmap-`, giữ đủ 64 ký tự hash. Điền hai ID và mốc ms thực đọc từ từng WAV vào `annotations.json`. Bốn khóa trong `segments_ms` theo thứ tự các WAV là `route`, `route-confirmation`, `vehicle`, `booking-consent`. Mỗi giá trị là danh sách cặp [bắt đầu, kết thúc] cho những đoạn có giọng nói. Ví dụ cấu trúc sau cần thay toàn bộ ID và số bằng nhãn đã kiểm.

```json
{
  "pickup_id": "vietmap-<hash-ga>",
  "destination_id": "vietmap-<hash-san-bay>",
  "segments_ms": {
    "route": [[260, 3650]],
    "route-confirmation": [[160, 690]],
    "vehicle": [[130, 1470]],
    "booking-consent": [[140, 1880]]
  }
}
```

Chạy từ checkout harness. Dùng một thư mục dataset mới ngoài repo và giữ nguyên cho cả hai release. `$private` là thư mục dữ liệu QA có ACL riêng đã được cấp.

```powershell
python -m eval.release.qa_journey_sample --output "$private/booking-data" --booking-wavs "$private/recordings" --annotations "$private/annotations.json"
python -m eval.release validate-dataset --manifest "$private/booking-data/manifest.json"
```

Sample tạo `booking-happy` ở cả hai mode, 4 clip để đo riêng bằng direct STT, đáp án tuyến, loại xe và kết quả giao dịch. Để dùng mẫu nhận ca `operator-claim`, thu câu “Cho tôi gặp tổng đài viên để được hỗ trợ.” rồi truyền mốc lời nói thực tế.

```powershell
python -m eval.release.qa_journey_sample --output "$private/handoff-data" --wav "$private/operator.wav" --start-ms $startMs --end-ms $endMs
```

## Preflight và batch

```powershell
$driver = "eval/release/qa_journey.py"
$probe = @{action="preflight";environment=$env:GSM_RELEASE_QA_ENVIRONMENT} | ConvertTo-Json -Compress
$actual = ($probe | python $driver) | ConvertFrom-Json
$actual | ConvertTo-Json -Depth 10
python -m eval.release fingerprint --driver $driver
```

Sao chép `runtime` vào `release.builds`, SHA của backend vào `release.git_sha`, `provider_profile` và `qa_conditions` vào plan. Ghim fingerprint làm `harness`. Mỗi hàng partition khai báo một cặp `booking-happy` / mode, `browser: false` và `reserve` chứa năm số nguyên `attempts: 1`, `llm_requests`, `map_requests`, `stt_seconds`, `tts_characters`. Trần audio tính cả câu chào, hỏi lại và mọi lần gọi provider. Transcript đặt hai trần Google bằng 0. Chọn limits cho cả batch theo ngân sách owner duyệt. Ghim cùng dataset và plan cho các lần tiếp tục batch, chọn evidence_dir mới cho bản release khác. [Cấu hình plan và policy](README.md)

```powershell
python -m eval.release run --driver $driver --release $releaseId --git-sha $actual.runtime.backend.git_sha --batch $batch --manifest "$private/booking-data/manifest.json" --policy "$private/policy.json" --qa-plan "$private/qa-plan.json" --output-dir $evidence --attempt-timeout 480 --allow-live
python -m eval.release validate-report --input "$evidence/evaluation.json"
```

Mỗi attempt chạy theo thứ tự ở concurrency 1. `preflight.json` nêu capability thiếu. Production adapter v1 hỗ trợ voice wire 1.0, DeepSeek, Google và VietMap, hành động SAY, OPERATOR_CLAIM khi có tài khoản, fixture mới với `initial_state.clock_mode = live_wall_clock`. `clock_utc` là mốc lập fixture, thời gian chạy là đồng hồ thật. Các lượt tiếp theo dựa vào `next_by_reply` và `max_turns`. Cấu hình fault `BOOKING:RESPONSE_DROPPED_AFTER_COMMIT` ở lượt đồng ý để đánh rơi ACK sau commit và quan sát việc đọc lại kết quả. Backend tiếp tục tự thực hiện consent, booking và reconciliation.

Driver tạo một DB cho mỗi attempt và dọn khi kết thúc. Nếu process bị kill/timeout, dừng worker trước khi dọn. Lấy `run_id` trong run.json và `attempt_id` trong ledger.json, tính đúng tên DB qua `python -c "from eval.release.qa_journey import attempt_db_name; print(attempt_db_name('$runId','$attemptId'))"`. Owner đối chiếu DB đó ở PostgreSQL QA rồi xóa theo quy trình quản trị. Không tái sử dụng DB còn sót. Retry sau lỗi provider nhận attempt ID và DB mới, có trần giữ chỗ riêng.

## Đọc bằng chứng

Trace riêng chứa reply, canonical intent của graph khi graph có decision, args của graph tools, snapshot REST, ID xác thực và phép đo từng lượt. Các ID slot của VietMap được suy từ `place_ref` đã lưu trong route. Mốc lời cuối thuộc khung WAV đã gán nhãn và phát lên WebSocket. Transcript cuối và mốc DAC đầu tiên có mẫu khác 0 dùng cùng đồng hồ client. Handoff thuần túy có thể chỉ phát sự kiện chờ tổng đài. Trường playback như vậy sẽ thiếu. Xem `db.consent_proof`, `db.final_count`, `operator.claim`, `qa.after_commit`, `graph.db.reconcile` và `eval.dispatch` theo case. Ràng buộc phân xe đã quan sát gồm loại dịch vụ, vùng và quãng đường sau dự phòng. Phép đo computation time bao quanh thao tác cấp xe của backend.

Đơn giá tùy chọn có `currency: USD`, `price_revision` và object `unit_prices`; các khóa hỗ trợ là `stt_per_second`, `tts_per_character`, `llm_per_input_token`, `llm_per_output_token`, `map_per_request`, `infrastructure_per_second`. Điền đơn giá đã duyệt cho đúng SKU. Chi phí ước lượng giữ riêng theo lượt và phiên; thiếu một thành phần hoặc thiếu token của một lần gọi thì tổng phiên để trống. Span dùng đơn vị SDK đã giữ chỗ trước RPC, không phải số tiền trên hóa đơn. Kết quả reliability của client này thuộc workload tuần tự đã ghim; cần workload riêng để đo dưới tải đồng thời. Trang React, xác nhận qua nút và các fault ngoài capability nêu trên cần adapter tương ứng.
