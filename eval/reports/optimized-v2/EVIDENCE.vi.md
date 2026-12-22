# Optimize V2 · Chỉ mục bằng chứng

[Báo cáo Markdown](OPTIMIZATION-REPORT.vi.md) · [HTML tự chứa](OPTIMIZATION-REPORT.vi.html?raw=true) · [Chỉ mục đánh giá của dự án](../../submission/EVIDENCE-INDEX.md)

Trang này công bố số liệu tổng hợp và tên chứng từ để đối chiếu với hồ sơ nội bộ. Không kèm log cuộc gọi, hồ sơ định danh, tệp âm thanh thô, đường dẫn máy cá nhân hoặc cấu hình bí mật.

<a id="nghiep-vu"></a>

## Nghiệp vụ và độ lặp lại

30 phiên giao dịch mô phỏng theo luồng chuẩn, 10 kịch bản lặp ba lần. Đưa văn bản đầu vào vào phiên QA, dùng điểm cuối theo bộ chấm cố định. Trong 30 phiên, 29 tạo booking, 24 đúng tuyến và có ủy quyền, 24 hoàn thành không chuyển người. Đón đúng 30/30, đến đúng 25/30, tổng 55/60 đầu tuyến. Consent hợp lệ 29/29; năm chuyến sai điểm đến được tính riêng. Quan sát 0 giao dịch trái phép và 0 giao dịch trùng. Thời gian đặt p50 99,4 giây trên 24 ca đúng. Pass¹/²/³ là 80%/70%/60%; sáu kịch bản đạt 3/3, ba đạt 2/3, một đạt 0/3.

Ước tính 0,0196 USD/phút kết nối hai đầu SFU và 0,043 USD/booking đúng; chưa có đơn giá Adaptive inference. Thời gian SFU kết nối hai đầu là 3.189,6 giây.

<a id="ttfa"></a>

## TTFA và nhịp phản hồi

Từ cuối tiếng khách đến âm đầu nghe ở client. 40 lượt được lên lịch, 15 lượt hợp lệ trong ba cuộc gọi. 25 lượt không có kết quả do lỗi kết nối trước media. p50 2,880 giây, p95 4,988 giây. Có 10 lượt PCM tăng dần và 5 lượt RTP; cần đọc cỡ mẫu khi so hai đường phát.

<a id="tts"></a>

## TTS A/B/C

Mỗi cấu hình hoàn thành 30/30 văn bản đã ghép. p50 tới âm dùng được là 1.616 ms Aoede unary, 247 ms Aoede streaming, 579 ms VieNeu. Chi phí mô hình lần lượt 0,02593, 0,02580 và 0,001064 USD/phút audio. VieNeu giảm 64,2% p50 so với unary, giảm 95,9% chi phí mô hình so với streaming và chậm hơn streaming. Khác môi trường chạy, chi phí ước tính. Khớp thực thể theo STT độc lập lần lượt 47/55, 44/55, 39/55. Chỉ số này là proxy khả năng nghe hiểu, không phải điểm tự nhiên.

<a id="media"></a>

## Media, chen lời và consent

Hai cặp PCM ghép ghi 5,084 → 3,989 giây và 3,170 → 2,834 giây đến âm đầu. Đối chứng RTP một lượt mỗi nhánh ghi thời gian dừng 2.104 → 326 ms; smoke tích hợp một lượt 248 ms. Phục hồi, ngắt nhầm và độ trễ đại diện còn chưa xác minh. Bản hợp nhất media dùng cho production chưa đạt cổng kiểm thử replica. [Hồ sơ hiệu lực](../../../docs/architecture/effective-production-architecture.md#7-ngắt-lời-endpointing-và-adaptive)

<a id="du-lieu"></a>

## Dữ liệu và cấu phần

[Danh mục dữ liệu](../../datasets/README.md) · [Nguồn Golden](../../submission/golden/DATASET-PROVENANCE.md) · [Tập STT và phương pháp](../../submission/stt/METHOD.md). Các số liệu nhận dạng, NLU, VietMap và Graph trong báo cáo thuộc từng cohort, không cộng thành một mẫu chung.

<a id="lich-su"></a>

## Các mốc lịch sử

[Production Baseline](../production-baseline/README.md) · [Optimize V1](../optimized-v1/README.md). Các bản biên tập trung gian và số đo nguyên bản vẫn được giữ trong kho hồ sơ.

<a id="runtime"></a>

## Nguồn triển khai và phạm vi áp dụng

[Kiến trúc hiệu lực](../../../docs/architecture/effective-production-architecture.md) và [hồ sơ production](../../../docs/project/production-runtime.md) lưu ranh giới giữa cấu hình đánh giá đã khóa, cấu hình vận hành và phần chờ duyệt.

## Đối soát hồ sơ nội bộ

| Nhóm | Tên chứng từ trong kho hồ sơ |
|---|---|
| [Nghiệp vụ & Passᵏ](#nghiep-vu) | `CHANGES.md` · `FINAL30-REPORT.md` · `final.json` · `manifest.json` · `reliability-review.md` · `trial-map.json` |
| [TTFA và nhịp phản hồi](#ttfa) | `TIMESTAMP-AUDIT.vi.md` · `VALIDATED-PILOT.vi.md` · `endpoint-scored.jsonl` · `ledger-48.json` · `manifest-frozen.json` · `ttfa-grouping-v2.json` · `ttfa-summary.json` · `waveform-matched-ttfa.json` |
| [TTS A/B/C](#tts) | `TTS-ABC.vi.md` · `WAV-LISTENING.vi.md` · `dataset.json` · `stt-scored.json` · `summary.json` |
| [Media và consent](#media) | `LIVE-RTP-VALIDATION.md` · `METHOD.vi.md` · `README.md` · `RESULT.vi.md` · `cancellation-summary.json` · `tests.txt` · `trials-frozen-v2.json` · `verify.out` |
| [Dữ liệu và cấu phần](#du-lieu) | `B-E-BENCHMARK.vi.md` · `EXTENDED-MATCHED-COMPARISON.csv` · `METHOD.vi.md` · `README.vi.md` · `REPORT-FINAL.vi.md` · `RESULTS.vi.md` · `freeze.json` · `gsm08_nlu_dataset.jsonl` · `map-cases.json` · `metrics.json` · `nlu-freeze.json` · `nlu-projected-summary.json` · `predictions.jsonl` |
| [Các mốc lịch sử](#lich-su) | `EVIDENCE-INDEX.md` · `EVIDENCE.vi.md` · `OPTIMIZATION-REPORT.vi.ARCHIVE-20261213.md` · `OPTIMIZATION-REPORT.vi.BASELINE-TO-V5.md` · `OPTIMIZATION-REPORT.vi.PREVIOUS.html` · `OPTIMIZATION-REPORT.vi.PREVIOUS.md` · `PHASE4A-REPORT.vi.md` · `SCORECARD.vi.md` · `gsm08_phase4a_goals.jsonl` · `text-summary-full.txt` · `voice-interaction-summary.json` |
| [Nguồn triển khai và phạm vi áp dụng](#runtime) | `REPLICA-REPORT.vi.md` · `effective_config.json` · `frozen-v5.log` · `operating-model.json` · `runtime-sources-sha256.txt` |

## Biểu đồ đi kèm

Các hình nằm trong thư mục figures của báo cáo hoặc dùng lại từ hồ sơ đã xuất bản trong repo. HTML nhúng hình để mở được ngoại tuyến. Digest của các hình mới được liệt kê trong [manifest](figures/manifest.json).
