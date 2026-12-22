# Hợp đồng tích hợp Voice

> **Transport.** Production dùng Native LiveKit cho thoại AI. WebSocket tiếp tục phục vụ relay khách ↔ tổng đài viên và các môi trường dùng VoiceHost. [Cấu hình production](../project/production-runtime.md)

> **Tạo chuyến và đối soát.** Với AUDIO receipt và lượt nói cuối hợp lệ, `createBookingVoice` dùng cùng giao dịch và khóa với nút rồi trả HTTP 201, booking code và CONFIRMED. Khi replay, server giữ mã HTTP và nội dung đã lưu, kể cả 202 của dữ liệu cũ. Sự kiện durable `server.booking.updated` có trạng thái CONFIRMED ngay khi tạo mới, và snapshot call có `BOOKING_CONFIRMED`. Wire voice vẫn dùng version 1.0. [Hợp đồng REST](apicontract.md).

## Cuộc gọi hoàn thành đặt chuyến

Agent xưng “em”, gọi khách là “bác”. Khi bản đồ chỉ có địa điểm thay thế, agent nói rõ địa điểm khách yêu cầu mà em chưa tìm thấy, rồi hỏi bác có muốn chọn địa chỉ thay thế làm điểm đón hoặc điểm đến hay không. Khách có thể yêu cầu nghe lại. Câu “Có ạ” sau khi nghe hết đề xuất chỉ chọn địa điểm đó cho tuyến đang lập. Agent vẫn phải xác nhận tuyến và xin phép đặt chuyến ở các bước sau.

Sau khi báo giá, một câu trả lời chưa rõ chỉ dẫn đến câu hỏi ngắn về loại xe khi báo giá đó còn hiệu lực. Khách có thể yêu cầu đọc lại báo giá. Khi danh sách địa chỉ, tuyến hoặc nội dung đặt chuyến đã phát xong, câu hỏi ngắn có thể nhắc lại lựa chọn đang chờ. Xác nhận đặt chuyến vẫn yêu cầu đúng đề nghị, lượt phát hoàn tất và lời đồng ý mới.

Trong cuộc gọi đặt xe bằng giọng nói, host đọc toàn bộ điểm đến khi xác nhận tuyến. Khi booking đã xác nhận, hệ thống đợi xác nhận phát của đúng phản hồi rồi kết thúc cuộc gọi. Native nhận xác nhận qua `playback-finished`. WebSocket dùng sự kiện `client.playback.finished`. Nếu tổng hợp hoặc phát lời cuối thất bại, host vẫn kết thúc call gắn với booking đã ghi. Web mở đúng chuyến từ snapshot `ENDED` và `BOOKING_CONFIRMED`. Sự kiện tạo booking có thể đến trước khi phát mã xong.

## Chọn transport

- Production dùng Native LiveKit cho AI. Khi kết nối lại, client đọc snapshot cuộc gọi và xin owner mới với thông tin hiện hành. Audio và ACK từ owner cũ bị từ chối.
- Đường WebSocket bên dưới phục vụ thoại với tổng đài viên và profile AI tương thích. Khi chuyển ca, API thu hồi owner LiveKit. Hai bên chỉ được cấp quyền relay sau khi lời mời được chấp nhận.
- Đặt chuyến qua web, AI hay tổng đài viên đều dùng dịch vụ booking chung. Phần xác nhận qua giọng nói cần bằng chứng đúng kênh và báo giá hiện hành.

## Transport Native LiveKit (`livekit-session-0.1`)

Native dùng hợp đồng `livekit-session-0.1`. Các route Native khai báo `include_in_schema=False` nên không xuất hiện trong OpenAPI REST. WebSocket giữ schema `voice-events.schema.json`. Để chọn transport AI, client đọc `ai_voice_available` và `ai_voice_transport` từ `GET /ready`. [Kiến trúc kỹ thuật](../architecture/technical-reference.md#3-phiên-thoại-ai-qua-native-livekit)

### Phân chia giữa hai transport

| | WebSocket | Native LiveKit |
|---|---|---|
| AI voice | `/api/v1/voice-stream`, PCM16 16 kHz base64, Silero VAD, Google STT `chirp_2` và TTS | WebRTC qua SFU. Production dùng ChunkFormer RNNT Large và VieNeu-TTS v3 Nano; manifest mẫu dùng Google Chirp3-HD Aoede |
| Thoại khách ↔ nhân viên | Có (`HUMAN_AUDIO`) | Không dùng. Relay vẫn đi qua WebSocket |
| Ghim theo cuộc gọi | Chỉ khi `GSM_LIVEKIT_ENABLED` bật: cấp vé AI ghi `transport='WS'` | `transport='LIVEKIT'` sau `join` |
| Chuyển giữa chừng | Không | Không. Cần cuộc gọi hoặc `join` mới |

Cuộc gọi đã ghim `LIVEKIT` từ chối vé AI WebSocket bằng 409 `VOICE_OWNER_STALE`. Vé relay người chỉ được cấp khi ca là `HUMAN_ACTIVE` với handoff `CLAIMED`, nhân viên được giao đang hoạt động, lời mời thoại `ACCEPTED` và owner LiveKit đã bị thu hồi. Mọi chuyển trạng thái ca, kể cả `WAITING_HUMAN`, thu hồi owner LiveKit.

### Phong bì phản hồi

Route khách `join`, `heartbeat`, `DELETE sessions/{id}` và `interrupt` trả `{"data": …, "meta": {"trace_id", "server_time", "api_version": "1.0"}}` với `Cache-Control: no-store` và `X-Request-ID`. Lỗi có dạng `{"error": …, "meta": …}`, và 401 thêm `WWW-Authenticate: Bearer`. Lỗi DB trả 503 `TOOL_UNAVAILABLE`. Route `playback-finished` và `native-playback-finished` trả `{"data": {"accepted": true}}` không có `meta`, lỗi dạng `{"error": …}`, lỗi DB hoặc timeout là `{"detail": "Playback acknowledgment unavailable"}` kèm 503, và khi tính năng tắt là 404 `{"detail": "Not Found"}`. Route nội bộ `heartbeat` dùng cùng envelope có `meta` như route khách.

### Route khách (Bearer, vai trò CUSTOMER)

Mọi body bị từ chối nếu có trường lạ (`extra=forbid`). Các số nguyên không âm là kiểu chặt, không nhận chuỗi.

| Route | Body | Phản hồi `data` |
|---|---|---|
| `POST /api/v1/calls/{call_id}/livekit/join` | `request_id` (UUID), `expected_context_revision` (≥ 0), `expected_audio_epoch` (≥ 0), `previous_session_id` (UUID hoặc null, mặc định null) | Snapshot phiên cộng thông tin kết nối, xem dưới. |
| `POST …/livekit/heartbeat` | `session_id` | Snapshot phiên (không có thông tin kết nối). Gia hạn lease 45 s. |
| `DELETE …/livekit/sessions/{session_id}` | không | `{"released": true}`. Owner bị thu hồi, `audio_epoch` tăng, phòng vào hàng xóa. |
| `POST …/livekit/interrupt` | `session_id`, `response_id`, `audio_epoch` | `{"accepted": true}`. Chỉ ở production Native có `GSM_LIVEKIT_APPLICATION_EVENTS=1`, nếu không là 409. SFU lỗi là 503. |
| `POST …/livekit/playback-finished` | `session_id`, `response_id`, `playback_id`, `audio_epoch`, `context_revision`, `last_chunk_index` (0–2999), `confirmation_request_id` | `{"accepted": true}`. `confirmation_request_id` là bắt buộc nhưng được null, không được bỏ trường. |
| `POST …/livekit/native-playback-finished` | `session_id`, `response_id`, `audio_epoch`, `context_revision` | `{"accepted": true}`. Xem mục ACK. |
| `POST …/livekit/client-diagnostics` | xem dưới | 204 không body. |

**Snapshot phiên** (`join` và `heartbeat`): `contract_version="livekit-session-0.1"`, `transport="LIVEKIT"`, `call_session_id`, `session_id`, `generation`, `room_name`, `participant_identity`, `lease_expires_at`, `context_revision`, `audio_epoch`, `dispatch_id`, `controller="AGENT"`, `consent_enabled`, `interrupt_requested`, `interrupt_applied`, `agent_name`, `agent_identity`. Nếu dispatch chưa `READY`, thao tác đọc snapshot của `heartbeat` hoặc worker trả 503 `VOICE_DISPATCH_PENDING` (retryable, `RETRY_SAME_REQUEST`). Nếu dispatch cũ không rõ kết quả, owner bị thu hồi và join trả `VOICE_DISPATCH_UNCERTAIN`. Client tạo `request_id` mới để join lại. `join` hoàn tất dispatch trước khi trả thông tin kết nối và thêm `server_url`, `participant_token` (sống 60 s, chỉ publish microphone, không publish data), `expires_at`. Khi `GSM_LIVEKIT_APPLICATION_EVENTS=1`, Origin của request đúng bằng `GSM_VOICE_PILOT_CAPTION_ORIGIN` (HTTPS) và observability Native bật, `join` còn thêm `operational_diagnostics: true`. Trường này vắng ở mọi trường hợp khác.

**Diagnostics.** Route trả 404 `{"detail": "Not Found"}` nếu không có kênh nào bật. Giới hạn: body ≤ 2048 byte (413), bất hợp lệ là 422 `{"detail": "Invalid diagnostics"}`, quá tải là 429 kèm `Retry-After: 10` (200 yêu cầu/10 s toàn cục, 20/10 s theo cặp peer và session). Lỗi quyền là `{"error": …}` (401/409), DB lỗi là 503 `{"detail": "Diagnostics unavailable"}`. Thành công là 204 và không có body (kênh Native thêm `Cache-Control: no-store`). Hai dạng body:

- *Native* (khi observability Native bật và Origin đúng bằng caption origin): `session_id`, `response_id` (tùy chọn), `audio_epoch` (bắt buộc, phải bằng epoch hiện tại) và 1–4 `events`. Mỗi event có `kind` thuộc `connected`, `connection_lost`, `heartbeat_retry`, `playback_blocked`, `rtp_first_playout`, `presentation_playout`, `candidate_pair`. `elapsed_ms` (0–120000) bắt buộc cho `connected`, `rtp_first_playout`, `presentation_playout` và bị cấm ở loại khác. `candidate_type`, `protocol`, `relay_protocol` chỉ dùng cho `candidate_pair`. Mốc phát chỉ được ghi khi `response_id` khớp phản hồi hiện tại của phiên, ngược lại bị bỏ im lặng.
- *QA* (kênh semantic debug, không có ở production): `session_id`, `response_id`, 1–8 `events` với `kind`, `state`, `reason`, `target` và các số đếm RTP. Không dùng ở production vì kênh này tắt.

### Route nội bộ (chỉ loopback, `X-LiveKit-Worker-Token`)

`POST /api/v1/internal/voice/livekit/{call_id}/heartbeat` nhận scope `session_id`, `room_name`, `dispatch_id`, `participant_identity` và trả snapshot owner (kèm `native_graph: true` ở production). Worker coi mỗi grant sống 0,5 s và tự dừng khi không có grant mới. WebSocket `/api/v1/internal/voice/livekit/{call_id}/native-dialogue` nhận frame scope trong 3 giây rồi phục vụ ba loại tin: `turn` (transcript đã chốt, `generation` tăng dần, `audio_epoch`), `playout` (đã phát hay bị ngắt, thời lượng) và `booking_drain`/`booking_cancel`/`booking_status` (số khung đã phát). Một cuộc gọi chỉ có một socket. Token worker phải khác bí mật SFU và service secret, và tối thiểu 32 ký tự. Ingress công khai phải chặn `/api/v1/internal/*`.

### Data packet

Worker gửi sự kiện giao diện cho đúng participant qua topic `gsm08.events`. Loại sự kiện: `agent.transcribing`, `agent.processing`, `transcript.partial`, `transcript.final`, `server.response.started`, `server.response.finished`, `server.state.updated`, `voice.notice`, `session.error`. Quy tắc caption: khi caption **tắt** (mặc định), `transcript.partial` bị bỏ hẳn, `transcript.final` của khách vẫn gửi nhưng nội dung là `[redacted]`, và `transcript.final` của agent bị bỏ. Khi caption **bật**, partial mang `text` (≤ 2000 ký tự) và final mang `text` kèm `speaker`. Bản đọc PCM hữu hạn đi qua topic `gsm08.playback` với `rtc.playback.started`, `rtc.playback.frame`, `rtc.playback.finished` và `rtc.playback.cancelled`. API gửi lệnh ngắt trên topic `gsm08.control`. Mất gói UI không hủy lượt thoại hay booking.

Với lượt đặt cho mình qua Native LiveKit, `ui.request_device_location` yêu cầu trình duyệt dùng luồng GPS hiện có khi khách đã nói rõ muốn đón tại vị trí hiện tại và chưa có điểm GPS hợp lệ. Graph xử lý điểm đến cùng lượt trước khi gửi yêu cầu. Worker gửi gói reliable tới đúng participant qua `gsm08.events` với `session_id`, `response_id`, `context_revision` và `audio_epoch`. Gói chỉ mang các định danh và phiên bản; quyền vị trí do trình duyệt quyết định. Client kiểm tra owner và snapshot hiện hành trước khi tra vị trí và trước khi lưu ứng viên `PICKUP`. Lượt hỏi giá và đặt hộ giữ quy tắc hiện có.

### ACK và biên nhận

“Đã sinh TTS” chưa là “đã phát”. Có hai đường, chọn theo cấu hình:

- **PCM hữu hạn (mọi bản trình bày cần biên nhận ở production).** Reply có `booking_playback` mô tả `playback_id`. Worker gửi `rtc.playback.started`, tối đa 3000 `rtc.playback.frame` (mỗi khung ≤ 640 byte PCM base64) tới đúng participant qua `gsm08.playback`, báo API `booking_drain` với số khung, rồi gửi `rtc.playback.finished` mang `last_chunk_index`. Browser phát khung đã nhận rồi gọi `playback-finished`. API chỉ ghi biên nhận khi cùng lúc: đúng chủ phiên, `session_id`, `response_id`, `playback_id`, `audio_epoch`, `context_revision`, `confirmation_request_id` khớp, `last_chunk_index = số khung − 1` và thời gian kể từ `booking_drain` nằm trong `[số khung × 20 ms, 90 s]`. Worker thăm dò `booking_status` tới khi bản đọc `armed`, hoặc `booking_cancel` kèm `rtc.playback.cancelled`.
- **RTP thường + `native-playback-finished` (ngoài production, khi consent QA tắt).** Bản trình bày đi bằng audio thường, worker báo `playout`, rồi browser gọi route này trong 30 s sau lúc phát xong. Đường này không dùng cho BOOKING. Ở production, mọi bản trình bày có packet nên route này bị từ chối 409, và frontend của `main` không gọi nó.

Ghi chú vận hành (14/12/2026): với bản đọc consent đặt xe, bundle web production hiện gom toàn bộ khung rồi mới phát, và mốc ACK được ghi sau khi lưu biên nhận. Hợp đồng không đổi; xem [parity](../architecture/effective-production-architecture.md#6-pcm-hữu-hạn-và-biên-nhận-đồng-ý).

Reply không có bản trình bày dùng RTP và `playout`, không có ACK của browser. Chỉ một bản đọc chờ ACK tại một thời điểm. Lượt khách mới hoặc ngắt hủy bản đọc đang chờ. Đổi revision hoặc epoch làm ACK bị từ chối. Mọi ACK không khớp trả 409 `VOICE_OWNER_STALE`. Lời đồng ý chỉ có hiệu lực khi gắn với bản đọc đã có biên nhận hợp lệ, cùng quy tắc consent hiện có.

### Barge-in, phục hồi và chuyển ca

Production dùng Silero và LiveKit AgentSession để phát hiện khách chen lời. Detector WebRTC VAD tùy chỉnh là tùy chọn riêng và đang tắt trên host công khai. Nút ngắt tay dùng route `interrupt`. Mất kết nối, F5 hoặc hai tab: browser join lại với `previous_session_id` kèm revision và epoch hiện hành. Join là compare-and-swap dưới khóa cuộc gọi: sai revision trả 409 `STALE_CONTEXT`. Sai epoch hoặc `previous_session_id` trả 409 `VOICE_OWNER_STALE`. Owner mới làm vô hiệu owner cũ, `audio_epoch` tăng và mọi callback cũ bị bỏ. Lease hết hạn thì server tự thu hồi. Dispatch không rõ kết quả thu hồi owner (đóng `CLOSED`) và đưa phòng vào dọn với cờ `uncertain`, client phải join lại bằng `request_id` mới. Khi khách gọi người hỗ trợ, cuộc gọi sang `WAITING_HUMAN` và owner LiveKit bị thu hồi trong cùng giao dịch. Hai bên chỉ nối bằng relay WebSocket sau khi nhân viên nhận ca và khách chấp nhận lời mời. Quay lại AI cần `join` mới và bản trình bày mới trước khi đặt chuyến.

## Đồng bộ trạng thái qua WebSocket

Giao thức WebSocket dùng phiên bản `1.0`. `server.state.updated` chỉ gửi revision/epoch/resource=CALL; adapter đọc GET call theo quyền và schema canonical DialogueStateSnapshot có booking_for SELF/OTHER. Dữ liệu lưu cũ thiếu booking_for đọc SELF. Đổi context vô hiệu route/quote/confirmation và proof cũ qua revision; AI không mutate khi WAITING/HUMAN_ACTIVE. Các DTO option/confirmation/booking dùng route/category canonical; không thêm geometry/địa chỉ vào event redacted.

Xem [schema sự kiện WebSocket](reference/voice-events.schema.json) và [schema bằng chứng nội bộ](reference/internal-evidence.schema.json).

## Luồng kết nối

**WebSocket.** REST auth → POST calls → POST stream-tickets → WSS `/api/v1/voice-stream` → `client.session.start` trong 5 giây, ticket trong frame đầu, không JWT trong URL. Ticket opaque sống tối đa 30 giây, dùng một lần, bound call/user/role; operator cần claim. Server kiểm tra Origin và quyền. Chỉ `server.session.ready` mới xác nhận kết nối.

## Định dạng audio WebSocket

PCM16 signed little-endian, mono 16kHz; 20ms =320 samples=640 bytes/frame, base64 JSON. Browser capture/resample đúng; không gắn nhãn PCM cho WebM/Opus. TTS chuyển về cùng định dạng.

Chunks có turn_id/chunk_index. Validate byte count; duplicate cùng index+bytes bỏ qua, khác bytes từ chối. VAD server xác định turn cuối; client.audio.commit là gợi ý kết thúc nói, không phải consent. Phải kiểm tra bufferedAmount và có bounded buffer; ngưỡng gợi ý 64KB/4KB message cần đo thực tế. Raw audio ngoài React state, không lưu trong PostgreSQL/log.

## Events / trạng thái

Envelope version string `1.0`, snake_case. Parser cũ FE version số 1/camelCase cần mapper hoặc cập nhật reducer có test. Không ép mọi event có seq: chỉ durable events có cursor; audio/partial là transient. Kiểm tra event_id/call/role/epoch, dedupe, bỏ stale callbacks. Một transport owner/call ở page/provider; children nhận state/actions.

Partial chỉ hiển thị; final customer transcript mới được đưa vào nghiệp vụ. Confidence STT có thể null; không coi điểm confidence là consent. Mỗi sửa nghĩa về địa chỉ tăng context_revision, vô hiệu quote/confirmation; ngắt audio đơn thuần chỉ đổi epoch.

`server.response.finished` = sinh TTS xong, chưa phải phát xong. FE chỉ gửi `client.playback.finished` khi playback queue hoàn tất; server kiểm tra response/frame/epoch rồi tạo AUDIO receipt. SCREEN receipt ghi khi exact summary đã render. Lời “ừ” chỉ chấp nhận khi gắn đúng câu hỏi xác nhận và proof hiện hành. Browser không gửi server.transcript.final hoặc internal evidence để đặt trên LIVE.

Profile demo loopback có thể bật `GSM_VOICE_LIVE_CAPTIONS=1` để gửi `server.transcript.caption` trên WebSocket của khách đã xác thực. Caption mang vai người nói, nội dung và audio epoch, chỉ phục vụ hiển thị trong bộ nhớ của phiên hiện tại. Journal giữ `server.transcript.final` đã che nội dung. Caption không có cursor.

Pilot production có thể đặt `GSM_VOICE_PILOT_CAPTION_ORIGIN` bằng HTTPS origin chính xác của web. Caption chỉ đi qua WebSocket WSS cùng origin đã kiểm stream ticket của khách. Nếu bỏ cấu hình, production không phát caption. Cùng schema, quy tắc journal và quyền truy cập được áp dụng.
### Telemetry playback của browser

Host có thể gửi `server.telemetry.ready` sau khi xác thực phiên AI. Host gửi `server.telemetry.speech_end` trước `server.response.started` khi có mốc kết thúc tiếng nói từ Silero hợp lệ. Mốc này là chỉ số mẫu trong audio mono 16 kHz của lượt, dùng để quy đổi sang đồng hồ AudioContext của browser. Mốc vắng mặt khi không có bằng chứng đầu cuối phù hợp, chẳng hạn lượt phục hồi có PCM gắn trước hoặc lượt gửi tay dùng PCM chưa qua mốc kết thúc của Silero.

Khi nhận capability, browser có thể gửi `client.telemetry.playback` tối đa một lần cho mỗi giai đoạn `first_received`, `playback_started` và `playback_completed` của response. Payload chỉ chứa ID response, audio epoch, tên giai đoạn, nguồn đo và các khoảng thời gian nguyên giới hạn 120 giây. Mốc nhận được đo theo `performance.now()`; mốc phát dựa trên ước lượng đồng hồ đầu ra AudioContext. Giá trị `audio_schedule_estimate` chỉ phản ánh mốc xác nhận theo lịch phát của browser. Dữ liệu này phục vụ quan sát và không thay thế `client.playback.finished` trong giao thức xác nhận hiện có.


## Fallback / hỗ trợ / khôi phục

Sau một endpoint tự động, nếu STT trả rỗng trong lúc mic vẫn gửi PCM, host có thể gửi sự kiện transient `server.input.retry` mang `turn_id`, ngay trước lỗi `REPEAT_UTTERANCE`. Trình duyệt chỉ gửi `continuation_of` trong `client.audio.start` mới khi mic liên tục vẫn thu đúng lượt được mời. Client cũ tiếp tục dùng luồng lỗi hiện tại. Server cũ không gửi lời mời.

Với bản đọc ROUTE_SLOTS, ROUTE và BOOKING, sự kiện transient `server.input.confirmation` mang `response_id`, `audio_epoch`, `context_revision` và trạng thái. `READING` xuất hiện khi có PCM để phát. `READY` chỉ xuất hiện sau khi thiết bị phát xong, trình duyệt gửi ACK và server ghi nhận đúng bản đọc. `UNAVAILABLE` báo bản đọc hết hiệu lực. Khi yêu cầu nói lại mà biên nhận còn hiệu lực, server dùng mã `REPEAT_CONFIRMATION` với recovery_action `REPEAT_UTTERANCE`. Các sự kiện trạng thái chỉ phục vụ hiển thị. Quyết định đặt chuyến vẫn đi qua graph và giao dịch xác nhận hiện hành.

Host chỉ giữ trong RAM tối đa 150 khung 20 ms liên tiếp sau endpoint. Khoảng trống từ 2 giây, mất thứ tự, vượt dung lượng, đổi revision/epoch, đổi quyền điều khiển, phát lời đáp mới hoặc đóng socket đều làm mất quyền khôi phục. Thao tác tắt mic, ẩn tab hoặc kết nối lại làm client bỏ lời mời. Lượt dùng PCM khôi phục không thể xác nhận một trình bày bằng âm thanh.

Server bật manual_input_allowed khi xử lý voice không rõ/lỗi phù hợp; client.text.submit đi cùng validation/revision. Hỏi lại có giới hạn rồi đề nghị nhập tay/hỗ trợ. Khách có thể gọi người hỗ trợ ở mọi bước. Waiting chưa có ai nhận thì dùng withdraw API; không cần đợi operator để quay lại AI. Sau khi nhân viên nhận ca, khách cần chấp nhận lời mời thoại hiện hành. Stream ticket cho hai vai trò chỉ cấp và tiêu thụ khi đúng khách, đúng người nhận ca, đúng audio epoch và lời mời hiện hành đã được chấp nhận. Chấp nhận lời mời chỉ cho phép nối âm thanh. Khi khách đồng ý bằng lời với tuyến và phương án giá, nhân viên ghi nhận hai quyết định qua REST. [Consent trong ca hỗ trợ](apicontract.md#delta-1140--nhân-viên-ghi-nhận-khách-đồng-ý-qua-lời-nói)

### Relay hỗ trợ hai chiều

Hai kết nối nhận `server.session.ready` với `controller=HUMAN` và vai trò đã xác thực. Khi cả hai đã vào cùng lời mời, mỗi bên nhận `server.human.peer` với `audio_epoch` và `relay_generation` mới. Mỗi `client.audio.start`, `client.audio.append` và `client.audio.commit` của HUMAN phải có generation hiện hành. Host bỏ frame khi thiếu peer hoặc khác generation. Khi mất peer, phía còn lại nhận `relay_generation: null`, dừng capture/playback và bỏ lượt cũ. Kết nối lại cần ticket mới và một lượt mới.

Host gửi `server.response.started` loại `HUMAN_AUDIO`, rồi chuyển PCM đúng thứ tự sang socket đối diện. Mỗi hướng có response ID và chunk index độc lập. `server.response.finished` đánh dấu hết luồng sau commit mic. Chỉ số cũ được bỏ, còn frame gần nhất trùng chỉ số nhưng khác dữ liệu, khoảng trống chỉ số và PCM sai kích thước sẽ kết thúc socket. `client.interrupt` dừng hướng đang nghe khi đúng response ID và epoch. Relay giữ PCM trong bộ nhớ trong khi chuyển, không phát lại audio sau reconnect và không ghi PCM vào journal. AI, STT, TTS và bằng chứng xác nhận đặt xe không tham gia đường truyền HUMAN.

PostgreSQL dùng một kết nối cho mỗi phòng để kiểm trạng thái call, lời mời và hai vai trò trước mỗi lần chuyển frame. Thao tác kết thúc ca lấy cùng khóa với các lần gửi đã được cấp quyền. Phiên thoại chạy một tiến trình WebSocket. Giới hạn nhận tối đa 32 phòng giữ chỗ cho các kết nối PostgreSQL khác. Giới hạn đầu vào và thời gian ghi socket chặn hàng đợi của client chậm tích lũy.

Heartbeat gợi ý 15s/timeout45s; một vòng backoff giới hạn. Reconnect lấy ticket mới; snapshot + GET booking/operation là nguồn chuẩn. Không replay audio/partial hoặc tạo lại booking khi nhận event cũ. Epoch mới loại callback cũ; call end không hủy booking đã commit.

## Nghiệm thu theo môi trường

Chạy voice QA trên dữ liệu mô phỏng và ghi rõ provider, browser, thiết bị và cấu hình. Smoke Native kiểm join, âm thanh hai chiều, ngắt lời, ACK, reconnect và cleanup. Smoke relay kiểm cả người gọi lẫn tổng đài viên, từ nhận ca đến thực hiện và kết thúc lời mời. Kiểm booking riêng cho lượt đồng ý hợp lệ, từ chối và phát lại yêu cầu. [QA Native](../project/LIVEKIT_SESSION_LOCAL.md) · [QA relay](../project/HUMAN_RELAY_QA.md)
