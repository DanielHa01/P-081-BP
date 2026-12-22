# Báo cáo chi phí và hiệu năng GSM-08 (bản nháp)

Ngày 28/11/2026. Đây là bản nháp cho mục **Cost & Performance** của Gate 3 ([yêu cầu](report.md#nghiệm-thu-gate-3)). Báo cáo ghép số đo thật từ hai nguồn, rồi ước tính chi phí cho một cuộc gọi đặt xe. Mỗi số đều ghi rõ là **đo** hay **ước tính**.

**Tóm tắt**
- **Một cuộc gọi đặt xe tốn khoảng $0,021–0,024** cho Google STT, Google TTS và DeepSeek, chưa tính VietMap và hạ tầng. Riêng **TTS chiếm khoảng 3/4**, LLM chỉ khoảng 10–19%.
- **Độ trễ chưa đạt mục tiêu.** Cộng trung vị từng chặng ra khoảng 3,5 giây từ lúc khách nói xong đến lúc nghe câu trả lời, trong khi mục tiêu p50 là ≤ 1,2 giây. Graph agent là chặng chậm nhất.
- **Chưa thấy lỗi provider nào** trong các lần đo: STT 61/61, TTS 72/72, LLM 45/45 request trả HTTP 200.
- **Hạn mức local của TTS sắp hết trên máy dev:** đã dùng 8.147/10.000 ký tự, còn đủ cho khoảng 3 cuộc gọi. Cần nâng hạn mức hoặc dùng ledger mới trước khi pilot.

## Nguồn số liệu

| Nguồn | Khoảng đo | Code | Đo được gì | Không đo được gì |
|---|---|---|---|---|
| [Baseline Gate 3](gate3/gate3-20261127/report.md) | 27/11/2026, 10 ca, 37 lượt khách được chấm | `9034905` | Độ trễ server và graph, token LLM, kết quả đặt xe | Chạy trên **Groq**, chế độ transcript nên bỏ qua STT/TTS |
| Ledger Google trên máy dev (`.venv/voice-booking/google-usage.jsonl`) | 25–26/11/2026, các buổi thử tay | Trước `c22d9fb` | Số giây STT tính phí, số ký tự TTS, thời gian mỗi RPC, lỗi | Không biết lượt nào thuộc cuộc gọi nào, không có số booking |

Chạy lại phần Google: `python -m eval.cost.usage_summary` ([usage_summary.py](../cost/usage_summary.py)). Ledger chỉ chứa số đếm và thời gian, không có audio hay lời nói.

## Hiệu năng

| Chặng | n | p50 | p95 | Nguồn |
|---|---:|---:|---:|---|
| Google STT, một RPC (`chirp_2`, cả câu) | 61 | 1.108 ms | 1.379 ms | Đo, ledger |
| Server: nhận câu chữ → gửi khung audio đầu (TTS tắt) | 36 | 1.470 ms | 3.239 ms | Đo, Gate 3 |
| Trong đó: graph agent | 37 | 1.337 ms | 3.101 ms | Đo, Gate 3 |
| Trong đó: một request LLM (Groq) | 45 | 881 ms | 1.391 ms | Đo, Gate 3 |
| Google TTS, một RPC (Chirp3-HD, không streaming) | 72 | 883 ms | 2.760 ms | Đo, ledger |
| **Khách nói xong → nghe câu trả lời** | — | **≈ 3,5 s** | — | **Ước tính**: cộng 3 trung vị STT + server + TTS |

- Cộng trung vị không cho ra p50 thật của tổng, và chưa tính thời gian VAD chờ để biết khách đã nói xong. Số 3,5 s khớp với lần thử tay ngày 25/11 (2,8–6,2 s) nhưng vẫn chỉ là ước tính.
- **Graph agent chậm nhất.** 7/8 lượt chậm nhất ở Gate 3 là lượt đầu của mỗi ca, tức lượt phải tìm hai địa chỉ trên VietMap rồi mới gọi LLM.
- **p95 của TTS (2,8 s) đến từ câu dài.** TTS hiện tổng hợp cả câu rồi mới phát. Câu trả lời dài nhất có 442 ký tự, trung vị là 84.
- **Độ trễ LLM trên DeepSeek chưa đo.** Số 881 ms ở trên là của Groq.

## Độ tin cậy trong khoảng đo

| Dịch vụ | Thành công | Lỗi |
|---|---|---|
| Google STT | 61/61 | 0 |
| Google TTS | 72/72 | 0 |
| LLM (Groq, Gate 3) | 45/45 HTTP 200 | 0, không có 429 |
| Lần chạy ca Gate 3 | 11/11 không lỗi provider | 1 lần hỏng do dữ liệu thử cạn xe, không phải lỗi provider |

## Chi phí cho một cuộc gọi đặt xe

**Giả định**, lấy từ các ca đặt xe của Gate 3:
- 4 lượt khách nói và 5 câu agent đáp (tính cả lời chào).
- 1,125 request LLM mỗi lượt khách (45 request / 40 lượt), mỗi request trung bình 2.347 token vào và 237 token ra.
- Mỗi lượt khách tính phí trung bình 2,08 giây STT. Google làm tròn lên, nên số giây tính phí cao hơn thời lượng nói thật (1,66 giây).
- Mỗi câu agent đáp trung bình 113 ký tự.

| Dịch vụ | Khối lượng mỗi cuộc gọi | Giá niêm yết | Chi phí | Cách tính |
|---|---|---|---:|---|
| Google STT `chirp_2` | 4 × 2,08 s = 8,3 s | $0,016/phút | $0,0022 | Ước tính từ số đo |
| Google TTS Chirp 3 HD | 5 × 113 = 566 ký tự | $30 / 1 triệu ký tự | $0,0170 | Ước tính từ số đo |
| DeepSeek `deepseek-flash`, giờ thấp điểm | 4,5 request × (2.347 vào + 237 ra) | $0,15 / 1 triệu token vào (cache miss), $0,60 / 1 triệu token ra | $0,0022 | Ước tính, dùng token của Groq |
| DeepSeek, giờ cao điểm | như trên | gấp đôi | $0,0044 | Ước tính |
| VietMap | Tối đa khoảng 10 request: 2 địa chỉ × (1 autocomplete + tối đa 3 place) + 2 tuyến (ô tô, xe máy) | Chưa có bảng giá công khai | — | Đếm từ code, chưa đo |
| SMTP (OTP email) | 1 email mỗi lần đăng nhập, không tính theo cuộc gọi | Gửi qua tài khoản SMTP bằng app password, không tính phí theo email | — | — |
| Hạ tầng | Chưa có URL production; đang chạy Docker trên máy | — | — | Chưa có |
| **Tổng (STT + TTS + LLM)** | | | **$0,021 thấp điểm · $0,024 cao điểm** | |

- **TTS chiếm 72–79% chi phí.** Muốn giảm chi phí thì giảm TTS trước: rút gọn câu trả lời, lưu sẵn audio cho các câu cố định như lời chào và câu hỏi điểm đón, hoặc dùng loại giọng rẻ hơn Chirp 3 HD.
- **Chi phí LLM trên DeepSeek là trần trên.** Phần đầu prompt giống nhau ở mọi request, nên có thể được tính giá cache hit ($0,003 / 1 triệu token). Khi đó chi phí LLM giảm mạnh. Số token cũng sẽ khác vì DeepSeek dùng tokenizer khác Groq.
- **Giờ cao điểm của DeepSeek** là 01:00–04:00 và 06:00–10:00 UTC từ thứ Hai đến thứ Sáu, tức 8:00–11:00 và 13:00–17:00 giờ Việt Nam. Đây là giờ hành chính, nên phần lớn cuộc gọi thật sẽ rơi vào giá cao điểm.
- **Free tier không tính vào bảng.** Google STT miễn phí 60 phút mỗi tháng.

## Hạn mức đang chặn chi tiêu

| Hạn mức | Mặc định | Đã dùng trên máy dev | Đủ cho khoảng |
|---|---|---|---|
| Google TTS local (`GOOGLE_TTS_LIMIT_CHARACTERS`) | 10.000 ký tự, cộng dồn theo file ledger | 8.147 (81%) | Còn khoảng 3 cuộc gọi |
| Google STT local (`GOOGLE_STT_LIMIT_SECONDS`) | 600 giây | 101,5 giây (17%) | Còn khoảng 60 cuộc gọi |
| DeepSeek (`GSM_NLU_REQUESTS_PER_CALL`, `GSM_NLU_REQUESTS_PER_DAY`) | 40 request mỗi cuộc gọi, 2.000 request mỗi ngày UTC | — | Khoảng 440 cuộc gọi mỗi ngày (4,5 request mỗi cuộc gọi); trần chi phí LLM khoảng $1–2 mỗi ngày |

Bản Docker dùng ledger riêng ở `/app/data`, nên không bị ảnh hưởng bởi số đã dùng trên máy dev. Với mức mặc định trong code, một ledger mới chỉ đủ cho khoảng 17 cuộc gọi trước khi TTS bị chặn. Từ 30/11, `compose.mvp.yml` đặt mức cho pilot: TTS 30.000 ký tự (khoảng 50 cuộc gọi, tối đa khoảng $0,90) và STT 1.800 giây. Hạn mức cộng dồn theo ledger, nên chỉ đặt lại khi biết rõ đã dùng bao nhiêu.

## Còn thiếu để thành báo cáo chính thức

1. **Đo trên DeepSeek.** Tài khoản đang báo HTTP 402. Khi có số dư, chạy runner replay để lấy token, độ trễ request và chi phí thật.
2. **Đo đầu cuối có STT và TTS trên cùng một bản phát hành**, ghi theo cuộc gọi để tính được chi phí trên mỗi booking thật thay vì ghép từ hai nguồn.
3. **Đếm request VietMap và hỏi bảng giá VietMap** (maps.info@vietmap.vn).
4. **Chi phí hạ tầng** khi có URL production.

## Giá tham chiếu

Kiểm ngày 28/11/2026:
- [Google Speech-to-Text pricing](https://cloud.google.com/speech-to-text/pricing): model chuẩn V2, $0,016/phút cho 500.000 phút đầu, 60 phút miễn phí mỗi tháng. Trang không tách riêng giá `chirp_2`.
- [Google Text-to-Speech pricing](https://cloud.google.com/text-to-speech/pricing): Chirp 3 HD, $30 / 1 triệu ký tự.
- [DeepSeek API pricing](https://api-docs.deepseek.com/quick_start/pricing): `deepseek-flash` (DeepSeek-V4.1-Flash-1017). Giờ thấp điểm: $0,003 cache hit, $0,15 cache miss, $0,60 output mỗi 1 triệu token. Giờ cao điểm gấp đôi.
- VietMap: [tài liệu quy đổi request sang giao dịch](https://maps.vietmap.vn/docs/map-api/console/request-to-transaction/). Chưa tìm thấy bảng giá công khai.
