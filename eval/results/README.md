# Kết quả đánh giá

Kết quả voice booking mới lưu trong vùng QA local. Xem [bàn giao backend](../../docs/project/BE_HANDOFF.md#xuất-bằng-chứng-benchmark-voice) để biết các mốc G02 và cách dựng lại báo cáo.

## Các bộ bằng chứng khác

| Nguồn | Đo gì |
|---|---|
| [Gate 2 thủ công](../gate2/README.md) | Prototype với 5 kịch bản và 13 lượt nói. Có WER/CER, intent, slot, địa chỉ và thời gian gọi STT. |
| [Google + LLM v1](google-llm-v1/report.md) | `google-live-smoke.json` ghi bằng chứng tích hợp chọn lọc. `llm-dialogue-diagnostic.json` ghi lượt/slot/trạng thái để chẩn đoán prompt. |
| [POC Hybrid](poc/report.md) | NLU trên hai tập text development/evaluation, mỗi tập 20 câu. `_summary.json` chứa metric, `_runs.jsonl` chứa kết quả từng câu, `_environment.json` và `provenance.json` ghi cấu hình và nguồn gốc. |
| [Agent template](template/README.md) | Kết quả của agent boilerplate. |
| [Báo cáo đánh giá Demo Day](report.md) | Báo cáo nộp sáu mục: [ma trận Chương 10](CHAPTER10-REQUIREMENT-MAPPING.md), [tuyên bố và nguồn](consolidated-claim-evidence.csv), [chỉ mục bằng chứng](../submission/EVIDENCE-INDEX.md). Kết quả pilot ở [docs/pilot](../../docs/pilot/results.md). |
| [Đối chiếu Gate 3 lịch sử](report.md#nghiệm-thu-gate-3) | Danh mục bằng chứng hiện có và dữ liệu còn cần thu trước pilot. |
| [Reliability](reliability/TEMPLATE.md) | Mẫu ghi kết quả thử mất mạng lúc xác nhận, tải lại trang, OTP hết hạn và lỗi bản đồ: phiên bản, thời điểm, cách khôi phục, số booking. |

Dataset và fixture theo nhóm nằm ở [eval/datasets](../datasets/README.md). [Provenance POC](poc/provenance.json) lưu hash và đường dẫn snapshot cho mục đích đối soát. Tài liệu về runtime lịch sử nằm ở [docs/history](../../docs/history/README.md).
