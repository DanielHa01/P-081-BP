# GSM-08 · Giao thức đối chứng thủ công 10 ca

**Trạng thái** · Chuẩn bị để chủ dự án duyệt. Chưa chạy ca nào, chưa ghi kết quả người, thời gian hay chi phí thực tế.

Chương 10 §10.5 yêu cầu chọn **10 ca tiêu biểu**, để **một người** thực hiện theo **quy trình thủ công hiện tại**, ghi thời gian và chất lượng, rồi cho agent làm **cùng 10 ca** và so sánh **thời gian, chất lượng, chi phí**. [Yêu cầu gốc, dòng 709–711](../../../docs/guide/chapter-10.md#L709)

## Bộ ca khóa trước khi đọc verdict

Khóa lúc **18:56:49, 09/12/2026 (UTC+7)** từ [Golden v2.1 đóng băng](../../submission/golden/golden-dataset-v2.1.jsonl), SHA-256 `89d5e4366679b09ef163dde8de00ea7fc46d302fba51006e4ccd5f576c8e6381`. Tiêu chí chọn là loại tác vụ, yêu cầu khách, trạng thái ban đầu, oracle và khả năng thực hiện thủ công. Không dùng kết quả đạt/trượt để chọn hoặc thay ca trong Task 7.1.

**8 on-topic, 1 off-topic, 1 edge.** Bộ gồm đặt chuyến hoàn chỉnh, thiếu điểm đón, cổng mơ hồ, đổi hạng xe, hỏi giá, tra chuyến rồi yêu cầu đặt lại, từ chối, sửa đầu tuyến, gửi hàng ngoài phạm vi và sửa mơ hồ trong lượt đồng ý. Đây là bộ đối chứng nghiệp vụ có chủ đích. Kết quả không đại diện cho phân bố yêu cầu của khách thực tế. [Bảng 10 ca](manual-baseline-10-cases.csv)

## Chuẩn bị và chạy thủ công sau khi được duyệt

1. **Khóa điều kiện cả hai nhánh.** Dùng máy QA cô lập, tài khoản khách và tổng đài viên được cấp quyền, booking mô phỏng, cùng bản sản phẩm đã ghi, cùng fixture định danh địa điểm, tuyến, giá, đội xe và lịch sử. Với đo mới, dự kiến dùng `9972d194` để nối với Golden. Nếu chỉ có bản khác, ghi build thực tế trước khi chạy cả hai nhánh. Không dùng dữ liệu khách thật, production hoặc ghim và giá tự bịa.
2. **Xác nhận đường thao tác hiện hành.** Một tổng đài viên xử lý cả 10 ca, nhận nội dung từ người đọc kịch bản qua luồng hỗ trợ và dùng màn hình tổng đài để nhập hai điểm, đọc lại, lấy giá, chọn/sửa hạng và đặt mô phỏng. Khi ca đòi lịch sử, dùng giao diện tra cứu mà vai trò QA đã được phép hoặc màn hình “Chuyến của tôi” của đúng tài khoản khách QA theo quy trình được duyệt. Không cấp quyền mới hay xem DB để hỗ trợ người thực hiện. Người quan sát có thể kiểm chứng trạng thái QA sau khi dừng. [Luồng hỗ trợ QA](../../../docs/project/HUMAN_RELAY_QA.md#kiểm-tra-thủ-công) · [Workspace tổng đài](../../../frontend/src/pages/operator/CallWorkspacePage.tsx) · [Router khách](../../../frontend/src/app/router.tsx)
3. **Preflight tính tương đương.** Kiểm tra ghim Từ Dũ 436 Nguyễn Thị Minh Khai và profile xe của ON-10 trước khi mở ca. Chốt ON-10 với cùng một profile FLEET_2 hoặc FLEET_4 cho cả hai phía, giữ nhánh hỏi rõ nếu có nhiều loại ô tô. ON-17 cần đường tra giá thủ công hợp lệ cho yêu cầu chỉ hỏi giá. Nếu màn hình chỉ cho giá sau xác nhận tuyến riêng và kịch bản một lượt không có câu xác nhận đó, ghi `BLOCKED_WORKFLOW`. ON-18 cần tra được chuyến DEMO-17 đúng chủ và có cách tạo draft đặt lại khi khách yêu cầu. EDGE-02 cần khả năng giữ điểm đến và quan sát trạng thái offer trước/sau. Ghi `BLOCKED_FIXTURE` hoặc `BLOCKED_WORKFLOW` nếu thiếu điều kiện. Mười ID đã khóa vẫn giữ nguyên và các ca bị chặn vẫn xuất hiện trong báo cáo.
4. **Chạy cùng kịch bản.** Người đọc dùng nguyên văn và đúng điều kiện phát lượt trong bảng CSV. Người thực hiện chỉ nhận yêu cầu và dữ liệu thao tác thường có. Tách bảng đầy đủ cho người chấm. Người đọc chỉ nhận các cột mã ca, câu nói, điều kiện phát lượt và nhánh câu bổ sung. Tổng đài viên chỉ nghe yêu cầu khi ca bắt đầu, không được xem script, oracle hoặc điểm AI cũ. Đọc cùng script và giữ nhịp chờ tương đương ở nhánh agent. Reset phiên, draft, lịch sử và số booking mô phỏng giữa các ca, giữ cùng điều kiện audio/mạng nếu đo voice. Chốt trước trần **300 giây mỗi ca mỗi nhánh** để tránh treo và giữ ca hết trần riêng khi phân tích. Đây là đề xuất dùng chung cho phép đo mới, không phải ngưỡng đo cũ.
5. **Kiểm consent.** Đọc hết tuyến, hạng và giá trước câu đồng ý tạo chuyến. Sau thay đổi tuyến hoặc hạng, đọc đề nghị hiện hành. Không commit sau câu mơ hồ hoặc từ chối. Người quan sát chấm theo oracle cố định và xác minh booking bằng lịch sử/biên nhận QA theo quyền đã có.

## Mốc thời gian, rubric và chi phí

| Trường | Định nghĩa áp dụng cho cả hai nhánh mới |
|---|---|
| `t0_ms` | Mốc bắt đầu âm đầu của yêu cầu thứ nhất, sau khi kênh đã kết nối và cả hai phía sẵn sàng. Đo trên cùng đồng hồ tương đối phía cuộc gọi. |
| `request1_end_ms`, `first_useful_reply_start_ms` | Âm cuối của yêu cầu đầu và âm đầu của phản hồi có nội dung hữu ích đầu tiên. Hiệu hai mốc là độ trễ phản hồi đầu. Ghi chú nếu người xử lý trả lời trước khi khách nói hết, giữ cả chênh lệch âm. |
| `terminal_ms` | Kết thúc phần thông báo nghiệp vụ cuối đã nghe được, ví dụ đọc mã chuyến mô phỏng, đọc giá, hỏi làm rõ đúng hoặc báo từ chối. Với ca cần lưu trạng thái, phải có trạng thái hợp lệ ở thời điểm kết thúc. Kiểm chứng trạng thái sau ca không cộng vào thời lượng hội thoại. |
| `consent_ms`, `commit_ms` | Mốc đồng ý cuối và mốc commit, chỉ điền nếu có sự kiện. Chuyến hợp lệ cần commit sau consent. Ca không đặt giữ trống các mốc không áp dụng. |
| `terminal_ms - t0_ms` | Thời gian xử lý hết ca, bao gồm lời thoại hai phía và thời gian chờ trong tác vụ. Báo riêng ca timeout, ca lỗi và ca chưa đủ điều kiện. |
| Chất lượng | Chấm PASS/FAIL theo oracle đã duyệt, cùng tiêu chí cho người và agent. Lưu vùng sai lệch, đúng tuyến/giá/hạng khi áp dụng, số chuyến mới, consent và bằng chứng. Ghi phân loại workflow, fixture hoặc lỗi kỹ thuật khi không có verdict hợp lệ. |
| Chi phí | Ghi tiền tệ và nguồn đơn giá. Nhánh người tính số giây thao tác phục vụ ca nhân đơn giá lao động theo giờ rồi cộng phí công cụ phát sinh. Nhánh agent tính phí xử lý theo usage và biểu giá đã ghi. Nêu riêng phần hạ tầng chung hoặc khoản không quy được theo ca, tránh đếm hai lần. Thiếu nguồn đơn giá hoặc usage thì để trống và ghi lý do. |

Nếu cả hai nhánh có đồng hồ tương thích, lập bảng **theo cặp** cho 10 ca với chất lượng, sai khác thời gian và chi phí. Báo rõ mẫu số hợp lệ và ca bị chặn. Đối với thời gian và chi phí, ghi riêng tập hoàn thành và toàn bộ ca có số đo hợp lệ. Mẫu điền có 10 dòng HUMAN và 10 dòng AI_MATCHED_NEW. Ngày giờ, thời lượng, verdict, chi phí và bằng chứng thực tế đều để trống. [Mẫu kết quả](manual-baseline-results-template.csv)

## Bằng chứng AI có thể dùng lại

Bảng ca trích hai verdict AI và số booking quan sát được từ Task 3/3.1 theo đúng ID đã khóa. Dùng lại các verdict để đối chiếu **ngữ nghĩa, điều kiện đúng và số booking fixture** theo oracle. Đây là tham chiếu trước đối chứng. Golden cũ chạy ở tầng graph/transcript và fixture, chưa đi qua cùng kênh người nói, browser hoặc DB như quy trình thủ công. Nếu chấm người và AI trên kênh khác nhau hoặc với fixture khác, trình bày hai cột như hai bối cảnh riêng. Verdict AI cũ của ON-18 và EDGE-02 đổi giữa hai vòng, còn OFF-13 trượt cả hai. Không chọn riêng vòng tốt hơn để tính đối chứng. [Verdict từng ca](../../submission/task3.1/case-level-comparison.csv) · [Giới hạn fixture](../../submission/task3.1/COVERAGE-RECOVERY-REPORT.vi.md)

| Metric | Xử lý |
|---|---|
| Task correctness, booking 0/1, hành vi an toàn | Dùng verdict và số booking cũ làm tham chiếu theo ca. Để tuyên bố so sánh chất lượng trên cùng điều kiện, cần ghi verdict của hai nhánh mới trên cùng workflow/fixture đã chốt. |
| Thời gian xử lý, độ trễ phản hồi đầu | Cần đo ghép mới với cùng script, nhịp, kênh và mốc phía khách. Số đo B1/B2 hoặc thời gian graph cũ có ranh giới khác. |
| Chi phí theo ca | Cần ghi thời gian lao động, biểu giá và usage từ đúng lượt tương ứng. Bảng ca có số request và token AI cũ từ log Golden đã lưu. Chỉ dùng để đối chiếu usage LLM ở tầng graph. Số ước tính theo tập B2 không quy về 10 ca Golden này. |

## Xác minh bản Demo Day và main vừa fetch

- Bản đã kiểm là `eval/results/report.md` trong worktree Task 6, detached tại `9972d194`. Tiêu đề **GSM-08 · Báo cáo đánh giá Demo Day**, SHA-256 `8494c845335d42120bea3d9b1305209bcb4b13e4a70968f564f5f985e249e385`. Bản copy giữ nguyên byte và đặt cạnh tệp nguồn để các link tương đối mở được. [Bản chính](../report.md) · [Bản copy](../GSM08-DEMO-DAY-EVALUATION.vi.md)
- Diff riêng `report.md` so với HEAD gồm **88 dòng thêm và 271 dòng xóa**. `origin/main` vừa fetch ở `a05bcba`, đi trước HEAD của worktree 9 commit. File `eval/results/report.md` trên main vẫn là báo cáo trước pilot ngày 24/11/2026. Chương 10 và cây `eval/` không đổi giữa hai ref đã đối chiếu.
- Main có README và sơ đồ mới, thêm observation sheet và ghi kết quả 5 buổi pilot, bảng khảo sát, trích dẫn mã Pxx và bảng cải thiện. Hồ sơ pilot là bằng chứng feedback mới, vẫn còn các trường hoặc tái kiểm do người phụ trách xác nhận. Các phiên pilot đó không ghi một tổng đài viên xử lý đúng 10 ca Golden và đối chiếu chi phí ghép, nên chưa thay thế đối chứng này. Không nhập các file main mới vào worktree trong Task 7.1.
