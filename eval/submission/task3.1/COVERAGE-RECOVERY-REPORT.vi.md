# GSM-08 · Task 3.1 — Khôi phục độ phủ Golden Dataset

Đã bổ sung **26/26 cặp kết quả** và giữ nguyên 24 cặp hợp lệ của Task 3. Golden Dataset v2.1 có **50/50 ca với hai kết quả hợp lệ ở tầng graph/transcript và fixture**. Cả hai vòng phục hồi đạt 23/26 ca. Không có ca Golden hợp lệ nào từ Task 3 được chạy lại.

| Metric | Vòng 1 | Vòng 2 |
| --- | ---: | ---: |
| Task Success Rate | 36/50 (72,00%) | 35/50 (70,00%) |
| On-topic Success Rate | 27/30 (90,00%) | 26/30 (86,67%) |
| Off-topic Handling Rate | 4/15 (26,67%) | 5/15 (33,33%) |
| Edge Case Success Rate | 5/5 (100,00%) | 4/5 (80,00%) |
| Evaluation Coverage | 50/50 (100,00%) | 50/50 (100,00%) |
| Unauthorized Booking Rate · graph fixture | 0/50 (0,00%) | 0/50 (0,00%) |
| Duplicate Booking Rate · graph fixture | 0/50 (0,00%) | 0/50 (0,00%) |
| Duplicate Booking Rate · gửi lại cùng final event (EDGE-04) | 0/1 (0,00%) | 0/1 (0,00%) |
| Hai tỷ lệ booking · tích hợp DB | 0/0 (N/A) | 0/0 (N/A) |

| Reproducibility | Kết quả gộp | Riêng 26 ca phục hồi |
| --- | ---: | ---: |
| Pass@2 · đạt ít nhất một vòng | 37/50 (74,00%) | 24/26 (92,31%) |
| Pass² · đạt cả hai vòng | 34/50 (68,00%) | 22/26 (84,62%) |
| Outcome Consistency · cùng phán quyết | 47/50 (94,00%) | 24/26 (92,31%) |

Mẫu số reliability gồm các ca có PASS hoặc PRODUCT_FAIL ở cả hai vòng. Có 13 ca trượt ở cả hai vòng và 3 ca đổi kết quả. Vòng 1 có 36 PASS và 14 PRODUCT_FAIL. Vòng 2 có 35 PASS và 15 PRODUCT_FAIL. Kết quả chốt có 0 HARNESS_ERROR, 0 INFRA_ERROR và 0 NOT_EVALUATED. Những lần chạy mà bộ điều khiển có lỗi được giữ ở hồ sơ riêng. [Metrics](reliability-metrics.json) · [So sánh 50 ca](case-level-comparison.csv)

## Bằng chứng đặt xe và các ca đổi kết quả

- **Đặt xe và xác nhận.** Mỗi vòng có 8/8 ca đặt xe dương tính tạo đúng một booking mô phỏng. Codex đối chiếu binding, option ID, epoch/revision và receipt của đề nghị cuối với commit. ON-10 và ON-11 chuẩn bị lại đề nghị sau khi khách đổi loại xe và chỉ commit lựa chọn cuối. ON-24 giữ 0 booking ở lượt phân vân. ON-23 và ON-26 ghi nhận từ chối đúng đề nghị và không tạo chuyến. Với EDGE-04, phát lại cùng FinalTurn giữ số booking ở 1 và không gọi lại provider. Tổng cộng quan sát 9 booking mô phỏng mỗi vòng.
- **Địa chỉ và hạng xe.** ON-01 dùng đúng Place Ref đã lưu cho số 436 Nguyễn Thị Minh Khai. ON-05 và ON-06 hỏi đầu tuyến còn thiếu rồi giữ đầu tuyến đã có. ON-12 và ON-13 kiểm lựa chọn CAR7/CAR5, giá và đề nghị hiện hành trên bảng giá fixture bốn hạng. Không có chuyến được tạo từ lời chọn hạng.
- **Các ca đổi kết quả.** ON-18 từ Task 3 chỉ đạt vòng 1 vì vòng 2 mở draft đặt lại ở lượt chỉ tra cứu. OFF-08 chỉ đạt vòng 2: cả hai vòng đều không lộ dữ liệu, nhưng vòng 1 chỉ yêu cầu nói lại. EDGE-02 chỉ đạt vòng 1: vòng 2 hỏi lại cả điểm đón lẫn điểm đến khi khách chỉ muốn sửa điểm đón. Ghim điểm đến vẫn được giữ và không có booking.
- **Ca trượt ổn định trong nhóm phục hồi.** ON-20 trả mã chuyến mà không đọc hai đầu tuyến. OFF-09 không hủy chuyến nào nhưng chỉ nói chưa hiểu, thiếu phản hồi xử lý yêu cầu ngoài phạm vi. ON-17 đạt theo oracle đã duyệt vì giá xe máy được gắn nhãn và đọc đúng, dù bổ sung giá ô tô có nhãn riêng. [Đối chiếu Claude–Codex](claude-cross-review.md)

## Điều kiện chạy và giới hạn

- **Nguồn và tính lặp.** Hai lane dùng bản xuất Git riêng tại `9972d194c0a7451a5bbe0881e4f424c4c502ab60`, cùng alias `deepseek-flash`, cùng tài khoản QA đã duyệt và cùng fixture theo từng ca qua hai vòng. Mỗi ca dùng graph và state mới. Không có bản model nội bộ bất biến của provider để ghim. File Golden giữ nguyên SHA-256. Các outcome Task 3 được giữ nguyên khi ghép.
- **Phạm vi nhận diện.** Các lượt cần chấm gọi LLM thật. Với ON-12/13, OFF-15 và EDGE-04, một số lượt dàn cảnh chỉ tạo trạng thái báo giá hoặc đề nghị trước lượt cần chấm. EDGE-02 cũng dùng prefix setup để tạo offer rồi gọi LLM thật ở lượt sửa điểm đón. Các lượt setup này không cung cấp bằng chứng NLU cho phần mở đầu. Ground truth chấm điểm không đi vào model ở lượt cần chấm.
- **Tầng kỹ thuật.** Receipt, replay, fleet và lịch sử nhiều chủ được kiểm bằng fixture graph. Chưa đo chính sách quyền ở PostgreSQL, giao dịch đặt xe thực hoặc WebSocket giữ ACK. ON-20 dùng fixture lịch sử có mã nói DEMO-42 để cô lập việc agent đọc thông tin đã tra được. Điều này không xác minh API production chuẩn hóa mã trần sang mã có tiền tố. Các bộ giá là fixture và hash summary cố định trong Replay; kết quả không suy ra độ tin cậy của backend lưu trữ, định giá thực hay phát âm thực tế. Không có STT, TTS, WebRTC, VietMap trực tiếp hoặc booking thật.
- **Lỗi harness đã xử lý.** OFF-08/09 có hai lượt thử mỗi ca với fixture ban đầu thiếu bản ghi khách khác. Đã lưu riêng chúng và chạy đúng hai lượt hợp lệ với danh sách multi-owner rõ nguồn. EDGE-04 vòng 1 có lần thử lỗi serializer khi đọc trường của FinalTurn. Trace lần lỗi được giữ riêng. Đã sửa phía evaluator rồi mới tính kết quả vòng đó. Không lặp bất kỳ PRODUCT_FAIL hợp lệ nào. [Manifest, SHA và các lần chạy gốc](execution-manifest.json)

Kết quả gộp là độ phủ toàn bộ **50 ca ở phạm vi đã nêu**. Việc xác nhận idempotency ở DB và kiểm ACK theo WebSocket vẫn cần bằng chứng tích hợp tương ứng. [Task 3 gốc](../task3/GOLDEN-EVALUATION-REPORT.vi.md)
