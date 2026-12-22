# Nghiên cứu đánh giá tính khả thi và hiệu năng của mô hình nhận dạng giọng nói tiếng Việt chạy cục bộ cho GSM-08

## Tóm tắt

**Kết luận chính thức: INCONCLUSIVE. Khuyến nghị giữ Chirp 3 cho luồng hiện tại và giữ VietNote Zipformer 78M Streaming FP32 để nghiên cứu tiếp.** Trên 100 clip GigaSpeech2 lịch sử, FP32 giảm lỗi so với INT8. So với Chirp 3, FP32 có SyER cao hơn 1,03 điểm phần trăm, với khoảng tin cậy 95% từ −2,77 đến +4,21, vượt biên trên +3 điểm. Trên 85 cặp tổng hợp của đợt mở rộng, Chirp 3 có SyER 6,48% so với 13,37% của FP32 và giữ đúng nhiều địa chỉ, thực thể hơn. FP32 có lợi thế độ trễ, nhưng mức giảm p95 là 27,69% trên 81 cặp tổng hợp có thời gian hợp lệ ở cả hai arm. Trên **400 cặp tiếng nói thật mở rộng**, SyER của Chirp 3 là **7,41%**, của FP32 là **9,70%**. CER lần lượt là **5,36%** và **6,29%**. SyER FP32 trừ Chirp 3 là **+2,29 điểm phần trăm** (CI 95% **+1,47 đến +3,09**). CER FP32 trừ Chirp 3 là **+0,93 điểm phần trăm** (CI 90% **+0,35 đến +1,49**). Cận trên SyER là +3,09 điểm phần trăm, cao hơn biên +3 điểm. Kết quả chưa đủ để xác lập rằng FP32 không kém hơn Chirp 3 theo tiêu chí đã đặt. Các tiêu chí triển khai vẫn còn thiếu bằng chứng như phân tích bên dưới. [Kết quả lịch sử](../../submission/stt/followup-fp32/comparison.json) · [Kết quả mở rộng](../final-acceptance/REPORT-FINAL.vi.md) · [Hình thiết kế](figures/01-research-design.svg)

## 1. Động cơ nghiên cứu và bối cảnh GSM-08

Trong voice agent đặt xe, STT chuyển lời khách nói thành đầu vào cho phần hiểu ý định và xử lý địa chỉ. Một lỗi ở số nhà, điểm đón hoặc tên địa danh có thể đổi kết quả ngay cả khi phần lớn câu đã được chép đúng. Vì vậy benchmark đo cả lỗi phiên âm tổng quát, độ chính xác của thực thể và thời gian hoàn tất nhận dạng. Address Exact Match trong nghiên cứu này đo nội dung địa chỉ được chép từ audio. Address Accuracy sau làm rõ còn phụ thuộc vào ngữ cảnh hội thoại và dịch vụ bản đồ, nằm ngoài phạm vi đánh giá STT. [Khung metrics GSM-08](../../submission/stt/reference-metrics.md)

Chirp 3 là cấu hình đang dùng. Lợi ích kỹ thuật kỳ vọng của VietNote là chạy streaming trên CPU cục bộ và rút ngắn thời gian chờ. Ba giai đoạn lần lượt giải quyết ba câu hỏi.

1. **Khả thi ban đầu.** Với INT8, độ chính xác và latency có đủ gần Chirp 3 để đầu tư tiếp hay không? Phép thử đặt trước biên SyER +3 điểm phần trăm để sàng lọc.
2. **Ảnh hưởng của precision.** Trên đúng audio đã dùng, chuyển sang FP32 cải thiện chính xác đến mức nào, đổi lấy bao nhiêu dung lượng và latency? Sáu final đến sớm cũng đặt ra câu hỏi liệu cách đo latency ban đầu có đang tính transcript thiếu thành công quá nhanh.
3. **Mở rộng khả năng áp dụng.** FP32 có giữ được thực thể đặt xe qua tiếng ồn và có chạy kịp thời gian thực trên CPU tham chiếu hay không? Panel mở rộng tăng độ phủ tiếng nói thật và đưa thêm cặp TTS sạch/nhiễu. Phạm vi quyền dữ liệu giới hạn phần có thể ghép cặp với Chirp 3. [Phương pháp ban đầu](../../submission/stt/METHOD.md) · [Follow-up FP32](../followup-fp32/REPORT.vi.md) · [Đặc tả mở rộng](../final-acceptance/SPEC.md)

## 2. Thiết kế và phép đo

| Giai đoạn | Dữ liệu và arm | Cách dùng kết quả |
|---|---|---|
| Benchmark khả thi | 100 clip GigaSpeech2 TEST tiếng Việt. Chirp 3 và VietNote INT8 nghe cùng đầu vào. Năm clip smoke nằm trong 100 clip, mỗi clip chỉ được tính một lần. | So sánh ghép cặp với biên sàng lọc lịch sử. |
| Follow-up FP32 | Chạy FP32 local trên **chính 100 clip** đó, rồi ghép với hai tập kết quả đã lưu. | So sánh ba cấu hình trên cùng dữ liệu, kiểm toán sáu final sớm. Follow-up không gọi Google thêm. |
| Mở rộng, tham chiếu local | 500 clip duy nhất gồm 300 GigaSpeech2 TEST, 100 ViMD TEST, 50 câu TTS sạch và 50 bản nhiễu cùng câu. FP32 fast-feed chạy ba lượt trên 500 clip, lấy transcript của lượt đầu để chấm. | Đo độ chính xác FP32 và chi phí tính toán của cấu hình tham chiếu. 1.500 trace timing đến từ 500 clip duy nhất. |
| Mở rộng, đối chiếu có pacing | 85/500 clip tổng hợp, gồm 50 sạch và 35 nhiễu môi trường. Hai nhánh chạy theo thời gian thực cạnh nhau cho từng clip, tổng 85 output FP32 và 85 output Chirp 3. | So sánh mô tả về nhận dạng, thực thể và thời gian hoàn tất. Năm clip smoke nằm ngoài mẫu số chính. |

Đợt đầu lấy 100 mẫu không hoàn lại từ 4.422 dòng test local đã sắp theo ID, seed 42, tổng audio gốc 903,95 giây. Ba cấu hình dùng PCM16 mono 16 kHz, khung 100 ms và đệm 660 ms. VietNote dùng Zipformer 78M Streaming, hai luồng CPU và modified beam search 4 đường decode. Phép đo lịch sử dùng một stream tại một thời điểm. Chirp 3 dùng Speech-to-Text V2 tại US với ngôn ngữ `vi-VN`. Đợt mở rộng khóa danh tính PCM và thứ tự mẫu. Đợt thực thi ban đầu gửi 85 clip tổng hợp. Sau đó chủ dự án xác nhận quyền xử lý **400 clip tiếng nói thật** qua Google STT V2 US và các clip này đã được gửi theo kế hoạch đã khóa. **15 clip TTS pha nền có tiếng người** tiếp tục chỉ dùng FP32 local. [Phương pháp gốc](../../submission/stt/METHOD.md) · [Manifest 100 clip](../../submission/stt/manifest.json) · [Thiết kế mở rộng](../final-acceptance/SPEC.md) · [Phạm vi thực thi](../final-acceptance/OWNER-EXECUTION-SCOPE.md) · [Phạm vi theo ID](../final-acceptance/.local-preflight/owner-scoped-01/scope.json)

**Chấm nhận dạng.** SyER dùng khoảng cách Levenshtein trên đơn vị phân tách bằng khoảng trắng sau chuẩn hóa. CER tính ký tự Unicode và giữ khoảng trắng. Tỷ lệ là tổng edit chia tổng đơn vị tham chiếu tương ứng. GigaSpeech2 và ViMD dùng transcript chính thức, TTS dùng lời dự kiến. Sáu final Chirp 3 thiếu phần lời vẫn đóng góp lỗi xóa vào SyER và CER lịch sử. [Phương pháp gốc](../../submission/stt/METHOD.md) · [Đặc tả chấm](../final-acceptance/SPEC.md)

**Đo thời gian.** Lịch sử đo từ lúc client cấp khung chứa mốc cuối clip đến final cuối đã ghi, rồi tính phân vị nội suy tuyến tính. Đợt mở rộng đo từ khung chứa mốc cuối lời ước lượng bằng VAD đến lúc hoàn tất stream, dùng phân vị nearest-rank và báo giao hai arm có latency hợp lệ. RTF fast-feed dùng thời gian tính toán có hoạt động chia thời lượng audio gốc. Ba phép đo có mốc và tải khác nhau; báo cáo trình bày kết quả từng phép trên mẫu số tương ứng. [Audit lịch sử](../followup-fp32/CHIRP-AUDIT.vi.md) · [Cách tổng hợp đợt mở rộng](../final-acceptance/phase2_owner_results.py) · [Profile FP32](../../submission/stt/final-acceptance/saved-captures/fp32-reference-01/summary.json)

## 3. Giai đoạn 1 và 2 trên cùng 100 clip GigaSpeech2

### Độ chính xác và suy luận theo cặp

| Engine | SyER, edit / 3.501 âm tiết | CER, edit / 14.898 ký tự | Failed/Empty theo rubric cũ |
|---|---:|---:|---:|
| Chirp 3 | 9,68% · 339 | 7,50% · 1.117 | 0/100 |
| VietNote INT8 | 11,77% · 412 | 7,47% · 1.113 | 0/100 |
| VietNote FP32 | 10,71% · 375 | 6,42% · 956 | 0/100 |

| Chênh lệch A trừ B | Δ SyER, CI 95% (điểm phần trăm) | Δ CER, CI 95% (điểm phần trăm) |
|---|---:|---:|
| INT8 − Chirp 3 | +2,09 [−1,80; +5,40] | −0,03 [−3,84; +3,14] |
| FP32 − Chirp 3 | +1,03 [−2,77; +4,21] | −1,08 [−4,80; +1,95] |
| INT8 − FP32 | +1,06 [+0,50; +1,70] | +1,05 [+0,54; +1,69] |

Bootstrap ghép theo clip, 10.000 lượt rút lại, seed 42. Cả hai CI SyER so với Chirp 3 đều giao biên +3 điểm và giữ kết luận lịch sử **INCONCLUSIVE**. Trên clip lẻ, INT8 có nhiều lỗi âm tiết hơn FP32 ở 27 clip, ít hơn ở 9 và bằng ở 64. FP32 là biến thể VietNote ưu tiên điều tra trên host này. INT8 giảm dung lượng ba file ONNX từ 287,3 MB xuống 87,3 MB, khoảng 70%, trong khi chênh lệch p95 giữa hai biến thể trên tập hợp lệ chỉ vài mili giây. [Số liệu gốc](../../submission/stt/metrics.json) · [Số liệu ghép ba](../followup-fp32/paired-three.csv) · [Bảng bootstrap](../../submission/stt/followup-fp32/comparison.json) · [Hình độ chính xác](figures/02-original-accuracy.svg) · [Hình CI](figures/04-original-ci.svg)

### Final sớm và hiệu chỉnh latency

| Engine | p50 / p95 trên 100 clip, cách cũ (ms) | p50 / p95 trên cùng 94 clip (ms) |
|---|---:|---:|
| Chirp 3 | 1.590,4 / 1.923,6 | 1.608,1 / 1.924,7 |
| VietNote INT8 | 624,4 / 741,5 | 624,4 / 742,6 |
| VietNote FP32 | 622,7 / 736,4 | 622,7 / 740,0 |

Sáu transcript Chirp có một final đã lưu và thiếu lời phía sau, với final đến sớm hơn mốc hết clip từ 0,62 đến 9,22 giây. Code cũ chặn độ trễ âm về 0 ms. Khi đo thời gian đến transcript hoàn tất, gắn sáu ca **incomplete / latency N/A** và giữ lỗi nhận dạng trong mẫu số 100. Vì có chữ, chúng nằm ngoài bộ đếm Failed/Empty. Sau hiệu chỉnh, p50/p95 riêng Chirp 3 là **1.608/1.925 ms** trên 94 ca. Để so sánh ngang, cột cuối áp cùng mask 94 clip cho cả INT8 và FP32. Trên mẫu này FP32 giảm p95 **61,55%**, tương đương **1,185 giây**, so với Chirp 3. [Sáu ca kiểm toán](../../submission/stt/followup-fp32/chirp-truncation.csv) · [Bảng ghép ba để tính cùng 94](../followup-fp32/paired-three.csv) · [Hình latency lịch sử](figures/03-original-latency-tradeoff.svg)

Client cấp đúng số byte gồm pad, generator đi tới EOF; chuỗi transcript đã lưu khớp các final đã ghi. Replay offline nhận được final sau EOF với vòng đọc cũ. Bằng chứng này thu hẹp vị trí lỗi về phía trước thao tác ghép transcript. Telemetry lịch sử thiếu interim/speech events, dấu mốc transport đầy đủ và xác nhận xử lý phía server, nên vẫn chưa phân biệt được lớp transport SDK–dịch vụ và hành vi endpointing hoặc decoder. Trên 94 ca được chọn sau khi xem hành vi Chirp, SyER lần lượt là **6,04% / 11,93% / 10,82%** cho Chirp / INT8 / FP32, còn CER là **3,70% / 7,55% / 6,42%**. Đây là độ nhạy với chính các ca đã bị loại, có thể thiên về những clip Chirp xử lý trọn hơn. [Audit nguyên nhân](../followup-fp32/CHIRP-AUDIT.vi.md) · [Bảng ghép ba](../followup-fp32/paired-three.csv)

## 4. Giai đoạn 3 · FP32 local trên 500 clip mở rộng

Tái tổng hợp từ output nhận dạng đã lưu ở lượt fast-feed thứ nhất, theo tổng edit và tổng đơn vị tham chiếu của từng nhóm.

| Tập | Clip | SyER | CER |
|---|---:|---:|---:|
| Toàn panel | 500 | 9,98% (1.871/18.743) | 6,31% (5.036/79.860) |
| Tiếng nói thật, A + B | 400 | 9,70% (1.676/17.279) | 6,29% (4.619/73.388) |
| GigaSpeech2 TEST | 300 | 9,67% (1.040/10.754) | 5,73% (2.617/45.641) |
| ViMD TEST | 100 | 9,75% (636/6.525) | 7,22% (2.002/27.747) |
| ViMD Bắc / Trung / Nam | 34 / 33 / 33 | 7,80% / 13,65% / 8,33% | 6,16% / 9,81% / 6,04% |
| TTS sạch | 50 | 11,20% | 4,94% |
| TTS nhiễu, gồm nền tiếng người | 50 | 15,44% | 7,94% |

Có 0/500 output rỗng hoặc failed theo bản tổng hợp local. Trên 400 clip thật, **24/400** output cần nghe thêm để tách lỗi từ vựng với thiếu đoạn. Chênh lệch theo vùng là mô tả của mẫu quan sát, với cỡ mẫu 33–34 clip và phụ thuộc người nói, chương trình hoặc nguồn. Bảng này mô tả FP32 trên toàn bộ 500 clip. Bảng đối chiếu trực tiếp bên dưới dùng kết quả Chirp 3 bổ sung trên đúng các clip thật. Giá trị Chirp 3 lịch sử vẫn thuộc một tập riêng. [Output chấm theo clip](../final-acceptance/.local-preflight/owner-local-scoring/per-sample.json) · [Tổng hợp FP32 local](../final-acceptance/.local-preflight/owner-local-scoring/summary.json) · [Hình tiếng nói thật](figures/05-extended-real.svg)

Ba lượt warm fast-feed trên cùng 500 clip cho RTF **0,1736 / 0,2620 / 0,2375**. Lấy median compute-active theo từng clip rồi cộng cho RTF gộp **0,2093** trên 4.992,23 giây audio nguồn; p50/p95 RTF theo clip **0,2082 / 0,3351**. Cấu hình tham chiếu là một stream CPU, hai luồng inference trên Intel Core i5-13500H. Peak working set **651 MiB** được báo riêng khi thực thi. Profile đã đối chiếu thiếu log lấy mẫu RAM để xác minh độc lập giá trị này. Chưa đo tỷ lệ sử dụng CPU hay tải đồng thời và chưa có kết luận tài nguyên triển khai. [Profile RTF](../../submission/stt/final-acceptance/saved-captures/fp32-reference-01/summary.json) · [Đối soát độc lập](../final-acceptance/review-12-final-preflight.md) · [Hình tài nguyên](figures/08-local-resources.svg)

### So sánh nhận dạng có ghép cặp trên tiếng nói thật mở rộng

Trên **400 cặp tiếng nói thật mở rộng**, SyER của Chirp 3 là **7,41%**, của FP32 là **9,70%**. CER lần lượt là **5,36%** và **6,29%**. SyER FP32 trừ Chirp 3 là **+2,29 điểm phần trăm** (CI 95% **+1,47 đến +3,09**). CER FP32 trừ Chirp 3 là **+0,93 điểm phần trăm** (CI 90% **+0,35 đến +1,49**).

| Tập | Cặp hợp lệ | SyER Chirp 3 | SyER FP32 | CER Chirp 3 | CER FP32 |
|---|---:|---:|---:|---:|---:|
| Gộp | 400 | 7,41% | 9,70% | 5,36% | 6,29% |
| GigaSpeech2 | 300 | 6,40% | 9,67% | 4,27% | 5,73% |
| ViMD | 100 | 9,09% | 9,75% | 7,15% | 7,22% |
| ViMD Bắc | 34 | 6,23% | 7,80% | 5,22% | 6,16% |
| ViMD Trung | 33 | 11,73% | 13,65% | 8,99% | 9,81% |
| ViMD Nam | 33 | 9,89% | 8,33% | 7,68% | 6,04% |

Khoảng tin cậy giữ nguyên phân tầng và nhóm nguồn đã khóa. Nhóm GigaSpeech2 dựa trên mã đóng gói, chưa được xác minh thành nhóm nguồn ghi âm. Chỉ diễn giải các khoảng này có điều kiện theo cách phân nhóm đó. Đầu ra FP32 của 400 đoạn được lấy từ lần chạy local nạp audio nhanh đã lưu. Trong 85 đoạn tổng hợp có cả hai chế độ cấp audio, transcript FP32 trùng giữa hai chế độ trên cả 85 đoạn. Mốc thời gian của lần chạy nhanh chưa đủ điều kiện đối chiếu p95 với Chirp 3 streaming. Dữ liệu mới hỗ trợ so sánh nhận dạng theo cùng âm thanh và tham chiếu. Chirp 3 có **382** đoạn tiếng nói thật đủ điều kiện timing, p50/p95 riêng là **1.782 / 2.298 ms**.

[Số liệu và điều kiện chấm](../../submission/stt/final-acceptance/saved-captures/owner-real-speech-01/summary.json) · [Trace Chirp 3 từng lượt](../final-acceptance/.local-preflight/owner-real-speech-01/attempts.raw.jsonl) · [Kết quả ghép theo đoạn](../final-acceptance/.local-preflight/owner-real-speech-01/per-sample-pairs.jsonl) · [Xác nhận của chủ dự án](../final-acceptance/OWNER-ATTESTATION-REAL-SPEECH.md) · [Chi tiết phân tích bổ sung](REAL-SPEECH-PAIRED-FINAL.vi.md) · [Hình tiếng nói thật](figures/09-real-paired-accuracy.svg)

## 5. Giai đoạn 3 · So sánh có pacing trên 85 cặp TTS

| Điều kiện | Clip mỗi arm | Chirp 3 SyER / CER | FP32 SyER / CER |
|---|---:|---:|---:|
| Toàn bộ | 85 | 6,48% / 3,08% | 13,37% / 6,56% |
| Sạch | 50 | 6,42% / 2,97% | 11,20% / 4,94% |
| Nhiễu môi trường | 35 | 6,57% / 3,24% | 16,53% / 8,91% |

Trên 85 cặp, bootstrap ghép theo **50 câu nguồn**, 20.000 lượt, seed 8108, giữ phiên bản clean/noisy của một câu trong cùng cụm. Δ FP32 − Chirp 3 đạt **+6,89 điểm SyER** (CI 95% **[+4,54; +9,44]**) và **+3,48 điểm CER** (**[+1,92; +5,17]**). Cả hai CI mô tả trên TTS với lời dự kiến. Chúng không thay thế phép kiểm +3 điểm SyER hoặc +1 điểm CER trên R. Hai arm có 0/85 failed/empty, 0/85 thiếu đoạn rõ theo sàng lọc và 2/85 cờ chưa xác minh mỗi arm. [Tổng hợp cặp và CI](../../submission/stt/final-acceptance/saved-captures/owner-scoped-01/summary.json) · [Hình độ bền trước nhiễu](figures/06-synthetic-robustness.svg)

### Độ bền trước nhiễu

So trên đúng **35 câu có đủ clean và noisy**, FP32 đi từ **11,55% đến 16,53%** SyER và từ **4,90% đến 8,91%** CER. Chirp đi từ **7,57% đến 6,57%** SyER và từ **3,19% đến 3,24%** CER. Mức SyER giảm nhẹ của Chirp là quan sát trên mẫu nhỏ. Nó chưa xác định tác động cải thiện của nhiễu ngoài tập đó. Tập nhiễu gồm giao thông **15** clip, nền trong nhà **10**, gió **5** và trong xe **5**. Theo SNR, 20/10/5 dB có **14/14/7** clip. Ở 5 dB, SyER là **10,53%** với Chirp và **23,16%** với FP32. Các mức SNR và loại ồn dùng các clip khác nhau; số nhỏ và thiếu 15 clip nền tiếng người làm hạn chế suy rộng. [Dữ liệu từng điều kiện](../../submission/stt/final-acceptance/saved-captures/owner-scoped-01/summary.json) · [Biểu đồ SNR và loại ồn](figures/06-synthetic-robustness.svg)

### Thực thể và độ trễ

| Chỉ số | Chirp 3 | VietNote FP32 |
|---|---:|---:|
| Địa chỉ khớp chính xác | 28/34 · 82,35% | 17/34 · 50,00% |
| Thực thể thiết yếu đúng | 60/85 · 70,59% | 38/85 · 44,71% |
| Trường số/mã đúng | 6/14 · 42,86% | 4/14 · 28,57% |
| p50 / p95 theo từng arm, mỗi arm 83 ca (ms) | 1.593 / 1.728 | 777 / 1.250 |
| p50 / p95 trên cùng 81 ca (ms) | 1.593 / 1.728 | 779 / 1.250 |

Mỗi engine có **83/85** clip đủ điều kiện latency. Hai ca nội dung chưa phân loại của mỗi engine nằm ở bốn ID khác nhau, nên phép so sánh chung còn **81/85**. Cả bốn ID vẫn được tính trong SyER, CER và các chỉ số thực thể tương ứng. Trên **81/85** cặp cùng đủ điều kiện, FP32 rút ngắn p95 **27,69%**, khoảng 479 ms. Đây là chênh lệch thời gian hoàn tất stream theo VAD. Tỷ lệ đúng địa chỉ yêu cầu phiên âm đủ các trường địa chỉ và vai trò. Số/mã dùng mẫu số trường đã gắn nhãn. Chirp cao hơn FP32 **32,35 điểm** về địa chỉ và **25,88 điểm** về thực thể thiết yếu trong mẫu gộp. Sáu ca final thiếu đuôi trong lịch sử và các cờ ở đợt mở rộng được báo riêng theo rubric từng giai đoạn. [Tổng hợp latency và thực thể](../../submission/stt/final-acceptance/saved-captures/owner-scoped-01/summary.json) · [Hình thực thể và latency](figures/07-synthetic-entities-latency.svg)

Một ví dụ cho thấy vì sao lỗi tổng quát cần đi cùng lỗi trường nghiệp vụ. Trong `syn-34/noisy`, FP32 bỏ toàn bộ số tiền trước chữ “đồng”, còn Chirp 3 giữ giá trị 132.000 đồng. Trong `syn-35/noisy`, Chirp 3 giữ mã 0720 dù phiên âm sai một từ khác, còn FP32 mất mã. Đây là câu tổng hợp với giá trị giả và lời dự kiến làm tham chiếu. [Các ví dụ gốc](../final-acceptance/REPORT-FINAL.vi.md#ví-dụ-lỗi-trên-audio-tổng-hợp)

## 6. Chi phí theo giai đoạn

| Giai đoạn | Phạm vi tính | Ước tính cơ sở |
|---|---|---:|
| 1 · INT8 và Chirp 3 | 100 lượt Chirp 3, 1.021 giây-kênh. Năm lượt smoke nằm trong 100 lượt và chiếm 55 giây-kênh. | USD 0,2723 |
| 2 · Follow-up FP32 | Dùng lại đầu ra Chirp 3 của giai đoạn 1. FP32 chạy local, với 0 lượt Google tăng thêm. | USD 0,0000 |
| 3 · Mở rộng | 5.523 giây-kênh gồm 85 cặp tổng hợp, smoke và 400 lượt tiếng nói thật bổ sung. | USD 1,4728 |
| Cộng | Ước tính cơ sở hai đợt Google. | USD 1,7451 |

Các giá trị trên là ước tính theo đồng hồ audio và đơn giá. Hóa đơn chưa được đối soát. Phần 85 cặp tổng hợp và smoke chiếm USD 0,1128 trong tổng giai đoạn mở rộng. Lượt bổ sung dùng 5.100 giây-kênh tính theo kế hoạch và đơn giá cơ sở, ước tính **USD 1,3600**. Tổng giai đoạn mở rộng **USD 1,4728** cơ sở, trong cận dự trù **USD 1,9646**, với trần **USD 2**. Nếu cộng cả giai đoạn 1 riêng, tiền cơ sở đã ghi ước tính **USD 1,7451**. Chưa đối soát hóa đơn. Chi phí CPU local và chi phí cho một booking hoàn tất chưa được đo. [Dự toán lịch sử](../../submission/stt/METHOD.md) · [Scope và dự toán mở rộng](../final-acceptance/.local-preflight/owner-scoped-01/scope.json) · [Sổ giữ chỗ gốc](../final-acceptance/.local-preflight/google-live.sqlite)

## 7. Giới hạn và quyết định

- **Đối chiếu tiếng nói thật bổ sung sử dụng FP32 đã lưu.** Có cặp để so độ chính xác, nhưng FP32 trên tập này nạp audio nhanh. Hai phép p95 ghép cặp trên tập thật và độ tin cậy theo rubric cặp chính vẫn còn thiếu bằng chứng. Các cận SyER và CER dùng phân nhóm nguồn chưa xác minh.
- **Chất lượng tham chiếu và phân cụm.** Faster-Whisper đối chiếu 50 TTS sạch cho 5 câu khớp sau chuẩn hóa và 45 câu có khác biệt cần kiểm. Cận cho các gate địa chỉ và thực thể phải kiểm riêng trên sạch/nhiễu theo biên suy giảm +3 điểm. Phép đo rút gọn dùng lời dự kiến và thiếu nền tiếng người. CI TTS theo câu gốc có thể chưa bao quát phụ thuộc do cùng giọng và nguồn nhiễu. ViMD có người nói lặp, còn GigaSpeech2 thiếu thông tin nguồn bản ghi để kiểm soát trọn vẹn phụ thuộc. Thiết bị cuộc gọi và tải thực của GSM-08 cũng nằm ngoài cấu hình đã đo.
- **Quyết định.** Giữ Chirp 3 làm cấu hình hiện hành vì kết quả hiện có cho thấy lợi thế về độ chính xác và giữ thực thể trong phạm vi đã đối chiếu. Giữ FP32 làm biến thể VietNote để phân tích hiệu năng local và lỗi theo điều kiện. **INCONCLUSIVE** là kết quả chính thức đối với việc thay thế STT. [Amendment-01](../../submission/stt/final-acceptance/AMENDMENT-01.md) · [Báo cáo mở rộng](../final-acceptance/REPORT-FINAL.vi.md) · [Phạm vi và dự toán đã dùng](../final-acceptance/.local-preflight/owner-scoped-01/scope.json)

## Phase 4 · ChunkFormer RNNT Large

ChunkFormer RNNT Large FP32 chạy offline trên đủ **600 đoạn** với SyER **11,35%** và CER **7,68%**. Trên 400 đoạn tiếng nói thật bổ sung, SyER là **11,61%** so với **7,41%** của Chirp 3. RTF offline gộp là **0,1377**. Đường thực thi của Large đọc trọn tệp nên chưa có bằng chứng về tốc độ phản hồi streaming để thay engine hiện tại.

Trên 400 đoạn thật, ChunkFormer có SyER 11,61%, cao hơn 9,70% của VietNote FP32. Trên 85 đoạn tổng hợp chung, ChunkFormer đạt 9,48%, tốt hơn VietNote FP32 (13,37%) và vẫn nhiều lỗi hơn Chirp 3 (6,48%). Vì vậy lợi ích của Large hiện nằm ở xử lý offline và kết quả trên tập tổng hợp, chưa đủ để chọn Large cho luồng thoại đặt xe.

[Phân tích và bằng chứng Phase 4](../../submission/stt/chunkformer-benchmark/REPORT.vi.md) · [Độ chính xác trên từng tập](figures/11-chunkformer-real-accuracy.svg) · [Nhiễu và thực thể](figures/12-chunkformer-noise-entities.svg) · [Chi phí xử lý offline](figures/13-chunkformer-offline-cost.svg) · [Phân bố thời gian và tài nguyên](figures/14-chunkformer-offline-profile.svg)

<!-- hardware-scaling:start -->
## Phase 5 · Mở rộng phần cứng CPU

VietNote FP32 chạy được một stream trên C4 8 vCPU với RTF 0,0555. Trên 16 vCPU, p95 tính toán giảm 23,11%, còn p95 hoàn tất streaming giảm 1,20%. p95 decode offline của ChunkFormer Large giảm 23,22%. Trên 49 đoạn có timing ghép cặp từ Singapore, p95 hoàn tất của VietNote trên 16 vCPU là 690 ms và Chirp 3 là 2.243 ms. Giữ Chirp 3 cho GSM-08. VietNote là ứng viên local streaming. ChunkFormer Large là ứng viên xử lý offline.

| Cấu hình VietNote | Cặp đủ timing | VietNote p50 / p95 (ms) | Chirp 3 từ C4 16 vCPU p50 / p95 (ms) | p95 VietNote ngắn hơn |
|---|---:|---:|---:|---:|
| 8 vCPU | 49 | 661 / 698 | 1.587 / 2.243 | 68,88% |
| 16 vCPU | 49 | 661 / 690 | 1.587 / 2.243 | 69,26% |

[Báo cáo phần cứng](../hardware-scaling/HARDWARE-SCALING-REPORT.vi.md) · [Số luồng và p95](../hardware-scaling/figures/01-thread-scaling.svg) · [Laptop và C4](../hardware-scaling/figures/02-laptop-c4-compute.svg) · [Phân bố latency](../hardware-scaling/figures/03-streaming-common.svg)
<!-- hardware-scaling:end -->

<!-- pipecat-validation:start -->
## Phase 6 · Kiểm chứng độc lập bằng Pipecat

Trên 36 cặp Pipecat ghi được TTFS, p95 quan sát là 200 ms cho VietNote và 2.156 ms cho Chirp 3. VietNote chạm sàn 200 ms của VAD. Cửa sổ đo bỏ sót 11 clip Chirp có final đến muộn, nên p95 này chỉ mô tả các clip có số đo. Thứ hạng độ trễ trên các cặp quan sát được cùng chiều với benchmark C4. Sau chuẩn hóa, VietNote trùng transcript C4 ở 2/50 đoạn, Chirp 3 trùng 33/50 và ChunkFormer trùng 15/50. Pipecat thu được 48/50 transcript Chirp 3. SyER trong Pipecat lần lượt là 23,71% với VietNote khi adapter reset stream ở mỗi ngắt VAD, 9,76% với Chirp 3 và 11,14% với ChunkFormer ở chế độ gom đoạn rồi decode offline.

| Giao thức | Model | Mẫu đủ timing | p50 / p95 (ms) |
|---|---|---|---|
| Pipecat TTFS | VietNote FP32 | 36 | 200 / 200 |
| Pipecat TTFS | Chirp 3 | 36 | 1.727 / 2.156 |
| C4 finalization | VietNote FP32 | 49 | 661 / 698 |
| C4 finalization | Chirp 3 | 49 | 1.587 / 2.243 |

[Báo cáo Pipecat](../pipecat-validation/PIPECAT-VALIDATION-REPORT.vi.md) · [So sánh từng đoạn](../pipecat-validation/CROSS-HARNESS-COMPARISON.csv)
<!-- pipecat-validation:end -->

<!-- pipecat-final-validation:start -->
## Đối chiếu cuối cùng sau hiệu chỉnh Pipecat

Trên cùng 50 đoạn, SyER VietNote đạt 11,37% khi giữ một stream suốt clip. Hai mốc trước đó là 23,71% ở Pipecat ban đầu và 8,96% ở C4. Chirp 3 đạt 8,50% sau khi đóng chiều gửi và đọc hết phản hồi, so với 9,76% ở Pipecat ban đầu và 7,75% ở C4. TTFS native của Chirp 3 có 45/50 số đo hợp lệ. Trên 50 cặp đủ điều kiện, p95 từ marker cuối clip đến khi hoàn tất là 0,65 ms với VietNote và 2.478,7 ms với Chirp 3. Đây là thời gian còn lại của hai quy trình. Audio đã phát xong và lượng đệm trước marker khác nhau.

[Báo cáo đối chiếu](../pipecat-validation/final-validation/FINAL-CROSS-HARNESS-REPORT.vi.md) · [CSV từng đoạn](../pipecat-validation/final-validation/FINAL-CROSS-HARNESS-COMPARISON.csv)
<!-- pipecat-final-validation:end -->

## 8. Hướng đánh giá trong tương lai

Nếu GSM-08 mở một đợt đánh giá riêng, ưu tiên các câu đặt xe nói thật có quyền sử dụng cho cả hai engine, với tham chiếu được nghe xác minh cho số nhà, tên riêng, cổng và mã chuyến. Giữ cùng một panel ghép cặp, ghi rõ mẫu số theo vùng và điều kiện nhiễu, đồng thời lưu đủ sự kiện cấp audio, endpoint, final và kết thúc stream để kiểm các trường hợp bị thiếu lời.

Trước khi xem xét triển khai FP32, đo thêm tài nguyên theo tải cuộc gọi thực, có log CPU và RAM, và xác minh riêng điều kiện sử dụng mô hình. Các bước đó là hướng cho một đợt đánh giá sau và nằm ngoài benchmark đã đóng. [Biên bản đóng](BENCHMARK-CLOSURE.md)

## 9. Bằng chứng bàn giao

Bộ hợp nhất dùng các kết quả đã lưu và không tạo transcript mới. Hình publication-style có bản SVG, PDF và PNG. Bảng tổng hợp cung cấp số đếm, mẫu số, khoảng tin cậy và định nghĩa latency để nối mỗi con số với artifact nguồn. Log riêng chứa transcript và dữ liệu từng clip tiếp tục nằm trong thư mục thực nghiệm. [Tóm tắt điều hành](../../submission/stt/consolidated/EXECUTIVE-SUMMARY.vi.md) · [Nội dung trình bày](PRESENTATION-KEY-FINDINGS.md) · [Biên bản đóng benchmark](BENCHMARK-CLOSURE.md) · [Nguồn số liệu hình](figure-data.json) · [Chỉ mục](ARTIFACT-INDEX.md) · [Tái lập offline](REPRODUCIBILITY.md) · [Review độc lập cuối](../../submission/stt/consolidated/FINAL-INDEPENDENT-REVIEW.md)
