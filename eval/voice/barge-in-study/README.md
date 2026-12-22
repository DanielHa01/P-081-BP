# GSM-08 offline barge-in study

Independent review at `34a830307ae226c95229ce770ac4b658a90c0ca9`.

Keep automatic barge-in opt-in. Echo-only PCM triggered cancellation in every original echo case and in both held-out echo cases. Near-only speech also triggered cancellation. With a single post-capture PCM channel the tested VAD path can therefore label either source as customer speech. These are counts for the tested signals.

## Paired replay

The archived probe ran on an isolated export of the pinned commit and reproduced its JSON byte for byte. Four generated English SAPI WAVs from two desktop voices supply both roles. Each of the 49 unique mono 16 kHz PCM conditions ran once per setting through actual `_VoiceCall.handle`, `TurnSession`, Silero ONNX and `_VoiceCall.cancel`. The input was scheduled by frame index through the first interrupt request or 3,200 ms. DB, WebSocket output, sync and STT submission were stubbed. Each setting received identical PCM. The source study was at `e498350e326019860d490fd2cf4ac587b8c778f9`. Git showed no relevant host, store or transport changes between the two commits.

| Synthetic input | Pairs | Auto off | Auto on |
|---|---:|---:|---|
| Silence | 1 | 0/1 cancels | 0/1 cancels |
| Far only | 8 | 0/8 false cancels | 8/8 false cancels |
| Near only | 8 | 0/8 cancels | 8/8 within 300 ms, 110–130 ms after near onset |
| Far and near | 32 | 0/32 cancels | 16 before near onset, 16 within 300 ms after onset. Zero late or missed. |

All 16 premature cancels matched the first cancel time of their paired far-only mix. Among the 16 post-onset cancels, removing near speech delayed 14 and left two at the same frame. The 14 paired differences show a timing effect of adding near speech in these mixes. Echo alone explains the timing of the two ties, and the detector provides no speaker attribution. Counting all 32 as near-speech recall would mislabel the echo-only triggers. The 300 ms cutoff is the study's classification rule. The baseline also varies echo gain, impulse path, near gain and offset. It reuses two voices and the same phrases, so these mix conditions provide no independent speaker sample or field rate.

## Held-out controls

I cut and time-scaled different segments of the existing synthetic clips, swapped phrase roles, and used a new three-tap echo path at 737/789/843 ms on the input clock. This holds out signal configurations while retaining the original speakers. The near source began at 987 ms, with gain 0.18. The same-script silence and a separate four-sample impulse served as negative controls. All seven auto-off replays had zero cancels.

| Input | Auto-on first cancel |
|---|---:|
| Silence or four-sample impulse | None |
| Near only | 1,100 ms (+113 ms) |
| Gain 0.003 far only / same far + near | 1,100 / 1,100 ms |
| Gain 0.03 far only / same far + near | 840 / 840 ms |

At gain 0.003, echo alone produced the same apparently timely cancel as the overlap and near-only controls. At gain 0.03, both echo cases canceled 147 ms before near onset. These gains are arbitrary linear mix coefficients relative to normalized clips, with no mapping to device AEC attenuation or a calibrated acoustic level. The impulse control exercised a new nonspeech input. These controls leave speaker and language generalization open.

## Timing, epoch and consent

- The probe sets `first_pcm_capture` to sample zero. Production sets the active capture cursor after the first outbound PCM send. The 650 ms baseline playback marker is a synthetic placement on the PCM clock. Browser buffering, network, scheduler and output hardware affect physical playback. The reported cancellation time is the end of the 20 ms input frame that caused the host interrupt request. Silero evaluates 512-sample windows at 16 kHz (32 ms), using onset and sustain thresholds 0.5/0.35 with 96 ms minimum speech. The 1,280 ms silence rule governs utterance endpointing.
- The paired replay blocked automatic interruption during BOOKING readback and before first PCM. Wrong response ID and wrong audio epoch were ignored. Explicit interrupt with the current scope reached the backend stub even with auto off, and the host cleared its response and receipt. The probe stops at the first interrupt and stubs persistence. At the pinned source, `GsmVoiceStore.interrupt` locks the active call, checks the current epoch and increments it. The transport uses response ID and epoch to discard stale playback. These storage and browser behaviors were reviewed in source.
- Host ACK requires matching response, epoch and final frame plus current revision and BOOKING binding. The host checks the capture position against the ACK receipt before marking speech as heard. The database voice route additionally checks a completed AUDIO presentation and its later affirmative final under the current call, revision, epoch and summary binding. A cancellation or `input.started` supplies no booking proof. The pinned host and graph selection below passed 35 tests and 78 subtests. The PCM study did not exercise post-cancel STT, persistent consent or a booking transaction.

The browser requests `echoCancellation: true`. This probe injects PCM at the host, downstream of any device or browser processing. Neither achieved AEC, residual-echo levels on devices, acoustic interruption latency, nor customer speech recognition, Vietnamese STT accuracy, or false booking rates can be inferred. The English clips carry no customer data.

## Reproduce offline

### Dùng âm thanh agent đã gửi để nhận biết tiếng vọng

Server có PCM của lời đáp đã gửi và nhận tín hiệu trình duyệt đã phát xong. Thời điểm âm thực sự phát ra ở từng khung trên loa chưa quan sát được. Thí nghiệm dùng một bản sao âm thanh đã gửi, ước lượng độ trễ và cường độ tiếng vọng từ các khung trước, rồi trừ một thành phần tiếng vọng trước khi chạy cùng bộ Silero. Các tham số được khóa trước khi thử đường vọng và độ lệch đồng hồ mới. [Tham số](reference/frozen.json) · [Phép đo](reference/run.py)

| Điều kiện PCM tổng hợp | Silero hiện tại | Trừ tiếng vọng rồi chạy Silero |
|---|---:|---:|
| Chỉ có tiếng agent vọng vào mic, phát hiện nhầm khách nói | 16/16 | 9/16 |
| Agent và khách nói chồng, phát hiện khách trước lúc giọng khách bắt đầu | 20/40 | 12/40 |
| Chỉ có giọng khách, phát hiện trong vòng 300 ms | 12/12 | 12/12 |

Đây là 70 điều kiện, gồm 69 tín hiệu mic khác nhau từ bốn đoạn tiếng Anh tổng hợp. Hai điều kiện im lặng dùng cùng tín hiệu. Khi thay âm tham chiếu bằng một giọng khác, detector lại ngắt nhầm 16/16 mẫu chỉ có tiếng vọng. Khi đồng hồ lệch thêm 423 ms ở đường vọng giữ riêng, detector ngắt nhầm cả hai mẫu loại này. Trong lần đo gốc, xử lý một giây âm thanh mất 0,021 giây với Silero và 0,111 giây khi thêm bộ trừ tiếng vọng. Các số đo là thời điểm bộ phát hiện báo có tiếng nói và thời gian tính trên máy QA. [Quan sát và dữ liệu so cặp](reference/results.json)

**Pilot tiếp tục tắt tự ngắt theo mặc định.** Các đường vọng và độ lệch đồng hồ mô phỏng còn gây ngắt nhầm ngay cả khi biết chính xác nội dung agent đã gửi. Bước kiểm trên thiết bị cần đo âm ra loa, phần còn lại ở mic sau AEC và lúc khách thật bắt đầu nói trên cùng đồng hồ.

Chạy từ gốc repo để đối chiếu các dòng `rows` và bảng `summary` với số liệu đã lưu. Thời gian tính thay đổi theo tình trạng máy; `script_sha256` trong file lịch sử nhận diện bản script lúc đo. Lệnh tạo một file mới trong thư mục tạm.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:GSM_VOICE_TRACE = '0'
$env:LANGSMITH_TRACING = 'false'
$result = Join-Path $env:TEMP ('gsm08-ref-' + [guid]::NewGuid().ToString('N') + '.json')
& ./.venv/Scripts/python.exe -B eval/voice/barge-in-study/reference/run.py . --output $result
```

### Tiếng vọng và ngắt lời trên tiếng Việt

Thí nghiệm ngày 30/11 dùng bốn câu trả lời của agent và bốn WAV phía khách, tất cả đều là giọng tiếng Việt tổng hợp. Bốn WAV khách chứa ba câu khác nhau. Mỗi cặp giọng được phát qua hai đường vọng mô phỏng. Có 29 điều kiện, trong đó năm điều kiện im lặng dùng cùng tín hiệu mic. Tổng cộng có 25 tín hiệu mic khác nhau. Graph cơ sở ở commit `6864bba`. Tham số Silero và bộ trừ tiếng vọng giữ nguyên từ thí nghiệm tiếng Anh.

| Quan sát | Tắt tự ngắt | Bật tự ngắt | Bộ trừ nhận đúng câu agent | Bộ trừ nhận câu khác cùng giọng |
|---|---:|---:|---:|---:|
| Chỉ có tiếng agent vọng lại, báo ngắt nhầm | 0/8 | 8/8 | 4/8 | 8/8 |
| Chỉ có tiếng khách, báo ngắt trong 300 ms | 0/8 | 8/8 | 8/8 | 8/8 |
| Hai bên nói chồng, báo ngắt trong 300 ms và sớm hơn ca đối chứng chỉ có vọng hoặc ca đó im | 0/8 | 4/8 | 6/8 | 4/8 |

Hai cột đầu ghi thời điểm host yêu cầu ngắt. Hai cột cuối ghi thời điểm bộ phát hiện thử nghiệm báo có giọng nói. Mốc gốc là lúc giọng khách bắt đầu trên đường âm riêng. Có một ca bộ trừ báo sau mốc này 10 ms nhưng đối chứng chỉ có tiếng vọng báo ở đúng cùng khung. Ca đó được loại khỏi tử số 6/8. Cả năm đối chứng với đầu vào mic im đều không báo ngắt.

Với đúng câu agent làm tham chiếu, bộ phát hiện báo ngắt ở 0/4 mẫu vọng trực tiếp và 4/4 mẫu có phản xạ. Trong từng cặp WAV, khi đổi đường vọng, thiết kế cũng đổi độ trễ đầu tiên, hệ số khuếch đại và thời điểm chèn giọng khách. Ở nhóm chỉ có vọng, tín hiệu khách bằng 0. Kết quả ở nhóm này chưa phân biệt được ảnh hưởng của độ trễ, âm lượng và các phản xạ đến sau. Quyết định cho pilot là giữ tự ngắt mặc định tắt và duy trì thao tác **Chạm để ngắt**.

Từ thư mục gốc, dùng Python 3.10 trở lên để tính lại các mẫu số, độ trễ và đối chứng từ cả 29 dòng quan sát. Lệnh đầu chỉ dùng thư viện chuẩn. Trên máy QA đã có các phụ thuộc của dự án và model Silero, lệnh thứ hai dựng lại tín hiệu, chạy host cùng bộ phát hiện và so sánh từng khung báo ngắt với dữ liệu đã lưu. Thay đường dẫn minh họa bằng thư mục chứa đúng tám WAV tổng hợp gốc. Có thể truyền tám đường dẫn riêng theo thứ tự bất kỳ. Chương trình kiểm nội dung qua SHA-256 và in kết quả ra stdout. [Giao thức đã khóa](vietnamese/protocol.json) · [Quan sát và mã băm WAV](vietnamese/results.json)

```powershell
python -I -S -B eval/voice/barge-in-study/vietnamese/replay.py
./.venv/Scripts/python.exe -I -B eval/voice/barge-in-study/vietnamese/replay.py --wavs 'D:/QA/vietnamese-wavs'
```

#### Đối chứng tiếng vọng trên cùng câu và cùng mức âm ban đầu

QA lấy bốn đoạn agent của cùng một giọng và thử mỗi đoạn ở hai hệ số âm lượng. Trong mỗi tổ hợp, agent phát cùng câu, phần âm khách bằng 0 và bộ lọc nhận cùng bản tham chiếu. Bảng ghi số lần bộ phát hiện báo có giọng trên tám tổ hợp. [Giao thức 24 điều kiện](vietnamese/echo-path-pairs/protocol.json) · [Thời điểm báo theo từng câu và từng mức âm](vietnamese/echo-path-pairs/results.json)

| Tiếng agent đưa vào mic mô phỏng | Silero thô | Bộ lọc một độ trễ rồi Silero |
|---|---:|---:|
| Một bản sao đến sau 45 ms | 8/8 | 0/8 |
| Cùng bản sao, đến sau 120 ms | 8/8 | 0/8 |
| Giữ bản sao ở 120 ms, thêm hai phản xạ ở 168 và 216 ms | 8/8 | 8/8 |

Chỉ dời lần đến đầu tiên thêm 75 ms vẫn cho 0 báo nhầm ở nhánh có bộ lọc. Khi thêm hai phản xạ, cả tám tổ hợp chuyển từ im sang báo có tiếng. Phép can thiệp này đồng thời thêm năng lượng và hai bản sao đến muộn. Tất cả 24 quyết định Silero thô khớp khung mà host bật tự ngắt yêu cầu hủy qua backend mô phỏng. Nhánh có bộ lọc đo thời điểm detector báo. Phép so chưa đo dừng loa thực tế hay khả năng triệt vọng trên thiết bị.

`python -I -B eval/voice/barge-in-study/vietnamese/echo-path-pairs/compare.py` dùng gói QA cục bộ và kiểm từng kết quả với bộ đã lưu. Có thể thêm `--wavs <thư-mục>` để dùng riêng bốn WAV agent đúng SHA-256, với venv và model Silero của dự án. Cả tám điều kiện trùng thí nghiệm trước đều có cùng mã băm PCM và cùng quyết định.

### Phiếu kiểm trên loa và mic thật

Một người có thể thử trên **cùng một laptop**. Lần đầu dùng loa và mic tích hợp. Lần sau kết nối tai nghe Bluetooth với laptop, chọn tai nghe làm đầu ra và kiểm mic nào đang thu trong trình duyệt. Nếu vẫn dùng mic laptop, ghi đúng tổ hợp “tai nghe Bluetooth + mic laptop”. Mỗi tổ hợp có năm lượt. Mười lượt cho biết trên hai cấu hình này agent có dừng đúng lúc khách chen lời hoặc tự dừng khi phòng yên hay không. [Giao thức cho thử nghiệm lớn hơn](reference/frozen.json)

Chép WAV khách tổng hợp `.venv/g01-qa/vieneu-nha-hat-lon-ho-hoan-kiem/route.wav` sang điện thoại. Phát qua **loa ngoài điện thoại** gần mic đang dùng. Giữ cùng âm lượng và khoảng cách từ điện thoại tới mic ở những lượt có giọng khách. Laptop phát lời agent. Chỉ cần ghi điều nghe được và trạng thái hủy của host. Nếu đọc được `echoCancellation` qua `getSettings()`, ghi riêng giá trị trình duyệt báo. [WAV và mã kiểm](vietnamese/protocol.json) · [Transport của mic và loa](../../../frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts)

**Khởi chạy trên máy QA.** Thư mục `.venv/qa-evidence/physical-barge-launcher-47e581/` chứa `RUN.md`, trình chạy và bản dựng giao diện. Từ gốc repo, mở PowerShell và chạy các lệnh dưới để khởi động host trên `127.0.0.1:18761`. Người vận hành mở trang đăng nhập QA và chọn **Bật microphone** khi đã sẵn sàng. Trong PowerShell thứ hai dùng cùng `$qa` và `$py`, chạy `& $py -B "$qa/device.py" audible` hoặc thay `audible` bằng `silent`. Mỗi lệnh phát một response mới. Khi kết thúc cuộc gọi trên giao diện, dùng `stop` để đóng host rồi khởi chạy với `--auto on` cho các lượt tự ngắt. Gói `qa-launcher-sources.zip` trong thư mục QA có năm tệp mã và hướng dẫn, SHA-256 `db40ff81fc2cf0bde4aee3305ce3f99ded3dcfa3ec1f4f976ee3aaa62cb60983`. Trên máy QA khác, giải nén vào đúng vị trí tương đối, cung cấp các WAV theo giao thức và dùng `node "$qa/build.mjs"` để dựng lại giao diện từ repo.

```powershell
$qa = '.venv/qa-evidence/physical-barge-launcher-47e581'
$py = '.venv/Scripts/python.exe'
& $py -B "$qa/device.py" serve --auto off
```

Nếu host đã mở, vào [trang QA trên laptop](http://127.0.0.1:18761/dev/login) bằng cửa sổ Chrome riêng tư, dùng tài khoản thử ghi trong `RUN.md`, chọn **Bắt đầu cuộc gọi** rồi **Bật microphone**. Khai báo hàm dưới đây một lần trong PowerShell tại gốc repo.

```powershell
function Thu { & .venv/Scripts/python.exe -B .venv/qa-evidence/physical-barge-launcher-47e581/device.py @args }
```

Gõ `Thu audible` để agent phát câu 5,56 giây. Sau mỗi lượt, gõ `Thu status` trước khi phát câu tiếp. Ghi mỗi kết quả trên một dòng, ví dụ `Loa laptop + mic laptop | chỉ vọng | agent đọc hết | matching_drain_ack=true`. Khi đổi chế độ, kết thúc cuộc gọi, đóng cửa sổ riêng tư và gõ `Thu stop`. Trong cửa sổ PowerShell dành cho host chạy lại với `serve --auto on`, rồi mở cuộc gọi mới. Khi thử xong, kết thúc cuộc gọi và dùng `Thu stop` lần cuối.

**Phạm vi đã kiểm trước khi dùng thiết bị.** Chromium với mic tổng hợp chạy ba lượt cho mỗi cấu hình bật/tắt. Khi phát hết câu, client nhận đủ 278 khung PCM (5,56 giây) và xác nhận đã phát xong. Lượt bấm ngắt khi auto tắt và lượt có giọng khách tổng hợp khi auto bật hủy đúng response. Cả hai cấu hình đều đóng track, WebSocket và tiến trình sau khi thử. Host, Silero, giao diện, AudioWorklet và WebSocket dùng mã sản phẩm. Trạng thái cuộc gọi nằm trong bộ nhớ, STT trả văn bản rỗng và TTS phát WAV cố định. Đầu ra Chromium được tắt tiếng trong phép kiểm tự động này.

| Lượt trên mỗi đường âm | Thực hiện | Kết quả cần ghi |
|---|---|---|
| Chuẩn, tự ngắt tắt | Gõ `Thu audible` và nghe hết câu trong phòng yên. | Agent có đọc hết câu không. Ghi `matching_drain_ack`. |
| Chạm để ngắt, tự ngắt tắt | Phát câu mới rồi bấm **Ngắt phản hồi** khi nghe agent nói. | Có nghe câu dừng giữa chừng không. Ghi `matching_manual`. |
| Chỉ vọng, tự ngắt bật | Gõ `Thu audible`. Người thử và điện thoại giữ im. | Agent đọc hết hay tự dừng sớm. Ghi `cancel_reason`. |
| Chỉ khách, tự ngắt bật | Gõ `Thu silent` rồi phát WAV khách từ điện thoại ngay trong lượt im dài 5,56 giây. | Host có báo hủy khi điện thoại phát câu khách không. Ghi `cancel_reason`. |
| Nói chồng, tự ngắt bật | Gõ `Thu audible`. Khi nghe agent bắt đầu nói, phát WAV khách từ điện thoại. | Agent dừng trước khi khách nói, dừng khi khách nói hay vẫn đọc hết câu. Ghi `cancel_reason`. |

Xáo thứ tự ba lượt bật tự ngắt và ghi thứ tự đã dùng. Để đo độ trễ âm học, ghi giọng khách và âm loa trên hai kênh cùng đồng hồ lấy mẫu. Kiểm đồng bộ, rò âm giữa kênh và điểm kết thúc tự nhiên bằng lượt chuẩn. Độ trễ bằng thời điểm cuối của âm agent cũ trừ thời điểm bắt đầu giọng khách. Nếu lượt chỉ vọng cũng tự ngắt ở cùng mốc trong sai số đo, ghi “chưa phân biệt được tác nhân”. Nếu thiếu đồng hồ chung, chỉ báo kết quả hủy ở host và để trống độ trễ âm học. Việc đo mức vọng sau AEC còn cần tín hiệu từ chính track mic đã xử lý, đồng bộ với tín hiệu phát. ACK cuối câu chỉ xác nhận giao thức.

Bàn giao một dòng cho mỗi lượt, gồm thiết bị, điều kiện, AEC quan sát, mốc và sai số, kết quả hủy, nguyên nhân thiếu nếu có. Mẫu phiếu chi tiết trên máy QA nằm ở `.venv/qa-evidence/vi-barge-audit-88951c/RUN_CARD.md`. Hiện chưa có lượt đo vật lý được ghi nhận trong phép thử này.

### Historical host replay

The study includes all four synthetic fixtures and the generator. Regenerating the clips with other voice packages can change the WAV bytes. The measured environment used Python 3.13.5, faster-whisper 1.2.1, onnxruntime 1.32.0, NumPy 2.5.4 and CPUExecutionProvider. From the repository root, copy the study into a fresh temporary directory for replay. Use the same product code to compare historical results.

```powershell
$probe = Join-Path $env:TEMP ('gsm08-barge-' + [guid]::NewGuid().ToString('N'))
Copy-Item -LiteralPath 'eval/voice/barge-in-study' -Destination $probe -Recurse
$env:PYTHONPATH = (Get-Location).Path
$env:PYTHONUTF8 = '1'
$env:GSM_VOICE_TRACE = '0'
$env:LANGSMITH_TRACING = 'false'
& ./.venv/Scripts/python.exe -B (Join-Path $probe 'probe.py')
& ./.venv/Scripts/python.exe -B (Join-Path $probe 'review.py')
& ./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/test_api/test_voice_host.py tests/test_api/test_voice_booking_graph.py -k 'barge or readback or stale or playback or epoch or consent'
```

Both probes use local inference. These hashes identify the artifacts **at the time of the study**. The checked-in runners have updated formatting and imports. Replay reproduced every measurement and every input hash, including the seven held-out controls. The `script_sha256` field identifies the exact runner used for each replay.

| File | SHA-256 |
|---|---|
| `silero_vad_v6.onnx` | `4cbf549b8326f60f80f2536d9eefeb450a9abe83365a098031c89719f1be17d2` |
| `probe.py` | `0de53554734933c370f9816f48ac80ac9ccf37611acc35dabea07c2b4bef5033` |
| `result.json` | `2f60600d7de5fac7395cfe07426f911c0092e19aa2d0d4285b40ff402a508a64` |
| `review.py` | `a9d7e86226d30d5dd9adc65dea7d3c27ed06d51497c9cab7f47e9c942d06b05a` |
| `heldout.json` | `2535b0816df7cf3cf582a5ebdf48a9fff9424ae0ae5ed140af02f920bddb26d1` |
