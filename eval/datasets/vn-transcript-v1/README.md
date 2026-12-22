# Đánh giá hội thoại đặt xe qua transcript v1

Bộ dữ liệu gồm **240 ca tiếng Việt tổng hợp thuộc 24 họ hành vi**, với 235 chuỗi lời khách khác nhau trên đường hội thoại dự kiến. Năm ca tìm thấy một kết quả và năm ca nhận hai bản ghi địa điểm giống hệt nhau dùng chung câu thoại. Mỗi họ dùng 10 tuyến có địa danh công cộng, gồm ba tuyến TP.HCM, ba tuyến Hà Nội, một tuyến ở mỗi địa phương Đà Nẵng, Hải Phòng, Cần Thơ và Lâm Đồng. Cổng, tọa độ tương đối, mã chuyến và giá là dữ liệu giả lập. Địa danh thể hiện vùng của tuyến. Corpus chưa có audio hay nhãn giọng nói vùng miền.

## Chạy lại

Từ gốc repo với môi trường Python của backend có dependency voice và test, chạy các lệnh sau. Lệnh đầu tạo lại đúng corpus JSONL. Lệnh thứ hai in SHA-256, tỷ lệ theo từng họ, mẫu số theo trường và danh sách ca sai. Exit 1 cho biết có ca sai hoặc lỗi provider.

```powershell
python -m eval.release.transcript_cases
python -m eval.release.transcript_eval
python -m eval.release.transcript_eval --case shortlist-misheard-04 --details "$env:TEMP/gsm08-shortlist-04.jsonl"
python -m pytest -q tests/test_transcript_eval.py
```

Muốn dùng DeepSeek thật, cấp `DEEPSEEK_API_KEY` qua cấu hình backend, chọn các ca bằng một hoặc nhiều cờ `--case` và cấp tổng trần request bằng `--max-requests`. Driver tính cả request kiểm đồng ý lần hai, dừng gửi request khi hết ngân sách và giữ nguyên cấu hình token của host. Ví dụ sau chọn hai ca và cấp bảy request.

```powershell
python -m eval.release.transcript_eval --nlu deepseek --case book-04 --case partial-price-07 --max-requests 7
```

## Độ phủ

Hai họ kiểm địa chỉ trùng tên bắt đầu bằng cùng câu khách. Với cùng nhãn và cùng tọa độ, agent có thể đọc lại tuyến. Với cùng nhãn nhưng khác tọa độ, agent nói rằng bản đồ có nhiều vị trí cùng tên và xin phép chọn một vị trí cụ thể. Các ca kiểm việc khách yêu cầu nghe lại rồi chọn điểm hoặc từ chối rồi cho điểm đón khác. Điểm đến ban đầu vẫn được giữ. Họ `list-name` kiểm việc chọn theo tên cổng khi tên đó có trong nhãn VietMap giả lập.

| Phạm vi | Họ hành vi, mỗi họ 10 ca | Tổng ca |
|---|---|---:|
| Tuyến và sửa địa chỉ | missing-pickup, missing-dropoff, edit-pickup, edit-dropoff | 40 |
| Đặt, giá, đồng ý, phát xong | book, reject, hesitate, vehicle-change, partial-price, quote-unclear, unheard | 70 |
| Chọn địa chỉ và nghe lại | branch-pins, replace-list, list-recall, list-name, shortlist-misheard | 50 |
| Địa chỉ trùng nhãn | identical-position, same-label-direction | 20 |
| Cổng không tìm thấy | gate-accept, gate-decline | 20 |
| Hỗ trợ, lịch sử và lỗi bản đồ | handoff, history-rebook, history-miss, map-outage | 40 |

Trong `shortlist-misheard`, khách nói “xóm một” hai lần. Agent cần giữ danh sách đã đọc, hỏi lại số thứ tự, đọc tên khi khách yêu cầu rồi nhận lựa chọn hợp lệ. Trong `gate-accept`, agent phải nêu cổng ban đầu chưa tìm thấy **trước** khi xin phép dùng điểm khác, nghe lại khi khách yêu cầu và chỉ dùng điểm thay thế sau đồng ý. Ca `gate-decline` kiểm từ chối và sửa điểm đến. Ca `quote-unclear` phân biệt hỏi ngắn về loại xe với đọc lại hai mức giá theo yêu cầu.

Cờ `play` mô phỏng phát xong trước khi nghe câu kế. Nhánh trong `branch-pins` dùng câu trả lời quan sát được và có năm ca bỏ qua bước chọn cổng.

## Đổi địa chỉ khi agent đã đưa đề nghị đặt chuyến

Bộ [offer-corrections.jsonl](offer-corrections.jsonl) có 12 ca riêng với 56 lượt, gồm 36 lượt dựng tình huống và 20 lượt kiểm. QA khóa kỳ vọng trước khi xem cách graph xử lý rồi mới chạy đối chứng. Các ca dùng địa danh công cộng và tình huống tổng hợp lấy từ corpus. SHA-256 của file là `1d3f508a2b55c0026f0e5511fe0b7925ed8388cf365c702c1addfa2c882f9571`. Từ gốc repo chạy:

```sh
python -B -m eval.release.transcript_eval --nlu fixture --data eval/datasets/vn-transcript-v1/offer-corrections.jsonl
```

| Tình huống | Kỳ vọng | Baseline sản phẩm `34a8303` |
|---|---|---|
| 4 ca đổi rõ một đầu | Tra đúng địa chỉ mới, giữ đầu còn lại và đọc lại tuyến. Chạy cùng câu nói với hai đầu ra NLU, có hoặc thiếu trường `offer_context_edit`. | 2/4 ca đạt |
| 4 ca vừa nói đồng ý vừa sửa địa chỉ | Xử lý điểm cần sửa. Đề nghị cũ hết hiệu lực. Lượt đồng ý tiếp theo phải được hiểu theo trạng thái hiện hành. | 2/4 ca đạt |
| 2 ca chưa nói rõ điểm đón mới | Hỏi lại riêng điểm đón và giữ điểm đến. | 0/2 ca đạt |
| 2 đối chứng về xác nhận | Đồng ý rõ với đề nghị hiện tại đã nghe tạo đúng một booking mô phỏng; do dự thì hỏi lại. | 2/2 ca đạt |

Ở baseline, tổng cộng 6/12 ca và 46/56 lượt đạt, đủ 56 lượt quan sát. Khi so phiên bản, giữ nguyên file trên và hai module `eval.release.transcript_driver`, `eval.release.transcript_eval` cho mỗi phiên bản sản phẩm. Đối chiếu lời đáp, thao tác tra địa chỉ, mã ứng viên, địa chỉ đã chọn và hiệu lực của báo giá ở từng lượt. Mẫu số 12 ca có các cặp dùng lại câu thoại để thử hai cách hiểu từ NLU. Tần suất nhận sai của model ngoài thực tế cần đo bằng API thật.

## Đọc hai phép kiểm lời đáp

`natural_wording` là tên trường lịch sử. Trên lượt có nhãn này, phép kiểm đạt khi có bản ghi lượt và lời đáp sau chuẩn hóa không chứa từ nguyên vẹn `ghim`. Vì vậy một bản ghi có lời đáp rỗng vẫn có thể đạt. Tổng lượt chấm và lượt sai nằm trong `field_denominators` và `failed_fields`.

`diagnostics.immediate_verbatim_double_v1` đếm số lời đáp gồm đúng hai bản sao nguyên văn nối nhau bằng khoảng trắng trong cùng một lượt. Phép so giữ nguyên dấu câu, dấu tiếng Việt và chữ hoa/thường, bỏ khoảng trắng ở hai đầu lời đáp. `flagged` là số lượt có mẫu lặp này trên `evaluated` lượt có văn bản khác rỗng sau khi bỏ khoảng trắng. Trong `--details`, giá trị tương ứng là `true`, `false` hoặc `null` khi thiếu lời đáp để so. Khách yêu cầu đọc lại ở lượt sau vẫn được chấm từng lượt độc lập. Chỉ số này dùng để tìm câu cần xem lại và không tham gia quyết định đạt/trượt.

Đối chứng offline trên 240 ca đạt 795/795 lượt. Với lời gốc, chẩn đoán gắn cờ 0/775 lời đáp có nội dung. Khi thay riêng từng lời đáp `X` bằng `X X`, chẩn đoán gắn cờ 775/775 và `natural_wording` vẫn đạt 795/795. Khi nối riêng từ “ghim” vào mỗi lời gốc, `natural_wording` trượt 795/795 và chẩn đoán gắn cờ 0/795. Hai phép kiểm chỉ mô tả các mẫu văn bản cụ thể. Việc đánh giá độ tự nhiên cần bằng chứng UX riêng.

Baseline `2058391` và bản thêm chẩn đoán dùng cùng corpus SHA-256 `d5be6b7df6fc0fe618e5031be9d23c84bfd70df998154221636bc82949a85567`. Trace fixture có đủ 795 lượt; 20 lượt có chuỗi lời đáp rỗng đều có nhãn kỳ vọng `handoff`. Chạy `python -m eval.release.transcript_eval` để đối chiếu mẫu số của corpus, và `python -m pytest -q tests/test_transcript_eval.py -k "wording_controls or verbatim"` để tái hiện đối chứng trên các ca nhỏ.

## Nhãn và giới hạn bằng chứng

`transcript_cases.py` sinh nhãn từ kịch bản nghiệp vụ định trước, chỉ nhập thư viện chuẩn. Các nhãn gán tự động, chưa qua thẩm định của con người. Trường `input` dành cho bộ hiểu câu và xác minh đồng ý giả lập. Chế độ DeepSeek dùng `GsmVoiceUnderstanding` và bộ xác minh đồng ý thật. Cả hai chế độ đều chạy `VoiceBookingGraph.run` với bộ tra cứu địa danh đóng, giá, lịch sử, ghi chuyến và playback fixture. Backend đánh giá tái sử dụng `Replay` trong `tests/test_api/test_voice_booking_graph.py` và hai formatter sản phẩm cho nhãn ứng viên và lời đọc tóm tắt booking. Dữ liệu đầu vào của formatter vẫn là fixture.

Scorer so thứ tự lượt, công cụ theo thứ tự, slot, trạng thái và số chuyến. Khi cần xác nhận hoặc chọn từ danh sách, scorer kiểm thêm `binding` và `spoken_question` riêng. Phần lời nói kiểm hành động khách thực sự được mời làm, nội dung cần nghe, thứ tự hai địa danh và các mức giá fixture. Bộ so khớp nhận cách viết có/không dấu và một tập hữu hạn tên tương đương như Hồ Hoàn Kiếm/Hồ Gươm. Bộ tra địa danh nhận thêm tên thành phố ở cuối và chỉ trả kết quả khi tên khớp duy nhất trong catalog của ca. Các từ đa nghĩa và cách diễn đạt ngoài tập kiểm có thể cần người duyệt.

Kết quả theo họ đếm trên 10 ca mỗi họ. Kết quả từng lượt đếm trên đường đi chuẩn độc lập, kể cả lượt thiếu. Tệp `--details` tùy chọn cần đường dẫn riêng mới. Tệp này chứa câu trả lời thực tế và kỳ vọng từng trường để đối chiếu lỗi. Kết quả fixture đo luồng hội thoại khi đã cấp ngữ nghĩa. Mẫu DeepSeek chỉ đo NLU trên những ca có gọi provider. Thử nghiệm âm thanh, xác minh VietMap và giao dịch thật cần số liệu riêng.

## Giá gắn với đúng phương án xe

`book_fare_binding_v1` chấm riêng các lượt có nhãn `prices` (gồm cả đọc lại danh sách) hoặc `offer` trong chế độ NLU fixture của BOOK. Quan sát lấy ID phương án từ danh sách graph vừa đưa cho bộ tạo lời đáp. Ở đề nghị đặt chuyến, ID đã chọn phải khớp lệnh chuẩn bị tóm tắt thành công, xác nhận hiện hành, báo giá và phiên bản ngữ cảnh. Mỗi phương án giữ ID, tên dịch vụ, hạng xe và số đồng trong báo giá. Các vai trò này được xác định trước khi chấm câu trả lời.

Với `--details`, mỗi lượt lưu trạng thái và từng cặp cần chấm trong `book_fare_binding_v1.pairs`, gồm ID, giá backend, các số tiền nghe được và kết quả từng cặp. `pass` đòi hỏi đủ các cặp. `contradiction` ghi nhận giá sai, dịch vụ thuộc báo giá nhưng không được mời, hoặc thiếu giá trong cấu trúc đã nhận dạng. `inconclusive` chỉ lượt thiếu bằng chứng, ID cũ/không xác định, tên dịch vụ mơ hồ hay cách diễn đạt ngoài phạm vi. Các lượt `not_applicable` gồm hỏi cước tham khảo (FARE), xác nhận tuyến, lựa chọn địa chỉ, xin làm rõ, lịch sử, chuyển tổng đài và các lượt không có nhãn trên. Chế độ NLU thật cũng nằm ngoài phép đo này.

Trong từng cặp, `correct` và `contradiction` so sánh số tiền gắn chắc chắn với dịch vụ. Với lời đáp đã phân tích trọn vẹn, `omitted` chỉ dịch vụ được nêu trong cấu trúc đã biết nhưng thiếu giá, còn `missing` chỉ phương án trong báo giá chưa được nói tới. Khi còn mệnh đề chưa hiểu, cặp chưa xác định được giá mang nhãn `unmeasured`. Một mệnh đề giá về cùng dịch vụ có thể làm cho lời đính chính chưa xác định được giá cuối cùng. Trường `spoken_vnd` vẫn giữ các số tiền đọc được theo cú pháp chuẩn. Giá sai rõ ràng của dịch vụ khác vẫn có thể quyết định kết quả cả lượt.

Bộ chấm nhận tên dịch vụ hoặc hạng xe xác định duy nhất, theo sau bởi giá tiền VND, có thể có “có giá thử nghiệm là”, “giá dự kiến”, “tổng cước” hoặc dấu hai chấm. Tóm tắt đặt xe có thể kèm người đi và hai đầu tuyến đã biết. Có thể đảo thứ tự nguyên các cặp. Số tiền dùng số nguyên, dấu phân nhóm nghìn, hoặc cách đọc số tiếng Việt theo nhóm nghìn, triệu và tỷ; chấp nhận “ngàn” và “linh”. Số thứ tự xe, số nhà và số phút đón không cung cấp giá. Câu hỏi chọn xe hoặc đặt chuyến ở cuối không cung cấp cặp giá. Các diễn giải điều kiện, phủ định, đính chính hay giá không xác định rõ dịch vụ được để ở mức chưa kết luận khi không có mâu thuẫn rõ.

Các trường `totals`, `failed`, `words` và `amounts_vnd` vẫn ghi phép đo cũ. Hai mức giá lịch sử giữ đối sánh cũ; nhãn giá mới đối sánh số tiền trọn vẹn kèm đơn vị. Báo cáo mới tách số lượt áp dụng, đúng, mâu thuẫn, chưa kết luận và ngoài phạm vi. Trên cùng mẫu số `applicable`, so sánh `legacy_passed_applicable` với `legacy_and_binding_passed`. CLI trả mã lỗi khi có lượt áp dụng mâu thuẫn hoặc chưa kết luận. Báo cáo cũ thiếu trường phiên bản này được đọc là “chưa đo”.

Chạy lại 14 đối chứng đã đóng băng từ gốc repo bằng Python của dự án:

```shell
python -B -m pytest -q -s tests/test_transcript_fares.py -k frozen_fourteen
```

Bảng đối chứng giữ đúng lời đáp, nhãn đúng/sai và kết quả cũ của hành trình `quote-unclear-01` (ba lượt gốc, 11 biến thể văn bản). Kế hoạch gốc có SHA-256 `ef9aa0902d966f2cf549476c0d418791cd1fd29f200bb340f0bd6f1baa87c18f`. Trong năm lời đáp hợp lệ, cả hai phép đo nhận đúng cả năm. Trong chín lời đáp sai, phép cũ chấp nhận ba, phép gắn cặp ghi nhận chín mâu thuẫn. Đây là đối chứng cho bộ chấm; các lời đáp gốc thật sự sinh bởi graph đều đúng. [Bảng 14 đối chứng](fare-binding-contrasts.jsonl)
