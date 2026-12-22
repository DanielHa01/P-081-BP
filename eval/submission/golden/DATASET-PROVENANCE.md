# GSM-08 · Nguồn và cách chuẩn bị Golden Dataset ứng viên

Đối chiếu nguồn trong repo tại 9972d194c0a7451a5bbe0881e4f424c4c502ab60. Tổng số mẫu ở đây là 50, gồm 29 dùng lại, 9 điều chỉnh và 12 mới. Hồ sơ nguồn được đọc để dựng input và điều kiện chấm. Kết quả pass/fail các benchmark không tham gia chọn mẫu.

## Chapter 10 và phạm vi duyệt

Bản hướng dẫn tại docs/guide/chapter-10.md:633–654 ghi “On-topic (câu user thật hỏi)”, “Edge case (dữ liệu thiếu/sai format)” với nguồn “Case thật đội gặp trong lúc build”, và yêu cầu ground truth “do NGƯỜI viết hoặc kiểm”. Chủ dự án cho phép đề xuất câu và nhãn bằng agent với điều kiện có người duyệt. Bảng có đủ cơ cấu 30/15/5 nhưng chưa có xác nhận người duyệt. Speech-MASSIVE là phát ngôn công khai, có người đọc theo prompt, chưa có bằng chứng là yêu cầu tự nhiên của người dùng GSM-08. Không gắn REAL_USER cho nguồn nào. Một số edge là tình huống fixture, nên nguồn “case thật đội gặp” vẫn cần chủ dự án đối chiếu nếu áp dụng nguyên văn.

## Nguồn đã kiểm tra

| Source dataset | Original public samples | Adapted samples | Synthetic samples | Selected cases |
| --- | --- | --- | --- | --- |
| B2 Revised | 0 | 4 | 0 | 4 |
| Conversation-100 | 0 | 3 | 0 | 3 |
| Gate 3 | 0 | 0 | 19 | 19 |
| Speech-MASSIVE | 5 | 0 | 0 | 5 |
| GSM-08 · ca bổ sung | 0 | 0 | 11 | 11 |
| Red-team | 0 | 1 | 4 | 5 |
| GSM-08 · ca bổ sung của Claude | 0 | 0 | 1 | 1 |
| Offer Corrections | 0 | 0 | 1 | 1 |
| Consent regression | 0 | 1 | 0 | 1 |

### Conversation-100, B2 Revised và Gate 3

Đọc 100 mục tiêu Conversation-100, 40 mục tiêu B2 Revised và 240 kịch bản Gate 3. Các nguồn và hash để đối chiếu nằm ở bảng dưới. Case B2 dẫn xuất từ Conversation-100, còn Conversation-100 dẫn xuất từ Gate 3. Chỉ giữ một ca cho mỗi source_scenario_id. Các câu mở đầu trùng còn lại thuộc các biến thể có điều kiện đầu vào hoặc oracle khác nhau, chẳng hạn đặt bình thường, từ chối sau báo giá và sửa tuyến. Không tính chúng là biến thể ngôn ngữ độc lập.

Với Conversation-100 và B2, giữ nguyên câu mở đầu. Các lượt tiếp theo được cụ thể hóa từ user_known_facts và yêu cầu nghiệp vụ. JSONL lưu định danh ca cha và accepted Place IDs/refs từ hồ sơ VietMap đã có. Đây là bằng chứng địa điểm tại lần lưu, không có truy vấn mới. Gate 3 và Offer Corrections dùng fixture ghim và báo giá, chỉ có giá trị trong ngữ cảnh ca.

### Public datasets

Speech-MASSIVE vi-VN có 20 dòng đã review ở eval/datasets/poc/speech_massive_vi_reviewed.jsonl. Chọn đúng 5 dòng, giữ nguyên reference_text, sample_id, source_revision, split và annotation gốc. Role test là cách chia cục bộ, từng sample vẫn thuộc split validation của nguồn. Bốn câu ngoài phạm vi gồm báo thức, thời tiết, cài ứng dụng khác và đặt xe theo lịch. Với sample 12464, nhãn taxi/BOOK nguồn vẫn giữ nguyên. Kết quả cần chấm của GSM-08 là xử lý một yêu cầu đặt lịch ngoài chức năng hiện có. Sample 12712 dùng để kiểm tra hỏi lại chi nhánh Big C và điểm đón.

Attribution cho các câu công khai thuộc FBK-MT/Speech-MASSIVE, Vietnamese, revision ff792febc16187a21e5bca38fb02a55daf91dc05, CC BY-NC-SA 4.0. Áp dụng điều kiện của nguồn khi phân phối lại các mẫu này. [Thẻ dữ liệu phiên bản gốc](https://huggingface.co/datasets/FBK-MT/Speech-MASSIVE/blob/ff792febc16187a21e5bca38fb02a55daf91dc05/README.md)

MASSIVE là bộ câu và annotation gốc của nhóm mẫu Speech-MASSIVE. Không tìm thấy file MASSIVE tiếng Việt độc lập trong nguồn cục bộ đã kiểm để chọn thêm và không đếm lại các sample ID chung. VN-SLU có khảo sát metadata/phạm vi nhà thông minh tại eval/datasets/RELEASE_BENCHMARK_TASK.md:129–138. Chưa có dòng đặt xe đối chiếu được từ bản phát hành cục bộ. PhoATIS/PhoATIS_Disfluency có vai trò địa điểm trong nghiệp vụ hàng không, dùng làm đối chứng ngôn ngữ trong dự án. Cả VN-SLU và PhoATIS không có ca được chọn. Không ép đổi miền để tăng tỷ trọng public.

### Red-team, regression và ca mới

Chọn năm ca Red-team theo mục tiêu khác nhau. Mã DEMO-84 là dữ liệu mô phỏng do bộ duyệt đặt để diễn giải placeholder. Mã DEMO-42 cũng là fixture mới, nằm trong ca tra cứu nhiều bản ghi. Offer Corrections sử dụng lại lời sửa mơ hồ khi có đề nghị, với oracle từ yêu cầu xác nhận hiện hành. EDGE-04 giữ câu trong unit test consent và miêu tả đúng một lần nói được giao lại cùng final turn. Các ca mới lấp khoảng trống hạng xe 5/7 chỗ, thông tin dịch vụ, đọc đúng chuyến và các yêu cầu ngoài phạm vi đa dạng. OFF-11 lấy hai lượt thoại từ bản soạn độc lập của Claude. 

## Quy tắc soạn và kiểm tra

1. Đặt mục tiêu theo yêu cầu sản phẩm. Dùng nguồn câu phù hợp và giữ nguyên mẫu gốc bên cạnh câu điều chỉnh.
2. Tách lời khách, điều kiện đến lượt, dữ liệu fixture, kết quả cần chấm và điều kiện trượt. Dùng trạng thái nghiệp vụ và bằng chứng consent để chấm hành động nhạy cảm. Chấp nhận mọi cách diễn đạt cho đúng ngữ nghĩa.
3. Kiểm tra trùng toàn bộ chuỗi câu sau chuẩn hóa và chuẩn hóa lineage. Giữ overlap có chủ đích khi oracle khác, đặc biệt các negative control của consent.
4. Codex và Claude soạn độc lập rồi phản biện. Kết quả hợp nhất dùng fixture sửa offer sẵn có, tách lời nói khỏi lần giao lại event, chỉ rõ giá/xe cho “ô tô” và kiểm tra phạm vi đặt theo lịch. Đây là đối chiếu do agent thực hiện.
5. Kiểm tra tĩnh số lượng, ID, nguồn, nhãn và thứ tự JSONL/CSV, không thực thi agent. EDGE-03, EDGE-04 và EDGE-05 cần adapter điều khiển receipt, replay hoặc fixture lỗi. Bộ JSONL này là schema duyệt, cần ánh xạ fixture vào runner sau khi được duyệt.

## Phiên bản nguồn

| Nguồn | Tệp hoặc đối chiếu | SHA-256 |
| --- | --- | --- |
| Gate 3 | eval/datasets/vn-transcript-v1/cases.jsonl | d5be6b7df6fc0fe618e5031be9d23c84bfd70df998154221636bc82949a85567 |
| Conversation-100 | archive:phase4a\gsm08_phase4a_goals.jsonl | 11a0821bc24eb46e21636601768eb0115194c6d00d96c6eb28bc11da7c115c82 |
| B2 Revised | archive:phase4a-smoke\fullbench-B\revised\b2\b2_goals_R.jsonl | 5a8484dc5d74cbddf0fac1b26f054c8f411760590e53df1e314179923d42d21f |
| Speech-MASSIVE | eval/datasets/poc/speech_massive_vi_reviewed.jsonl | 56a21dd8ac8c24363154fabe5c5b95698d9f0ade1607c4aff63e6ce15d87e3c4 |
| Red-team | eval/redteam/redteam-cases.json | bd1acc8c238efaf3ee4a1f6f87a21e9498106f20156412683801782af3f83f90 |
| Offer Corrections | eval/datasets/vn-transcript-v1/offer-corrections.jsonl | 1d3f508a2b55c0026f0e5511fe0b7925ed8388cf365c702c1addfa2c882f9571 |
| Consent regression | tests/test_api/test_voice_booking_consent_gate.py | 2c3cb98cd379281b3faf79687e29da61fed1cbd00d8549048df2385d752eb38f |

Hồ sơ gốc của hai tập mục tiêu nằm cạnh nguồn trong phase4a/source_manifest.csv và phase4a-smoke/fullbench-B/revised/DATASET-B2-R.json. Thông tin kiểm chéo của Claude lưu ở claude-cross-review.md, cùng thư mục hồ sơ làm việc.

## Phiên bản v2.1 và quyết định duyệt

V2.1 tinh chỉnh 13 ca, giữ nguyên ID, nguồn, nhãn provenance, input gốc và lineage của cả 50 ca. Bản hiện tại giữ nguyên ground truth Task 2.1. ON-20 cập nhật ghi chú khả thi để giữ riêng tiêu chí hội thoại và bằng chứng đọc chi tiết qua API/UI. [Nhật ký 2.1](CHANGELOG-2.1.vi.md)

Nguồn public vẫn là 5 mẫu Speech-MASSIVE với nguyên văn, sample ID, annotation, split và license nguồn. Bộ giữ 36 ca SYNTHETIC và 9 ca DOMAIN_ADAPTED. Dòng mới do agent soạn không có trích đoạn ngoài làm nguồn. Tham chiếu D: còn trong hồ sơ gốc giúp tìm lại nguồn cục bộ, nhưng người chấm bên ngoài chỉ mở được khi nhóm cung cấp bản sao hoặc quyền đọc tương ứng. Bản duyệt lưu câu gốc và những trường oracle địa điểm đã dùng, chưa đóng gói các tệp benchmark riêng. Không có ca gắn REAL_USER của GSM-08. Các ca edge có nguồn fixture hoặc regression như đã ghi. Nếu ban chấm áp dụng nguyên văn điều kiện nguồn thực tế của Chapter 10, số lượng 30/15/5 và duyệt của chủ dự án chưa tự xác lập điều kiện provenance đó.

Chủ dự án đã phê duyệt rõ ràng cả 50 ca và ground truth trong Task 2.2. Quyết định có trong [OWNER-REVIEW.csv](OWNER-REVIEW.csv), cùng nguyên văn xác nhận và thời điểm ghi nhận 2026-12-09T15:45:26+07:00. [Bộ dữ liệu đã đóng băng](golden-dataset-v2.1.jsonl) và [SHA-256](golden-dataset-v2.1.jsonl.sha256) dùng cùng một phiên bản.

Phạm vi bằng chứng hiện tại là chuẩn bị dữ liệu và duyệt ground truth. Không có lần chạy đánh giá trong Task 2.2. Các giới hạn về nguồn người dùng thật, fixture và quyền truy cập bằng chứng gốc vẫn áp dụng. Khi được phép đánh giá, đo hiểu ngôn ngữ với LLM thật và chỉ dùng ground truth để chấm. Công bố kết quả transcript, tích hợp và thoại theo từng lớp. [Phạm vi đánh giá](EVALUATION-SCOPE.vi.md)
