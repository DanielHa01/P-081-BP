# Vận hành production GSM-08 trên Google Cloud

## Hạ tầng đang phục vụ

Bé Xanh ở `https://gsm08-p081.duckdns.org` chạy trên Compute Engine tại Singapore. Nginx định tuyến TLS, Caddy phục vụ web và chuyển tiếp các tuyến ứng dụng. FastAPI dùng PostgreSQL và Redis. LiveKit SFU và Voice Agent Worker xử lý AI voice. Relay tổng đài viên dùng WebSocket. Quản trị VM qua IAP. [Hồ sơ host, cấu hình đang chạy và giới hạn](../../docs/project/production-runtime.md)

Host được đưa vào phục vụ từ cấu hình staging và vẫn mang tên Compose/profile staging. Tên này thuộc quản lý cấu hình. Host công khai hiện phục vụ production. Topology HAProxy trong tài liệu mẫu là một thiết kế phát hành khác. Chọn lệnh và tệp cấu hình theo host sẽ vận hành.

## Chuẩn bị và phát hành

1. Chốt phạm vi, cửa sổ bảo trì và người chịu trách nhiệm. Ghi image digest của API, web, worker và SFU, checksum bundle web, các model, tệp mount, cấu hình ingress, ledger migration và bản sao dữ liệu. Giữ bộ cấu hình quay lui và tham chiếu bí mật của đúng môi trường.
2. CI trên `main` chạy kiểm thử, build và diễn tập. Luồng deploy thủ công hiện có trỏ stack migration WebSocket cũ và chỉ cập nhật API/web. Không dùng cho host Native đang phục vụ. Release Native phải được duyệt và chuẩn bị đầy đủ API, web, worker, SFU và model. Kiểm cùng release, giới hạn provider, readiness của worker và manifest đã chọn. [Runbook release Native](../livekit-acceptance/PRODUCTION-RUNTIME.vi.md)
3. Nếu thay migration, diễn tập restore trên database riêng và kiểm tương thích rollback trước khi mở ghi. Dùng một điểm ghi production. Khi cần ngừng Native, chặn join mới tại ingress, đợi join/dispatch đang xử lý và owner active về 0, kể cả owner hết hạn chưa thu hồi. Kiểm hàng đợi cleanup. Giữ API, PostgreSQL và SFU chạy đến khi dọn xong.
4. Áp dụng bundle theo kế hoạch đã duyệt. Kiểm PostgreSQL và Redis trước, rồi migration nếu có, FastAPI, SFU, worker và ingress. Worker cần prewarm xong và đăng ký thành công trước khi mở AI voice.

## Khôi phục host production hiện tại

VM có giới hạn chạy 24 giờ. Kiểm Compute Engine và DNS để xác định VM đang phục vụ. Nếu VM vừa bật, kiểm IP public khớp DNS và kiểm các container hiện có. Khi khôi phục, kiểm PostgreSQL/Redis, LiveKit, API, worker, Nginx và Caddy. Nếu worker lên trước SFU, xác nhận đăng ký lại và attestation. Dùng bundle/overlay đã ghi trong hồ sơ host, không thay bằng topology mẫu khi chưa diễn tập.

## Readiness và smoke

- Từ ngoài VM, kiểm HTTPS `/login` và `/ready`, release SHA, web session, VietMap và OTP email. AI sẵn sàng khi cùng có `ai_voice_available=true` và `ai_voice_transport=LIVEKIT`. `human_audio_available=true` cho biết relay đã được cấu hình.
- Trong cửa sổ được duyệt, dùng tài khoản thử và fixture. Kiểm join WebRTC, nhận âm thanh hai chiều, chốt lượt, phản hồi, ngắt lời, nối lại và handoff WebSocket. Kiểm lời đồng ý, từ chối, replay và cleanup trên môi trường có dữ liệu mô phỏng. Xác minh OTP tới hộp thư và đường TURN riêng nếu nằm trong phạm vi release.
- Readiness, gửi mail thật, WebRTC/TURN, relay và booking là các phép kiểm riêng. Ghi kết quả từng mục theo release.

## Sao lưu và phục hồi dữ liệu

Sao lưu nhất quán PostgreSQL, gồm schema, dữ liệu, sequence và ledger migration. Lưu bundle, cấu hình và sổ sử dụng vào kho giới hạn quyền. Dùng snapshot đĩa cho phục hồi VM, và kiểm được bản backup logic PostgreSQL trên database cô lập trước khi phụ thuộc vào nó. Khi cần bảo toàn mã OTP hoặc giới hạn gửi trong Redis, xuất nhất quán và giữ thời hạn của khóa. Tránh sao chép file AOF đang được ghi.

Khi thử restore, so checksum, migration, sequence và số lượng hoặc tổng kiểm các bảng người dùng, phiên, chuyến, hủy, đồng ý và idempotency. Kiểm database đã phục hồi trước khi mở ghi. Giữ bản gốc và ghi điểm dữ liệu khôi phục. [Diễn tập restore](REPORT.vi.md) · [Quy tắc schema](../../docs/database/DATABASE.md)

## Logs, traces và giám sát

Xem log API, worker, SFU và ingress theo giờ, release và mã tương quan đã lọc. Theo dõi readiness từng dịch vụ, prewarm, lỗi provider, số phiên thất bại, CPU/RAM, đĩa, hàng dọn phòng và kích thước spool. Tránh chép transcript, địa chỉ, audio hoặc bí mật vào log.

OpenTelemetry có điểm đo và log vận hành tại VM. Lần đối chiếu ghi nhận relay OTLP restart lặp. Nguyên nhân bind và việc xuất trace đầu-cuối ra Cloud chưa được xác minh. Đối chiếu địa chỉ bind với cấu hình mạng của host. Kiểm sự kiện từ nguồn đến đích trong môi trường được duyệt sau khi sửa. [Runbook observability](../livekit-acceptance/PRODUCTION-OBSERVABILITY.vi.md)

## Sự cố và quay lui

Khi lỗi nghiêm trọng, giới hạn đường bị ảnh hưởng và giữ dịch vụ an toàn còn hoạt động. Đối soát chuyến đang xử lý trước khi thử lại. Khi cần quay lui Native, drain trước rồi khôi phục bộ image, web, model, overlay và ingress cùng một mốc đã xác minh. Kiểm lại HTTPS, readiness, cả hai đường thoại và dữ liệu sau khi khôi phục. Giữ migrations đã áp dụng nếu bản trước tương thích; việc restore dữ liệu cần quy trình bảo toàn các giao dịch phát sinh. Duy trì bảo trì cho tới khi đối soát xong nếu chưa xác định được trạng thái ghi.

## Lịch sử chuyển AWS sang GCP

Các mục dưới đây giữ quy trình, hostname và bằng chứng của đợt chuyển đổi ngày 06/12/2026. Chúng dùng để đối chiếu lịch sử và phục hồi cấu hình cũ khi được phê duyệt.

## Trạng thái production 06/12/2026

Tên miền production là `gsm-va2.duckdns.org` và đã trỏ GCP trước khi chuyển quyền ghi. `g08va.duckdns.org` vẫn trỏ AWS. AWS phục vụ chuyển hướng 302 cho trang web và giữ API cùng worker ghi ở trạng thái dừng. Cấu hình production GCP được lưu tại [Caddyfile.production](Caddyfile.production). Caddy quản lý chứng chỉ ACME trực tiếp cho tên miền GCP.

API bind cổng host `127.0.0.1:18000`. Khi tạo lại mạng Compose, xác nhận địa chỉ peer của kết nối từ Caddy đến API rồi đặt `FORWARDED_ALLOW_IPS` đúng địa chỉ gateway của mạng API. Kiểm POST `/api/v1/auth/session` qua cổng HTTPS với header `X-GSM-Web-Session: 1`. Origin production với request thiếu cookie phải trả 401, còn origin ngoài danh sách phải trả 403. Nếu cả hai trả 403, kiểm lại danh sách proxy tin cậy và `X-Forwarded-Proto`.

Lần cutover 06/12 bắt đầu bảo trì AWS lúc 21:11:10, mở ingress GCP lúc 21:13:22 và xác minh 302 ở AWS lúc 21:14:08. Phiên trình duyệt phải đăng nhập lại khi đổi hostname. Caddy bind vào IP riêng ghi trong cấu hình. Khi thay VM hoặc NIC, kiểm địa chỉ mới trước khi nạp Caddyfile.

## Cổng phê duyệt

Chỉ thực hiện cutover khi chủ dự án duyệt rõ ràng. Trước đó AWS phục vụ toàn bộ người dùng. GCP chỉ cho truy cập qua IAP. Dùng cơ sở dữ liệu rehearsal riêng để thử giao dịch mô phỏng và giữ bản khôi phục dữ liệu AWS ngoài đường phục vụ test.

Giữ state riêng trên ổ D tại `D:/Dev/vinai/build-phase/gsm08-production-migration/gcp.tfstate`. Đặt `TF_DATA_DIR` cũng trên ổ D. Dùng Terraform 1.9 trở lên với lockfile của thư mục này. Kiểm lại plan sau lỗi API để đối chiếu cả inventory và state. Giữ archive và lockfile của release riêng với backup dữ liệu và secrets. Chỉ cất secrets trong đường dẫn quyền hạn chế hoặc Secret Manager.

Chỉ đề nghị GO khi bản deploy khớp AWS cả API digest lẫn web, bản restore đã đối chiếu schema và dữ liệu, smoke cô lập thành công, traces có log tương quan và reviewer đã xem bằng chứng. Dùng lịch snapshot đĩa cho phục hồi máy và dùng thêm bản sao logic PostgreSQL đã kiểm restore cho cutover.

## Cửa sổ cutover

1. Chọn giờ ít tải và ghi người phụ trách AWS, GCP, DNS và kiểm dữ liệu. Resolver local trả TTL 60 giây ngày 06/12. Đo lại TTL ở authoritative và các resolver chính trước cửa sổ. Nếu nhà cung cấp cho chỉnh TTL, hạ từ ít nhất một TTL hiện hành trước cửa sổ. Giữ lại địa chỉ AWS và kiểm đường vào quản trị cả hai máy.
2. Mở trang bảo trì AWS theo phê duyệt. Chặn phiên mới và request ghi mới. Để REST và WebSocket đang chạy kết thúc theo thời hạn đã thông báo. Kiểm đếm phiên thoại, request đang xử lý và worker trước khi dừng đường ghi.
3. Dừng API và worker có thể ghi trên AWS. Giữ PostgreSQL và Redis private để sao lưu. Đối chiếu kết nối còn ghi. Xuất PostgreSQL nhất quán, bao gồm schema, hàng dữ liệu, sequence, migration ledger và các bảng bookings, confirmation và idempotency. Chụp Redis với hạn tuyệt đối của khóa OTP/rate-limit nếu giữ phiên đang dùng. Giữ sổ sử dụng thoại và đồng bộ sau khi dịch vụ đã dừng ghi. Không chép live AOF đang thay đổi.
4. Truyền archive đã mã hóa và kiểm SHA-256 tại đích. Restore vào volume đích trong khi GCP vẫn khóa ghi. Kiểm từng migration, schema, foreign key và sequence. Đối chiếu số hàng theo snapshot và bản ghi nghiệp vụ trọng yếu bằng kết quả tổng hợp hoặc hash. Giữ phiên đăng nhập, phiên thoại dở dang và OTP theo quyết định đã chốt trước cửa sổ.
5. Xác nhận `gsm-va2.duckdns.org` trỏ GCP và `g08va.duckdns.org` trỏ AWS. Kiểm HTTPS, WSS và cookie phiên qua Caddy với route đích tạm giới hạn cho người vận hành. Dùng Terraform mở TCP 80/443, giữ chứng chỉ ACME do Caddy quản lý. Xác nhận tiến trình ghi AWS đã dừng rồi mở API GCP. Khi đích đã qua kiểm từ Internet, bật chuyển hướng tạm trên các trang web AWS. API AWS tiếp tục trả bảo trì.
6. Chạy smoke synthetic có nhãn và kiểm số booking, idempotency, REST, xác thực cookie và WSS. Theo dõi lỗi, CPU/RAM/đĩa và OTLP. Ghi thời điểm mở quyền ghi cùng LSN hoặc mốc backup có thể truy hồi. Ghi riêng thời điểm giao dịch thực đầu tiên nếu quan sát được.

## Quay lui

**Trước khi GCP nhận ghi production.** Khóa GCP và xác nhận dữ liệu vẫn ở mốc cutover. Khôi phục cấu hình web AWS để bỏ chuyển hướng, mở API và các worker cần thiết trên AWS, rồi kiểm tra công khai. Sau khi AWS hoạt động, có thể chuyển hướng web GCP sang trang đăng nhập AWS. Giữ nguyên IP của hai hostname.

**Sau khi GCP đã nhận ghi.** Khóa traffic ghi trên cả hai đích. Dừng worker trên GCP và sao lưu nhất quán PostgreSQL, Redis và sổ sử dụng từ GCP. Khôi phục thử bản GCP vào volume AWS mới hoặc áp delta có bằng chứng và thứ tự xác định. Đối chiếu bookings, hủy chuyến, consent, idempotency, users, sessions và sequence trên cả hai phía. Sau khi xác minh dữ liệu, bỏ chuyển hướng trên AWS và mở ghi ở AWS. Kiểm tra công khai trước khi bật chuyển hướng từ GCP sang AWS để tránh vòng lặp. Giữ cả hai bản gốc để xử lý giao dịch chưa đối soát. Nếu chưa thể xác minh tính đầy đủ, duy trì cửa sổ bảo trì và tiếp tục phục hồi.

## Bằng chứng diễn tập bổ sung

[Bảng kiểm điều kiện](GATES.vi.md) ghi lần restore snapshot và rollback có booking mới. Chứng chỉ Let's Encrypt cho `g08va.duckdns.org` đã được nạp trên rehearsal theo đường dẫn `/etc/caddy/tls/` và kiểm bằng CA hệ thống. Khóa riêng chỉ cho root và nhóm Caddy đọc. Chứng chỉ nhập thủ công hết hạn 26/02/2027 03:36 UTC. Trước cutover cần chốt gia hạn tự động khi ingress công khai đã được duyệt và hostname trỏ về GCP, hoặc tiếp tục DNS-01.

## Phát hành thủ công bằng GitHub Actions

Quy trình dưới đây dành cho stack WebSocket trước đây. Script chỉ thay API và web trong project cũ. Không dùng lệnh này để phát hành đồng bộ API, web, SFU và worker trên host Native đang phục vụ.

[Workflow CI/CD](../../.github/workflows/deploy.yml) kiểm thử, build và diễn tập cùng commit. Chỉ thao tác thủ công **deploy** trên main mới đề nghị VM áp dụng bản phát hành. Chọn **verify-iap** để kiểm tra OS Login qua Workload Identity Federation và IAP.

Quản trị viên cài [script đã review](deploy-production.py) từ bản đã chốt trên main. Script cần Python 3.12 và Docker Compose v2. Thư mục web production đang có mode 0777 tại thời điểm kiểm tra. Xác nhận Caddy đọc được thư mục rồi giới hạn quyền đường dẫn này trước khi bật deploy.

~~~bash
sudo install -o root -g root -m 0755 infra/terraform-gcp/deploy-production.py /usr/local/sbin/gsm08-deploy-production
sudo chmod 0755 /srv/gsm08-production-va2-map-20261208
sudo /usr/local/sbin/gsm08-deploy-production check
~~~

Dùng kết quả **verify-iap** để xác định user Linux của service account. Chỉnh sudoers qua **visudo**, thay DEPLOY_OS_USER bằng tên thực tế.

~~~sudoers
DEPLOY_OS_USER ALL=(root) NOPASSWD: /usr/local/sbin/gsm08-deploy-production check, /usr/local/sbin/gsm08-deploy-production ^deploy [0-9a-f]{40} [0-9]+ [0-9]+$
~~~

Tách runner chạy PR khỏi máy production trước khi bật quyền deploy. VM dùng token ngắn hạn qua stdin để tải đúng artifact do GitHub lưu cho run đã qua rehearsal trên main. Script đối chiếu SHA và checksum trước khi áp dụng, giữ nguyên các cấu hình đang chạy và chỉ tái tạo service api. Bản có thay đổi migration cần quy trình migration riêng.

Script lưu Compose cũ và web cũ theo run ID, rồi kiểm readiness và SHA của API lẫn web công khai. Nếu lỗi sau khi cập nhật, script khôi phục cả hai. Nếu máy bị tắt đột ngột hoặc rollback không thành công, dùng cặp bản sao .rollback-RUN_ID-ATTEMPT và image cũ để khôi phục. Chỉ tái tạo api trong project gsm08-gcp-live-va2. Giữ các bản sao đến hết cửa sổ nghiệm thu và dọn sau để tránh đầy đĩa.
