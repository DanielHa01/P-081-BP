# Kiến trúc kỹ thuật GSM-08

## 1. Kiến trúc production

Khách hàng và tổng đài viên dùng ứng dụng React qua HTTPS. Nginx và Caddy phục vụ web và chuyển tiếp yêu cầu đến FastAPI. Luồng thoại với AI dùng **Native LiveKit/WebRTC**. LiveKit SFU chuyển âm thanh hai chiều giữa trình duyệt và Voice Agent Worker. Worker xử lý tiếng nói, còn LangGraph chạy trong API và gọi cùng nghiệp vụ đặt xe với giao diện web. Luồng thoại giữa khách và tổng đài viên dùng WebSocket riêng.

![Kiến trúc tổng thể GSM-08 với luồng web, thoại AI và tổng đài viên](../assets/readme/system-architecture.webp)

[Kiến trúc chi tiết](../assets/readme/system-architecture-detailed.webp) thể hiện ba loại kết nối. WebRTC mang audio. REST, signaling và data packets điều khiển phiên. FastAPI xử lý địa chỉ, báo giá, xác nhận và giao dịch trong PostgreSQL.

| Thành phần | Điểm tích hợp |
|---|---|
| Web React | `frontend/src/modules/{auth,booking,trips,handoff,voice}` quản lý đăng nhập, đặt xe, lịch sử, hàng chờ và trải nghiệm thoại. |
| FastAPI | `src/gsm/api.py` đăng ký REST từ OpenAPI. `livekit_api.py` quản lý phiên Native và kênh nội bộ của worker. |
| LiveKit và Voice Agent Worker | LiveKit SFU phục vụ WebRTC. Worker kết nối SFU để thu và phát audio, và gửi lượt nói đã chốt sang API qua kênh nội bộ. Nó không cần quyền truy cập cơ sở dữ liệu hoặc khóa DeepSeek/VietMap. |
| AI Agent và dịch vụ nghiệp vụ | `voice_booking_graph.py` điều phối hội thoại và gọi `agent_tools.py`. Báo giá, giữ xe, tạo chuyến và chuyển ca do backend xử lý. |
| Dữ liệu và tích hợp | PostgreSQL lưu trạng thái nghiệp vụ. Redis giữ mã OTP và giới hạn yêu cầu. VietMap cung cấp địa chỉ và tuyến đường. SMTP gửi mã đăng nhập. |

Trang [kiến trúc production hiệu lực](effective-production-architecture.md) tách mã trong repo, cấu hình đang chạy và cấu hình đã benchmark, kèm 11 sơ đồ Mermaid theo chín chủ đề và bảng parity.

[Danh mục sơ đồ và tệp nguồn](diagrams/README.md) · [Hồ sơ kiến trúc hiệu lực](effective-production-architecture.md)

## 2. Đặt xe trên web

```mermaid
sequenceDiagram
    actor K as Khách
    participant FE as React
    participant API as FastAPI
    participant VM as VietMap
    participant DB as PostgreSQL

    K->>FE: Nhập email, mã OTP
    FE->>API: POST /auth/otp/request, /auth/otp/verify
    API->>DB: Tạo hoặc đọc user, vai trò
    API-->>FE: access_token (+ cookie phiên web)
    FE->>API: POST /calls
    API->>DB: call_sessions (revision 0)

    K->>FE: Gõ tên địa chỉ
    FE->>API: POST /calls/{id}/address-suggestions
    API->>VM: Autocomplete v4
    API-->>FE: Gợi ý (nhãn + place_ref, chưa có tọa độ)
    K->>FE: Chọn một gợi ý
    FE->>API: POST /calls/{id}/address-candidates
    API->>VM: Place v4
    API->>DB: Lưu bộ ứng viên có tọa độ
    FE->>API: POST /calls/{id}/route-draft
    API->>DB: Ghi nháp điểm đón / điểm đến, tăng revision
    FE->>API: POST /calls/{id}/route-preview (CAR hoặc MOTORBIKE)
    API->>VM: Route v4
    API-->>FE: Tuyến tạm thời để vẽ trước báo giá
    K->>FE: Xác nhận hành trình
    FE->>API: POST /calls/{id}/route-confirmations
    API->>DB: Chốt tuyến, chỉ giữ ứng viên đã chọn

    FE->>API: POST /calls/{id}/quotes
    par Ô tô
        API->>VM: Route v4 · car
    and Xe máy
        API->>VM: Route v4 · motorcycle
    end
    API->>DB: Xe gần điểm đón nhất theo từng dịch vụ, biểu giá, lưu quote + options
    API-->>FE: Tối đa 4 phương án (4/5/7 chỗ, xe máy), giá VND, tuyến GeoJSON
    FE->>FE: Vẽ GeoJSON trên VietMap GL JS

    K->>FE: Chọn phương án, bấm đồng ý
    FE->>API: POST /calls/{id}/confirmation-requests, /presentations
    FE->>API: POST /bookings (khóa = confirmation_request_id)
    API->>DB: Transaction: kiểm lại quote, bằng chứng đồng ý, khóa xe, ghi booking
    API-->>FE: 201 booking_code, CONFIRMED
```

Nếu mất phản hồi, frontend gửi lại cùng khóa hoặc gọi `GET /operations/{key}` để lấy đúng chuyến đã ghi. Đổi địa chỉ làm báo giá cũ hết hiệu lực. Khách có thể dừng ở bước báo giá để chỉ hỏi giá; khi đó không tạo booking. Khi một profile tuyến lỗi, nhóm xe còn lại vẫn có thể trả báo giá nếu đủ điều kiện.

Các luồng khác dùng chung domain trên:

- **Tra chuyến:** `GET /bookings`, `GET /bookings/{id}`, đặt lại bằng `POST /bookings/{id}/rebook`.
- **Hỗ trợ đặt xe:** xem [luồng tổng đài viên](#6-thoại-với-tổng-đài-viên-qua-websocket).
- **Phiên web:** sau khi tải lại trang, `POST /auth/session` dùng cookie để lấy lại Bearer còn hạn; `DELETE /auth/session` thu hồi phiên.

### Xem lại xe đến đón

Sau khi nhận mã chuyến, C6 đọc tuyến hành khách qua `map-route` và đọc chặng xe đến đón qua `pickup-approach`. Cả hai dùng loại xe trên booking. Đường đến đón lấy điểm đầu từ vị trí xe trong danh mục tại lúc phân bổ. Khi định tuyến lỗi, giao diện giữ ghim hợp lệ và cho thử lại. C9 mở lại C6 bằng ID chuyến sau khi kiểm quyền. [Hợp đồng bản đồ](../contracts/apicontract.md) · [Kiểm với Chromium](../project/FE_HANDOFF.md)

## 3. Phiên thoại AI qua Native LiveKit

Trình duyệt lấy thông tin tham gia phòng từ FastAPI rồi kết nối LiveKit. SFU chuyển media và các data packets giữa trình duyệt và worker. Kênh nội bộ `native-dialogue` chuyển lượt nói và thông tin phát lại giữa worker và `NativeDialogue` trong API.

```mermaid
sequenceDiagram
    actor K as Khách
    participant FE as React
    participant API as FastAPI
    participant DB as PostgreSQL
    participant SFU as LiveKit SFU
    participant W as Worker

    FE->>API: GET /ready
    API-->>FE: ai_voice_available=true + ai_voice_transport=LIVEKIT (chỉ khi worker đã attest)
    FE->>API: POST /calls/{id}/livekit/join<br/>request_id, expected revision/epoch
    API->>DB: khóa call, ghi owner generation+1, dispatch_state=PENDING, tăng audio_epoch
    API->>DB: dispatch_state=SENDING (commit trước khi gọi SFU)
    API->>SFU: tạo dispatch cho agent
    API->>DB: dispatch_state=READY, dispatch_id
    API-->>FE: participant_token (60 s), room, session_id, lease 45 s
    FE->>SFU: WSS /rtc, publish microphone
    SFU->>W: job + metadata (scope: room, dispatch, identity)
    W->>W: request(): kiểm agent, scope, capability
    loop mỗi ~100 ms
        W->>API: POST /internal/voice/livekit/{call}/heartbeat
        API-->>W: snapshot owner (grant sống 0,5 s)
    end
    W->>API: WS /internal/voice/livekit/{call}/native-dialogue, frame scope
    API-->>W: ready
    loop mỗi 10 s
        FE->>API: POST /calls/{id}/livekit/heartbeat
        API->>DB: gia hạn lease 45 s
    end
    FE->>API: DELETE /calls/{id}/livekit/sessions/{session_id}
    API->>DB: active=false, CLOSED, tăng epoch, xếp hàng xóa phòng
```

`/ready` chỉ để frontend chọn transport. Route `join` và `heartbeat` không đọc readiness hay attestation, chúng chỉ cần `enabled()` và cấu hình SFU hợp lệ. Vì vậy dừng worker không chặn join mới và không ngừng gia hạn lease của phiên đang chạy. Browser gửi heartbeat mỗi 10 s theo `LiveKitVoiceTransport.ts`. Lease phía server là 45 s (`LEASE_SECONDS`). Dispatch tới SFU là at-most-once: `SENDING` được commit trước khi gọi ra ngoài. Nếu kết quả không rõ, server không gửi lại. Nó thu hồi owner (kết quả cuối `dispatch_state='CLOSED'`, `active=false`), tăng epoch, xếp phòng vào hàng xóa với `uncertain=true` và trả 503 `VOICE_DISPATCH_UNCERTAIN`. Client phải join lại bằng `request_id` mới.

## 4. Xử lý giọng nói và điều phối LangGraph

Trình duyệt yêu cầu chống vọng, giảm nhiễu và tự điều chỉnh gain; hiệu quả phụ thuộc thiết bị. Silero VAD và endpointing của AgentSession phát hiện khi khách kết thúc lượt. ChunkFormer RNNT Large giải mã lượt đã chốt trên CPU. Sau khi Agent trả lời, VieNeu‑TTS v3 Nano dùng ONNX CPU để sinh audio theo đoạn và phát qua LiveKit.

`NativeDialogue` xử lý tuần tự theo cuộc gọi. Graph đọc lại nháp, các lựa chọn, báo giá và câu hỏi đang chờ trước khi DeepSeek diễn giải lượt khách. Khi cần, graph dùng Map Judge để đối chiếu ứng viên VietMap rồi gọi công cụ đã gắn với phiên. Các tool hỗ trợ tra địa chỉ, báo giá, chuẩn bị bản tóm tắt, tra chuyến và chuyển tổng đài viên. Jev xác minh lời đồng ý. Backend kiểm lại báo giá, đúng nội dung khách đã nghe, phiên và khóa idempotency trước khi tạo chuyến. Gửi lại yêu cầu không tạo thêm chuyến.

```mermaid
sequenceDiagram
    actor K as Khách
    participant SFU as SFU
    participant W as Worker
    participant ND as NativeDialogue (API)
    participant G as LangGraph + tool
    participant FE as React

    K->>SFU: nói (WebRTC)
    SFU->>W: audio
    W->>W: Silero kết thúc lượt, ChunkFormer RNNT giải mã
    W->>ND: {type:turn, generation, audio_epoch, transcript}
    ND->>ND: kiểm epoch, ghi final vào journal (che nội dung)
    ND->>G: FinalTurn(read_call → interpret → booking/history/handoff)
    G-->>ND: reply.text, presentation (nếu có)
    ND-->>W: response_id, text, ack_required, booking_playback
    alt reply không có presentation
        W->>SFU: VieNeu-TTS → RTP
        W->>ND: {type:playout, interrupted, playback_seconds}
        Note over FE,ND: Không có ACK của browser
    else Bản đọc cần xác nhận qua PCM hữu hạn
        W->>FE: data packet gsm08.playback: rtc.playback.started
        W->>FE: rtc.playback.frame (PCM ≤ 640 byte, ≤ 3000 khung)
        W->>ND: {type:booking_drain, frames}
        W->>FE: rtc.playback.finished (last_chunk_index)
        FE->>ND: POST /calls/{id}/livekit/playback-finished
        ND->>G: playback_finished() ghi biên nhận
        W->>ND: booking_status (đã armed) hoặc booking_cancel + rtc.playback.cancelled
    end
```

Production gửi bản đọc cần ACK bằng một chuỗi khung PCM có chỉ số. RTP phục vụ các phản hồi thông thường vì không xác định được chính xác phản hồi nào đã phát xong ở trình duyệt. Trên bundle web production đã đối chiếu ngày 14/12, trình duyệt chỉ gom các khung `rtc.playback.frame` vào mảng, đến `rtc.playback.finished` mới dựng một `AudioBuffer` rồi phát, nên bản đọc consent đặt xe bắt đầu nghe muộn hơn phát tăng dần. Phạm vi này chỉ là booking consent; không suy ra RTP không có biên nhận phát nào. Backend ghi mốc ACK sau khi lưu biên nhận và so với `speech_started_ns` cộng 200 ms. Payload ACK phải khớp phiên, phản hồi, epoch, revision và yêu cầu xác nhận; API còn kiểm khung cuối và thời gian phát tối thiểu. Bằng chứng hết hiệu lực trả 409. Route `native-playback-finished` phục vụ profile QA dùng RTP; đường production dùng `playback-finished`.

Chi tiết payload, mã lỗi và điều kiện xác nhận nằm trong [hợp đồng Voice](../contracts/voicecontract.md#transport-native-livekit-livekit-session-01).

## 5. Quản lý phiên, endpointing và barge-in

AgentSession xử lý ngắt lời tự động dựa trên Silero ở cấu hình production đã kiểm; log cho thấy Adaptive được chọn lúc khởi động với `min_words=3` (chưa thấy verdict kích hoạt). Phản hồi RTP bị hủy theo revision và epoch, không hủy theo verdict như trên replica benchmark; đường PCM hữu hạn có lớp nghe verdict riêng. Một lượt RTP 2.104 → 326 ms trên replica chỉ là bằng chứng cơ chế, không phải số đo barge-in của production. Khi khách nói chen hoặc bấm ngắt, worker dừng đầu ra đang phát. ACK đến muộn sau khi phiên hoặc phản hồi mất hiệu lực không thể dùng làm bằng chứng đồng ý. Ngắt tay đi qua API, SFU chuyển tín hiệu đến worker của đúng phiên. Bộ dò WebRTC VAD tùy chỉnh và Pipecat shadow đang tắt trên host đã kiểm. [Cấu hình runtime](../project/production-runtime.md)

- Một cuộc gọi có tối đa một owner (`call_voice_owners.call_id` là khóa chính). Mỗi lần join tăng `generation`, tăng `audio_epoch` và vô hiệu mọi vé WebSocket cũ. `voice_session_ids` giữ mọi UUID phiên đã dùng nên `request_id` không dùng lại được.
- Replay cùng `request_id` khi lease còn sống trả lại cùng owner. Thay owner là một thao tác compare-and-swap dưới khóa hàng cuộc gọi. Join mới chỉ thành công khi `expected_context_revision` và `expected_audio_epoch` bằng giá trị hiện tại, và `previous_session_id`, nếu có, đúng bằng `owner_id` hiện tại. Trường này bắt buộc khi owner còn sống và có thể bỏ khi lease đã hết hạn. Sai revision trả 409 `STALE_CONTEXT`. Sai epoch hoặc owner trước trả 409 `VOICE_OWNER_STALE`. Owner cũ bị thu hồi và phòng cũ vào hàng xóa trong cùng giao dịch.
- Ghim WebSocket là opt-in: chỉ khi `GSM_LIVEKIT_ENABLED` bật, cuộc gọi là `LIVE`, người gọi là khách và vé không phải relay người thì cấp vé mới ghi owner `WS`. Khi cờ tắt, không có hàng owner nào được tạo.
- Lease hết hạn hoặc cuộc gọi không còn `ACTIVE` thì lease sweep (chu kỳ 0,5 s, tối đa 64 cuộc mỗi lượt) thu hồi owner, tăng epoch và xếp phòng vào hàng xóa.
- Xóa phòng chạy ngoài giao dịch: nhận claim 60 s, gọi SFU, rồi: phòng không `uncertain` được xóa khỏi bảng khi dọn thành công. Phòng `uncertain` (dispatch không rõ) được giữ, ghi `last_outcome` và kiểm lại, kể cả khi SFU báo đã vắng, cho tới khi chạm giới hạn tự động. Thất bại lùi theo 60 s × 2ⁿ tối đa 900 s. Chạm 8 lần tự động (hằng số runtime `MAX_CLEANUP_ATTEMPTS`, SQL chỉ ép không âm) thì phòng vào quarantine và cần kiểm tay bằng `python -m src.gsm.livekit_sessions recheck|resolve|metrics`. Chi tiết quarantine được nén sau 30 ngày, giữ lại `cleanup_disposition` trên `voice_session_ids`.
- Sở hữu reconciler: lease sweep và cleanup là hai vòng chạy trong lifespan của tiến trình API (khi production bật LiveKit hoặc development/test có `GSM_LIVEKIT_API_URL`). Khi API tắt, vòng cleanup đặt cờ dừng: thao tác đang chạy được hoàn tất, nhưng không bắt đầu phòng mới (`shutdown_deferred`), claim còn lại hết hạn sau 60 s và API kế tiếp nhận lại. Bản mã không có reconciler (ví dụ bản WebSocket cũ) sẽ để hàng đợi đứng yên.
- Worker tự dừng đầu ra khi grant hết hạn (0,5 s) và đóng phiên (`AuthorityExpiredError`).

Xem [thao tác drain, phục hồi và rollback](../../infra/terraform-gcp/RUNBOOK.vi.md). Readiness hướng dẫn client chọn transport. Để drain, chặn join mới tại ingress, chờ yêu cầu đang xử lý và owner còn hoạt động kết thúc, rồi kiểm hàng dọn phòng trước khi dừng dịch vụ.

## 6. Thoại với tổng đài viên qua WebSocket

Tool `request_operator` tạo `handoff_requests` và đưa cuộc gọi sang `WAITING_HUMAN`. Mọi chuyển trạng thái ca (`WAITING_HUMAN`, `HUMAN_ACTIVE`, quay lại `ACTIVE`, kết thúc) gọi `revoke()` trước tiên: owner LiveKit bị vô hiệu ngay trong cùng giao dịch, epoch tăng, phòng vào hàng xóa. Relay người chỉ mở khi ca là `HUMAN_ACTIVE`, handoff `CLAIMED` bởi nhân viên `OPERATOR` đang hoạt động, và lời mời thoại có `status=ACCEPTED` khớp với đúng khách và đúng nhân viên. Khi đó vé WebSocket mang `invitation_id`, và `require_ws` chỉ cho vé relay đi qua khi owner LiveKit đã `active=false`. Hai bên nối bằng WebSocket `voice-stream` như mục 3, không qua SFU. Quay lại AI cần một lần `join` mới và bản trình bày mới trước khi đồng ý đặt.

Nhân viên xác minh tuyến với khách, sau đó đọc lại xe và tổng cước trước khi ghi nhận sự đồng ý đặt chuyến. Chuyến thuộc tài khoản khách và hiển thị trong **Chuyến của tôi**. [Tích hợp ca hỗ trợ](../project/backend-catalog/INTEGRATION.md#ca-hỗ-trợ-có-tổng-đài-viên) · [Kiểm thử relay](../project/HUMAN_RELAY_QA.md)

## 7. Cơ sở dữ liệu, xác thực và tích hợp

- **PostgreSQL.** Lưu cuộc gọi, tuyến nháp, báo giá, xác nhận, booking và hàng chờ hỗ trợ. Migrations 019–021 thêm quyền sở hữu phiên Native, phục hồi phiên và dọn phòng. Ledger của host đã kiểm có đủ migrations 001–021. [Schema, ràng buộc và ERD](../database/DATABASE.md)
- **OTP và phiên web.** Redis giữ mã và giới hạn gửi, SMTP chuyển thư, PostgreSQL lưu danh tính và phiên có thể thu hồi. Cookie HttpOnly cho phép lấy Bearer mới sau khi tải lại trang. Trên production, SMS tắt và email OTP báo sẵn sàng. [Runbook xác thực](../project/otp-auth/RUNBOOK.md)
- **VietMap.** Autocomplete gợi ý, Place kiểm địa chỉ và trả tọa độ, Reverse gắn nhãn vị trí GPS, Route v4 tính đường cho ô tô và xe máy. UI hiển thị bản đồ và tuyến GeoJSON bằng VietMap GL JS. [Runbook VietMap](../project/vietmap/RUNBOOK.md)
- **REST.** API công khai dùng OpenAPI 1.16.0. Các route sở hữu phiên Native và xử lý audio có hợp đồng riêng. [Hợp đồng REST](../contracts/apicontract.md) · [Hợp đồng Voice](../contracts/voicecontract.md)

## 8. Observability và vận hành

API và worker có instrumentation OpenTelemetry. Trong cấu hình quan sát được, voice tracing tắt và collector đang khởi động lại lặp lại (nghi lỗi bind, chưa xác minh). Chưa xác minh trace xuất ra hệ thống ngoài. VM đang phục vụ có giới hạn chạy 24 giờ theo hồ sơ vận hành. Kết quả benchmark trước đây giúp phân tích từng thành phần, còn bộ đánh giá end-to-end cho cấu hình hiện tại vẫn thiếu. [Hồ sơ runtime](../project/production-runtime.md) · [Runbook GCP](../../infra/terraform-gcp/RUNBOOK.vi.md) · [Phạm vi đánh giá](../../eval/README.md)

## 9. Tương thích với thoại AI qua WebSocket

Profile tương thích dùng VoiceHost trong tiến trình FastAPI. Trình duyệt gửi PCM qua `/api/v1/voice-stream` sau khi nhận vé một lần. VoiceHost kết thúc lượt bằng Silero, chuyển transcript sang cùng graph đặt xe và phát audio trả lời. Profile Google dùng STT `chirp_2` và TTS Chirp3-HD với Google ADC. Google Aoede cũng là lựa chọn của một số profile Native QA. Trên host production đã kiểm, Native dùng VieNeu‑TTS và chưa có bằng chứng tự chuyển provider khi lỗi.

WebSocket giữ schema sự kiện riêng. Khi bật quản lý owner, cấp vé cho thoại AI qua WebSocket có thể ghim owner `WS` cho ca `LIVE`; tắt chế độ này thì vé không tạo owner. Relay tổng đài viên vẫn theo điều kiện tại [mục 6](#6-thoại-với-tổng-đài-viên-qua-websocket).

[Chạy local và chọn profile thoại](../project/RUN_LOCAL.md#bật-voice) · [Hợp đồng Voice](../contracts/voicecontract.md) · [Mốc lịch sử Gate 2](../history/gate2/README.md)
