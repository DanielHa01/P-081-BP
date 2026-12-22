# ChunkFormer STT cho Native LiveKit

Production chọn `GSM_LIVEKIT_STT_MODEL=CHUNKFORMER`. Khi dựng worker tương ứng, mount model chỉ đọc và trỏ `GSM_LIVEKIT_CHUNKFORMER_MODEL_DIR` tới snapshot `9863592e00d6c02634c4ce2db8a4f3414f1ba7d6`. Worker kiểm hash của `config.yaml`, `global_cmvn`, `pytorch_model.pt` và `vocab.txt` trước khi làm nóng model trên CPU. Bản release ChunkFormer cần đường dẫn model hợp lệ. VietNote là một profile riêng.

### Cài dependency CPU cho worker thử nghiệm

```sh
python -m pip install --index-url https://download.pytorch.org/whl/cpu --no-deps torch==2.7.1 torchaudio==2.7.1
python -m pip install -r src/services/livekit_worker/requirements-chunkformer.txt filelock sympy==1.14.0 networkx jinja2 fsspec
python -m pip install --no-deps chunkformer==1.2.2
```

Worker nhận PCM mono 16 kHz. Silero phát hiện và chốt lượt, còn ChunkFormer giải mã toàn bộ đoạn đã gom rồi trả một transcript final. Decoder không phát partial. AgentSession phát hiện ngắt lời trước bước giải mã. Khi giới hạn lượt có hiệu lực, đoạn quá dài bị bỏ để tránh dùng câu thoại cắt dở cho nghiệp vụ.

Giữ giới hạn lượt và ngân sách theo profile được duyệt. Thời lượng 0 chỉ hợp lệ ở profile hỗ trợ giá trị đó. ChunkFormer không gọi Google STT và không cần ADC. ADC vẫn có thể cần cho TTS Google trong QA.

[Snapshot model](https://huggingface.co/khanhld/chunkformer-rnnt-large-vie/tree/9863592e00d6c02634c4ce2db8a4f3414f1ba7d6) · [Hướng dẫn QA Native](LIVEKIT_SESSION_LOCAL.md) · [Runbook phát hành](../../infra/livekit-acceptance/PRODUCTION-RUNTIME.vi.md)
