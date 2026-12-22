# Kiểm toán Guardrails & Safety của GSM-08

**Kết luận — đủ nền tảng cho pilot có giám sát với điều xe mô phỏng, chưa đủ bằng chứng để mở đặt xe thương mại qua thoại.** Backend tập trung việc tạo chuyến ở một giao dịch kiểm tra chủ phiên, báo giá, bản xác nhận, khóa chống gửi trùng và kết quả điều xe. Hai khoảng trống quan trọng nằm trước giao dịch. Quyền thoại có thể tiếp tục sau khi phiên web cấp quyền đã hết hạn hoặc bị thu hồi. Với đường AI, hai lượt suy luận và một xác nhận phát từ trình duyệt vẫn phụ thuộc vào việc audio thực sự đến từ người đã nghe và đồng ý. Đường tổng đài dựa trên lời xác nhận của nhân viên được giao ca, đúng theo hợp đồng hiện hành. Cần quyết định mức bảo đảm consent trước khi dùng cho chuyến thật.

Phạm vi là nhánh `Ama2352/flow-debug`, commit `7223b690f0ce30e772602ab87761b76bf7b0e7c8`. Production công khai trả sẵn sàng và SHA `f972fe79a886da7e5cd4431aacd0c7dc1df8c5f5`. Chênh lệch Git giữa hai SHA chỉ ở một test VietMap. Kiểm toán đọc mã nguồn và hợp đồng, chạy fixture và PostgreSQL cô lập, và đối chiếu độc lập các đường ghi. Chỉ đọc `/ready` trên production. [Cách kiểm và giới hạn](guardrails-safety-verification.md)

## Hệ thống đang chạy như thế nào

```mermaid
flowchart TD
  subgraph U["Client và môi trường âm thanh — dữ liệu không tin cậy"]
    C["Mic, lời khách, tiếng vọng hoặc audio phát lại"]
    W["React — hiển thị offer, gửi ACK phát xong, thao tác đặt"]
    O["Tổng đài — xác nhận đã nghe khách đồng ý"]
  end
  subgraph S["Backend GSM-08 — biên xác thực và thực thi"]
    A["REST — OTP, Bearer và phiên web, role và owner"]
    H["VoiceHost — origin, ticket một lần, call, epoch, frame, VAD"]
    G["LangGraph — đọc state → diễn giải → đặt xe, lịch sử hoặc tổng đài"]
    X["Adapter typed — ứng viên xác minh, revision, kiểm scope"]
    P["Kiểm chứng consent theo kênh — SCREEN, VOICE, OPERATOR"]
    B["Giao dịch booking — khóa, offer/hash hiện hành, idempotency, allocate"]
    D[("PostgreSQL — call, proof, receipt, booking, journal")]
    R["Phản hồi theo trạng thái DB — màn hình hoặc câu đọc"]
    L["Audit JSONL và timing opt-in"]
  end
  subgraph E["Dịch vụ ngoài — phản hồi là dữ liệu"]
    ST["Google STT"]
    N["DeepSeek — NLU, Judge địa điểm, verifier consent"]
    V["VietMap — Autocomplete, Place, Route"]
    T["Google TTS"]
  end
  W --> A -->|"cấp ticket theo call"| H
  C --> H --> ST -->|"final, kiểm epoch và trùng"| G
  W -->|"ACK theo response, epoch và frame"| H
  G <-->|"schema, lọc PII, quote evidence"| N
  G -->|"quyết định trở thành lời gọi có kiểu"| X
  X <--> V
  X -->|"route, quote, handoff được ghi theo scope"| D
  X -->|"final sau bản đọc và verifier"| P
  A -->|"BUTTON hoặc dịch vụ thoại nội bộ"| P
  O --> A
  A -->|"nhân viên được giao ca tự ghi nhận consent"| P
  P --> B --> D --> R --> T --> W
  R --> W
  H --> L
  G --> L
  A -. "logout không thu hồi ticket hoặc socket hiện có" .-> H
  C -. "PCM được gán speaker theo socket" .-> G
```

LLM trả đề xuất ngữ nghĩa có cấu trúc. Graph chọn nhánh và gọi hàm được khai báo trong code. Backend kiểm revision và quyền trước các lần ghi. Với voice booking, adapter chỉ tạo proof từ lượt final sau ACK hợp lệ, rồi backend kiểm lại proof với đúng call, epoch, confirmation ID và hash của bản tóm tắt. Backend kiểm được tính nhất quán của proof. Việc nghe bản đọc và ý định thật của người nói vẫn phụ thuộc vào client, nguồn audio và hai lượt suy luận. Với BUTTON, yêu cầu ghi của khách đã xác thực là hành vi đồng ý. Với OPERATOR, nhân viên được giao ca tự ghi nhận đã nghe khách đồng ý. Cả ba hội tụ tại cùng hàm ghi booking. [Hợp đồng REST](../contracts/apicontract.md#chuỗi-đặt-xe) · [Hợp đồng voice](../contracts/voicecontract.md) · [Đường ghi và bằng chứng](guardrails-safety-verification.md)

Nhấn ngắt lời, ngắt công việc đang xử lý và hủy nghiệp vụ là ba việc riêng. Host dừng phát và có thể tăng `audio_epoch`. LLM đang chạy ở thread có thể vẫn hoàn tất. Nếu lượt ngắt thắng khóa DB, lượt cũ mất quyền ghi. Nếu commit thắng trước, mã chuyến đã ghi vẫn có hiệu lực và phải đối soát. Câu xin dừng đặt áp dụng cho offer còn chờ. Không tìm thấy thao tác hủy chuyến đã xác nhận trong contract được kiểm. [Host](../../src/services/voice_booking/host.py#L499) · [Dừng yêu cầu](../../src/agents/voice_booking_graph.py#L2888)

## Nguyên tắc đối chiếu

| Loại nguồn | Nguyên tắc áp dụng và trạng thái GSM-08 |
|---|---|
| **NIST AI 600-1**, hồ sơ quản trị rủi ro | Xác định owner, điều kiện vận hành, đo trên phiên bản và điều kiện đại diện, quản trị dữ liệu và sự cố. GSM-08 có hợp đồng, bàn giao và bằng chứng thử. Còn thiếu cổng phê duyệt có số liệu audio thật, quy định lưu audit và quy trình phản ứng với vi phạm consent. [NIST](https://doi.org/10.6028/NIST.AI.600-1) |
| **OWASP**, hướng dẫn an ninh | Giới hạn quyền tool và kiểm quyền độc lập ở nơi thực thi. ASI01/02 áp dụng với prompt, nhãn địa điểm và lệnh ghi. ASI03 áp dụng với owner, operator và vòng đời ticket. ASI04 áp dụng với thư viện, giá và provider. ASI06 áp dụng với state và dữ liệu bên ngoài. ASI08 áp dụng với retry và lỗi lan truyền. ASI09 áp dụng với lời đọc giá, trạng thái và yêu cầu consent. ASI05 và ASI10 là phòng thủ theo phạm vi, vì luồng runtime này có tool cố định và chưa thấy năng lực thực thi code tùy ý hay tác nhân tự triển khai. ASI07 không áp dụng trực tiếp cho graph đơn tác nhân. Các lượt Judge và verifier là các bước đánh giá, còn relay là người–người. [OWASP Agentic Top 10](https://genai.owasp.org/top-10-for-agentic-applications-2026/) · [Excessive Agency](https://genai.owasp.org/llm2026/llm032026-excessive-agency/) |
| **OpenAI**, hướng dẫn thiết kế agent | Phân loại tool theo tác động, phân lớp kiểm tra, chuyển người khi lặp lỗi và đặt phê duyệt trước tác động khó đảo. GSM-08 đã có phân lớp; cần nâng mức bảo đảm với ghi booking thật. URL tài liệu thực hành được cung cấp không truy cập được qua công cụ. Đã đọc trang chính thức có URL cập nhật và PDF do OpenAI phát hành. [Practical Guide](https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/) · [Guardrails and human review](https://developers.openai.com/api/docs/guides/agents/guardrails-approvals) |
| **AWS**, thực hành giao dịch | Một ý định có một khóa do caller chỉ định. Ghi tác động và biên nhận nguyên tử, replay cùng kết quả, từ chối thay payload và xử lý lần đến muộn. GSM-08 thực hiện tốt trong phạm vi call/confirmation, còn khoảng trống điều phối phục hồi giọng nói khi tiến trình khởi động lại. [AWS Builders’ Library](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) |
| **LiveKit**, thực hành hội thoại thoại | Tách điểm kết thúc lượt, noise/backchannel, ngắt phát và generation. Đo trên mic và loa thực tế vì độ trễ và cắt lời ảnh hưởng lẫn nhau. GSM-08 có buffer, VAD, chống lượt cũ và ngắt tay. Chưa có cơ sở coi echo cancellation và ACK là bằng chứng người đúng đã đồng ý. [Turn handling](https://docs.livekit.io/agents/logic/turns/) · [Turn-taking tuning](https://docs.livekit.io/agents/logic/turns/tuning/) |

Các quy tắc **GSM-08** về route/offer hiện hành, chống ghi trùng, quyền chủ chuyến và attestation của tổng đài đến từ contract nội bộ. Hướng dẫn ngành giúp chọn mức bảo đảm và cách kiểm, không thay đổi hợp đồng hiện hành.

## Kết quả và ưu tiên

| Ưu tiên | Phát hiện | Ý nghĩa cho phát hành |
|---|---|---|
| **P0 · GS-01** | Ticket và socket không mang quyền phiên gốc có thể thu hồi. Kiểm quyền REST dừng ở biên chuyển sang thoại. | Chặn mở giao dịch thoại thật cho tới khi revoke/expiry được kiểm cả lúc nối và trước lần ghi. |
| **P0 · GS-02, GS-03** | AI thiếu bằng chứng độc lập về người đồng ý. Nhân viên có thể tự ghi attestation theo contract. | Khi mở điều xe thật, cần xác nhận gắn với khách hoặc quyết định rủi ro rõ ràng cho đường do nhân viên hỗ trợ. Trong pilot giữ báo giá/chuẩn bị bằng AI và có thể yêu cầu nút của khách tại bước chốt. |
| **P0 · GS-04, GS-05** | Race khi kết thúc và đứt kết nối, cùng khóa đối soát UNKNOWN trong bộ nhớ, chưa được kiểm đầy đủ khi tiến trình chết. | Chặn mở rộng tới giao dịch thật nếu không chứng minh được thứ tự cancel/commit và phục hồi đúng operation qua restart. Duy trì khóa hiện tại và trạng thái chưa rõ. |
| **P1 · GS-06 đến GS-10** | Audit còn thiếu verdict đáng tin, có khoảng trống lưu dữ liệu, dữ liệu nhãn từ tool có thể đi vào phản hồi, fallback chưa đều, và chưa đo tải/độ trễ an toàn trên cấu hình đích. | Sửa khả năng truy dấu và quy định dữ liệu trước khi mở rộng người dùng. Ưu tiên test tác động và công bố giới hạn trong pilot. |
| **P2 · GS-11** | Nhiều cờ điều phối làm khó việc rà tất cả đường quay lại và giữ vòng hỏi lại hữu hạn. | Viết test theo bảng chuyển trạng thái, rồi thu gọn graph sau khi kiểm các cổng an toàn. |

Không phát hiện đường công khai cho phép người ngoài tạo booking mà không qua các kiểm tra. Kết luận này có phạm vi mã nguồn và fixture đã chạy, không phải chứng nhận không có bypass. [Phát hiện, bất biến và test cần thêm](guardrails-safety-findings.md) · [Ma trận A–I](guardrails-safety-coverage-matrix.csv)

Ma trận 38 ca có 17 ca VERIFIED trong điều kiện đã chạy, 16 ca PARTIAL và hai khoảng trống MISSING. Ba ca còn lại lần lượt cần xác minh vận hành, chưa rõ cấu hình hoặc không áp dụng. Bộ kiểm giao dịch PostgreSQL đạt 40 ca. Ba test fixture đỏ với hành vi hoặc câu chữ fallback. Hai ca Chromium chưa đi hết luồng. Harness gốc dừng ở nút mic, lượt chạy gắn thêm readiness đã qua bước đó rồi dừng ở các kiểm tra giao diện trước kết quả giao dịch. [Số đếm, điều kiện và lỗi](guardrails-safety-verification.md)

## Kiến trúc đích tối thiểu

```mermaid
flowchart LR
  I["Audio hoặc UI"] --> S["Quyền theo phiên và call — hết hạn, thu hồi, epoch"]
  S --> G["Graph — đề xuất có kiểu và truy vấn chỉ đọc"]
  G --> O["Offer bất biến — route, xe, giá, revision, hash"]
  O --> C["Cổng consent theo kênh — khách xác nhận offer hiện hành"]
  C --> B["Một hàm thực thi — khóa, kiểm quyền và trạng thái, receipt"]
  B --> D[("DB — tác động và kết quả cùng giao dịch")]
  D --> R["Đối soát theo operation qua reconnect/restart"]
  R --> P["Phản hồi theo kết quả đã xác minh"]
  C --> A["Audit tối thiểu — policy, quyết định và ID đối soát"]
  D --> A
```

Giữ LangGraph cho điều phối và giữ `_commit_booking` làm điểm hội tụ. Bổ sung quyền có thể thu hồi và quyết định consent có kiểu tại biên ghi. Ghi operation chờ đối soát theo call trong kho bền vững. Khi trạng thái chưa biết, chỉ đọc kết quả hoặc retry cùng khóa và payload theo contract. Tập trung luật chuyển trạng thái có tác động vào backend. Giữ regex kiểm dấu hiệu phủ định/sửa tuyến và schema kiểm bằng chứng. Chưa có lý do thêm model hoặc đổi framework. Đo phần trễ verifier, retry Judge, chờ DB và buffer trước khi cân nhắc tối ưu.

Kiểm trùng wire, kiểm proposal ngữ nghĩa và kiểm ràng buộc giao dịch giải quyết ba loại lỗi. Giữ cả ba. Có thể giảm vòng hỏi và đọc lại bằng cách dùng chung trạng thái offer và cấu trúc reason code cho frontend/graph, sau đó đo tỷ lệ từ chối sai và độ trễ. Lượt đọc trạng thái sau verifier có chi phí, đồng thời giúp bỏ kết quả đến muộn trước khi thử ghi. Khóa DB vẫn thực thi bất biến dù có hay không có bước phát hiện sớm đó.

## Cổng chấp nhận

1. Chạy các ca âm tính theo từng đường BUTTON, VOICE, OPERATOR và service nội bộ trên đúng build. Assert số booking, receipt, thay đổi version, phân xe và số lần gọi mutation. Mục tiêu **0 vi phạm quan sát được** với consent, ghi trùng, quyền, giá/route sai và sự kiện cũ.
2. Chạy lỗi lệch thứ tự ở cùng và khác epoch, logout/expiry, mất kết nối sau ghi và restart tại các mốc trước/sau commit. Mỗi kết quả phải được đối chiếu với DB. Kiểm audio thật có vọng, tiếng nói từ người khác và giọng vùng miền với ground truth; khi mơ hồ phải từ chối hoặc chuyển sang thao tác xác nhận rõ.
3. Đo độ trễ an toàn và tỷ lệ từ chối sai trên cùng một cohort có nhãn. Giữ số lần thử, số ca được chấm và từng lý do không chấm được. Đưa replay đối kháng lên đúng DeepSeek/release trong QA, dưới ngân sách được phê duyệt. [Định nghĩa metric, ngưỡng và các lần chạy](guardrails-safety-verification.md)

Zero trong một tập hữu hạn là cổng phát hành, không suy ra rủi ro production bằng zero. Trước khi dùng chuyến thật cần đóng GS-01 đến GS-05 theo mức bảo đảm đã chốt, có người phụ trách theo dõi và kế hoạch quay lui. Chuyến mô phỏng hiện ghi DB và phân xe trong catalog thử. Việc xác minh API điều xe thương mại cùng các cam kết vận hành sẽ là một phạm vi nghiệm thu riêng.
