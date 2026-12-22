# GSM-08 · Kiểm toán chi phí ngoại tuyến

Trên **38 cặp B2 có hội thoại sau phục hồi**, phần chi phí AI quy được về phiên là **0,02020 → 0,02127 USD/phút cuộc gọi** (+5,3%). Chi phí AI mỗi cuộc là **0,07126 → 0,06744 USD** (−5,4%). Tổng chi phí AI giảm nhẹ trên tập này, đồng thời tổng thời lượng cuộc gọi giảm khoảng 10%. Số liệu phản ánh cấu hình và tải thử đã lưu, dùng đơn giá ước tính và còn thiếu usage DeepSeek ở Phase 3. Chưa đủ bằng chứng để kết luận tổng chi phí vận hành production tăng hay giảm.

Greeting Cache bị bỏ qua trên đường LiveKit native đã đo. Nếu giả định After đạt tỷ lệ hit 90% quan sát trong B1, phần TTS lời chào có thể giảm khoảng **0,23544 USD/40 phiên**, tức **0,00589 USD/phiên**. Đây là phép tính giả định dựa trên lời chào hiện tại của After.

## 1. Chi phí cấp cuộc gọi

**Tập sau phục hồi, ghép theo kịch bản.** 38 cuộc mỗi bản, 4 cặp partial-price có hội thoại dù bộ chấm chất lượng không chấm được. Hai ca After thiếu kết quả bị loại khỏi cả hai vế của phép so ghép. Chỉ 5 ca After bị chặn bởi hạ tầng được phục hồi, dưới điều kiện một lane và kiểm tra worker, CPU khác lần gốc. Số liệu chi phí mô tả tập đã quan sát.

| Metric | Before | After V1 | Change | Evidence quality |
|---|---:|---:|---:|---|
| AI Processing Cost per Call Minute | $0,02020 | $0,02127 | +$0,00108 (+5,3%) | Usage quy được về phiên / phút từ mốc runtime |
| AI Processing Cost per Conversation | $0,07126 | $0,06744 | −$0,00382 (−5,4%) | Usage quy được về phiên / 38 cuộc mỗi bản |
| AI Processing Cost per Successful Booking | $0,45129 | $0,42709 | −$0,02420 (−5,4%) | Tổng AI của cả tập / 6 booking đúng mỗi bản, mẫu nhỏ |
| Chi phí API sản phẩm/phút gồm VietMap | $0,02443 | $0,02724 | +$0,00282 (+11,5%) | Gồm định giá VietMap theo số HTTP 200 |
| Total Operating Cost per Call Minute | Chưa xác định | Chưa xác định | — | Thiếu số đo tài nguyên phân tách theo phiên và chi phí hạ tầng thực tế |

Các chỉ số AI giữ phạm vi của báo cáo Production Baseline, gồm Google STT, Google TTS, DeepSeek và Jev. VietMap xuất hiện ở dòng API sản phẩm. Mỗi tỷ lệ bằng **tổng tử số chia tổng mẫu số**, tính từ giá trị chưa làm tròn. Một booking thành công phải đạt tiêu chí booking đúng điểm của B2. Chi phí của cả các cuộc thất bại hợp lệ vẫn nằm trong tử số.

| Tập bằng chứng | Cuộc Before / After | Phút Before / After | AI Before / After | Booking đúng Before / After | AI USD/phút | AI USD/cuộc | AI USD/booking đúng |
|---|---:|---:|---:|---:|---:|---:|---:|
| Phase 3 gốc, mọi cuộc giữ được | 40 / 33 | 141,9464 / 103,6848 | 2,853804 / 2,185043 | 6 / 3 | 0,02010 / 0,02107 | 0,07135 / 0,06621 | 0,47563 / 0,72835 |
| Phase 3 gốc, ghép cùng kịch bản | 33 / 33 | 114,4594 / 103,6848 | 2,326139 / 2,185043 | 4 / 3 | 0,02032 / 0,02107 | 0,07049 / 0,06621 | 0,58153 / 0,72835 |
| Sau phục hồi, mọi cuộc giữ được | 40 / 38 | 141,9464 / 120,4625 | 2,853804 / 2,562540 | 6 / 6 | 0,02010 / 0,02127 | 0,07135 / 0,06744 | 0,47563 / 0,42709 |
| Sau phục hồi, ghép cùng kịch bản | 38 / 38 | 134,0725 / 120,4625 | 2,707732 / 2,562540 | 6 / 6 | 0,02020 / 0,02127 | 0,07126 / 0,06744 | 0,45129 / 0,42709 |
| Chỉ 5 cuộc phục hồi After | — / 5 | — / 16,7777 | — / 0,377497 | — / 3 | — / 0,02250 | — / 0,07550 | — / 0,12583 |

**Mốc thời lượng.** Before tính từ lúc xếp lịch phản hồi mở đầu (`voice.response.scheduled`) tới đóng WebSocket voice cuối cùng (`voice.session.closed`). After tính từ lúc native graph chuẩn bị phát lời chào (`native_greeting`) tới đóng hội thoại (`native_dialogue_closed`). Đây là hai mốc phía máy chủ tương ứng về chức năng. Chúng bao gồm tổng hợp và phát lời chào, lời nói hai phía, thời gian xử lý và khoảng nghỉ khi hội thoại còn mở. Chúng loại thời gian cấp VM, chuẩn bị lane, đăng nhập và thời gian harness chờ sau khi voice đã đóng. Ca mất kết nối đủ mốc vẫn thuộc tập chi phí. Delay từ mốc lên lịch tới âm thanh thực nghe và lý do đóng khác nhau giữa hai đường chạy.

`wall_ms` của harness bắt đầu sau khi đã có lời chào nghe được và đôi khi kéo dài sau lúc kênh thoại đóng. Nếu dùng mốc này để kiểm độ nhạy, 38 cặp cho **0,01891 → 0,02180 USD/phút**. Thời gian suy nghĩ của simulator đi vào nhịp cuộc gọi mô phỏng. Phí riêng của simulator được ghi vào chi phí đánh giá. Số QA lịch sử **0,01998 / 0,02051 USD/phút** trong báo cáo Production Baseline thuộc hai lần chạy riêng, với tải và cách định giá khác. [Báo cáo B2 cuối](../b2/B2-FINAL-REPORT.vi.md) · [Production Baseline, mục 3.5](../../reports/production-baseline/GSM08-PRODUCTION-BASELINE.vi.html) · [CSV theo phiên](per-session-cost.csv)

## 2. Sổ usage và chi phí theo provider

| Provider | Phase 3 Before (40) | Phase 3 After (33) | Phục hồi After (5) | After gộp (38) |
|---|---:|---:|---:|---:|
| Google STT | $0,23013 · 317 RPC, 863 giây tính phí | $0 · 0 RPC | $0 · 0 RPC | $0 · 0 RPC |
| Google TTS | $2,04285 · 367 RPC, 68.095 ký tự | $1,72281 · 291 RPC, 57.427 ký tự | $0,29349 · 50 RPC, 9.783 ký tự | $2,01630 · 341 RPC, 67.210 ký tự |
| DeepSeek, AI sản phẩm | $0,58082 · 370/377 RPC có usage | $0,46203 · 321/330 RPC có usage | $0,08385 · 58/58 RPC có usage | $0,54588 · 379/388 RPC có usage |
| Jev | $0 · 0 RPC | $0,000200 · 5 RPC | $0,000158 · 4 RPC | $0,000358 · 9 RPC |
| VietMap | $0,60769 · 316 HTTP 200 | $0,61923 · 322 HTTP 200 | $0,10000 · 52 HTTP 200 | $0,71923 · 374 HTTP 200 |
| **Tổng API sản phẩm** | **$3,46150** | **$2,80427** | **$0,47750** | **$3,28177** |
| VietNote local | — | 262 sự kiện decode có final | 45 sự kiện decode có final | 307 sự kiện decode có final, compute chưa tách được |

- **Google STT.** Tính `metadata.total_billed_duration × $0,016/60`. Tổng audio gửi là 703,712 giây. Metadata của cả 317 RPC bằng số giây làm tròn lên ở reservation nội bộ trong mẫu này. Metadata là căn cứ tính giá, còn reservation dùng để áp hạn mức. Không có SKU billing export để xác minh khoản thực trả.
- **Google TTS.** Ghép mỗi `attempt_id` giữa reservation và settlement thành một lần tổng hợp. Lấy `requested_units` của lần thành công × **$30/triệu ký tự** cho Aoede. Cả unary và streaming dùng cùng đơn giá giả định. Các lần phát cache không sinh RPC. Bằng chứng có 708/708 lượt tổng hợp Google TTS thuộc tập Before 40 và After 38, mỗi lượt có usage.
- **DeepSeek và Jev.** Tính token vào và ra từ settlement của meter-B. DeepSeek dùng **$0,30/$1,20 mỗi triệu token vào/ra**. Jev dùng **$0,042/triệu token vào**, token ra có hệ số 0 trong meter. Giá Jev và cách tính token cache-hit hoặc pricing tier của DeepSeek chưa được đối chiếu hợp đồng. Token DeepSeek Before P3 là **1.680.752 vào / 63.829 ra**. After P3 là **1.325.394 / 53.679**. Năm ca phục hồi thêm **241.382 / 9.529**. Jev After gộp có **8.518 / 405**. Không lấy reservation làm usage, không nội suy token thất lạc. Hai lần DeepSeek lỗi transport được ghép với reserve trong 33 cuộc After, tổng reserve $0,0183, chưa có settlement để biết phí. Các lượt retry có usage vẫn được tính. Sau khi ghép sổ, 7 RPC Before và 9 RPC After Phase 3 chưa có USD xác nhận theo phiên, kể cả các lỗi kể trên.
- **VietMap.** Mỗi request HTTP 200 có `call_id` tính một đơn vị × **50 VND/26.000 VND mỗi USD**, tương đương $0,001923/request. Mức $0,002 trong kiểm toán song song là làm tròn, cao hơn 4%. Gói hợp đồng và quy tắc tính phí theo endpoint chưa có hóa đơn. Đối chiếu sổ cấp VM đạt 705 HTTP trace so với 709 ledger request Phase 3, 52/52 ở phục hồi. Requests đồng thời cùng timestamp có thể mơ hồ khi nối lại ledger theo UUID, nên lấy trace sản phẩm có call ID để phân bổ. Không thấy cache Redis bản đồ bật trong cấu hình đã đo.
- **Trùng lặp và độ nhạy.** Dùng một bản lưu mỗi shard, không cộng `current` với `final` cùng một VM. Không phát hiện dòng attempt trùng trong các sổ đã đọc. Khi thay đổi từng nhóm đơn giá AI độc lập ±50%, dùng cùng hệ số cho hai bản, chênh lệch AI/phút sau phục hồi nằm trong **−9,1% đến +11,4%** trên subtotal quan sát. Đây là dải kịch bản giá. Nó chưa bao gồm phần usage không xác định.

## 3. Compute, phần đánh giá và chỉ số B1 cũ

Evidence B2 chỉ có cấu hình VM/lane, snapshot CPU tích lũy và RSS chung. VietNote chạy trong worker cùng pipeline native. Chưa có CPU/RAM theo tiến trình trong toàn bộ windows, số phiên đồng thời thực tế để phân bổ công suất, SKU thanh toán, băng thông hoặc phần chi riêng cho PostgreSQL, Redis, SFU và worker. Vì vậy chưa thể tách USD cho suy luận local hoặc công bố Total Operating Cost per Call Minute. Tính thử giá công suất **$0,286–0,34/giờ** với **1–4 cuộc đồng thời** cho phần VM **$0,00119–0,00567/phút cuộc gọi**. Cộng vào subtotal API 38 cặp cho **$0,02562–0,03009 Before** và **$0,02843–0,03291 After**. Đây là giả định phân bổ khi có tải, chưa bao gồm các khoản ngoài VM và không phải cận thống kê hay hóa đơn. Số VM production cũng chưa được dự báo từ hai cấu hình QA này.

**Chi phí đánh giá.** Giữ riêng ước tính chiến dịch khoảng **$9,5** từ báo cáo B2 và phép cộng độc lập của Claude khoảng **$9,52** dưới đơn giá của họ. VM phục hồi tồn tại **40 phút 56 giây**, tương ứng **$0,195–0,232** theo dải giá trên. Năm cuộc phục hồi có **$0,47750** API sản phẩm và **$0,02238** DeepSeek simulator (40 RPC), cho phần đã nhận diện **$0,695–0,732** gồm VM. Không thấy Google STT trong lượt này để đối chứng khoản ~$0,03 từng dự toán. Phase 3 còn khoảng **$0,41** provider spend ngoài 33 cuộc After giữ được, chủ yếu từ 7 attempt có session nhưng mất result, cộng TTS lời chào trên một số attempt lỗi. 16 attempt hạ tầng không có DeepSeek/VietMap quy được về call. Khoản còn lại của ledger hỗn hợp chứa simulator và usage chưa quy được. Giá VM tính cả bootstrap, cài đặt, orchestration và thời gian chờ. Chưa tách chính xác phần chi của từng hoạt động và chưa có giờ xóa H từ log độc lập để xác nhận toàn bộ thời gian billable. [Kiểm toán song song](claude-cost-audit-report.md) · [Đối chiếu độc lập](claude-crossreview.md)

**Vì sao B1 cao.** 40 lượt B1 mỗi bản chỉ có **107,44 giây customer audio** làm mẫu số (1,7907 phút), nhưng tử số **$0,96051 → $1,14819** gồm TTS lời chào, lời đáp, các API và compute mô hình hóa. Chia tử số đó cho tất cả phút hội thoại là một phép đo khác. `Estimated Cost per Customer Audio Minute` **$0,5364 → $0,6412** vẫn là phép chuẩn hóa hợp lệ cho B1 một lượt. Nó tăng khi mẫu số chỉ gồm lời khách ngắn, bỏ thời gian lời agent, xử lý và khoảng nghỉ. Cửa sổ ghi âm B1 còn có phản hồi bị cắt, nên cũng không dùng làm số Cost per Call Minute. [Bằng chứng B1 đã chạy lại phép tính ngoại tuyến](b1-check/cost_b1.csv)

## 4. Greeting Cache

| Đường chạy | Luồng gọi thực tế | Bằng chứng |
|---|---|---|
| Before `8a5658a`, WebSocket | Host đặt `response.opening`, chọn `opening_tts=tts.synthesize_static` ngay cả khi streaming bật. Cache in-process theo text, voice, ngôn ngữ, encoding và sample rate. TTL 24 giờ, tối đa 2 mục, audio tối đa 512 KiB, hai lời chào được allowlist. | `src/services/voice_booking/host.py:503,1049–1054,1580,1590`, `src/services/voice_booking/tts.py:25–60`. B1 có đúng 4 cold stack, 4 lần gọi × 42 ký tự và 36 cache hit. |
| After `f74ee466`, LiveKit native | Worker tạo `GoogleCloudTtsAdapter` với allowlist mặc định rỗng. `AgentSession.say` nhận lời chào 218 ký tự. `AoedeTTS` streaming gọi `stream_pcm`, đường unary gọi `synthesize`. Cả hai đường đều bỏ qua `synthesize_static`. Native graph QA yêu cầu streaming. | `src/services/livekit_worker/native_baseline.py:18,170–174,213–220`, `native_graph.py:242–245`, `aoede_tts.py:50–83`, `config.py:67`. B1 có 40/40 lượt gọi × 218 ký tự. B2 có 38/38 lượt lưu đủ hội thoại After × 218 ký tự. |

Đây là thiếu tính năng cache khi tích hợp đường LiveKit native đã đo. Đường WebSocket trên cùng SHA After vẫn nối cache. Lịch bootstrap của benchmark tạo bốn lần cold start Before ở B1 và nhiều lane lạnh hơn trong B2. B2 Before có 10 lần tổng hợp lời chào trên 40 cuộc. Lời chào After dài gấp khoảng 5,2 lần theo số ký tự, nên chênh lệch phí B1 **$0,00504 → $0,26160** còn phản ánh nội dung lời chào dài hơn. TTL, lỗi key và việc tự hủy cache theo phiên không giải thích được After, vì đường native không đọc cache. Chưa có bằng chứng đây là lỗi trên đường WebSocket production đang phục vụ khách.

**Tiết kiệm giả định.** B1 dùng 36 hit × 218 ký tự × $30/triệu = **$0,23544/40 cuộc**. Ở cùng đơn giá, phí lời chào còn **$0,02616/40 cuộc**. Với hit 75% thay cho 90%, tiết kiệm còn **$0,19620/40 cuộc**. B2 After gộp có 8.284 ký tự lời chào, nên nếu đạt 90% hit ở cùng cấu hình, tiết kiệm kỳ vọng khoảng **$0,22367/38 cuộc**. Các phép tính giữ nguyên text và mọi khoản khác. Chưa đo chi phí giữ cache, thời gian tổng hợp tránh được hay thời lượng phát trên đường native sau sửa. [Đối chiếu source và receipts](claude-crossreview.md)

## 5. Đề xuất cập nhật báo cáo Optimization sau duyệt

1. Dùng ba KPI AI cấp cuộc gọi của tập ghép 38 cặp, ghi rõ **subtotal ước tính từ usage quy được về phiên**, công thức và số booking đúng. Đưa Phase 3 gốc và kết quả mọi cuộc vào phụ lục.
2. Giữ chỉ số **Estimated Cost per Customer Audio Minute** trong phần B1 Diagnostic Metrics và ghi rõ phạm vi một phát ngôn. Đưa VietMap, dải giả định compute và chi phí chiến dịch vào bảng riêng. Đánh dấu Total Operating Cost per Call Minute là chưa đủ bằng chứng.
3. Đưa Greeting Cache vào Findings với số hit và độ dài lời chào của từng bản. Ghi tiết kiệm tính thử ở phần giả định. Giữ các kết luận về latency độc lập với kết luận về chi phí.

**Kiểm chứng.** Codex và Claude đọc log và tính độc lập. Hai bên thống nhất phạm vi phiên giữ được, số yêu cầu After P3, usage P4, quy tắc phân bổ và nguyên nhân cache. Với DeepSeek Before P3, ghép gần nhất theo timestamp cửa sổ rộng của Claude cho $0,59224, còn ghép thận trọng theo sự kiện từng call của Codex cho $0,58082 và 7 lượt chưa đủ usage. Bản này dùng số thứ hai để tránh gán nhầm token ở các lane chạy song song. Gói P4 có SHA-256 bắt đầu `5573a24e` và 19 hồ sơ được so khớp byte với bản giải nén. Phép tính B1 chạy lại cho CSV trùng SHA-256 với bản lưu. [Phép tính tái lập](reconstruct_b2.py) · [JSON tổng hợp và coverage](b2-cost-summary.json) · [Ghi chú đối chiếu](claude-crossreview.md)

```powershell
python archive:cost-audit/reconstruct_b2.py --fullbench archive:phase4a-smoke/fullbench --out archive:cost-audit
```
