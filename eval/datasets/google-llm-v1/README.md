# Dữ liệu kiểm tra voice booking hiện hành — Google + LLM v1

Kết quả cùng tên: [eval/results/google-llm-v1](../../results/google-llm-v1/report.md).

Nguồn scenario/expected hiện hành nằm trong [scenario tests A/B/C](../../../tests/test_voice/test_basic_booking_scenarios.py), [LLM dialogue tests](../../../tests/test_voice/test_llm_booking.py) và [provider doubles](../../../tests/test_voice/booking_fixtures.py). Các tests là kiểm tra triển khai, không phải một gold audio dataset đã được người dùng duyệt. Không sao chép fixture sang JSONL để tạo thêm nguồn nhãn cần duy trì.

Google live smoke dùng audio tổng hợp; text diagnostic chứa hội thoại proposed trong evidence. Bản ghi micro người thật do người dùng thử không tự được lưu thành dataset. Chưa có tập audio độc lập đủ điều kiện nghiệm thu WER/nhiễu/vùng giọng/EOS. Khi có manifest được duyệt, đặt ở đây và liên kết đúng run/config/hash trong results cùng tên; không suy ra dataset đã đầy đủ từ thư mục này.
