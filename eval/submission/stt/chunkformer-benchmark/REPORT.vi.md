# Phase 4 · ChunkFormer RNNT Large trên 600 đoạn tiếng Việt

ChunkFormer RNNT Large FP32 chạy offline trên đủ **600 đoạn** với SyER **11,35%** và CER **7,68%**. Trên 400 đoạn tiếng nói thật bổ sung, SyER là **11,61%** so với **7,41%** của Chirp 3. RTF offline gộp là **0,1377**. Đường thực thi của Large đọc trọn tệp nên chưa có bằng chứng về tốc độ phản hồi streaming để thay engine hiện tại.

## Thiết kế và phạm vi

Dùng cùng PCM đã chuẩn hóa, 16 kHz, mono, signed 16-bit, và đuôi im lặng 660 ms. WAV tạm chỉ thêm header để gọi API đọc tệp của upstream. Giữ cùng tham chiếu, chuẩn hóa và oracle thực thể. Máy Windows chạy PyTorch 2.5.1+cpu, CPU Intel Core i5-13500H, hai luồng tính toán và một đoạn mỗi lần. Smoke gồm 5 đoạn, mỗi nhóm một đoạn. 600 dòng chính đều được lưu riêng. Không gọi lại Chirp 3, VietNote INT8 hay VietNote FP32.

Phạm vi ghép theo ID và tham chiếu là **600** với VietNote FP32, **585** với Chirp 3 và **100** với VietNote INT8. Mỗi so sánh theo tập dùng cùng mẫu số. Mười lăm đoạn có giọng người nền chưa có kết quả Chirp 3. [Cấu hình](config.json) · [Tổng hợp kết quả](summary.json) · [Hồ sơ và quyền truy cập bằng chứng](../../../reports/stt-benchmark/ARTIFACT-INDEX.md) · [ONNX upstream](https://github.com/khanld/chunkformer/blob/24b12583947d2338bb39f005637ee43a64c364e7/examples/onnx/README.md)

## Độ chính xác theo tập

| Tập ghép cặp | Model đối chiếu | n | SyER ChunkFormer / đối chiếu | CER ChunkFormer / đối chiếu |
| --- | --- | ---: | ---: | ---: |
| GigaSpeech2 ban đầu | Google Chirp 3 | 100 | 10,88% / 9,68% | 7,16% / 7,50% |
| GigaSpeech2 ban đầu | VietNote FP32 | 100 | 10,88% / 10,71% | 7,16% / 6,42% |
| GigaSpeech2 ban đầu | VietNote INT8 | 100 | 10,88% / 11,77% | 7,16% / 7,47% |
| Tiếng nói thật bổ sung | Google Chirp 3 | 400 | 11,61% / 7,41% | 7,97% / 5,36% |
| Tiếng nói thật bổ sung | VietNote FP32 | 400 | 11,61% / 9,70% | 7,97% / 6,29% |
| GigaSpeech2 bổ sung | Google Chirp 3 | 300 | 12,02% / 6,40% | 7,97% / 4,27% |
| GigaSpeech2 bổ sung | VietNote FP32 | 300 | 12,02% / 9,67% | 7,97% / 5,73% |
| ViMD | Google Chirp 3 | 100 | 10,93% / 9,09% | 7,96% / 7,15% |
| ViMD | VietNote FP32 | 100 | 10,93% / 9,75% | 7,96% / 7,22% |
| ViMD Bắc | Google Chirp 3 | 34 | 8,71% / 6,23% | 6,67% / 5,22% |
| ViMD Bắc | VietNote FP32 | 34 | 8,71% / 7,80% | 6,67% / 6,16% |
| ViMD Trung | Google Chirp 3 | 33 | 14,71% / 11,73% | 10,62% / 8,99% |
| ViMD Trung | VietNote FP32 | 33 | 14,71% / 13,65% | 10,62% / 9,81% |
| ViMD Nam | Google Chirp 3 | 33 | 9,93% / 9,89% | 7,00% / 7,68% |
| ViMD Nam | VietNote FP32 | 33 | 9,93% / 8,33% | 7,00% / 6,04% |
| Tập tổng hợp | Google Chirp 3 | 85 | 9,48% / 6,48% | 5,83% / 3,08% |
| Tập tổng hợp | VietNote FP32 | 100 | 9,43% / 13,32% | 5,67% / 6,44% |
| Tổng hợp sạch | Google Chirp 3 | 50 | 8,47% / 6,42% | 5,38% / 2,97% |
| Tổng hợp sạch | VietNote FP32 | 50 | 8,47% / 11,20% | 5,38% / 4,94% |
| Tổng hợp nhiễu | Google Chirp 3 | 35 | 10,96% / 6,57% | 6,48% / 3,24% |
| Tổng hợp nhiễu | VietNote FP32 | 50 | 10,38% / 15,44% | 5,96% / 7,94% |

SyER và CER thấp hơn là tốt hơn. GigaSpeech2 ban đầu và bổ sung là hai tập riêng. Tỷ lệ trên 600 đoạn mô tả riêng ChunkFormer. So sánh với cloud chỉ dùng phần có cùng đoạn và cùng tham chiếu. Kết quả VietNote lưu sẵn đến từ các chế độ cấp âm thanh hiện có và chỉ dùng đối chiếu độ chính xác. [Hình theo tập](../../../reports/stt-benchmark/figures/11-chunkformer-real-accuracy.svg)

## Chênh lệch theo cặp

| Tập | n | Mô hình đối chiếu | Chỉ số | ChunkFormer trừ đối chiếu, điểm % | CI theo cặp, điểm % |
| --- | ---: | --- | --- | ---: | --- |
| 100 đoạn ban đầu | 100 | Google Chirp 3 | SyER | +1,20 | -2,66 đến +4,45 · 95% |
| 100 đoạn ban đầu | 100 | Google Chirp 3 | CER | -0,34 | -4,13 đến +2,77 · 95% |
| 100 đoạn ban đầu | 100 | VietNote FP32 | SyER | +0,17 | -1,22 đến +1,56 · 95% |
| 100 đoạn ban đầu | 100 | VietNote FP32 | CER | +0,74 | -0,30 đến +1,80 · 95% |
| 100 đoạn ban đầu | 100 | VietNote INT8 | SyER | -0,89 | -2,34 đến +0,51 · 95% |
| 100 đoạn ban đầu | 100 | VietNote INT8 | CER | -0,32 | -1,43 đến +0,75 · 95% |
| 400 đoạn tiếng nói thật bổ sung | 400 | Google Chirp 3 | SyER | +4,20 | +2,48 đến +6,90 · 95% |
| 400 đoạn tiếng nói thật bổ sung | 400 | Google Chirp 3 | CER | +2,61 | +1,44 đến +4,19 · 90% |
| 400 đoạn tiếng nói thật bổ sung | 400 | VietNote FP32 | SyER | +1,91 | +0,33 đến +4,46 · 95% |
| 400 đoạn tiếng nói thật bổ sung | 400 | VietNote FP32 | CER | +1,67 | +0,64 đến +3,18 · 90% |
| Tổng hợp theo tập chung từng cặp | 85 | Google Chirp 3 | SyER | +3,00 | +0,16 đến +5,93 · 95% |
| Tổng hợp theo tập chung từng cặp | 85 | Google Chirp 3 | CER | +2,75 | +0,71 đến +4,81 · 95% |
| Tổng hợp theo tập chung từng cặp | 100 | VietNote FP32 | SyER | -3,89 | -6,99 đến -1,02 · 95% |
| Tổng hợp theo tập chung từng cặp | 100 | VietNote FP32 | CER | -0,77 | -2,77 đến +1,21 · 95% |

Trên 400 đoạn bổ sung, cận trên 95% của SyER ChunkFormer trừ Chirp 3 là **+6,90 điểm phần trăm**, vượt biên +3 điểm trong phân tích có điều kiện. Dùng bootstrap cũ theo đoạn cho 100 mẫu ban đầu, theo nhóm nguồn và vùng cho 400 mẫu bổ sung và theo câu nguồn cho tập tổng hợp. CI của tập thật bổ sung có điều kiện theo mã nhóm nguồn còn chưa xác minh. CER báo CI 90% hai phía theo quy ước cũ cho hai cận một phía 95%. Biên SyER +3 điểm và CER +1 điểm vẫn giữ nguyên. Các tiêu chí streaming và tài nguyên triển khai chưa thể nghiệm thu đầy đủ với đường offline.

## Nhiễu và thông tin đặt xe

| Mô hình | Địa chỉ đúng | Thực thể đúng | Số hoặc mã đúng | SyER sạch → nhiễu trên cùng 35 câu |
| --- | ---: | ---: | ---: | ---: |
| Google Chirp 3 | 28/34 | 60/85 | 6/14 | 7,57% → 6,57% |
| VietNote FP32 | 17/34 | 38/85 | 4/14 | 11,55% → 16,53% |
| ChunkFormer FP32 | 20/34 | 44/85 | 6/14 | 9,16% → 10,96% |

Ba cột thực thể dùng đúng 85 đoạn mà cả ba mô hình đã xử lý. Văn bản tham chiếu là kịch bản TTS, có giới hạn về độ giống cuộc gọi thật. [Hình nhiễu và thực thể](../../../reports/stt-benchmark/figures/12-chunkformer-noise-entities.svg)

## Thời gian và tài nguyên

- **Offline CPU.** RTF = tổng thời gian xử lý / tổng thời lượng audio nguồn. ChunkFormer dùng 811,7 s cho 5896,2 s audio. p50/p95 thời gian xử lý trọn tệp là 1059 / 3140 ms. Bao gồm đọc WAV tạm, tạo đặc trưng và giải mã. Không tính thời gian ghi WAV tạm hoặc khởi tạo model.
- **Cùng 500 đoạn mở rộng.** RTF ChunkFormer là 0,1209 và RTF VietNote FP32 fast-feed đã lưu là 0,2093. Hình đánh đổi lấy cả SyER và RTF của VietNote từ kết quả fast-feed đã lưu. Trong 85 đoạn có cả hai chế độ VietNote, transcript và điểm trùng nhau. Khác runtime và đồng hồ đo. VietNote dùng trung vị ba lượt theo đoạn, ChunkFormer dùng một lượt chính. Hai giá trị mô tả quy mô chi phí xử lý CPU trên máy tham chiếu.
- **Tài nguyên tiến trình.** CPU trung bình 144,9% với 100% tương đương một CPU logic. Peak working set **1243,8 MiB** gồm phần khởi tạo. File trọng số lưu đĩa **472,3 MB**. Dữ liệu trước không có phép đo RAM/CPU cùng phương pháp để đối chiếu trực tiếp.
- **Streaming.** Thời gian đến kết quả tạm đầu tiên và p50/p95 độ trễ hoàn tất streaming của ChunkFormer Large chưa có số liệu. Các biểu đồ streaming cũ giữ nguyên. [Hình đánh đổi offline](../../../reports/stt-benchmark/figures/13-chunkformer-offline-cost.svg) · [Phân bố thời gian offline](../../../reports/stt-benchmark/figures/14-chunkformer-offline-profile.svg)

## Tính đầy đủ và khả năng khái quát

Có **0/600** lỗi suy luận và **0/600** đầu ra rỗng ngoài nhóm lỗi. Bộ sàng lọc văn bản đánh dấu **40/600** đoạn cần xác minh vì khả năng thiếu hoặc lặp lời. Tỷ lệ transcript thiếu lời đã xác nhận chưa có vì các cờ chưa được nghe và đối soát. Các lỗi và đầu ra rỗng vẫn được chấm theo tham chiếu.

Nguồn huấn luyện có thể giao với tập đánh giá và chưa có dữ liệu đủ chi tiết để kiểm tra. Hình và khoảng tin cậy mô tả đúng tập đã chạy. Chưa có phép đo online trên đúng Large hoặc tải đồng thời trên máy triển khai.

## Quyết định

Trên 400 đoạn thật, ChunkFormer có SyER 11,61%, cao hơn 9,70% của VietNote FP32. Trên 85 đoạn tổng hợp chung, ChunkFormer đạt 9,48%, tốt hơn VietNote FP32 (13,37%) và vẫn nhiều lỗi hơn Chirp 3 (6,48%). Vì vậy lợi ích của Large hiện nằm ở xử lý offline và kết quả trên tập tổng hợp, chưa đủ để chọn Large cho luồng thoại đặt xe.

**Giữ Chirp 3 cho GSM-08.** ChunkFormer Large cung cấp thêm một lựa chọn nhận dạng trọn tệp trên CPU. Độ chính xác offline và RTF chỉ trả lời chất lượng phiên âm cùng chi phí tính toán trên máy tham chiếu. Giữ kết luận thay thế streaming ở mức **INCONCLUSIVE**. Small streaming là checkpoint riêng và chưa được benchmark. Bảng ONNX upstream về Large là bằng chứng tham chiếu của tác giả mô hình. Các số Phase 4 đến từ lượt chạy PyTorch trong nghiên cứu này.
