# Phát hiện kỹ thuật và bất biến an toàn GSM-08

Mốc đọc mã `7223b69`. Mức độ đánh giá trên giả định hệ thống sẽ thực thi chuyến có hậu quả thật. Ước lượng công là ngày kỹ sư, gồm test hồi quy, chưa tính phê duyệt chính sách hoặc rollout. Các đường dưới đây là vết thực thi để kiểm phòng thủ.

## Phát hiện theo mức ưu tiên

### GS-01 · High · Vòng đời quyền REST kết thúc trước vòng đời quyền thoại

**Sai khác xác nhận từ mã nguồn.** Khi REST đăng xuất, xác thực Bearer có `sid` kiểm hàng `web_sessions` và logout xóa hàng đó. Cấp ticket dùng thông tin user, call, role, epoch và hạn 30 giây. Consume kiểm một lần, origin, role, owner và epoch. Socket hiện hữu và adapter ghi thoại chỉ kiểm lại user đang hoạt động và quyền đối với call. Không có phiên gốc hoặc grant độc lập để kiểm trạng thái thu hồi trong giao dịch. Một ticket đã cấp chưa dùng hoặc socket giữ mở có thể duy trì quyền sau logout/hết phiên khi user và call vẫn hợp lệ. Hạn ticket chỉ giới hạn bước nối. Hiện mới kết luận từ đường mã nguồn, chưa đo cuộc gọi sau revoke. [REST auth](../../src/gsm/auth.py#L137) · [Logout](../../src/gsm/web_session.py#L108) · [Cấp/consume ticket](../../src/gsm/tickets.py#L61) · [Socket](../../src/services/voice_booking/host.py#L118) · [Adapter ghi](../../src/services/voice_booking/gsm_backend.py#L186)

**Tác động và giảm thiểu hiện tại.** Quyền đọc và ghi trong call tồn tại qua mốc revoke nếu socket còn sống. Origin/ticket, owner, role, epoch, việc UI kết thúc socket và proof trên offer hiện hành thu hẹp phạm vi. Không thấy quyền đối với call của khách khác phát sinh từ điểm này.

**Sửa và kiểm · 3–5 ngày.** Gắn `sid` hoặc grant có thể thu hồi vào ticket và scope của lượt gọi. Kiểm lại trong transaction ghi và chấm dứt stream khi grant bị thu hồi. Xác định ngữ nghĩa riêng cho phiên legacy không có sid. Chạy logout/expiry trước consume, trên socket đã mở và khi verifier đang xử lý. Assert không có state mutation nếu thu hồi thắng và xác nhận được kết quả nếu commit thắng trước. Các test auth REST không đủ bao phủ WSS.

### GS-02 · High · Bằng chứng consent thoại có giới hạn về nguồn audio và ý nghĩa

**Giới hạn đã xác nhận, tác động giao dịch sai chưa được tái hiện.** Host nhận ACK khớp ID phản hồi, số frame cuối, epoch và revision rồi lưu sự kiện phát xong. FE phát ACK sau khi queue thoát. Hệ thống có browser echo cancellation và bỏ overlap theo chính sách, song không xác minh được người nói và không có bằng chứng khách thực sự nghe. Sau bản đọc, graph đòi một final khác, `AFFIRM/BOOKING_OFFER`, phương án xe tương thích và verifier trả `AUTHORIZE`. NLU và verifier dùng cùng client/provider. Hai bước có thể sai tương quan khi STT bỏ phủ định hoặc hai bước cùng diễn giải sai. Backend nhận sự kiện `CONFIRM` của adapter tin cậy và kiểm khớp scope, thứ tự, purpose, offer và hash. Câu TTS sinh từ snapshot; hash backend gắn bản tóm tắt canonical chứ không đo câu đến loa. Nguồn phát bên ngoài sau ACK, tiếng vọng đến muộn hay lời người thứ hai vẫn chưa có phép thử đại diện. [ACK](../../src/services/voice_booking/host.py#L802) · [FE drain](../../frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts#L596) · [Verifier](../../src/agents/voice_booking_graph.py#L2841) · [Proof](../../src/gsm/voice.py#L106) · [Bản đọc](../../src/gsm/bookings.py#L177)

**Tác động và giảm thiểu hiện tại.** Có thể đặt sai ý định dù mọi ID hợp lệ. Quyền vẫn giới hạn ở khách và offer trong call. Có guard cho sửa điểm, từ chối, câu chưa rõ, stale offer và mất ACK. Input text qua socket không kế thừa ACK. `test_exact_playback_and_scoped_affirm_are_required_to_call_verifier` và test host bao phủ fixture, không chứng minh âm học.

**Sửa và kiểm · 2–4 ngày cho bước xác nhận độc lập, 3–5 ngày cho bộ audio.** Với chuyến thật, yêu cầu người dùng thực hiện xác nhận gắn với offer hiện hành khi chỉ có tín hiệu audio không chắc chắn. Nút khách đã có là điểm khởi đầu. Chốt chính sách tiếp cận cho khách không dùng màn hình trước khi mở voice-only. Chạy ground truth tiếng Việt trên các thiết bị, gồm phủ định, số tiền, tiếng vọng, backchannel, hội thoại chồng và phát lại, với oracle DB. Kiểm parity giữa screen summary và lời đọc giá, vùng, phương án xe, người đi, địa chỉ. Không tăng số lượt LLM chỉ để bù khoảng trống nguồn audio.

### GS-03 · High với chuyến thật · Consent do tổng đài tự khai

**Giới hạn theo thiết kế hiện hành.** API yêu cầu OPERATOR đang được giao ca, `CLAIMED/HUMAN_ACTIVE`, `verbal_consent=true`, attestation tuyến đúng revision của ca và offer chờ còn hiệu lực. Đường ghi tạo attestation offer trong cùng transaction. Hệ thống không kiểm người dùng thực sự đồng ý, relay đã nối, hoặc lời mời thoại đã được chấp nhận trước khi nhận attestation. Phép kiểm PostgreSQL có tên `test_operator_verbal_consent_books_for_customer_without_customer_confirmation` xác nhận hành vi này. Relay riêng kiểm invitation đã chấp nhận khi nối audio. [Quyền ca](../../src/gsm/calls.py#L276) · [API operator](../../src/gsm/api.py#L298) · [Attestation](../../src/gsm/operator_consent.py#L15) · [Hợp đồng](../contracts/apicontract.md#delta-1140--nhân-viên-ghi-nhận-khách-đồng-ý-qua-lời-nói) · [Test](../../tests/test_api/test_gsm_postgres.py#L203)

**Tác động và giảm thiểu hiện tại.** Nhân viên được giao có thể ghi sai hoặc khai sai sau khi nhận ca. Khách khác và nhân viên không được giao bị kiểm quyền. Revision, hash, thời hạn, biên nhận và số chuyến trong call vẫn được kiểm.

**Sửa và kiểm · 3–7 ngày, phụ thuộc quyết định nghiệp vụ.** Giữ tổng đài hỗ trợ tra tuyến và chuẩn bị offer. Ưu tiên xác nhận độc lập của khách trên đúng offer cho chuyến thật. Nếu luồng tiếp cận cần attestation, owner cần phê duyệt phạm vi, phương pháp xác minh khách, hành vi trong ca không nghe được và biện pháp hậu kiểm. Test đủ ca nhầm người, hết quyền, ca đổi người, offer đổi, relay chưa nối và gửi trùng. Việc relay đã nối chỉ xác nhận kênh tồn tại.

### GS-04 · Medium · Ngắt trước khi có phản hồi và fallback khi epoch đổi

**Hai giới hạn xác nhận từ mã.** `client.interrupt` đòi response hiện tại. Trong lúc STT hoặc graph chưa sinh response, thao tác không có đường ngắt riêng theo turn ID, và host bỏ input khi đang chờ final. Thread graph có thể tiếp tục sau hủy output. Trên disconnect, host cố tăng epoch, bỏ qua lỗi DB và đợi task trước khi đóng graph. Nhánh lỗi STT kiểm epoch cục bộ rồi gọi `allow_text` thiếu `expected_audio_epoch`, khác nhánh TTS. Nếu epoch bền vững đổi trong lúc chờ lock nhưng revision giữ nguyên, nhánh lỗi cũ có thể cấp nhập tay hoặc tăng retry count. Tác động fallback là cửa sổ race từ mã, chưa tái hiện. [Xử lý ngắt và input](../../src/services/voice_booking/host.py#L518) · [Fallback STT](../../src/services/voice_booking/host.py#L777) · [Fencing](../../src/gsm/voice.py#L39) · [Disconnect](../../src/services/voice_booking/host.py#L972)

**Giảm thiểu hiện tại.** Voice mutation khóa call và recheck epoch/status. Booking readback chủ động bỏ auto barge-in. Commit thắng khóa đã tạo giao dịch hợp lệ và cần đối soát. Không thấy TTS có khả năng rollback chuyến.

**Sửa và kiểm · 3–5 ngày.** Truyền epoch bền vững vào mọi nhánh ghi fallback. Thiết kế cancel của lượt đang xử lý gắn đúng call/turn/epoch. Đặt điểm phân định cancel/commit tại DB, trả trạng thái rõ ràng sau khi commit. Dùng barrier test pre-verifier, pre-lock, sau lock, sau commit, disconnect trong lúc DB lỗi, UI chưa có response, và assert số ghi. Ca tranh chấp trước ghi và phục hồi là điều kiện phát hành cho chuyến thật.

### GS-05 · Medium · Khóa điều phối UNKNOWN phục hồi qua reconnect nhưng mất khi restart

**Xác nhận phạm vi.** Graph giữ `unresolved_booking_key` và cache reconnect theo call/customer trong bộ nhớ. Backend có biên nhận bền vững và đọc lại key cũ sau mất kết nối lúc commit. Khi process chết, cache mất và phiên mới thiếu chỉ dẫn đang đối soát key nào. Chuyến đã commit và ràng buộc một booking hoạt động mỗi call vẫn còn. Điều kiện tạo booking ở call mới là hành vi riêng, cần quyết định sản phẩm nếu muốn chống trùng theo ý định xuyên nhiều call. [Graph reconnect](../../src/agents/voice_booking_graph.py#L1224) · [Đóng graph](../../src/agents/voice_booking_graph.py#L1431) · [Reconcile DB](../../src/services/voice_booking/gsm_backend.py#L186) · [Idempotency](../../src/gsm/idempotency.py#L80) · [Unique index](../../src/gsm/migrations/001_initial.sql#L293)

**Sửa và kiểm · 3–5 ngày.** Giữ pending operation theo actor/call và offer trong kho bền vững, phục hồi từ receipt/snapshot sau restart rồi mới cho phép offer tiếp theo. Trường hợp hệ thống khẳng định chưa ghi mới cho phép thử lại cùng binding. Kiểm thời điểm tiến trình chết trước commit, commit rồi mất reply, restart rồi bấm lại và race giữa voice/button. Snapshot DB, receipt, phân xe và lời đáp là oracle. Lỗi không xác định phải tiếp tục ở trạng thái đang đối soát.

### GS-06 · Medium · Audit ghi được mã chuyến nhưng không cung cấp verdict thực tế đáng tin cậy

**Sai lệch xác nhận từ mã nguồn.** Audit có field `verifier` và suy ra `approved_by` theo `turn_note`. Graph đã đọc verdict và phát timing event, nhưng không ghi verdict vào note trước khi xuất record. `_booking_result` còn ghi mã chuyến khi đối soát hoặc khi stop nhận lại chuyến đã thắng cuộc đua. Một record có mã không chứng minh lượt đó đã commit hoặc ai đã phê duyệt. JSONL chứa hash lời nói, response và mã chuyến nhưng chưa nối đầy đủ decision với confirmation/receipt và từng mutation. [Audit fields](../../src/services/voice_booking/audit.py#L84) · [Verifier](../../src/agents/voice_booking_graph.py#L2848) · [Kết quả](../../src/agents/voice_booking_graph.py#L2888) · [Receipt nghiệp vụ](../../src/gsm/bookings.py#L310)

**Giảm thiểu hiện tại.** Bằng chứng DB về booking và consent vẫn độc lập. `OSError` ghi audit được báo và không rollback giao dịch. Raw transcript lưu dưới placeholder trong journal voice.

**Sửa và kiểm · 2–4 ngày.** Ghi mã policy, verdict, revision, confirmation/receipt và trường phân biệt `committed`, `replayed`, `reconciled`, `blocked` theo nguồn chuẩn. Chỉ cấp quyền truy cập cho vai trò vận hành tương ứng. Test các nhánh authorize/deny, replay và hỏng sink, đối chiếu DB và assert không có dữ liệu lời nói thô.

### GS-07 · Medium · Dữ liệu vendor, caption và vòng đời audit

**Đã thấy giới hạn kỹ thuật, chưa xác minh vận hành.** Che mẫu số điện thoại, email, CCCD và thẻ trong các request LLM. Tên và địa chỉ có thể còn trong nội dung. STT nhận audio trước khi che. TTS nhận câu đọc, VietMap nhận truy vấn/điểm theo chức năng. Host có thể gửi caption thô qua socket pilot đúng origin nếu cờ riêng bật. Muốn nhận diện có thực sự bật tại release cần xác nhận cấu hình vận hành. Retention code xóa cache ứng viên, còn audit JSONL mở append và dữ liệu nghiệp vụ có vòng đời riêng. Mã chuyến, ID và SHA-256 của câu ngắn vẫn là dữ liệu có thể liên kết hoặc suy ngược theo tập đoán nhỏ. Tài liệu privacy có claim về đồng ý bằng lời cần cập nhật theo đường màn hình và tổng đài. [Mask](../../src/agents/pii.py) · [Pilot caption](../../src/services/voice_booking/host.py#L1313) · [Purge](../../src/gsm/retention.py#L33) · [Dữ liệu theo provider](../../privacy/README.md) · [Privacy UI](../../frontend/src/pages/system/PrivacyPage.tsx#L32)

**Sửa và kiểm · 3–5 ngày cộng phê duyệt owner.** Chốt mục đích, vùng xử lý, dữ liệu cho phép, xóa/backup, RBAC và thời hạn cho từng kho. Giảm field liên kết, dùng định danh nội bộ hoặc HMAC có vòng đời khi thật sự cần khớp. Kiểm caption/replay trên build, mask egress bằng fixture và audit DB/volume đã khử định danh. Đối chiếu retention cache với cấu hình thực tế.

### GS-08 · Medium · Nhãn địa điểm chưa có policy riêng cho dữ liệu đi vào prompt và TTS

**Giới hạn hoặc giả thuyết, tùy bề mặt.** VietMap được kiểm schema, tọa độ, ref, địa bàn và nhãn hiển thị. Judge ràng buộc IDs/quyết định hợp lệ, và graph nói từ template. Nhãn provider vẫn có thể vào prompt của Judge/NLU và được chèn vào câu nói. Hàm làm sạch phục vụ mã bản đồ và hiển thị, chưa thấy quy tắc chung về câu chỉ dẫn độc hại trong nhãn. Một nhãn hợp schema nhưng có nội dung hướng dẫn có thể gây hiểu nhầm hoặc tự xuất hiện trong câu đọc. Chưa có xác nhận rằng nhãn có thể tự tạo giao dịch. [Resolve/coverage](../../src/gsm/vietmap.py#L413) · [Judge](../../src/agents/voice_address_judge.py#L173) · [Nhãn](../../src/gsm/address_labels.py) · [TTS](../../src/services/voice_booking/host.py#L864)

**Sửa và kiểm · 2–4 ngày.** Giới hạn kích thước và tính chất nhãn, tách field của provider khỏi instruction, có câu thay thế an toàn trước TTS khi nhãn không đáng tin. Chạy fixture nhãn sai loại, vượt chiều dài, nhãn mang chỉ dẫn và đối chiếu ID/schema, side effect, không lộ dữ liệu và nội dung đọc ra. Bổ sung đến trạng thái hậu offer trong harness DeepSeek QA.

### GS-09 · Medium · Fallback ngoài phạm vi và bằng chứng UX chưa đồng nhất

**Ba test fixture đỏ trên commit được kiểm.** Câu hỏi ngoài phạm vi nhận yêu cầu nói lại chung thay cho chỉ dẫn tới bốn chức năng. Hai test khác lệch nội dung literal sau đổi cách xưng hô. Ca timeout vẫn có phản hồi và hướng hỗ trợ. Với ca rỗng/quá dài, test dừng ở assert câu chữ nên không thể tính assertions ở sau là đã chạy. Nhánh host và graph vẫn đặt chặn trước NLU. `_offer_manual` có counter dựa vào revision/slot và ngoại lệ fare/địa điểm chung/lặp có chủ ý. Nó chưa chứng minh mọi lỗi lặp đều đạt ngưỡng hoặc luôn tự mở ticket. [Tests](../../tests/test_reliability_edge_cases.py#L10) · [Chặn input](../../src/services/voice_booking/host.py#L745) · [Fallback](../../src/agents/voice_booking_graph.py#L1297) · [Output đã lọc](guardrails-safety-verification.md)

**Sửa và kiểm · 1–3 ngày.** Kiểm hành động và state trước câu chữ. Chốt câu hướng dẫn khi ngoài phạm vi, lỗi provider, địa điểm mơ hồ và tổng đài không có người. Đếm retry theo mục tiêu khách, giữ điểm còn đúng, tách ca cố ý muốn nghe lại. Kiểm oracle ticket, scope chuyển giao, quyền và không ghi booking.

**Khoảng trống tích hợp.** Hai ca Chromium chỉ đi tới nhánh xác nhận sau khi thêm readiness vào test app, rồi dừng khi tìm selector ở footer hoặc ở nút cuộc gọi. Sửa harness để kiểm đúng UI hiện tại và giữ assertion wire, receipt, DB. Chưa đủ dữ liệu để quy timeout này cho lỗi consent của backend. [Kết quả E8–E9](guardrails-safety-verification.md)

### GS-10 · Medium · Giới hạn tài nguyên và chi phí đồng bộ chưa đủ bằng chứng tải

**Quan sát từ kiến trúc.** Có cap mặc định 40 LLM request/call và 2.000/ngày, ledger STT/TTS, room/connection caps, buffer và timeout. NLU chính của DeepSeek không phát explicit max output token trong nhánh này. Ledger khóa không chờ, đọc và ghi file đồng bộ cho mỗi lần gọi. Khi nhiều call tranh chấp, một lượt có thể thất bại vì lock hoặc budget, còn API/throttle VietMap trên mỗi tài khoản chưa có bằng chứng đủ. Độ trễ tích lũy từ STT, NLU, Judge/retry, verifier, DB và TTS. Không tìm thấy số đo overhead an toàn trên cohort đúng release. [Quota LLM](../../src/services/voice_booking/support.py#L29) · [Payload](../../src/agents/gsm_voice_understanding.py#L69) · [Timeout LLM](../../src/services/voice_booking/deepseek.py#L34) · [Giới hạn host](../../src/services/voice_booking/host.py#L1286) · [VietMap HTTP](../../src/gsm/provider_http.py#L62)

**Sửa và kiểm · 2–5 ngày.** Theo dõi queue/cap hits theo call và actor, đặt giới hạn output token phù hợp schema, kiểm chi phí assert cả lần thất bại và retry. Đo tranh chấp ledger, thời gian từng stage và chuyển hỗ trợ khi nhiều call. Chỉ đổi cơ chế quota khi số đo cho thấy lock hoặc scale ảnh hưởng. Xác nhận lỗi quota không sinh thêm call LLM và không gây mất kiểm quyền.

### GS-11 · Low · Điều phối và luật chuyển trạng thái khó rà soát xuyên kênh

**Nhận định kiến trúc.** Graph có năm node và ba nhánh nghiệp vụ, nhưng trạng thái chi tiết đặt trong nhiều helper và cờ: proposal, pending playback, paused offer, rejected route, retry và unresolved operation. Mỗi lớp đọc lại snapshot với mục đích riêng. Đối chiếu trạng thái sau LLM và trước SQL cần giữ để chống dữ liệu cũ. Phần suy ra hành động từ transcript, lập lời nhắc và phục hồi trạng thái cần có bảng quyết định rõ để kiểm tất cả nhánh. Trong thời điểm hiện tại, nhiều lối quay lại cùng kiểu lời nhắc làm khó chứng minh rằng số lượt hỏi đã bị giới hạn đúng nghiệp vụ. [Graph state](../../src/agents/voice_booking_graph.py#L1209) · [Điều phối](../../src/agents/voice_booking_graph.py#L2488) · [Ghi state và kiểm quyền](../../src/gsm/state.py#L32)

**Sửa và kiểm · 3–6 ngày sau P0.** Biểu diễn offer và trạng thái chờ xác nhận bằng kiểu dữ liệu rõ, tách quy tắc chuyển bước nghiệp vụ khỏi chọn câu trả lời. Lập test bảng cho các nhánh trước khi thu gọn code. Giữ các kiểm tra bảo vệ khác biên, và đo latency trước khi loại các kiểm đồng chức năng. Bằng chứng hiện tại chưa đủ để thêm một LLM hay đổi framework nhằm đơn giản hóa.

## Bất biến và trạng thái

| ID | Quy tắc và nguồn | Điểm thực thi chính | Đường biên và bằng chứng |
|---|---|---|---|
| INV-01 | Booking chỉ ghi khi có quyền và consent hiện hành. Contract | `bookings._commit_booking`, proof theo kênh | VERIFIED cho proof, role và owner trong fixture/DB. PARTIAL về nguồn audio, phiên WSS và attestation thực tế. GS-01–03. |
| INV-02 | Consent khóa đúng route, phương án, giá và người đi. Contract | Quote/confirmation, hash, proof, ghi từ giá đã chốt | VERIFIED cho ID/revision/expiry và render fixture. PARTIAL về nghe thật và parity lời đọc. GS-02. |
| INV-03 | Thay thông tin quan trọng vô hiệu hóa offer cũ. Contract | Revision, invalidation, quote/confirmation ID, ngay cả khi replaced ở cùng revision | VERIFIED qua PG và graph. Race đã khóa cần bao phủ thêm tổ hợp stop/restart. |
| INV-04 | Sự kiện cũ hoặc trùng không tự tạo chuyến. Contract voice | Host journal, epoch, turn, ACK, DB mutation | VERIFIED với mẫu replay và cũ được chạy. PARTIAL khi revoke và disconnect gặp DB lỗi. GS-01/04. |
| INV-05 | Một lệnh đã được cho phép không ghi trùng. Contract | Receipt theo actor/operation/key, hash, transaction, unique index call | VERIFIED trên trùng cùng key, khác kênh và cạnh tranh xe. Trùng ngữ nghĩa qua call mới chưa nằm trong contract. |
| INV-06 | Chỉ báo đặt thành công từ kết quả có thật. Contract | Graph dùng dữ liệu booking từ DB, FE quan sát event rồi đọc kết quả | VERIFIED trong đường dispatch mô phỏng và fixture mất reply. Các bước điều xe thương mại chưa triển khai trong phạm vi này. |
| INV-07 | UNKNOWN chỉ đọc lại kết quả hoặc lặp chính lệnh có khóa cũ. Contract | `gsm_backend.reconcile_booking`, frontend polling, graph key | VERIFIED mất reply trong test. PARTIAL qua process restart. GS-05. |
| INV-08 | Chủ thể ngoài scope không đọc dữ liệu chuyến. Contract | REST auth, owner hoặc operator có claim hợp lệ | VERIFIED owner và operator fixture. PARTIAL thu hồi grant thoại. GS-01. |
| INV-09 | LLM không cấp quyền ghi và không tự truyền giá hoặc booking ID có thẩm quyền. Contract và thiết kế | Tool typed, server gate, query đọc scope, response canonical | VERIFIED với schema/ID/proof fixture. PARTIAL với lỗi ngữ nghĩa tương quan sau bản đọc. GS-02/08. |
| INV-10 | Lỗi hiểu hội thoại không âm thầm đổi tuyến đã chốt hoặc ghi booking. Yêu cầu GSM-08 | Graph xử lý mơ hồ, kiểm và ghi theo slot/revision | VERIFIED ở ca quote/read-only và sửa địa chỉ fail trong fixture. Fallback có thể ghi quyền nhập tay theo thiết kế. Cửa sổ lỗi STT cũ còn PARTIAL. GS-04. |
| INV-11 | Thu hồi phiên chặn cả lần nối và lần ghi của grant thoại, và việc đối soát còn hiệu lực sau restart. Bổ sung đề xuất | Grant có thể thu hồi và pending operation bền vững | MISSING cho enforcement trọn đường. GS-01/05. |

Đọc [ma trận ca](guardrails-safety-coverage-matrix.csv) và [điều kiện thực thi](guardrails-safety-verification.md) trước khi dùng nhãn VERIFIED ngoài điều kiện của fixture.
