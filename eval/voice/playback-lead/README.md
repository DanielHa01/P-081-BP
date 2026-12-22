# Đệm phát TTS 650/350 ms trên Chromium

**Giữ đệm 650 ms của bản sản phẩm.** Trong 60 cặp thử, mức 350 ms phát marker PCM đầu tiên sớm hơn trung vị 300 ms ở cả bốn điều kiện. Khi giữ khung 900 ms rồi gửi dồn, 14/15 lượt ở mức 350 ms có khoảng im lặng giữa câu (516–544 ms, p50 532 ms, p95 544 ms). Mức 650 ms có 0/15 lượt. Tần suất stall trên máy khách thật chưa được đo.

| Khoảng giữ khung | Cặp | Marker đầu p50/p95 ở 650 ms | Marker đầu p50/p95 ở 350 ms | Tiết kiệm theo cặp p50/p95 | Lượt hở âm ở 650 / 350 |
|---|---:|---:|---:|---:|---:|
| 0 ms | 15 | 650/650 | 350/358 | 300/372 | 0/15 · 0/15 |
| 150 ms | 15 | 650/650 | 350/358 | 300/380 | 0/15 · 0/15 |
| 450 ms | 15 | 650/650 | 350/358 | 300/388 | 0/15 · 0/15 |
| 900 ms | 15 | 650/650 | 350/350 | 300/396 | 0/15 · 14/15 |

## Cách đo và giới hạn

Tại `f4991b33d59e03b81ab551142c93870c19e644fc`, CallPage cấp WebSocketVoiceTransport cho cuộc gọi LIVE. Với `AGENT_TTS`, transport đặt lịch khung đầu sau 650 ms và dùng lại mức đệm đó khi cạn dữ liệu. Runner đọc trực tiếp thân hàm phát, xác nhận phát xong và dừng phát từ Git. Nó thay đích phát bằng AudioWorklet đếm mẫu, dùng cùng PCM và cùng lịch giao khung ở hai nhánh. Đó là điểm render trong Chrome headless, chưa đo latency từ cuối lời khách tới loa hoặc mức độ dễ nghe.

PCM tổng hợp 16 kHz, 20 ms/khung, biên độ ±0,25 từ mẫu đầu. Host phát trước 20 khung, sau đó một khung mỗi 20 ms. Từ khung giữa câu, harness giữ các khung trong khoảng định trước rồi giao dồn. Ba độ dài 1/3/8 giây × 5 lần × 4 điều kiện. Bốn điều kiện dùng chung AudioContext, đảo thứ tự hai nhánh qua mỗi lần lặp. Mốc đầu là thời gian render marker đầu trừ currentTime lúc nhận khung đầu. Phân vị dùng nearest rank.

Worklet ghi nhận bước nhảy đồng hồ thiếu callback ở 44/60 lượt của đệm 650 ms và 52/60 lượt của đệm 350 ms, lớn nhất tương ứng 16 và 96 ms. Chỉ mẫu im lặng quan sát được mới tính là hở âm. Lịch giao khung dự đoán có gián đoạn ở cả 15 lượt của điều kiện 350/900 ms. Một lượt ở câu 1 giây có bước nhảy đồng hồ và ghi nhận 0 mẫu im lặng. Số quan sát được là 14/15.

Bốn điều kiện chạy đồng thời trong cùng AudioContext. Trong năm lần lặp, ba lần chạy nhánh 650 ms trước và hai lần chạy nhánh 350 ms trước. Chênh lệch đệm được đặt trước là 300 ms. Bốn mốc đầu 254–278 ms của nhánh 350 ms sớm hơn lịch đặt và làm mức tiết kiệm p95 tăng lên 372–396 ms; p95 này có sai lệch của đồng hồ headless. Cả 120/120 lượt đủ mẫu và có đúng một ACK tại hoặc sau mẫu cuối theo đồng hồ browser. Bước tiếp theo là đo tuần tự bằng âm thanh tiếng Việt và loopback thiết bị thật.

## Tính lại và phát lại

Từ gốc repo, tính lại từ [observations.json](observations.json) với Python chuẩn. Lệnh đầu dùng dữ liệu đã lưu, mất dưới một giây trên máy kiểm.

```sh
python -B eval/voice/playback-lead/summarize.py
```

Chỉ khi cần thu dữ liệu mới, dùng Node, Playwright đã cài ở `frontend/node_modules`, Chrome có sẵn và Git chứa SHA trên. Runner dùng Chrome cài theo channel `chrome`; biến `GSM_RESEARCH_CHROME` cho phép chọn binary đã cài. Lệnh PowerShell sau tạo file tạm mới, không tải tài nguyên.

```powershell
$replayFile = Join-Path ([IO.Path]::GetTempPath()) ("gsm08-playback-" + [guid]::NewGuid() + ".json")
$env:GSM_RESEARCH_REPS = '5'
node eval/voice/playback-lead/paired.cjs $replayFile
python -B eval/voice/playback-lead/summarize.py $replayFile
```

Mỗi phần tử `rows` giữ thứ tự nhánh, thời điểm, số mẫu, ACK và sai lệch lịch giao. Mỗi phần tử `gaps` là cặp số mẫu [khoảng cách giữa hai marker trừ một, số mẫu im lặng thực đã quan sát]; hiệu là số mẫu bị bỏ qua trên đồng hồ. 16 mẫu tương ứng 1 ms. Số mẫu kỳ vọng là duration × 16.000. Hai ca hủy trước phát nằm ở `extra.cancel`. Kết quả thu bằng Chrome 158.0.8127.37, Playwright 1.60.0 và Node 22.14.0.

`scriptSha256` trong quan sát trỏ tới runner lúc đo (`ecc4e333d638e73a91c25978ab1a0beca5923a0c3b211edd393af810673c717e`). Bản đóng gói thay phần tìm browser, chọn file đích và tuần tự hóa. Thân phép đo trong browser và worklet đã đối chiếu trùng khớp. Khi đóng gói, toàn bộ dữ liệu gốc được dựng lại từ bản rút gọn và so bằng nhau từng trường. SHA-256 của file rút gọn là `c8ed8c682da61cc9f11dd01b36ed5baa1e4377f9f9e90f52c71b8cbba9df575e`.
