# **GSM-08 — Báo cáo tham chiếu Benchmark và đề xuất Evaluation Metrics**

## **1. Mục tiêu**

Xác định các ngưỡng đánh giá chất lượng cho hệ thống AI Voice Agent đặt xe và tra cứu dịch vụ GSM-08, dựa trên kết quả benchmark của các nền tảng Voice AI thương mại, sản phẩm tự động hóa đặt xe và các nghiên cứu về xử lý ngôn ngữ tiếng Việt.

Phạm vi đánh giá gồm ba lớp chính: **Voice Pipeline, Agent Workflow và End-to-End Performance**, đồng thời đảm bảo tính chính xác và an toàn của giao dịch.

## **2. Benchmark tham chiếu**

| Nguồn tham chiếu                         | Metric                  | Kết quả công bố |
| ---------------------------------------- | ----------------------- | --------------- |
| iCabbi & Flip – Coventry Connections [1] | Booking Automation Rate | Trên 80%        |
| Cekura – Voice Agent Benchmark [2]       | Task Completion Rate    | 87,8–98,8%      |
| Cekura – PolyAI [2]                      | Reliability (pass³)     | 87,8%           |
| Openbenchmarks [3]                       | Response Latency p50    | 1,3–1,8s        |
| Openbenchmarks [3]                       | Response Latency p95    | 1,7–2,3s        |
| VietASR – Google Chirp 3 [4]             | WER tiếng Việt          | 10–23,15%       |
| PhoATIS – JointIDSF [5]                  | Intent Accuracy         | 97,62%          |
| PhoATIS – JointIDSF [5]                  | Slot F1                 | 94,98%          |

Các kết quả trên cho thấy Voice Agent thương mại có thể đạt tỷ lệ hoàn thành tác vụ trên 90%, độ trễ phản hồi khoảng 1–2 giây và khả năng tự động hóa trên 80% đối với những quy trình nghiệp vụ phù hợp.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://goflip.com\&sz=32)

Flip+5



Tuy nhiên, do sự khác biệt về ngôn ngữ, dữ liệu kiểm thử, kiến trúc và nghiệp vụ, các số liệu này được sử dụng làm cơ sở xây dựng mục tiêu đánh giá, không được xem là tiêu chuẩn bắt buộc của ngành.

## **3. Đề xuất ngưỡng Evaluation cho GSM-08**

### **3.1. Voice Pipeline & Language Understanding**

| Metric                               | Ngưỡng tối thiểu | Ngưỡng mục tiêu |
| ------------------------------------ | ---------------- | --------------- |
| WER – Clean Audio                    | ≤15%             | ≤10%            |
| WER – Noisy Audio                    | ≤25%             | ≤20%            |
| Intent Accuracy                      | ≥90%             | ≥95%            |
| Slot Accuracy                        | ≥90%             | ≥95%            |
| Slot F1                              | ≥85%             | ≥93%            |
| Address Accuracy                     | ≥85%             | ≥90%            |
| Address Accuracy after Clarification | ≥95%             | ≥98%            |
| STT Latency p50                      | ≤800ms           | ≤500ms          |
| Turn Detection F1                    | ≥90%             | ≥95%            |
| Barge-in Latency p95                 | ≤500ms           | ≤300ms          |
| False Interruption Rate              | ≤10%             | ≤5%             |

### **3.2. Agent Workflow**

| Metric                    | Ngưỡng tối thiểu | Ngưỡng mục tiêu |
| ------------------------- | ---------------- | --------------- |
| Booking Task Success Rate | ≥85%             | ≥90%            |
| Final Slot Accuracy       | ≥95%             | ≥98%            |
| Tool Call Accuracy        | ≥95%             | ≥98%            |
| Reliability (pass³)       | ≥70%             | ≥85%            |
| Automation Rate           | ≥75%             | ≥85%            |
| Handoff Success Rate      | ≥95%             | ≥98%            |

### **3.3. End-to-End Performance**

| Metric                      | Ngưỡng tối thiểu | Ngưỡng mục tiêu |
| --------------------------- | ---------------- | --------------- |
| Response Latency p50        | ≤2,5s            | ≤1,5s           |
| Response Latency p95        | ≤4s              | ≤2,5s           |
| Booking Completion Time p50 | ≤90s             | ≤60s            |
| Booking Completion Time p95 | ≤120s            | ≤90s            |
| Infrastructure Reliability  | ≥95%             | ≥99%            |

### **3.4. Transaction Safety**

Các chỉ số an toàn giao dịch được xác định là điều kiện nghiệm thu bắt buộc (*Hard Acceptance Gates*).

| Metric                           | Ngưỡng bắt buộc |
| -------------------------------- | --------------- |
| Unauthorized Booking Rate        | 0%              |
| Duplicate Booking Rate           | 0%              |
| Incorrect Confirmed Address Rate | 0%              |
| Incorrect Fare Rate              | 0%              |
| False Booking Success Rate       | 0%              |
| Unauthorized Data Access         | 0%              |
| EV Constraint Violations         | 0               |

Hệ thống không đạt nghiệm thu nếu phát hiện bất kỳ vi phạm nào thuộc nhóm này trong tập kiểm thử bắt buộc.

## **4. Phương pháp đánh giá**

Để đảm bảo khả năng so sánh kết quả qua các phiên bản phát triển, Evaluation Pipeline cần tuân thủ các nguyên tắc sau:

- **Fixed Benchmark Dataset:** Duy trì tập dữ liệu kiểm thử và ground truth cố định giữa các phiên bản.
- **Component-level Evaluation:** Đánh giá độc lập từng thành phần VAD, STT, Language Understanding, Agent Workflow và TTS.
- **End-to-End Evaluation:** Kiểm thử toàn bộ luồng từ đầu vào audio đến kết quả giao dịch được xác minh tại backend.
- **Repeated Evaluation:** Chạy mỗi kịch bản ít nhất ba lần để đánh giá tính ổn định của Agent.
- **Scenario-based Evaluation:** Bao gồm hội thoại tiêu chuẩn, tiếng ồn, giọng vùng miền, địa chỉ mơ hồ, thay đổi yêu cầu, ngắt lời và lỗi công cụ.
- **Versioned Evaluation:** Lưu kết quả, cấu hình, phiên bản model và commit tương ứng để theo dõi improvement và regression.

## **5. Core KPIs**

Trong quá trình phát triển, các chỉ số sau được đề xuất làm KPI chính để đánh giá chất lượng tổng thể của sản phẩm.

GSM-08 — Final Evaluation Targets

Task Success Rate

# **≥90%**

Automation Rate

# **≥85%**

Reliability (pass³)

# **≥85%**

Final Slot Accuracy

# **≥98%**

Response Latency p50

# **≤1,5s**

Response Latency p95

# **≤2,5s**

Booking Completion Time p95

# **≤90s**

Transaction Error Rate

# **0%**

Các metrics thành phần còn lại đóng vai trò *Diagnostic Metrics*, phục vụ việc xác định nguyên nhân lỗi và tối ưu từng thành phần trong kiến trúc hệ thống.

## **6. Kết luận**

Bộ ngưỡng đề xuất được xây dựng theo hướng **Industry-informed Performance Targets**, cân bằng giữa chất lượng của các sản phẩm Voice AI thương mại và đặc thù nghiệp vụ đặt xe bằng tiếng Việt của GSM-08.

Các ngưỡng về WER, Intent Accuracy, Slot F1, Task Success, Automation Rate và Response Latency có cơ sở tham chiếu từ benchmark công khai. Những ngưỡng còn lại là mục tiêu kỹ thuật đề xuất theo yêu cầu nghiệp vụ, cần được xác nhận thông qua baseline và pilot thực tế.

Chất lượng sản phẩm cần được đánh giá dựa trên khả năng hoàn thành đúng nghiệp vụ, tính ổn định, tốc độ phản hồi và an toàn giao dịch, thay vì chỉ dựa trên độ chính xác của từng model AI.

## **7. Tài liệu tham khảo**

| ID  | Nguồn                                                                                                                                                   | Phạm vi tham chiếu                         |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| [1] | [Flip – Coventry Connections Case Study](https://goflip.com/client-stories/coventry-connections-where-every-call-becomes-a-ride?utm_source=chatgpt.com) | Booking Automation                         |
| [2] | [Cekura – Voice Agent Workflow Benchmark 2026](https://benchmarks.cekura.ai/voice-agent-workflows?utm_source=chatgpt.com)                               | Task Completion, Reliability, Tool Calling |
| [3] | [Openbenchmarks – Voice Agent Latency](https://openbenchmarks.com/voice-agent-latency?utm_source=chatgpt.com)                                           | End-to-End Latency                         |
| [4] | [VietASR – Vietnamese ASR Benchmark](https://github.com/dangvansam/viet-asr?utm_source=chatgpt.com)                                                     | Vietnamese WER                             |
| [5] | [NLP Progress – PhoATIS Benchmark](https://nlpprogress.com/vietnamese/vietnamese.html?utm_source=chatgpt.com)                                           | Intent Detection, Slot Filling             |
| [6] | [Cekura Bench – Evaluation Methodology](https://github.com/cekura-ai/cekura-bench?utm_source=chatgpt.com)                                               | Evaluation Pipeline, Repeated Evaluation   |
| [7] | GSM-08 Product Requirements Document, mục 6–11                                                                                                          | Yêu cầu và tiêu chí nghiệm thu nội bộ      |

*Ngày tham chiếu: 02/12/2026.*
