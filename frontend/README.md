# GSM-08 Frontend

Dùng Node.js từ 22.19 và npm với lockfile trong thư mục này. Mở màn đăng nhập để bắt đầu luồng khách hoặc tổng đài viên. Backend xác định vai trò và quyền truy cập từng chuyến, cuộc gọi và ca hỗ trợ.

Bản chính chạy trên Docker ở `http://localhost:8080/login`. Để sửa giao diện trên Vite, nạp các biến `VITE_*` công khai từ cấu hình chung của nhóm vào môi trường chạy Vite, đặt `VITE_API_BASE_URL=http://localhost:8080`, chạy các lệnh dưới đây từ thư mục `frontend/`, rồi mở `http://localhost:5173/login`. [Hướng dẫn hai cổng](../docs/project/LOCAL_DOCKER.md#dùng-vite-5173-với-api-docker-8080)

```bash
npm ci
npm run dev
```

Lệnh development mặc định và `npm run dev:live` dùng gateway live. `npm run dev:demo` mở demo mô phỏng để kiểm thử. Bản đồ dùng VietMap GL JS với nguồn VietMap và `VITE_VIETMAP_TILEMAP_KEY` (key public giới hạn origin); không đặt token server vào frontend. Thiếu token hoặc tải lỗi thì hiện bản đồ minh họa. Voice provider vẫn cần kiểm chứng. Đọc [context](../PROJECT_CONTEXT.md), [API contract](../docs/contracts/apicontract.md), [FE spec](../docs/project/frontend.md), [FE handoff](../docs/project/FE_HANDOFF.md) và [AGENTS.md](AGENTS.md).

## Tìm mã nguồn và hợp đồng

| Phần cần sửa | Nơi bắt đầu |
|---|---|
| Router, provider và bố cục chung | [src/app](src/app/) |
| Các màn khách hàng và tổng đài viên | [src/pages](src/pages/) |
| Đăng nhập, đặt xe, lịch sử, chuyển tổng đài, thoại | [src/modules](src/modules/). Mỗi module công bố API qua `index.ts`. |
| HTTP, cấu hình trình duyệt và UI dùng chung | [src/shared](src/shared/) |
| Hợp đồng FE/BE theo operation | [OpenAPI](../docs/contracts/reference/openapi.json) và [quy tắc REST](../docs/contracts/apicontract.md) |
| Ticket, sự kiện và vòng đời phiên thoại | [Hợp đồng Voice](../docs/contracts/voicecontract.md) và [bàn giao tích hợp Voice](../docs/project/VOICE_AGENT_HANDOFF.md) |

Báo giá, phân xe, quyền nhận ca và kết quả đặt chuyến do API quyết định. Khi mất phản hồi của một lệnh đặt xe, đối chiếu kết quả theo khóa idempotency đã gửi trước khi thử lại. Các nút thu gọn/mở rộng chỉ đổi bố cục. Module voice quản lý microphone, kết nối và âm thanh của phiên.

## Tệp công khai, asset và kiểu API

Đặt tệp cần URL trực tiếp trong `public/`; Vite sao chép nội dung này vào bản phát hành. Import ảnh, biểu tượng và font dùng trong component từ `src/shared/assets/`. Mascot dùng bản export GSM-08 đã duyệt; ảnh xe và radar nằm trong module booking. Hai bộ font Inter và Plus Jakarta Sans có tập Latin và tiếng Việt, kèm [giấy phép OFL](public/licenses/). Chỉ dùng dữ liệu công khai trong các asset được phân phối cho trình duyệt.

Khi cập nhật kiểu dữ liệu REST, đối chiếu operation trong [OpenAPI](../docs/contracts/reference/openapi.json). Nếu sinh TypeScript tự động, dùng schema đã review làm đầu vào. Hợp đồng sự kiện WebSocket nằm trong tài liệu Voice riêng.

## Kiểm tra trước PR

Từ `frontend/`, chạy `npm run check` để kiểm TypeScript, lint, unit test và build. Cài Chromium bằng `npx playwright install chromium`, sau đó chạy `npm run test:e2e` và `npm run test:e2e:live`. Bộ đầu khởi động Vite ở chế độ demo, có thể đặt `GSM_DEMO_PORT` sang cổng trống khi 5173 đang phục vụ UI. Bộ sau dùng cổng 5174 và có các ca dùng phản hồi API kiểm thử. Để kiểm tích hợp, thao tác bằng hai phiên khách và tổng đài viên qua API local như hướng dẫn trong [bàn giao frontend](../docs/project/FE_HANDOFF.md).
