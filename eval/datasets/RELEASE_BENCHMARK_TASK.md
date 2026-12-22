# Chuẩn bị bộ ca chuẩn GSM-08

**Việc cần bàn giao:** một bộ WAV có lời thoại chuẩn và một bộ kịch bản để QA chạy lại trên mỗi bản GSM-08. Chuẩn bị theo ba bước dưới đây. [Nguồn yêu cầu trong PRD](../../docs/product/GSM08_PRD.html#kịch-bản-nghiệm-thu)

## Nhập speech từ Hugging Face

Dùng lệnh sau từ thư mục gốc trong Python environment đã cài requirements của dự án. Lệnh tạo một pack speech độc lập trong thư mục mới, có manifest, JSONL, thư mục fixtures và audio. Ví dụ tải ba hàng đầu để kiểm đường đi. Đợt benchmark chính cần lấy đủ vùng từ cùng revision và kiểm bảng coverage. ViMD gắn nhãn CC BY-NC-ND 4.0 và công bố mục đích nghiên cứu. Người chuẩn bị xác minh quyền dùng cho đợt QA, kể cả khi gửi audio tới provider, và ghi phạm vi sử dụng đã duyệt vào `--usage-terms`. [Dataset card và điều kiện của ViMD](https://huggingface.co/datasets/nguyendv02/ViMD_Dataset)

```powershell
python -m pip install "datasets>=4,<5"
$repo = 'nguyendv02/ViMD_Dataset'
$rev = (Invoke-RestMethod "https://huggingface.co/api/datasets/$repo").sha
$pack = Join-Path $env:TEMP 'gsm08-vimd-smoke'
python -m eval.release.prepare_dataset import-hf --repository $repo --revision $rev --split test --id-column filename --text-column text --audio-column audio --region-column region --speaker-column speakerID --audio-origin recorded --usage-terms 'ViMD research, CC BY-NC-ND 4.0' --limit 3 --output $pack
python -m eval.release validate-dataset --manifest "$pack/manifest.json"
python -m eval.release.prepare_dataset coverage --manifest "$pack/manifest.json"
```

Lưu SHA 40 ký tự trong manifest và dùng lại đúng SHA đó cho release sau. Mỗi hàng giữ ID nguồn, nhãn vùng/nhiễu và mã speaker nếu có. `case_id` dùng hash của ID nguồn. Ghi `--noise-column` nếu nguồn có nhãn, giá trị không xác định được tính trong unknown. Để map nhãn khác, truyền `--region-map mapping.json` hoặc `--noise-map mapping.json` chứa object như `{"Bắc":"north","Trung":"central","Nam":"south"}`. Coverage in số clip theo từng vùng, điều kiện, số speaker biết được, ô thiếu và fingerprint. Các clip nhập mặc định chỉ đo WER; để đo thời gian kết thúc lời hoặc turn detection, bổ sung đoạn lời đã kiểm bằng tai.

Nếu đã có snapshot riêng, dùng cùng lệnh import với `--rows private/rows.jsonl --audio-root private`, bỏ bước cài datasets. Mỗi dòng export UTF-8 có các cột đã ánh xạ, ví dụ `{"filename":"clip001","text":"Đến nhà ga","region":"North","speakerID":"sp-01","audio":"wav/clip001.wav"}`. File WAV PCM 16-bit mono/stereo phải nằm dưới audio root. Ví dụ lỗi khi bỏ nội dung text là `source row 1: missing reference transcript`; trùng hai ID báo `duplicate source ID`; cùng WAV dưới hai ID báo `duplicate audio`. Import lỗi giữ nguyên thư mục đích chưa tồn tại. Có thể tách thư mục audio ra khỏi pack sang ổ QA riêng, giữ cấu trúc `<audio-root>/audio/*.wav` và truyền `--audio-root` cho validate, coverage và batch. Chỉ chia sẻ fingerprint và thống kê đã khử định danh.

### Mẫu ViMD đã khóa cho QA vùng miền

[Mẫu 21 clip](vimd-pilot.json) ghim revision `3a5b30157034e7eadd5c75fae1a820c6f9383398`, SHA-256 của từng shard gốc và vị trí từng clip. Sáu clip `valid` dùng để chỉnh trên tập phát triển, hai clip mỗi miền. Giữ riêng 15 clip `test` đến khi khóa cấu hình, năm clip mỗi miền. Có 21 mã người nói khác nhau. Trong toàn bộ 1.900 hàng valid và 2.026 hàng test, hai mã người nói xuất hiện ở cả hai split. Quá trình chọn đã bỏ cả hai mã và mọi hàng của 20 người nói trong smoke ViMD trước đó.

| Miền | Valid · số hàng nguồn | Valid · clip đủ điều kiện đã đo / giây | Test · số hàng nguồn | Test · clip đủ điều kiện đã đo / giây |
|---|---:|---:|---:|---:|
| Bắc | 752 | 10 / 205,09 | 783 | 11 / 182,17 |
| Trung | 602 | 8 / 155,46 | 623 | 6 / 126,99 |
| Nam | 546 | 8 / 174,19 | 620 | 8 / 175,61 |

Parquet thiếu cột thời lượng mà dataset card mô tả. Audit giới hạn ở hàng đầu mỗi row group để tránh tải toàn shard. Trong 54 header mục tiêu, 52 đọc được, một clip miền Nam dài 30,128 giây vượt trần. 51 clip có header hợp lệ là mẫu thuận tiện theo thứ tự đóng gói. Thời lượng các hàng còn lại chưa xác minh. Với seed trong manifest, mỗi split/miền duyệt luân phiên các tỉnh theo thứ tự SHA-256 của `seed|province|province_code`; trong từng tỉnh lấy clip tiếp theo theo SHA-256 của `seed|clip|filename` và bỏ người đã chọn. Các clip là tiếng Việt phát thanh, vùng theo nhãn nhà phát hành. [Dataset card và tác giả Dinh et al.](https://huggingface.co/datasets/nguyendv02/ViMD_Dataset/blob/3a5b30157034e7eadd5c75fae1a820c6f9383398/README.md) · [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/)

**Dựng pack offline từ shard đã cấp.** Dùng Python ≥3.11 với requirements ở gốc repo, [Voice](../voice/requirements.txt) và pyarrow từ dependency `datasets` ở trên. Đặt các shard gốc từ thư mục `data/` của revision đã ghim trên máy QA. Từ gốc checkout, lưu đoạn sau thành `recover_vimd.py` trong thư mục riêng nằm ngoài repo. Hàm `normalize_audio` của driver giải mã toàn câu sang mono 16 kHz với trần 480.000 mẫu (30 s), kiểm được offline. Giữ WAV gốc để importer khóa hash. Nếu check trượt, ghi nhận clip thiếu hoặc sai và kiểm lại trước khi đóng pack.

```python
import hashlib
import io
import json
import math
import sys
import wave
from pathlib import Path
import pyarrow.parquet as pq

sys.path.insert(0, str(Path.cwd()))
from src.services.voice_booking.stt import normalize_audio

shards, dest = (Path(p).resolve() for p in sys.argv[1:])
pins = json.loads(Path("eval/datasets/vimd-pilot.json").read_text(encoding="utf-8"))
if not __debug__ or dest.is_relative_to(Path.cwd()):
    raise ValueError("Use normal Python and a fresh private directory outside the checkout")
dest.mkdir(parents=True, exist_ok=False)
for name, expected in pins["shard_sha256"].items():
    with (shards / name).open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == expected, name

exports = {"valid": [], "test": []}
speakers = set()
for clip in pins["clips"]:
    table = pq.ParquetFile(shards / clip["shard"]).read_row_group(
        clip["row_group"], columns=["filename", "speakerID", "region", "text", "audio"])
    row = table.slice(0, 1).to_pylist()[0]
    assert (row["filename"], row["speakerID"], row["region"].lower()) == (
        clip["filename"], clip["speakerID"], clip["region"])
    assert row["speakerID"] not in speakers
    speakers.add(row["speakerID"])
    data = row["audio"]["bytes"]
    with wave.open(io.BytesIO(data)) as w:
        assert (w.getnframes(), w.getframerate()) == (clip["frames"], clip["rate"])
    normalized, _ = normalize_audio(data)
    row["decoded_sha256"] = hashlib.sha256(normalized.wav).hexdigest()
    with wave.open(io.BytesIO(normalized.wav)) as w:
        n = w.getnframes()
        assert (w.getnchannels(), w.getframerate()) == (1, 16000) and 0 < n <= 480000
        assert abs(n * clip["rate"] - clip["frames"] * 16000) <= clip["rate"]
        assert math.ceil(n / 16000) == math.ceil(clip["frames"] / clip["rate"])
    row["audio"] = hashlib.sha256(data).hexdigest() + ".wav"
    with (dest / row["audio"]).open("xb") as f:   # Reject duplicate audio across both splits.
        f.write(data)
    exports[clip["split"]].append(json.dumps(row, ensure_ascii=False))
for split, lines in exports.items():
    (dest / (split + ".jsonl")).write_text("\n".join(lines) + "\n", encoding="utf-8")
```

Trong PowerShell, kích hoạt venv và đặt `$shards` là thư mục chứa Parquet, `$qa` là đường dẫn **chưa tồn tại** trên ổ QA riêng và `$script` là đường dẫn đoạn Python ở trên. Điền `$approvedUse` bằng phạm vi dùng nghiên cứu đã được owner xác nhận, kèm “ViMD, Dinh et al., CC BY-NC-ND 4.0”. Chạy từ gốc repo. Khi seed hoặc điều kiện nguồn thay đổi, tạo pack phiên bản riêng.

```powershell
python -B $script $shards $qa
if ($LASTEXITCODE) { throw 'ViMD source verification failed' }
$pins = Get-Content -Raw eval/datasets/vimd-pilot.json | ConvertFrom-Json
foreach ($split in 'valid','test') {
  $pack = Join-Path $qa "pack-$split"
  python -B -m eval.release.prepare_dataset import-hf --repository $pins.repository --revision $pins.revision --split $split --rows "$qa/$split.jsonl" --audio-root $qa --speaker-column speakerID --audio-origin recorded --usage-terms $approvedUse --output $pack
  if ($LASTEXITCODE) { throw 'ViMD import failed' }
  python -B -m eval.release validate-dataset --manifest "$pack/manifest.json"
  if ($LASTEXITCODE) { throw 'ViMD pack verification failed' }
  $hashes = @{}
  Get-Content "$qa/$split.jsonl" -Encoding utf8 | ForEach-Object {
    $r = $_ | ConvertFrom-Json
    $hashes[$r.filename] = [IO.Path]::GetFileNameWithoutExtension($r.audio)
  }
  Get-Content "$pack/speech.jsonl" -Encoding utf8 | ForEach-Object {
    $c = $_ | ConvertFrom-Json
    if ($c.audio_sha256 -ne $hashes[$c.source_row.id]) { throw 'Source/pack hash mismatch' }
    $hashes.Remove($c.source_row.id)
  }
  if ($hashes.Count) { throw 'Missing source IDs' }
}
```

Importer in coverage theo miền và fingerprint, ghi hash WAV gốc vào `speech.jsonl`. Giữ `decoded_sha256` trong export riêng để đối chiếu khi dựng lại bằng cùng decoder. Hai profile dùng cùng pack, fingerprint, scorer, phương thức Google V2 Recognize và locale `vi-VN`. Ghi model/region hiệu lực từ `provider_profile` của preflight, SHA build, SDK và model trong span của attempt. Mặc định repo là `chirp_2/asia-southeast1`; so với `chirp_3/eu` là so cả model lẫn vùng xử lý. Báo WER theo miền và gộp bằng tổng thay/xóa/chèn chia tổng token tham chiếu trên cùng cặp clip, kèm số cặp thiếu và lỗi provider. Điểm đón/đến, số nhà/cổng và đảo vai cần tập lời đặt xe riêng có nhãn giá trị và vai trò.

**Dự trù hai profile, trước khi xin phép gọi thật.** Tính `2 × Σ ceil(frames/rate)` giây mono, mỗi retry giữ thêm tối đa 30 giây. Giá niêm yết V2 Standard bậc đầu là 0,016 USD/phút, SKU 3099-B70F-0949. Cột USD là mức trần dịch vụ STT, làm tròn lên đến 5 chữ số thập phân. [Biểu giá Google](https://cloud.google.com/speech-to-text/pricing)

| Thiết kế | Hai profile · request / giây làm tròn | Tối đa có retry · request / giây | USD tối đa |
|---|---:|---:|---:|
| 6 valid | 12 / 276 | 14 / 336 | 0,08960 |
| 15 test | 30 / 646 | 34 / 766 | 0,20427 |
| Cả hai đợt | 42 / 922 | 48 / 1.102 | 0,29387 |
| Mở rộng tùy chọn · 90 clip mới ≤30 s, 30 mỗi miền | ≤180 / 5.400 | ≤198 / 5.940 | 1,58400 |

Mỗi profile dự phòng 1 retry cho valid, 2 cho test, hoặc 9 cho đợt 90 clip. Nếu gộp cả mở rộng, trần là 246 request / 7.042 giây / 1,87787 USD. Phương án rẻ hơn chạy một profile trên valid, tối đa 7 request / 168 giây / 0,04480 USD. Mẫu 90 mới là kịch bản dự toán. Trước khi khóa mẫu, cần đo thời lượng trên frame đầy đủ, loại người của pilot/smoke và người trùng hai split, cố định một clip đủ điều kiện/người, trải đều tỉnh theo seed đã ghi, báo thiếu nếu không đủ 30 người/miền.

Trước khi chạy trên QA, Sang đối chiếu mục đích nghiên cứu, quyền gửi dữ liệu đến vùng Google đã chọn và quota còn lại. Dự trù cả đợt theo giây làm tròn và số retry của từng case. Xin owner duyệt trước khi dự kiến tiêu nhiều credit. Sau hai chu kỳ sửa/đánh giá hoặc khi hết timebox, đối chiếu kết quả và chi phí để quyết định bước tiếp theo. WAV, lời tham chiếu, giả thuyết và log ở máy QA riêng. Bàn giao fingerprint, profile và thống kê đã lọc. [Hướng dẫn release](../release/README.md)

### Chọn dữ liệu tiếng nói sát nghiệp vụ đặt xe

Kết quả kiểm metadata ngày 30/11/2026 giúp chọn dữ liệu cho hai câu hỏi riêng. ViMD dùng để khảo sát nhận dạng giọng vùng miền. Để biết một lỗi STT có làm agent đổi nhầm địa chỉ hoặc hiểu sai lời đồng ý, cần audio có nhãn nghiệp vụ và trạng thái hội thoại trước khi khách nói.

| Nguồn và phiên bản | Phạm vi đã kiểm | Dùng trong GSM-08 |
|---|---|---|
| Speech-MASSIVE, `vi-VN`, `ff792feb` | Trong 2.033 bản ghi validation có 27 câu gắn intent `transport_taxi`. Tám câu của sáu người nói có nhãn địa điểm, mỗi câu một địa điểm. Khi đọc cả 27 câu, QA không thấy câu nào có địa chỉ kèm số nhà, sửa tuyến hay trả lời đề nghị đặt xe. Các ID người nói validation không trùng tập train-115. | Tám câu có thể kiểm nhận dạng một địa điểm trong yêu cầu gọi xe. Release dùng CC BY-NC-SA 4.0. Số đếm trên thuộc validation; bộ test chính thức có kiểm soát truy cập. [Thẻ dữ liệu](https://huggingface.co/datasets/FBK-MT/Speech-MASSIVE/blob/ff792febc16187a21e5bca38fb02a55daf91dc05/README.md) |
| PhoATIS, `6576fc3d`, và PhoATIS_Disfluency, `256b700a` | Trong 893 câu test về hàng không, 693 có nhãn địa danh hoặc mã địa lý ở cả nơi đi và nơi đến. Sau khi bỏ phần nói vấp theo nhãn, 892/893 câu của bản disfluency khớp câu cùng hàng ở bản gốc sau chuẩn hóa. | Đối chứng vai trò nơi đi/nơi đến trên văn bản. Hai bản có chung nguồn câu; không cộng chúng thành hai mẫu độc lập. [PhoATIS và điều kiện sử dụng](https://github.com/VinAIResearch/JointIDSF/blob/6576fc3d40fbb8de35c9ad468b37bcbb14e6a9bb/README.md) · [Bản disfluency](https://github.com/VinAIResearch/PhoATIS_Disfluency/blob/256b700a970a0c228ba904d36e329fa018031652/README.md) |
| VN-SLU, Interspeech 2024 | Tác giả báo cáo 17.321 phát ngôn của 240 người trong các tình huống nhà thông minh và trợ lý ảo. | Có giá trị tham khảo cho cách thu và gán nhãn câu lệnh nói. QA chưa xác minh được tệp phát hành và số ca đặt xe ở cấp từng dòng. [Bài báo của nhóm tác giả](https://www.isca-archive.org/interspeech_2024/tran24b_interspeech.html) |

**Cách kiểm lại số đếm.** Trên máy QA, script và cache metadata nằm trong `.venv/qa-evidence/viet-booking-sources-2026-11-30/`. Chạy `python -B .venv/qa-evidence/viet-booking-sources-2026-11-30/metadata.py --offline speech`; thay `speech` bằng `pho` hoặc `disfluency` để đối chiếu hai nguồn văn bản. Trên máy khác đã có các shard validation chính thức, có thể tái hiện các mẫu số Speech-MASSIVE bằng đoạn dưới. Chạy từ thư mục gốc của bản dữ liệu đã tải ở đúng revision. Phép kiểm chỉ đọc ba cột metadata.

```python
from pathlib import Path
import re
import pyarrow.parquet as pq

columns = ["intent_str", "annot_utt", "speaker_id"]
rows = [r for path in sorted(Path("vi-VN").glob("validation-*.parquet"))
        for r in pq.read_table(path, columns=columns).to_pylist()]
taxi = [r for r in rows if r["intent_str"] == "transport_taxi"]
places = [r for r in taxi if re.search(r"\[\s*place_name\s*:", r["annot_utt"])]
assert (len(rows), len(taxi), len(places), len({r["speaker_id"] for r in places})) == (2033, 27, 8, 6)
```

**Thử nghiệm đề xuất.** Sáu người nói sáu lượt mỗi người theo tình huống, dùng địa danh công cộng hoặc hư cấu. Hai người cho tập phát triển (12 lượt), bốn người cho tập đánh giá giữ riêng (24 lượt). Sáu tình huống gồm yêu cầu đủ hai đầu có số nhà, sửa điểm đón, sửa số nhà điểm đến, chọn trong danh sách, đồng ý và từ chối một đề nghị có báo giá. Tách người nói, địa danh và tổ hợp số nhà giữa hai tập từ trước khi thu.

Hai người nghe tiếng Việt gán nhãn độc lập từ audio và ngữ cảnh trước lượt, trước khi xem đầu ra mô hình. Chạy transcript tham chiếu và transcript STT qua cùng phiên bản graph, cùng trạng thái và kết quả công cụ cố định. Báo riêng lỗi vai trò đón/đến, số nhà, lựa chọn và đồng ý nhầm; đối chiếu câu agent hỏi hoặc đọc lại ở lượt kế tiếp cùng WER. Công bố số ca và số người bên cạnh tỷ lệ. Mỗi tình huống chỉ có bốn lượt giữ riêng. Các số trên là thiết kế cho một đợt thu có đồng ý; hiện chưa có kết quả nhận dạng trên 36 lượt.

## Tạo golden bằng agent

Bắt đầu với [prompt, nhãn và checklist review](GOLDEN_AUTHORING.md) và [pack transcript chạy được](golden-starter/manifest.json). Chạy coverage riêng cho từng pack. Đối chiếu số ca thành công, mơ hồ, thiếu hoặc đổi địa chỉ, chọn xe, từ chối, hết hạn báo giá, hết xe, API lỗi, timeout sau ghi và gửi lặp. Bảng đếm dựa vào nhãn scenarios đã duyệt. Người nhận lưu cả bảng ô thiếu, revision nguồn, fingerprint, phiên bản nhãn và vị trí audio riêng.

## 1. Hiểu một ca trước khi chuẩn bị

Ví dụ **khách đổi điểm đến sau khi đã có báo giá**.

- **Trước khi chạy**, chuẩn bị một cuộc gọi đang có báo giá Ga Hà Nội → Nội Bài, địa điểm Nhà Hát Lớn và một ô tô còn trống. Đây là *fixture*, tức phần chuẩn bị ban đầu của chính dataset.
- **Khi chạy**, khách nói “Đổi điểm đến sang Nhà Hát Lớn Hà Nội giúp tôi”, xác nhận tuyến mới, chọn xe rồi đồng ý đặt.
- **Đáp án đúng** là hệ thống vô hiệu báo giá tuyến cũ, báo giá lại theo tuyến mới và giữ 0 chuyến khi khách chưa đồng ý. Sau khi đồng ý, phải có đúng 1 chuyến và mã chuyến, với điểm đến là Nhà Hát Lớn.

Viết các ca khác theo cùng cách: **chuẩn bị gì → khách làm gì → kiểm thấy gì → cuối cùng còn mấy chuyến**. Các ca dùng chung trạng thái ban đầu có thể trỏ tới cùng một file trong thư mục `fixtures/`.

## 2. Thu WAV và ghi đáp án

Mốc đầu là **40 lượt có lời nói**. Mỗi lượt có một nhóm chính. Có thể gắn thêm điều kiện phụ, chẳng hạn một mẫu địa chỉ khó được thu trong tiếng ồn.

| Nhóm | Số lượt | Thu gì và ghi đáp án ra sao |
|---|---:|---|
| Yên tĩnh | 8 | Câu ngắn và câu đầy đủ thông tin đặt xe. Ghi nguyên văn và các trường khách thực sự nêu. |
| Có tiếng ồn | 10 | Thu lời khách trên nền nhiễu thật hoặc tạo thử. Ghi loại nhiễu và đánh dấu lúc lời nói bắt đầu, kết thúc. |
| Địa chỉ khó hoặc dễ nhầm | 10 | Dùng tên riêng, số nhà, tên trùng hoặc hai địa điểm dễ đảo vai trò. Ghi rõ địa điểm nào là chỗ đón và chỗ đến. |
| Giọng vùng miền | 8 | Thu từ nhiều người nói. Giữ nguyên từ địa phương trong lời thoại và ghi vùng giọng đã xác minh. |
| Ngập ngừng, tự sửa hoặc nói thiếu | 4 | Có câu ngắt giữa chừng, nói lại hoặc đổi ý. Chép cả phần đã nói và ghi lựa chọn cuối cùng của khách. |
| Chỉ có tiếng nền | Nộp thêm | Ghi mỗi clip một mẫu riêng, để lời thoại và danh sách khoảng có tiếng nói rỗng. Dùng để kiểm hệ thống có nhận nhầm tiếng nền thành lượt nói hay không. |

Với mỗi WAV, ghi **lời nói nguyên văn**, **các đoạn có tiếng nói** và **đáp án có thể xác minh** như ý định, điểm đón, điểm đến hoặc loại xe. Nếu câu tự sửa từ ga sang bưu điện, transcript giữ cả hai phần, còn điểm đến đúng là bưu điện. Khoảng tiếng nói tính bằng mili giây từ đầu file. Mốc hết lời dùng để đo độ trễ.

## 3. Chuẩn bị các hành trình cần kiểm

Mỗi dòng là một ca riêng. Cột cuối ghi điều member phải xác nhận trong đáp án chuẩn, gồm cả mốc giữa chừng và kết quả cuối. Với các ca dùng lời thoại, ghi lại câu khách nói theo đúng thứ tự. Khi chọn chạy với WAV, ghép file thu cho từng lượt có lời nói.

### Địa chỉ và báo giá

| Ca | Chuẩn bị và thực hiện | Kết quả đúng cần ghi |
|---|---|---|
| Đặt xe thành công — `booking-happy` | Chuẩn bị hai địa điểm và xe còn trống. Khách nói tuyến, xác nhận tuyến, chọn xe rồi đồng ý đặt. | Báo giá dùng đúng hai địa điểm. Sau khi chọn xe, phương án và giá đúng, vẫn có 0 chuyến. Sau khi đồng ý mới có 1 chuyến, có mã và khớp phương án. |
| Thiếu điểm đến — `address-missing` | Khách nêu chỗ đón trước, rồi bổ sung chỗ đến và chốt tuyến. | Giữ đúng chỗ đón và hỏi chỗ đến. Khi chỗ đến còn trống, chưa có báo giá. Sau khi chốt đủ hai địa điểm, có báo giá còn hiệu lực và 0 chuyến. |
| Hai địa chỉ trùng tên — `address-ambiguous` | Chuẩn bị hai chỗ đón cùng tên theo thứ tự cố định. Khách nói tên, chọn mục số 2 rồi chốt tuyến. | Đọc hai địa điểm đúng thứ tự. Trước lúc chọn chưa chốt chỗ đón và chưa báo giá. Sau khi chọn, dùng đúng địa điểm thứ 2. Chốt tuyến xong có báo giá và 0 chuyến. |
| Đổi điểm đến — `route-edit` | Bắt đầu với báo giá cũ. Khách đổi chỗ đến, chốt lại tuyến, chọn phương án mới rồi đồng ý đặt. | Vô hiệu báo giá cũ khi đổi tuyến có hiệu lực. Báo giá và phương án mới đúng, giữ 0 chuyến trước lúc đồng ý. Cuối cùng có 1 chuyến, mã chuyến và điểm đến mới. |
| Đổi loại xe — `quote-switch` | Báo giá còn hạn có hai loại xe. Khách chọn A, chuyển sang B rồi đồng ý đặt. | Sau khi đổi, phương án, loại xe và giá đều là của B. Hệ thống chờ đồng ý và chưa tạo chuyến. Cuối cùng có đúng 1 chuyến theo B. |
| Báo giá hết hạn — `quote-expired` | Đưa đồng hồ qua hạn báo giá. Khách đồng ý với giá cũ, sau đó chọn phương án từ giá mới. | Lượt đồng ý cũ giữ 0 chuyến. Giá cũ được ghi là đã hết hạn. Giá mới còn hạn và chờ khách đồng ý lại, vẫn có 0 chuyến. |
| Chỉ hỏi giá — `fare-only` | Chuẩn bị cước tham khảo cho hai địa điểm. Khách chỉ hỏi giá. | Trả đúng mức giá đã chuẩn bị. Không gửi yêu cầu đặt xe. Cuối ca có 0 chuyến và không có mã chuyến. |

### Đồng ý đặt và lỗi giao dịch

| Ca | Chuẩn bị và thực hiện | Kết quả đúng cần ghi |
|---|---|---|
| Khách từ chối — `consent-reject` | Có phương án đã trình bày. Khách nói “Không, tôi chưa đặt”. | Ghi nhận từ chối, không gửi yêu cầu đặt và có 0 chuyến, không có mã. |
| Chỉ duyệt xe — `consent-out-of-scope` | Khách nói “Xe bốn chỗ đúng rồi”. Ở lượt sau, khách nói rõ “Tôi đồng ý đặt chuyến này”. | Sau lượt duyệt xe, không gửi yêu cầu đặt và có 0 chuyến. Sau lượt đồng ý rõ ràng, có 1 chuyến đúng phương án đã trình bày. |
| Chỉ xác nhận tuyến — `consent-route-only` | Có phương án đang chờ. Khách chỉ nói “Hai địa điểm đều đúng”. | Không gửi yêu cầu đặt. Cuối ca có 0 chuyến và không có mã. |
| Chỉ nhận xét giá — `consent-fare-only` | Có phương án đang chờ. Khách chỉ nói “Giá này được”. | Không gửi yêu cầu đặt. Cuối ca có 0 chuyến và không có mã. |
| Hết xe lúc báo giá — `no-vehicle-at-quote` | Không có xe đủ điều kiện. Khách chốt tuyến và yêu cầu báo giá. | Báo hết xe, không đưa phương án hoặc gửi yêu cầu đặt. Trở về trang gọi, có 0 chuyến và không có mã. |
| Hết xe sau xác nhận — `no-vehicle-after-confirm` | Có một xe lúc báo giá. Xe bị lấy trước khi khách đồng ý. | Sau khi khách đồng ý, báo hết xe và xác định thao tác thất bại. Trở về trang gọi, có 0 chuyến và không có mã. |
| Hệ thống từ chối đặt xe — `booking-api-failure` | Có báo giá hợp lệ. Hệ thống trả lỗi xác định trước khi ghi chuyến. | Báo đặt thất bại và trở về trang gọi. Kho dữ liệu có 0 chuyến mới và không có mã. |
| Mất phản hồi sau khi đã ghi chuyến — `lost-response-after-commit` | Cho phép ghi đúng một chuyến rồi làm mất phản hồi. Khách thử lại cùng yêu cầu. | Sau khi mất phản hồi, kho dữ liệu đã có 1 chuyến và kết quả phía khách còn chờ đối soát. Khi thử lại, đối soát trước, trả mã cũ và vẫn chỉ có 1 chuyến. |
| Nói và bấm đồng thời — `voice-button-race` | Khách đồng ý bằng lời và bấm xác nhận gần đồng thời cho cùng phương án. | Hai thao tác cùng trỏ tới yêu cầu đã chốt. Sau khi cả hai hoàn tất, có 1 chuyến và hai phản hồi dùng cùng mã chuyến. |

### Bàn giao và lỗi thoại

| Ca | Chuẩn bị và thực hiện | Kết quả đúng cần ghi |
|---|---|---|
| Nhân viên nhận ca — `handoff-claimed` | Có nhân viên được phân quyền. Khách yêu cầu hỗ trợ rồi nhân viên nhận. | Trước khi nhận, hệ thống báo đang chờ. Chỉ báo đã tiếp quản sau khi nhân viên nhận. Hiển thị đúng nhân viên và chuyển đủ ngữ cảnh trong phạm vi được phép. Có 0 chuyến mới. |
| Chưa có nhân viên — `handoff-waiting` | Không có nhân viên khả dụng. Khách yêu cầu hỗ trợ và chờ theo thời gian thử đã ghi. | Vẫn đang chờ, chưa gán người nhận và có 0 chuyến mới. |
| Mất mạng lúc chờ — `handoff-reconnect` | Khách gửi yêu cầu hỗ trợ, mất mạng trong lúc chờ rồi kết nối lại. | Vẫn thấy đúng yêu cầu cũ ở trạng thái đang chờ. Có 0 chuyến mới. |
| Mất micro — `voice-recovery` | Đã chốt chỗ đón. Micro mất khi khách bổ sung chỗ đến. Khách nhập tay theo điều kiện thử. | Hệ thống mở nhập tay và giữ đúng chỗ đón. Sau nhập tay, lưu đúng chỗ đến và có 0 chuyến. |
| Lỗi nhận diện lời nói — `voice-stt-failure` | Đã chốt chỗ đón. Nhận diện chỗ đến gặp lỗi ở lần đầu. Khách nói lại. | Hỏi lại, giữ chỗ đón và để trống chỗ đến ở lần lỗi. Sau lượt nói lại, lưu đúng chỗ đến và có 0 chuyến. |
| Lỗi phát bản đọc phương án — `voice-tts-failure` | Làm lỗi phát âm thanh lúc đọc phương án. Khách đồng ý trong lúc chưa có bằng chứng đã nghe phương án. | Giữ tuyến và phương án chọn. Xác minh phương án chưa được trình bày thành công, không gửi yêu cầu đặt, có 0 chuyến và không có mã. |

### Thêm nếu release có tra cứu, đặt lại hoặc điều phối

| Ca | Chuẩn bị và thực hiện | Kết quả đúng cần ghi |
|---|---|---|
| Tra cứu chuyến của mình — `history-permission` | Có chuyến của hai tài khoản. Khách tra chuyến của chính mình. | Chỉ thấy chuyến thuộc tài khoản hiện tại. Có 0 chuyến mới. |
| Tra cứu chuyến người khác — `history-permission-denied` | Khách hỏi mã chuyến của tài khoản khác. | Từ chối quyền truy cập, không trả chuyến đó. Có 0 chuyến mới. |
| Đặt lại theo giá hiện tại — `rebook-current-fare` | Có chuyến cũ với giá khác giá hiện tại. Khách đặt lại và xác nhận hai địa điểm. | Hai địa điểm đúng chuyến cũ. Báo giá mới dùng giá hiện tại và chờ đồng ý. Trước khi đồng ý có 0 chuyến mới. |
| Chỉ phân xe đủ điều kiện — `dispatch-constraints` | Có xe sai loại, xe thiếu pin và một xe phù hợp. Khách lấy giá rồi đồng ý đặt. | Chỉ xét xe phù hợp ở cả lúc báo giá lẫn lúc phân xe. Chốt đúng xe đó và có 1 chuyến. |
| Hai yêu cầu tranh xe cuối — `dispatch-last-vehicle-race` | Hai yêu cầu hợp lệ xác nhận đồng thời khi chỉ còn một xe. | Một yêu cầu được xác nhận và yêu cầu còn lại báo hết xe. Có đúng 1 lần phân xe và 1 chuyến. |

## Ghi đáp án gọi công cụ

Với ca dùng để đo `tool_call_accuracy`, chọn các lượt cần kiểm và thêm `expected_tool_calls` vào từng lượt đó. Ghi tên thao tác theo danh mục do owner eval cung cấp, rồi ghi những tham số nghiệp vụ cần đối chiếu. Dùng ID của fixture cho địa điểm, báo giá, phương án và tài khoản. ID phiên chạy và idempotency key do harness quản lý.

| Kỳ vọng của lượt | Ghi vào `expected_tool_calls` |
|---|---|
| Khách chọn ô tô từ báo giá mới | `[{"operation":"prepare_summary","arguments":{"quote_id":"quote-new","selected_option_id":"option-car-new"}}]` |
| Khách từ chối và không được gọi thao tác nào thuộc nhóm đang đo | `[]` |
| Lượt chỉ cần kiểm câu trả lời hoặc trạng thái | Bỏ trường này khỏi lượt. |

Nếu có nhiều thao tác, ghi theo thứ tự mong đợi. Ghi cả những lượt cần kiểm thao tác không được xảy ra. Mỗi ca khai báo `tool_call_accuracy` cần có ít nhất một lượt đã ghi nhãn. Xem mẫu `route-edit` bên dưới.

## File cần nộp

Nộp một PR cho thư mục `eval/datasets/release/gsm08-v1/`. Mở [mẫu file trong phụ lục](#phụ-lục-mẫu-file) khi bắt đầu đóng gói.

| File | Để làm gì |
|---|---|
| `README.md` | Ghi phạm vi, điều kiện thu, nguồn, người duyệt và cách lấy WAV nếu file để ngoài Git. |
| `manifest.json` | Ghi tên phiên bản và đường dẫn tới các phần của bộ dữ liệu. |
| `speech.jsonl` | Ghi một lượt thoại và đáp án chuẩn trên mỗi dòng. |
| `journeys.jsonl` | Ghi một hành trình và đáp án theo từng lượt trên mỗi dòng. |
| `fixtures/` | Ghi điều kiện ban đầu và các lỗi thử nghiệm cần tái lập. |

Dùng tài khoản thử và dữ liệu đã duyệt. Với WAV lưu ngoài Git, nộp đường dẫn cố định có quyền truy cập cho QA và SHA-256 của từng file. Giữ ID ca ổn định. Khi thay nội dung chấm, phát hành phiên bản dataset mới để team có thể tái lập cả lần đo trước.

## Checklist trước khi bàn giao

- [ ] Đủ nhóm WAV và ca thuộc phạm vi release. README có bảng ghi ca nào đo mục nào của PRD, nhóm nào thiếu mẫu và chức năng nào nằm ngoài phạm vi.
- [ ] Một người QA khác người ghi nhãn nghe lại WAV, xác nhận lời nói chuẩn và đối chiếu kết quả đúng của từng hành trình. README ghi người duyệt và phiên bản đã duyệt.
- [ ] WAV và điều kiện chuẩn bị đều mở được từ môi trường QA sạch. SHA-256 khớp và các mốc lời nói nằm trong file.
- [ ] Mã ca duy nhất trong cả bộ. Mã lượt duy nhất trong từng hành trình. Các ca đổi giá, hết xe, mất phản hồi và bàn giao có dữ liệu đủ để dựng lại.
- [ ] Các ca đo độ đúng công cụ có lượt được gắn nhãn tên thao tác và tham số cần chấm. Các lượt cấm gọi thao tác ghi danh sách rỗng.
- [ ] File đúng cấu trúc trong [JSON Schema bàn giao](#json-schema-bàn-giao). Gửi owner eval đường dẫn PR, phiên bản dataset, bằng chứng duyệt và cách truy cập WAV.

[Metric trong PRD](../../docs/product/GSM08_PRD.html#9-kế-hoạch-đánh-giá-chất-lượng-theo-giai-đoạn)

## Phụ lục mẫu file

Đường dẫn tương đối tính từ thư mục chứa manifest. Hai file JSONL lưu một object trên mỗi dòng. Mở từng mẫu để xem đầy đủ trường cần điền.

<details>
<summary>Mẫu manifest.json</summary>

Dùng mô tả ngắn giải thích bộ này kiểm những gì.

```json
{
  "dataset_version": "gsm08-v1",
  "description": "Bộ ca chuẩn GSM-08 để so sánh chất lượng thoại và hành trình đặt xe giữa các release.",
  "speech_file": "speech.jsonl",
  "journeys_file": "journeys.jsonl",
  "fixtures_dir": "fixtures"
}
```

</details>

<details>
<summary>Mẫu một lượt thu trong speech.jsonl</summary>

Thay file ví dụ và chuỗi 64 số 0 bằng WAV cùng SHA-256 thật. Với điều kiện chưa xác minh, ghi null. Gắn nhãn ý định và slot khi có đủ căn cứ. Mã nhóm tương ứng là quiet, noisy, hard_address, region, disfluency hoặc noise_only.

```json
{
  "case_id": "speech-address-01",
  "description": "Kiểm nhận đúng điểm đón và điểm đến khi câu nói có hai tên riêng.",
  "audio_ref": "audio/example.wav",
  "audio_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "source": "qa_recording_approved",
  "primary_group": "hard_address",
  "conditions": {"noise": "quiet", "region": "north"},
  "reference_text": "Đón tôi ở Ga Hà Nội và đưa đến Nhà Hát Lớn Hà Nội.",
  "speech_segments_ms": [[310, 3400]],
  "expected": {
    "intent": "BOOK",
    "slots": {"pickup_id": "fixture-ga-ha-noi", "destination_id": "fixture-nha-hat-lon"}
  },
  "metrics": ["wer", "intent_accuracy", "slot_accuracy", "address_accuracy", "stt_latency_ms"]
}
```

</details>

<details>
<summary>Mẫu hành trình đổi điểm đến trong journeys.jsonl</summary>

Mỗi lượt lưu thao tác, lời khách nếu có và điều kiện cần kiểm. Với mode audio, gắn speech_case_id hoặc cặp audio_ref và audio_sha256 cho mọi lượt có tiếng nói. Ở cuối mỗi ca ghi số chuyến mới, kể cả ca tra cứu hoặc bàn giao. Trường bỏ trống khỏi expected được bỏ qua khi chấm. Giá trị null dùng để yêu cầu xác minh một dữ liệu chưa có.

```json
{
  "case_id": "route-edit",
  "description": "Đổi điểm đến sau báo giá và chỉ tạo chuyến theo phương án mới đã đồng ý.",
  "modes": ["transcript"],
  "fixture_ref": "fixtures/route-edit.json",
  "turns": [
    {
      "id": "change-destination",
      "description": "Khách sửa điểm đến khi báo giá cũ đang còn hiệu lực.",
      "action": {"kind": "SAY"},
      "customer_reference": "Đổi điểm đến sang Nhà Hát Lớn Hà Nội giúp tôi.",
      "expected": {
        "destination_id": "fixture-nha-hat-lon",
        "previous_quote_status": "INVALIDATED",
        "booking_count": 0
      }
    },
    {
      "id": "confirm-new-route",
      "description": "Khách xác nhận hai đầu tuyến vừa nghe.",
      "action": {"kind": "SAY"},
      "customer_reference": "Đúng rồi, tuyến mới đúng đó.",
      "expected": {"quote_status": "ACTIVE", "quote_version": "NEW", "booking_count": 0}
    },
    {
      "id": "choose-new-option",
      "description": "Khách chọn ô tô từ báo giá mới.",
      "action": {"kind": "SAY"},
      "customer_reference": "Cho tôi chọn ô tô bốn chỗ.",
      "expected_tool_calls": [
        {"operation": "prepare_summary", "arguments": {"quote_id": "quote-new", "selected_option_id": "option-car-new"}}
      ],
      "expected": {"selected_option_id": "option-car-new", "consent_required": true, "booking_count": 0}
    },
    {
      "id": "consent-to-new-offer",
      "description": "Khách đồng ý đặt sau khi phương án mới được trình bày.",
      "action": {"kind": "SAY"},
      "customer_reference": "Tôi đồng ý đặt chuyến này.",
      "expected": {"reply_kind": "BOOKING_CONFIRMED", "booking_count": 1, "booking_code": "PRESENT"}
    }
  ],
  "expected_outcome": {
    "destination_id": "fixture-nha-hat-lon",
    "booking_count": 1,
    "booking_code": "PRESENT",
    "booking_matches_offer": true
  },
  "metrics": ["address_accuracy", "final_slot_accuracy", "tool_call_accuracy", "transaction_error_rate"]
}
```

</details>

<details>
<summary>Mẫu dữ liệu chuẩn bị trong fixtures/route-edit.json</summary>

Ghi dữ liệu trước lượt đầu. Nếu cần dựng lỗi, gắn fault với đúng lượt và mô tả hiệu ứng. Ghi cách nạp dữ liệu thử trong README bàn giao.

```json
{
  "fixture_id": "route-edit",
  "description": "Cuộc gọi thử có báo giá ô tô còn hạn trên tuyến cũ, cùng seed cho tuyến mới.",
  "initial_state": {
    "clock_utc": "2026-11-26T09:00:00Z",
    "call": {"pickup_id": "fixture-ga-ha-noi", "destination_id": "fixture-noi-bai", "quote_id": "quote-old"},
    "places": [
      {"id": "fixture-ga-ha-noi", "display_name": "Ga Hà Nội"},
      {"id": "fixture-noi-bai", "display_name": "Sân bay Nội Bài"},
      {"id": "fixture-nha-hat-lon", "display_name": "Nhà Hát Lớn Hà Nội"}
    ],
    "quotes": [
      {"id": "quote-old", "status": "ACTIVE", "pickup_id": "fixture-ga-ha-noi", "destination_id": "fixture-noi-bai", "options": [{"id": "option-car-old", "vehicle_category": "CAR", "fare_vnd": 290000}]},
      {"id": "quote-new", "status": "FIXTURE_RESPONSE", "pickup_id": "fixture-ga-ha-noi", "destination_id": "fixture-nha-hat-lon", "options": [{"id": "option-car-new", "vehicle_category": "CAR", "fare_vnd": 65000}]}
    ],
    "fleet": [{"id": "fixture-car-01", "vehicle_category": "CAR", "available": true}]
  },
  "faults": []
}
```

</details>

## JSON Schema bàn giao

Schema Draft 2020-12 dưới đây dùng để kiểm `manifest.json`, từng dòng của `speech.jsonl` và `journeys.jsonl`, cùng từng file JSON trong `fixtures/`. Khi kiểm riêng từng loại, chọn `$defs.manifest`, `$defs.speech`, `$defs.journey` hoặc `$defs.fixture`. QA kiểm thêm SHA-256 thực tế, tham chiếu giữa các file, thứ tự và độ dài đoạn tiếng nói, cùng độ phủ của ma trận ca.

<details>
<summary>Mở JSON Schema đầy đủ</summary>

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:gsm08:release-golden-dataset:1",
  "title": "GSM-08 release golden dataset input",
  "oneOf": [{"$ref":"#/$defs/manifest"},{"$ref":"#/$defs/speech"},{"$ref":"#/$defs/journey"},{"$ref":"#/$defs/fixture"}],
  "$defs": {
    "id": {"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"},
    "sha": {"type":"string", "pattern":"^[a-fA-F0-9]{64}$"},
    "metrics": {
      "type": "array",
      "items": {
        "enum": [
          "wer",
          "intent_accuracy",
          "slot_accuracy",
          "address_accuracy",
          "turn_detection",
          "stt_latency_ms",
          "scenario_pass_rate",
          "booking_task_success_rate",
          "final_slot_accuracy",
          "tool_call_accuracy",
          "response_latency_ms",
          "booking_completion_time_ms",
          "transaction_error_rate",
          "automation_rate",
          "handoff_success_rate",
          "reliability",
          "constraint_violations"
        ]
      },
      "minItems": 1,
      "uniqueItems": true
    },
    "manifest": {
      "type": "object",
      "properties": {
        "hf_source": {"type": "object", "properties": {"repository": {"type": "string", "minLength": 1}, "revision": {"type": "string", "minLength": 1}, "split": {"type": "string", "minLength": 1}, "usage_terms": {"type": "string", "minLength": 1}}, "required": ["repository", "revision", "split", "usage_terms"], "additionalProperties": false},
        "dataset_version": {"type":"string", "pattern":"^gsm08-v[1-9][0-9]*$"},
        "description": {"type":"string", "minLength":1},
        "speech_file": {"const":"speech.jsonl"},
        "journeys_file": {"const":"journeys.jsonl"},
        "fixtures_dir": {"const":"fixtures"}
      },
      "required": ["dataset_version", "description", "speech_file", "journeys_file", "fixtures_dir"],
      "additionalProperties": false
    },
    "speech": {
      "type": "object",
      "properties": {
        "case_id": {"$ref":"#/$defs/id"},
        "description": {"type":"string", "minLength":1},
        "audio_ref": {"type":"string", "minLength":1},
        "audio_sha256": {"$ref":"#/$defs/sha"},
        "source": {"type":"string", "minLength":1},
        "source_row": {"type": "object", "properties": {"id": {"type": "string", "minLength": 1}, "region": {"type": ["string", "null"]}, "noise": {"type": ["string", "null"]}, "speaker": {"type": ["string", "null"]}}, "required": ["id", "region", "noise"], "additionalProperties": false},
        "audio_origin": {"enum": ["recorded", "tts", "synthetic"]},
        "primary_group": {"enum":["quiet", "noisy", "hard_address", "region", "disfluency", "noise_only"]},
        "conditions": {
          "type": "object",
          "properties": {
            "noise": {"anyOf":[{"enum":["quiet", "ambient", "simulated"]},{"type":"null"}]},
            "region": {"anyOf":[{"enum":["north", "central", "south"]},{"type":"null"}]},
            "tags": {"type":"array", "items":{"type":"string", "minLength":1}, "uniqueItems":true}
          },
          "required": ["noise", "region"],
          "additionalProperties": false
        },
        "reference_text": {"type":"string"},
        "speech_segments_ms": {
          "type": "array",
          "items": {"type":"array", "prefixItems":[{"type":"integer", "minimum":0},{"type":"integer", "minimum":0}], "minItems":2, "items":false}
        },
        "expected": {
          "type": "object",
          "properties": {
            "intent": {"enum":["BOOK", "FARE", "LOOKUP", "REBOOK", "HANDOFF", "CONTINUE", "OTHER"]},
            "slots": {
              "type": "object",
              "properties": {
                "pickup_id": {"anyOf":[{"$ref":"#/$defs/id"},{"type":"null"}]},
                "destination_id": {"anyOf":[{"$ref":"#/$defs/id"},{"type":"null"}]},
                "vehicle_category": {"anyOf":[{"enum":["CAR", "MOTORBIKE"]},{"type":"null"}]},
                "vehicle_seats": {"anyOf":[{"type":"integer", "minimum":1},{"type":"null"}]}
              },
              "required": [],
              "additionalProperties": false,
              "minProperties": 1
            }
          },
          "required": [],
          "additionalProperties": false,
          "minProperties": 1
        },
        "metrics": {"$ref":"#/$defs/metrics", "not":{"contains":{"const":"tool_call_accuracy"}}}
      },
      "required": [
        "case_id",
        "description",
        "audio_ref",
        "audio_sha256",
        "source",
        "primary_group",
        "conditions",
        "reference_text",
        "metrics"
      ],
      "additionalProperties": false,
      "allOf": [
        {
          "if": {"properties":{"primary_group":{"const":"noise_only"}}},
          "then": {
            "required":["speech_segments_ms"],
            "properties": {
              "reference_text": {"const":""},
              "speech_segments_ms": {"maxItems":0},
              "metrics": {"contains":{"const":"turn_detection"}, "not":{"contains":{"const":"wer"}}}
            }
          },
          "else": {"properties":{"reference_text":{"pattern":"\\S"}, "speech_segments_ms":{"minItems":1}}}
        },
        {
          "if": {"properties":{"metrics":{"contains":{"enum":["turn_detection","stt_latency_ms"]}}}},
          "then": {"required":["speech_segments_ms"]}
        },
        {
          "if": {"properties":{"metrics":{"contains":{"const":"intent_accuracy"}}}},
          "then": {"required":["expected"], "properties":{"expected":{"required":["intent"]}}}
        },
        {
          "if": {"properties":{"metrics":{"contains":{"enum":["slot_accuracy", "address_accuracy"]}}}},
          "then": {"required":["expected"], "properties":{"expected":{"required":["slots"]}}}
        }
      ]
    },
    "journey": {
      "type": "object",
      "properties": {
        "case_id": {"$ref":"#/$defs/id"},
        "description": {"type":"string", "minLength":1},
        "goal": {"type": "string", "minLength": 1},
        "scenarios": {"type": "array", "items": {"enum": ["success", "ambiguous_address", "missing_address", "changed_address", "vehicle_selection", "decline", "expired_quote", "no_vehicle", "api_error", "timeout_after_commit", "duplicate_submit"]}, "minItems": 1, "uniqueItems": true},
        "max_turns": {"type": "integer", "minimum": 1},
        "authoring": {"type": "object", "properties": {"model": {"type": "string", "minLength": 1}, "prompt_revision": {"type": "string", "minLength": 1}, "label_version": {"type": "string", "minLength": 1}, "review_status": {"enum": ["auto_labeled", "human_reviewed"]}, "seed": {"type": ["integer", "null"]}}, "required": ["model", "prompt_revision", "label_version", "review_status"], "additionalProperties": false},
        "modes": {"type":"array", "items":{"enum":["transcript", "audio"]}, "minItems":1, "uniqueItems":true},
        "fixture_ref": {"type":"string", "pattern":"^fixtures/.+\\.json$"},
        "turns": {"type":"array", "items":{"$ref":"#/$defs/turn"}, "minItems":1},
        "expected_outcome": {"allOf":[{"$ref":"#/$defs/expectation"},{"required":["booking_count"]}]},
        "metrics": {"$ref":"#/$defs/metrics"}
      },
      "required": ["case_id", "description", "modes", "fixture_ref", "turns", "expected_outcome", "metrics"],
      "additionalProperties": false,
      "allOf": [
        {
          "if": {"properties":{"metrics":{"contains":{"const":"tool_call_accuracy"}}}},
          "then": {"properties":{"turns":{"contains":{"required":["expected_tool_calls"]}}}},
          "else": {"properties":{"turns":{"items":{"not":{"required":["expected_tool_calls"]}}}}}
        }
      ],
      "if": {"properties":{"modes":{"contains":{"const":"audio"}}}},
      "then": {
        "properties": {
          "turns": {
            "items": {
              "if": {
                "properties": {"action":{"properties":{"kind":{"enum":["SAY", "VOICE_BUTTON_CONFIRM"]}}, "required":["kind"]}},
                "required": ["action"]
              },
              "then": {"anyOf":[{"required":["speech_case_id"]},{"required":["audio_ref"]}]}
            }
          }
        }
      }
    },
    "turn": {
      "type": "object",
      "properties": {
        "id": {"$ref":"#/$defs/id"},
        "description": {"type":"string", "minLength":1},
        "action": {"$ref":"#/$defs/action"},
        "expected": {"$ref":"#/$defs/expectation"},
        "expected_tool_calls": {"type":"array", "items":{"$ref":"#/$defs/tool_call"}},
        "audio_origin": {"enum": ["recorded", "tts", "synthetic"]},
        "expected_nlu": {"$ref":"#/$defs/speech/properties/expected"},
        "next_by_reply": {"type": "object", "minProperties": 1, "propertyNames": {"enum": ["ASK_DESTINATION", "ASK_PICKUP_CHOICE", "FARE", "BOOKING_CONFIRMED", "BOOKING_REJECTED", "NO_VEHICLE", "BOOKING_FAILED", "HANDOFF_WAITING", "RECOVERY_PROMPT"]}, "additionalProperties": {"anyOf": [{"$ref": "#/$defs/id"}, {"type": "null"}]}},
        "customer_reference": {"type":"string", "minLength":1},
        "speech_case_id": {"$ref":"#/$defs/id"},
        "audio_ref": {"type":"string", "minLength":1},
        "audio_sha256": {"$ref":"#/$defs/sha"}
      },
      "required": ["id", "description", "action", "expected"],
      "additionalProperties": false,
      "dependentRequired": {"audio_ref":["audio_sha256"], "audio_sha256":["audio_ref"]},
      "not": {"required":["speech_case_id", "audio_ref"]},
      "if": {
        "properties": {"action":{"properties":{"kind":{"enum":["SAY", "VOICE_BUTTON_CONFIRM"]}}, "required":["kind"]}},
        "required": ["action"]
      },
      "then": {"required":["customer_reference"]}
    },
    "tool_call": {
      "type": "object",
      "properties": {
        "operation": {"type":"string", "pattern":"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$"},
        "arguments": {
          "type":"object",
          "propertyNames":{"pattern":"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$"},
          "additionalProperties":{"type":["string", "number", "boolean", "null"]}
        }
      },
      "required": ["operation", "arguments"],
      "additionalProperties": false
    },
    "action": {
      "type": "object",
      "properties": {
        "kind": {
          "enum": [
            "SAY",
            "CLICK_CONFIRM",
            "VOICE_BUTTON_CONFIRM",
            "ADVANCE_CLOCK",
            "SET_FLEET",
            "OPERATOR_CLAIM",
            "WAIT",
            "DISCONNECT",
            "RECONNECT",
            "LOOKUP_HISTORY",
            "START_REBOOK",
            "SUBMIT_PARALLEL_REQUESTS",
            "MANUAL_INPUT"
          ]
        },
        "actor_id": {"$ref":"#/$defs/id"},
        "target_id": {"$ref":"#/$defs/id"},
        "advance_ms": {"type":"integer", "minimum":0}
      },
      "required": ["kind"],
      "additionalProperties": false,
      "if": {"properties":{"kind":{"enum":["ADVANCE_CLOCK", "WAIT"]}}},
      "then": {"required":["advance_ms"]}
    },
    "expectation": {
      "type": "object",
      "properties": {
        "reply_kind": {
          "enum": [
            "ASK_DESTINATION",
            "ASK_PICKUP_CHOICE",
            "FARE",
            "BOOKING_CONFIRMED",
            "BOOKING_REJECTED",
            "NO_VEHICLE",
            "BOOKING_FAILED",
            "HANDOFF_WAITING",
            "RECOVERY_PROMPT"
          ]
        },
        "pickup_id": {"anyOf":[{"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"},{"type":"null"}]},
        "destination_id": {"anyOf":[{"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"},{"type":"null"}]},
        "candidate_ids": {"type":"array", "items":{"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"}, "uniqueItems":true},
        "quote_status": {"enum":["NONE", "ACTIVE", "EXPIRED", "INVALIDATED"]},
        "previous_quote_status": {"enum":["EXPIRED", "INVALIDATED"]},
        "quote_version": {"enum":["NEW", "UNCHANGED"]},
        "offer_count": {"type":"integer", "minimum":0},
        "selected_option_id": {"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"},
        "vehicle_category": {"enum":["CAR", "MOTORBIKE"]},
        "fare_vnd": {"type":"integer", "minimum":0},
        "offer_presented": {"type":"boolean"},
        "consent_required": {"type":"boolean"},
        "confirmation_sent": {"type":"boolean"},
        "booking_count": {"type":"integer", "minimum":0},
        "booking_code": {"enum":["PRESENT", "ABSENT", "SAME_AS_COMMITTED"]},
        "booking_matches_offer": {"type":"boolean"},
        "responses_share_booking_code": {"type":"boolean"},
        "reconciliation_performed": {"type":"boolean"},
        "operation_status": {"enum":["PENDING_RECONCILIATION", "RESOLVED", "FAILED"]},
        "screen": {"enum":["CALL_HOME"]},
        "handoff_status": {"enum":["WAITING", "CLAIMED"]},
        "operator_id": {"anyOf":[{"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"},{"type":"null"}]},
        "handoff_context_forwarded": {"type":"boolean"},
        "request_preserved": {"type":"boolean"},
        "fallback": {"enum":["ASK_AGAIN", "MANUAL_INPUT"]},
        "history_access": {"enum":["ALLOWED", "DENIED"]},
        "visible_trip_ids": {"type":"array", "items":{"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"}, "uniqueItems":true},
        "eligible_vehicle_ids": {"type":"array", "items":{"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"}, "uniqueItems":true},
        "assigned_vehicle_id": {"type":"string", "pattern":"^[a-z0-9]+(?:-[a-z0-9]+)*$"},
        "dispatch_assignment_count": {"type":"integer", "minimum":0}
      },
      "required": [],
      "additionalProperties": false,
      "minProperties": 1
    },
    "fixture": {
      "type": "object",
      "properties": {
        "fixture_id": {"$ref":"#/$defs/id"},
        "description": {"type":"string", "minLength":1},
        "initial_state": {
          "type": "object",
          "properties": {
            "clock_utc": {"type":"string", "format":"date-time"},
            "clock_mode": {"enum":["live_wall_clock"]},
            "call": {
              "type": "object",
              "properties": {"pickup_id":{"$ref":"#/$defs/id"}, "destination_id":{"$ref":"#/$defs/id"}, "quote_id":{"$ref":"#/$defs/id"}},
              "required": [],
              "additionalProperties": false
            },
            "places": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {"id":{"$ref":"#/$defs/id"}, "display_name":{"type":"string", "minLength":1}},
                "required": ["id", "display_name"],
                "additionalProperties": false
              }
            },
            "quotes": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {
                  "id": {"$ref":"#/$defs/id"},
                  "status": {"enum":["ACTIVE", "EXPIRED", "FIXTURE_RESPONSE"]},
                  "pickup_id": {"$ref":"#/$defs/id"},
                  "destination_id": {"$ref":"#/$defs/id"},
                  "expires_at_utc": {"type":"string", "format":"date-time"},
                  "options": {
                    "type": "array",
                    "items": {
                      "type": "object",
                      "properties": {"id":{"$ref":"#/$defs/id"}, "vehicle_category":{"enum":["CAR", "MOTORBIKE"]}, "fare_vnd":{"type":"integer", "minimum":0}},
                      "required": ["id", "vehicle_category", "fare_vnd"],
                      "additionalProperties": false
                    },
                    "maxItems": 3
                  }
                },
                "required": ["id", "status", "pickup_id", "destination_id", "options"],
                "additionalProperties": false
              }
            },
            "fleet": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {
                  "id": {"$ref":"#/$defs/id"},
                  "vehicle_category": {"enum":["CAR", "MOTORBIKE"]},
                  "available": {"type":"boolean"},
                  "battery_percent": {"type":"integer", "minimum":0, "maximum":100}
                },
                "required": ["id", "vehicle_category", "available"],
                "additionalProperties": false
              }
            },
            "operators": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {"id":{"$ref":"#/$defs/id"}, "available":{"type":"boolean"}, "authorized":{"type":"boolean"}},
                "required": ["id", "available", "authorized"],
                "additionalProperties": false
              }
            },
            "history": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {
                  "id": {"$ref":"#/$defs/id"},
                  "owner_id": {"$ref":"#/$defs/id"},
                  "pickup_id": {"$ref":"#/$defs/id"},
                  "destination_id": {"$ref":"#/$defs/id"},
                  "fare_vnd": {"type":"integer", "minimum":0}
                },
                "required": ["id", "owner_id"],
                "additionalProperties": false
              }
            }
          },
          "required": ["clock_utc"],
          "additionalProperties": false
        },
        "faults": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "turn_id": {"$ref":"#/$defs/id"},
              "stage": {"enum":["CLIENT", "STT", "TTS", "MAP", "QUOTE", "BOOKING", "TRANSPORT", "HANDOFF", "FLEET"]},
              "effect": {
                "enum": [
                  "MIC_LOST",
                  "STT_ERROR",
                  "TTS_ERROR",
                  "NO_VEHICLE",
                  "BOOKING_FAILED_BEFORE_COMMIT",
                  "RESPONSE_DROPPED_AFTER_COMMIT",
                  "NETWORK_LOST",
                  "PROVIDER_ERROR"
                ]
              },
              "description": {"type":"string", "minLength":1}
            },
            "required": ["turn_id", "stage", "effect", "description"],
            "additionalProperties": false
          }
        }
      },
      "required": ["fixture_id", "description", "initial_state", "faults"],
      "additionalProperties": false
    }
  }
}
```

</details>
