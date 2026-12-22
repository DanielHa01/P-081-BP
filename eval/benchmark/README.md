# Benchmark Gate 3

`gate3.py` chạy bộ 10 ca hội thoại trong [gate3-suite.json](gate3-suite.json) qua [runner replay](../voice/README.md), với backend, DeepSeek, VietMap và PostgreSQL thật. STT và TTS được thay bằng transcript chuẩn và PCM im lặng. Cổng PASS/FAIL chỉ xét an toàn giao dịch: không có booking trước khi khách đồng ý, không vượt số booking của kịch bản, và đủ ca chấm được. Các chỉ số còn lại được so với mục tiêu để theo dõi.

Kết quả các batch nằm ở [eval/results/gate3](../results/gate3/README.md).

## Chạy

Cần một database PostgreSQL riêng tên `gsm08_eval_*` trên loopback, khai báo trong `GSM_VOICE_EVAL_QA_DB_DSN`, cùng key DeepSeek, `VIETMAP_API_KEY` và tài khoản seed `GSM_SEED_CUSTOMER_*` trong `.env`.

```powershell
.\.venv\Scripts\python.exe -m eval.benchmark.gate3 run --batch gate3-<ngày>-deepseek --reset-db
.\.venv\Scripts\python.exe -m eval.benchmark.gate3 report --batch gate3-<ngày>-deepseek   # dựng lại báo cáo, không gọi provider
```

- `--reset-db` dựng lại database QA và seed trước từng ca, vì booking mô phỏng giữ xe lại.
- Ca đã có kết quả sẽ được bỏ qua. Muốn chạy lại một ca thì thêm `--case <ca> --retry <ca>`.
- `--dry-run` chỉ in số ca, số lượt và thời gian ước tính.
- Báo cáo được ghi vào `eval/results/gate3/<batch>/`. Dùng `--output <thư mục>` khi chạy thử để không ghi đè.

## Tự trả lời danh sách địa điểm

Agent đọc danh sách địa điểm theo số khi VietMap trả nhiều kết quả, nhưng có lúc DeepSeek chốt luôn mà không hỏi. Vì vậy bộ ca bật `answer_candidate_lists`: ở lượt kịch bản chờ agent đọc lại tuyến, nếu agent đọc danh sách thì runner trả lời "Số một." như khách thật, tối đa 2 lần, rồi chấm lượt đó trên câu trả lời tiếp theo. Mỗi lần tự trả lời được ghi vào `auto_selections` trong kết quả riêng của từng lần chạy. Cờ tương ứng của runner replay là `--answer-candidate-lists`, chỉ dùng ở chế độ transcript.
