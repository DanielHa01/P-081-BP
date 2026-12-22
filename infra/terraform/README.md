# Triển khai GSM-08 trên một EC2

Terraform dựng một EC2 Ubuntu 24.04 x86_64 trong subnet public có sẵn, gắn Elastic IP và cấp quyền kết nối qua SSM Session Manager. Mặc định dùng `t3.medium` và ổ gp3 mã hóa 30 GiB. Cloud-init cài Docker, Compose và Caddy. Caddy nhận HTTP/HTTPS, phục vụ `/srv/gsm08` và chuyển API lẫn WebSocket tới `127.0.0.1:8000`.

## Mốc pilot đang chạy, kiểm ngày 29/11/2026

Hai artifact dưới đây nằm trong repository Docker Hub `ama2352/gsm08`. Lần đối chiếu EC2 xác nhận mã trong `src/` và `prompts/` khớp working tree và 33 file web do Caddy phục vụ khớp web image. Hai image được build trước commit hạ tầng này. Chức năng tự ngắt lời đang tắt trong cấu hình pilot.

| Artifact | Digest |
| --- | --- |
| API | `sha256:c0ba52ca4e684f74fdbb4969955a7a87cec6b76a41db41b9d7e802b0df5c9e6c` |
| Web | `sha256:4f1808c3e771b2bcc57cdcce3273ae5f3bffc92a26343bae76ebea838e8a3404` |

## Dựng máy

1. Đăng nhập AWS CLI bằng profile của dự án. Cài Session Manager plugin trên máy thao tác và dùng tài khoản có quyền tạo EC2/IAM, gắn Elastic IP và mở SSM session. Chọn subnet có đường IPv4 ra Internet Gateway. [Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html)
2. Trong thư mục này, sao chép `terraform.tfvars.example` thành `terraform.tfvars`, rồi điền AWS account ID, region, subnet ID và domain demo. Giữ Terraform state trong nơi lưu trữ riêng tư. Module mặc định dùng state local.
3. Chạy các lệnh sau. Sau khi xem plan và đồng ý tạo tài nguyên tính phí, chạy `terraform apply`.

   ```text
   terraform init
   terraform plan
   terraform apply
   terraform output -raw public_ip
   terraform output -raw session_command
   ```

4. Tạo DNS record `A` trỏ domain demo tới `public_ip`. Chạy lệnh từ output `session_command`, rồi kiểm `sudo cloud-init status --wait` và `sudo systemctl status caddy docker`. Nếu DNS vừa được tạo, đợi DNS cập nhật để Caddy lấy chứng chỉ.

## Đưa ứng dụng lên

### Cấu hình một lần

1. Tạo **một repository public** trên Docker Hub trong namespace được team phép dùng, ví dụ `team/gsm08`. Repo chứa cả tag `api-*` và `web-*`. Máy build cần quyền push. EC2 kéo image mà không cần đăng nhập. Images public có thể được tải bởi bất kỳ ai. [Quyền truy cập Docker Hub](https://docs.docker.com/docker-hub/repos/manage/access/)
2. Kiểm output `terraform output -raw deploy_document` trong thư mục này. Nếu môi trường chưa có `GSM08-Pilot-Deploy`, chạy `terraform plan` và `terraform apply` để đăng ký. AWS profile chạy script cần quyền `ssm:SendCommand` trên máy và document này, cùng `ssm:ListCommandInvocations` để theo dõi kết quả.
3. Mở một phiên EC2 Session Manager để đặt tên repository được phép và cấu hình app. Thay `team/gsm08` bằng repository đã tạo.

   ```bash
   sudo install -d -m 0700 /etc/gsm08
   printf '%s\n' 'team/gsm08' | sudo tee /etc/gsm08/dockerhub-repository >/dev/null
   sudo touch /etc/gsm08/pilot.env
   sudo chmod 0600 /etc/gsm08/pilot.env
   sudoedit /etc/gsm08/pilot.env
   ```

   Điền `GSM_PG_PASSWORD`, `GSM_JWT_SECRET`, `OTP_HMAC_SECRET`, `VIETMAP_API_KEY` và các biến SMTP của môi trường. Script deploy điền origin, image và proxy IP. Giữ secrets trên EC2. [Biến backend](../../.env.example) · [Runbook OTP](../../docs/project/otp-auth/RUNBOOK.md)

### Phát hành từ máy build

Chạy từ gốc checkout muốn phát hành. Máy build cần Docker đang chạy ở chế độ Linux containers và đã `docker login` bằng tài khoản có quyền push.

```powershell
.\infra\terraform\publish-pilot.ps1 -Repository 'team/gsm08' -TilemapKey '<public-tilemap-key>'
```

Nếu Windows PowerShell đang dùng chính sách mặc định chặn mọi script, mở một phiên có chính sách `RemoteSigned` ở phạm vi process để chạy file local, hoặc dùng chính sách được tổ chức cấp.

Script build hai image cho `linux/amd64`, push vào Docker Hub rồi gửi digest tới EC2 qua SSM. EC2 kéo image, chạy migration và seed catalog mô phỏng, kiểm `/ready`, đưa frontend vào `/srv/gsm08` và kiểm `/login`. Web image đóng gói frontend và Compose, Caddy trên host tiếp tục phục vụ web. Kiểm OTP đến inbox, đăng nhập và refresh trang từ URL public.

Nếu demo có voice, chuẩn bị `/etc/gsm08/compose.voice.yml` rồi thêm `-Voice` khi phát hành. Script dùng override này riêng cho bản voice. Override đặt `GSM_VOICE_WS_URL=wss://<domain>/api/v1/voice-stream`, policy `VOICE_FIRST` để API cấp stream ticket, và cấu hình Google Cloud. Đặt DeepSeek key trong `pilot.env`. Mount ADC chỉ đọc từ một đường dẫn tuyệt đối và đặt `GOOGLE_APPLICATION_CREDENTIALS` cho container. Gắn volume cho sổ đếm usage để duy trì giới hạn qua lần recreate. [Mẫu cấu hình voice local](../../compose.mvp.yml)

Với Google Workload Identity Federation, tạo ADC dạng `external_account` bằng `create-cred-config --aws --enable-imdsv2`. Nếu file tải từ Google Console thiếu cấu hình IMDSv2, tạo lại bằng CLI. Dùng [Compose voice mẫu](compose.voice.yml.example), cập nhật domain và Google project nếu khác pilot hiện tại, rồi cài vào `/etc/gsm08/compose.voice.yml`. Kiểm tra subnet metadata trong mẫu còn trống. Mẫu giữ `GOOGLE_CLOUD_QUOTA_PROJECT` rỗng để Google dùng project mặc định của service account và tránh lỗi `USER_PROJECT_DENIED` khi đổi token.

Trước khi đặt `enable_google_wif = true`, cài [script chặn metadata](imds-guard.sh) tại `/usr/local/sbin/gsm08-imds-guard` với mode `0755`, và [service systemd](gsm08-imds-guard.service) tại `/etc/systemd/system/gsm08-imds-guard.service` với mode `0644`. Chạy `sudo systemctl daemon-reload`, `sudo systemctl enable --now gsm08-imds-guard.service` rồi kiểm service active. Firewall lọc IPv4 metadata chuyển tiếp và chỉ cho bridge `br-gsm08-imds` với IP `172.29.250.2` của API đi qua. Host vẫn dùng metadata cho SSM. Voice deploy kiểm firewall trước khi khởi động API.

Terraform giữ IMDSv2 bắt buộc khi đổi hop limit từ 1 lên 2. Sau khi apply, xác nhận PostgreSQL và Redis không tới được metadata và API lấy được token Google. Kiểm WSS trên URL public, rồi thử một cuộc gọi trong ngân sách QA đã duyệt để xác nhận mic, STT và TTS. [Google Federation cho AWS](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-other-clouds) · [AWS IMDSv2 trong container](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instancedata-data-retrieval.html)

Compose volumes và dữ liệu ứng dụng nằm trên ổ EC2. Sao lưu PostgreSQL và dữ liệu cần giữ trước khi thay hoặc hủy instance. Cloud-init chạy ở lần boot đầu. Khi đổi hostname trên máy đã dựng, cập nhật `/etc/caddy/Caddyfile`, cấu hình app và DNS cùng lúc.

## Kiểm tra Terraform

```text
terraform fmt -check -recursive
terraform validate
terraform test
```

`terraform test` dựng plan bằng AWS provider giả lập. Kiểm tra này không tạo tài nguyên hay chạy cloud-init trên AWS.
