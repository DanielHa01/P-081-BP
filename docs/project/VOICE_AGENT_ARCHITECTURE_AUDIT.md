# GSM-08 — Audit nhanh kiến trúc Voice và LangGraph

**Phạm vi.** Đọc `Ama2352/flow-debug@3703601`, cùng SHA mà production báo qua `/ready` ngày 06/12/2026. Hai luồng audit rà source song song. Không chạy benchmark hay kiểm thử mới. `Confirmed` xác nhận hành vi trong code, `Suspected` là tác động cần đối chiếu runtime, `Opportunity` là hướng có thể thử. Impact và Effort là nhận định tương đối.

## 1. Kiến trúc hiện tại

**Voice pipeline**

```mermaid
flowchart LR
    Mic["Mic → AEC của browser → AudioContext 16 kHz"]
    W["AudioWorklet → PCM16 20 ms → JSON/base64 WSS"]
    Host["Voice host kiểm phiên, epoch và khung PCM"]
    Vad["Silero: endpoint im lặng hoặc commit thủ công"]
    STT["Google STT V2 Recognize → transcript cuối"]
    State["Ghi transcript và đồng bộ snapshot"]
    G["LangGraph → VoiceReply hoàn chỉnh"]
    T["Google TTS unary theo đoạn → WAV → PCM"]
    Out["Server gửi khung qua WSS → browser đệm và phát"]
    Ack["ACK phát xong → ghi proof nếu khớp"]
    Human["HUMAN: relay PCM giữa hai peer"]
    Mic --> W --> Host
    Host -->|AGENT| Vad --> STT --> State --> G --> T --> Out --> Ack
    Host -->|HUMAN| Human
    Out -. "Ngắt / reconnect / sửa state → epoch mới" .-> Host
    Ack -. "Proof gắn lời đã phát và revision" .-> G
```

**LangGraph và ranh giới nghiệp vụ**

```mermaid
flowchart TD
    H["Voice host gửi FinalTurn"] --> R["read_call: refresh PostgreSQL và state phiên"]
    R --> I["interpret: xử lý shortcut hoặc gọi DeepSeek NLU"]
    I --> E{"Chọn nhánh theo intent, offer và trạng thái booking"}
    E -->|Handoff rõ ràng| O["handoff"]
    E -->|Booking chưa rõ kết quả / offer hiện hành| B["booking: xử lý hội thoại và giao dịch"]
    E -->|Tra lịch sử| L["history"]
    E -->|Mặc định| B
    B --> A["Sửa địa chỉ / làm rõ → Autocomplete → Judge → Place khi cần"]
    B --> Q["Xác nhận tuyến / lấy giá / chọn xe"]
    Q --> C["Proof đúng offer → xác minh consent → nghiệp vụ PostgreSQL"]
    A --> V["VoiceReply → voice host"]
    Q --> V
    C --> V
    O --> V
    L --> V
```

[Voice host](../../src/services/voice_booking/host.py#L824) · [Graph và routing](../../src/agents/voice_booking_graph.py#L1287) · [Hợp đồng thoại](../contracts/voicecontract.md)

## 2. Findings

| ID | Component | Thiết kế hiện tại | Vấn đề hoặc nghi vấn | Hướng cải thiện | Impact | Effort | Confidence | Source reference |
|---|---|---|---|---|---|---|---|---|
| V1 | Endpoint và STT | Silero online chờ 1.280 ms im lặng, hoặc chốt thủ công. Google `Recognize` nhận WAV của lượt đã chốt | Lượt tự động có khoảng chờ cố định trước khi STT bắt đầu. Các bước STT và hiểu câu chạy tuần tự | Tách các loại lượt khi đánh giá endpoint, đặc biệt địa chỉ có khoảng ngắt và câu đồng ý ngắn. Chỉ cân nhắc interim sau khi xác định lợi ích và ảnh hưởng lên độ chính xác | High | Medium | Confirmed | [Silero endpoint](../../src/services/voice_booking/audio.py#L40) · [Unary STT](../../src/services/voice_booking/stt.py#L38) |
| V2 | TTS và khung đầu | Host chia phản hồi thành đoạn, chờ từng RPC rồi ghép toàn bộ PCM trước khi gửi. Browser phát tăng dần theo khung | Lời đáp nhiều đoạn kéo dài thời gian tới audio đầu. Streaming WebSocket bắt đầu sau khi tất cả đoạn đã tổng hợp | Cân nhắc phát đoạn đầu sớm cho lời đáp thông tin, sau khi xác định cách xử lý lỗi giữa chừng. Giữ nguyên yêu cầu phát đủ lời xác nhận | High | Medium | Confirmed | [Vòng lặp TTS và gửi khung](../../src/services/voice_booking/host.py#L1025) |
| V3 | Playback buffer | TTS dùng lead cố định 650 ms khi bắt đầu hoặc khi lịch phát bị hụt. Mỗi khung tạo một AudioBufferSource | Buffer bảo vệ playback nhưng cộng thời gian chờ ở cả kết nối ổn định. Mức lead phù hợp phụ thuộc jitter và thiết bị | Dùng marker nhận khung → phát cùng số lần hụt để quyết định mức đệm theo quan sát | High | Medium | Confirmed | [Lead](../../frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts#L38) · [Lên lịch phát](../../frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts#L592) |
| V4 | Audio framing | PCM mono 16 kHz, 20 ms, đóng JSON/base64 và gửi từng khung | Nhiều lần serialize, tạo ID và chuyển buffer. Mức ảnh hưởng trên mobile và khi nhiều cuộc gọi còn chưa rõ | Đo buffer và tải xử lý trước khi cân nhắc gộp khung hoặc dùng binary. Giữ thứ tự frame và ranh giới commit | Medium | Medium | Suspected | [Client gửi PCM](../../frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts#L194) · [Server gửi PCM](../../src/services/voice_booking/host.py#L1048) |
| V5 | AEC và chất lượng mic | Browser được yêu cầu AEC. Noise Suppression và AGC theo thiết lập trình duyệt | Khác biệt thiết bị khó chẩn đoán. Tiếng vọng còn sót có thể bị Silero nhận là tiếng nói | Ghi nhận cài đặt track dạng cờ, không thu raw audio, rồi đối chiếu ca loa ngoài và tai nghe trước khi chỉnh constraints | Medium | Low | Suspected | [Constraints](../../frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts#L107) · [Silero](../../src/services/voice_booking/audio.py#L90) |
| V6 | Ngắt lời và lượt chồng | Host bỏ audio ở một số trạng thái chờ final hoặc nói chồng. Auto barge-in có cờ riêng và chặn trong lúc đọc xác nhận booking | Lượt chen lời có thể bị bỏ hoặc khách phải nói lại. Mốc server gửi khung đầu đến trước lúc loa phát | Phân biệt lời chen khi đang xử lý, khi đệm và khi đang phát. Giữ thao tác ngắt thủ công và proof consent khi thử thay đổi | High | High | Confirmed | [Nhận input](../../src/services/voice_booking/host.py#L598) · [Overlap](../../src/services/voice_booking/host.py#L679) |
| V7 | Hủy và tài nguyên provider | Hủy thay epoch và vô hiệu hóa phản hồi. STT/TTS chạy unary trong worker thread. TTS có khóa tổng hợp theo cuộc gọi | RPC đã chạy có thể tiếp tục sau khi khách ngắt. Phản hồi mới có thể chờ khóa TTS | Đo `voice.tts.queue` quanh các ca cancel. Đặt deadline và hủy công việc khi adapter hỗ trợ. Giữ rào epoch cho kết quả cũ | Medium | High | Confirmed | [Cancel](../../src/services/voice_booking/host.py#L544) · [Khóa tổng hợp](../../src/services/voice_booking/host.py#L998) |
| V8 | Kết nối và đồng bộ trạng thái | Google, DeepSeek và VietMap đã tái sử dụng client. Voice host poll snapshot/journal mỗi 500 ms và gọi sync quanh graph | Với nhiều socket, polling cùng đọc PostgreSQL có thể làm nặng thread pool và tăng tail latency. Chưa có số đo tải cho giả thuyết này | Đối chiếu số lần sync hữu ích, độ trễ DB và mức đồng thời. Cân nhắc giảm đọc dư khi idle mà vẫn phát hiện nhanh thay đổi revision/epoch | Medium | Medium | Suspected | [Host sync và poll](../../src/services/voice_booking/host.py#L435) · [Google client](../../src/services/voice_booking/google.py#L100) · [VietMap HTTP client](../../src/gsm/provider_http.py#L28) |
| V9 | Usage ledger Google | M?i RPC kh?a file, ??c l?i to?n b? JSONL ?? reserve r?i fsync c? k?t qu? reserve v? finish | I/O t?ng theo ?? d?i ledger, k? c? khi t?t cap local. Kh?a chung c? th? n?i ?u?i c?c l??t STT/TTS | Xem x?t t?ng h?p h?u h?n v? l?u l?ch s? theo k?. Gi? quota, ??i so?t v? t?nh nguy?n t? | Medium | Medium | Confirmed | [Usage ledger](../../src/services/voice_booking/google.py#L195) |
| V10 | Silero tr?n receive task | M?i append ki?m th? t? v? g?i detector ??ng b? tr?n task nh?n WebSocket | M?c ?nh h??ng c?a CPU detector t?i fairness gi?a c?c socket ch?a r? | ??i chi?u detector time, ingress jitter v? s? socket tr??c khi ??i c?ch l?p l?ch x? l? | Medium | Medium | Suspected | [TurnSession append](../../src/services/voice_booking/turn_session.py#L103) ? [Silero feed](../../src/services/voice_booking/audio.py#L165) |
| V11 | Audio d?ng l?i | L?i ch?o c? ??nh ?i qua c?ng ???ng Google TTS v?i ph?n h?i ??ng | C? th? tr?nh RPC cho l?i m? ??u t?nh ???c d?ng l?i | C?n nh?c cache h?u h?n theo text, model, gi?ng v? sample rate. Ch? ?p d?ng n?i dung t?nh d?ng chung | Medium | Low | Opportunity | [Ch?n l?i ch?o](../../src/services/voice_booking/host.py#L494) ? [T?ng h?p](../../src/services/voice_booking/host.py#L1024) |
| G1 | Routing và rules | Graph chỉ có năm node. Fast path, regex, NLU và sửa quyết định tập trung trong `_interpret_turn`; node `booking` điều phối nhiều loại lượt | Khó biết một rule mới có che nhánh phía sau không. X-Ray chỉ cho biết nhánh ngoài của nhiều quyết định nhỏ | Làm rõ thứ tự ưu tiên và tách các quyết định thuần theo mục đích. Giữ ưu tiên hiện tại và bộ kiểm tra nghiệp vụ | High | Medium | Confirmed | [Interpret](../../src/agents/voice_booking_graph.py#L1684) · [Chọn nhánh](../../src/agents/voice_booking_graph.py#L2025) · [Booking node](../../src/agents/voice_booking_graph.py#L2686) |
| G2 | State và memory | PostgreSQL giữ snapshot chuẩn; `_Call` giữ offer, đề xuất, làm rõ và trạng thái chờ tạm trong RAM | Client, graph và host phải phối hợp reset sau sửa thông tin hoặc reconnect. Context NLU có thể khác điều khách vừa thấy/nghe nếu cập nhật thiếu | Gom cách xác định đang chờ gì vào một lớp state có kiểu rõ. Giữ quyền của snapshot, revision, epoch và receipt | High | High | Confirmed | [State trong RAM](../../src/agents/voice_booking_graph.py#L212) · [Context NLU](../../src/agents/voice_booking_graph.py#L965) · [Reconnect](../../src/agents/voice_booking_graph.py#L1506) |
| G3 | VietMap và Judge | Hai điểm có thể gọi `checked_lookup` tuần tự theo vai trò. Mỗi lần có Autocomplete, Judge nếu có ứng viên, rồi Place cho ứng viên giữ lại | Lượt có đủ hai đầu tuyến có thể chờ hai vòng Judge và nhiều Place tuần tự. Retry format kéo dài lượt lỗi | Dùng lại khả năng Judge đánh giá hai vai trò trong cùng request hoặc thử song song có giới hạn cho lookup chỉ đọc. Áp cập nhật địa chỉ và revision theo thứ tự hiện hành | High | Medium | Confirmed | [Preflight hai đầu tuyến](../../src/agents/voice_booking_graph.py#L2412) · [Judge và Place](../../src/agents/voice_address_judge.py#L102) |
| G4 | Quote trước fast path | `_interpret_turn` đọc quote hiện hành và có thể đọc confirmation trước khi xử lý một số câu tạm dừng, hỏi lại hoặc từ chối; nhánh báo giá cũng có đường đọc lại quote | Có DB read chưa chắc cần cho những câu chỉ cần state hội thoại | Trì hoãn các lần đọc chỉ ở đường chứng minh độc lập với quote. Giữ kiểm quote còn hạn và khớp revision khi xác nhận hoặc ghi | Medium | Low | Confirmed | [Đọc trước shortcut](../../src/agents/voice_booking_graph.py#L1684) · [Đọc offer](../../src/agents/voice_booking_graph.py#L2006) · [Đọc lại quote](../../src/agents/voice_booking_graph.py#L3279) |
| G5 | Khóa khi đóng hoặc chạy graph | Khóa theo call giữ qua `graph.invoke` và RPC. Đường đóng call lấy khóa quản lý phiên rồi đợi khóa call | Cuộc gọi chậm có thể kéo dài việc đóng phiên và làm các call khác chờ khóa chung | Tách thời gian đợi khóa call khỏi vùng khóa chung nếu giữ được thứ tự reconnect và cô lập state. Giữ tuần tự theo cuộc gọi với thao tác ghi | High | Medium | Suspected | [Invoke dưới khóa](../../src/agents/voice_booking_graph.py#L1322) · [Đóng call](../../src/agents/voice_booking_graph.py#L1506) |
| G6 | Vòng làm rõ | Counter dựa vào slot và revision. Một số lượt `GENERAL_PLACE` reset counter. Shortcut và preflight có thể phát lại câu hỏi hoặc menu | Các lượt đổi cách diễn đạt nhưng chưa có thêm vị trí hợp lệ có thể trông như tiến triển. Chưa xác nhận tần suất lặp của bản hiện tại | Định nghĩa tiến triển bằng dữ kiện mới, ứng viên mới hoặc xác nhận hợp lệ. Dùng cùng tiêu chí cho hỏi lại và mở nhập tay/handoff | High | Medium | Suspected | [Bộ đếm làm rõ](../../src/agents/voice_booking_graph.py#L1375) · [Xử lý lựa chọn và làm rõ](../../src/agents/voice_booking_graph.py#L1818) |
| G7 | Prompt và chi phí NLU | Gửi prompt, schema và context dựng lại mỗi lần gọi. Menu/app state ảnh hưởng dữ liệu được đưa vào. Judge đọc prompt từ đĩa mỗi lần gọi | Context không cần cho lượt hiện tại có thể tăng token và làm lẫn vai trò. Mức ảnh hưởng của I/O đọc prompt chưa được đo | Nạp prompt Judge tĩnh lúc khởi tạo. So lượng token theo loại lượt rồi rút context lặp, giữ đủ câu hỏi đang chờ, vai trò điểm và offer | Medium | Low | Opportunity | [NLU request](../../src/agents/gsm_voice_understanding.py#L43) · [Context](../../src/agents/voice_booking_graph.py#L965) · [Prompt Judge](../../src/agents/voice_address_judge.py#L173) |
| X1 | Ranh giới graph → TTS | Graph trả một `VoiceReply` hoàn chỉnh. LangGraph không sinh một luồng token trả lời tự do để TTS đọc dần | Prefill dựa trên transcript chưa chốt có thể chạy việc sai; phát một phần câu có thể thay đổi nghĩa của lời xác nhận | Ưu tiên chồng lấp đọc dữ liệu, chuẩn bị audio tĩnh hoặc phát sớm đoạn thông tin độc lập. Đánh giá streaming ở ranh giới này dựa trên cách graph thực sự tạo câu | High | High | Opportunity | [Graph invoke](../../src/agents/voice_booking_graph.py#L1322) · [Ranh giới sang phản hồi](../../src/services/voice_booking/host.py#L885) |

## 3. Các điểm nghẽn chính

- **Latency E2E.** Ba chặng tuần tự nổi bật là chốt lượt rồi STT, chuỗi VietMap–Judge–Place nếu có địa chỉ mới, và TTS phải tổng hợp đủ rồi browser mới đệm để phát. Dùng thời gian từ dứt lời đến phát hữu ích để ưu tiên. Duration của `voice.turn` chỉ phản ánh phần xử lý backend.
- **Chất lượng hội thoại.** Rủi ro hỏi lại tập trung ở lượt ngắn phụ thuộc câu hỏi trước, chọn ứng viên cùng tên và bổ sung mốc cho một điểm. Counter theo slot/revision bỏ sót tình huống menu được phát lại mà không có dữ kiện mới. Khi khách chen lời, host còn có thể loại audio theo trạng thái đang bận.
- **Độ phức tạp và bảo trì.** Số node ít, nhưng policy chia giữa nhánh trước NLU, sửa proposal sau NLU, logic trong node booking và dữ liệu state ở nhiều lớp. Một thay đổi nhỏ về thứ tự có thể ảnh hưởng nhiều hành trình. Khó nhất là giữ cùng cách hiểu giữa thông tin đã hiển thị, lời đã phát và snapshot được backend chấp nhận.

## 4. Quick wins

- Nạp prompt Judge một lần theo vòng đời adapter. Kiểm token thực tế theo loại lượt từ dữ liệu hiện có để tìm phần context lặp, trước khi sửa prompt.
- Xác định các shortcut độc lập với quote và dời DB read khỏi đường này. Giữ điều kiện hiệu lực trước các bước xác nhận hoặc ghi dữ liệu.
- Dùng trace hiện tại để tách thời gian **chờ chốt lượt**, **đợi TTS**, **browser nhận đến phát** và **chờ ACK**. Đối chiếu với thông báo hỏi lại và cancel trước khi đổi buffer, endpoint hay barge-in.
- Ghi nhận một lý do và dấu hiệu tiến triển nhất quán khi hỏi lại địa chỉ. Dùng cùng cách đọc cho menu, xác nhận ứng viên và đề nghị nhập tay/handoff.

## 5. Cân nhắc trước khi refactor

- **Endpoint, interim và speculative work.** Việc đọc trước có thể hữu ích nếu kết quả cũ bị bỏ khi transcript đổi. Chốt lượt sai có thể cắt vế phủ định hoặc địa chỉ có nhịp ngập ngừng. Giữ thao tác ghi, xác nhận và báo giá có hiệu lực sau ranh giới hiện hành.
- **TTS theo đoạn và cache audio.** Lời chào hoặc lỗi chung là ứng viên cache theo text, giọng và cấu hình. Với lời đọc giá, địa chỉ và xác nhận, ưu tiên thông tin đúng revision và ACK của toàn bộ lời đã phát.
- **Song song hóa lookup.** Hai vai trò dùng chung một request Judge có thể giảm số vòng gọi, nhưng input và phân loại lỗi thay đổi. Giữ đối chiếu vai trò, giới hạn tải, xác minh Place và áp kết quả đúng revision.
- **Tập trung state và rút gọn routing.** Giữ rõ nguồn chuẩn PostgreSQL, state dùng để hỏi tiếp và proof gắn với offer. Kiểm replay, reconnect, sửa thông tin và lần đặt xe chưa rõ kết quả trước khi đổi khóa hoặc chuyển state. Bước LLM xác minh consent chỉ chạy có điều kiện, có vai trò riêng với đề xuất NLU và kiểm tra giao dịch. [Xác minh consent](../../src/agents/voice_booking_graph.py#L3048)
