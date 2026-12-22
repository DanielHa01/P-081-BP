# Hạ tầng GSM-08 trên GCP

Root Terraform riêng cho `gsm-08` tại Singapore. Đọc [báo cáo](REPORT.vi.md) và [runbook](RUNBOOK.vi.md) trước khi chạy. Mặc định firewall chỉ cho IAP tới SSH. Hai biến CIDR phục vụ truyền artifact khẩn cấp và quản trị tạm đều để trống. Mỗi lần dùng, chỉ nhập một IPv4 /32 vào plan đã review và lập plan thu hồi sau khi hoàn tất.

## Terraform

Chạy PowerShell từ root repository. Giữ state, plan, provider cache và các file lớn trên D.

```powershell
$root = 'D:/Dev/vinai/build-phase/gsm08-production-migration'
New-Item -ItemType Directory -Force "$root/terraform-data" | Out-Null
$env:TF_DATA_DIR = "$root/terraform-data"
$env:GOOGLE_OAUTH_ACCESS_TOKEN = gcloud auth print-access-token --quiet
try {
  terraform -chdir=infra/terraform-gcp init -input=false
  terraform -chdir=infra/terraform-gcp validate
  terraform -chdir=infra/terraform-gcp plan -input=false "-state=$root/gcp.tfstate" "-out=$root/gcp.plan"
  terraform -chdir=infra/terraform-gcp show "$root/gcp.plan"
  # Áp dụng đúng plan sau khi kiểm phạm vi tài nguyên.
  terraform -chdir=infra/terraform-gcp apply -input=false "-state=$root/gcp.tfstate" "$root/gcp.plan"
} finally {
  Remove-Item Env:GOOGLE_OAUTH_ACCESS_TOKEN -ErrorAction SilentlyContinue
}
```

Nếu Compute endpoint mặc định timeout, dùng `GOOGLE_COMPUTE_CUSTOM_ENDPOINT=https://www.googleapis.com/compute/v1/` cho provider và `CLOUDSDK_API_ENDPOINT_OVERRIDES_COMPUTE` tương ứng cho gcloud. Đối chiếu tài nguyên và tạo plan mới sau lỗi apply.

## Production GCP

[Runbook production](RUNBOOK.vi.md) mô tả host chạy Native LiveKit đang phục vụ tên miền **gsm08-p081.duckdns.org**, cùng quy trình phát hành, kiểm tra và khôi phục. Phần Terraform ở trên thuộc bộ cấu hình của đợt migration. Đối chiếu state với tài nguyên đang chạy trước khi áp dụng.

### Ghi chép cutover tháng 12/2026

`gsm-va2.duckdns.org` phục vụ production trên Compose `gsm08-gcp-live-va2`. Caddy tự quản lý chứng chỉ ACME. Khi lập plan cho production đang hoạt động, truyền `-var=production_public_ingress=true` để giữ TCP 80/443. `preview_client_cidr` chỉ dùng cho bản thử cô lập.

AWS giữ địa chỉ `g08va.duckdns.org` để quay lui. Các trang web tại địa chỉ này trả 302 sang trang đăng nhập GCP. API và worker ghi trên AWS đã dừng.

## Artifact và Compose

Các bước sau dùng cho rehearsal migration.

1. Tạo khóa/cert CMS chỉ cho đợt truyền tại VM đích trong thư mục root-only. Chuyển cert công khai sang EC2 qua SSM. Dùng `export-rehearsal.sh` với cert. Script mở máy chủ ciphertext trên loopback trong thời gian hữu hạn. Kiểm checksum từ SSM. Chuyển ciphertext qua kênh quản trị đã xác thực. Ghi checksum nguồn của hai file vào `source.sha256` với tên `payload.cms` và `backend-image.cms`.
2. Dùng `restore-rehearsal.sh` và `load-backend.sh` trên GCP, mỗi script nhận thư mục chứa checksum và gói tương ứng. Dùng `compare-restore.py` với plain data dump từ archive và từ container restore. Giữ cả hai file trung gian trong thư mục root-only và xóa sau khi đối chiếu.
3. Khởi động relay `otel/opentelemetry-collector-contrib@sha256:3bc07732530c87c53f9103b01a3afed972fdeba26087a590c1098781736e58c2` với `--network host` và mount `otel-relay.yml` chỉ đọc. Relay chỉ lắng nghe trên bridge của app và gửi tới Ops Agent ở `127.0.0.1:4317`.
4. Chạy `deploy-rehearsal.sh` với đường dẫn `compose.gcp-rehearsal.yml`. Bản này dùng database mới, thông tin đăng nhập synthetic và SMTP loopback. Kiểm tra khai báo provider và version từ image thực chạy. Dùng `Caddyfile.rehearsal` cho HTTPS loopback bằng CA test. Release production cần cấu hình riêng được duyệt trong cửa sổ cutover.

Windows cần chuẩn hóa shell script sang LF trước khi truyền. Giữ AWS làm nguồn cuối cùng của full backup. Khóa giải mã rehearsal trong `/run` có vòng đời theo VM.
