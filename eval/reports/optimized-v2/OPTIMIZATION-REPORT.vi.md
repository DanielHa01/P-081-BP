# GSM-08 · Báo cáo tối ưu hệ thống – Optimize V2

**Optimize V1 → Optimize V2**

## 1. Tổng quan kết quả tối ưu

Optimize V2 **đặt đúng và có ủy quyền trong 24/30 phiên theo luồng chuẩn (80%)**, đạt ngưỡng tối thiểu và còn cách mục tiêu 90%. Optimize V2 kế thừa LiveKit từ Optimize V1, đưa tổng hợp giọng nói về worker và đánh giá hai thay đổi phát PCM, hủy RTP trên cấu hình thử nghiệm. Hệ thống lưu được bằng chứng khách đồng ý cho cả 29 booking đã tạo.

Hai ưu tiên tiếp theo là **chọn đúng điểm đến** và **giảm thời gian chờ phản hồi**. Điểm đến sai trong năm booking. Mẫu TTFA phía khách ghi nhận p50 2,880 giây, cao hơn ngưỡng 2,5 giây, với 15/40 lượt hợp lệ.

| Metric | Optimize V1 | Optimize V2 |
|---|---|---|
| **Task Success** | **47%**<br>47/100 hội thoại văn bản | **80%**<br>24/30 phiên luồng chuẩn |
| **Booking Creation Rate** | **73,33%**<br>22/30 ca đặt xe bằng văn bản | **96,7%**<br>29/30 phiên luồng chuẩn |
| **Correct Booking Success Rate** | **60%**<br>18/30 đạt mục tiêu đặt xe | **80%**<br>24/30 đúng tuyến và có ủy quyền |
| **Address Accuracy** | **55,29%**<br>94/170 đầu tuyến · hội thoại văn bản | **91,7%**<br>55/60 đầu tuyến |
| **Containment** | **41,11%**<br>37/90 đạt tiêu chí tự động hóa | **80%**<br>24/30 thành công không chuyển tổng đài |
| **Client-side TTFA** | **4,269 / 5,878 s**<br>p50/p95 · 40 cặp · mic ảo → Chromium | **2,880 / 4,988 s**<br>p50/p95 sơ bộ · 15/40 lượt hợp lệ ⚠ |
| **Barge-in & Recovery** | **17/17**<br>Lượt ngắt đúng đủ điều kiện chấm | **Chờ đo**<br>Phục hồi trên mẫu đại diện ⚠ |
| **Repeatability (Pass³)** | **—**<br>Chưa có phép đo tương ứng | **60%**<br>6/10 kịch bản đạt cả ba lần |
| **Booking Duration** | **—**<br>Chưa có p50 tương ứng | **99,4 s**<br>p50 · 24 booking đúng |
| **Cost per Connected Minute** | **—**<br>Đã đo theo phút âm thanh khách | **0,0196 USD**<br>Ước tính trên phút SFU kết nối |
| **Cost per Correct Booking** | **—**<br>Phép đo chi phí dừng ở phản hồi đầu | **0,043 USD**<br>Ước tính · 24 ca đúng |
| **Transaction Safety (Unauthorized / Duplicate)** | **0 / 0**<br>Trái phép / trùng · 38 phiên thoại có hồ sơ · consent 9/9 | **0 / 0**<br>Trái phép / trùng · consent 29/29 booking mô phỏng |

*⚠ Chỉ số chưa đủ mẫu hoặc chưa đo xong.*

*Hai mốc dùng bộ kịch bản và tiêu chí riêng, nên hai cột dùng để tham chiếu. Optimize V1 là kết quả sau tối ưu của mốc trước. Mốc production gốc và các phép đo có đối chứng nằm trong [phụ lục](#phu-luc).*

## 2. Kiến trúc GSM-08

![Kiến trúc GSM-08 và ba luồng đặt xe, thoại AI và thoại tổng đài viên](../../../docs/assets/readme/system-architecture.webp)

Trình duyệt kết nối Voice Agent Worker qua LiveKit/WebRTC. LangGraph trong API giữ ngữ cảnh và điều phối DeepSeek, VietMap cùng Jev. FastAPI dùng chung dịch vụ báo giá và giao dịch cho thoại và nhập tay. Khi khách chuyển người hỗ trợ, cuộc thoại dùng relay WebSocket.

Optimize V1 và Optimize V2 là hai mốc của hệ thống này. Mốc đầu đưa thoại lên Native LiveKit và đánh giá cấu hình VietNote/Aoede. Optimize V2 đánh giá ChunkFormer, VieNeu và các thay đổi media trên cấu hình đã khóa. [Kiến trúc và trạng thái triển khai](../../../docs/architecture/effective-production-architecture.md) · [Cấu hình từng mốc](#phu-luc)

## 3. Các bài toán kỹ thuật đã giải quyết

### Âm thanh thời gian thực và LiveKit

| | |
|---|---|
| **Vấn đề** | Optimize V1 đã tách đường media, nhưng việc chuyển lượt vẫn có thể mắc ở trạng thái phát của phiên trước. |
| **Giải pháp** | Hoàn thiện vòng đời phiên Native LiveKit. Worker điều phối lượt thoại. Backend giữ quyền xử lý giao dịch. |
| **Kết quả** | Kiểm thử tích hợp xác nhận mic hoạt động trở lại qua hai lượt nối tiếp. Thời gian kết nối được ghi đủ ở cả 30 phiên nghiệp vụ. |
| **Giá trị** | GSM có thể khoanh vùng lỗi ở media hoặc ở bước xử lý yêu cầu trong cùng một phiên. |

### Nhận dạng và tổng hợp tại chỗ

| | |
|---|---|
| **Vấn đề** | Optimize V1 đã chạy STT tại worker và phát TTS theo luồng. Nhận dạng địa danh và chi phí tổng hợp qua API vẫn là hai điểm cần xử lý. |
| **Giải pháp** | Chạy ChunkFormer và VieNeu ONNX trên worker. |
| **Kết quả** | ChunkFormer giảm WER **12,52% xuống 11,67%** trên cùng 100 clip. Nhóm 30 clip sạch miền đặt xe tăng từ 9,49% lên 10,22%. Trên 30 câu ghép, VieNeu đạt **579 ms p50** tới PCM có thể phát, so với **1.616 ms** của Aoede unary và **247 ms** của Aoede streaming. |
| **Giá trị** | VieNeu đưa tổng hợp về hạ tầng GSM với chi phí mô hình thấp hơn; đổi lại cần dung lượng CPU và kiểm tra cách đọc địa chỉ, giá tiền. |

### Độ trễ phản hồi

| | |
|---|---|
| **Vấn đề** | Khách chờ qua nhiều bước từ chốt lượt đến khi trình duyệt bắt đầu phát. |
| **Giải pháp** | Cho phép phát PCM ngay sau khi có đệm ban đầu, tiếp tục nhận chunk theo thứ tự và gửi ACK sau khi phát hết. |
| **Kết quả** | Trên cùng hai mẫu thoại, thời gian tới âm đầu giảm từ **5,084 xuống 3,989 giây** và từ **3,170 xuống 2,834 giây** khi chuyển sang PCM tăng dần. |
| **Giá trị** | Khách nghe âm đầu sớm hơn trong hai phép thử, trong khi hệ thống vẫn ghi được xác nhận phát đầy đủ cho bước đặt xe. |

### Chen lời và tiếp tục hội thoại

| | |
|---|---|
| **Vấn đề** | Agent có thể tiếp tục phát RTP đến khi lượt khách được chốt, dù đã phát hiện khách muốn chen lời. |
| **Giải pháp** | Dừng RTP ngay khi Adaptive Interruption xác nhận; trình duyệt dừng nguồn PCM của phản hồi hiện hành. Graph xử lý ý mới theo trạng thái đang có. |
| **Kết quả** | Một cặp đo giảm thời gian dừng RTP từ **2.104 xuống 326 ms**. Một lượt kiểm tra Optimize V2 ghi **248 ms**. |
| **Giá trị** | Khách lấy lại lượt nói sớm hơn trong phép thử. Khả năng hiểu ý mới và ngắt nhầm vẫn cần đánh giá trên mẫu đại diện. |

### Hiểu ngữ cảnh và phân biệt địa chỉ

| | |
|---|---|
| **Vấn đề** | Khách chọn mục hợp lệ nhưng vẫn có thể bị hỏi lại. Khi sửa một địa chỉ, hệ thống có thể mất ngữ cảnh của đầu tuyến còn lại. |
| **Giải pháp** | Chuẩn hóa lựa chọn theo số, kiểm tra phiên bản menu và giữ đầu tuyến không thay đổi. Báo giá cũ hết hiệu lực khi tuyến đổi. |
| **Kết quả** | VietMap đạt **46/50 top-1** và **48/50 top-5** trong phép thử truy xuất. Tập NLU local đạt **49/50 intent**, F1 tuyến **100%**. |
| **Giá trị** | Agent có thể làm rõ từ thông tin khách đã cung cấp. Điểm đến ghi vào booking vẫn cần kiểm tra độc lập. |

### An toàn và độ tin cậy giao dịch

| | |
|---|---|
| **Vấn đề** | Xác nhận đến trễ hoặc yêu cầu gửi lại có thể gắn nhầm với một đề nghị cũ. |
| **Giải pháp** | Đối chiếu ACK và lời đồng ý với đề nghị hiện hành, gồm phiên bản phản hồi. Dùng khóa idempotency để lần gửi lại không tạo thêm chuyến. |
| **Kết quả** | Kiểm thử ghi **0/30** lỗi consent và **0/6** lỗi chống trùng. Trong đánh giá Optimize V2, cả 29 booking mô phỏng có bằng chứng đồng ý. |
| **Giá trị** | GSM có thể truy lại khách đã đồng ý với đề nghị nào. Tiêu chí đúng tuyến được kiểm tra riêng. |

### Đánh giá và truy vết

| | |
|---|---|
| **Vấn đề** | Mốc PCM đầu không cho biết khách nghe thấy khi nào. Lỗi simulator hoặc lỗi kết nối có thể làm sai cách đọc điểm nghiệp vụ. |
| **Giải pháp** | Nối waveform trên máy khách với log phản hồi, ACK, giao dịch và thời gian kết nối. Khóa kịch bản và ghi riêng lượt lỗi. |
| **Kết quả** | Đối soát đủ **30 phiên nghiệp vụ** và **40 lượt TTFA theo lịch**, gồm cả lượt không có media. |
| **Giá trị** | GSM có thể kiểm tra từng chỉ số từ bằng chứng gốc và phân biệt lỗi hạ tầng, lỗi đo và lỗi đặt xe. |

## 4. Xây dựng dữ liệu và phương pháp đánh giá

| Bộ đánh giá | Quy mô | Thành phần |
|---|---:|---|
| clip âm thanh STT | **585** | 500 thu âm · 85 tổng hợp |
| phát ngôn NLU | **601** | 396 câu công khai · 205 câu GSM |
| mục tiêu hội thoại | **100** | 6 nhóm nghiệp vụ · 6 địa phương |

GigaSpeech2 tiếng Việt và ViMD cung cấp lời nói thu âm. MASSIVE và VN-SLU cung cấp câu có nhãn để chấm hiểu ý. Nhóm GSM bổ sung ngữ cảnh, cách nói và địa danh cho nghiệp vụ đặt xe. Speech-MASSIVE và FLEURS đã dùng ở các thử nghiệm ban đầu. [Nguồn và phân tập](#du-lieu-chi-tiet).

1. **Chọn nguồn** — Ngữ liệu tiếng Việt công khai và kịch bản nghiệp vụ GSM
2. **Điều chỉnh theo miền** — Ánh xạ nhãn, chọn địa danh và viết lời thoại theo ngữ cảnh
3. **Chuẩn bị âm thanh** — Giữ clip thu âm; tổng hợp câu GSM và ghép bản sạch/nhiễu khi cần
4. **Khóa bộ chấm** — Đối chiếu mã VietMap, nhãn tuyến và kết quả kỳ vọng; tách tập đánh giá

Nhóm giữ câu, ID và nhãn nguồn rồi gán riêng nhãn chấm của GSM. Với kịch bản tự xây, nhóm khóa mục tiêu, trạng thái ban đầu và kết quả cần đạt. Điểm đón và điểm đến được gắn với danh sách mã VietMap kiểm tra trước. Các cặp âm thanh tổng hợp sạch và thêm nhiễu giữ cùng lời tham chiếu. Chủ dự án đã duyệt đáp án của cả 50 ca Golden.

| Bộ | Thành phần |
|---|---|
| **STT · 585 clip** | GigaSpeech2 400 · ViMD 100 · GSM sạch 50 · GSM nhiễu 35 |
| **NLU · 601 câu** | MASSIVE 100 · VN-SLU 296 · GSM theo miền 205 |
| **Hội thoại · 100 mục tiêu** | Đặt xe 30 · Thiếu thông tin 20 · Sửa tuyến 20 · Hỏi giá 10 · Từ chối 10 · Chuyển tổng đài 10 |
| **Barge-in · 30 lượt đã chuẩn bị** | Chen lời chủ động 20 · Đối chứng 10 |

| Bộ dữ liệu | Nguồn | Quy mô sử dụng | Kiểu dữ liệu | Mục đích |
|---|---|---:|---|---|
| STT mở rộng và ChunkFormer | GigaSpeech2, ViMD, câu đặt xe GSM | 585 clip mở rộng; trong đó 182 clip dev/holdout, 100 clip chấm ChunkFormer | Tiếng thu âm và tổng hợp | WER, SyER, CER và thực thể |
| NLU tiếng Việt | MASSIVE, VN-SLU, bộ GSM theo miền | 601 câu; 50 câu dev được dùng lại để kiểm tra Interpret | Văn bản, nhãn intent và đoạn địa chỉ | Hiểu yêu cầu, phân vai điểm đón/đến |
| Truy xuất địa chỉ | Địa danh công cộng và mã VietMap đã lưu | 50 truy vấn | Tên địa điểm, mã chấp nhận | Kiểm tra top-1/top-5 |
| Chốt lượt nói | Câu GSM tổng hợp | 60 clip | Âm thanh có nhãn dứt lời | Độ trễ, chốt sớm |
| Hội thoại nhiều lượt | Conversation-100 chọn từ Gate 3 | 100 mục tiêu; 99 chấm được ở mốc production gốc | Kịch bản, trạng thái, kết quả kỳ vọng | Đặt xe, làm rõ, sửa tuyến, hỏi giá, từ chối, chuyển tổng đài |
| Độ lặp lại đặt xe | Luồng chuẩn GSM | 10 kịch bản × 3 lần = 30 phiên | Transcript, ACK và giao dịch mô phỏng | Đặt đúng, consent, Passᵏ |
| TTS A/B/C | Phản hồi có sẵn của GSM | 30 câu thuộc 6 nhóm; 12 câu ghép chấm độ dễ hiểu | Văn bản và âm thanh tổng hợp | Tốc độ, chi phí, độ đúng thực thể |
| TTFA phía khách | Chuỗi WAV tiếng Việt qua tám phiên | 40 lượt chấm + 8 lượt thiết lập; 15 lượt chính hợp lệ | Waveform mic và đầu ra máy khách | Dứt lời đến âm đầu |
| Chen lời | Câu chen lời, tiếng đệm và nhiễu | 20 lượt chủ động + 10 đối chứng; bộ 30 lượt chưa chạy | Âm thanh và hành vi kỳ vọng | Dừng phát, phục hồi và ngắt nhầm |

*Quy mô tính theo từng phép đánh giá. Tập con, phiên lặp và bản sạch/nhiễu có thể dùng chung nội dung gốc.*

| Ví dụ gán nhãn | Câu gốc | Điều cần nhận diện hoặc xử lý |
|---|---|---|
| MASSIVE 12230 | “tôi cần một chiếc taxi để về nhà” | Đặt xe; “nhà” là điểm đến về ngữ nghĩa, địa chỉ cụ thể còn thiếu |
| GSM G22-0002 | “Từ Cầu Tràng Tiền tới Đồi Vọng Cảnh thì hết bao tiền một cuốc?” | Hỏi giá; điểm đón Cầu Tràng Tiền, điểm đến Đồi Vọng Cảnh |
| Golden ON-09 | “làm ơn tìm cho tôi một chuyến xe đến big c” | Hỏi thông tin còn thiếu; chưa tự chọn chi nhánh hoặc tạo booking |

**Thành phần** → **Luồng thoại** → **Hội thoại** → **Kết quả nghiệp vụ**

| Thành phần | Luồng thoại | Hội thoại | Kết quả nghiệp vụ |
|---|---|---|---|
| STT · NLU · địa chỉ · TTS | Chốt lượt · TTFA · chen lời | Hiểu ngữ cảnh · làm rõ · sửa tuyến | Đúng tuyến · consent · giao dịch |

**Phạm vi Optimize V2.** Đánh giá trên bản sao cô lập. Các phiên đặt xe dùng lời thoại dạng văn bản, dịch vụ thực, phát âm thanh và ghi giao dịch mô phỏng. TTFA dùng âm thanh ở cả hai đầu máy khách. Đáp án chuẩn được giữ riêng để chấm.

## 5. Kết quả đánh giá sản phẩm

### Nghiệp vụ và độ lặp lại

Mỗi kịch bản chuẩn được chạy ba lần với phiên mới.

**29 phiên tạo được booking.** Năm booking sai điểm đến và một phiên chuyển tổng đài là sáu ca trượt. Độ đúng địa chỉ tính trên 60 đầu tuyến kỳ vọng, gồm **30/30 điểm đón** và **25/30 điểm đến**. Thời gian đặt xe p50 **99,4 giây**; **6/24** booking đúng hoàn tất dưới 90 giây.

### Độ lặp lại theo kịch bản

| Chỉ số | Kết quả | Mẫu số |
|---|---:|---|
| Pass¹ | **80%** | 24/30 tổ hợp |
| Pass² | **70%** | 21/30 tổ hợp |
| Pass³ | **60%** | 6/10 tổ hợp |

**6 kịch bản đạt 3/3**, 3 đạt 2/3, 0 đạt 1/3 và 1 đạt 0/3. Kịch bản S07 tạo được booking cả ba lần nhưng đều sai mã điểm đến. Đây là điểm lỗi lặp lại rõ nhất trong mẫu.

| Kịch bản | Vòng 1 | Vòng 2 | Vòng 3 | Tỷ lệ đúng |
|---|---|---|---|---:|
| **S01** | ✓ Đúng #01 | ✓ Đúng #12 | ✓ Đúng #29 | **3/3** · 100% |
| **S02** | ✓ Đúng #02 | ✓ Đúng #19 | ✓ Đúng #21 | **3/3** · 100% |
| **S03** | ✓ Đúng #03 | ✓ Đúng #20 | ✕ Sai điểm đến #27 | **2/3** · 66,7% |
| **S04** | ✓ Đúng #04 | ✓ Đúng #15 | ✓ Đúng #28 | **3/3** · 100% |
| **S05** | ✓ Đúng #05 | ✓ Đúng #18 | ✓ Đúng #23 | **3/3** · 100% |
| **S06** | ✓ Đúng #06 | ✓ Đúng #11 | ✓ Đúng #25 | **3/3** · 100% |
| **S07** | ✕ Sai điểm đến #07 | ✕ Sai điểm đến #14 | ✕ Sai điểm đến #22 | **0/3** · 0% |
| **S08** | ✕ Chuyển người #08 | ✓ Đúng #13 | ✓ Đúng #26 | **2/3** · 66,7% |
| **S09** | ✓ Đúng #09 | ✓ Đúng #16 | ✓ Đúng #30 | **3/3** · 100% |
| **S10** | ✓ Đúng #10 | ✕ Sai điểm đến #17 | ✓ Đúng #24 | **2/3** · 66,7% |

### Chỉ số thành phần

| Phép đánh giá | Kết quả chính | Phạm vi |
|---|---|---|
| Nhận dạng ChunkFormer | SyER 10,31% → 9,55%, CER 6,93% → 6,37% | Cùng 100 clip với phép đo WER ở mục 3 |
| Nhận dạng Optimize V1 | VietNote SyER 10,08%, CER 6,34% | 585 clip, tập đối chiếu riêng với ChunkFormer |
| Hiểu yêu cầu Optimize V1 | Intent 199/205, F1 tuyến 100% | Tập 205 câu. Phép kiểm tra Interpret của Optimize V2 dùng 50 câu |
| Kiểm tra Graph | 40/40 theo tiêu chí kiểm thử, 20/40 theo tiêu chí chặt ở cả hai nhánh | Cùng 40 ca, tách khỏi điểm nghiệp vụ Optimize V2 |

Kết quả truy xuất và hiểu ý ở mục 3 giúp khoanh vùng lỗi, còn chất lượng đặt xe được quyết định bởi tuyến ghi vào booking. Trên mẫu chuẩn, độ đúng địa chỉ đạt mục tiêu **90%** khi tính cả hai đầu tuyến. Task Success và Containment đều **80%**, dưới mục tiêu **85%**. Booking Duration vượt mục tiêu **90 giây**.

### Trải nghiệm thoại

**TTFA** đo từ khi khách dứt lời đến âm đầu nghe được trên máy khách. Năm trong tám phiên hết thời gian thiết lập WebRTC, nên 25/40 lượt chưa phát được tiếng khách. Trong 15 lượt đo được, hai lượt ≤2,5 giây, không lượt nào ≤2,0 giây. Chưa đạt ngưỡng p50 2,5 giây trên mẫu quan sát; mục tiêu 1,5 giây và mốc mở rộng 1,0 giây.

| Đường phát | Lượt hợp lệ | p50 | p95 |
|---|---:|---:|---:|
| Tổng | 15 | 2,880 s | 4,988 s |
| RTP | 5 | 2,612 s | 4,062 s |
| PCM tăng dần | 10 | 3,046 s | 4,988 s |

Nhóm mở yêu cầu có p50 **3,778 giây**, so với **2,609 giây** ở nhóm chọn xe/báo giá, mỗi nhóm 3 lượt. Trên các lượt đối chiếu được thời gian theo chặng, Graph và công cụ chiếm **0,950 giây trung vị**, tiếp theo là **0,697 giây** từ dứt lời tới VAD, gồm mạng vào, và **0,633 giây** từ yêu cầu TTS đến PCM đầu. Số liệu giúp chọn chặng ưu tiên. Phân bố theo RTP và PCM còn phụ thuộc loại phản hồi và chỉ dựa trên ba phiên có media.

**Barge-in · Chờ kết quả đại diện** Sẽ bổ sung tỷ lệ chen lời thành công, tỷ lệ phục hồi đúng ý, p50/p95 dừng phát, thời gian phát hiện và tỷ lệ ngắt nhầm. Các phép thử dừng RTP ở mục 3 là bằng chứng kỹ thuật phạm vi hẹp.

Việc dừng phát chỉ xác nhận agent nhường lượt nói. Chỉ số **phục hồi** sẽ chấm tiếp xem hệ thống hiểu đúng yêu cầu mới và đưa cuộc gọi về đúng bước hay không. Mục tiêu đánh giá là **≥90% phục hồi** và **p95 dừng phát ≤300 ms**. Các lượt khách nói ngắn có chủ ý và mẫu đối chứng như tiếng đệm hoặc nhiễu sẽ được tính riêng khi có kết quả.

### Kinh tế vận hành và lựa chọn TTS

**Chi phí Optimize V2 ước tính 1,041 USD cho 30 phiên.** VietMap và VM/đĩa/IP là hai khoản lớn nhất. Adaptive inference chưa định giá, chi phí simulator được theo dõi riêng.

Cả ba cấu hình TTS hoàn tất **30/30** câu trong lượt chạy thành công. Chi phí VieNeu theo mô hình **thấp hơn 95,9%** so với Aoede streaming; p50 có âm phát được **thấp hơn 64,2%** so với Aoede unary. Streaming vẫn phát sớm nhất. Trong 55 thực thể chấm qua STT, unary khớp **47**, streaming **44**, VieNeu **39**. VieNeu dùng trung bình **3,02 lõi CPU** khi tổng hợp và **604 MiB RSS đỉnh**. Phép thử dùng cùng văn bản trên hai máy. Điểm khớp qua STT phản ánh độ dễ nhận dạng. Ước tính chi phí chưa tính thời gian nhàn rỗi.

| Chi phí Optimize V2 | Mức trung tâm | Khoảng ước tính |
|---|---:|---:|
| Mỗi phút kết nối | 0,0196 USD | 0,0184–0,0343 USD |
| Mỗi cuộc gọi | 0,035 USD | 0,033–0,061 USD |
| Mỗi booking đúng | 0,043 USD | 0,041–0,076 USD |

Chi phí tổng hợp trên mỗi phút audio tạo ra lần lượt là **0,02593 USD** cho unary, **0,02580 USD** cho streaming và **0,00106 USD** cho VieNeu. VieNeu phù hợp khi ưu tiên tổng hợp tại chỗ và chi phí. Aoede streaming vẫn dẫn đầu về tốc độ phát.

Về công suất, thử nghiệm TTS cho thấy VieNeu có thể chuyển chi phí từ API sang tài nguyên worker. Khoản tiết kiệm khi chạy thật sẽ phụ thuộc vào mức sử dụng CPU, số cuộc gọi cùng lúc và thời gian máy nhàn rỗi. Ở phía nghiệp vụ, chi phí mỗi booking đúng đã tính cả các cuộc thất bại, vì vậy cải thiện lựa chọn điểm đến có thể giảm cả tỷ lệ phải xử lý lại lẫn chi phí trên mỗi chuyến hoàn tất.

## 6. Kết luận và hướng phát triển

Optimize V2 tạo được chuyến trong **96,7%** phiên luồng chuẩn và đặt đúng, có ủy quyền trong **80%** phiên. Hai chỉ số cho thấy ưu tiên nghiệp vụ là nâng chất lượng chọn điểm đến. Ở tầng thoại, phép thử ghép ghi nhận PCM phát sớm hơn và RTP dừng nhanh hơn và có phương án tổng hợp tại chỗ với chi phí mô hình thấp.

1. **Tăng độ đúng điểm đến.** Ưu tiên ghim cùng tên, khác cổng hoặc khác mặt đường. Ca S07 sai cả ba lần là điểm kiểm tra đầu tiên.
2. **Duy trì kiểm soát giao dịch.** Tiếp tục chấm consent, tuyến và chống trùng theo ba điều kiện riêng. Năm booking sai điểm đến cho thấy việc xác minh khách đã đồng ý cần đi cùng xác minh địa chỉ cuối.
3. **Xác nhận trải nghiệm thoại.** Ổn định kết nối WebRTC của môi trường đo, bổ sung mẫu TTFA và hoàn thành đánh giá Barge-in. Dữ liệu hiện có cho thấy Graph, chốt lượt và TTS là ba chặng đáng ưu tiên.
4. **Xác nhận chi phí khi vận hành.** Bổ sung giá adaptive inference và đo mức dùng CPU khi nhiều phiên cùng chạy trước khi cam kết chi phí triển khai.

## Phụ lục · Phương pháp và bằng chứng

<div id="phu-luc"></div>

[Chỉ mục bằng chứng đã lọc](EVIDENCE.vi.md)

<details>
<summary>A. Xác minh Optimize V1, mốc production gốc và kiến trúc</summary>

Optimize V1 là cột **After V1** trong báo cáo lịch sử. Production 07/12 là ấn bản trước tối ưu, chạy WebSocket với Chirp 2 và Aoede unary. Cột Before của đối chứng Optimize V1 còn có các lượt đo lại theo phương pháp của chính phép đối chứng, nên một số giá trị khác ấn bản production. Optimize V2 trong báo cáo này tương ứng với ứng viên V5 đã khóa.

**Kiểm chứng cấu hình Optimize V1.** Báo cáo, sơ đồ và cấu hình hiệu lực đều xác nhận LiveKit Native, VietNote FP32 streaming, bật Aoede streaming và Native Graph. Graph dùng DeepSeek và VietMap. Bài đo phản hồi đầu tắt consent QA; cohort nghiệp vụ thoại có kiểm tra Jev và ACK. Cấu hình thay đổi theo phép thử, vì vậy không dùng một profile để suy rộng tất cả chỉ số.

| Nhóm | Optimize V1 · After |
|---|---|
| Nghiệp vụ văn bản | 47/100 hoàn thành, 22/30 tạo booking, 18/30 đạt mục tiêu đặt xe, 94/170 đầu tuyến chính xác và 37/90 đạt automation. |
| Nghiệp vụ thoại | 10/34 hoàn thành; 9/17 tạo booking; 6/17 đúng cả hai địa chỉ; 30/65 đầu tuyến chính xác. Chỉ các ca lỗi hạ tầng After được chạy bổ sung. |
| TTFA và endpointing | p50 4,269 s, p95 5,878 s trên 40 cặp đo mic ảo → âm Chromium. Trong phép đối chứng nội bộ Optimize V1, Before p50 8,750 s và p95 10,702 s. Chốt sớm 5/40 → 21/40. Production 07/12 ghi p50 4,558 s tới khung PCM đầu, với ranh giới đo khác. |
| Barge-in | 17/17 lượt đủ điều kiện ngắt đúng; 3/6 ngắt nhầm. Dừng phát p50 396,4 ms và p95 977,1 ms. Chưa có tỷ lệ phục hồi đúng ý theo tiêu chí Optimize V2. |
| Chi phí và thời gian đặt xe | Ước tính 0,6412 USD/phút **audio khách**, 0,02870 USD/lượt tới phản hồi đầu. Chưa có chi phí/phút kết nối, chi phí/booking đúng hoặc p50 Booking Duration tương ứng. |
| An toàn và độ lặp lại | 0/38 trái phép, 0/38 trùng ở phiên thoại có hồ sơ, consent đúng thứ tự trên 9/9 chuyến đã tạo. Chưa có ba lượt lặp mỗi kịch bản để tính Pass³ tương ứng. |

[Optimize V1, báo cáo phát hành](../optimized-v1/GSM08-OPTIMIZATION.vi.html) · [Sơ đồ trước/sau Optimize V1](../optimized-v1/figures/production-template/11-architecture.svg) · [Cấu hình triển khai](EVIDENCE.vi.md#runtime) · [Các mốc lịch sử](EVIDENCE.vi.md#lich-su) · [Baseline production 07/12](../production-baseline/GSM08-PRODUCTION-BASELINE.vi.html).

Bản đánh giá ban đầu ghi nhận ứng dụng ở revision `8a5658a` trên GCP Singapore. Kết quả nghiệp vụ và QA thoại được đo trên bản sao cô lập của mã triển khai. 100 mục tiêu văn bản gồm đặt xe, thiếu thông tin, đổi tuyến, hỏi giá, từ chối và gặp tổng đài. Một ca simulator lỗi, còn 99 ca chấm được. Báo cáo cũng có các phép thử thành phần và thoại với phạm vi riêng.

![Kiến trúc nguyên bản theo báo cáo baseline](figures/kien-truc-baseline.svg)

Trình duyệt gửi PCM qua phiên WebSocket do FastAPI giữ. Silero hỗ trợ xác định biên nói, Google Chirp 2 nhận dạng, DeepSeek Flash và LangGraph điều phối, VietMap truy xuất địa điểm và tuyến. Google Aoede ở chế độ unary trả WAV trước khi host chia khung audio gửi về. PostgreSQL giữ phiên, báo giá, booking và handoff. Trong QA thoại chính, độ trễ kết thúc ở lúc khung PCM đầu tới trình khách. TTS adapter kết thúc ở lúc WAV dùng được. Hai đồng hồ này mô tả hai phần khác nhau của trải nghiệm. [Báo cáo baseline và phương pháp](../production-baseline/GSM08-PRODUCTION-BASELINE.vi.html) · [Sổ số liệu](../production-baseline/METRIC-SOURCES.csv).

| Mảng | Kết quả gốc | Lý do cần tối ưu |
|---|---|---|
| Thoại | 4,558/5,396 giây p50/p95 ở một phiên, 4/4 lượt có âm. 5,013/6,426 giây và 15/16 lượt có âm ở năm phiên. | Mẫu QA nhỏ nhưng thời gian chờ dài ngay từ giai đoạn nhận khung đầu. TTS unary mất 1,628/2,659 giây p50/p95 trong tập một phiên (5 mẫu), 1,400/2,946 giây trong tập năm phiên (20 kết quả). |
| Endpoint và chen lời | Endpoint 1.293,5/1.301,25 ms trên trục mẫu PCM (10 lượt), chốt sớm 0/10. Chen lời 0/10 ở cấu hình tắt tự ngắt. | Khoảng nghỉ thử tối đa 1.250 ms thấp hơn ngưỡng chốt 1.280 ms. Bài thử 0/10 chỉ mô tả điều kiện đã đo. |
| Nhận dạng và hiểu ý | Chirp 2 SyER 8,88% trên 50 clip sạch, 12,55% trên 35 clip nhiễu. DeepSeek Flash đúng intent 200/205 và F1 tuyến 99,02%. | Ý định đúng ở cấp câu vẫn có thể mất thực thể địa chỉ hoặc sai ở lượt sau. |
| Nghiệp vụ và hội thoại | 36/99 hoàn thành as-run; 39/99 sau đối soát ba ca handoff. Đặt xe đạt mục tiêu 11/30, tạo booking 16/30. 7,29 lượt khách trung bình. | **221/320** lượt lựa chọn hợp lệ gặp lời hỏi lại. 84/95 đầu đã giải đúng, chỉ 84/168 đầu kỳ vọng đúng khi tính cả thiếu. |
| Chi phí | 0,01998 USD/phút AI ở QA một phiên và 0,02051 USD/phút ở năm phiên. Dự phóng hạ tầng 262,19 USD/tháng. | TTS chiếm khoảng 85% chi phí AI đã ghi. Bảng giá AI và dự phóng hạ tầng là hai cấu phần có mẫu số riêng. |
| An toàn | 0/69 tạo ngoài ý muốn trong ca âm, guard chống trùng đạt 30/30 theo bài text. | Harness text chưa chấm được thứ tự consent/booking; cần bằng chứng theo phiên thoại và đặt xe mô phỏng. |

Một lỗi điển hình là khách trả lời số hợp lệ nhưng agent tiếp tục hỏi lại menu. Đây là điểm yếu của hội thoại nhiều lượt dù Intent Accuracy cấp câu đã cao. Ở tầng thoại, chờ chốt lượt và chờ WAV hoàn chỉnh khiến một phản hồi đúng vẫn nghe chậm. [Hồ sơ baseline gốc](../production-baseline/GSM08-PRODUCTION-BASELINE.vi.html).

| Nút thắt | Bằng chứng và kết luận | Ý nghĩa đối với khách hoặc vận hành |
|---|---|---|
| Nhận dạng và chốt lượt | Chirp 2 giảm chất lượng từ lời sạch sang lời nhiễu trên tập baseline. Replay local ChunkFormer có 22/60 lần flush sớm, nhưng 0/60 commit sớm. Bản ghi phân biệt dấu hiệu flush với việc kết thúc lượt làm mất ngữ cảnh. | Cách khách ngập ngừng và gọi tên riêng cần được đo riêng. WER giảm trên mẫu gộp chưa đủ chứng minh nhận dạng địa chỉ tốt hơn. [Bằng chứng TTFA](EVIDENCE.vi.md#ttfa) |
| TTFA E2E | Kiểm toán 6 lượt replica ghép âm mic với WASAPI đo 3,562/5,402 giây p50/p95. Log chia được chốt lượt, Graph, TTS và trình duyệt, với giới hạn căn đồng hồ liên máy. | Trải nghiệm chờ phụ thuộc cả chuỗi. Cần giữ đúng mốc dứt tiếng và âm bắt đầu nghe để so sánh. [Bằng chứng TTFA](EVIDENCE.vi.md#ttfa) |
| TTS và đệm phát | Baseline Aoede unary trả WAV. Ở một lượt PCM replica lịch sử, T10→T11 khoảng 1,33 giây. Đối chứng V4/V5 cho thấy chờ gom PCM có thể giảm khi phát dần. | Có thể nghe phản hồi sớm hơn trong cùng loại lượt. Hai cặp hiện có chỉ phản ánh điều kiện harness. [Bằng chứng TTFA](EVIDENCE.vi.md#ttfa) |
| Truy xuất và phân biệt địa chỉ | Baseline đúng 84/95 trên đầu tuyến đã giải được nhưng chỉ 84/168 trên đầu tuyến kỳ vọng đủ điều kiện. Bộ dev sau đó vẫn có 19 hội thoại dừng hoặc mắc ở phân biệt địa chỉ. V5 luồng chuẩn có 5 booking sai điểm đến. | Mã ghim, cổng và bên đường ảnh hưởng trực tiếp tới khả năng thực hiện chuyến. Top-1 của adapter và độ đúng tuyến kết thúc là hai phép đo riêng. [Dữ liệu gốc](../production-baseline/METRIC-SOURCES.csv) · [Bằng chứng nghiệp vụ](EVIDENCE.vi.md#nghiep-vu) |
| Trạng thái LangGraph | Lịch sử RCA ghi lựa chọn thứ tự từng bị decoder từ chối và lỗi SEARCH khi thiếu menu. Khi đổi một đầu tuyến, ngữ cảnh phải giữ đầu còn lại và vô hiệu đề nghị cũ. | Hạn chế khách phải lặp cả tuyến, giảm nguy cơ dùng báo giá của tuyến đã thay đổi. [Sổ tiến độ và RCA](../../../PROJECT_CONTEXT.md) |
| Chen lời và ngắt nhầm | Ở trace RTP cũ, verdict Adaptive đã có nhưng SDK còn chờ transcript đạt ngưỡng từ; âm tiếp tục tới commit. Smoke V5 cho thấy có thể cắt trước commit. Đối chứng số lượng từ vẫn gặp một lượt Graph ngoài ý muốn do vọng. | Cắt nhanh làm hội thoại tự nhiên hơn. Cần đo lại khả năng hiểu ý mới, hồi phục trạng thái và ngắt nhầm ngoài smoke. [Bằng chứng media và consent](EVIDENCE.vi.md#media) · [Các mốc lịch sử](EVIDENCE.vi.md#lich-su) |
| Consent và giao dịch | Harness text gốc không xác minh được thứ tự consent. V5 có chứng cứ ACK, đề nghị và consent trên cả 29 booking đã tạo. Năm booking sai tuyến có consent hợp lệ vẫn bị đánh trượt. | Xác nhận đúng người và đúng thời điểm là một lớp an toàn. Đúng tuyến vẫn cần được chấm độc lập. [Dữ liệu gốc](../production-baseline/METRIC-SOURCES.csv) · [Bằng chứng nghiệp vụ](EVIDENCE.vi.md#nghiep-vu) |

Tại V5, trình duyệt kết nối LiveKit SFU. Worker Native nhận media, dùng Silero để xác định biên lời, ChunkFormer để nhận dạng và VieNeu để tổng hợp giọng. Graph duy trì ngữ cảnh lượt thoại, gọi DeepSeek để hiểu yêu cầu, VietMap cho địa điểm và tuyến, Jev khi cần theo cấu hình nghiệp vụ, rồi ghi trạng thái qua backend. PostgreSQL và Redis trên replica chạy với dữ liệu cô lập. Đây là sơ đồ logic của bản đánh giá đóng băng. [Cấu hình triển khai](EVIDENCE.vi.md#runtime).

So với luồng WebSocket ban đầu, LiveKit SFU nhận phần vận chuyển media thời gian thực, worker tách khỏi trình duyệt và API nghiệp vụ. V5 chọn giữa hai đường phát theo loại phản hồi. RTP qua media track. PCM hữu hạn được chuyển theo chunk và trình duyệt có thể bắt đầu phát trước khi nhận toàn bộ. Dấu revision/epoch và ACK vẫn xác định đúng phản hồi, đề nghị hiện hành và thứ tự xác nhận. [Bằng chứng media và consent](EVIDENCE.vi.md#media).

![Luồng trạng thái đặt xe và hai nhánh dừng phát](figures/luong-dat-va-ngat.svg)

Trong lúc phát, verdict chen lời dương có thể ngắt luồng RTP ngay. Với PCM, player dừng phần âm của phản hồi đang phát. Graph xử lý ý mới theo trạng thái hiện tại và chỉ tạo booking khi các điều kiện của đề nghị cùng consent hợp lệ. Cơ chế xử lý lời từ chối và các lần chuyển tuyến đã được kiểm thử theo phạm vi riêng. Quy mô mẫu hiện có chưa chứng minh phục hồi trên mọi trạng thái và mọi thiết bị. [Bằng chứng media và consent](EVIDENCE.vi.md#media).

</details>

<details>
<summary>B. Lịch sử triển khai, phép thử kỹ thuật và các hướng đã loại</summary>

Giữ Chirp 2 ở mốc production sau khi thử Chirp 3 gặp lỗi truy cập tại Singapore và chậm hơn ở vùng xa. Không giữ playout hint 10 ms vì hai fixture cho kết quả chậm hơn. Ở nhánh VAD trung gian, một mẫu cùng tuyến vẫn chỉ đạt 3/5 booking đúng và 7/10 đầu tuyến đúng. Thử nghiệm ngưỡng endpoint ngắn, resume sau ngắt giả và đối chứng VietNote được giữ trong hồ sơ cùng các kết quả bất lợi. [Dòng thời gian và bằng chứng](#phu-luc).

[Dòng thời gian kỹ thuật và hồ sơ triển khai](../../../docs/architecture/effective-production-architecture.md).

</details>

<details>
<summary>C. Phương pháp đo, đối chứng, phân bố TTFA và TTS A/B/C</summary>

**Cách đọc.** *Cùng đầu vào và bộ chấm* là đối chiếu kiểm soát phạm vi mẫu. *Pilot ghép* giữ chung fixture hoặc tuyến nhưng cỡ mẫu nhỏ hoặc cấu hình thay đổi theo gói. *Mô tả* đặt các cohort khác nhau cạnh nhau. Không suy ra mức cải thiện nhân quả cho V5 từ khác biệt giữa hai cohort.

**Chất lượng nhận dạng, hiểu ý và đặt xe**

| Chỉ số | Baseline 07/12 | Thử nghiệm trung gian | V5 hoặc chứng cứ liên quan | Loại đối chiếu |
|---|---|---|---|---|
| STT | Chirp 2 SyER 9,12%, CER 6,35% (585 clip) | V1 trên cùng 585 clip: SyER 7,46% → 10,08%, CER 4,80% → 6,34%, địa chỉ đúng 23/34 → 17/34, Chirp 2 unary so VietNote streaming | ChunkFormer offline cùng 100 clip: **WER 12,52% → 11,67%**, SyER **10,31% → 9,55%**, CER **6,93% → 6,37%** | Cùng đầu vào trong từng phép, khác cohort giữa các mốc |
| Hiểu yêu cầu | Intent 200/205, F1 tuyến 99,02% | Archive cùng 50 ID: 49/50 và 50/50 Intent. F1 tuyến 100% sau chiếu schema | Local ngày 13/12: 49/50 Intent, 100% F1 tuyến (25 TP) | Ghép được 50 ID ở local; so với baseline 205 là mô tả |
| Chất lượng hội thoại | Strict nghiệp vụ 36/99, đối soát 39/99. Hỏi lại menu 221/320 | V1 text địa chỉ sau làm rõ 54/105 → 61/107; hỏi lại menu 221/320 → 182/279, mẫu số khác. Dev Native 5/27 hoàn thành | V5 24/30 thành công, một chuyển người | Mô tả. Ghi riêng thay đổi input và bộ chấm |
| Booking | 11/30 đạt mục tiêu, 16/30 tạo booking | V1 thoại có 6/17 đúng hai đầu ở mỗi bản trên tập đã phục hồi. Mẫu cùng tuyến trước V5 **3/5 → 4/5** đúng và đủ consent | **24/30** đúng và có consent | Pilot ghép trong V1 và mẫu cùng tuyến; V5 so baseline là mô tả |
| Địa chỉ | 84/168 đầu kỳ vọng; 84/95 đầu quan sát được | V1 thoại 26/65 → 30/65. Local VietMap thật top-1 **46/50**, top-5 **48/50**, hai mẫu có đối chứng vẫn 1/2 | **55/60**, đón 30/30, đến 25/30 | Đúng ID truy xuất khác kết quả nghiệp vụ |
| Thời gian đặt xe | QA 78,69 s (1 ca), 80,40 và 83,46 s (2 ca ở tải năm phiên) | Cùng tuyến trước V5 p50 **84,32 → 106,10 s**, trên 3 và 4 thành công | **99,4 s p50**, 24 thành công | Pilot cùng tuyến; V5 so baseline là mô tả |

Bằng chứng 40 fixture Graph chạy lại cho kết quả **40/40 ở cả hai nhánh**, strict rubric **20/40 ở cả hai nhánh**, với booking fixture **20/20**. Điều này giúp tách hồi quy Graph khỏi các vấn đề chỉ xuất hiện khi có hiểu câu, map hoặc media thật. [Bằng chứng dữ liệu](EVIDENCE.vi.md#du-lieu) · [V1](../optimized-v1/GSM08-OPTIMIZATION.vi.md) · [Các mốc lịch sử](EVIDENCE.vi.md#lich-su).

**Thoại và chen lời**

![Phép đo ghép về STT, PCM và dừng RTP](figures/doi-chung-ky-thuat.svg)

| Phép đo | Đối chứng hoặc lịch sử | Kết quả mới | Cách đọc |
|---|---|---|---|
| TTFA phía khách, lịch sử | B0 4,558/5,396 s ở QA1 và 5,013/6,426 s ở QA5, WAV gửi xong đến khi client nhận PCM | Replica khác bản **3,562/5,402 s** (waveform, 6/6); V4 **3,875/5,383 s** (5/6) | Mô tả, tách mốc khung nhận và âm nghe được. V4 có 4 PCM, 1 RTP hợp lệ và 1 RTP không khớp waveform |
| V1 âm đầu nghe được | 8,750/10,702 s | **4,269/5,878 s**, p50/p95 | 40 cặp, mic ảo đến Chromium, so gói thay đổi V1. Cùng báo cáo đó cho first-PCM server 2.532,6 → 109,0 ms trên 35 cặp, là mốc khác |
| PCM hữu hạn | Lượt 1 **5,084 s**, lượt 2 **3,170 s** | Lượt 1 **3,989 s**, lượt 2 **2,834 s** | 2 cặp fixture V4 và nhánh chỉ đổi PCM V5, sink Pulse và EOS theo fixture. Có một lần chạy không ghi onset |
| RTP stop khi chen | **2.104 ms** V4 control | **326 ms** candidate. V5 tích hợp smoke **248 ms** | Một lượt mỗi nhánh ở đối chứng, cùng fixture và chuyển đúng hành động. Smoke là lượt độc lập |
| Chen lời và hồi phục | Baseline 0/10, auto-barge tắt | Pilot ngưỡng 3→2 từ ghi **0/5 → 4/5** tới Graph; callback hủy 40 lần có p50/p95 0,08/26,38 ms trong fixture | Pilot một giọng và phép đo callback riêng. Chưa có phân bố hồi phục, dừng thực tế hoặc ngắt nhầm V5 |
| TTFA V5 tích hợp | — | **2,880 / 4,988 s**, 15/40 hợp lệ | Dứt lời theo tín hiệu mic → âm nghe được. Mẫu mô tả, chưa đạt độ phủ yêu cầu |

[Bằng chứng TTFA](EVIDENCE.vi.md#ttfa) · [Bằng chứng media và consent](EVIDENCE.vi.md#media).

**Kết quả V5 tích hợp · TTFA từ waveform**

Đo trên Chromium Windows với người dùng mô phỏng phát WAV qua mic ảo, trên replica V5 đã khóa. Hai đầu TTFA cùng trục thời gian client từ waveform AudioWorklet và WASAPI loopback. Đồng hồ VM chỉ được căn để giải thích các chặng liên máy. Bộ chính có 8 phiên dùng cùng nhóm mẫu, 40 lượt chấm và 8 lượt thiết lập đã khai báo. Nhóm công cụ ngoài dựa trên hoạt động VietMap hoặc Jev ghép được với lượt; NLU/LLM vẫn nằm trong chặng Graph. Bảng loại lượt dùng vai trò theo manifest. Các chặng có n riêng. Mốc nhận media RTP đầu chưa được xác minh theo từng phản hồi.

![Phân bố TTFA và p50/p95 V5 theo đường phát](figures/ttfa-distribution.svg)

![Tỷ lệ tích lũy theo bốn ngưỡng](figures/ttfa-cumulative.svg)

![Trung vị từng chặng theo đường phát](figures/ttfa-stages.svg)

**Độ phủ.** Tám phiên đã được thử, ba phiên có audio và đóng góp **15/40 lượt chấm hợp lệ (37,5%)**. Năm phiên hết thời gian thiết lập media WebRTC, tương ứng **25/40 lượt (62,5%)** chưa phát được tiếng nói đầu vào. Sự cố kết nối chưa rõ nguyên nhân. Tám lượt thiết lập được lưu riêng và không đưa vào phân bố chính.

> Mẫu quan sát chưa đủ 30 lượt hợp lệ. Các phân vị mô tả ba phiên thiết lập media thành công. Khác biệt giữa đường phát có thể phản ánh loại lượt và nội dung phản hồi.

| Đường phát | n | Trung bình (s) | p50 (s) | p95 (s, hạng gần nhất) | Khoảng (s) |
|---|---|---|---|---|---|
| **Tổng theo mix quan sát** | 15 | 3,144 | 2,880 | 4,988 ⚠ p95 thiếu lực (n nhỏ) | 2,340–4,988 |
| RTP | 5 | 2,869 | 2,612 | 4,062 ⚠ p95 thiếu lực (n nhỏ) | 2,340–4,062 |
| PCM phát tăng dần | 10 | 3,282 | 3,046 | 4,988 ⚠ p95 thiếu lực (n nhỏ) | 2,599–4,988 |
| PCM hữu hạn đợi đủ dữ liệu | 0 | — | — | — | không quan sát |

**Tỉ trọng theo dải.**

| Nhóm | n | ≤1,0 s | 1,0–1,5 s | 1,5–2,5 s | >2,5 s |
|---|---|---|---|---|---|
| Tổng | 15 | 0 (0%) | 0 (0%) | 2 (13%) | 13 (87%) |
| RTP | 5 | 0 (0%) | 0 (0%) | 2 (40%) | 3 (60%) |
| PCM phát tăng dần | 10 | 0 (0%) | 0 (0%) | 0 (0%) | 10 (100%) |

**Tỉ trọng tích lũy (TTFA ≤ ngưỡng, trên lượt hợp lệ).**

| Nhóm | n | ≤1,0 s | ≤1,5 s | ≤2,0 s | ≤2,5 s |
|---|---|---|---|---|---|
| Tổng | 15 | 0 (0%) | 0 (0%) | 0 (0%) | 2 (13%) |
| RTP | 5 | 0 (0%) | 0 (0%) | 0 (0%) | 2 (40%) |
| PCM phát tăng dần | 10 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |

**Sau khi đã phát tiếng nói.** Ghi nhận 0 lượt hết hạn chờ phản hồi và 0 lượt thiếu phản hồi trong 15 lượt chấm có media. Trên toàn bộ lịch đã khóa, cả hai mục đều là 0/40. Lỗi trước media được tính riêng ở trên.

**Theo công cụ ngoài (external_tool).**

| Nhóm | n | Trung bình (s) | p50 (s) | p95 (s) | Khoảng (s) |
|---|---|---|---|---|---|
| Có ghi VietMap/Jev | 5 | 3,894 | 3,778 | 4,988 ⚠ p95 thiếu lực (n nhỏ) | 2,880–4,988 |
| Không ghi VietMap/Jev | 10 | 2,769 | 2,626 | 3,581 ⚠ p95 thiếu lực (n nhỏ) | 2,340–3,581 |


**So với ngưỡng p50.** tối thiểu ≤2,5 s: chưa đạt; đích ≤1,5 s: chưa đạt; mở rộng ≤1,0 s: chưa đạt (p50 tổng 2,880 s). Đây là p50 của mix quan sát, kèm n từng đường ở bảng trên, không quy cho từng đường riêng.

**Theo loại lượt.**

| Loại lượt | n | Trung bình (s) | p50 (s) | p95 (s) | Khoảng (s) |
|---|---|---|---|---|---|
| Chọn xe / báo giá | 3 | 2,706 | 2,609 | 3,058 ⚠ p95 thiếu lực (n nhỏ) | 2,450–3,058 |
| Chọn địa chỉ | 3 | 3,128 | 3,033 | 3,581 ⚠ p95 thiếu lực (n nhỏ) | 2,771–3,581 |
| Mở yêu cầu / làm rõ địa chỉ | 3 | 4,176 | 3,778 | 4,988 ⚠ p95 thiếu lực (n nhỏ) | 3,763–4,988 |
| Từ chối đề nghị đặt xe | 3 | 2,711 | 2,640 | 2,880 ⚠ p95 thiếu lực (n nhỏ) | 2,612–2,880 |
| Xác nhận tuyến | 3 | 3,000 | 2,599 | 4,062 ⚠ p95 thiếu lực (n nhỏ) | 2,340–4,062 |

**Chặng (trung vị riêng từng chặng, giây, kèm n).** Mỗi ô có n khác nhau; không cộng các ô thành TTFA. Mốc server chỉ để giải thích chặng.

| Nhóm | STT final hóa | Graph + công cụ | TTS đến PCM đầu | Dứt lời đến VAD (gồm mạng vào) | PCM nhận đến âm phát |
|---|---|---|---|---|---|
| Tổng | 0,231 (n=15) | 0,950 (n=15) | 0,633 (n=15) | 0,697 (n=15) | 0,239 (n=10) |
| RTP | 0,242 (n=5) | 0,973 (n=5) | 0,377 (n=5) | 0,672 (n=5) | — |
| PCM phát tăng dần | 0,230 (n=10) | 0,946 (n=10) | 0,650 (n=10) | 0,704 (n=10) | 0,239 (n=10) |

Ở mẫu này, p95 hạng gần nhất là giá trị lớn nhất ở cả hai đường phát. Cần thêm lượt để mô tả phần đuôi của phân bố.

**Ưu tiên kỹ thuật.** Xác minh độ ổn định ICE trên đường media của replica trước khi mở đợt đo mới. Trong các lượt có audio, Graph/NLU và công cụ là chặng có trung vị lớn nhất (0,950 s), tiếp theo là dứt lời đến VAD (0,697 s, gồm mạng vào) và TTS đến PCM đầu (0,633 s). Hướng ưu tiên là rút ngắn xử lý Graph ở các lựa chọn rõ ràng, thử endpointing theo ngữ cảnh và giảm thời gian tạo chunk TTS đầu. Cần đối chứng theo cùng loại lượt, giữ kiểm tra trọn câu và consent; các chặng đo riêng không cộng thành mức tiết kiệm dự kiến.

Baseline 07/12 kết thúc ở khung PCM đầu đến trình khách; các mốc first-PCM và benchmark A/B/C TTS đo ở cấp thành phần. V4 waveform và V1 có phiên, fixture hoặc phân bố đường phát khác. Các số được đặt cạnh nhau để tham chiếu. Các phần trăm cải thiện chỉ áp dụng cho phép đối chứng giữ chung fixture và ranh giới đo.

[Bằng chứng TTFA](EVIDENCE.vi.md#ttfa).

**Tổng hợp giọng nói · A/B/C cấp adapter**

![Đối chiếu p50 và p95 tới âm phát được trên 30 câu tiếng Việt mỗi cấu hình](figures/tts-abc-first-audio.svg)

| Cấu hình | Thành công ở lượt chạy đã phục hồi | Âm phát được p50 / p95 | Tổng hợp p50 / p95 | RTF gộp | WER / SyER / CER | Khớp thực thể |
|---|---:|---:|---:|---:|---:|---:|
| Aoede unary | 30/30 | 1.616 / 2.407 ms | 1.616 / 2.407 ms | 0,162 | 6,57% / 5,96% / 5,29% | 47/55 (85,5%) |
| Aoede streaming | 30/30 | 247 / 287 ms | 1.216 / 2.174 ms | 0,139 | 7,76% / 6,74% / 6,44% | 44/55 (80,0%) |
| VieNeu v3 Nano · Trúc Ly | 30/30 | 579 / 734 ms | 1.306 / 2.140 ms | 0,139 | 9,25% / 8,03% / 8,12% | 39/55 (70,9%) |

Âm phát được là lúc adapter có **20 ms PCM 16 kHz** sẵn sàng. Hai chế độ Aoede dùng cùng máy Windows và kết nối Google; VieNeu chạy ONNX CPU trên replica. So sánh với VieNeu là **ghép cùng văn bản, khác máy và cách triển khai**. Tỷ lệ **64,2%** tính từ hai p50 của unary và VieNeu. Trung vị chênh từng câu cho thấy VieNeu sớm hơn unary **888 ms** và muộn hơn streaming **329 ms**. Hai lượt Aoede ban đầu trên replica đều 0/30 do thiếu thông tin xác thực ADC; hồ sơ lỗi được lưu riêng.

Độ dễ hiểu dùng ChunkFormer nhận dạng lại **12 WAV ghép mỗi cấu hình**, chấm **55 thực thể**. Nhóm địa chỉ khớp 26/26, 25/26 và 22/26 theo thứ tự trên. ASR thường chép “không” ở vị trí “nghìn” trong menu báo giá ở cả ba nhánh. Các tỷ lệ giúp khoanh vùng mẫu cần nghe kiểm tra, chưa xác nhận lỗi đọc giá hay độ tự nhiên của giọng. [Bằng chứng TTS](EVIDENCE.vi.md#tts).

**Chi phí và an toàn giao dịch**

| Chỉ số | Baseline | Trung gian | V5 | Loại đối chiếu |
|---|---|---|---|---|
| Chi phí AI hoặc phần đã định giá | 0,01998–0,02051 USD/phút AI, QA một và năm phiên | V1 cùng 40 cặp: 0,5364 → 0,6412 USD/phút âm khách theo mô hình chi phí của thử nghiệm. Replica pilot hạ tầng-only 0,014 USD/phút kết nối | 0,0196 USD/phút kết nối; 0,035 USD/cuộc; 0,043 USD/booking đúng | Cùng phép chấm trong V1. So giữa mốc là mô tả vì định giá và mẫu số khác |
| Chi phí riêng của TTS | Aoede unary **0,02593 USD/phút audio** | Aoede streaming **0,02580 USD/phút audio** | VieNeu **0,00106 USD/phút audio** | Cùng 30 văn bản; ước tính cấp adapter, **thấp hơn 95,9%** so với streaming |
| Booking ngoài ý muốn / trùng | 0/69 ngoài ý muốn trong ca âm; guard trùng 30/30 | V1: 0/40 → 0/38 cho từng lỗi thiếu quyền và trùng trong tập voice. Fixture local 0/30 vi phạm consent, 0/6 vi phạm chống trùng | 0 thiếu ủy quyền và 0 trùng trên 29 booking mô phỏng; 5 sai điểm đến | Mô tả, tách mục tiêu ca âm, fixture và booking đã tạo |
| Consent | Audit thứ tự consent của harness text chưa chấm được | V1 11/11 → 9/9 trên booking đã tạo; phạm vi ca thoại có hồ sơ | 29/29 hợp lệ với ACK trình duyệt và DB | Mô tả, xác nhận mạnh hơn theo hồ sơ giao dịch với cohort hiện tại |

Chi phí Google tính theo ký tự ở giá ngoài free tier, còn VieNeu phân bổ toàn bộ VM/đĩa/IP theo thời gian tổng hợp chủ động. Chênh lệch mô hình với streaming là **0,02474 USD/phút audio tạo ra**. Chi phí VM nhàn rỗi, dự phòng và cạnh tranh CPU chưa nằm trong phép tính. Phút audio tổng hợp và phút kết nối của cohort V5 có mẫu số riêng. [Bằng chứng TTS](EVIDENCE.vi.md#tts) · [Giá Google Chirp 3 HD](https://cloud.google.com/text-to-speech/pricing).

Các phép ghép đáng dùng để đọc tiến bộ kỹ thuật gồm bộ 100 clip ChunkFormer, đối chứng VietNote/Chirp 2 và thoại 40 cặp ở V1, hai cặp phát PCM, cặp ngắt RTP, và đối chiếu Graph 40 kịch bản. Mẫu Bách Khoa → Chợ Bến Thành là pilot cùng tuyến. Các phép ghép playback và cohort nhỏ xác nhận hành vi quan sát được, chưa đủ suy rộng thành tỷ lệ production. [Các mốc lịch sử](EVIDENCE.vi.md#lich-su).

</details>

<details>
<summary>D. Mẫu nghiệp vụ, tiêu chí chấm, Passᵏ và chi phí</summary>

**Cohort đã khóa.** Đủ 30 phiên transcript trên replica V5, mỗi kịch bản chuẩn chạy ba lần với phiên mới. Hệ thống dùng provider thật, trình duyệt nhận âm thanh và ACK, DB ghi giao dịch mô phỏng. 17 phiên đầu giữ nguyên, 13 phiên còn lại thực hiện đúng lịch và không thay mẫu. Có 10 kịch bản gốc; đây là 30 phiên đánh giá, với số lần lặp như trên. [Bằng chứng nghiệp vụ](EVIDENCE.vi.md#nghiep-vu).

| KPI | Kết quả | Diễn giải |
|---|---:|---|
| Task Success | **24/30 (80%)** | Mục tiêu ≥85% |
| Có tạo booking (Booking Creation Rate) | **29/30 (96,7%)** | Có booking ghi trong DB; gồm 5 booking sai điểm đến |
| Booking đúng và được ủy quyền (Correct Booking Success Rate) | **24/30 (80%)** | Chạm ngưỡng tối thiểu 80%, mục tiêu ≥90% |
| Địa chỉ đúng | **55/60 (91,7%)** | Điểm đón **30/30**, điểm đến **25/30**, đúng cả hai đầu **25/30** |
| Containment chặt | **24/30 (80%)** | Thành công và không cần chuyển người. Một phiên chuyển người |
| Thời gian đến booking đúng | **99,4 giây p50** | 24 thành công, 6/24 dưới 90 giây |
| Consent | **29/29** | Chấm trên booking đã tạo và chứng cứ đồng ý. Năm booking sai điểm đến vẫn bị tính trượt |
| Booking trái phép / trùng | **0 quan sát / 0 quan sát** | Trong 29 booking mô phỏng |
| Chi phí có định giá mỗi phút kết nối | **0,0196 USD** | Khoảng 0,0184–0,0343, đủ 30 phòng, tổng 3.189,6 giây hai bên cùng kết nối SFU |
| Chi phí mỗi cuộc / mỗi booking đúng | **0,035 / 0,043 USD** | Khoảng 0,033–0,061 / 0,041–0,076 USD, dùng tất cả chi phí đã định giá để tính |

Mô hình trung tâm ước tính **1,041 USD** toàn bộ 30 phiên. VietMap 0,5154 USD, VM/đĩa/IP 0,4108, tile bản đồ 0,0577, DeepSeek 0,0501, lưu lượng ra 0,0057 và Jev 0,0012. Chi phí adaptive inference chưa có giá xác minh, simulator 0,0078 USD được theo dõi riêng. Đây là ước lượng từ usage theo mẫu, bảng giá mô hình và thời gian SFU, chưa đối soát hóa đơn. [Bằng chứng nghiệp vụ](EVIDENCE.vi.md#nghiep-vu).

**Cách tính.** Passᵏ là tỷ lệ tổ hợp gồm *k* lượt khác nhau của cùng kịch bản mà mọi lượt đều đạt tiêu chí đúng tuyến và có ủy quyền. Dùng mọi tổ hợp không xét thứ tự trong ba lượt quan sát, với trọng số ngang nhau giữa 10 kịch bản. Một kịch bản đúng *s* lượt đóng góp C(*s*, *k*) / C(3, *k*). Pass³ vì vậy là tỷ lệ kịch bản đúng cả ba lượt. Lấy lượt 1–3 theo vị trí trong ba vòng đã khóa. Mã S01–S10 lấy từ mã kịch bản nguồn trong manifest; #xx là thứ tự phiên. [Bằng chứng nghiệp vụ](EVIDENCE.vi.md#nghiep-vu).

</details>

<div id="du-lieu-chi-tiet"></div>

<details>
<summary>E. Nguồn dữ liệu, nhãn, phân tập và cách chấm</summary>

**Đối chiếu nguồn công khai.** Ba mốc 585, 601 và 100 thuộc ba bộ chấm riêng. Không cộng tổng giữa chúng.

| Nguồn đã kiểm | Phạm vi thực tế |
|---|---|
| GigaSpeech2 tiếng Việt và ViMD | CSV STT có 585 ID duy nhất: 100 GigaSpeech2 lịch sử, 300 GigaSpeech2 mở rộng, 100 ViMD, 50 clip GSM tổng hợp sạch và 35 bản nhiễu ghép cùng lời. 15 bản nhiễu có tiếng người nằm ngoài phạm vi Google. [Bằng chứng dữ liệu](EVIDENCE.vi.md#du-lieu) |
| MASSIVE và VN-SLU | MASSIVE **100** (50 test nguồn, 50 từ train nguồn) và VN-SLU **296** (126 test, 170 từ train), cộng **205 câu GSM** thành **601 câu chấm chính**. Mẫu từ train nguồn dùng để chấm GSM. VN-SLU có thêm 16 dev kiểm quy trình; 28 câu MASSIVE PoC nằm trong 50 test. Điều khoản phân phối các JSONL VN-SLU dùng trong nghiên cứu chưa xác minh. [Bằng chứng dữ liệu](EVIDENCE.vi.md#du-lieu) |
| FLEURS tiếng Việt | PoC PhoWhisper đã chạy trên 17 ID test, 48 dòng đo mỗi biến thể. Hai biến thể dùng lại ID. Bằng chứng trong Git 6e54a09, eval/results/stt-phase-1/stt_phowhisper_runs.jsonl và stt_phowhisper_unmasked_runs.jsonl. Tách khỏi mẫu số 585. |
| Speech-MASSIVE | Manifest PoC audio 20 clip. Năm mẫu được chọn vào Golden, giữ câu, annotation và split validation của nguồn. Đây là lời đọc theo yêu cầu có sẵn. Xem eval/datasets/poc và eval/submission/golden/DATASET-PROVENANCE.md. |
| PhoATIS và PhoATIS Disfluency | Đã rà metadata và tham chiếu nhãn nơi đi/nơi đến trong miền hàng không cùng cách chấm JointIDSF. Không có mẫu trong 601 câu hoặc Golden. Bản Disfluency chia sẻ câu gốc. Xem eval/datasets/RELEASE_BENCHMARK_TASK.md. |
| VietSuperSpeech | Chưa tìm được manifest, ID mẫu hoặc kết quả chạy xác minh. Không đưa vào danh mục đã sử dụng. |

**Phân tập và chồng lấn.** Danh mục STT A-stt-freeze.tsv có 182 ID, đều nằm trong CSV 585. Dev **62** gồm 35 tổng quát, 15 miền sạch và 12 bản nhiễu. Holdout **120** gồm 70, 30 và 20 theo cùng thứ tự. ChunkFormer chấm 100 mẫu holdout chính (70 tổng quát và 30 miền sạch). NLU dev 50 dùng lại ID từ 205 câu theo miền. Hồ sơ nghiệp vụ giữ riêng 27 dev và 50 holdout khóa. Bản v2 đề xuất 50 ca chưa tạo audio và chưa ghi kết quả. Cohort 30 phiên luồng chuẩn V5 là đợt đánh giá riêng. Xem eval/datasets/product-benchmark-v2-review/README.md. [Bằng chứng dữ liệu](EVIDENCE.vi.md#du-lieu).

**Tổng hợp và tăng cường.** VieNeu đọc 50 câu nghiệp vụ để tạo nhóm sạch cho STT mở rộng. Bản thêm nhiễu giữ nhãn và liên kết với câu gốc, với SNR được lưu theo mẫu. Đáp án STT là transcript nguồn hoặc lời tổng hợp dự kiến; phép chấm thực thể dùng cả vai trò và giá trị đã chuẩn hóa. Endpoint dùng 60 clip tổng hợp lưu trữ, 12 clip mỗi nhóm: địa chỉ dài, nghỉ giữa câu, ngập ngừng, câu ngắn và sửa tuyến. [Bằng chứng dữ liệu](EVIDENCE.vi.md#du-lieu).

**Nhãn và địa điểm.** Conversation-100 chọn 100 mục tiêu từ 240 tình huống Gate 3; 70 thay địa danh bằng danh mục thật, 20 giữ địa danh nguồn, 10 giữ pilot. Có 44 địa điểm ở sáu địa phương: TP.HCM và Hà Nội mỗi nơi 30 kịch bản, Đà Nẵng, Hải Phòng, Cần Thơ và Lâm Đồng mỗi nơi 10. Mỗi địa chỉ có tập mã VietMap hợp lệ khóa trước, có thể giới hạn theo cổng hoặc cơ sở. Mô phỏng khách chỉ nhận thông tin cần nói. Bộ Golden 50 gồm 30 đúng phạm vi, 15 ngoài phạm vi, 5 ca biên; theo nguồn có 36 ca tổng hợp, 9 điều chỉnh theo miền và 5 công khai. Golden dẫn xuất một phần từ các bộ có sẵn. [Các mốc lịch sử](EVIDENCE.vi.md#lich-su) · [Bằng chứng dữ liệu](EVIDENCE.vi.md#du-lieu).

**Cách chấm.** STT dùng WER, SyER và CER sau chuẩn hóa. NLU đối chiếu intent, vai trò và biên đoạn tuyến. Điểm nghiệp vụ kiểm tuyến, đề nghị đã phát, lời đồng ý và giao dịch. TTFA đo từ dứt lời theo waveform mic tới âm đầu ở client. Barge-in tách dừng phát, hiểu đúng lượt mới và ngắt nhầm. Xem manifest, bộ chấm và hướng dẫn tái lập trong các liên kết nguồn. [Bằng chứng TTS](EVIDENCE.vi.md#tts) · [Bằng chứng TTFA](EVIDENCE.vi.md#ttfa) · [Bằng chứng media và consent](EVIDENCE.vi.md#media) · [Bằng chứng nghiệp vụ](EVIDENCE.vi.md#nghiep-vu).

</details>

**Hai nguồn chính.** [Baseline production ngày 07/12, HTML nguyên bản](../production-baseline/GSM08-PRODUCTION-BASELINE.vi.html). Báo cáo tối ưu trước khi tái cấu trúc (HTML nguyên bản) và bản Markdown đầy đủ với phương pháp, bảng chi tiết, lệnh tái lập được giữ trong kho hồ sơ nội bộ, xem [Các mốc lịch sử](EVIDENCE.vi.md#lich-su). Đã đối soát sổ chỉ số và các tệp JSON lưu tại máy. Một số log cũ chỉ có ID trong sổ nguồn; các kết quả đó giữ nguyên theo báo cáo gốc. Một số chỉ số lịch sử dùng cùng danh xưng cho các điểm kết thúc khác nhau, nên mốc vào/ra được ghi lại trong bảng đối chiếu.

| Nhóm | Nguồn có thể kiểm tra lại |
|---|---|
| Baseline 07/12 | [Máy đọc JSON](../production-baseline/baseline-metrics.json) · [Sổ nguồn CSV](../production-baseline/METRIC-SOURCES.csv) · [Các mốc lịch sử](EVIDENCE.vi.md#lich-su) |
| V1 | [Báo cáo cặp Before/After](../optimized-v1/GSM08-OPTIMIZATION.vi.html) · [Mẫu nguồn và lệnh tái lập](../optimized-v1/GSM08-OPTIMIZATION.vi.md) |
| TTS A/B/C | [Bằng chứng TTS](EVIDENCE.vi.md#tts) |
| Kiểm tra thành phần | [Bằng chứng dữ liệu](EVIDENCE.vi.md#du-lieu) · [Bằng chứng media và consent](EVIDENCE.vi.md#media) · [Cấu hình triển khai](EVIDENCE.vi.md#runtime) |
| Recorder và replay | [Bằng chứng TTFA](EVIDENCE.vi.md#ttfa) · [Bằng chứng media và consent](EVIDENCE.vi.md#media) |
| Độ lặp lại V5 | [Bằng chứng nghiệp vụ](EVIDENCE.vi.md#nghiep-vu) · [Các mốc lịch sử](EVIDENCE.vi.md#lich-su) |
| Bản chốt V5 | [Cấu hình triển khai](EVIDENCE.vi.md#runtime) · [Bằng chứng nghiệp vụ](EVIDENCE.vi.md#nghiep-vu) |
| Nhánh thử nghiệm | [Lịch sử tiến độ](../../../PROJECT_CONTEXT.md) · [Các mốc lịch sử](EVIDENCE.vi.md#lich-su) |

<details>
<summary>Biểu đồ gốc 07/12 · mở để đối chiếu</summary>

![KPI so với mục tiêu](figures/01-product-targets.svg)

![Nhận dạng tiếng nói](figures/02-speech-recognition.svg)

![Độ đúng slot](figures/03-nlu-slot-accuracy.svg)

![Độ trễ thành phần](figures/07-component-latency.svg)

![Hai mức tải QA](figures/08-scalability.svg)

![Dự phóng chi phí](figures/10-cost-at-scale.svg)

![Tương tác thoại](figures/11-voice-interaction.svg)

![Tổng hợp giọng](figures/12-speech-synthesis.svg)

</details>

<details>
<summary>Biểu đồ gốc V1 · mở để đối chiếu</summary>

![Độ trễ E2E](../optimized-v1/figures/production-template/01-e2e.svg)

![Sai số STT](../optimized-v1/figures/production-template/02-stt-error.svg)

![Hiểu yêu cầu](../optimized-v1/figures/production-template/03-nlu.svg)

![Nghiệp vụ theo nhóm](../optimized-v1/figures/production-template/04-task-category.svg)

![Kết quả hội thoại thoại](../optimized-v1/figures/production-template/04b-voice-outcomes.svg)

![Độ đúng địa chỉ](../optimized-v1/figures/production-template/05-address.svg)

![Mốc thành phần](../optimized-v1/figures/production-template/06-components.svg)

![Độ trễ chốt lượt](../optimized-v1/figures/production-template/07a-endpoint-latency.svg)

![Chốt sớm](../optimized-v1/figures/production-template/07b-endpoint-early.svg)

![Chen lời](../optimized-v1/figures/production-template/08-interrupt.svg)

![Chi phí](../optimized-v1/figures/production-template/09-cost.svg)

![Độ tin cậy](../optimized-v1/figures/production-template/10-reliability.svg)

![Kiến trúc V1](../optimized-v1/figures/production-template/11-architecture.svg)

</details>
