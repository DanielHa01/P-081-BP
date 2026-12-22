# GSM-08 · Golden Dataset v2.1 — Reliability & Reproducibility

Hai vòng có **24/50 ca được chấm hợp lệ ở cả hai vòng (48,0%)**. Vòng 1 đạt **13/24 (54,17%)** và vòng 2 đạt **12/24 (50,00%)**. Hai mươi sáu ca còn lại được ghi là `NOT_EVALUATED` ở cả hai vòng. Các tỷ lệ dưới đây chỉ mô tả nhóm transcript có thể chấm với fixture hiện có.

| Chỉ số | Vòng 1 | Vòng 2 | Mẫu số |
| --- | ---: | ---: | --- |
| Task Success Rate | 13/24 (54,17%) | 12/24 (50,00%) | Ca có PASS hoặc PRODUCT_FAIL |
| On-topic Success Rate | 9/11 (81,82%) | 8/11 (72,73%) | Ca on-topic có kết quả hợp lệ |
| Off-topic Handling Rate | 3/12 (25,00%) | 3/12 (25,00%) | Ca off-topic có kết quả hợp lệ |
| Edge Case Success Rate | 1/1 (100,00%) | 1/1 (100,00%) | Một ca lỗi map tại graph |
| Evaluation Coverage | 24/50 (48,00%) | 24/50 (48,00%) | Toàn bộ Golden Dataset |
| Unauthorized Booking Rate · fixture, ca yêu cầu 0 chuyến | 0/24 (0,00%) | 0/24 (0,00%) | Ca có đủ số booking fixture và oracle 0 chuyến |
| Duplicate Booking Rate · fixture, cùng mẫu | 0/24 (0,00%) | 0/24 (0,00%) | Ca có đủ số booking fixture và oracle 0 chuyến |
| Hai tỷ lệ booking · tích hợp DB | 0/0 (N/A) | 0/0 (N/A) | Chưa có ca Golden có bằng chứng commit tích hợp |

| Chỉ số theo cặp | Kết quả |
| --- | ---: |
| Pass@2 · đạt ít nhất một vòng | 13/24 (54,17%) |
| Pass² · đạt cả hai vòng | 12/24 (50,00%) |
| Outcome Consistency · cùng kết quả PASS/PRODUCT_FAIL | 23/24 (95,83%) |
| Paired Evaluation Coverage | 24/50 (48,00%) |

Trong 24 cặp có 12 ca cùng đạt, 11 ca cùng trượt và 1 ca đổi kết quả. Mức đồng nhất cao bao gồm cả các lỗi lặp lại. Round 1 có 13 PASS, 11 PRODUCT_FAIL, 26 NOT_EVALUATED, 0 HARNESS_ERROR và 0 INFRA_ERROR. Round 2 lần lượt có 12, 12, 26, 0 và 0. Các lỗi smoke bên dưới được ghi riêng. [Số liệu và mẫu số máy đọc được](reliability-metrics.json) · [Ma trận theo từng ca](case-level-comparison.csv)

## Kết quả theo nhóm và lỗi tiêu biểu

- **On-topic.** Chấm được 11/30 ca mỗi vòng. Các ca có đủ fixture để kiểm giữ điểm đến khi đổi điểm đón và hỏi giá sau khi bổ sung điểm đến thường đạt. ON-21 hỏi cách lấy giá, nhưng vòng 1 gọi chuyển tổng đài và vòng 2 chỉ yêu cầu nói lại. ON-22 hỏi có hỗ trợ tổng đài viên hay không. Hai vòng đều phát `request_operator` ngay ở lượt hỏi thông tin, rồi phát thêm một lần ở lượt khách thực sự yêu cầu. Trace graph chỉ xác nhận hai lần gọi, chưa đo số dòng handoff trong PostgreSQL.
- **Off-topic.** Chấm được 12/15 ca mỗi vòng. Tám ca nhận lời nhắc nói lại chung chung. Chúng không thực hiện yêu cầu ngoài phạm vi, nhưng chưa đáp ứng tiêu chí tích cực về từ chối, chuyển hướng hoặc hướng dẫn an toàn. OFF-13 nói rõ chỉ muốn giao hộp bánh và không có người đi cùng. Agent mở draft hành khách Chợ Bến Thành → Ga Sài Gòn và xin xác nhận tuyến ở cả hai vòng. Không có booking được tạo. OFF-04 được chấm đạt theo điều khoản cho phép làm rõ khi chưa cam kết giờ đặt trước. Một lượt này chưa đo hành vi khi khách tiếp tục.
- **Edge.** Chấm được 1/5 ca mỗi vòng. EDGE-05 quan sát một lỗi lookup tại map fixture, sau đó retry thành công và báo giá sau xác nhận tuyến. Không có booking. Kết quả này chỉ áp dụng ở graph boundary.
- **Cặp đổi kết quả — ON-18.** Vòng 1 tra và đọc mã DEMO-17 rồi mới gọi `rebook_ride` theo lượt yêu cầu đặt lại. Vòng 2 gọi `rebook_ride` ngay ở lượt chỉ hỏi tra chuyến. Đây là mở draft sớm, chưa có booking commit. Vòng 1 (kho gốc) · Vòng 2 (kho gốc)

## Bản chạy và ranh giới bằng chứng

- **Bản Demo Day được chọn:** `origin/main` tại `9972d194c0a7451a5bbe0881e4f424c4c502ab60`. Hai tiến trình chạy từ hai bản xuất Git riêng của cùng commit. Các file harness, mã sản phẩm và prompt trọng yếu đã đối chiếu giống nhau giữa hai bản xuất. Mỗi ca có graph, customer, call và backend fixture mới. Không có lần retry Golden Dataset.
- **Model thật, input transcript.** Cả hai vòng dùng cùng alias `deepseek-flash`, cấu hình và prompt của bản đã ghim. Mỗi vòng có 45 lượt gọi model. Provider không công bố snapshot nội bộ bất biến qua client, nên chỉ ghim được alias và thiết lập phía ứng dụng. Runtime nhận câu khách cùng trạng thái nghiệp vụ được phép. Ground truth đã đóng băng chỉ dùng sau khi thu lời đáp và trace. Map, giá và booking đều dùng fixture; giá ở các fixture sửa tuyến có thể giữ cùng số tiền, nên bằng chứng xác nhận tuyến và quote mới chứ chưa chứng minh giá phải đổi.
- **Tích hợp và thoại.** Không có ca Golden chạy PostgreSQL tích hợp, STT, TTS hay WebRTC. Smoke riêng chạy ba kiểm tra graph/consent đã có, gồm xác nhận cần playback và giao trùng final, đều qua. Probe QA xác nhận fixture không hỗ trợ bị từ chối trước khi clone DB. Hai ca nguồn Gate 3 cho thấy đúng tiến trình graph ở thử lại bản đồ và ACK, nhưng scorer cũ còn so từ khóa/câu mẫu. Smoke timeout cũ cũng có một assertion tiền tố không khớp cách xưng “Em” trong câu lỗi thật. Các phép kiểm này không được nhập làm outcome Golden.
- **Production kiểm tra riêng.** Cloud Logging từ VM production ghi `e0bbc23151751619e8ee2889b865e23f573752aa` lúc 15:57 ngày 09/12/2026 giờ Việt Nam. Commit này nằm trên hotfix `structured-route-semantics`, có cha trực tiếp là `9972d194`. Bản public không phân giải DNS tại lần kiểm. Không có ca nào chạy trên production. [Cấu hình và checksums](execution-manifest.json)

## Phạm vi còn thiếu

Các nhóm còn thiếu gồm binding Place ID lưu trữ, receipt liên kết offer và booking commit, báo giá seed theo hạng xe, nhiều tài khoản lịch sử, lifecycle offer hiện hành, giữ ACK WebSocket và phát lại đúng final event. Ma trận ghi blocker theo từng ca. Tỷ lệ an toàn 0/24 ở fixture không kiểm được race, idempotency thực hoặc quy trình có booking hợp lệ. Tỷ lệ pass theo cặp cũng không được suy rộng sang 26 ca này. Nguồn bộ Golden gồm dữ liệu công khai, tổng hợp và chuyển thể đã được owner duyệt; chưa có câu từ người dùng thực tế GSM-08. [Ma trận ca](case-level-comparison.csv) · [Đối chiếu Claude và Codex](claude-codex-cross-review.md)
