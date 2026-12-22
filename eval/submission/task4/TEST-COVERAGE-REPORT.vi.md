# GSM-08 · Test Coverage và ma trận tính năng

Ở commit Demo Day **9972d194c0a7451a5bbe0881e4f424c4c502ab60**, suite pytest đo **8.696/11.850 (73,38%) line coverage** trên 101 tệp Python trong <code>src/</code>. Đây là tỷ lệ dòng lệnh chạy qua trong suite cục bộ. Chapter 10 §10.4 đặt mốc tổng thể 60%. Mức đạt mốc này không tự xác nhận mọi workflow đã qua test.

## Phạm vi đo

- Môi trường thực thi Windows, Python 3.13.5, pytest 9.2.0, pytest-cov 7.1.0 và coverage.py 7.18.0. CI của repo dùng Python 3.11 với PostgreSQL và Redis. [Chapter 10 §10.4](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/9972d194c0a7451a5bbe0881e4f424c4c502ab60/docs/guide/chapter-10.md#L511)
- Python backend dưới <code>src/</code>, bao gồm các mô-đun ứng dụng mà pytest-cov đưa vào mẫu số. Phép đo là line coverage. Không tính frontend TypeScript/Playwright, bản thân test, harness trong <code>eval/</code>, thư viện bên ngoài, file dữ liệu hay các migration SQL như mã Python.
- Dùng suite pytest trong <code>tests/</code> tại mốc ghim. Kiểm thử PostgreSQL và Redis chỉ được tính ở cấu hình có phiên bản cục bộ và có outcome trong JUnit. Kịch bản browser, provider opt-in và bằng chứng lịch sử được đánh dấu riêng.
- Golden Dataset Evaluation Coverage có mẫu số theo kịch bản hội thoại. Số đó không tham gia tính line coverage.

## Kết quả chạy

| Loại | Số lượng |
| --- | ---: |
| Test case PASS | 1106 |
| Test case FAIL | 12 |
| Test case ERROR | 0 |
| Test case SKIP | 154 |
| Test case có bản ghi JUnit | 1272 |
| Subtests PASS, đếm riêng | 378 |

Pytest ghi tổng thời gian 190.402 giây. Lần đo chính chạy từ bản xuất Git không kèm cơ sở dữ liệu PostgreSQL. JUnit có 1.272 dòng testcase, còn thuộc tính tổng của pytest có tính thêm 378 subtest. [Tóm tắt chạy](test-execution-summary.json) · Log (kho gốc) · JUnit (kho gốc)

### Test bị bỏ qua

- 146 ca — GSM_TEST_DATABASE_URL is required for PostgreSQL transaction tests.
- 7 ca — Opt in with Chromium and npm ci installed.
- 1 ca — opt-in synthetic Groq inference.

### Test chưa qua

- <code>tests/test_address_judge_comparison.py</code> — 1 ca (test_jev_maps_only_answers_for_the_active_endpoint).
- <code>tests/test_release_benchmark.py</code> — 1 ca (test_partitioned_qa_path_verifies_driver_usage_and_exports_shareable_report).
- <code>tests/test_reliability_edge_cases.py</code> — 3 ca (test_out_of_scope_question_is_redirected_to_supported_services, test_map_provider_timeout_gives_an_understandable_reply_not_silence, test_empty_and_oversized_transcripts_never_reach_the_llm).
- <code>tests/test_transcript_eval.py</code> — 5 ca (test_mismatched_labels_do_not_steer_graph_or_hide_missing_turns, test_wording_controls_preserve_legacy_verdict[{text}-0-failures0], test_wording_controls_preserve_legacy_verdict[{text} {text}-4-failures1], test_wording_controls_preserve_legacy_verdict[{text} GHIM!-0-failures2], test_real_graph_skips_clarification_for_single_pin).
- <code>tests/test_transcript_fares.py</code> — 2 ca (test_current_backend_ids_and_nondefault_gold_amounts_reach_the_stored_score, test_only_the_subset_actually_rendered_counts).

Bản xuất thiếu thư mục .git, nên một test gọi git rev-parse HEAD thất bại. Test Jev gặp AttributeError khi truy cập read_text trên giá trị chuỗi. Các ca còn lại có assertion về hành vi, câu hiển thị hoặc scorer transcript không khớp. Ví dụ, test ngoài phạm vi nhận câu yêu cầu nói lại thay vì hướng khách về các chức năng hỗ trợ. Kết quả được giữ nguyên trong log.

## Coverage theo mô-đun

| Nhóm mã Python | Số tệp | Dòng được chạy trên tổng dòng |
| --- | ---: | ---: |
| <code>src/agents/</code> | 29 | 3.683/4.032 (91,34%) |
| <code>src/gsm/</code> | 40 | 1.936/3.998 (48,42%) |
| <code>src/services/voice_booking/</code> | 19 | 2.302/2.962 (77,72%) |
| <code>src/api/</code> | 2 | 34/40 (85,00%) |
| <code>src/observability/</code> | 4 | 450/514 (87,55%) |

| Mô-đun trọng yếu | Dòng được chạy trên tổng dòng |
| --- | ---: |
| <code>src/agents/voice_booking_graph.py</code> | 2.374/2.572 (92,30%) |
| <code>src/agents/gsm_voice_understanding.py</code> | 78/79 (98,73%) |
| <code>src/gsm/bookings.py</code> | 54/273 (19,78%) |
| <code>src/gsm/vietmap.py</code> | 402/433 (92,84%) |
| <code>src/gsm/quotes.py</code> | 145/556 (26,08%) |
| <code>src/gsm/state.py</code> | 28/56 (50,00%) |
| <code>src/gsm/calls.py</code> | 31/222 (13,96%) |
| <code>src/gsm/idempotency.py</code> | 11/53 (20,75%) |
| <code>src/services/voice_booking/host.py</code> | 868/1.253 (69,27%) |
| <code>src/services/voice_booking/gsm_backend.py</code> | 57/202 (28,22%) |
| <code>src/main.py</code> | 79/86 (91,86%) |

JSON và XML cùng mẫu số. Chỉ số module dùng tổng dòng có thể thực thi, không cộng trung bình tỷ lệ của từng file. [Coverage JSON](coverage.json) · [Coverage XML](coverage.xml)

## Test-to-feature mapping

Ma trận có 48 mục cho 10 nhóm tính năng. Gồm 25 unit/graph với boundary giả lập, 18 integration và 5 tham chiếu browser/E2E. Mỗi dòng trỏ tệp, hàm hoặc tên kịch bản, dòng nguồn ghim, điều kiện kiểm và outcome nếu JUnit đo được. Một test tham chiếu có thể có nhiều biến thể pytest parametrized. [Ma trận CSV](feature-test-mapping.csv)

| Nhóm tính năng | Điểm truy vết | Có bản ghi pytest |
| --- | ---: | ---: |
| Ride booking | 4 | 3 |
| Address resolution and clarification | 5 | 5 |
| Vehicle selection and fare estimation | 6 | 6 |
| Conversation state management | 4 | 4 |
| Booking consent and rejection | 5 | 5 |
| Trip lookup and authorization | 3 | 3 |
| Human handoff | 6 | 5 |
| Duplicate booking prevention | 4 | 4 |
| Voice session and playback lifecycle | 6 | 5 |
| Error handling and recovery | 5 | 4 |

Trong 18 điểm truy vết integration, 8 có test được thực thi qua hai phép chạy và 10 mới có bằng chứng từ mã test. Không có ca browser nào được thực thi trong Task 4. Một bản ghi pytest có thể là skipped hoặc failed. Cột outcome trong CSV phân biệt từng trạng thái. Các kiểm tra browser dùng mock HTTP/WebSocket và kiểm thử browser lịch sử ở bản 6987ea16-dirty được ghi nguồn riêng. [Bằng chứng browser lịch sử](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/9972d194c0a7451a5bbe0881e4f424c4c502ab60/eval/results/reliability/reliability-20261207.md)

## Luồng còn thiếu bằng chứng

- **Tra chuyến bằng thoại** · Có kiểm quyền và lưu lịch sử ở backend trong các test PostgreSQL, cùng nhánh tra mã và đặt lại ở graph. Chưa thấy assertion tự động cho câu hỏi yêu cầu trợ lý đọc đủ hai đầu tuyến.
- **Bản đồ và địa chỉ** · Có test nhãn ghim, số nhà, locality, lựa chọn theo menu và stale revision với fixture. Kết quả không xác minh chất lượng dữ liệu VietMap tại thời điểm gọi, STT nói địa chỉ tự nhiên hoặc biến thể phát âm ngoài fixture.
- **Consent và chống trùng** · Có replay cùng final event ở graph và giao dịch idempotency qua PostgreSQL. Scope hiện tại chưa xác minh người nói thật, phát hết lời tóm tắt trên thiết bị và mọi race xuyên browser.
- **Chuyển nhân viên và vòng đời thoại** · Có fixture claim/withdraw, vai trò, WebSocket ticket và/hoặc relay trong test backend. E2E browser là profile riêng. Không kết luận chất lượng âm thanh hai chiều, mic thiết bị thật hay hoạt động trên production.
- **Khôi phục lỗi và dừng vòng lặp** · Có kiểm timeout, retry, hết quota/budget, câu không rõ, state cũ và mất kết quả commit. Không thấy test hoàn chỉnh cho ý định đặt chuyến mới tự gỡ pending làm rõ địa chỉ và đi tiếp qua đúng tuyến.

Claude chạy suite đo. Codex lập ma trận độc lập, nối test IDs với JUnit và tính lại tổng dòng từ JSON/XML. Hai bên đối chiếu run, ranh giới fixture và các luồng còn thiếu. [Biên bản đối chiếu](claude-codex-cross-review.md)



## Bổ sung độc lập với PostgreSQL

Lần chạy toàn bộ suite với PostgreSQL đã dừng ở biến thể False của test_live_ticket_audio_drain_barge_in_and_booking_share_postgres. Trace cho thấy test đợi đọc sự kiện WebSocket tại dòng 133. Lần đó không xuất được coverage hợp lệ. Kết quả chính vì vậy giữ nguyên phép đo từ archive, và phép chạy chọn lọc bên dưới được báo cáo riêng. Log lần chạy bị chặn (kho gốc) · Trace (kho gốc)

Đo riêng 9 hàm kiểm thử chọn theo nghiệp vụ, gồm 14 tham số/ca. Kết quả 12 PASS, 2 FAIL, 0 SKIP và 0 ERROR. Coverage của phép chạy hẹp này là 4.219/11.683 (36,11%). Denominator của profile bổ sung được giữ nguyên, không cộng hay lấy trung bình với phép đo chính.
Hai ca lỗi mất kết quả trước và sau commit đều qua các assertion DB về đúng một booking, idempotency SUCCEEDED và snapshot đúng booking. Chúng trượt ở assertion cuối đòi đọc mã trong câu thoại, trong khi câu hiện tại hướng khách xem mã trên màn hình. Ranh giới này giải thích lỗi mà không đổi phán quyết của pytest.
Các cột kết quả đo chính và PostgreSQL bổ sung được tách riêng trong ma trận. Log PostgreSQL (kho gốc) · [Coverage JSON PostgreSQL](codex-pg-supplement/coverage.json) · [Coverage XML PostgreSQL](codex-pg-supplement/coverage.xml)
