# GSM-08 · Đánh giá và tối ưu voice pipeline

Tiếng Việt · Streaming STT và TTS · Báo cáo cho product reviewer

## 01. Executive Summary

Bài toán: trong ứng dụng đặt xe bằng giọng nói, khách nói điểm đón và điểm đến. Hệ thống phải nhận dạng đúng hai địa chỉ (STT, chuyển giọng nói thành chữ), rồi trả lời bằng giọng nói (TTS, chuyển chữ thành giọng nói) mà không để khách chờ lâu. Báo cáo đo hai việc: nhận dạng địa chỉ có đúng không, và khách phải chờ bao lâu trước khi hệ thống chốt lời nói và bắt đầu phát phản hồi.

Kết quả chính: trên một file WAV, giữ nguyên cách chốt lượt nói và đổi Chirp 2 sang VietNote FP32 tương ứng với mức giảm Speech-to-Commit Latency từ 1.503 xuống 493 ms (−67,2%). Mức giảm này độc lập với việc Aoede phát giọng theo luồng (streaming), vốn chỉ thuộc phần tạo giọng nói. Chirp 3 vẫn nhận dạng chính xác hơn VietNote FP32 trên tiếng thật và trên địa chỉ. Chưa có một phép đo liền mạch từ lúc khách dứt lời đến lúc nghe tiếng ở loa. Đây là kết quả đánh giá, không hàm ý hệ thống đã triển khai production.

- **Speech-to-Commit Latency (p50)** · **1.503 → 493 ms** · −1.010 ms · −67,2% (Chirp 2 → VietNote FP32)
  Tác động người dùng: Từ lúc khách dứt lời đến lúc agent nhận được câu chữ cuối, ngắn hơn khoảng 1 giây.
  Phạm vi: 1 WAV Đà Nẵng, 3 lượt mỗi mô hình, cùng cài đặt chốt lượt. Chirp 3 không có trong lượt này.
- **First Playable Audio Latency (Aoede)** · **1.812 → 195 ms** · −1.617 ms · −89,3% (unary → streaming)
  Tác động người dùng: Âm thanh phản hồi đầu tiên rời khỏi bộ tạo giọng sớm hơn; chưa phải lúc khách nghe thấy.
  Phạm vi: 1 câu báo giá, 1 lượt mỗi chế độ, đo tại adapter.
- **Syllable Error Rate (SyER)** · **7,41% vs 9,70%** · VietNote FP32 cao hơn Chirp 3 +2,29 đpt (CI 95% +1,47 đến +3,09)
  Tác động người dùng: Bản chạy tại chỗ còn sai nhiều âm tiết hơn khi nghe giọng thật.
  Phạm vi: 400 clip tiếng thật, cùng audio và tham chiếu, Chirp 3 vs VietNote FP32.
- **Address Exact Match** · **28/34 vs 17/34** · VietNote FP32 kém Chirp 3 −32,4 đpt
  Tác động người dùng: Địa chỉ là dữ liệu cốt lõi của đặt xe; FP32 sai địa chỉ nhiều hơn rõ rệt.
  Phạm vi: 34 clip tổng hợp có nhãn; hai số này là lượt lịch sử. Chirp 2 (lượt mới) đạt 23/34, khác pacing.
- **Request-to-Client Signal Latency (TTS only)** · **554,9 ms** · Không có baseline cùng mốc (Not Evaluated)
  Tác động người dùng: Chỉ tính từ lúc gửi yêu cầu TTS; không gồm nhận dạng và xử lý agent.
  Phạm vi: 1 lượt Aoede → LiveKit; không phải thiết bị phát (Not Verified).

Cần quyết định: giữ Chirp 3 cho độ chính xác, thử VietNote FP32 như đường độ trễ thấp có điều kiện, và đưa Aoede streaming vào thử nghiệm. Chi tiết ở mục 08.

## 02. Evaluation Metrics & Results

Cột Scope của từng dòng ghi rõ quần thể và loại so sánh. Một số dòng so sánh trên cùng đầu vào; một số dòng so hai lượt chạy khác nhau hoặc một baseline lịch sử; dòng ghi Không so được thì hai số có mốc đo khác nhau. Giá trị tính từ số chưa làm tròn có thể lệch 0,01 so với hiệu số hiển thị. Not Evaluated nghĩa là chưa chạy phép đo. Not Verified nghĩa là có dữ liệu gần mốc nhưng chưa xác nhận đúng mốc, và không dùng số gần đó thay thế.

| Category | Metric | Baseline | Candidate | Improvement | Scope | Ý nghĩa |
| --- | --- | --- | --- | --- | --- | --- |
| Recognition | Syllable Error Rate (SyER) | 7,41% (Chirp 3) | 9,70% (VietNote FP32) | +2,29 đpt, kém hơn · CI +1,47…+3,09 | 400 clip tiếng thật · cùng input, ghép cặp | Tỉ lệ âm tiết sai so với câu chuẩn; thấp hơn là tốt. |
| Recognition | Character Error Rate (CER) | 5,36% (Chirp 3) | 6,29% (VietNote FP32) | +0,93 đpt, kém hơn | 400 clip tiếng thật · cùng input, ghép cặp | Tỉ lệ ký tự sai; thấp hơn là tốt. |
| Recognition | Syllable Error Rate (SyER) | 6,48% (Chirp 3) | 13,37% (VietNote FP32) | +6,89 đpt, kém hơn · CI +4,54…+9,44 | 85 clip đặt xe tổng hợp · cùng input, ghép cặp | Cùng chỉ số trên câu đặt xe có chủ đích. |
| Recognition | Character Error Rate (CER) | 3,08% (Chirp 3) | 6,56% (VietNote FP32) | +3,48 đpt, kém hơn | 85 clip đặt xe tổng hợp · cùng input, ghép cặp | Cùng chỉ số ở mức ký tự. |
| Recognition | Syllable Error Rate (SyER) | 6,48% (Chirp 3, lịch sử) | 10,37% (Chirp 2, lượt mới) | Không tính chênh: pacing và finalization khác | 85 clip tổng hợp · lượt Chirp 2 mới vs lịch sử | Số Chirp 2 có trong báo cáo Chirp 2 (mục 4); chỉ để tham chiếu. CER Chirp 2 4,52%. |
| Recognition | Syllable Error Rate (SyER) | Chirp 2: 400 clip không công bố riêng | Chirp 2, 500 tiếng thật: 9,05% (Chirp 3 7,80%, VietNote 9,87%) | Không so với dòng 400 clip | 500 clip tiếng thật · phạm vi riêng, lượt mới vs lịch sử | Số 500 clip thuộc quần thể khác 400 clip; không gộp. |
| Recognition | SyER / CER | Chirp 2 · 9,30% / 6,05% | VietNote FP32 · 9,70% / 6,18% | SyER +0,40 đpt · CI −1,12…+1,94, chứa 0 | 50 clip LiveKit · cùng input, Chirp 2 là baseline lịch sử | Hai pipeline khác nhau; chênh lệch chưa khác 0. |
| Recognition | SyER / CER | Chirp 2 · 9,30% / 6,05% | VietNote INT8 · 10,73% / 7,21% | SyER +1,44 đpt · CI −0,36…+3,32, chứa 0 | 50 clip LiveKit · cùng input, Chirp 2 là baseline lịch sử | INT8 là bản lượng tử hóa (nén) nhẹ hơn của FP32. |
| Recognition | Address Exact Match | 28/34 · 82,4% (Chirp 3, lịch sử) | 17/34 · 50,0% (VietNote FP32, lịch sử) | −32,4 đpt, kém hơn | 34 clip tổng hợp có nhãn · cùng lượt lịch sử | Địa chỉ đúng hoàn toàn mới tính là đúng. |
| Recognition | Address Exact Match | 28/34 và 17/34 (lịch sử) | 23/34 · 67,6% (Chirp 2, lượt mới) · 20/34 · 58,8% (ChunkFormer, offline) | Không xếp hạng trực tiếp: lượt mới vs lịch sử, pacing và finalization khác | 34 clip tổng hợp có nhãn | Chirp 2 chạy sau, cách cấp audio và chốt stream khác lượt lịch sử. |
| Noise | SyER nhiễu | 6,57% (Chirp 3) | 16,53% (VietNote FP32) | +9,96 đpt, kém hơn | 35 cặp tổng hợp nhiễu · lượt lịch sử | Lỗi khi cùng câu gốc bị trộn nhiễu. |
| Noise | Độ nhạy nhiễu (nhiễu − sạch) | −1,00 đpt (Chirp 3) | +4,98 đpt (VietNote FP32) | FP32 nhạy nhiễu hơn 5,98 đpt | 35 cặp cùng câu gốc · một lát, không có CI | Mức SyER tăng khi thêm nhiễu. |
| Noise | SyER sạch/nhiễu ghép | Chirp 2, INT8, ChunkFormer | Not Evaluated | — | 35 cặp | Chưa chạy trên lát nhiễu ghép. |
| Latency | Speech-to-Commit Latency (p50) | 1.503 ms (Chirp 2) | 493 ms (FP32) · 514 ms (INT8) | −1.010 ms (−67,2%) · −989 ms (−65,8%) | 1 WAV Đà Nẵng, 3 lượt/mô hình · cùng cài đặt chốt lượt; không có Chirp 3 | Từ lúc khách dứt lời đến lúc hệ thống chốt lượt để agent nhận câu chữ. |
| Latency | Endpointing Latency | 932 ms (500/500 ms) | 570 ms (200/200 ms) | −362 ms (−38,8%) | Chirp 2, Đà Nẵng · 1 lượt mỗi cấu hình, cùng WAV | Từ lúc dứt lời đến lúc máy báo hết lời; tách khỏi Speech-to-Commit. |
| Latency | Speech-to-Commit Latency (cùng hai lượt trên) | 1.783 ms (500/500 ms) | 1.648 ms (200/200 ms) | −135 ms; không đơn điệu, nhiễu do 1 lượt | Chirp 2, Đà Nẵng · 1 lượt mỗi cấu hình, cùng WAV | Phần chờ kết quả cuối của Google chiếm phần lớn và dao động giữa các lượt. |
| Latency | Speech-to-Commit Latency (quan sát) | 2.176 ms (ngưỡng 1.000 ms) | 1.648 ms (200/200 ms) | −528 ms (−24,3%), khác lượt | Chirp 2 · 1 lượt/cấu hình, lượt khác nhau | Chỉ là quan sát, không phải A/B lặp. |
| Latency | Finalization Latency (p95) | 1.728 ms (Chirp 3) | 1.250 ms (VietNote FP32) | −478 ms (−27,7%) | 85 clip tổng hợp, 81 cặp đủ timing · cùng input, ghép cặp | Từ cuối lời đến transcript cuối của stream. |
| Latency | Finalization Latency (p50 / p95) | 168 / 331 ms (FP32) | 156 / 306 ms (INT8) | −12 / −25 ms | 50 clip LiveKit, 51 final · cùng input | Từ lúc đóng luồng nhận dạng đến kết quả cuối. |
| Latency | Streaming latency so sánh được | ChunkFormer | Not Evaluated | — | — | Độ chính xác dùng decode offline; chưa có số streaming so sánh được. |
| Resource | Peak Memory (RSS) | 789 MB (FP32) | 611 MB (INT8) | −178 MB (−22,6%) | 50 clip LiveKit · cùng input | RAM đỉnh của tiến trình Python. |
| Synthesis | First Playable Audio Latency (Aoede) | 1.812 ms (unary) | 195 ms (streaming) | −1.617 ms (−89,3%) | 1 câu báo giá · 1 lượt mỗi chế độ | Thời điểm có 20 ms âm thanh đầu để phát. |
| Synthesis | Synthesis Latency (Aoede, tổng do adapter báo) | 1.742 ms (unary) | 829 ms (streaming) | −913 ms (−52,4%) | 1 câu báo giá · 1 lượt mỗi chế độ | Chỉ số tổng thời gian do runner ghi. Mốc này khác mốc có âm thanh đầu tiên. |
| Synthesis | First Playable Audio Latency (hai nhà cung cấp) | 710 ms (VieNeuTTS) | 291 ms (Aoede streaming) | −419 ms (−59,0%) | 1 câu 447 ký tự, cùng VM · chạy lần lượt, một lượt mỗi bên | Hai TTS chạy tuần tự trong tiến trình riêng, không chạy đồng thời. |
| Synthesis | Synthesis Latency on VM (tổng, 447 ký tự) | 15.492 ms (VieNeuTTS) | 3.710 ms (Aoede) | −11.782 ms (−76,1%) | 1 câu 447 ký tự, cùng VM · chạy lần lượt | Tổng thời gian tổng hợp do adapter/runner báo; thời lượng WAV khác nhau (24,92 s vs 30,72 s). |
| Synthesis | Real-Time Factor (RTF) | 0,622 (VieNeuTTS) | 0,121 (Aoede) | Aoede thấp hơn | 1 câu 447 ký tự · chạy lần lượt | Thời gian tổng hợp chia thời lượng audio; dưới 1 là nhanh hơn thời gian thực. |
| Synthesis | Peak Memory / CPU time | 1.493 MiB / 116,6 s (VieNeuTTS, cả mô hình) | 117 MiB / 0,31 s (Aoede, chỉ tiến trình client) | Không so trực tiếp | 1 câu 447 ký tự | Aoede chạy trên cloud; số này chỉ là phía client, không phải chi phí tổng hợp. |
| Synthesis | Chất lượng nghe / phát âm | Aoede, VieNeuTTS | Not Evaluated | — | — | Chưa có đánh giá nghe độc lập. |
| Delivery | Audio Delivery Latency (publish → receiver) | Chưa có baseline cùng mốc | 186,0 ms (Aoede → LiveKit) | — | 1 replay · đồng hồ chung | Từ lúc phát lên LiveKit đến lúc bên nhận có tiếng; chưa tách riêng nguyên nhân. |
| Delivery | Request-to-Client Signal Latency (TTS only) | Chưa có baseline cùng mốc | 554,9 ms (Aoede → LiveKit) | — | 1 lượt · chỉ tính từ yêu cầu TTS | Không gồm nhận dạng và xử lý agent; không phải lúc phát ra loa. |
| Delivery | QA Full-Path Client First-Signal Latency (lịch sử) | 7,503 s trung vị (QA, Aoede unary) | Chưa đo QA streaming cùng mốc | Không so với 554,9 ms: khác mốc đầu | 5 lượt QA lịch sử · đường đầy đủ | Gồm STT + xử lý agent + TTS + truyền về client, tính từ khung cuối có tiếng khách. |
| Delivery | Agent Processing Latency | Pipeline hiện tại | Not Evaluated | — | — | Chưa đo riêng; nằm lẫn trong 7,503 s của QA. |
| Delivery | Cuối lời → loa phát | Pipeline hiện tại | Not Verified | — | — | Không có timestamp thiết bị phát. |

Cách đọc: đpt là điểm phần trăm. CI 95% là khoảng tin cậy; nếu khoảng chứa 0 thì chênh lệch chưa chắc khác 0. p50 và p95 là trung vị và mức mà 95% lượt đo nằm dưới. Các thuật ngữ còn lại có định nghĩa ở Phụ lục.

## 03. Pipeline & Optimization

Báo cáo gồm ba lớp: baseline đã tích hợp, các thành phần đã đo riêng, và cấu hình đề xuất. Cấu hình đề xuất chưa được đo liền mạch ở một lượt duy nhất. Hình dưới chỉ ra luồng gồm: khách nói, STT, AI Agent, TTS, trả tiếng; VAD là bộ tự phát hiện lúc người nói dừng.

![Hình 1. Luồng voice và ba mức bằng chứng. Hàng Đề xuất là ghép các thành phần đã đo riêng; AI Agent là Not Evaluated.](figures/01-pipeline.svg)

Hình 1. Luồng voice và ba mức bằng chứng. Hàng Đề xuất là ghép các thành phần đã đo riêng; AI Agent là Not Evaluated. Nguồn: QA tích hợp · Native session · Aoede adapter · RTC publish/receive

Có hai baseline khác nhau. Baseline QA tích hợp dùng Chirp 3 và Aoede unary (đợi tạo xong cả câu mới gửi) trên đường đầy đủ. Baseline độ trễ đầu vào cố định dùng Chirp 2 trên một WAV Đà Nẵng. Chirp 3 không được đo trong lượt đó, nên mức giảm 1.503 → 493 ms là Chirp 2 → VietNote FP32, không phải Chirp 3 → VietNote FP32.

- Baseline: nhận audio qua WebSocket, tách lượt nói tự động, Chirp 3 streaming và Aoede unary. Máy chủ chờ tổng hợp xong rồi gửi các khung âm thanh qua WebSocket.
- Đánh giá riêng: WebRTC qua LiveKit, bốn mô hình STT, ChunkFormer (độ chính xác dùng decode offline), Aoede và VieNeuTTS streaming.
- Đề xuất: cấu hình chốt lượt nhạy hơn, VietNote FP32 như thử nghiệm cạnh Chirp 3, Aoede streaming trên WebSocket hiện có. Thông số chi tiết ở Phụ lục.

## 04. Recognition Accuracy, Address, Noise và Model Trade-off

### Độ chính xác nhận dạng

![Hình 2. SyER và CER trên hai lát có cặp cùng audio và tham chiếu. Thấp hơn là tốt hơn. ChunkFormer dùng offline decoding. Chirp 2 không có số riêng cho lát 400 clip; số Chirp 2 trên 85 clip tổng hợp là 10,37% (lượt mới, báo cáo Chirp 2) và trên 500 tiếng thật là 9,05%, hai phạm vi riêng nên không vẽ chung. INT8 là Not Evaluated.](figures/02-stt-accuracy.svg)

Hình 2. SyER và CER trên hai lát có cặp cùng audio và tham chiếu. Thấp hơn là tốt hơn. ChunkFormer dùng offline decoding. Chirp 2 không có số riêng cho lát 400 clip; số Chirp 2 trên 85 clip tổng hợp là 10,37% (lượt mới, báo cáo Chirp 2) và trên 500 tiếng thật là 9,05%, hai phạm vi riêng nên không vẽ chung. INT8 là Not Evaluated. Nguồn: 400 clip thật · Đối chiếu ba mô hình · Báo cáo Chirp 2

Chirp 3 thấp nhất trên cả hai lát. Khoảng cách FP32 so với Chirp 3 là +2,29 đpt (CI 95% +1,47…+3,09) trên tiếng thật và +6,89 đpt (CI +4,54…+9,44) trên đặt xe tổng hợp. Cận trên tiếng thật vượt biên +3 đpt đã đặt trước.

### Địa chỉ và nhiễu

![Hình 3. Trái: Address Exact Match trên 34 clip có nhãn. Chirp 2 (nét sọc) là lượt mới; Chirp 3 28/34 và VietNote FP32 17/34 là lượt lịch sử với cách cấp audio và chốt stream khác nên không xếp hạng trực tiếp; ChunkFormer dùng decode offline. Phải: SyER cùng câu gốc sạch (○) và nhiễu (●) trên 35 cặp, chỉ Chirp 3 và FP32 (lịch sử); Chirp 2, INT8 và ChunkFormer là Not Evaluated.](figures/03-address-noise.svg)

Hình 3. Trái: Address Exact Match trên 34 clip có nhãn. Chirp 2 (nét sọc) là lượt mới; Chirp 3 28/34 và VietNote FP32 17/34 là lượt lịch sử với cách cấp audio và chốt stream khác nên không xếp hạng trực tiếp; ChunkFormer dùng decode offline. Phải: SyER cùng câu gốc sạch (○) và nhiễu (●) trên 35 cặp, chỉ Chirp 3 và FP32 (lịch sử); Chirp 2, INT8 và ChunkFormer là Not Evaluated. Nguồn: Chấm địa chỉ · Chirp 2 mở rộng · Phân tích sạch/nhiễu

Trên 34 clip có nhãn, Chirp 3 lịch sử nhận đúng nhiều địa chỉ nhất (28/34), Chirp 2 lượt mới 23/34, ChunkFormer offline 20/34 và VietNote FP32 lịch sử thấp nhất (17/34). Chirp 2 chạy sau với cách cấp audio và chốt stream khác, nên 23/34 không được xếp hạng trực tiếp với hai số lịch sử. Khi thêm nhiễu, SyER Chirp 3 giảm 1,00 đpt còn FP32 tăng 4,98 đpt. Tập 35 cặp chưa đủ để kết luận tiếng nhiễu giúp Chirp 3 nhận dạng tốt hơn.

### Trade-off giữa các mô hình

![Hình 4. Mỗi panel chỉ chứa một quần thể so sánh được. Trái: 85 clip, p95 trên 81 cặp đủ timing. Phải: chênh SyER so với Chirp 2 và CI 95% trên 50 clip LiveKit, kèm RAM đỉnh.](figures/04-stt-tradeoff.svg)

Hình 4. Mỗi panel chỉ chứa một quần thể so sánh được. Trái: 85 clip, p95 trên 81 cặp đủ timing. Phải: chênh SyER so với Chirp 2 và CI 95% trên 50 clip LiveKit, kèm RAM đỉnh. Nguồn: Timing ghép cặp · Panel 50 clip · Ghi chú panel

| Mô hình | SyER 400 thật | SyER 85 tổng hợp | Address EM /34 | Speech-to-Commit p50 | Peak RSS | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| Chirp 2 | Không công bố riêng (500 thật: 9,05%) | 10,37% (lượt mới) | 23 (lượt mới) | 1.503 ms | Cloud | Baseline lịch sử |
| Chirp 3 | 7,41% | 6,48% | 28 (lịch sử) | Not Evaluated (không có trong lượt Đà Nẵng) | Cloud | Ưu tiên độ chính xác |
| VietNote FP32 | 9,70% | 13,37% | 17 (lịch sử) | 493 ms | 789 MB | Ứng viên chạy tại chỗ, độ trễ thấp |
| VietNote INT8 | Not Evaluated | Not Evaluated | Not Evaluated | 514 ms | 611 MB | Ứng viên tiết kiệm RAM |
| ChunkFormer | 11,61% (offline) | 9,48% (offline) | 20 (offline) | Not Evaluated | — | Chưa có số streaming so sánh được |

Mỗi số trong bảng đến từ một quần thể đo riêng, một số là lượt lịch sử và một số là lượt mới, nên không cộng được thành điểm tổng. INT8 giảm 178 MB RAM (−22,6%) nhưng CI của chênh SyER so với Chirp 2 lên tới +3,32 đpt, và một mẫu INT8 ở lượt đầu mất 67 âm tiết.

ChunkFormer: độ chính xác ở trên đo bằng decode offline (đọc cả file rồi mới giải mã). Báo cáo không có số độ trễ streaming so sánh được; thử nghiệm qua LiveKit nhận dạng 5/5 fixture bằng cách đệm cả lượt nói trước khi giải mã. Thử nghiệm này xác nhận luồng hoạt động, còn độ trễ streaming chưa được đánh giá. Vì vậy chưa kết luận gì chung về ChunkFormer cho đường streaming.

## 05. Latency Optimization

![Hình 5. Ba phép đo độc lập. Trái: một lượt mỗi cấu hình ngưỡng im lặng, khác lượt. Giữa: trung vị ba lượt cùng WAV. Phải: p95 trên 81 cặp đủ timing.](figures/05-latency-optimization.svg)

Hình 5. Ba phép đo độc lập. Trái: một lượt mỗi cấu hình ngưỡng im lặng, khác lượt. Giữa: trung vị ba lượt cùng WAV. Phải: p95 trên 81 cặp đủ timing. Nguồn: Mốc endpointing · Ba bộ so sánh · Timing ghép cặp

- Endpointing Latency (từ lúc dứt lời đến lúc máy báo hết lời): 932 ms với ngưỡng im lặng 500/500 ms và 570 ms với 200/200 ms (−38,8%), một lượt mỗi cấu hình trên cùng WAV. Đây là một chỉ số riêng, không phải Speech-to-Commit Latency.
- Speech-to-Commit Latency trong cùng hai lượt đó là 1.783 và 1.648 ms; phần lớn thời gian nằm ở chờ kết quả cuối của Google nên số này dao động giữa các lượt. So với lượt 1.000 ms trước đó (2.176 ms), mức giảm −24,3% là khác lượt, chỉ là quan sát.
- Giữ cấu hình chốt lượt cố định và đổi STT: median giảm 1.010 ms (−67,2%) với FP32 và 989 ms (−65,8%) với INT8 so với Chirp 2. Một lượt INT8 vẫn mất 801 ms.
- Finalization Latency p95 của FP32 là 1.250 ms so với 1.728 ms của Chirp 3 (−27,7%).
- Cách giữ âm cuối khi chốt lượt (kèm thông số) và mức cộng thêm thời gian được mô tả ở Phụ lục. Hiệu quả qua nhiều lượt liên tiếp chưa được kiểm chứng.

Tác động sản phẩm: khách chờ ngắn hơn khoảng 1 giây giữa lúc dứt lời và lúc agent nhận câu chữ, trên một WAV Đà Nẵng. Con số không áp dụng cho toàn bộ hội thoại hoặc thời gian đến lúc nghe câu trả lời.

## 06. Speech Synthesis

![Hình 6. Trái: Aoede unary và streaming trên cùng câu báo giá; mốc âm thanh đầu tiên và tổng do adapter báo là hai chỉ số khác nhau. Phải: hai TTS streaming trên một câu 447 ký tự khác, cùng VM, chạy lần lượt. Mỗi cấu hình một lượt.](figures/06-tts-synthesis.svg)

Hình 6. Trái: Aoede unary và streaming trên cùng câu báo giá; mốc âm thanh đầu tiên và tổng do adapter báo là hai chỉ số khác nhau. Phải: hai TTS streaming trên một câu 447 ký tự khác, cùng VM, chạy lần lượt. Mỗi cấu hình một lượt. Nguồn: A/B adapter · Hai TTS trên VM

Streaming đưa Aoede đến 20 ms âm thanh đầu tiên từ 1.812 xuống 195 ms (−89,3%) và tổng do adapter báo từ 1.742 xuống 829 ms (−52,4%). Ở lượt unary, mốc âm thanh đầu lớn hơn tổng vì runner dùng hai mốc đo khác nhau (tổng tính đến khi nhận đủ audio, mốc đầu là khung 20 ms đầu có thể phát); mỗi chỉ số chỉ so với chính nó và không suy ra thời điểm kết thúc nghe được.

| Streaming · cùng câu 447 ký tự, chạy lần lượt | VieNeuTTS v3 Turbo (CPU) | Google Aoede |
| --- | --- | --- |
| First Playable Audio Latency | 710 ms | 291 ms |
| Synthesis Latency (tổng do adapter/runner báo) / thời lượng WAV | 15,492 s / 24,92 s | 3,710 s / 30,72 s |
| Real-Time Factor (RTF) | 0,622 | 0,121 |
| Peak Memory / CPU time | 1.493 MiB / 116,6 s (7,5/8 lõi) | 117 MiB / 0,31 s (chỉ tiến trình client; dịch vụ cloud không đo) |
| Chất lượng nghe / phát âm | Not Evaluated | Not Evaluated |

Mỗi nhà cung cấp chạy trong tiến trình riêng, lần lượt (VieNeuTTS rồi Aoede), một lượt mỗi bên. VieNeuTTS chạy được trên CPU nhưng tốn tài nguyên đáng kể. Aoede nhanh hơn trên câu này; RAM và CPU của Aoede chỉ là phía client, nên không so được với toàn bộ mô hình VieNeuTTS. Độ dài WAV khác nhau do hai mô hình tạo giọng khác nhau, không dùng để suy ra chất lượng. Hai WAV Aoede có CER và SyER 0% khi chấm lại bằng nhận dạng giọng nói trên một câu; đây không phải đánh giá nghe.

## 07. User Interaction Timeline

![Hình 7. Ba timeline độc lập, mỗi timeline giữ nguyên mốc gốc và lượt đo của nó. Không nối chúng thành thời gian đầu cuối. Phải: QA lịch sử, đường đầy đủ gồm nhận dạng, xử lý agent, TTS và truyền về client.](figures/07-interaction-timeline.svg)

Hình 7. Ba timeline độc lập, mỗi timeline giữ nguyên mốc gốc và lượt đo của nó. Không nối chúng thành thời gian đầu cuối. Phải: QA lịch sử, đường đầy đủ gồm nhận dạng, xử lý agent, TTS và truyền về client. Nguồn: Mốc endpointing và triples · Timeline WebRTC · QA tích hợp

| Timeline | Mốc đầu | Mốc cuối | Lượt đo | Kết quả |
| --- | --- | --- | --- | --- |
| Đầu vào (trái) | Cuối lời | Máy báo hết lời · hệ thống chốt lượt | Cùng 1 WAV Đà Nẵng, 3 lượt/mô hình, trung vị | Speech-to-Commit 1.503 / 493 / 514 ms (Chirp 2 / FP32 / INT8) |
| Chỉ đoạn TTS (giữa) | Yêu cầu TTS | Âm đầu · bắt đầu phát · client nhận tiếng | 1 lượt Aoede → LiveKit, một đồng hồ | 0 → 179,3 → 369,0 → 554,9 ms; Audio Delivery Latency 186,0 ms (publish → receiver) |
| QA toàn đường lịch sử (phải) | Khung cuối có tiếng khách gửi đi | Khung đầu có tiếng agent nhận tại client | 1 phiên, 5 lượt, Aoede unary; gồm STT + xử lý agent + TTS + truyền về | 4,062–18,997 s; trung vị 7,503 s |
| Cuối lời → loa phát | — | — | — | Not Verified: không có timestamp thiết bị |

Ba timeline cho biết từng đoạn của hành trình, không cộng được. Con số 7,503 s của QA là đường đầy đủ, khác hẳn 554,9 ms vốn chỉ bắt đầu từ lúc yêu cầu TTS. Agent Processing Latency chưa được đo riêng (Not Evaluated). Điểm mù chính là thiếu một lượt đo duy nhất từ cuối lời đến loa phát trên cấu hình đề xuất. Không có khoảng hở frame nhận lớn hơn 40 ms trong lượt LiveKit này.

## 08. Recommendation

| Component | Key Finding | Recommended Solution | Rationale | Validation Status |
| --- | --- | --- | --- | --- |
| STT chính | Chirp 3 thấp nhất SyER trên 400 clip thật (7,41%) và 85 clip tổng hợp (6,48%); Address Exact Match 28/34 (lịch sử) | Giữ Chirp 3 cho đường chính xác | VietNote FP32 kém +2,29 đpt trên tiếng thật và 11 địa chỉ ít hơn (lượt lịch sử) | Validated trên hai lát; nhiễu chỉ 35 cặp |
| STT độ trễ thấp | VietNote FP32 Speech-to-Commit p50 493 ms so với Chirp 2 1.503 ms (Chirp 3 không có trong lượt này); Finalization p95 1.250 vs 1.728 ms của Chirp 3 | Thử nghiệm FP32 sau cổng độ chính xác và địa chỉ | Nhanh hơn nhưng địa chỉ 17/34 và nhiễu +4,98 đpt | Partially validated: 1 WAV, 3 lượt; nhiều lượt liên tiếp chưa có |
| Chirp 2 (lượt mới) | SyER 85 clip 10,37%; Address Exact Match 23/34 | Giữ làm baseline lịch sử; không xếp hạng trực tiếp với số lịch sử | Pacing và finalization khác lượt Chirp 3/FP32 lịch sử | Partially validated: số đo khác lượt |
| VietNote INT8 | RSS 611 MB (−22,6% so với FP32); SyER +1,44 đpt so với Chirp 2, CI tới +3,32 | Chưa dùng làm mặc định | Tiết kiệm RAM nhưng rủi ro độ chính xác cao hơn FP32 | Partially validated: 50 clip; Address Exact Match Not Evaluated |
| ChunkFormer | SyER 11,61% trên tiếng thật (offline), cao nhất; chưa có số streaming so sánh được | Chưa đưa vào đường streaming | Độ chính xác thấp nhất trong ba mô hình; thử nghiệm khả thi native đệm không đủ làm bằng chứng độ trễ | Not Evaluated cho streaming latency so sánh được |
| Endpointing | Endpointing Latency 932 → 570 ms (500/500 → 200/200 ms, 1 lượt mỗi cấu hình, cùng WAV) | Dùng ngưỡng ngắn (200/200 ms) kèm giữ âm cuối (Phụ lục) | Máy báo hết lời sớm hơn; Speech-to-Commit không đổi đơn điệu vì chờ kết quả Google | Partially validated: khác lượt, 1 WAV |
| TTS | Aoede streaming: âm đầu 1.812 → 195 ms; tổng do adapter báo 1.742 → 829 ms; nhánh code có commit nối streaming vào WebSocket | Đưa Aoede streaming vào thử nghiệm | Giảm chờ âm thanh đầu tiên; nội dung lời đọc chưa được kiểm bằng nghe (CER/SyER 0% bằng nhận dạng trên một câu) | Validated ở adapter; QA cùng mốc, nghe và triển khai production chưa có |
| TTS dự phòng | VieNeuTTS âm đầu 710 ms, Synthesis Latency 15.492 ms, RAM 1.493 MiB, 7,5/8 lõi CPU | Giữ làm phương án CPU, chưa triển khai | Khả thi nhưng tốn tài nguyên hơn; so với Aoede 3.710 ms; RAM/CPU Aoede chỉ là phía client | Partially validated: 1 câu, chạy lần lượt; phát âm Not Evaluated |
| Delivery | Request-to-Client Signal Latency 554,9 ms (chỉ tính từ yêu cầu TTS) và Audio Delivery Latency 186,0 ms. QA Full-Path Client First-Signal Latency lịch sử trung vị 7,503 s (STT + xử lý agent + TTS + truyền về) | Đo thêm loa phát, nhiều lượt và Agent Processing Latency riêng trước khi cam kết SLA | Hai con số khác mốc đầu nên không so với nhau; mốc loa phát và đầu cuối chưa có | Not Verified cho thiết bị phát; Agent Processing Not Evaluated |

## 09. Appendix

### Định nghĩa

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| STT / TTS | Speech-to-Text: chuyển giọng nói thành chữ. Text-to-Speech: chuyển chữ thành giọng nói. |
| Syllable Error Rate (SyER) / Character Error Rate (CER) | Tỉ lệ âm tiết / ký tự sai (thay, thiếu, thừa) sau chuẩn hóa so với câu chuẩn. Thấp hơn là tốt. |
| Address Exact Match | Clip tính đúng khi mọi trường địa chỉ có nhãn khớp transcript. |
| VAD, end-of-speech | VAD là bộ phát hiện giọng nói; end-of-speech là lúc nó báo người nói đã dừng (Silero). |
| Endpointing Latency | Từ lúc người nói dừng thật (ước lượng từ mức âm thanh RMS) đến lúc VAD báo hết lời. |
| Speech-to-Commit Latency | Từ lúc người nói dừng đến lúc AgentSession chốt lượt để agent nhận câu chữ. |
| Finalization Latency | Từ cuối lời đến transcript cuối của stream nhận dạng. |
| NS / AGC | Giảm nhiễu và tự điều chỉnh âm lượng của WebRTC. |
| PCM, First Playable Audio | PCM là audio thô; First Playable Audio là khung PCM 20 ms đầu có thể phát. |
| Synthesis Latency | Tổng thời gian tổng hợp do adapter hoặc runner ghi. Mốc này khác First Playable Audio. |
| Audio Delivery Latency | Từ lúc audio được publish lên LiveKit đến lúc bên nhận thấy tiếng (ngưỡng RMS ≥ 104). |
| Real-Time Factor (RTF) | Thời gian tổng hợp chia thời lượng audio; dưới 1 là nhanh hơn thời gian thực. |
| p50 / p95, CI 95% | Trung vị / mức mà 95% lượt đo nằm dưới; khoảng tin cậy bootstrap theo cụm. |
| Peak Memory (RSS) | Bộ nhớ vật lý đỉnh của tiến trình. |
| Decode offline | Đọc trọn file rồi mới giải mã; không phản ánh độ trễ streaming. |

### Phương pháp và cấu hình

| Tập | Thành phần và phạm vi |
| --- | --- |
| 400 clip thật · 500 · 585 mở rộng | 400 clip tiếng thật là lát ghép cặp của Chirp 3, FP32, ChunkFormer. Báo cáo Chirp 2 dùng 500 tiếng thật riêng; số gộp 400 không được công bố cho Chirp 2. Lượt mở rộng 585 = 100 lịch sử + 400 thật + 85 tổng hợp (SyER 9,12% / CER 6,35%). |
| 85 clip tổng hợp | Câu đặt xe tổng hợp; 50 sạch và 35 biến thể nhiễu; 34 clip có nhãn địa chỉ; 81 cặp có timing hợp lệ. |
| Phạm vi Address Exact Match | Chirp 2 23/34 là lượt mới. Chirp 3 28/34 và VietNote FP32 17/34 là lượt lịch sử với cách cấp PCM và chốt stream khác; Chirp 3 lịch sử có 6 lượt gắn cờ thiếu transcript vẫn nằm trong mẫu số. Báo cáo Chirp 2 ghi kết quả xu hướng, chưa xác lập mức tương đương. Chirp 2 SyER 85 clip là 10,37% (CER 4,52%) trong cùng báo cáo. |
| 50 clip LiveKit | 14 GigaSpeech2 mở rộng + 10 ViMD + 8 GigaSpeech2 lịch sử + 18 tổng hợp. Nhãn sạch/nhiễu chỉ có ở lát tổng hợp. |
| LiveKit Đà Nẵng | 1 WAV, 3 lượt mỗi mô hình; ngưỡng im lặng 200 ms, chờ chốt tối thiểu 200 ms và tối đa 1.000 ms; WebRTC NS/AGC; mốc cuối lời ước lượng từ RMS. |
| Endpointing Latency | Ba cấu hình 200/200, 300/300, 500/500 ms; mỗi cấu hình một lượt trên cùng WAV dài 6 s, mốc cuối lời ước lượng ở 5,81 s. Dùng kết quả đã chỉnh (corrected). Endpointing 570/785/932 ms, Speech-to-Commit 1.648/1.972/1.783 ms. |
| Giữ âm cuối | Adapter VietNote thêm 640 ms PCM zero khi chốt lượt để giữ âm cuối; tốn thêm 42,4 ms trên một câu. Hiệu quả qua nhiều lượt chưa kiểm chứng. |
| Lịch sử 100 clip | SyER 9,68% Chirp 3, 10,71% FP32, 11,77% INT8 trên tập gốc. |
| TTS | A/B adapter và A/B VM dùng hai câu khác nhau, mỗi cấu hình một lượt; hai nhà cung cấp trên VM chạy lần lượt, tiến trình riêng; QA WebSocket 1 phiên / 5 lượt, mốc cuối: PCM nhận có RMS vượt ngưỡng 160; LiveKit output 1 replay (hàng đợi 100 ms, ngưỡng nhận RMS ≥ 104). |
| ChunkFormer | Độ chính xác dùng decode offline (đọc trọn file, chunk ~5,12 s). Có một thử nghiệm khả thi native đệm (buffered) nhưng không cho độ trễ streaming so sánh được. |

### Phần cứng

- STT: GCP C4 Singapore, Ubuntu 24.04 x86-64, 8 và 16 vCPU (RAM 16/32 GiB); laptop i5-13500H chỉ để đối chiếu. Chirp 3 gọi tới Speech-to-Text V2 US.
- TTS: e2-standard-8 (AMD EPYC 7B12, 8 vCPU, 32 GB), Debian 12, Python 3.11; Aoede voice vi-VN-Chirp3-HD-Aoede, 24 kHz PCM.
- Tài nguyên Aoede (117 MiB, 0,31 s CPU) là của tiến trình client gọi dịch vụ cloud; chi phí phía Google không được đo.

### Thống kê và giới hạn

- CI 95% dùng bootstrap theo cụm; không hiệu chỉnh nhiều so sánh. Phép đo độ trễ chủ yếu một WAV hoặc một câu, nên thể hiện khả năng, không phải phân phối sản xuất.
- Một số tham chiếu tổng hợp lấy theo lời dự kiến, mức xác minh nghe còn giới hạn. Số đo endpointing cũ gắn nhầm 200/300/500 ms đã bị loại khỏi hình.
- Mốc cuối lời lấy từ RMS hoặc VAD tùy phép đo. Không có đo thiết bị phát (Not Verified), Agent Processing Latency (Not Evaluated) hay chất lượng nghe TTS (Not Evaluated).
- Báo cáo không hàm ý bất kỳ thành phần nào đã triển khai production.

### Liên kết dữ liệu gốc

[METRICS-SOURCES.csv](METRICS-SOURCES.csv) · [Bản HTML](GSM08-VOICE-EVALUATION.vi.html)

400 tiếng thật · Ba mô hình, địa chỉ, độ trễ · Chirp 2 mở rộng · Benchmark lịch sử · ChunkFormer LiveKit smoke · Panel LiveKit 50 · Ghi chú và audit panel · Mốc endpointing (corrected) · Triple STT · Phép thử padding · A/B adapter TTS · Hai TTS trên VM · LiveKit output · QA tích hợp · Trace QA
