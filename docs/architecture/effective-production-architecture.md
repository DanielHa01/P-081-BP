# Kiến trúc hiệu lực GSM-08

GSM-08 dùng một kiến trúc Native LiveKit/WebRTC cho thoại AI, API FastAPI với LangGraph và relay WebSocket cho tổng đài viên. Optimize V1 và Optimize V2 ghi lại các mốc tối ưu trên kiến trúc này. Các khác biệt cấu hình, phạm vi đo và độ tương đương nằm trong hồ sơ kỹ thuật dưới đây.

[Tham chiếu kỹ thuật](technical-reference.md) · [Sơ đồ](diagrams/README.md) · [Hồ sơ production](../project/production-runtime.md) · [Kết quả Optimize V2](../../eval/reports/optimized-v2/README.md)

**Trạng thái kiểm chứng ngày 14/12/2026.** Production được đối chiếu bằng readiness và đọc cấu hình hiệu lực. Bản hợp nhất PCM/RTP af70f3d, đóng gói QA tại 02192c2, được thử trên replica, kết luận NO-GO cho production. Cuộc gọi mô phỏng dừng vì timeout heartbeat RTC 200,5 ms trước khi có khung media hoặc ACK. Replica đã được khôi phục. Phục hồi sau verdict Adaptive dương mà STT không xác nhận lượt nói còn thiếu bằng chứng. Tham chiếu biên nhận ở [mục 11](#11-bản-đồ-bằng-chứng).

## 1. Ba trạng thái cần phân biệt

| Trạng thái | Nghĩa | Ví dụ |
|---|---|---|
| **Mã nguồn (`main`)** | Những gì repo chứa ở một commit. | Manifest mẫu `production` dùng Aoede và `GSM_LIVEKIT_WEBRTC_BARGE_IN=1`. |
| **Hiệu lực (production)** | Mã, mount và cờ thực sự chạy trên host công khai. | Worker `5d99598` cộng lớp gắn đè; VieNeu, `GSM_LIVEKIT_WEBRTC_BARGE_IN=0`, bộ chuẩn hóa cách đọc địa chỉ. |
| **Đã đo (benchmark)** | Cấu hình replica khi chạy từng phép đo. | Worker `907d279e`, bundle web `34c5b4d2`, phát PCM tăng dần, hủy RTP trực tiếp. |
| **Chờ duyệt** | PCM tăng dần và hủy RTP theo verdict dương trong bản hợp nhất media. | Đã thử trên replica, chưa triển khai production. |

### Chín chủ đề và vị trí

| # | Chủ đề | Sơ đồ |
|---|---|---|
| 1 | Kiến trúc tổng thể | [Luồng từ ứng dụng đến dịch vụ và kho dữ liệu](#2-hệ-thống-và-triển-khai-hiệu-lực) |
| 2 | Xử lý thoại đầu-cuối | [Pipeline một lượt thoại](#5-pipeline-một-lượt-thoại) |
| 3 | Vận chuyển media và phát âm thanh | [Đường mạng và media](#4-đường-mạng-và-media) · [Chuỗi phát PCM](#6-pcm-hữu-hạn-và-biên-nhận-đồng-ý) |
| 4 | VAD, endpointing và chen lời | [Vòng đời ngắt lời](#7-ngắt-lời-endpointing-và-adaptive) |
| 5 | Workflow LangGraph | [Điều phối hội thoại và trạng thái](#8-hội-thoại-địa-chỉ-và-consent) |
| 6 | Phân giải địa chỉ và đặt xe | [VietMap, Map Judge và bản trình bày đề nghị](#8-hội-thoại-địa-chỉ-và-consent) |
| 7 | Xác minh đồng ý và an toàn giao dịch | [Biên nhận, cổng consent và chống trùng](#6-pcm-hữu-hạn-và-biên-nhận-đồng-ý) |
| 8 | Topology triển khai production | [Các container đang chạy](#2-hệ-thống-và-triển-khai-hiệu-lực) · [Image và mount hiệu lực](#3-provenance-image-không-bằng-mã-đang-chạy) |
| 9 | Xây dựng dữ liệu và đánh giá | [Nguồn, gán nhãn, chia tập và các cấp đánh giá](#9-dữ-liệu-đánh-giá-và-bản-đồ-benchmark-so-với-production) |

Hai sơ đồ bổ sung trình bày phạm vi áp dụng KPI và [quá trình từ Optimize V1 đến các thay đổi chờ duyệt](#10-từ-optimize-v1-đến-production-và-phần-chờ-duyệt).

## 2. Hệ thống và triển khai hiệu lực

```mermaid
flowchart LR
    U["Khách / tổng đài viên<br/>trình duyệt"] -->|"HTTPS 443"| NG["Nginx TLS router"]
    NG --> CD["Caddy<br/>web tĩnh"]
    NG -->|"/api"| API["FastAPI<br/>LangGraph, NativeDialogue"]
    NG -->|"/rtc WSS"| SFU["LiveKit SFU v1.13.11"]
    U -->|"WebRTC RTP / TURN"| SFU
    SFU <-->|"audio, data packets"| W["Voice Agent Worker<br/>Silero, ChunkFormer, VieNeu"]
    W <-->|"WS nội bộ native-dialogue"| API
    API --> PG[("PostgreSQL 16")]
    API --> RD[("Redis 7.4")]
    API --> DS["DeepSeek Flash, Map Judge"]
    API --> JV["Jev consent"]
    API --> VM["VietMap"]
    API -.->|"OTLP"| OT["OTLP relay<br/>đang restart lặp"]
    W -.->|"OTLP"| OT
    API --> SM["SMTP"]
    U -. "WebSocket voice-stream<br/>chỉ khi có tổng đài viên" .-> API
```

Tất cả chạy trong một VM `c3d-standard-8` (8 vCPU, khoảng 32 GB RAM) với Compose project `gsm08-native-staging` nhưng `APP_ENV=production`. Không container nào đặt giới hạn CPU hoặc RAM, nên API, worker (torch, ONNX), SFU và cơ sở dữ liệu dùng chung tài nguyên VM. OTLP relay `Restarting` khoảng một lần mỗi phút (restart count 1306 lúc 15:42, 1311 lúc 15:47 UTC); cả API và worker cấu hình xuất tới endpoint đó. Restart lặp không chứng minh không có trace nào rời VM (chưa kiểm đường xuất khác); chỉ có thể nói chưa xác minh trace ra hệ thống ngoài. Nguyên nhân nghi là lỗi bind địa chỉ cấu hình nhưng chưa xác minh. Replica không có relay. Chưa thấy log ứng dụng vào Cloud Logging.

## 3. Provenance: image không bằng mã đang chạy

```mermaid
flowchart TB
    G["Git 5d99598"] --> IMG["Image gsm08-native-t6:5d99598<br/>api và worker, cùng image ID với replica"]
    IMG --> RUN["Container production"]
    MNT["22 file mount mỗi container ứng dụng<br/>gồm 3 tệp livekit-agents đã vá, deps ORT 1.24.4<br/>và bộ chuẩn hóa cách đọc địa chỉ"] --> RUN
    WEB["Bundle web phục vụ bởi Caddy<br/>SHA 5e72139c, cũng nằm trong container"] --> RUN
    RUN --> R1["Graph 6fabbbbd"]
    IMG --> REP["Container replica"]
    MNT2["19 mount mỗi container<br/>worker 907d279e, bundle 34c5b4d2"] --> REP
    REP --> R2["Graph 9fe30006"]
    R1 -. "khác" .- R2
    SHA["/ready báo sha 5d99598 cho cả hai"] -.-> RUN
    SHA -.-> REP
```

`/ready` báo SHA release, không phản ánh các mount. Production có 22 file mount ở mỗi container ứng dụng, trong đó worker vá ba tệp `livekit-agents` trong site-packages (`inference/interruption.py`, `voice/agent_activity.py`, `voice/audio_recognition.py`) và dùng lớp thư viện VieNeu để ORT 1.24.4 hiệu lực dù image có ORT 1.32.0; backend gắn riêng `spoken_address.py`, prompt của nó, `vietmap.py`, `voice_text.py`, `route_slot_checker.py`. Replica có 19 mount và các tệp khác. Cả hai cùng phục vụ asset `CallPage-EdlETWSw.js` nhưng byte khác (`34c5b4d2` so với `5e72139c`), nên tên có hash nội dung không còn nhận diện được byte. Manifest phát hành phải hash cả mount và tệp SDK đã vá, không chỉ digest image. Muốn khẳng định parity phải so hash từng tệp hiệu lực, không so tag image. Mốc benchmark cũng gắn với `5d99598` cộng chỉnh sửa chưa commit tại thời điểm chạy (`commit.txt`, `runtime-sources-sha256.txt`): 7 trong 15 tệp nguồn đã đóng băng không còn trùng worktree hiện tại, và cả 15 đều khác `HEAD` sạch.

## 4. Đường mạng và media

```mermaid
flowchart LR
    B["Trình duyệt"] -->|"WSS 443 /rtc signaling"| N["Nginx"]
    N -->|"7880 nội bộ"| S["SFU"]
    B -->|"UDP 7882 RTC"| S
    B -->|"TCP 7881 dự phòng"| S
    B -->|"TURN UDP 3478"| S
    B -->|"TURN TLS 443"| S
    S -->|"audio hai chiều"| W["Worker"]
```

SFU, cổng và image trùng với replica. Domain và VPC khác. Trên production SFU (3478/udp, 7881/tcp, 7882/udp), web 80 và tls-router 443 publish trên mọi interface; PostgreSQL, Redis, API và worker không publish cổng host. Replica gắn SFU vào địa chỉ nội bộ và web vào loopback nên khả năng tiếp cận khác ngay từ cấu trúc. Tag instance đã xác nhận qua GCP: VM production mang tag `gsm08-native-rc-6h`, replica mang `gsm08-prod-benchmark-replica` cùng tag SSH. Rule `gsm08-native-rc-24h-intake` (mở 443/tcp, 7881/tcp, 7882/udp, 3478/udp) nhắm đúng tag của production. Vì vậy **không suy tỷ lệ kết nối ICE hay TTFA khách thật từ QA**. Lượt TTFA ở replica có 25/40 lượt không có media do ICE timeout. T5 trong runbook vẫn yêu cầu kiểm TURN từ client ngoài VPC.

## 5. Pipeline một lượt thoại

```mermaid
flowchart LR
    MIC["Mic trình duyệt<br/>yêu cầu AEC, NS, AGC"] --> RTP["WebRTC RTP"]
    RTP --> VAD["Silero VAD<br/>kích hoạt 0,5, lặng 500 ms, 32 ms theo log"]
    VAD --> EP["AgentSession endpointing<br/>500–1000 ms"]
    EP --> STT["ChunkFormer RNNT CPU<br/>giải mã tại flush, không partial"]
    STT --> ND["NativeDialogue<br/>kiểm epoch, journal"]
    ND --> LG["LangGraph + DeepSeek + tool"]
    LG --> TTS["VieNeu v3 Nano ONNX CPU<br/>Trúc Ly, max_chars 90"]
    TTS --> OUT{"Bản đọc consent đặt xe?"}
    OUT -->|"không"| RTP2["RTP về trình duyệt"]
    OUT -->|"có"| PCM["PCM hữu hạn qua data packet"]
```

AEC, khử nhiễu và AGC là **cờ yêu cầu** trong mã JS đang phục vụ. Chưa quan sát cài đặt thiết bị khách thật áp dụng hay hiệu quả lọc vọng. ChunkFormer, Silero và VieNeu cùng họ với benchmark, nhưng STT 100 clip và endpoint 60 clip đo offline hoặc replay, không qua đường mic–VAD production.

## 6. PCM hữu hạn và biên nhận đồng ý

```mermaid
sequenceDiagram
    participant W as Worker
    participant FE as Trình duyệt
    participant API as NativeDialogue / API
    W->>FE: rtc.playback.started
    loop tối đa 3000 khung, mỗi khung ≤ 640 byte
        W->>FE: rtc.playback.frame
        Note over FE: Production hiện tại: chỉ gom vào mảng
    end
    W->>API: booking_drain, số khung
    W->>FE: rtc.playback.finished, last_chunk_index
    Note over FE: Dựng một AudioBuffer rồi mới phát
    FE->>API: POST playback-finished
    API->>API: lưu biên nhận, rồi ghi mốc ACK
    Note over API: Kiểm ACK sau lưu cộng 200 ms so với speech_started_ns
```

Phạm vi PCM hữu hạn ở đây là **bản đọc đồng ý đặt xe (booking consent)**. Phản hồi thường đi RTP, và không có nghĩa RTP không có biên nhận phát nào: biên nhận phát của bản đọc tuyến trên đường RTP không thuộc phân tích này. Gom đến `finished` là thiết kế để chốt ACK, nên chỉ bản đọc consent bắt đầu nghe **sau khi nhận đủ khung**, không phải mọi lượt của agent. Cần kiểm các dòng PCM trong sổ TTFA có phải bản đọc consent không trước khi khái quát. Replica benchmark phát theo chunk tăng dần và ghi mốc ACK trước khi lưu. Hai đường này khác nhau về thời điểm bắt đầu nghe và về cách xét lời đồng ý rất sát cuối câu đọc; các ca đó cần kiểm lại trước khi dùng KPI an toàn mô phỏng cho production.

### An toàn consent

```mermaid
flowchart TB
    OF["Đề nghị đặt xe<br/>quote, tuyến, giá"] --> PL["Bản đọc PCM hữu hạn<br/>playback_id, tối đa 3000 khung"]
    PL --> AK{"ACK hợp lệ?<br/>phiên, owner, response, playback_id,<br/>epoch, revision, confirmation_request,<br/>khung cuối, thời gian phát tối thiểu"}
    AK -->|"không khớp hoặc quá hạn"| R409["409 VOICE_OWNER_STALE<br/>không có biên nhận"]
    AK -->|"khớp"| RC["Lưu biên nhận"]
    RC --> JV["Jev xác minh đồng ý<br/>gắn đúng đề nghị hiện hành"]
    JV --> BK["Backend kiểm lại quote, session, epoch<br/>khóa idempotency"]
    BK --> OK["Tạo booking một lần"]
    NEW["Lượt mới, ngắt, đổi revision hoặc epoch"] -. "hủy bản đọc đang chờ" .-> PL
```

Production ghi mốc ACK sau khi lưu biên nhận và so với `speech_started_ns` cộng 200 ms. Replica lấy mốc ACK trước khi lưu và có thêm mốc PCM đầu đã giải mã cùng bước `booking_refusal_verification`; production không có bước đó. Do đó các ca xác nhận sát cuối câu đọc, từ chối và ACK cũ cần kiểm lại; 0 lỗi trong mẫu mô phỏng là bằng chứng QA.

## 7. Ngắt lời, endpointing và Adaptive

```mermaid
flowchart TB
    S["Khách nói khi agent đang phát"] --> A{"Đường nào đang bật?"}
    A -->|"Production"| P1["AgentSession, Adaptive chọn chế độ lúc khởi động<br/>min_words = 3"]
    P1 --> P2["RTP: hủy theo revision và epoch<br/>không hủy theo verdict trên _revision_playout"]
    P1 --> P3["PCM hữu hạn: _FinitePlaybackInterruption<br/>verdict dương đặt cờ hủy, nhánh sai giữ nguyên"]
    A -->|"Replica benchmark"| R1["Adaptive bật, min_words = 2"]
    R1 --> R2["RTP: verdict dương hủy speech trực tiếp<br/>qua cổng lượt commit"]
    A -->|"Cả hai"| X["WebRTC VAD tùy chỉnh tắt<br/>GSM_LIVEKIT_WEBRTC_BARGE_IN=0, Pipecat shadow 0"]
```

Log chỉ cho thấy Adaptive được chọn lúc khởi động và không có mẫu fallback trong 700 dòng cuối; chưa thấy verdict nào được kích hoạt, và chưa xác minh credential suy luận Adaptive. Mã Adaptive cho PCM hữu hạn đã được đọc (`_FinitePlaybackInterruption` trong `native_graph.py`, khoảng dòng 179–222): lắng nghe `overlapping_speech`, verdict dương đặt `interrupted` và `cancelled()` trả đúng, còn nhánh verdict sai không hủy phát. Vì vậy hai đường là hai cơ chế khác nhau, không phải một cơ chế bị thiếu. Bản hợp nhất PCM/RTP chưa đạt điều kiện triển khai production. Kiểm thử replica dừng trước media. Listener mới hủy speech handle trước nhánh pause/resume của SDK, nên phần phục hồi sau ngắt nhầm còn phải được xác minh. Quy tắc consent production giữ nguyên. Đối chứng RTP lịch sử của Optimize V2 ghi 2.104 ms xuống 326 ms (một lượt mỗi nhánh) và smoke tích hợp ghi 248 ms. Các phép đo này có trước lần kiểm thử af70f3d bị timeout. [Phạm vi phép đo media](../../eval/reports/optimized-v2/EVIDENCE.vi.md#media). Bộ 20 lượt chủ động cộng 10 đối chứng chưa chạy, nên đây là bằng chứng cơ chế, không phải số đo barge-in của production. Chen lời đã được ghi nhận chưa có mẫu đo tỉ lệ ngắt nhầm.

## 8. Hội thoại, địa chỉ và consent

```mermaid
flowchart TB
    T["Final turn"] --> G["LangGraph<br/>read_call, interpret, route"]
    G --> I["DeepSeek Flash<br/>structured dialogue"]
    G --> M["VietMap Autocomplete, Place, Route"]
    M --> J["Map Judge DeepSeek"]
    J --> V["Kiểm địa chỉ<br/>_checked_address"]
    V --> SP["Production: bộ chuẩn hóa cách đọc địa chỉ<br/>remember_verified, alias, cache nội bộ"]
    SP --> OFF["Bản trình bày hành trình / báo giá"]
    OFF --> C["Jev xác minh đồng ý<br/>gắn đúng đề nghị hiện hành"]
    C --> B["Backend kiểm quote, session, epoch, idempotency<br/>rồi tạo booking"]
```

Graph production (`6fabbbbd`) khác graph benchmark (`9fe30006`) ở `_apply_address_updates`, `_checked_address`, `_semantic_menu_proposal`, `_respond_to_offer` và các nhánh đọc lại tuyến hoặc menu. Prompt chính, adapter DeepSeek, Map Judge và Jev cùng hash ở hai phía. Nghĩa là mô hình và prompt tương đương nhưng **logic theo ngữ cảnh khác**, nên điểm 50 câu NLU và 50 truy vấn VietMap chỉ là tham chiếu. Lane C của benchmark còn chạy trên fixture trong RAM với ACK mô phỏng, không dùng NLU, VietMap, STT, TTS hay Postgres thật.

## 9. Dữ liệu đánh giá và bản đồ benchmark so với production

### 9.1 Xây dựng bộ dữ liệu

```mermaid
flowchart LR
    SRC["Nguồn<br/>Speech-MASSIVE vi-VN, Conversation-100,<br/>B2 Revised, Gate 3, red-team,<br/>ca bổ sung và hồi quy consent"] --> AD["Thích nghi miền đặt xe<br/>29 dùng lại, 9 điều chỉnh, 12 mới<br/>nhãn và biên nhận duyệt bộ"]
    AD --> GOLD["Golden Dataset ứng viên 50 mẫu<br/>kết quả benchmark không tham gia chọn mẫu"]
    GOLD --> FZ["Cohort đóng băng theo từng phép đo<br/>STT 100 clip, endpoint 60, NLU 50,<br/>VietMap 50, Graph 40 fixture, TTS 30 văn bản,<br/>nghiệp vụ 10 kịch bản x 3"]
    FZ --> CMP["Thành phần<br/>STT, endpoint, NLU, VietMap, TTS"]
    FZ --> VO["Thoại<br/>TTFA, barge-in"]
    FZ --> DL["Hội thoại<br/>Graph fixture, Map Judge"]
    FZ --> BZ["Nghiệp vụ<br/>30 phiên, Pass k, an toàn giao dịch"]
```

Hồ sơ Optimize V2 xác minh 585 clip STT mở rộng, 601 câu NLU và 100 mục tiêu hội thoại lịch sử. Bộ Golden gồm 50 ca có nhãn đã duyệt. Chưa lập ánh xạ từng ca Golden sang từng cohort benchmark. Mỗi phép đo có cohort và bộ chấm riêng; điểm các lane không cộng gộp. Dữ liệu gốc ở [nguồn và cách chuẩn bị Golden Dataset](../../eval/submission/golden/DATASET-PROVENANCE.md). Cohort 30 phiên nghiệp vụ là mẫu đã chỉnh ba kịch bản, nên khả năng áp dụng cho production hẹp hơn ba lane còn lại; xem mục "Giới hạn cần nhớ".

### 9.2 Bản đồ benchmark so với production

```mermaid
flowchart LR
    subgraph REP["Replica QA đã khóa"]
        P30["30 phiên nghiệp vụ<br/>Pass 1, 2, 3 trên chính 30 phiên<br/>transcript bơm vào Native, simulator DeepSeek"]
        TT["TTFA 15/40 lượt hợp lệ<br/>5 RTP, 10 PCM tăng dần"]
        CMP["Lane A, B, C<br/>STT 100 clip, endpoint 60 clip<br/>NLU 50, VietMap 50, Graph 40 fixture"]
        TA["TTS A/B/C<br/>30 văn bản, adapter"]
        BI["Barge-in<br/>1 lượt mỗi nhánh"]
    end
    subgraph PROD["Production hiện tại"]
        PR["Bundle 5e72139c, Graph 6fabbbbd<br/>PCM gom rồi phát, min_words 3"]
    end
    P30 -->|"REVALIDATION REQUIRED"| PR
    TT -->|"REVALIDATION REQUIRED"| PR
    BI -->|"REVALIDATION REQUIRED"| PR
    CMP -->|"REFERENCE ONLY"| PR
    TA -->|"REPRESENTATIVE cho engine, giọng, cấu hình suy luận"| PR
```

| KPI | Áp dụng cho production hiện tại |
|---|---|
| Task Success, Correct Booking, Containment, Address Accuracy, Pass¹/²/³, Booking Duration, TTFA, Barge-in, An toàn giao dịch | **Cần đo lại** |
| STT và endpointing, NLU và VietMap top-k, chi phí vận hành | **Chỉ tham chiếu** |
| TTS adapter | **Đại diện** cho lựa chọn engine, giọng, cấu hình suy luận; **tham chiếu** cho độ dễ hiểu, độ trễ và chi phí tổng thể |

0 lỗi giao dịch trong mẫu mô phỏng là bằng chứng QA, không phải cam kết cho production. Pass^k trong file `repeated-reliability.json` cũ chỉ là ảnh chụp một phần (20/30), không dùng làm số cuối.

## 10. Từ Optimize V1 đến production và phần chờ duyệt

```mermaid
flowchart LR
    BL["Production Baseline<br/>WebSocket, văn bản"] --> V1["Optimize V1<br/>LiveKit, VietNote FP32, Aoede streaming<br/>8,750 xuống 4,269 s p50"]
    V1 --> V2["Optimize V2 benchmark<br/>ChunkFormer, VieNeu, Adaptive<br/>PCM tăng dần, hủy RTP trực tiếp<br/>24/30 đúng và có ủy quyền"]
    V1 --> PROD["Production 5d99598 và mount<br/>ChunkFormer, VieNeu, Adaptive<br/>PCM gom rồi phát, bộ chuẩn hóa cách đọc"]
    V2 -.->|"parity chưa xác lập"| PROD
    V2 --> PEND["Nhánh media-only<br/>PCM và RTP<br/>chờ review, chưa triển khai"]
    PEND -.->|"nếu được duyệt"| PROD
    PROD --> NEXT["Manifest đích, đo lại theo thứ tự an toàn giao dịch"]
```

Optimized V1 (`f74ee466`, VietNote FP32 và Aoede streaming) đã chuyển đường thoại sang LiveKit và giảm độ trễ phản hồi p50 −51,2% trên 40 cặp WAV; hai mốc dùng bộ kịch bản riêng nên chỉ để tham chiếu cho nhau. Optimize V2 là cấu hình replica kế thừa LiveKit, thêm ChunkFormer, VieNeu, Adaptive và hai thay đổi media. Production hiện có ChunkFormer, VieNeu, Adaptive và các lớp gắn đè riêng, không đồng nhất với V2 ở media và dialogue.

| Quyết định | Trạng thái và bằng chứng |
|---|---|
| Chốt lượt nhanh hơn trong Optimize V1 | Đối chứng ghi chốt sớm tăng từ 5/40 lên 21/40. Không dùng độ trễ thấp hơn làm bằng chứng rằng nên rút tiếp ngưỡng endpointing production. |
| Thử Chirp 3 ở khu vực khác và playout hint 10 ms | Không đưa vào cấu hình đích đã quan sát. Phép thử STT vùng xa làm adapter chậm hơn trên mẫu nhỏ. Hai mẫu playout hint cũng chậm hơn đối chứng. Các kết quả thuộc hồ sơ thử nghiệm, không phải KPI production. |
| WaveWord/WebRTC tùy chỉnh và Pipecat shadow | Có mã hoặc bằng chứng thử nghiệm. Tại mốc kiểm toán, production dùng đường Adaptive của SDK và cả hai cờ thử nghiệm đều tắt. |

**Hành động tối thiểu để đóng khoảng cách.**
1. Chốt manifest đích: image ID, hash từng lớp gắn đè, asset web, model và cờ media.
2. Giữ bộ chuẩn hóa cách đọc địa chỉ trong cấu hình phát hành nếu tiếp tục dùng.
3. Rà PCM/ACK và RTP/Adaptive theo cặp FE–API–worker cùng cổng consent trước khi đồng bộ.
4. Đo lại: an toàn giao dịch, ca địa chỉ khó, rồi TTFA và barge-in trên đường thoại thật. Tính lại chi phí từ usage production.

## 11. Bản đồ bằng chứng

Các bản công bố trong repo gồm [Production Baseline](../../eval/reports/production-baseline/README.md), [Optimize V1](../../eval/reports/optimized-v1/README.md), [Optimize V2 và bản tổng hợp đã lọc](../../eval/reports/optimized-v2/README.md). Hồ sơ vận hành và log thô được giữ trong kho nội bộ có phân quyền. Các tên tệp dưới đây giúp đối soát trong kho đó.

| Khẳng định | Bằng chứng (nội bộ, ngoài repo) |
|---|---|
| Image, topology và cổng khớp | `instance-topology.txt`, `production-media-topology.txt`, `replica-media-topology.txt` |
| Bundle web production gom PCM rồi phát | `public-client-code-excerpt.json` |
| Hash graph, worker, mô-đun gắn đè | `production-runtime-allowlist.json`, `replica-runtime-allowlist.json`, `runtime-diff-summary.txt`, `focused-diff.txt` |
| Silero 32 ms/500 ms, Adaptive chạy, warm ChunkFormer và VieNeu | `production-log-signals.txt` |
| OTLP relay restart lặp | `production-runtime-identity.txt` |
| Lane A–D, mốc nguồn đóng băng | `benchmark/RUN-SCOPE.vi.md`, `runtime-sources-sha256.txt`, `commit.txt` |
| TTFA và barge-in từng lượt | `benchmark/ttfa-v5-execution/validation/full/ledger-48.json`, `BARGE-IN-PLAN.vi.md` |
| Optimized V1 | [Báo cáo Optimized V1](../../eval/reports/optimized-v1/README.md) |

## 12. Điểm chưa khớp giữa tài liệu và hiệu lực

| # | Tài liệu | Trạng thái |
|---|---|---|
| 1 | `docs/architecture/technical-reference.md` §4–5 | Đã bổ sung: trình duyệt gom PCM rồi phát; Adaptive và `min_words=3`. |
| 2 | `docs/project/production-runtime.md` | Đã bổ sung mục đối chiếu 14/12 và biên giới đo. |
| 3 | `infra/livekit-acceptance/PRODUCTION-RUNTIME.vi.md` | Bảng mẫu có `GSM_LIVEKIT_WEBRTC_BARGE_IN=1`; host đang chạy `0`. Đã ghi rõ là mẫu, giữ nguyên. |
| 4 | `README.md` | Câu "AgentSession dừng phản hồi" nay nêu rõ ngưỡng và phạm vi đo. |
| 5 | Optimize V2 (báo cáo ngoài repo) | Không sửa trong đợt này; trang này là bản đối chiếu. |
| 6 | Nhánh media-only | Chưa đọc mã, chưa triển khai; không mô tả như hành vi production. |
| 7 | Thiếu manifest đích | Chưa có; nêu trong mục 10. |
| 8 | Bộ chuẩn hóa cách đọc địa chỉ | Chưa có số đo tác động lên độ chính xác ghim hay consent; thân `remember_verified` chưa đọc nên chưa loại trừ nó làm lỗi bước VietMap. |
| 9 | Bước xác minh từ chối (`booking_refusal_verification`) | Chỉ có trên replica; production không có. |
| 10 | Đồng nhất mã với bộ nguồn đóng băng | So năm tệp đóng băng: replica khớp 5/5, production 0/5. Mười lăm tệp nguồn đóng băng vẫn khác `HEAD` sạch, và 7/15 khác worktree hiện tại. Worker QA `4832f40c` ghi trong `supported-standard-flow/RECEIPT.md`. |
| 11 | TTS | VieNeu khớp thực thể 70,9% so với Aoede 85,5/80,0% (12 clip), khuyến nghị RECONSIDER; "đại diện" không có nghĩa đủ tốt. |
