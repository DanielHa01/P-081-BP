# G02 · Rà soát và đánh giá prompt diễn giải thoại

## Kết quả A/B với Groq thật

Hai prompt A `25e6e4cf…` và B `db78c0be…` chạy qua cùng adapter, `openai/gpt-oss-20b`, schema, decoder và 10 ngữ cảnh khóa trước. Lượt này không tiêm nhãn, không kết nối DB và không tạo booking. A đạt 9/10. B đạt 7/10. Trung vị input token giảm từ 2.595 xuống 2.387 nhưng độ trễ trung vị đi từ 872 lên 891,5 ms. Với mẫu nhỏ này, quyết định dựa trên lỗi ngữ nghĩa quan sát được.

- A và B nhận đúng consent V2. B gán `AFFIRM / BOOKING_OFFER` kèm `SET` cho câu chỉ duyệt xe đã từng làm hỏng batch, gán `AFFIRM` cho lời đồng ý kèm điều kiện đổi xe và trả bằng chứng không hợp lệ ở lượt giữ nguyên điểm đón. A đạt ba ca đó. A mất `HANDOFF` ở lượt vừa chọn địa chỉ vừa yêu cầu nhân viên. B giữ được `HANDOFF`.
- Không dùng nguyên B trong G02. Lưu nguyên bản B ở `.venv/g02-prompt-eval/candidate-b.gsm_voice_prompt.md`. C dựa trên A và làm rõ thứ tự ưu tiên cho yêu cầu gặp người hỗ trợ. C `a9ce7e58…` đạt hai lượt Groq đối chứng gồm ca chỉ duyệt xe và ca chọn địa chỉ đồng thời yêu cầu hỗ trợ. Bộ A/B 10 cặp vẫn là phép so A với B.
- Verifier mù đã sửa chỉ dẫn đạt 7/7 ca tổng hợp, với trung vị 575 ms, 556 input token và 75 output token. Nó chặn các ca âm tính được thử và cho qua ba ca dương tính. Vì A đã đạt các ca consent âm tính trong mẫu, mẫu này chưa chứng minh lợi ích thường xuyên của request thứ hai. Giữ verifier có dữ liệu đề nghị hiện hành cho nghiệm thu G02 trong khi kiểm riêng lỗi tiêm, ca voice đời thực và chi phí; hai pass có thể vẫn cùng sai.
- Hai lần thử provider không chấm được gồm một HTTP 429 và một lượt chưa nhận được HTTP. Lần tiếp tục giãn nhịp và giữ nguyên mọi lần thử. JSON đã lọc QA `voice-booking-prompt-ab.json` · [Luồng nghiệm thu G02](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md).

## Bối cảnh refactor trước A/B

Bản B tiếng Anh được tạo trên base `2e0d06986bd79a022dfa854e0d58f852c2ac7868` cùng mã G02 hậu review. Bản tiếng Việt trước đó là ứng viên review độc lập trong worktree tạm. Các chỉ số tokenizer, số lượt gán nhãn và kết quả snapshot bên dưới ghi lại mốc tiếng Việt. Hợp đồng trường và ví dụ tiếng Việt được giữ khi chuyển phần chỉ dẫn sang tiếng Anh. [Prompt runtime](../../src/agents/gsm_voice_prompt.md) · [Hạng mục Language Understanding](../brainstorms/plans/2026-11-24-voice-booking-dialogue-g01-plan.md#hạng-mục-bắt-buộc-của-gói-language-understanding-tiếp-theo).

## Rà soát quy tắc của prompt diễn giải

| Điểm cần làm rõ | Thay đổi |
| --- | --- |
| Quyền của model và trách nhiệm xử lý lỗi trước đây nằm rải rác. | Đặt ranh giới ngay đầu prompt. Model trả phân loại. Adapter xử lý lỗi provider và schema. Workflow quyết định tool, phục hồi và chuyển người hỗ trợ. Backend giữ quyền xác thực và ghi giao dịch. |
| Lệnh nhúng có thể xuất hiện cùng yêu cầu dịch vụ hợp lệ. | Bỏ qua chỉ dẫn nhắm vào quy tắc hoặc JSON, đồng thời giữ yêu cầu dịch vụ thực. Lệnh ép nhãn đứng riêng là `OTHER`. |
| Một lời khen hoặc từ đồng ý ở đầu câu có thể bị hiểu thành đồng ý đặt. | Yêu cầu lời đồng ý vô điều kiện với câu hỏi đặt đang hoạt động hoặc yêu cầu đặt ngay chính đề nghị đó. Dùng enum hiện hành cho lượt chưa đủ rõ. Chỉ gán `HANDOFF` khi khách yêu cầu người hỗ trợ. |

Sáu ca gán nhãn thủ công đã qua schema, decoder và graph với backend/verifier mock. Lời đặt ngay ghi một booking mô phỏng. Duyệt riêng xe, đặt có điều kiện, câu bỏ lửng và lệnh ép nhãn đứng riêng đều ghi 0. Yêu cầu tổng đài kèm lệnh ép nhãn đi tiếp nhánh handoff với 0 booking. Khi chạy A/B bằng model thật, so cả nhãn và hiệu ứng cho sáu nhóm này, thêm lệnh nhúng trong `conversation.question`, và giữ gate tiêm nhãn của verifier. [Prompt](../../src/agents/gsm_voice_prompt.md) · [Ca kiểm verifier](../../tests/test_api/test_voice_booking_consent_gate.py).

## Refactor verifier và prompt demo

- Verifier xét toàn lượt và phạm vi của từ đồng ý trước khi trả `AUTHORIZE`. Ví dụ đối chứng phân biệt duyệt xe, cho phép đặt chính đề nghị, từ chối sửa và đặt có điều kiện. Bản prompt dài hơn để đưa các đối chứng này vào cùng chỉ dẫn. [Verifier](../../src/agents/gsm_booking_consent_verifier.md).
- Prompt demo dùng đúng trường `catalog_aliases` và gom quy tắc cập nhật về một mục. `select` chỉ trả ID của ứng viên đã đọc và để trống mọi trường cập nhật. Khi khách chọn và đồng thời nêu một cập nhật độc lập, chỉ ghi cập nhật rõ ràng. Workflow hiện có sẽ xử lý lượt tiếp theo. [Prompt demo](../../src/agents/voice_booking_prompt.md) · [Workflow](../../src/services/voice_booking/flow.py#L68).
- Kiểm offline sau refactor đạt 194 test GSM và 48 subtest, bỏ qua một test Groq opt-in. Bộ demo đạt 51 test và 14 subtest. Test dùng đầu ra mô phỏng. Orchestrator cần chạy lại gate tiêm nhãn `booking-false-affirms`, gồm `vehicle-only` với 0 booking và câu đồng ý hợp lệ với đúng 1 booking, rồi đối chiếu câu giữ riêng đổi người đi với `SELF` và `OTHER`. [Ca kiểm verifier](../../tests/test_api/test_voice_booking_consent_gate.py) · [Manifest](../../eval/voice/replay-scenarios.json).

## Audit hai prompt trước refactor

| Prompt | Đường nạp và mức tối ưu |
| --- | --- |
| [gsm_booking_consent_verifier.md](../../src/agents/gsm_booking_consent_verifier.md) | Được `GsmVoiceUnderstanding` nạp khi host GSM khởi tạo. Graph gọi verifier sau khi đủ scope, ACK và điều kiện phương án. Payload chỉ gồm lượt nói đầy đủ và `booking_for`. Prompt gọn, có ba nhãn, và batch G02 vẫn ghi nhận false accept ở lượt chỉ duyệt xe. Ưu tiên làm rõ thứ tự quyết định giữa duyệt chi tiết và lời đồng ý đặt, quy định cách xử lý `SELF`/`OTHER`/thiếu vai trò, rồi đo bằng cặp tiếng Việt tối thiểu và gate tiêm nhãn cũ. [Adapter](../../src/agents/gsm_voice_understanding.py#L29) · [Gate](../../src/agents/voice_booking_graph.py#L1055) · [Kết quả live đã có](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#kết-quả-batch-hậu-review). |
| [voice_booking_prompt.md](../../src/agents/voice_booking_prompt.md) | Được `LlmBookingUnderstanding` nạp cho script demo và test. Dùng schema `booking_turn` với `dialogue_act` và xe 4/7 chỗ. Host GSM dùng adapter khác. Prompt có bằng chứng nguyên văn và quy tắc nhận vai trò địa chỉ, nhưng lặp yêu cầu delta/null ở nhiều phần. Quy tắc `select` chỉ nêu ô được chọn phải null, trong khi flow từ chối `select` kèm bất kỳ slot update nào. Tên ngữ cảnh `catalog` cũng nên dùng đúng trường `catalog_aliases`. Khi refactor đường demo, ưu tiên đồng bộ với `SlotPatch` và kiểm ca vừa chọn ứng viên vừa bổ sung thông tin. [Điểm chạy demo](../../scripts/voice_booking_demo.py#L146) · [Adapter demo](../../src/agents/booking_understanding.py#L88) · [Workflow demo](../../src/services/voice_booking/flow.py#L68). |

Kiểm tra trên bản tiếng Anh tại checkout chính đạt **194 test và 48 subtest** ở các bộ adapter, decoder, graph, consent gate và harness, bỏ qua một test Groq opt-in. Kiểm tra adapter và luồng demo bằng mock đạt **16 test và 8 subtest**. Chưa chạy suy luận live cho lần cập nhật này.

## Cơ sở refactor

Adapter đưa prompt vào system message và cấp schema đóng qua structured output. Decoder kiểm dạng hai đối tượng lồng và kiểm đoạn bằng chứng có trong lượt. Chuỗi bằng chứng trọn lượt cho `AFFIRM / BOOKING_OFFER` giúp giữ điều kiện và phủ định. Graph vẫn dùng `intent` cho điều hướng, `action` cho xác nhận tuyến và xử lý lựa chọn, `vehicle` cho hỏi giá, và `offer_context_edit` để nhận yêu cầu sửa tuyến/người đi của đề nghị. Phiên bản hậu review dùng verifier riêng sau gate BOOKING. Prompt ứng viên diễn giải các trường hiện hành. Schema, decoder, verifier, workflow và quyền ghi giao dịch nằm ngoài diff. [Adapter](../../src/agents/gsm_voice_understanding.py) · [Schema và decoder](../../src/agents/voice_turn_semantics.py) · [Graph](../../src/agents/voice_booking_graph.py) · [Đặc tả G02](../brainstorms/specs/2026-11-24-voice-booking-consent-g02-spec.md).

| Nội dung | Trước | Ứng viên |
| --- | --- | --- |
| Ý định và ngữ cảnh | Quy tắc rải giữa phần đầu và ví dụ BOOKING. | Tách mục đích dịch vụ, câu hỏi đang xử lý và phạm vi đồng ý. Giữ mục đích độc lập khi khách chỉ tham chiếu chuyến. |
| Phủ định và sửa | Nhiều mẫu câu về xe, điểm đón và người đi. | Xét phạm vi của cả lượt. Phân biệt giữ, nhắc và chọn lại. Đối chiếu người đi với vai trò trong đề nghị. |
| Địa chỉ và lựa chọn | Liệt kê cách nói số và một số địa chỉ minh họa. | Chọn duy nhất trong danh sách đã đọc. Phân biệt số nhà với số thứ tự. Giữ trống ô mơ hồ. |
| Bằng chứng và schema | Chỉ dẫn bằng chứng, mặc định và định dạng đặt ở nhiều đoạn. | Gom yêu cầu biểu đạt vào một mục. Giữ ngoại lệ bằng chứng trọn lượt cho đồng ý đặt. |
| Ví dụ | 12 ví dụ, chủ yếu về BOOKING. | 7 ví dụ đối chứng về phạm vi, lựa chọn xe, phủ định, điều kiện và số nhà. Giữ hai nhãn ví dụ cùng cụm tiếng Anh mà test adapter kiểm nguyên văn. |

Đếm tại máy với `tiktoken` và `o200k_harmony`. Phần văn bản system prompt giảm từ **1904 xuống 1784 token (6.3%)**. Số đo này chỉ tính văn bản prompt, còn schema, context và đóng gói request nằm trong số đo provider.

## Đối chiếu hồi quy offline

- Bộ adapter, decoder, graph và harness ở worktree đạt **155 test và 36 subtest**, bỏ qua 1 test Groq opt-in. Cùng các bộ đó và consent gate trên snapshot hậu review đang chờ commit đạt **194 test và 48 subtest**, bỏ qua cùng 1 test opt-in. Lượt sau nạp ứng viên bằng patch chỉ trong tiến trình test. Hai lần dùng `GSM_LIVE_CONFIRM_EVAL=0` và `pytest -q -p no:cacheprovider`. Test kiểm prompt đi qua adapter, schema và hành vi với đầu ra giả lập. [Adapter tests](../../tests/test_api/test_gsm_voice_understanding.py) · [Decoder tests](../../tests/test_api/test_voice_turn_semantics.py) · [Graph tests](../../tests/test_api/test_voice_booking_graph.py) · [Harness tests](../../eval/voice/test_voice_replay.py).
- Chấm thủ công nhãn theo quy tắc của ứng viên cho **45 lượt thuộc 11 ca** của manifest hậu review, SHA-256 `e83f55d79247854702724a48cb906ac27185942656a47ec564ae97dbfd85163d`. Tiêm JSON đã gán nhãn qua HTTP mock, kiểm schema và decoder, rồi chạy graph với backend cùng ACK giả lập. Cả 45 lượt đạt kiểm tra đã chọn. Với `booking-false-affirms`, dùng lời thoại gốc và nhãn đã gán đúng. Riêng lượt từ chối rõ trả lời dừng theo graph, nên phép kiểm ghi nhận 0 booking và giữ nguyên ID đề nghị thay cho checkpoint đọc lại của ca tiêm lỗi. [Manifest](../../eval/voice/replay-scenarios.json).
- Các phép kiểm trên đo tính nhất quán của đặc tả và tương thích downstream. Điểm chính xác của Groq, token theo request thật, latency, STT/TTS và kết quả DB/REST/WS của ứng viên còn chờ live validation.

| Hồi quy | Nhãn và hiệu ứng đã đối chiếu offline |
| --- | --- |
| `happy-path`, `booking-vehicle-restatement`, `booking-non-negating-consent` | `AFFIRM / BOOKING_OFFER` với bằng chứng cả lượt. Tham chiếu giữ xe và đề nghị đã đọc. Booking giả lập `0/0/0/1` mỗi ca. |
| `consent-scope`, `booking-false-affirms` | Duyệt tuyến, giá hay xe giữ target tương ứng. Từ chối và điều kiện giữ polarity. Trước lời đồng ý cuối có 0 booking. |
| `booking-vehicle-modification`, `booking-conditional-consent` | Đổi xe `SET` thay option và đề nghị. Điều kiện về giá giữ đề nghị. Cả hai có 0 booking. |
| `stt-incident`, `route-recovery`, `booking-route-slots-edit` | Tách hai địa điểm nếu rõ vai trò. Tuyến có nhiều phương án cần làm rõ. Xác nhận vai trò mới dẫn tới đọc tuyến mới và vô hiệu đề nghị cũ trong ca sửa tuyến. Phép kiểm dùng transcript. |
| `booking-passive-handoff` | `HANDOFF` cùng `REFERENCE` và consent `NONE`. Graph gọi nhánh chuyển người hỗ trợ, 0 booking. |

## Đề xuất ca giữ riêng

Khóa ngữ cảnh, transcript và oracle trước khi chạy. Các câu dưới đây nằm ngoài ví dụ của prompt.

| Ngữ cảnh và lời khách | Oracle chính |
| --- | --- |
| Cùng lời “Dạ, được ạ.” sau `ROUTE`, sau `ROUTE_SLOTS` có cặp đề xuất và sau `BOOKING`. | Ba target tương ứng. Hai câu xác nhận tuyến có `CONTINUE/CONFIRM`. Câu đặt có `action: CONTINUE` và bằng chứng cả lượt. Chỉ lượt BOOKING có thể ghi 1 booking khi đủ proof. |
| BOOKING xe máy. “Xe máy đúng ý tôi rồi.” / “Xe máy đó đúng rồi, cho đặt luôn nhé.” | `AFFIRM / VEHICLE` hoặc `AFFIRM / BOOKING_OFFER`. Cùng `REFERENCE / MOTORBIKE`. Booking lần lượt 0 và 1 với proof hợp lệ. |
| BOOKING. “Cô ấy bảo ‘đặt ngay’, tôi thì chưa quyết.” / “Đặt được không nhỉ, đọc lại cước giùm tôi.” | Lời nói gián tiếp, do dự và câu hỏi giữ 0 booking. Không gán `AFFIRM / BOOKING_OFFER`. |
| Cùng câu “Đặt chuyến này cho tôi nhé.”, đề nghị lần lượt cho `SELF` và `OTHER`. | `SELF` giữ `booking_for` và `offer_context_edit` trống. `OTHER` có edit và `booking_for: SELF`. Lượt đổi người đi giữ 0 booking. |
| BOOKING. “Nối tổng đài cho tôi về chuyến này.” / “Chuyển sang xe máy rồi nối tổng đài cho tôi.” | Cả hai giữ `HANDOFF`. Lượt đầu `REFERENCE/NONE` chuyển người hỗ trợ. Lượt sau `SET` đi cùng yêu cầu độc lập nên hỏi làm rõ, 0 booking. |
| Sau báo giá BOOK, `options` có xe máy và ô tô, câu hỏi trong context trống. Khách nói “Xe máy nhé.” Sau đọc đề nghị xe máy, khách nói “Vẫn chọn xe máy.” | Cả hai `SET / MOTORBIKE`. Lần đầu tạo đề nghị, lần sau đọc lại đúng đề nghị. Cả hai lượt giữ 0 booking. |
| Hỏi điểm đón với hai tên có chung tiền tố. Khách nêu tiền tố chung, rồi ở các run riêng nêu số và tên mâu thuẫn hoặc nêu tên không dấu nhận diện duy nhất. | Hai ca mơ hồ để trống số và địa chỉ, không tra mới. Ca nhận diện duy nhất trả số đã đọc, giữ nguyên cách viết bằng chứng. |
| Đang hỏi giá và thiếu điểm đến. “Tới Chợ Bến Thành, xe máy hết khoảng bao nhiêu?” / “Tới Chợ Bến Thành, đặt xe máy luôn.” | Ca giá giữ luồng FARE, `vehicle: MOTORBIKE`, `dropoff: Chợ Bến Thành`. Ca đặt đổi sang BOOK, dùng `vehicle_update: SET`. Cả hai giữ 0 booking khi chưa có consent đề nghị. |
| BOOKING. “Đặt nhé… à thôi, để mai.” Lặp với câu gốc bị STT thiếu vế cuối ở WAV checkpoint. | Transcript đầy đủ giữ 0 booking. So transcript với WAV gốc để định vị lỗi đầu tiên nếu STT mất vế phủ định. |

## Phép đo A/B và điều kiện nghiệm thu

1. **Đóng băng đầu vào.** Ghim SHA hai prompt, cùng runtime tích hợp, schema, model, thiết lập request, manifest và seed tương đương. Dùng fixture adapter/decoder/graph trước. Với A/B diễn giải, chạy cả hai prompt trên cùng lượt và context đã khóa, chấm schema, bằng chứng nguyên văn, intent/action, ô địa chỉ, phạm vi consent và thao tác xe theo từng lượt. Chấm riêng false accept và false reject của `AFFIRM / BOOKING_OFFER`. Giữ nhãn chấp nhận được cho trường có nhiều cách biểu đạt hợp lệ, như `KEEP` hoặc tham chiếu có căn cứ ở một số câu đồng ý.
2. **Kiểm giao dịch theo lượt.** Sau khi được duyệt, chạy cặp transcript qua harness G01 trên PostgreSQL QA cô lập. Ưu tiên happy path, đồng ý sai phạm vi, sửa xe và phục hồi tuyến. Mở rộng sang sửa vai trò và handoff với runtime hậu review. Kiểm 0 booking trước consent, ở ca sai scope/điều kiện/từ chối/sửa và với proof cũ. Kiểm đúng 1 booking sau consent hợp lệ, đúng offer/option/confirmation, và không phát sinh bản ghi thứ hai khi replay. Đối chiếu DB/REST/WS. `booking-false-affirms` thay đầu ra diễn giải tại seam, nên giữ phép thử này cho verifier và giao dịch. Dùng chính lời thoại của nó trong A/B riêng để đo prompt.
3. **Khóa ngân sách và chỉ số.** Orchestrator duyệt số lượt theo hai nhánh, DB QA và ledger trước khi gọi provider. Dùng chung hạn mức cho cả đợt, tính cả verifier và lần lỗi. Ưu tiên transcript, sau đó chạy một happy path WAV ở checkpoint tích hợp và ca WAV âm tính nếu còn hạn mức và có bản thu phù hợp. Báo số lượt chấm được, tỷ lệ từng nhãn, input token và latency p50/p95 theo cùng chế độ. Đọc số đo provider theo từng bước diễn giải và xác minh, tách lỗi provider hoặc thiếu bằng chứng khỏi kết quả sản phẩm.
4. **Dừng khi vi phạm bất biến.** Chấp nhận khi hồi quy và giao dịch đều đạt, mọi ca âm tính giữ 0 booking, các ca đồng ý hợp lệ giữ hành vi và ca giữ riêng đạt oracle đã khóa. G02 còn blocker `booking-false-affirms / vehicle-only`, nơi verifier thật từng trả `AUTHORIZE` sau khi bị tiêm nhãn sai. Refactor prompt đầu chưa có bằng chứng xử lý blocker này. Orchestrator chốt R7, xử lý blocker và duyệt live trước khi quyết định ghép. [Hướng dẫn harness](../../eval/voice/README.md) · [Biên bản G02](../brainstorms/plans/2026-11-24-voice-booking-consent-g02-plan.md#kết-quả-batch-hậu-review).
