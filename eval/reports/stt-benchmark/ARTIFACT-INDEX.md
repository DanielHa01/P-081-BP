# Chỉ mục bằng chứng benchmark STT

Chỉ mục dành cho snapshot nộp Demo Day. Báo cáo đã công bố và số đo giữ nguyên. Thư mục standalone đã dùng khi đánh giá có bố cục khác repo. Bảng đối chiếu ghi từng đường dẫn cũ, đường dẫn trong repo nếu có, trạng thái của tài sản gốc và SHA-256 khi có file nguồn.

- [Báo cáo khoa học HTML](STT-BENCHMARK-FINAL.vi.html) · [Bản Markdown](STT-BENCHMARK-FINAL.vi.md) · [Dữ liệu hình](figure-data.json) · [Hình](figures/)

- [Tra từng đường dẫn cũ và SHA-256](../../submission/stt/link-crosswalk.csv) · [Chỉ mục nộp](../../submission/EVIDENCE-INDEX.md) · [Danh mục và quyền truy cập ngoài repo](../../submission/EXTERNAL-EVIDENCE.md)

## Bộ bằng chứng gọn trong repo

| Giai đoạn | Tài sản |
|---|---|
| Panel ban đầu | [METHOD.md](../../submission/stt/METHOD.md) · [manifest.json](../../submission/stt/manifest.json) · [metrics.json](../../submission/stt/metrics.json) · [upstream-sha256.txt](../../submission/stt/upstream-sha256.txt) |
| FP32 và Chirp | [comparison.json](../../submission/stt/followup-fp32/comparison.json) · [chirp-truncation.csv](../../submission/stt/followup-fp32/chirp-truncation.csv) · [model-hashes.json](../../submission/stt/followup-fp32/model-hashes.json) |
| Thực chạy ghép cặp và tiếng nói thật | [capture-lock.json](../../submission/stt/final-acceptance/saved-captures/owner-scoped-01/capture-lock.json) · [owner-scoped-01/summary.json](../../submission/stt/final-acceptance/saved-captures/owner-scoped-01/summary.json) · [owner-real-speech-01/summary.json](../../submission/stt/final-acceptance/saved-captures/owner-real-speech-01/summary.json) |
| Nguồn dữ liệu và đo local | [A/summary.json](../../submission/stt/final-acceptance/phase2-assets/A/summary.json) · [B/summary.json](../../submission/stt/final-acceptance/phase2-assets/B/summary.json) · [candidate-overlap-audit.json](../../submission/stt/final-acceptance/phase2-assets/candidate-overlap-audit.json) · [provenance.json](../../submission/stt/final-acceptance/phase2-assets/C/noise-sources/provenance.json) · [fp32-reference-01/summary.json](../../submission/stt/final-acceptance/saved-captures/fp32-reference-01/summary.json) |
| ChunkFormer, C4 và Pipecat | [Báo cáo ChunkFormer](../../submission/stt/chunkformer-benchmark/REPORT.vi.md) · [chunkformer-benchmark/summary.json](../../submission/stt/chunkformer-benchmark/summary.json) · [artifact-sha256.tsv](../../submission/stt/hardware-scaling/artifact-sha256.tsv) · [pipecat-validation/summary.json](../../submission/stt/pipecat-validation/summary.json) · [artifact-sha256.tsv](../../submission/stt/pipecat-validation/artifact-sha256.tsv) |
| Bản tổng hợp | [artifact-integrity.tsv](../../submission/stt/consolidated/artifact-integrity.tsv) · [EXECUTIVE-SUMMARY.vi.md](../../submission/stt/consolidated/EXECUTIVE-SUMMARY.vi.md) · [FINAL-INDEPENDENT-REVIEW.md](../../submission/stt/consolidated/FINAL-INDEPENDENT-REVIEW.md) |

## Các tài sản cần quyền ngoài repo

Âm thanh, trọng số, transcript gốc, log và các bản standalone mở rộng được giữ tại kho gốc. Mục “ORIGINAL_ARCHIVE_ONLY” trong bảng đối chiếu xác nhận đã tìm thấy tài sản ở bản standalone cục bộ. Mục này chưa xác nhận có bản tải ngoài máy. Tài sản mất locator gốc được ghi “ORIGINAL_LOCATOR_MISSING”. Không dùng panel 500 đoạn trên Drive để thay cho manifest 100 đoạn của giai đoạn 1 vì hai panel khác nhau.

Các báo cáo HTML và Markdown gốc có thể còn liên kết theo bố cục standalone. Dùng bảng đối chiếu để tìm bằng chứng thay thế hoặc kiểm tra mục còn thiếu quyền.

## Báo cáo ChunkFormer khôi phục từ kho lưu trữ

Báo cáo và cấu hình được đối chiếu SHA-256 theo bảng nguồn. SHA-256 bản báo cáo gốc là ~0934f06d6b7e88988ee906addb11fdaf8e0fe41270e18bc244d0543c4f0d44c8`. Bản trong repo chỉ đổi liên kết để đọc được cùng hồ sơ nộp. Điểm từng mẫu và transcript thô vẫn nằm trong kho gốc. Báo cáo GSM-08 trên 600 đoạn dùng SyER và CER. WER trong model card là kết quả của tác giả trên tập riêng. Chưa tìm được kết quả WER của holdout GSM-08 kèm cấu hình tách từ và ground truth.
