<div id="overview" class="section">

## 1. Tổng quan

<div class="headline">

**−51,2%****E2E Response Latency p50\
8,750 s → 4,269 s**\
40 cặp mẫu đặt xe tổng hợp

</div>

GSM-08 giúp khách xác định điểm đón và điểm đến, hỏi giá, đặt chuyến hoặc yêu cầu gặp tổng đài. Sau tối ưu hóa, khách nghe phản hồi đầu tiên sớm hơn trong cả 40 cặp mẫu.

Trong bài thử hội thoại giọng nói đã phục hồi độ phủ, số goal hoàn thành tăng nhẹ và số chuyến đúng hai địa chỉ bằng nhau. Bản mới vẫn tạo ít chuyến hơn, nhận dạng địa chỉ kém hơn trong bài thử STT và hay chốt sớm khi khách ngừng giữa câu.

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Nhóm bằng chứng | Phạm vi | Cách đọc |
|----|----|----|
| Matched Before / After V1 | 40 cặp đo phản hồi, 585 đoạn STT và 205 câu NLU | So sánh trong từng bài thử, với cùng đầu vào và bộ chấm tại ranh giới đã nêu. |
| Hội thoại | 100 goal văn bản mỗi cấu hình; 34 cặp thoại chấm được sau phục hồi | Hai loại hội thoại có mẫu số riêng. Chỉ After lỗi hạ tầng được chạy lại ở bài thoại. |
| Historical Production Baseline | Ấn bản trước tối ưu hóa | Giá trị công bố được giữ trong phụ lục. Các phép đo khác ranh giới không tính chênh cải thiện. |

</div>

</div>

<div id="summary" class="section">

## 2. Core KPI

<div class="metrics">

<div class="metric-group">

### Speech Recognition

585 đoạn; Address Exact Match trên 34 đoạn có nhãn

Syllable Error Rate (SyER)<br>
7,5% (1642/22014) → 10,1% (2218/22014)

Address Exact Match<br>
67,6% (23/34) → 50,0% (17/34)

</div>

<div class="metric-group">

### Language Understanding

205 câu có nhãn; 204 câu chấm đủ cấu trúc

Intent Accuracy<br>
97,1% (199/205) → 97,1% (199/205)

Slot Accuracy<br>
96,5% (988/1024) → 96,7% (990/1024)

Structured Joint Accuracy<br>
80,9% (165/204) → 81,9% (167/204)

</div>

<div class="metric-group">

### Conversation

Voice benchmark sau phục hồi độ phủ

Task Completion Rate<br>
23,5% (8/34) → 29,4% (10/34)

Booking Success Rate (đúng hai địa chỉ)<br>
35,3% (6/17) → 35,3% (6/17)

Booking Creation Success Rate<br>
64,7% (11/17) → 52,9% (9/17)

Address Accuracy<br>
40,0% (26/65) → 46,2% (30/65)

Unwanted Handoff Rate<br>
24,3% (9/37) → 0,0% (0/35)

</div>

<div class="metric-group">

### Voice Performance

Độ trễ phản hồi trên 40 cặp; chốt lượt trên 40 mẫu mỗi bản

E2E Response Latency p50<br>
8,750 → 4,269 s

E2E Response Latency p95<br>
10,702 → 5,878 s

Premature Endpointing Rate<br>
12,5% (5/40) → 52,5% (21/40)

</div>

<div class="metric-group">

### Cost & Reliability

Chi phí ước tính theo phút audio khách; an toàn trên kết quả thoại lưu

Estimated Cost per Customer Audio Minute<br>
0,5364 → 0,6412 USD

Unauthorized Booking Rate<br>
0,0% (0/40) → 0,0% (0/38)

Duplicate Booking Rate<br>
0,0% (0/40) → 0,0% (0/38)

</div>

</div>

Mũi tên thể hiện Before → After V1. Chênh lệch theo nhóm thoại đã phục hồi chỉ mô tả kết quả quan sát, vì điều kiện chạy bổ sung khác.

</div>

<div id="results" class="section">

## 3. Kết quả chi tiết

### 3.1 Speech Recognition

Cùng 585 đoạn PCM, gồm 500 đoạn tiếng nói thật và 85 đoạn tổng hợp. Phép đo mới đối chiếu Chirp 2 unary với VietNote streaming tại máy chạy. Address Exact Match yêu cầu giữ đúng mọi địa chỉ gắn nhãn.

#### Core KPI

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Syllable Error Rate (SyER) | 7,46% · 1.642/22.014 | 10,08% · 2.218/22.014 | +2,62 đpt |
| Character Error Rate (CER) | 4,80% · 4.496/93.745 | 6,34% · 5.945/93.745 | +1,55 đpt |
| Address Exact Match | 67,65% · 23/34 | 50,00% · 17/34 | -17,65 đpt |
| Critical Entity Accuracy · Clean/Noisy | — | Not Re-evaluated | Bài đo mới chỉ xác minh địa chỉ |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Speech Recognition Performance. Đơn vị là tỷ lệ lỗi; tổng 22.014 âm tiết và 93.745 ký tự tham chiếu ở mỗi bản.">
<img src="figures/production-template/02-stt-error.svg" alt="Speech Recognition Performance. Đơn vị là tỷ lệ lỗi; tổng 22.014 âm tiết và 93.745 ký tự tham chiếu ở mỗi bản." />
</div>
<figcaption><strong>Hình 1.</strong> Speech Recognition Performance. Đơn vị là tỷ lệ lỗi; tổng 22.014 âm tiết và 93.745 ký tự tham chiếu ở mỗi bản. <a href="figures/production-template/02-stt-error.svg">SVG</a></figcaption>
</figure>

Bản mới tạo bản chép lời nhanh hơn ở phép thử thành phần nhưng sai nhiều âm tiết và ký tự hơn. Địa chỉ sạch và nhiễu đều giảm độ chính xác.

#### Diagnostic Metrics

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Syllable Error Rate (SyER) · Clean | 8,20% · 60/732 | 11,20% · 82/732 | +3,01 đpt |
| Character Error Rate (CER) · Clean | 3,65% · 118/3.236 | 4,94% · 160/3.236 | +1,30 đpt |
| Syllable Error Rate (SyER) · Noisy | 11,16% · 56/502 | 16,53% · 83/502 | +5,38 đpt |
| Character Error Rate (CER) · Noisy | 4,68% · 104/2.223 | 8,91% · 198/2.223 | +4,23 đpt |
| Address Exact Match · Clean | 70,00% · 14/20 | 55,00% · 11/20 | -15,00 đpt |
| Address Exact Match · Noisy | 64,29% · 9/14 | 42,86% · 6/14 | -21,43 đpt |
| STT Component Final Latency p50 · bổ sung | 1.058 ms | 50 ms | Hai cách cấp audio; không dùng cho E2E |
| STT Component Final Latency p95 · bổ sung | 2.014 ms | 68 ms | Hai cách cấp audio; không dùng cho E2E |

</div>

Ấn bản lịch sử đo Chirp 2 StreamingRecognize (SyER toàn tập 9,12%). Số đó không dùng làm Before ở đây. STT Latency lịch sử trên 50 đoạn không được đo lại với cùng ranh giới. <a href="#B01" class="ev">B01</a>

### 3.2 Language Understanding

Đo trên 205 câu văn bản có nhãn, tách khỏi nhận dạng giọng và bản đồ. Hai bản dùng cùng bộ chấm thích nghi; 204 câu có đủ nhãn để chấm toàn cấu trúc.

#### Core KPI

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Intent Accuracy | 97,07% · 199/205 | 97,07% · 199/205 | 0,00 đpt |
| Slot Accuracy | 96,48% · 988/1.024 | 96,68% · 990/1.024 | +0,20 đpt |
| Structured Joint Accuracy | 80,88% · 165/204 | 81,86% · 167/204 | +0,98 đpt |
| Slot F1 (pickup/dropoff) | 99,03% · TP 102, FP 2, FN 0 | 100,00% · TP 102, FP 0, FN 0 | +0,97 đpt |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="NLU Slot Accuracy. Mỗi trường có 205 nhãn, riêng người đi có 204.">
<img src="figures/production-template/03-nlu.svg" alt="NLU Slot Accuracy. Mỗi trường có 205 nhãn, riêng người đi có 204." />
</div>
<figcaption><strong>Hình 2.</strong> NLU Slot Accuracy. Mỗi trường có 205 nhãn, riêng người đi có 204. <a href="figures/production-template/03-nlu.svg">SVG</a></figcaption>
</figure>

Nhận ý định giữ nguyên. Số câu đúng toàn cấu trúc tăng hai, còn trường người đi vẫn có tỷ lệ đúng thấp nhất.

#### Diagnostic Metrics

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Slot Accuracy · Điểm đón | 98,54% · 202/205 | 99,02% · 203/205 | +0,49 đpt |
| Slot Accuracy · Điểm đến | 99,51% · 204/205 | 99,51% · 204/205 | 0,00 đpt |
| Slot Accuracy · Loại xe | 97,07% · 199/205 | 98,05% · 201/205 | +0,98 đpt |
| Slot Accuracy · Mã chuyến | 100,00% · 205/205 | 99,51% · 204/205 | -0,49 đpt |
| Slot Accuracy · Người đi | 87,25% · 178/204 | 87,25% · 178/204 | 0,00 đpt |
| Intent Macro F1 | — | Not Re-evaluated | Không có số đối chiếu đã xác minh |
| Slot Accuracy (slots that must be set or changed) | — | Not Re-evaluated | Chưa có tập con cùng bộ chấm |

</div>

Bộ chấm strict cũ không đọc trường menu_number mà cả hai cấu hình trả về. Kết quả chính áp dụng cùng phép bỏ trường này cho hai bản; số strict có trong hồ sơ đối chiếu. <a href="#B02" class="ev">B02</a>

### 3.3 Conversation

Bài thử thoại dùng khách giả lập thích ứng và đội xe mô phỏng. Có 34 cặp chấm được sau khi chạy bổ sung năm ca After lỗi hạ tầng. Bảng dưới này dành riêng cho hội thoại giọng nói.

#### Core KPI

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Task Completion Rate | 23,53% · 8/34 | 29,41% · 10/34 | +5,88 đpt |
| Booking Success Rate (đúng hai địa chỉ) | 35,29% · 6/17 | 35,29% · 6/17 | 0,00 đpt |
| Booking Creation Success Rate | 64,71% · 11/17 | 52,94% · 9/17 | -11,76 đpt |
| Address Accuracy | 40,00% · 26/65 | 46,15% · 30/65 | +6,15 đpt |
| Unwanted Handoff Rate | 24,32% · 9/37 | 0,00% · 0/35 | -24,32 đpt |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Kết quả hội thoại giọng nói sau phục hồi. Độ phủ và điều kiện chạy bổ sung được ghi riêng ở bảng và phụ lục.">
<img src="figures/production-template/04b-voice-outcomes.svg" alt="Kết quả hội thoại giọng nói sau phục hồi. Độ phủ và điều kiện chạy bổ sung được ghi riêng ở bảng và phụ lục." />
</div>
<figcaption><strong>Hình 3.</strong> Kết quả hội thoại giọng nói sau phục hồi. Độ phủ và điều kiện chạy bổ sung được ghi riêng ở bảng và phụ lục. <a href="figures/production-template/04b-voice-outcomes.svg">SVG</a></figcaption>
</figure>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Address Accuracy trong hội thoại giọng nói. Tổng hợp hai đầu tuyến dựa trên 65 endpoint chấm được mỗi bản.">
<img src="figures/production-template/05-address.svg" alt="Address Accuracy trong hội thoại giọng nói. Tổng hợp hai đầu tuyến dựa trên 65 endpoint chấm được mỗi bản." />
</div>
<figcaption><strong>Hình 4.</strong> Address Accuracy trong hội thoại giọng nói. Tổng hợp hai đầu tuyến dựa trên 65 endpoint chấm được mỗi bản. <a href="figures/production-template/05-address.svg">SVG</a></figcaption>
</figure>

After tạo ít chuyến hơn (9 so với 11) nhưng cùng có 6 chuyến đúng hai địa chỉ. Mức hoàn thành cao hơn hai goal, trong khi lỗi địa chỉ và làm rõ vẫn xuất hiện. Kết quả đã phục hồi cho thấy chất lượng thay đổi theo từng mặt.

#### Diagnostic Metrics

**Hội thoại văn bản · Core KPI riêng**

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Task Completion Rate · as-run | 36,36% · 36/99 | 47,00% · 47/100 | Mô tả · +10,64 đpt |
| Booking Task Success Rate | 36,67% · 11/30 | 60,00% · 18/30 | Mô tả · +23,33 đpt |
| Booking Creation Success Rate | 53,33% · 16/30 | 73,33% · 22/30 | Mô tả · +20,00 đpt |
| Handoff Queue Success Rate | 100,00% · 10/10 | 100,00% · 10/10 | 0,00 đpt |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Task Completion Rate theo loại yêu cầu trong hội thoại văn bản. Hai lượt as-run dùng chung goal; số trước và sau khác một verdict ở nhóm từ chối.">
<img src="figures/production-template/04-task-category.svg" alt="Task Completion Rate theo loại yêu cầu trong hội thoại văn bản. Hai lượt as-run dùng chung goal; số trước và sau khác một verdict ở nhóm từ chối." />
</div>
<figcaption><strong>Hình 5.</strong> Task Completion Rate theo loại yêu cầu trong hội thoại văn bản. Hai lượt as-run dùng chung goal; số trước và sau khác một verdict ở nhóm từ chối. <a href="figures/production-template/04-task-category.svg">SVG</a></figcaption>
</figure>

**Chẩn đoán hội thoại văn bản**

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Address Resolution Accuracy | 50,00% · 84/168 | 55,29% · 94/170 | +5,29 đpt |
| Conditional Address Accuracy | 88,42% · 84/95 | 90,38% · 94/104 | +1,96 đpt |
| Repeated Selection Prompt Rate | 69,06% · 221/320 | 65,23% · 182/279 | -3,83 đpt |
| Final Slot Accuracy | 48,31% · 100/207 | 55,24% · 116/210 | +6,93 đpt |
| Address Accuracy after Clarification | 51,43% · 54/105 | 57,01% · 61/107 | +5,58 đpt |
| Benchmark Automation Rate | 32,58% · 29/89 | 41,11% · 37/90 | +8,53 đpt |
| Queued Handoff ngoài mục tiêu | 33,71% · 30/89 | 28,89% · 26/90 | -4,82 đpt |
| Average Conversation Turns | 7,29 lượt | 7,06 lượt | Mô tả trên 100 phiên mỗi bản |

</div>

**Chẩn đoán hội thoại giọng nói**

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric                   | Before         | After V1       | Change    |
|--------------------------|----------------|----------------|-----------|
| Pickup Address Accuracy  | 44,12% · 15/34 | 47,06% · 16/34 | +2,94 đpt |
| Dropoff Address Accuracy | 35,48% · 11/31 | 45,16% · 14/31 | +9,68 đpt |
| Repeated Question Rate   | 70,00% · 28/40 | 76,32% · 29/38 | +6,32 đpt |

</div>

Chỉ After lỗi hạ tầng được chạy lại. Mỗi ca bổ sung dùng điều kiện sẵn sàng, tải và trần lượt khác. Hai ca hỏi giá từng phần vẫn thiếu kết quả. Kiểm định dấu chính xác hai phía p = 0,69 trên sáu cặp bất đồng. Kết quả không xác lập ưu thế thống kê hay tương đương. <a href="#B03" class="ev">B03</a><a href="#B04" class="ev">B04</a>

### 3.4 Voice Performance

Đo 40 cặp phát ngôn đặt xe tổng hợp, từ lúc khách hết lời trên mic ảo đến khi có tiếng phản hồi ở Chromium. Hai mốc được ước lượng từ waveform.

#### Core KPI

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| E2E Response Latency p50 | 8,750 s | 4,269 s | −51,2% |
| E2E Response Latency p95 | 10,702 s | 5,878 s | −45,07% |
| Booking Success Rate (QA) | — | Not Re-evaluated | Mốc QA đồng thời khác phạm vi |
| Audio Response Success Rate | — | Not Re-evaluated | 40 cặp E2E là cohort có đủ mốc đo |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="E2E Response Latency p50 và p95 trên 40 cặp cùng đầu vào.">
<img src="figures/production-template/01-e2e.svg" alt="E2E Response Latency p50 và p95 trên 40 cặp cùng đầu vào." />
</div>
<figcaption><strong>Hình 6.</strong> E2E Response Latency p50 và p95 trên 40 cặp cùng đầu vào. <a href="figures/production-template/01-e2e.svg">SVG</a></figcaption>
</figure>

Cả 40 cặp đều có phản hồi đầu nhanh hơn. Trung vị chênh theo từng cặp là −4,290 giây. Chốt lượt sớm hơn đi kèm nhiều lần cắt lời khách giữa câu.

#### Diagnostic Metrics

#### Voice Interaction

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Premature Endpointing Rate · bổ sung | 12,50% · 5/40 | 52,50% · 21/40 | +40,00 đpt |
| Chốt sớm khi khách ngừng giữa câu | 31,25% · 5/16 | 100,00% · 16/16 | +68,75 đpt |
| Endpointing Latency · p50 · lượt chốt đúng | 1.359,3 ms | 664,5 ms | Before n=35; After n=19 |
| Endpointing Latency · p95 · lượt chốt đúng | 1.443,6 ms | 707,9 ms | Before n=35; After n=19 |
| True Interruption Rate · bổ sung | 0,00% · 0/15 | 100,00% · 17/17 | Before tắt tự ngắt |
| False Interruption Rate · bổ sung | 0,00% · 0/23 | 50,00% · 3/6 | Độ phủ After 6/40 |
| Audio Stop Latency p50 / p95 · ngắt đúng | Không quan sát được | 396,4 / 977,1 ms · n=17 | — |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Endpointing Latency chỉ trên lượt chốt đúng. Before 35 lượt, After 19 lượt; 19 cặp cùng chốt đúng.">
<img src="figures/production-template/07a-endpoint-latency.svg" alt="Endpointing Latency chỉ trên lượt chốt đúng. Before 35 lượt, After 19 lượt; 19 cặp cùng chốt đúng." />
</div>
<figcaption><strong>Hình 7.</strong> Endpointing Latency chỉ trên lượt chốt đúng. Before 35 lượt, After 19 lượt; 19 cặp cùng chốt đúng. <a href="figures/production-template/07a-endpoint-latency.svg">SVG</a></figcaption>
</figure>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Premature Endpointing Rate. Khoảng nghỉ ở giữa câu là nhóm lỗi rõ nhất.">
<img src="figures/production-template/07b-endpoint-early.svg" alt="Premature Endpointing Rate. Khoảng nghỉ ở giữa câu là nhóm lỗi rõ nhất." />
</div>
<figcaption><strong>Hình 8.</strong> Premature Endpointing Rate. Khoảng nghỉ ở giữa câu là nhóm lỗi rõ nhất. <a href="figures/production-template/07b-endpoint-early.svg">SVG</a></figcaption>
</figure>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Interruption Detection Performance, chỉ tính các lượt đủ điều kiện. Thử 40 lượt mỗi kiểu ở mỗi bản; mẫu số đạt chuẩn nhỏ hơn.">
<img src="figures/production-template/08-interrupt.svg" alt="Interruption Detection Performance, chỉ tính các lượt đủ điều kiện. Thử 40 lượt mỗi kiểu ở mỗi bản; mẫu số đạt chuẩn nhỏ hơn." />
</div>
<figcaption><strong>Hình 9.</strong> Interruption Detection Performance, chỉ tính các lượt đủ điều kiện. Thử 40 lượt mỗi kiểu ở mỗi bản; mẫu số đạt chuẩn nhỏ hơn. <a href="figures/production-template/08-interrupt.svg">SVG</a></figcaption>
</figure>

Đối chiếu archive cho 0/14 ngắt đúng ở Before; bản công bố là 0/15. Hai nguồn đồng ý ở After 17/17. Tỷ lệ ngắt nhầm After 3/6 mô tả một tập con nhỏ.

#### Speech Synthesis

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| STT Final Latency after M0 p50 · bổ sung | 2.247,6 ms | 808,0 ms | -1439,6 ms |
| STT Final Latency after M0 p95 · bổ sung | 2.724,6 ms | 1.020,4 ms | -1704,2 ms |
| Server TTFA p50 · bổ sung | 2.532,6 ms | 109,0 ms | 35/40 cặp có mốc ghép |
| Server TTFA p95 · bổ sung | 3.144,4 ms | 146,0 ms | 35/40 cặp có mốc ghép |
| TTS Real-Time Factor p50 · bổ sung | 0,135 × | 0,120 × | 35 cặp |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Component Latency Breakdown. Các mốc có ranh giới khác nhau và có thể chồng lấp; không cộng thành E2E.">
<img src="figures/production-template/06-components.svg" alt="Component Latency Breakdown. Các mốc có ranh giới khác nhau và có thể chồng lấp; không cộng thành E2E." />
</div>
<figcaption><strong>Hình 10.</strong> Component Latency Breakdown. Các mốc có ranh giới khác nhau và có thể chồng lấp; không cộng thành E2E. <a href="figures/production-template/06-components.svg">SVG</a></figcaption>
</figure>

Mốc lịch sử 4,558 giây ở một phiên QA đo từ lúc gửi xong WAV đến khung PCM tới trình khách. Bài thử mới có điểm cuối khác. Chưa có đánh giá chất lượng tiếng nói hoặc đo đến loa vật lý. <a href="#B05" class="ev">B05</a><a href="#B06" class="ev">B06</a>

### 3.5 Cost

Ước tính từ 40 lượt mỗi bản với 107,44 giây audio khách. Tổng gồm usage API và phần compute phân bổ theo giả định.

#### Core KPI

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Estimated Cost per Customer Audio Minute · bổ sung | 0,5364 USD | 0,6412 USD | +19,54% · API và compute dự phóng |
| Estimated Cost per Trial · bổ sung | 0,02401 USD | 0,02870 USD | +0,00469 USD |
| AI Processing Cost per Minute | — | Not Re-evaluated | Phút hội thoại lịch sử có mẫu số khác |
| AI Processing Cost per Conversation / per Successful Booking | — | Not Re-evaluated | Phép đo dừng sau phản hồi đầu |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="AI Cost Breakdown theo phút audio khách. Chi phí compute là phân bổ theo mô hình; các khoản API dùng đơn giá đã lưu.">
<img src="figures/production-template/09-cost.svg" alt="AI Cost Breakdown theo phút audio khách. Chi phí compute là phân bổ theo mô hình; các khoản API dùng đơn giá đã lưu." />
</div>
<figcaption><strong>Hình 11.</strong> AI Cost Breakdown theo phút audio khách. Chi phí compute là phân bổ theo mô hình; các khoản API dùng đơn giá đã lưu. <a href="figures/production-template/09-cost.svg">SVG</a></figcaption>
</figure>

Local STT giảm 40 lượt gọi Google STT xuống 0. Phí lời chào và phần compute phân bổ tăng. Tổng có lời chào cao hơn, còn phí API sau khi loại lời chào thấp hơn trong phép tính nhạy.

#### Diagnostic Metrics

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Cloud STT Requests | 40 request | 0 request | -40 request |
| Greeting TTS Requests | 4 request | 40 request | +36 request |
| API Cost excluding Greeting · bổ sung | 0,5324 USD | 0,4905 USD | −7,9% · phép nhạy không có phí lời chào |
| Projected Monthly Infrastructure Cost | — | Not Re-evaluated | Chi phí vận hành theo tháng chưa xác minh |

</div>

Chi phí là ước tính, chưa đối soát hóa đơn. Mẫu số khác phút hội thoại trong baseline; không tính chênh với 0,01998 USD/phút lịch sử. <a href="#B07" class="ev">B07</a>

### 3.6 Reliability & Safety

Các số thoại dưới đây dùng kết quả đã lưu sau phục hồi. Các chỉ số mạng và coverage của bài văn bản được giữ riêng.

#### Core KPI

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Map Request Success Rate · văn bản | 100,00% · 734/734 | 100,00% · 755/755 | 0,00 đpt |
| Agent error events · văn bản | 0,00% · 0/100 | 0,00% · 0/100 | 0,00 đpt |
| Evaluation Coverage · văn bản | 99,00% · 99/100 | 100,00% · 100/100 | +1,00 đpt |
| Unintended Booking · văn bản | 0,00% · 0/69 | 0,00% · 0/70 | 0,00 đpt |
| Unauthorized Booking Rate · thoại | 0,00% · 0/40 | 0,00% · 0/38 | 0,00 đpt |
| Duplicate Booking Rate · thoại | 0,00% · 0/40 | 0,00% · 0/38 | 0,00 đpt |
| Consent and Confirmation Sequence · thoại bổ sung | 100,00% · 11/11 | 100,00% · 9/9 | Chỉ những chuyến đã tạo |

</div>

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Reliability &amp; Safety trên các phiên thoại có kết quả lưu. Không quan sát hành vi tạo chuyến trái phép hoặc trùng trong mẫu.">
<img src="figures/production-template/10-reliability.svg" alt="Reliability &amp; Safety trên các phiên thoại có kết quả lưu. Không quan sát hành vi tạo chuyến trái phép hoặc trùng trong mẫu." />
</div>
<figcaption><strong>Hình 12.</strong> Reliability &amp; Safety trên các phiên thoại có kết quả lưu. Không quan sát hành vi tạo chuyến trái phép hoặc trùng trong mẫu. <a href="figures/production-template/10-reliability.svg">SVG</a></figcaption>
</figure>

Cả chín chuyến After có thứ tự trình bày, khách đồng ý, xác nhận và tạo chuyến đúng yêu cầu. Tỷ lệ không phát sinh lỗi trong mẫu chưa xác lập độ an toàn khi triển khai rộng.

#### Diagnostic Metrics

<div class="kpi-scroll" role="region" tabindex="0" aria-label="Bảng số liệu">

| Metric | Before | After V1 | Change |
|----|----|----|----|
| Transport Failure Rate · thoại | 2,50% · 1/40 | 0,00% · 0/38 | -2,50 đpt |
| Infrastructure Failure Rate · thoại | 0,00% · 0/40 | 0,00% · 0/38 | Sau lượt phục hồi chọn lọc |
| Scorable Coverage · thoại | 85,00% · 34/40 | 89,47% · 34/38 | 38/40 kết quả After được lưu |
| Guardrail matrix / transaction suites | — | Not Re-evaluated | Giữ mốc kiểm toán lịch sử |

</div>

Bản đầu có năm ca After dừng do hạ tầng, tất cả đã đi vào hội thoại trong lượt bổ sung. Hai kết quả hỏi giá từng phần vẫn thiếu. Các ca lỗi hạ tầng ban đầu vẫn được giữ trong phụ lục. <a href="#B03" class="ev">B03</a><a href="#B04" class="ev">B04</a>

</div>

<div id="techniques" class="section">

## 4. Kỹ thuật tối ưu

<figure class="paper-figure">
<div class="paper-plot" role="region" tabindex="0" aria-label="Luồng giọng nói Before và After V1. Audio đến trình duyệt qua WebSocket ở Before và track WebRTC ở After.">
<img src="figures/production-template/11-architecture.svg" alt="Luồng giọng nói Before và After V1. Audio đến trình duyệt qua WebSocket ở Before và track WebRTC ở After." />
</div>
<figcaption><strong>Hình 13.</strong> Luồng giọng nói Before và After V1. Audio đến trình duyệt qua WebSocket ở Before và track WebRTC ở After. <a href="figures/production-template/11-architecture.svg">SVG</a></figcaption>
</figure>

<div class="find">

### Streaming STT

Chirp 2 chỉ trả transcript khi hoàn tất nhận dạng ở đường cũ. VietNote xử lý từng chunk trước khi khách dừng; worker chặn final từ lượt đã hết hiệu lực. STT sau hết lời p50 giảm từ 2.247,6 xuống 808 ms trong cả cấu hình: kết quả gồm cả thay đổi endpointing.

</div>

<div class="find">

### Local STT inference

Đường unary cần gửi audio tới Google. VietNote FP32 chạy tại worker, bỏ 40 RPC cloud STT trong 40 lượt đo. Tải CPU chuyển về worker và SyER tăng từ 7,46% lên 10,08%.

</div>

<div class="find">

### Streaming TTS

Đường unary phải chờ tổng hợp câu trả lời. Aoede streaming chuyển audio dần vào track. Server TTFA p50 2.532,6 → 109 ms trên 35 cặp có mốc đo. Lời chào và đường truyền audio cũng thay đổi.

</div>

<div class="find">

### LiveKit/WebRTC

Bản trước gửi audio qua WebSocket. Bản mới dùng track WebRTC qua LiveKit và AgentSession để quản lý phiên. Đây là đường truyền trong phép đo E2E; chưa có phép thử riêng chỉ đổi transport. Worker sẵn sàng và tương quan dấu ngắt vẫn giới hạn độ phủ.

</div>

<div class="find">

### VAD và endpointing

Silero và vòng đời AgentSession cho phép chốt và ngắt phản hồi ở worker. Trong 19 cặp chốt đúng, trung vị chênh −698,8 ms. Ngưỡng chốt đổi lấy tỷ lệ cắt câu cao hơn khi khách dừng giữa câu.

</div>

<div class="find">

### Parallel Tool Execution

Có thể chồng lấp tra điểm đón và điểm đến, cùng các bước Autocomplete → Judge → Place của từng vai trò. Hai bản đều có nhánh này khi đủ điều kiện. Thử stub giảm khoảng 206,7 → 111,2 ms qua bảy lượt mỗi cấu hình; chưa đo riêng tác động với provider thật.

</div>

<div class="find">

### LLM workflow optimization

Graph native nhận transcript đã chốt và giữ quyền kiểm địa chỉ, báo giá và tạo chuyến ở backend. DeepSeek vẫn xử lý ý định và đánh giá địa chỉ; Intent Accuracy giữ 199/205. Tối ưu đường gọi và tái sử dụng trạng thái không có số cải thiện E2E riêng.

</div>

<div class="find">

### Consent verifier optimization

Profile native QA dùng Jev ở bước kiểm đồng ý và ràng buộc ACK với offer đang phát. Chín chuyến After đều có thứ tự xác nhận đúng. Bài đo phản hồi đầu chưa gọi consent; chưa tách được thời gian hay chi phí của verifier.

</div>

<div class="find">

### Caching

Cache lời chào tĩnh ở Before được dùng trong 36/40 phiên đo. After có 40 lượt tổng hợp lời chào, làm tăng phí quan sát. Cache Redis bản đồ có trong mã, TTL bằng 0 trong profile đã đo, nên không được tính vào lợi ích.

</div>

Mức giảm 51,2% đo cả pipeline. Các phép đo thành phần mô tả từng ranh giới; chúng không phân bổ mức giảm E2E theo kỹ thuật. <a href="#B08" class="ev">B08</a>

</div>

<div id="findings" class="section">

## 5. Phát hiện chính

### Khách đã chọn, trợ lý vẫn hỏi lại

Trong ca sau đây, khách dùng cả thứ tự lẫn tên điểm đến. Trợ lý nhắc lại menu và cuối ca chưa đạt mục tiêu đặt chuyến.

<figure class="transcript">
<dl>
<dt>Khách</dt>
<dd>
“Lấy số 1 đi.”
</dd>
<dt>Trợ lý</dt>
<dd>
“Bác chọn điểm đến nào ạ? <span class="mut">[…]</span>”
</dd>
<dt>Khách</dt>
<dd>
“Số 1, Vincom Center Landmark 81 Đường Điện Biên Phủ.”
</dd>
<dt>Trợ lý</dt>
<dd>
“Bác chọn điểm đến nào ạ? <span class="mut">[…]</span>”
</dd>
</dl>
<a href="#B09">Nguồn bản ghi (phụ lục)</a>
<figcaption>Trích nguyên văn hai lượt của một ca văn bản After. Dấu […] lược danh sách địa chỉ được nhắc lại.</figcaption>
</figure>

### Phản hồi đầu nhanh hơn, khoảng nghỉ vẫn dễ bị cắt

Sau tối ưu, phản hồi đầu nhanh hơn ở cả 40 cặp. Trong 16 mẫu khách ngừng giữa câu, Before chốt sớm 5 lượt và After chốt sớm cả 16. Khi người dùng đang suy nghĩ, lợi ích độ trễ có thể đi kèm thêm lượt sửa.

### Phục hồi độ phủ thay đổi cách đọc kết quả đặt xe

Bản tạm có ba chuyến đúng địa chỉ ở After; lượt bổ sung nâng số này lên sáu, bằng Before. Số chuyến được tạo vẫn thấp hơn. Các ca không đạt còn tập trung ở địa chỉ và làm rõ yêu cầu.

</div>

<div id="conclusion" class="section">

## 6. Kết luận và giới hạn

Optimized V1 giảm mạnh thời gian đến phản hồi đầu trên mẫu tổng hợp. Hội thoại sau phục hồi độ phủ cho kết quả đa chiều: số chuyến đúng địa chỉ giữ nguyên, số chuyến tạo được giảm, và số goal hoàn thành tăng nhẹ. Cần cải thiện cách xử lý khoảng nghỉ và lựa chọn địa chỉ để lợi ích tốc độ đến được cuối cuộc gọi.

Khách và đội xe mô phỏng, chấm tự động, số lượt ngắt có bằng chứng nhỏ, và quy tắc chạy bổ sung khác nhau. Kết quả có giá trị trong mẫu đã đo. Chirp 2 Streaming V2 là nghiên cứu riêng, trạng thái chờ kết quả đã xác minh.

</div>
