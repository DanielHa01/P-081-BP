# GSM-08 Performance & Cost Baseline

Bài đo hiệu năng và chi phí của cấu hình QA trước đây. So chi phí theo số phiên và provider trong báo cáo. Chi phí của cấu hình production hiện tại cần đo riêng.

- [B?o c?o HTML ti?ng Vi?t](gsm08-performance-cost-baseline.vi.html)
- [B?ng s? li?u baseline](gsm08-baseline-metrics.csv)
- [Review ??c l?p c?a Codex 2](REVIEW.md)

B?o c?o ??i chi?u l??t ch?y l?i 1 phi?n v?i l??t 5 phi?n ??ng th?i tr?n c?ng k?ch b?n ??t xe C?n Th?. Th? m?c evidence ch?a s? li?u t?ng h?p v? ??n gi?. Ti?n t? archive ch? ??n b?n l?u n?i b? g?m log v? usage chi ti?t.

D?ng l?i ngo?i tuy?n v?i Python 3.11+ v? Matplotlib 3.10.7 b?ng l?nh `python -B build-baseline.py --archive-root <path-to-archive>`. Tham s? archive-root tr? v?o b?n l?u rapid-performance-cost hi?n c?, ch?a stage1-replay, stage5 v? stage5-spans. Th? m?c stt-feasibility c?ng c?p ch?a h? s? h? t?ng, ??n gi? v? helper Figure4Paper.
