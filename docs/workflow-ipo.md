# Workflow GSM-08: IPO và tự chấm độ tin cậy

Bài tập 1 và 3 của [chương 7](guide/chapter-07.md#78-bài-tập-tổng-hợp). Tài liệu mô tả luồng giá trị cốt lõi: **khách gọi điện và đặt được một chuyến xe đúng ý bằng giọng nói**. Code tham chiếu ở nhánh `feat/guardrails-safety` ngày 28/11/2026.

## Bảng IPO

| Pha | Bước | AI hay Người | Rủi ro ở bước này |
|---|---|---|---|
| **Input** | Khách nói qua micro trên web; VAD cắt lượt, Google STT chuyển thành chữ | AI (STT) | Nghe sai tên địa điểm: Gate 2 có 3/5 ca hỏng vì "Vincom Thảo Điền" thành "viên con thỏ điên" |
| | Guard chặn câu rỗng, câu dài hơn 2000 ký tự, lượt trùng; che SĐT, email, CCCD, số thẻ | Code | Chặn nhầm câu hợp lệ, hoặc che nhầm một mã chuyến thành số điện thoại |
| **Process** | LLM (DeepSeek Flash) hiểu ý định, điểm đón, điểm đến, loại xe, câu đồng ý | AI | Hiểu sai ý hoặc bịa trường. Code chặn bằng cách bắt mọi trường chép phải có nguyên văn trong câu khách. |
| | Tool backend tìm địa chỉ (VietMap), tính tuyến, báo giá, chọn xe gần nhất | Code | Provider timeout hoặc hết hạn mức; tìm ra hai địa điểm trùng tên |
| | Agent đọc lại tuyến và giá, hỏi khách có đặt không | AI soạn câu, **Người quyết** | Khách chưa nghe hết đã nói "ừ" |
| | Khách nói đồng ý; verifier LLM thứ hai kiểm câu đồng ý có thật sự cho phép đặt không | **Người** rồi AI kiểm | Câu mơ hồ như "ừ để xem" bị hiểu là đồng ý |
| **Output** | Backend tạo đúng 1 chuyến, đọc mã chuyến cho khách | Code | Mạng lỗi giữa chừng làm tạo trùng hoặc không biết đã tạo chưa |
| | Khi agent bí hoặc khách yêu cầu: chuyển tổng đài viên kèm ngữ cảnh | **Người** (tổng đài viên) | Không có ai trực; khách phải kể lại từ đầu |
| | Ghi audit log cho mỗi lượt | Code | Log chứa lời khách làm lộ dữ liệu cá nhân |

## Tự chấm 6 thuộc tính (mục 7.2)

| # | Thuộc tính | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | Fault-tolerant | **Đạt, còn 1 lỗ** | Lỗi provider, LLM, bản đồ đều có câu trả lời riêng ([`_short_error`](../src/agents/voice_booking_graph.py)). Test ở [test_reliability_edge_cases.py](../tests/test_reliability_edge_cases.py). Lỗ còn lại: bug ngoài dự kiến (không phải `GsmError`) làm lượt đó im lặng. |
| 2 | Observable | **Đạt** | Trace theo lượt (`GSM_VOICE_TRACE`), ledger request LLM, và audit log mỗi lượt có `outcome` và `error_code`. Sáng hôm sau đọc audit log là trả lời được lượt nào lỗi, mã lỗi gì, bao nhiêu lượt, model và prompt nào. |
| 3 | Scalable | **Chưa đo đầy đủ** | Graph xử lý 10 cuộc gọi song song đúng ([test_reliability_concurrency.py](../tests/test_reliability_concurrency.py)). Chưa chạy 10 cuộc gọi WebSocket thật cùng lúc, vì sẽ tiêu hạn mức Google và LLM. |
| 4 | Workable | **Đạt trên Groq** | [Baseline Gate 3](../eval/results/gate3/README.md): đặt xe 4/4, kịch bản 9/10, chạy qua WebSocket, LangGraph, VietMap và PostgreSQL thật. Chưa chạy lại trên DeepSeek vì tài khoản đang báo 402. |
| 5 | Idempotent | **Đạt** | Lượt trùng bị bỏ qua (10 bản sao song song chỉ xử lý 1). Mọi thao tác ghi dùng idempotency key lưu cùng giao dịch ([idempotency.py](../src/gsm/idempotency.py)). |
| 6 | Auditable | **Đạt** | [Audit log](../src/services/voice_booking/audit.py) ghi hash câu nói, provider, model, prompt version, quyết định, kết quả verifier, mã chuyến và người duyệt. Không ghi lời nói. Test ở [test_voice_audit_log.py](../tests/test_voice_audit_log.py). |

### 3 điểm yếu nhất và kế hoạch

1. **Scalable chưa đo end-to-end.** Chạy 10 cuộc gọi đồng thời bằng runner replay, chế độ transcript, trên DB QA, sau khi DeepSeek có số dư. Ghi p95 độ trễ và số lượt lỗi vào `eval/results/`.
2. ~~**Chưa giới hạn số request LLM.**~~ Đã xử lý 30/11: ledger chặn ở 40 request mỗi cuộc gọi và 2.000 request mỗi ngày; vượt trần thì cho nhập tay và chuyển tổng đài viên ([test_llm_request_limit.py](../tests/test_llm_request_limit.py)).
3. **Bug ngoài dự kiến làm khách không nghe gì.** Host bắt thêm lỗi chung ở lượt nói, đọc câu dự phòng và đề nghị gặp tổng đài viên. Lỗi vẫn được log `FAILED`, không nuốt im lặng.

Hai việc còn lại đã có tiêu đề issue soạn sẵn trong [edge-cases.md](edge-cases.md#chưa-xử-lý).

## Sơ đồ workflow

File nguồn: [workflow-diagram.mmd](workflow-diagram.mmd). Bản nhúng để GitHub hiển thị:

```mermaid
flowchart TD
    C(["PERSON: KHÁCH nói"]) --> S["STT + VAD<br/>Google chirp_2"]
    S -->|"lỗi STT / hết hạn mức<br/>DEGRADED"| C
    S --> G{"Guard đầu vào<br/>rỗng, >2000 ký tự,<br/>lượt trùng, >4096 lượt"}
    G -->|"chặn: xin nói lại"| C
    G --> M["Mask PII<br/>SĐT, email, CCCD, thẻ"]
    M --> L["LLM hiểu câu<br/>DeepSeek Flash"]
    L -->|"LLM lỗi / HTTP ≠ 200<br/>DEGRADED: câu dự phòng"| C
    L --> V{"Kiểm schema<br/>và evidence<br/>có trong câu nói"}
    V -->|"sai: UNCLEAR, hỏi lại"| C
    V --> T["Tool backend<br/>tìm địa chỉ, báo giá,<br/>kiểm quyền, chống trùng"]
    T -->|"map/giá lỗi<br/>DEGRADED: báo rõ"| C
    T -->|"đọc lại tuyến, giá<br/>rồi hỏi đồng ý"| K(["PERSON: KHÁCH nghe trọn<br/>và nói đồng ý"])
    K --> X{"Verifier LLM<br/>AUTHORIZE?"}
    X -->|"DENY / UNCERTAIN:<br/>hỏi lại"| K
    X -->|AUTHORIZE| B["Tạo chuyến<br/>idempotent, 1 lần"]
    V -->|"hỏi lại lần 3<br/>hoặc khách xin"| O(["PERSON: TỔNG ĐÀI VIÊN<br/>nhận ca kèm ngữ cảnh"])
    B --> A[("Audit log<br/>hash input, model,<br/>prompt version, người duyệt")]
    O --> A
    V -.->|mọi lượt| A
    L -.->|lỗi cũng ghi| A
```

**Vì sao các điểm người duyệt nằm ở đó:**
- **Khách đồng ý trước khi tạo chuyến**, vì đặt xe là hành động tốn tiền thật và khó hoàn tác. Khách phải nghe trọn tuyến và giá trước khi câu đồng ý được tính.
- **Verifier đứng sau câu đồng ý chứ không thay nó.** Verifier chỉ có quyền chặn, không có quyền tự đặt, nên một LLM hiểu sai không thể tạo chuyến.
- **Tổng đài viên nhận ca khi agent hỏi lại tới lần thứ 3** hoặc khi khách yêu cầu. Hỏi mãi một câu là dấu hiệu AI không chắc, và khách không nên bị kẹt trong vòng lặp.
- **Tổng đài viên nhận ca kèm ngữ cảnh** (tuyến, báo giá đang có), nên khách không phải kể lại từ đầu.
- **Hỏi giá, tra chuyến và tìm địa chỉ không cần người duyệt**, vì chỉ đọc dữ liệu, không ghi.
