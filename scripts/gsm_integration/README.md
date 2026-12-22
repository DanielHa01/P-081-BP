# Chạy tích hợp FE–BE GSM-08

Bộ chạy dùng Chromium, Vite live, FastAPI và PostgreSQL. HTTP fixture mô phỏng VietMap Autocomplete, Place, Reverse và Route v4 cho `car` và `motorcycle`. Redirect loopback chỉ được cài trong tiến trình harness. Giá dùng PROJECT_DEMO và điều phối dùng SIMULATED. Chế độ mặc định kiểm voice-first và dùng `allow_manual_input` cho ca fallback. Hai chế độ pilot dùng quyền nhập địa chỉ công khai.

Chuẩn bị Python 3.11, Node/npm, dependencies trong requirements.txt và frontend/package-lock.json, Playwright Chromium, và một PostgreSQL localhost dành riêng cho test. Role PostgreSQL cần quyền tạo database. Truyền URI vào GSM_INTEGRATION_DB_ADMIN qua môi trường của terminal chạy harness, không lưu credential trong repo.

Từ root repo, trong terminal đầu tiên chạy PowerShell:

```powershell
$env:VITE_API_BASE_URL = 'http://127.0.0.1:58081'
npm --prefix frontend run dev:live -- --host 127.0.0.1 --port 5173 --strictPort
```

Trong terminal thứ hai, với venv đã kích hoạt và biến GSM_INTEGRATION_DB_ADMIN đã đặt, chạy:

```powershell
python -m scripts.gsm_integration.run
```

Harness tạo database tên ngẫu nhiên, chạy migration/seed, khởi động Uvicorn ở 127.0.0.1:58081 và xác nhận đường dẫn source. Booking mới phải trả HTTP 201 CONFIRMED khi worker dừng. Harness dọn database do chính lượt chạy tạo và kết thúc Uvicorn. Vite chạy trong terminal đầu tiên. Ảnh synthetic và log ở thư mục tạm được in lúc khởi động.

Khi dùng cổng Vite khác, đặt `GSM_INTEGRATION_UI` bằng origin loopback của Vite trong terminal thứ hai. Chromium dùng origin đó và runner chuyển cùng giá trị vào CORS của backend kiểm thử. Harness vào `/dev/login` để đăng nhập tài khoản seed.

Các ca bao gồm consent và giá theo option được chọn, tạo chuyến CONFIRMED khi worker dừng, lịch sử/đặt lại, phân quyền handoff, quote hết hạn, đội xe không đáp ứng và hai nhánh mất kết nối. Hai ca mất kết nối chủ động cắt request hoặc response qua browser interception để kiểm tra recovery trên backend thật.

Trong `pilot-fixture`, `GSM_INTEGRATION_SCENARIO=handoff` mở hai phiên trình duyệt độc lập với tài khoản khách và nhân viên. Nhân viên nhận ca từ hàng chờ, lưu hai địa chỉ từ tuyến trống, ghi nhận xác nhận miệng trước khi báo giá và ghi nhận đồng ý miệng trước khi đặt. Đổi điểm đến sau khi chọn phương án buộc xác nhận tuyến và lấy báo giá lại. Màn hình khách cập nhật hai điểm và mã chuyến, không gửi thao tác đặt xe. Ca kiểm hai lần bấm chỉ gửi một POST từ giao diện và phát lại cùng khóa nhận cùng mã HTTP 201, một bản ghi PostgreSQL trong lịch sử khách. Ca `handoff-inherited-route` kiểm nhân viên đọc lại tuyến đã xác nhận trước khi nhận ca và giữ nguyên mã, hạn báo giá hợp lệ.

Để chụp O1/O2 sáng và tối ở 1366×768 và 1440×900 với cả lớp bản đồ tổng hợp, đặt `VITE_VIETMAP_TILEMAP_KEY=synthetic-fixture-only` khi chạy Vite và `GSM_INTEGRATION_FIXTURE_MAP_STYLE=1`, `GSM_VERIFY_MAP_CANVAS=1` khi chạy harness. Các PNG `assisted-*` ở thư mục kết quả tạm. Ca kiểm thanh cuộn cấp tài liệu và các nút chính trong khung nhìn.

Ca `handoff` kiểm lịch sử từ tài khoản khách sau khi nhân viên đặt xe. Mở chi tiết và tải lại để đối chiếu mã chuyến, hai điểm, loại xe, giá và trạng thái **Đã xác nhận**. Tài khoản khách thứ hai không thấy chuyến trong danh sách và API chi tiết trả 404.

Đặt `GSM_INTEGRATION_MODE=pilot-fixture` và `GSM_INTEGRATION_SCENARIO=booking-cancellation` để đặt hai chuyến thử rồi hủy lần lượt từ màn nhận mã và màn chi tiết. Kịch bản kiểm màu và hover của nút hủy, ba nút C6 trong khung 1366 × 768, phản hồi API và trạng thái đã lưu. Ảnh trang và dialog nằm trong thư mục kết quả tạm.

Ca `support-live-location` dùng hai vị trí trình duyệt tổng hợp trong ca đã nhận. Ca kiểm nhân viên tự nhận điểm mới, phạm vi xem theo ca, dừng theo dõi khi tắt/chuyển màn hình/kết thúc, và chỉ lưu điểm đón sau khi chọn địa chỉ từ vị trí khách.

Đặt `GSM_RELAY_QA_OUTPUT` thành thư mục tạm khi chạy `human-relay-qa.cjs` để lưu O2 đang trao đổi qua micro tổng hợp ở hai giao diện và hai cỡ desktop. Kịch bản xác nhận tắt mic từ hai phía, bật lại và đóng socket, giải phóng micro khi kết thúc.

## Chế độ pilot

Đo GPS desktop với `python -m scripts.gsm_integration.gps_benchmark --samples 2 --profile prompt --profile prepared`. Đặt `GSM_TEST_DATABASE_URL` trỏ PostgreSQL QA, cài Chromium Playwright và chạy từ root. Bộ đo mở hai cổng loopback riêng, tạo schema ngắn hạn và dùng thao tác quyền/tọa độ công cộng giả lập trong Chromium. `--provider vietmap --profile prompt --samples 2` chạy reverse thật với key backend đã cấu hình. Dùng `--baseline-dir` trỏ thư mục chứa bản trước sửa của `BookingPanel.tsx`, `RoutePlanner.tsx`, `useBookingController.ts`, `pickup-position.ts` để so trước/sau trên cùng backend. Báo cáo chỉ ghi số lần và thời gian, không ghi địa chỉ hay tọa độ.

Với bản GPS tự điền, browser driver chờ trạng thái “Đã chọn” đã lưu trong phiên, kiểm một lần Reverse và một lần lưu điểm đón, rồi kiểm bấm lại và F5. Trường lịch sử `openToSuggestion` ở bản mới đo đến khi điểm đón đã lưu xuất hiện. Bản cũ đo đến khi hiển thị danh sách gợi ý để khách tự chọn.

- `GSM_INTEGRATION_MODE=fixture` (mặc định) kiểm thử voice-first với HTTP fixture và quyền fallback được cấp qua cổng tin cậy.
- `GSM_INTEGRATION_MODE=pilot-fixture` kiểm thử cùng các lỗi có kiểm soát bằng quyền REST public của pilot. Không cấp fallback qua harness.
- `GSM_INTEGRATION_MODE=pilot-provider` dùng VietMap thật cho cả hai loại xe. Dùng `.env` có key server, `frontend/.env.local` có key tile/style hợp lệ, rồi đặt `GSM_PILOT_PICKUP` và `GSM_PILOT_DROPOFF` bằng hai điểm công cộng trong vùng. Ca mặc định `provider-smoke` chọn gợi ý qua UI, kiểm ghim và attribution trong hai theme, rồi đổi loại xe trên cùng báo giá. Trên desktop 1440×900, đổi qua lại hai loại xe rồi chọn “Chỉ xem giá”. Harness kiểm một POST quote và 0 booking. Xem [cấu hình provider](../../docs/project/vietmap/RUNBOOK.md).

## VietMap

`fixture` và `pilot-fixture` chọn `VIETMAP` với key synthetic. Server fixture nhận request VietMap qua redirect đã bỏ query chứa key. Database tạm được kiểm tra prefix. Assertions Chromium kiểm category, mode và quãng đường riêng. Receipt và recovery đi qua FastAPI và PostgreSQL thật.

Các ca pilot-fixture còn kiểm tra candidate GPS qua reverse fixture, đổi SELF/OTHER, booking xe máy và phục hồi quote khi nhân viên nhận cuộc gọi. Harness chỉ coi API sẵn sàng khi chính process Uvicorn của lượt chạy đã bind thành công; nếu cổng 58081 đang bị chiếm, giải phóng cổng trước khi chạy lại.

Tiến trình Chromium mặc định có 240 giây để hoàn tất các ca đã chọn. Có thể đặt `GSM_INTEGRATION_BROWSER_TIMEOUT_S=480` khi chạy nhiều ca trong cùng một lượt. Giá trị hợp lệ là số nguyên từ 1 đến 900 giây. Các giới hạn chờ và điều kiện kiểm tra của từng thao tác Playwright giữ nguyên.

`GSM_INTEGRATION_SCENARIO=route-preview` chạy riêng C1–C3, bao gồm gợi ý bằng bàn phím, đổi engine, thử lại, đảo điểm và chỉ xem giá. Khi FE có key tile VietMap hợp lệ, đặt `GSM_VERIFY_MAP_CANVAS=1` để kiểm ghim và tuyến hiển thị. Ảnh C3 sáng và tối ở thư mục kết quả tạm. Tuyến trong ca này dùng fixture tổng hợp.
