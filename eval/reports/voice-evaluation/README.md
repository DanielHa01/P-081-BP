# GSM-08 voice evaluation

Báo cáo thành phần và thử nghiệm tích hợp. Kết quả offline của ChunkFormer và các smoke TTS phản ánh đúng tập audio, model và đường đo đã ghi. Các phép đo này chưa đại diện chất lượng cuộc gọi production.

Open GSM08-VOICE-EVALUATION.vi.html alongside figures/. The Markdown report and METRICS-SOURCES.csv contain the same evaluation scope.

To regenerate, set GSM08_BENCHMARK_ROOT to the private stt-feasibility evidence tree, GSM08_REFERENCE_REPO to a checkout containing the referenced QA artifacts, and GSM08_REPORT_OUTPUT to the destination. Run python -B build_report.py with Matplotlib 3.10.8, NumPy, and the pinned Figure4Paper helper under final-acceptance in the evidence tree. Add the existing benchmark plotting dependencies to PYTHONPATH if they are installed separately.

CSV source prefixes benchmark/ and repo/ resolve against the first two roots. Private evidence and audio are excluded from this repository.
