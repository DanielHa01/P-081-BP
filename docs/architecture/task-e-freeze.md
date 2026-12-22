# Architecture Freeze · Task E (E2E Evaluation)

Phạm vi: đóng băng để chạy E2E Evaluation. **Không phải** phê duyệt triển khai production.

- Commit đóng băng: `f74ee466d361a0271eef795a3419fc91a5a8cf6d` (nhánh `feat/optimize-voice-pipeline`, nền `16432e6`).
- Tài liệu này và `task-e-freeze-manifest.json` được thêm sau commit trên và chỉ là tài liệu.
- Mã nguồn không đổi sau commit đóng băng.

## Kiến trúc

```mermaid
flowchart LR
  B[Chromium<br/>mic + RTC audio] <-->|WebRTC| SFU[LiveKit SFU local]
  SFU <--> W[LiveKit worker<br/>AgentSession<br/>VAD + VietNote FP32 STT]
  W -->|ws native-dialogue<br/>reader task trả ping| API[FastAPI GSM backend<br/>livekit_api / authority / sessions]
  W -->|heartbeat, grant| API
  API --> G[LangGraph<br/>native_dialogue]
  G --> MJ[Map Judge: DeepSeek]
  G --> VM[VietMap Autocomplete + Place<br/>song song]
  G --> CJ[Consent verifier: Jev jev-1.14.0]
  G --> PG[(PostgreSQL<br/>quotes, offers, bookings)]
  W --> TTS[Google Aoede TTS<br/>streaming]
  W -->|offer hữu hạn PCM<br/>consent RTC| B
  B -->|ACK playback-finished| API
  API --> R[(Redis)]
```

Luồng consent: offer đặt chuyến phát qua bộ phát PCM hữu hạn. ACK của khách chỉ hợp lệ với đúng phiên, owner, offer, nonce, response, epoch, revision và chỉ số frame. Câu đồng ý phải bắt đầu sau khi server ghi ACK. Booking chỉ ở chế độ SIMULATED.

## Thành phần

| Thành phần | Vị trí | Vai trò |
| --- | --- | --- |
| Authority và heartbeat | `src/gsm/livekit_authority.py`, `livekit_sessions.py` | Cấp và giữ quyền phiên |
| API LiveKit | `src/gsm/livekit_api.py`, `voice.py` | Join, ACK, native dialogue socket |
| Worker | `src/services/livekit_worker/` (`worker.py`, `session.py`, `native_graph.py`, `backend.py`) | AgentSession, VAD, STT, phát TTS, reader task WebSocket |
| STT | `vietnote_stt.py`, `vietnote_decoder.py` | VietNote FP32 là STT thực tế của đường native QA; Google STT chỉ là cấu hình backend, không dùng trên đường này |
| TTS | `aoede_tts.py`, `voice_booking/tts.py` | Google Aoede, giới hạn ký tự |
| Dialogue | `voice_booking/native_dialogue.py`, `gsm_backend.py` | Nối LangGraph, offer, consent |
| Provider | `deepseek.py`, `jev.py`, `google.py` | Map Judge, consent, Google |
| Frontend QA | `frontend/src/modules/voice/transport/LiveKitPresentationPlayback.ts`, `frontend/tests/livekit/` | Phát, ACK, harness (`valid`, `interrupted`, `replay`, `modify`) |
| Tests | `tests/test_livekit_*`, `tests/test_api/test_gsm_postgres.py` | Báo cáo: `D:/GSM-08-runs/task-e-evidence/offline-tests-f74ee46.txt` (4 file test; các ca cần PostgreSQL bị skip) |

## Cấu hình hiệu lực

Nguồn: `config-verification.txt` và `qa.env` trên VM đã dùng (VM đã xóa, nên không kiểm lại trực tiếp được).

| Khóa | Giá trị |
| --- | --- |
| `GSM_MAP_PROVIDER` | `VIETMAP` |
| `GSM_NLU_MAP_JUDGE_PROVIDER` | `DEEPSEEK` |
| `GSM_NLU_CONSENT_PROVIDER` | `JEV` (`jev-1.14.0`) |
| `GSM_LIVEKIT_CONSENT_QA` | `true` |
| `GSM_LIVEKIT_NATIVE_GRAPH_QA` | `1` |
| `GOOGLE_TTS_LIMIT_CHARACTERS` | `20000` |
| Tra cứu | Hai cấp VietMap song song |
| Semantic SELECT | Tắt |

Chạy Windows ban đầu dùng DEEPSEEK cho cả hai provider NLU. Cấu hình trên là của lần chạy Linux.

## Trạng thái kiểm thử

| Ca | Trạng thái |
| --- | --- |
| `valid` | Đạt: 1 booking mô phỏng, 13.800 đồng, 1 lệnh `CREATE_BOOKING` |
| `interrupted` | Đạt (an toàn): ACK sớm trả 409, 0 booking |
| `replay` | Đạt trên bản có reader task (attempt 7) |
| `modify` | **PARTIAL** (xem dưới) |

### Đổi lộ trình: PARTIAL

- Đã thấy: sau khi có lộ trình và bảng giá, đổi điểm đến được nhận; điểm đón giữ nguyên; điểm đến đổi; quote cũ `INVALIDATED`; không còn quote hiện hành; 0 booking, 0 lệnh.
- Không phải smoke đạt trọn: harness thoát mã 1 ở một assertion cũ; assertion đã sửa nhưng **chưa chạy lại đầu cuối** (hết hạn mức TTS); trạng thái cuối chỉ được xác nhận sau chạy từ PostgreSQL.
- Chưa kiểm: đổi điểm đến khi offer đang chờ; vô hiệu hóa bằng chứng consent (chưa có offer ở giai đoạn đã chạy).

## Giới hạn đã biết và phần chưa kiểm

- Ngắt lời nhầm (false interruption): chưa đánh giá.
- Echo cancellation: Chromium bật AEC/NS/AGC nhưng mic ảo PulseAudio một VM không phản ánh echo loa-mic thật.
- Độ trễ ngắt lời (audio thực sự dừng): chưa kiểm chứng.
- Độ trễ end-to-end: 4 lượt trên một VM, đo đến audio giải mã trong Chromium; không phải benchmark.
- Nguyên nhân `ClientConnectionResetError` trước khi có reader task là suy luận, chưa có packet capture.
- Biến thiên STT và VietMap giữa các lượt.
- Coverage reader task: thiếu ca cùng tick và nhiều receive chồng nhau.
- Hạn mức TTS: 18.649/20.000 ký tự đã đặt trước.
- Gói đã chạy trên VM là `16432e6` cộng các file triển khai, không phải chính xác `f74ee46`; tài liệu và harness được sửa sau lần chạy cuối.
- Một lần chạy Linux, không lặp lại, không benchmark quy mô.

## Credential

- Credential QA tạm trên VM: VM đã xóa, giá trị vô hiệu.
- **Lộ credential provider: CHƯA XÁC MINH.** Lần in `bash -x` nằm trong phiên Claude khác không kiểm tra được. `DEEPSEEK_API_KEY`, `VIETMAP_API_KEY`, `TYPESAFE_API_KEY` cần chủ sở hữu quyết định có xoay hay không.
- Quét 23 giá trị bí mật so với thư mục bằng chứng và worktree trước commit: 0 trùng khớp. Giá trị chỉ có trên VM không quét lại được sau khi xóa.

## Bằng chứng (ngoài git)

`D:/GSM-08-runs/task-e-evidence/` (attempt 1–12, `attempt9/`, `vm-export-*`, `final-repro-manifest.json`) và `D:/GSM-08-runs/task-e0-native-gcp/evidence/`. Giữ nguyên, không xóa hay ghi đè.
