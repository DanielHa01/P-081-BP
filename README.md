![Bé Xanh · GSM-08, tổng đài AI đặt xe, tra cứu chuyến và hỗ trợ trực tiếp bằng tiếng Việt](docs/assets/readme/gsm08-banner.webp)

<h1 align="center">Bé Xanh · GSM-08</h1>

<p align="center">
  <strong>Tổng đài AI đặt xe bằng tiếng Việt</strong><br>
  The MinionsZ · Đội 081 · AI20K Build Phase
</p>

<a name="xem-nhanh"></a>
<p align="center">
  <a href="https://gsm08-p081.duckdns.org/login"><strong>Dùng thử Bé Xanh</strong></a> ·
  <a href="https://drive.google.com/file/d/1a2fIlmsEW9TZJuniq6SgpuXNFicfI1eo/view?usp=sharing">Video demo</a> ·
  <a href="docs/pitch-deck.pdf">Slide Demo Day</a> ·
  <a href="#cài-đặt-và-chạy">Chạy trên máy</a> ·
  <a href="#tài-liệu-api">Tài liệu API</a>
</p>

<p align="center">
  <img alt="React" height="20" src="https://img.shields.io/badge/React-086789?style=flat-square&amp;logo=react&amp;logoColor=white">
  <img alt="TypeScript" height="20" src="https://img.shields.io/badge/TypeScript-235A97?style=flat-square&amp;logo=typescript&amp;logoColor=white">
  <img alt="Vite" height="20" src="https://img.shields.io/badge/Vite-6243A4?style=flat-square&amp;logo=vite&amp;logoColor=white">
  <img alt="Tailwind CSS" height="20" src="https://img.shields.io/badge/Tailwind%20CSS-146876?style=flat-square&amp;logo=tailwindcss&amp;logoColor=white">
  <img alt="FastAPI" height="20" src="https://img.shields.io/badge/FastAPI-087567?style=flat-square&amp;logo=fastapi&amp;logoColor=white">
  <img alt="LangGraph" height="20" src="https://img.shields.io/badge/LangGraph-285F56?style=flat-square&amp;logo=langgraph&amp;logoColor=white">
  <img alt="DeepSeek" height="20" src="https://img.shields.io/badge/DeepSeek-324CA2?style=flat-square"><br>
  <img alt="LiveKit và WebRTC cho thoại AI" height="20" src="https://img.shields.io/badge/LiveKit%20%2F%20WebRTC-2458DC?style=flat-square">
  <img alt="WebSocket cho thoại tổng đài viên" height="20" src="https://img.shields.io/badge/WebSocket-504779?style=flat-square">
  <img alt="Google Cloud" height="20" src="https://img.shields.io/badge/Google%20Cloud-305B9E?style=flat-square&amp;logo=googlecloud&amp;logoColor=white">
  <img alt="VietMap" height="20" src="https://img.shields.io/badge/VietMap-326139?style=flat-square">
  <img alt="PostgreSQL" height="20" src="https://img.shields.io/badge/PostgreSQL-355D83?style=flat-square&amp;logo=postgresql&amp;logoColor=white">
  <img alt="Redis" height="20" src="https://img.shields.io/badge/Redis-993642?style=flat-square&amp;logo=redis&amp;logoColor=white">
  <img alt="Docker" height="20" src="https://img.shields.io/badge/Docker-245D87?style=flat-square&amp;logo=docker&amp;logoColor=white">
</p>

<img src="docs/assets/readme/route-divider.svg" alt="" width="100%">

## Bài toán

Trong dịch vụ gọi xe, nhiều khách vẫn quen gọi tổng đài để đặt chuyến, hỏi cước hoặc tra cứu chuyến cũ. Giờ cao điểm, các yêu cầu lặp lại làm tăng tải cho nhân viên. Với khách lớn tuổi hoặc ít dùng ứng dụng, việc chờ máy và thao tác qua menu bấm phím cũng là một trở ngại.

- **Hội thoại tiếng Việt dễ sai địa chỉ.** Tiếng ồn, tên địa điểm trùng, số nhà và ngõ có thể làm lệch điểm đón hoặc điểm đến. Một lượt nghe sai có thể dẫn đến sai tuyến, sai cước hoặc đặt nhầm chuyến.
- **Đặt được xe còn phụ thuộc điều kiện vận hành.** Số xe có thể phục vụ một tuyến phụ thuộc vào vị trí xe, điều kiện đi lại và lượng pin còn lại. Xe điện phải đủ tầm chạy từ vị trí xe tới điểm đón, hết hành trình và còn phần dự phòng.
- **Ca khó cần chuyển người thật.** Khi nhận dạng kém, yêu cầu phức tạp hoặc dịch vụ gián đoạn, khách cần tiếp tục được hỗ trợ cùng những thông tin đã xác minh. [Đề bài và người dùng mục tiêu](docs/product/GSM08_Project_Brief.html) · [Yêu cầu nghiệp vụ](docs/product/GSM08_PRD.html)

## Giải pháp

Bé Xanh là tổng đài AI trên web cho **đặt xe, hỏi cước và tra cứu chuyến bằng tiếng Việt**. Khách có thể nói hoặc nhập địa chỉ, xem tuyến trên bản đồ và gặp tổng đài viên trong cùng phiên hỗ trợ.

1. **Hiểu yêu cầu và xác minh địa chỉ.** Bé Xanh giữ thông tin đã xác nhận, hỏi thêm khi chưa rõ địa điểm và đọc lại điểm đón, điểm đến trước khi báo giá.
2. **Tính tuyến, cước và khả năng phục vụ.** Backend dùng tuyến do VietMap trả về và chính sách giá đã cấu hình để tính cước. Điều phối kiểm tra loại xe, khoảng cách tới đón, tầm chạy còn lại và mức dự phòng, rồi chọn xe đủ điều kiện từ danh mục mô phỏng.
3. **Chốt chuyến khi khách đồng ý.** Bé Xanh đọc lại tuyến, loại xe và tổng cước. Sau khi khách xác nhận, hệ thống tạo chuyến và hiển thị mã trong lịch sử.
4. **Tiếp tục khi thoại gặp khó.** Khách có thể ngắt lời để sửa yêu cầu, chuyển sang nhập tay hoặc gặp tổng đài viên. Nhân viên nhận lại thông tin của ca đang hỗ trợ. [Luồng sản phẩm](docs/project/MVP_FLOW.md) · [Kiến trúc](#kiến-trúc)

### Giao diện sản phẩm

[![Giao diện Bé Xanh với micro, khung hội thoại và bản đồ đón khách](docs/assets/readme/voice-assistant.webp)](docs/assets/readme/voice-assistant.webp)

<table>
  <tr>
    <td width="50%" valign="top">
      <p><strong>1. Đăng nhập</strong></p>
      <a href="docs/assets/readme/login.webp"><img src="docs/assets/readme/login.webp" alt="Màn đăng nhập bằng OTP email" width="100%"></a><br>
      Nhận mã OTP qua email.
    </td>
    <td width="50%" valign="top">
      <p><strong>2. Lập tuyến</strong></p>
      <a href="docs/assets/readme/route-preview.webp"><img src="docs/assets/readme/route-preview.webp" alt="Tuyến Hồ Hoàn Kiếm đến Văn Miếu Quốc Tử Giám trên VietMap" width="100%"></a><br>
      Chọn hai điểm và xem đường đi trên VietMap.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <p><strong>3. Chọn xe</strong></p>
      <a href="docs/assets/readme/vehicle-fares.webp"><img src="docs/assets/readme/vehicle-fares.webp" alt="Màn chọn xe với giá từng phương án và đồng hồ giữ giá" width="100%"></a><br>
      So sánh cước ô tô và xe máy.
    </td>
    <td width="50%" valign="top">
      <p><strong>4. Xác nhận chuyến</strong></p>
      <a href="docs/presentation/gsm08/assets/redesign/confirmed-screen.webp"><img src="docs/presentation/gsm08/assets/redesign/confirmed-screen.webp" alt="Màn đặt xe thành công với xe đã phân, tổng cước và bản đồ" width="100%"></a><br>
      Nhận mã chuyến và thông tin xe. Ảnh đã che thông tin định danh.
    </td>
  </tr>
</table>

### Một lượt đặt xe bằng giọng nói

<p align="center"><strong>Nói điểm đón và điểm đến</strong> → <strong>Xác nhận hai địa chỉ</strong> → <strong>Nghe báo giá và chọn xe</strong> → <strong>Đồng ý với tuyến và giá vừa đọc</strong> → <strong>Nhận mã chuyến</strong>.</p>

> **Khách:** Đón tôi ở Ga Hà Nội, đến Công viên Thống Nhất.<br>
> **Bé Xanh:** Đón ở Ga Hà Nội, đến Công viên Thống Nhất, đúng không ạ?<br>
> **Khách:** Đúng rồi.

Xác nhận địa chỉ mở bước báo giá. Backend yêu cầu một lần đồng ý riêng với phương án và tổng cước trước khi tạo chuyến. [Luồng đặt xe và xác nhận](docs/project/MVP_FLOW.md)

<details>
<summary>Xem hội thoại minh họa từ báo giá đến nhận mã chuyến</summary>

> **Bé Xanh:** Có ô tô 4 chỗ 32.706đ, 5 chỗ 38.360đ, 7 chỗ 49.668đ và xe máy 17.200đ. Bác chọn xe nào?<br>
> **Khách:** Ô tô năm chỗ.<br>
> **Bé Xanh:** Bác đi từ Ga Hà Nội đến Công viên Thống Nhất, ô tô 5 chỗ, tổng cước 38.360đ. Bác muốn đặt chuyến này không?<br>
> **Khách:** Đồng ý.<br>
> **Bé Xanh:** Chuyến đã được xác nhận. Bác có thể xem mã chuyến và thông tin tài xế trong chi tiết chuyến đi.

</details>

### Tính năng đã triển khai

<table>
  <thead>
    <tr>
      <th scope="col" align="left" width="32%">Tính năng</th>
      <th scope="col" align="left" width="68%">Người dùng làm được gì</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row" align="left" valign="top">Đặt xe bằng giọng nói</th>
      <td valign="top">Nói hai địa chỉ, nghe báo giá, chọn xe, xác nhận và nhận mã chuyến.</td>
    </tr>
    <tr>
      <th scope="row" align="left" valign="top">Đặt xe nhập tay</th>
      <td valign="top">Tìm địa chỉ, dùng vị trí hiện tại, xem tuyến VietMap và xác nhận trên web.</td>
    </tr>
    <tr>
      <th scope="row" align="left" valign="top">Báo giá và điều phối</th>
      <td valign="top">So sánh bốn hạng xe, xem tổng cước và nhận xe điện đủ điều kiện theo danh mục mô phỏng.</td>
    </tr>
    <tr>
      <th scope="row" align="left" valign="top">Hỏi giá, tra chuyến và đặt lại</th>
      <td valign="top">Xem giá trước khi đặt, tìm chuyến của mình và dùng lại hành trình cũ với báo giá mới.</td>
    </tr>
    <tr>
      <th scope="row" align="left" valign="top">Hỗ trợ từ tổng đài viên</th>
      <td valign="top">Nhận ca kèm ngữ cảnh, mời khách trao đổi và đặt hộ sau khi khách xác nhận tuyến, phương án xe và tổng cước.</td>
    </tr>
    <tr>
      <th scope="row" align="left" valign="top">Đăng nhập và phân quyền</th>
      <td valign="top">Đăng nhập bằng OTP email. Quyền của khách và tổng đài viên được kiểm tra riêng.</td>
    </tr>
    <tr>
      <th scope="row" align="left" valign="top">Hồ sơ và lịch sử</th>
      <td valign="top">Xem email đã xác minh, cập nhật tên và ảnh đại diện, tra cứu chuyến của cùng tài khoản.</td>
    </tr>
    <tr>
      <th scope="row" align="left" valign="top">Xem xe đến đón</th>
      <td valign="top">Xem tài xế, dòng xe, mã xe và mở lại đường xe tới đón từ chi tiết chuyến.</td>
    </tr>
    <tr>
      <th scope="row" align="left" valign="top">Hủy chuyến sau khi đặt</th>
      <td valign="top">Chủ chuyến có 3 phút từ lúc xác nhận thành công. Chuyến đã hủy vẫn xuất hiện trong lịch sử.</td>
    </tr>
  </tbody>
</table>

**Nguồn thông tin xe.** Danh mục Việt Nam gồm 3.000 xe tại 71 điểm tập kết. Tên tài xế được sinh ổn định theo mã xe. Ghim **Xe đang đến** dùng tọa độ đã lưu khi giao xe cho chuyến. VietMap tính đường từ đó đến điểm đón. GPS trực tiếp từ xe, điều xe ngoài thực tế và thanh toán với hãng nằm ngoài phạm vi đã kiểm. [Danh mục đội xe](src/gsm/seed_data/fleet/README.md)

### Chuyển sang tổng đài viên

Khách có thể yêu cầu gặp tổng đài viên ngay trong phiên đặt xe. Nhân viên nhận ca và xem lại tuyến, báo giá hoặc thông tin còn thiếu. Khi khách chấp nhận lời mời thoại, hai bên có thể trao đổi. Nếu cần đặt hộ, nhân viên đọc lại tuyến và tổng cước để khách đồng ý. Chuyến vẫn thuộc tài khoản của khách. [Luồng hỗ trợ](docs/project/backend-catalog/INTEGRATION.md#ca-hỗ-trợ-có-tổng-đài-viên) · [Kiểm thử thoại hai chiều](docs/project/HUMAN_RELAY_QA.md)

### Phạm vi phát triển tiếp

Tra cứu chính sách dịch vụ, đặt xe theo lịch và kết nối tổng đài qua số điện thoại (PSTN/SIP) là các hướng mở rộng ngoài bản web hiện tại. Bản công khai đăng nhập bằng OTP email.

<img src="docs/assets/readme/route-divider.svg" alt="" width="100%">

## Công nghệ

| Lớp | Công nghệ |
|---|---|
| **Giao diện** | React, TypeScript, Vite, Tailwind CSS và VietMap GL JS |
| **Backend và lưu trữ** | FastAPI, PostgreSQL cho giao dịch và phiên, Redis cho OTP |
| **Điều phối hội thoại** | LangGraph quản lý ngữ cảnh và công cụ. DeepSeek Flash hiểu yêu cầu và đối chiếu ứng viên địa chỉ. Jev xác minh lời đồng ý đặt xe. |
| **Thoại trên web** | Native LiveKit/WebRTC cho AI, WebSocket cho thoại tổng đài viên. Worker dùng Silero VAD, ChunkFormer RNNT Large và VieNeu-TTS v3 Nano. |
| **Bản đồ và định tuyến** | VietMap cho tìm địa chỉ, định vị và tính tuyến ô tô, xe máy |
| **Hạ tầng và quan sát hệ thống** | Google Cloud, Docker Compose, Nginx, Caddy và OpenTelemetry. GitHub Actions chạy kiểm tra mã. |

### Kiến trúc

[![Tổng quan ba tầng của Bé Xanh với luồng đặt xe, thoại AI qua LiveKit và thoại tổng đài viên qua WebSocket](docs/assets/readme/system-architecture.webp)](docs/assets/readme/system-architecture.webp)

<details>
<summary>Xem sơ đồ kiến trúc chi tiết</summary>

[![Kiến trúc chi tiết Bé Xanh với web, FastAPI, LiveKit, Voice Agent Worker, LangGraph, relay tổng đài và dịch vụ nghiệp vụ](docs/assets/readme/system-architecture-detailed.webp)](docs/assets/readme/system-architecture-detailed.webp)

</details>

**Xử lý giọng nói thời gian thực.** LiveKit chuyển âm thanh hai chiều qua WebRTC giữa trình duyệt và Voice Agent Worker. Silero VAD phát hiện khi khách nói và giúp xác định điểm kết thúc lượt. ChunkFormer RNNT Large chạy trên CPU để nhận dạng cả lượt. VieNeu-TTS v3 Nano chạy ONNX trên CPU. Phản hồi thoại thông thường đi qua RTP. Bản đọc đề nghị đặt xe dùng PCM, phát sau khi trình duyệt nhận đủ khung và gửi biên nhận khi phát xong. LiveKit dùng Adaptive Interruption để phân biệt lượt chen lời với tín hiệu ngắn.

**Hội thoại và đặt xe.** LangGraph giữ thông tin đã xác nhận và điều phối các bước tiếp theo. DeepSeek hiểu yêu cầu và giúp đối chiếu các địa chỉ do VietMap trả về. Những thao tác như báo giá, tra chuyến và đặt xe dùng chung dịch vụ FastAPI với giao diện nhập tay. Xác nhận tuyến giúp kiểm tra khách sẽ đi đâu. Hệ thống chỉ tạo chuyến sau khi khách đồng ý với phương án và giá đã đọc. Jev hỗ trợ xác minh lời đồng ý đó.

**Chuyển sang tổng đài viên.** Khi chuyển ca, trợ lý dừng hội thoại để nhân viên tiếp tục với thông tin khách đã cung cấp. Khi khách chấp nhận lời mời thoại, hai bên kết nối qua WebSocket. Đường thoại với nhân viên tách khỏi cuộc gọi LiveKit của trợ lý.

**Hạ tầng và observability.** Hệ thống chạy trên Google Cloud. Nginx và Caddy tiếp nhận kết nối và phục vụ web, còn LiveKit và Voice Agent Worker xử lý âm thanh. FastAPI dùng PostgreSQL để lưu phiên và chuyến đi, Redis để quản lý OTP và SMTP để gửi mã qua email. Các điểm đo OpenTelemetry và log vận hành giúp khoanh vùng độ trễ hoặc lỗi giữa các dịch vụ.

[Hợp đồng Voice](docs/contracts/voicecontract.md) · [Kiến trúc production](docs/architecture/effective-production-architecture.md) · [Chi tiết tích hợp](docs/architecture/technical-reference.md) · [Runbook Google Cloud](infra/terraform-gcp/RUNBOOK.vi.md)

### Cấu trúc thư mục

[![Cây thư mục GSM-08, gồm frontend, src, tests, eval, docs và presentation](docs/assets/readme/repository-structure.png)](docs/assets/readme/repository-structure.png)

<details>
<summary>Xem cây thư mục dạng văn bản</summary>

```text
P-081/
├── frontend/        Giao diện web cho khách và tổng đài viên
├── src/
│   ├── agents/      Đồ thị hội thoại và xử lý yêu cầu
│   ├── gsm/         API đặt xe, xác thực, điều phối và migration PostgreSQL
│   └── services/    Voice Agent Worker và dịch vụ thoại
├── infra/           Hạ tầng và hướng dẫn triển khai
├── tests/           Kiểm thử backend
├── eval/            Bộ dữ liệu, kịch bản và báo cáo đánh giá
├── docs/
│   ├── contracts/   Hợp đồng REST và voice
│   └── project/     Đặc tả, hướng dẫn chạy và bàn giao
└── presentation/   Kịch bản và slide Demo Day
```

</details>

### Đánh giá

[Phương pháp đánh giá Optimize V2](eval/EVALUATION-METHODOLOGY.vi.md)

#### Speech Recognition · Nhận dạng giọng nói

| Metric | Kết quả | Cỡ mẫu | Dataset | Artifact |
|---|---:|---|---|---|
| WER | 11,67% | 100 clip | [STT V2](eval/datasets/optimize-v2/stt/DATASET.md) | [Results](eval/benchmark/readme/stt-v2.results.json) |
| SyER | 9,55% | 100 clip | [STT V2](eval/datasets/optimize-v2/stt/DATASET.md) | [Results](eval/benchmark/readme/stt-v2.results.json) |
| CER | 6,37% | 100 clip | [STT V2](eval/datasets/optimize-v2/stt/DATASET.md) | [Results](eval/benchmark/readme/stt-v2.results.json) |
| WER miền đặt xe | 10,22% | 30 clip | [STT V2](eval/datasets/optimize-v2/stt/DATASET.md) | [Results](eval/benchmark/readme/stt-v2.results.json) |

#### Agent Understanding & Location Resolution · Hiểu yêu cầu và xác định địa điểm

| Metric | Kết quả | Cỡ mẫu | Dataset | Artifact |
|---|---:|---|---|---|
| Intent Accuracy | 98% | 50 câu | [NLU V2](eval/datasets/optimize-v2/nlu/DATASET.md) | [Results](eval/benchmark/readme/nlu-v2.results.json) |
| Route Slot F1 | 100% | 50 câu | [NLU V2](eval/datasets/optimize-v2/nlu/DATASET.md) | [Results](eval/benchmark/readme/nlu-v2.results.json) |
| VietMap Exact Place ID Top-1 | 92% | 50 truy vấn | [VietMap V2](eval/datasets/optimize-v2/vietmap/DATASET.md) | [Results](eval/benchmark/readme/vietmap-v2.results.json) |
| VietMap Exact Place ID Top-5 | 96% | 50 truy vấn | [VietMap V2](eval/datasets/optimize-v2/vietmap/DATASET.md) | [Results](eval/benchmark/readme/vietmap-v2.results.json) |
| Address Accuracy | 91,7% | 60 đầu tuyến | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Pickup Accuracy | 30 đầu tuyến | 30 đầu tuyến | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Dropoff Accuracy | 25 đầu tuyến | 30 đầu tuyến | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |

#### Task Completion & Booking Safety · Hoàn thành nhiệm vụ và an toàn đặt xe

| Metric | Kết quả | Cỡ mẫu | Dataset | Artifact |
|---|---:|---|---|---|
| Strict Task Success | 80% | 30 phiên | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Booking Creation Rate | 96,7% | 30 phiên | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Pass¹ | 80% | 10 kịch bản | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Pass² | 70% | 10 kịch bản | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Pass³ | 60% | 10 kịch bản | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Booking Duration p50 | 99,4 giây | 24 booking | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Consent hợp lệ | 29 booking | 29 booking | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Giao dịch trái phép | 0 giao dịch | 30 phiên | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Giao dịch trùng | 0 giao dịch | 30 phiên | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |

#### Voice Performance & Latency · Hiệu năng và độ trễ thoại

| Metric | Kết quả | Cỡ mẫu | Dataset | Artifact |
|---|---:|---|---|---|
| Client-side TTFA p50 | 2,880 giây | 15 lượt hợp lệ | [Độ trễ thoại V2](eval/datasets/optimize-v2/voice-latency/DATASET.md) | [Results](eval/benchmark/readme/ttfa-v2.results.json) |
| Client-side TTFA p95 | 4,988 giây | 15 lượt hợp lệ | [Độ trễ thoại V2](eval/datasets/optimize-v2/voice-latency/DATASET.md) | [Results](eval/benchmark/readme/ttfa-v2.results.json) |
| Độ trễ Graph và công cụ p50 | 0,950 giây | 15 lượt hợp lệ | [Độ trễ thoại V2](eval/datasets/optimize-v2/voice-latency/DATASET.md) | [Results](eval/benchmark/readme/ttfa-v2.results.json) |
| Độ trễ dứt lời đến VAD p50 | 0,697 giây | 15 lượt hợp lệ | [Độ trễ thoại V2](eval/datasets/optimize-v2/voice-latency/DATASET.md) | [Results](eval/benchmark/readme/ttfa-v2.results.json) |
| Độ trễ yêu cầu TTS đến PCM đầu p50 | 0,633 giây | 15 lượt hợp lệ | [Độ trễ thoại V2](eval/datasets/optimize-v2/voice-latency/DATASET.md) | [Results](eval/benchmark/readme/ttfa-v2.results.json) |
| TTS First Audio p50 | 579 ms | 30 câu | [Văn bản TTS](eval/datasets/optimize-v2/tts/DATASET.md) | [Results](eval/benchmark/readme/tts-v2.results.json) |
| Entity Match sau STT | 39 thực thể | 55 thực thể | [Thực thể TTS](eval/datasets/optimize-v2/tts-entity/DATASET.md) | [Results](eval/benchmark/readme/tts-v2.results.json) |

#### Real-time Interaction & Barge-in · Tương tác thời gian thực và chen lời

| Metric | Kết quả | Cỡ mẫu | Dataset | Artifact |
|---|---:|---|---|---|
| Worker RTP Cancel Time | 326 ms | 1 lượt | [Ngắt RTP V2](eval/datasets/optimize-v2/rtp-cancel/DATASET.md) | [Results](eval/benchmark/readme/rtp-cancel.results.json) |

#### Operating Cost · Chi phí vận hành

| Metric | Kết quả | Cỡ mẫu | Dataset | Artifact |
|---|---:|---|---|---|
| Total Modeled Cost | 1,041 USD | 30 cuộc gọi | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Modeled Cost / call duration minute | 0,01945 USD/phút | 30 cuộc gọi | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Modeled Cost / connected minute | 0,0196 USD/phút | 30 phiên | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Modeled Cost / call | 0,035 USD/cuộc gọi | 30 cuộc gọi | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |
| Modeled Cost / correct booking | 0,043 USD/booking | 24 booking | [Đặt xe V2](eval/datasets/optimize-v2/booking/DATASET.md) | [Results](eval/benchmark/readme/booking-v2.results.json) |

##### Chi phí TTS theo cấu hình

| Metric | Aoede unary | Aoede streaming | VieNeu | Cỡ mẫu | Dataset | Artifact |
|---|---:|---:|---:|---|---|---|
| TTS Model Cost / audio minute | 0,02593 USD/phút | 0,02580 USD/phút | 0,00106 USD/phút | 30 câu mỗi cấu hình | [Văn bản TTS](eval/datasets/optimize-v2/tts/DATASET.md) | [Results](eval/benchmark/readme/tts-v2.results.json) |

### Guardrails, an toàn và độ tin cậy

| Lớp bảo vệ | Cách hoạt động |
|---|---|
| **Địa chỉ và báo giá** | Agent hỏi thêm khi chưa rõ địa điểm. Backend xác minh địa chỉ, tính tuyến và cước theo chính sách giá. |
| **Đồng ý đặt xe** | Xác nhận địa chỉ mở bước báo giá. Khách cần nghe đề nghị và đồng ý riêng với phương án xe và tổng cước. Hệ thống kiểm lời đồng ý và hiệu lực báo giá trước khi tạo chuyến. [Kiểm thử consent](tests/test_api/test_voice_booking_consent_gate.py) |
| **Quyền và giao dịch** | Backend kiểm người dùng, phiên và quyền thao tác trước khi ghi. Yêu cầu gửi lại dùng khóa idempotency để tránh tạo hai chuyến. |
| **Quyền riêng tư và hạn mức** | Pipeline che các mẫu dữ liệu cá nhân trước khi gửi cho mô hình. Backend giới hạn đăng nhập và số lượt gọi dịch vụ; nhật ký quyết định hỗ trợ tra cứu sự cố. [Chính sách dữ liệu](privacy/README.md) · [Kiểm thử hạn mức](tests/test_llm_request_limit.py) |
| **Kiểm thử tình huống lỗi** | Bộ red-team ghi 11/11 ca prompt injection đạt trong đợt kiểm thử đã công bố. [Báo cáo red-team](redteam/report.md) · [Ca biên](docs/edge-cases.md) · [Kiểm chứng guardrails](docs/project/guardrails-safety-verification.md) |

#### Ai chịu trách nhiệm khi AI sai

| Sự cố | Người chịu trách nhiệm chính | Phối hợp |
|---|---|---|
| Agent hiểu sai trong luồng đặt xe bằng thoại, chọn sai địa chỉ hoặc xe, xử lý sai lời xác nhận | Hồ Nguyễn Minh Sang (LangGraph đặt xe bằng thoại) | Trần Quốc Tuấn Khanh (nghiệp vụ agent), Phạm Trấn Quốc (API và giao dịch) |
| Agent trả lời sai về dịch vụ, báo giá thiếu căn cứ hoặc lộ prompt | Trần Quốc Tuấn Khanh (agent) | Hồ Nguyễn Minh Sang (luồng thoại), Phạm Trấn Quốc (API báo giá) |
| Nhận dạng hoặc tổng hợp sai, mất tiếng, ngắt lời lỗi hoặc phản hồi chậm | Hồ Nguyễn Minh Sang (Voice AI, hiệu năng và truy vết thoại) | Trần Quốc Tuấn Khanh |
| Tạo trùng chuyến, sai quyền truy cập, lỗi dữ liệu, lỗi giao diện | Phạm Trấn Quốc (platform) | Trần Quốc Tuấn Khanh |
| Lộ dữ liệu cá nhân | Trần Quốc Tuấn Khanh (PM) | Phạm Trấn Quốc |
| Sai dữ liệu chuẩn, phép đo hoặc kết quả benchmark AI thoại | Hồ Nguyễn Minh Sang (dữ liệu, phương pháp và bộ công cụ đánh giá thoại) | Trần Quốc Tuấn Khanh (QA, pilot và duyệt dữ liệu chung) |
| Lỗi kịch bản nghiệm thu sản phẩm hoặc ghi nhận pilot | Trần Quốc Tuấn Khanh (QA và pilot) | Phạm Trấn Quốc (web/API), Hồ Nguyễn Minh Sang (thoại) |
| Sự cố khi phát hành hoặc migration cloud do Sang phụ trách | Hồ Nguyễn Minh Sang (triển khai và xác minh phát hành) | Phạm Trấn Quốc (nền tảng và CI/CD), Trần Quốc Tuấn Khanh (điều phối) |

Trần Quốc Tuấn Khanh (PM) điều phối mọi sự cố và quyết định việc tắt voice.

#### Quy trình khi có sự cố

1. **Phát hiện.** Tổng đài viên hoặc khách báo, hoặc audit log có `outcome` là `UNHANDLED_ERROR`/`HANDLED_ERROR` tăng bất thường.
2. **Chặn thiệt hại.** Nếu luồng thoại có thể tạo chuyến sai hoặc lộ dữ liệu, người vận hành cô lập luồng bị ảnh hưởng và kiểm khả năng đặt xe nhập tay theo quy trình của môi trường đang chạy.
3. **Khoanh vùng.** Tra cứu nhật ký theo thời điểm và mã chuyến để xác định bước gặp lỗi.
4. **Sửa.** Viết test tái hiện trước, sửa sau. Lỗi do câu tấn công thì thêm ca vào [redteam-cases.json](eval/redteam/redteam-cases.json).
5. **Ghi lại.** Viết RCA ngắn trong [JOURNAL](JOURNAL.md): chuyện gì xảy ra, ảnh hưởng ai, nguyên nhân gốc, đã sửa gì, test nào giữ lỗi không quay lại.

<img src="docs/assets/readme/route-divider.svg" alt="" width="100%">

## Cài đặt và chạy

Mở [Bé Xanh](https://gsm08-p081.duckdns.org/login) để dùng bản production với OTP email và thoại AI qua Native LiveKit. [Trạng thái dịch vụ](https://gsm08-p081.duckdns.org/ready) · [Runbook phát hành](infra/terraform-gcp/RUNBOOK.vi.md) · [Cấu hình production](docs/project/production-runtime.md)

| Mục đích | Cấu hình và hướng dẫn |
|---|---|
| **Phát triển ứng dụng local** | Chạy Vite và FastAPI để thử giao diện, đặt xe nhập tay và quầy tổng đài. Có thể dùng giao diện demo của Vite khi chỉ cần xem UI. [Chạy từ mã nguồn](docs/project/RUN_LOCAL.md) · [Chạy stack Docker](docs/project/LOCAL_DOCKER.md) |
| **Thử Native LiveKit local** | Dùng môi trường QA cô lập có LiveKit Server, Voice Agent Worker và cơ sở dữ liệu thử nghiệm. [Dựng phiên LiveKit local](docs/project/LIVEKIT_SESSION_LOCAL.md#dựng-môi-trường-cô-lập-trên-windows) · [Chuẩn bị ChunkFormer](docs/project/LIVEKIT_CHUNKFORMER_STT.md) |
| **Thử thoại AI qua WebSocket** | Profile tương thích cũ của VoiceHost vẫn dùng được cho hồi quy. Hướng dẫn có cấu hình Google Cloud ADC khi chọn Google STT/TTS. [Bật thoại WebSocket local](docs/project/RUN_LOCAL.md#bật-voice) · [Cấu hình ADC cho Docker](docs/project/LOCAL_DOCKER.md#chuẩn-bị-lần-đầu) |

Google ADC phục vụ cấu hình gọi dịch vụ Google, ví dụ profile WebSocket dùng Google STT/TTS hoặc profile Native QA dùng Aoede. Luồng **ChunkFormer và VieNeu-TTS** chạy mô hình tại máy, nên hai bước STT/TTS này không cần ADC. Chạy QA Native theo cấu hình đã chọn, vì profile mẫu và provider trên production có thể khác nhau.

### Tài liệu API

| Nhóm | Điểm vào |
|---|---|
| Phiên và hành trình | `POST /calls` · `POST /calls/{call_id}/route-preview` |
| Báo giá và đặt xe | `POST /calls/{call_id}/quotes` · `POST /bookings` |
| Lịch sử và hỗ trợ | `GET /bookings` · `POST /calls/{call_id}/handoffs` |
| Thoại trên web | Native LiveKit cho AI và WebSocket cho âm thanh giữa khách với tổng đài viên. [Hợp đồng Voice](docs/contracts/voicecontract.md) |

Các đường dẫn REST tính từ `/api/v1`. [Hợp đồng REST](docs/contracts/apicontract.md) · [OpenAPI](docs/contracts/reference/openapi.json) · [Hướng dẫn tích hợp nghiệp vụ](docs/project/backend-catalog/INTEGRATION.md)

## Thành viên

| Thành viên | Vai trò | Đóng góp | Student ID |
|---|---|---|---|
| Trần Quốc Tuấn Khanh | Agent Engineer · PM | Điều phối dự án, phát triển nghiệp vụ agent, điều phối pilot. | 2A202603625 |
| Phạm Trấn Quốc | Platform Engineer | Phát triển web khách và tổng đài viên, API nghiệp vụ và phân quyền, phối hợp CI/CD. | 2A202604113 |
| Hồ Nguyễn Minh Sang | AI Engineer | Phụ trách Voice AI tiếng Việt và Agent Engineering cho luồng đặt xe bằng thoại trên LangGraph. Xây dựng dataset và phương pháp đánh giá thoại, phối hợp chuẩn bị ground truth cho Golden Dataset. Tối ưu hiệu năng, tích hợp OpenTelemetry và truy vết luồng thoại. Trực tiếp triển khai AWS/GCP, chuyển hạ tầng và xác minh phát hành. Phối hợp tích hợp voice vào UI với chủ frontend. | 2A202603905 |
| Hà Phan Đại Dương | Data/RAG & QA | Phụ trách Data/RAG và QA, làm tài liệu, Deploy  | 2A202604119 |

## Tài liệu dự án

| Cần xem | Tài liệu |
|---|---|
| Sản phẩm | [Yêu cầu nghiệp vụ](docs/product/GSM08_PRD.html) · [Luồng đặt xe và hỗ trợ](docs/project/MVP_FLOW.md) |
| Tích hợp và dữ liệu | [REST và OpenAPI](docs/contracts/apicontract.md) · [Hợp đồng Voice](docs/contracts/voicecontract.md) · [Schema PostgreSQL](docs/database/DATABASE.md) |
| Triển khai và vận hành | [Chạy local](docs/project/RUN_LOCAL.md) · [Docker](docs/project/LOCAL_DOCKER.md) · [Runbook GCP](infra/terraform-gcp/RUNBOOK.vi.md) |
| Đánh giá | [Production Baseline](eval/reports/production-baseline/README.md) · [Đánh giá giọng nói](eval/reports/voice-evaluation/README.md) · [Optimize V1](eval/reports/optimized-v1/README.md) · [Optimize V2](eval/reports/optimized-v2/README.md) · [Chỉ mục bằng chứng](eval/submission/EVIDENCE-INDEX.md) |
| Bàn giao và lịch sử | [Backend](docs/project/BE_HANDOFF.md) · [Frontend](docs/project/FE_HANDOFF.md) · [WORKLOG](WORKLOG.md) · [JOURNAL](JOURNAL.md) · [Bảng phân công](project_management.xlsx) |
| Demo Day | [PowerPoint](presentation/pitch_deck.pptx) · [PDF](docs/pitch-deck.pdf) · [Tài liệu trình bày](presentation/README.md) |

## License

[MIT](LICENSE)
