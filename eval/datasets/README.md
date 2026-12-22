# Dữ liệu đánh giá

[Manifest và artifact theo từng bài đo](../BENCHMARKS.vi.md)

Tên thư mục khớp với `eval/results/<cùng-tên>/`; xem [kết quả](../results/README.md). Tên nhóm thể hiện pipeline hoặc phạm vi đánh giá, không ngầm xác nhận chất lượng.

| Nhóm | Dữ liệu | Kết quả tương ứng |
|---|---|---|
| [Golden v2.1](../submission/golden/DATASET-PROVENANCE.md) | 50 ca có nhãn, gồm 30 ON, 15 OFF và 5 EDGE | [Phạm vi](../submission/golden/EVALUATION-SCOPE.vi.md) · [Biên nhận duyệt bộ](../submission/golden/OWNER-REVIEW.csv) |
| [vn-transcript-v1](vn-transcript-v1/README.md) | 240 ca hội thoại văn bản; tách riêng các cohort nhỏ theo phép thử | [Kết quả và mẫu số](vn-transcript-v1/README.md) |
| [Golden starter](golden-starter/manifest.json) | Manifest và ví dụ cho bộ công cụ | Mẫu khởi đầu; xem phạm vi trong manifest |
| [google-llm-v1](google-llm-v1/README.md) | Scenario/fixture hiện hành trong tests; chưa có gold audio benchmark độc lập | [google-llm-v1](../results/google-llm-v1/report.md) |
| [poc](poc/README.md) | 40 text proposed và manifest 20 clip public của POC cũ | [poc](../results/poc/report.md) |
| [template](template/README.md) | Fixture agent boilerplate, không phải voice booking | [template](../results/template/README.md) |

Manifest, nhãn và hash giữ nguyên byte khi chuyển thư mục. Audio/weights và bản audit gốc có path cá nhân không đưa vào Git; không download lại hoặc tự sửa đường dẫn cá nhân trong bản gốc. Raw evidence có thể còn tên đường dẫn cũ: dùng mapping trong provenance để tìm vị trí hiện tại, không coi dữ liệu đã di chuyển là một benchmark mới.

Nhóm `poc` giữ bản POC Hybrid cuối cùng. Thử nghiệm local/Whisper/PhoWhisper và các bản trước Hybrid chỉ giữ trong `.archive/` ignored để audit; không còn là nhóm dataset/result độc lập trong cây hiện hành. `google-llm-v1` là bộ dữ liệu của đường thoại Google/LLM trước LiveKit production.


[Optimize V2](../reports/optimized-v2/OPTIMIZATION-REPORT.vi.md) phân biệt quy mô kho dữ liệu với các cohort thực sự chấm STT, NLU, VietMap, TTS và nghiệp vụ. Chưa có ánh xạ từng ca Golden với tất cả phép đo Optimize V2.
