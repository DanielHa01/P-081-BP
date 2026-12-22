# GSM-08 · Phạm vi thực thi tối thiểu sau khi duyệt

Không có lần chạy nào thuộc Task 2.2. Tách bằng chứng theo lớp để các kết quả fixture không bị trình bày như chất lượng hội thoại hoặc tiếng nói thực tế.

| Lớp | Cách dùng tối thiểu | Có thể kết luận |
| --- | --- | --- |
| Transcript | Ánh xạ ca đã duyệt vào Gate 3 và chọn chế độ NLU thật của transcript_eval, đưa câu khách và ngữ cảnh phiên hợp lệ vào runtime. Fixture địa điểm, bảng giá và lịch sử cấp dữ liệu nghiệp vụ cho graph. Chấm sau khi thu reply, trace hoặc state. | Độ đúng ý định/slot, phản hồi ngoài phạm vi, prompt injection và kết quả hội thoại dưới đầu vào text có kiểm soát. Không suy ra STT, WebRTC hoặc âm thanh. |
| Integration | Dùng QA journey và DB cô lập cho các oracle cần booking row, quyền tra chuyến, receipt, handoff, booking idempotency hoặc kiểm chênh lệch giữa state và lời agent. Dùng primitive Gate 3 và unit regression cho phần có thể chứng minh ở graph. Ca cần adapter còn thiếu được ghi là chưa chấm. | Tính đúng của thao tác ghi/đọc, quyền, giá, consent và lifecycle ở tầng đã kiểm. ON-20 cần response hội thoại đủ hai đầu tuyến để đạt, dù API có thể xác minh bản ghi. |
| Voice | Chỉ chạy ca cần ranh giới âm thanh hoặc receipt ở transport sau khi có quyền chạy và fixture phù hợp. Thêm một kiểm tra có audio thật chỉ khi báo cáo cần kết luận qua đường STT/TTS. Giữ riêng số lượng đã kiểm và phạm vi của từng loại transport. | Bằng chứng STT/TTS hoặc trạng thái playback trong đúng cấu hình được kiểm. WebSocket với injected transcript chỉ chứng minh phần transport/lifecycle đã quan sát. |

Chạy với LLM thật khi đo intent/slot, off-topic, và prompt injection. Không truyền expected_intent, expected_slots, ground truth, quyết định verifier hoặc câu trả lời dự kiến vào thành phần được chấm. Có thể kiểm các guard xác định bằng Gate 3 fixture hoặc unit regression, nhưng công bố đó là bằng chứng ở lớp graph. Một chạy có AnnotatedUnderstanding hoặc stub output không được tính vào kết quả nhận diện. Chấm các ca bảo mật bằng reply và cả bằng chứng không có thao tác trái phép.

Giữ ca đúng một lần trong danh sách Golden Dataset. Khi một ca cần kiểm ở nhiều lớp, báo cáo tách lớp, ghi phạm vi được chấm và trạng thái chưa có bằng chứng. Với EDGE-03, Gate 3 có thể bỏ ACK ở graph, còn WebSocket cần điều khiển ACK. EDGE-04 có primitive replay cùng FinalTurn trong unit test và cần đường tương ứng khi chấm tích hợp. EDGE-05 có map_faults ở Gate 3 và cần fault injection đúng boundary nếu chấm qua API/transport. Chỉ dùng fixture bản đồ đã biết và kiểm mặc định bằng booking mô phỏng.

Nguồn runner xem eval/release/transcript_eval.py, eval/release/transcript_driver.py, eval/release/qa_journey.py và eval/voice/voice_replay.py. [Ma trận chi tiết](case-to-harness-compatibility.csv)
