# GigaSpeech2 vi · Streaming STT feasibility

Corpus: local Vietnamese test archive and TSV. The manifest records the ordered 100-row sample (Python 3.11, random seed 42, without replacement from the ID-sorted TSV) and the source/audio hashes. The first five rows serve as a paired smoke test and are reused in the count of 100. No other utterances are sent to Google.

Both engines receive the same time-paced PCM16 mono 16 kHz frames (100 ms, final remainder allowed) and the same 660 ms zero tail. Tail length follows the official evaluate.py's streaming flush and is included in the Google budget. No endpoint detection in VietNote, no custom language hints, and no external post-processing. Windows, Intel Core i5-13500H (12 cores, 16 logical processors), 2 inference threads, modified beam search with 4 active paths. Google Speech-to-Text V2 Chirp 3, vi-VN, US multi-region, interim enabled, ordered final segments joined into the transcript. Fresh per-utterance streams, sequential single stream, alternating engine order. VietNote pretrained streaming INT8 revision 8227a1ce93f0412360b6994cdcc8c323a4f5ff19. Official normalizer version 1.3 and evaluator reference at upstream commit aacfa6c5370a56f6a4b34fca06badf4be3e956c0.

Finalization latency: caller-side time from handing off the frame containing the source audio endpoint to the last usable final result, including any artificial tail elapsed by then. Earlier fully final results count as zero and are reported separately. Only successful outputs have a latency. This includes EOF/tail policy, service/network delay and local decode, and uses clip end as the marker rather than independently labeled speech end. SyER = corpus Levenshtein over normalized space-separated syllables. CER = corpus Levenshtein over normalized Unicode characters (spaces retained, like VietNote). Failed or empty outputs count as full deletions for quality. Bootstrap resamples paired utterances (10,000 draws, 42).

Exploratory decision rule recorded before paired outcomes. To justify GO for further investigation, require the upper paired bootstrap 95% bound of the VietNote-minus-Chirp SyER gap to be at most 3 percentage points, VietNote failure/empty rate at most 2 points higher, and VietNote p95 no more than 200 ms slower. NO-GO if the lower confidence bound exceeds 3 points, or the observed failure gap exceeds 5 points. Otherwise INCONCLUSIVE. A benchmark with fewer than 100 pairs is INCONCLUSIVE. These are screening margins chosen for this task, not production acceptance thresholds.

Run from this directory:
```powershell
py -3.11 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe benchmark.py prepare --dataset 'eval/datasets/gigaspeech2'
.venv/Scripts/python.exe benchmark.py budget
.venv/Scripts/python.exe benchmark.py smoke
.venv/Scripts/python.exe benchmark.py full
.venv/Scripts/python.exe benchmark.py summarize
```

Use Google Application Default Credentials with access to a V2 project; STT_BENCH_PROJECT may override the ADC project. Budget and report assume no retries. At published USD 0.016/min, 1,021 billed seconds cost USD 0.272267; smoke uses 55 of those seconds, or USD 0.014667. Results append to evidence.jsonl and completed sample/engine pairs are skipped on resume. To rerun independently, use a separate copy of this benchmark directory before running smoke. Model and upstream Python files are pinned and checked in upstream-sha256.txt. Source archive remains in place.

