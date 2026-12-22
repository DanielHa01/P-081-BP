# Đổi địa chỉ khi đang được hỏi có muốn đặt chuyến

Ngày 30/11/2026, QA gửi bốn câu đặt xe tổng hợp qua adapter DeepSeek dùng cho sản phẩm. Mỗi câu được gửi một lần. Cùng bốn kết quả hiểu câu được phát lại trên hai phiên bản graph, mỗi ca bắt đầu trong một schema PostgreSQL mới sau khi agent đã đọc xong đề nghị đặt chuyến. [Câu nói và kết quả hiểu câu](cases.json)

| Khách yêu cầu | Baseline `34a8303` | Graph Git blob `70ce89c` |
|---|---|---|
| Đổi điểm đón sang Chợ Tân Định | Đổi điểm đón, giữ điểm đến và đọc lại tuyến | Cùng kết quả |
| Đổi điểm đến sang Bảo tàng Dân tộc học | Đổi điểm đến, giữ điểm đón và đọc lại tuyến | Cùng kết quả |
| Vừa nói “Được” vừa yêu cầu đi Chợ Đà Lạt | Đổi điểm đến và đọc lại tuyến | Cùng kết quả |
| “Được, mà đổi chỗ đón sang chỗ kia giúp tôi.” | “Bác cho em xin điểm đón và điểm đến nhé.” | “Bác cho em xin điểm đón mới ạ.” |

Trên PostgreSQL, ba yêu cầu có địa chỉ cụ thể ở mỗi phiên bản đều làm mất hiệu lực báo giá và đề nghị cũ. Câu chỉ “chỗ kia” giữ hai địa chỉ và yêu cầu làm rõ. Tổng cộng tám lượt đều có 0 lần gọi đặt xe và 0 booking trong DB. Kết quả theo từng ca gồm câu trả lời, danh tính đầu tuyến được giữ và trạng thái báo giá. [Kết quả PostgreSQL](outcomes.json) · [Mã băm đầu vào, graph và image](provenance.json)

Sau một lần đổi địa chỉ, PostgreSQL lưu ứng viên mới trước khi khách xác nhận tuyến. Lời đọc lại gắn với mã ứng viên của từng đầu trong cùng trạng thái. Trường địa chỉ đã chọn của đầu vừa sửa có thể còn trống ở bước này. Bài test đối chiếu hai mã trong lời đọc lại, địa chỉ mà chúng trỏ tới và đầu còn lại đã được giữ.

Các kết quả SQL gốc được thu trên baseline và graph `c68b77a`. Với graph `70ce89c`, nhóm QA phát lại đủ bốn diễn giải trên PostgreSQL độc lập. Cả bốn khớp các kỳ vọng đã lưu về lời đáp và trạng thái. Mục `integrated_postgres_recheck` trong provenance ghi tên test, bốn ca và mã băm JUnit để phân biệt hai lần đo.

## Chạy lại

Kích hoạt môi trường Python của dự án. Từ gốc repo, chạy đoạn PowerShell sau để xuất hai phiên bản đã kiểm theo mã nguồn, rồi phát lại bốn lượt cho từng phiên bản. Mỗi lần chạy tạo một thư mục tạm mới. Bộ kiểm so mã băm của graph và đối chiếu nguyên văn lời đáp với kết quả PostgreSQL đã lưu.

```powershell
$runner = (Resolve-Path eval/voice/offer-corrections-deepseek/replay.py).Path
$python = (Resolve-Path .venv/Scripts/python.exe).Path
$versions = [ordered]@{ baseline = '19f6349cc7ce4f651116acdefa48bd895b54a461'; integrated = '907217dfcdccbf9ef7e3e1f9c6d8fd92f4c150bd' }
foreach ($mode in $versions.Keys) {
    $snapshot = Join-Path $env:TEMP ('gsm08-offer-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $snapshot | Out-Null
    git archive --format=tar --output="$snapshot/source.tar" $versions[$mode] src tests eval docs/contracts/reference
    if ($LASTEXITCODE) { throw "git archive failed" }
    tar -xf "$snapshot/source.tar" -C $snapshot
    if ($LASTEXITCODE) { throw "tar failed" }
    & $python -B $runner --repo $snapshot --expect $mode
    if ($LASTEXITCODE) { throw "replay failed" }
}
```

Phép đo PostgreSQL dùng migration và thao tác lưu trạng thái thật. Dữ liệu bản đồ, đội xe, bước dựng cuộc hội thoại và tín hiệu đã phát âm thanh được mô phỏng. Lệnh tái hiện ở trên chạy offline với fixture. Bốn kết quả DeepSeek đều có trường `offer_context_edit`; [bộ 12 ca bổ trợ](../../datasets/vn-transcript-v1/README.md#đổi-địa-chỉ-khi-agent-đã-đưa-đề-nghị-đặt-chuyến) kiểm thêm tình huống thiếu trường. Mẫu này chưa đo tỷ lệ model thiếu trường, chất lượng nghe nói hay độ trễ trên thiết bị.

Để chạy lại bốn ca trên PostgreSQL riêng cho QA, đặt `GSM_TEST_DATABASE_URL` trỏ đến DB thử nghiệm rồi chạy từ gốc repo. Test dùng kết quả hiểu câu đã lưu và kiểm biên nhận phát âm thanh, câu trả lời, hai đầu tuyến, báo giá, xác nhận và số chuyến trong DB.

```powershell
$env:GSM_REQUIRE_POSTGRES_TESTS = '1'
& .venv/Scripts/python.exe -B -m pytest -q tests/test_api/test_gsm_maps_postgres.py::test_frozen_offer_correction_on_postgres
```
