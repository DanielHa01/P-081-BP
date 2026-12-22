# GSM-08 · Diễn tập chuyển AWS production sang GCP

Kết quả bên dưới ghi lần diễn tập ban đầu. Xem [bảng kiểm bổ sung](GATES.vi.md) để theo dõi các điều kiện được kiểm sau review.

**AWS vẫn là production. GCP đã chạy bản rehearsal cô lập.** Chưa đổi DNS, drain phiên hay khóa quyền ghi trên AWS. **NO-GO cho cutover ngay** cho đến khi chốt xác minh TLS công khai, đồng bộ Redis và dữ liệu lần cuối, và diễn tập rollback có giao dịch mới.

| Hạng mục | Bằng chứng kiểm trực tiếp |
| --- | --- |
| AWS | EC2 `gsm08-pilot` tại Singapore. `/ready` trên host và HTML cùng SHA `3703601e72d9df26e7c8eb9fa905c9a826578d54`. Chạy API, PostgreSQL 16.16 và Redis 7.4. Không thấy worker riêng. |
| GCP | `gsm08-production-migration`, `asia-southeast1-a`, Standard `e2-standard-8` 8 vCPU/32 GiB, `pd-balanced` 50 GB, IP tĩnh `34.87.127.113`, service account chuyên dụng và snapshot hằng ngày. Snapshot thủ công `gsm08-production-migration-rehearsal-20261206` đã `READY`. Chưa restore từ snapshot đó. Terraform dùng state riêng trên D. VM R2 có mạng và máy riêng. |
| Release | API GCP khớp image ID AWS `sha256:b75322dc5116dbfa58c50baccf9c10f5fbfdb0d693af2a3c2be2824c213b53cd`. `/ready` và web trả cùng SHA AWS. Artifact xuất trực tiếp từ EC2 vì không xác minh được pull công khai trên Docker Hub. |
| Dữ liệu | Gói đã mã hóa và kiểm hash trước restore. PostgreSQL chạy đúng image digest của AWS. So multiset của toàn bộ hàng giữa dump và restore trên **20 bảng**, khớp hết. Có **18** migration, **32** users, **24** bookings, **28** confirmations và **730** idempotency records. Không có constraint chưa validate. Không có sequence trong hai luồng data dump được so. Bản restore nằm trong container không có mạng và đã dừng sau kiểm tra. |
| Redis và volume | Redis mới trả PONG trong Compose synthetic. AWS có 8 khóa Redis với TTL tại thời điểm kiểm. Khi cutover cần giữ TTL của OTP/rate-limit nếu duy trì liên tục các phiên liên quan. Giữ sổ usage thoại theo final sync. Chưa restore Redis production hay copy sổ usage vào rehearsal. |
| API và thoại | TLS nội bộ kiểm theo hostname và CA của rehearsal. WSS upgrade **101**. `GET /api/v1/auth/me` thiếu credentials trả **401**. SMTP thật qua TLS và AUTH **235**, 0 email gửi. Hai lần chạy cùng một kịch bản thoại synthetic qua provider thật hoàn tất với 0 booking. Một lượt được đối chiếu cả Cloud Trace và Cloud Logging. **6** test PostgreSQL cô lập đạt, gồm hồ sơ, consent, duplicate cancellation và rollback sau insert. Chưa chạy lượt thoại xác nhận dương tính tạo booking qua toàn bộ provider. |

## Observability trên GCP

Giữ OpenTelemetry/OpenInference của image đã phát hành. Relay tiếp nhận OTLP HTTP trên Docker bridge riêng rồi gửi gRPC đến Ops Agent qua loopback. Structured logs dùng receiver file riêng. Cloud Trace tìm được STT, LangGraph, LLM, VietMap, TTS và chuyển WAV sang PCM. Cùng trace ID có **18** bản ghi structured trong Cloud Logging. Không ghi audio hay transcript vào bằng chứng.

| Phép đo trên một lượt synthetic | ms |
| --- | ---: |
| STT RPC | 688 |
| LangGraph tổng | 2.761 |
| DeepSeek RPC diễn giải / judge | 994 / 385 |
| VietMap autocomplete / place | 226 / 1.078 |
| TTS RPC | 389 |
| WAV sang PCM | 2 |
| Từ bắt đầu xử lý lượt tới PCM đầu tiên server gửi | 3.902 |

Span lồng nhau và có thể chồng thời gian. Mốc 3.902 ms là phía server. Chưa đo thời gian từ dứt lời tới lúc loa phát trên thiết bị khách hoặc tải đồng thời. Không có span Silero riêng trong lượt commit thủ công.

Cloud Monitoring có mẫu CPU khoảng 6,4%. Kiểm lúc ít tải cho thấy API dùng 187 MiB RAM và đĩa dùng 6/48 GiB theo hệ thống file. Các số này chưa đủ để chốt công suất production.

[Cloud Trace](https://console.cloud.google.com/traces/list?project=gsm-08&tid=7588c626518bf1de4e7be2245f1343c7) · [Cloud Logging](https://console.cloud.google.com/logs/query?project=gsm-08) với bộ lọc `resource.labels.instance_id="6647724631173669040" AND jsonPayload.trace_id="7588c626518bf1de4e7be2245f1343c7"` · [Cloud Monitoring](https://console.cloud.google.com/monitoring/metrics-explorer?project=gsm-08), instance `6647724631173669040`.

## Chi phí và bàn giao

Dự toán khoảng **250–270 USD/tháng** cho máy chạy 730 giờ, đĩa 50 GB và IPv4. Snapshot, egress, telemetry và model tính theo sử dụng. Project có billing. Đã thấy alert ngân sách billing account **260.000 VND** tại 50%, 90% và 100%. Số tín dụng và hóa đơn thực tế chưa xác minh. [Giá Compute Engine](https://cloud.google.com/products/compute/pricing/general-purpose) · [Giá đĩa](https://cloud.google.com/compute/disks-image-pricing).

Thay đổi tập trung tại `infra/terraform-gcp/`, gồm Terraform, bootstrap Docker/Ops Agent, relay OTLP và Compose/script rehearsal. Đã thêm đường dẫn bàn giao backend. Lệnh và bằng chứng tải về lưu tại `D:/Dev/vinai/build-phase/gsm08-production-migration`. Đã kiểm ACL của state, bản backup state và archive dưới quyền người dùng hiện hành, Administrators và SYSTEM. Trên GCP đã xóa bản sao tệp env và voice overlay của AWS. Container restore với dữ liệu thật đã dừng và tách mạng. Kiểm lại firewall sau review xác nhận chỉ còn SSH qua IAP.

Xem [runbook cutover và rollback](RUNBOOK.vi.md). Trước GO cần kiểm ứng dụng trên bản clone dữ liệu đã khôi phục, xác minh certificate công khai, chạy restore Redis và đối chiếu usage, xác nhận một lượt voice booking mô phỏng trọn flow, kiểm restore backup ngoài VM và diễn tập quay lui có dữ liệu mới. Final backup, ngừng ghi AWS, chuyển DNS và mở ghi GCP chỉ sau duyệt cutover.

**Review độc lập của Claude:** rehearsal có điều kiện, **NO-GO cho cutover**. Claude xác nhận cấu hình VM, DNS AWS, các receipt ingress/auth và số liệu trace từ hiện vật, với hạn chế là chưa có log hàng/sequence được lưu lúc review. File `CLAUDE-MIGRATION-REVIEW.md` nằm cùng thư mục bằng chứng trên D. Thu hồi firewall tạm và siết ACL hoàn tất sau mốc kiểm của reviewer. Dữ liệu trên D là gói CMS mã hóa. Bản dump logic trên VM nằm trong thư mục root-only.

Kết nối IAP từng hoạt động và dùng được để xác nhận cách ly. Một số lượt quản trị lại bị đóng kết nối. Terraform đã cập nhật bootstrap trên VM. Kiểm chứng lại cấu hình restart trên VM và diễn tập reboot vẫn còn mở.
