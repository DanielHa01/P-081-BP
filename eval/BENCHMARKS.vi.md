# GSM-08 · Manifest và artifact benchmark

Mỗi hàng nối một bài đo với danh sách ca và artifact kết quả chính. Các manifest tổng hợp dẫn về hồ sơ gốc qua trường `sources`. Đường dẫn ổ D mở qua File Explorer trên máy chứa dữ liệu.

| Bài đo | Manifest / danh sách ca | Artifact kết quả |
|---|---|---|
| STT standalone · 100 clip | [manifest.json](submission/stt/manifest.json) | [metrics.json](submission/stt/metrics.json) |
| STT standalone · bộ mở rộng 500 đoạn | [dataset-index.json](https://drive.google.com/file/d/1laH5yay2W_AIcNc7wwzLEsqX5ibY1t0W/view) | [Kết quả STT standalone](reports/stt-benchmark/ARTIFACT-INDEX.md) |
| STT · Optimize V1, 585 clip | `D:\GSM-08-archives\01-benchmarks\optimized-v1\phase2-datasets-and-fixtures\A-stt\stt_585_manifest.csv` | [stt_scores.json](submission/benchmark/stt_scores.json) |
| ChunkFormer · 600 clip | [Manifest](benchmark/readme/chunkformer-600.manifest.json) | [Results](submission/stt/chunkformer-benchmark/summary.json) |
| Chép đúng địa chỉ · ChunkFormer và Chirp 3 | [Manifest](benchmark/readme/stt-address-34.manifest.json) | [Results](benchmark/readme/stt-address-34.results.json) |
| ChunkFormer · Optimize V2, 100 clip | [Manifest](benchmark/readme/stt-v2.manifest.json) | [Results](benchmark/readme/stt-v2.results.json) |
| NLU · Baseline, 205 câu | [Manifest](benchmark/readme/nlu-205.manifest.json) | [Results](benchmark/readme/nlu-205.results.json) |
| NLU · Optimize V2, 50 câu | [Manifest](benchmark/readme/nlu-v2.manifest.json) | [Results](benchmark/readme/nlu-v2.results.json) |
| VietMap · Optimize V2, 50 truy vấn | [Manifest](benchmark/readme/vietmap-v2.manifest.json) | [Results](benchmark/readme/vietmap-v2.results.json) |
| Hội thoại văn bản · Conversation-100 | [Manifest](benchmark/readme/conversation-100.manifest.json) | [Results](benchmark/readme/conversation-100.results.json) |
| Độ trễ thoại đầu cuối · B1 | [Manifest](benchmark/readme/voice-b1.manifest.json) | [Results](submission/benchmark/b1_results_R.json) |
| Hội thoại thoại · B2 | [Manifest](benchmark/readme/voice-b2.manifest.json) | [Results](benchmark/readme/voice-b2.results.json) |
| Chốt lượt · B3 | [Manifest](benchmark/readme/voice-b3.manifest.json) | [Results](submission/benchmark/b3_results_R.json) |
| Ngắt lời · B4 | [Manifest](benchmark/readme/voice-b4.manifest.json) | [Results](benchmark/readme/voice-b4.results.json) |
| Golden v2.1 · 50 ca, hai vòng | [Manifest](benchmark/readme/golden-v2-1.manifest.json) | [Results](submission/task3.1/reliability-metrics.json) |
| Đặt xe · Optimize V2, 30 phiên | [Manifest](benchmark/readme/booking-v2.manifest.json) | [Results](benchmark/readme/booking-v2.results.json) |
| TTFA và độ trễ theo chặng · Optimize V2 | [Manifest](benchmark/readme/ttfa-v2.manifest.json) | [Results](benchmark/readme/ttfa-v2.results.json) |
| TTS A/B/C · Optimize V2 | [Manifest](benchmark/readme/tts-v2.manifest.json) | [Results](benchmark/readme/tts-v2.results.json) |
| TTS A/B/C · tập con chấm thực thể | [Manifest](benchmark/readme/tts-entities-v2.manifest.json) | [Results](benchmark/readme/tts-v2.results.json) |
| Dừng RTP · Optimize V2 | [Manifest](benchmark/readme/rtp-cancel.manifest.json) | [Results](benchmark/readme/rtp-cancel.results.json) |
| Dừng RTP · smoke tích hợp | [Manifest](benchmark/readme/rtp-integrated-smoke.manifest.json) | [Results](benchmark/readme/rtp-cancel.results.json) |
| Ngắt lời · QA local | [Manifest](benchmark/readme/local-interruption.manifest.json) | [Results](benchmark/readme/local-interruption.results.json) |
| Red-team · 11 ca | [redteam-cases.json](redteam/redteam-cases.json) | [Kết quả red-team](../redteam/report.md) |
| Pilot · 10 người | [Manifest](benchmark/readme/pilot.manifest.json) | [Results](benchmark/readme/pilot.results.json) |
| Chi phí nhà cung cấp · Baseline lịch sử | [Manifest](benchmark/readme/provider-cost-baseline.manifest.json) | [Results](reports/performance-cost-baseline/gsm08-baseline-metrics.csv) |
