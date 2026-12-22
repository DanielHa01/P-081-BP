# Cấu hình edge Native LiveKit cho production

Các mẫu này dùng với [Compose release](../compose.release.example.yml) và [manifest runtime](../../../src/gsm/native_release_manifest.json). Việc đổi listener TCP 443, cấp chứng chỉ và bật firewall cần được duyệt riêng. Giai đoạn T5 xác minh cấu hình và đường truyền trên môi trường thử nghiệm.

## Thông số theo môi trường

| Biến hoặc đầu vào | Nguồn giá trị |
|---|---|
| Web hostname và TURN hostname | Hai DNS name riêng trỏ về IPv4 tĩnh đã xác minh. Đồng bộ web origin, caption origin và địa chỉ WSS frontend/API với hostname web. |
| `GSM_NATIVE_WEB_HOST`, `GSM_NATIVE_EDGE_BIND_IPV4` | Canonical web hostname và IPv4 của NIC trên VM. Caddy host đọc các biến từ môi trường systemd. |
| `GSM_NATIVE_API_LOOPBACK`, `GSM_NATIVE_WEB_ROOT` | API loopback hiện có và thư mục chứa frontend đã kiểm provenance. Xác minh trên host đích trước khi render cấu hình Caddy. |
| `GSM_NATIVE_SFU_CONFIG`, `GSM_NATIVE_SNI_CONFIG` | Hai đường dẫn tuyệt đối đến YAML LiveKit và cấu hình HAProxy đã render. |
| `GSM_NATIVE_SFU_ENV_FILE` | Tệp chỉ SFU đọc được chứa `LIVEKIT_KEYS`. API và worker có cấu hình riêng theo manifest. |
| `GSM_NATIVE_TURN_CERT_DIR` | Thư mục chứng chỉ TURN chứa `fullchain.pem` và `privkey.pem`, mount read-only. Dùng chứng chỉ công khai đúng SAN, xác minh quyền đọc của tiến trình SFU và quy trình reload khi renew. |
| `GSM_NATIVE_SFU_IMAGE`, `GSM_NATIVE_SNI_IMAGE` | Digest đã duyệt cho LiveKit và HAProxy. HAProxy dùng host networking. |

```sh
python infra/livekit-acceptance/production-edge/render.py \
  --web-host "$WEB_HOST" --turn-host "$TURN_HOST" \
  --bind-ipv4 "$NIC_IPV4" --public-ipv4 "$RESERVED_IPV4" \
  --output "$RELEASE_EDGE_DIR"
```

## Đường truyền và kiểm tra trước cutover

- HAProxy nghe trên NIC TCP 443 và phân luồng theo SNI. HTTPS/WSS đi tới Caddy loopback 8443 với PROXY v2 để giữ địa chỉ client. TURN TLS đi tới LiveKit qua loopback 5349, giữ nguyên TLS. SNI ngoài hai hostname cấu hình bị từ chối.
- Caddy host giữ HTTP 80 để chuyển hướng HTTPS và phục vụ ACME HTTP-01. Xác minh HTTP-01, vòng đời chứng chỉ của cả hai hostname và yêu cầu reload SFU khi thay chứng chỉ trên môi trường cô lập trước cutover.
- Caddy chuyển nguyên đường dẫn `/rtc` và `/rtc/*` đến SFU loopback 17880. Các đường dẫn API công khai, đăng nhập và human relay tiếp tục qua API loopback. Twirp, API worker nội bộ, metrics và QA chỉ dùng trên mạng nội bộ.
- Xác minh Uvicorn chỉ tin proxy Caddy qua ingress loopback thực tế và đo IP mà API thấy khi có PROXY v2. Thử các dạng path khác chuẩn cho route nội bộ và browser auth/human relay. Giữ policy công khai hiện có cho OpenAPI và API công khai trong hợp đồng, gồm đăng nhập. Xác minh preset và luồng đăng nhập lúc duyệt cutover.
- Rule Terraform dành riêng cho VM production. Duyệt và bật `production_native_media_ingress` cho UDP 3478/7882. Bật thêm `production_native_rtc_tcp_ingress` khi dùng TCP 7881 làm fallback. Các biến mặc định tắt. Xác minh GCP firewall, firewall trên host và port publish. Không mở cổng SFU HTTP 7880, 17880 hoặc TURN backing 5349 ra Internet.
- Ghép Compose release với `compose.edge.example.yml` và cấu hình PostgreSQL/Redis đã duyệt. Kiểm tra effective compose, tài nguyên, secret bindings, policy `NONVOICE_PILOT`, application events, caption origin và các consent provider theo manifest.
- Trước cutover, kiểm tra Caddy validate, HAProxy check, HTTPS, WebSocket, `/rtc/validate` và health/readiness. Kiểm từ mạng độc lập với xác thực LiveKit thật, ghi candidate pair cho direct UDP, TURN/UDP và TURN/TLS-only cùng RTP hai chiều. Chứng chỉ hợp lệ hay TURN Allocate trả challenge 401 mới xác nhận listener.
- Xác nhận DNS A/AAAA phù hợp listener IPv4. Thử quyền truy cập relay tới peer mạng riêng, loopback và metadata, xác nhận TURN không chuyển tiếp trái phạm vi. Ghi nhận giới hạn kết nối edge, tải SFU và chính sách lưu log trước khi mở public.
- Lưu Caddy config, mount, port ownership, digest, firewall và lệnh khôi phục của production hiện tại. Việc chuyển TCP 443 cần cửa sổ bảo trì. Nếu smoke không đạt, quy trình rollback phải trả 443 về listener cũ và khôi phục cấu hình edge, firewall cùng digest cũ.
- Chuẩn bị SFU và xác minh các listener nội bộ trước. Trong cửa sổ được duyệt, chuyển Caddy sang 8443, xác minh 443 đã rảnh rồi mới khởi động HAProxy. Khi rollback, dừng HAProxy trước khi nạp cấu hình Caddy cũ. Giữ `production_public_ingress=true` khi áp Terraform cho production đang chạy và duyệt plan nếu có bất kỳ thay đổi ngoài hai rule media mới.
