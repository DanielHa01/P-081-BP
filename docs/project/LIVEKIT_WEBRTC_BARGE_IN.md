# LiveKit WebRTC barge-in experiment

Set `GSM_LIVEKIT_WEBRTC_BARGE_IN=1` on the isolated native VietNote worker. Unset it or use `0` to restore the existing LiveKit interruption settings. The staging browser uses the regular customer call page and the existing simulated-booking service.

WaveWord's executable uses WebRTC VAD mode 1 on 30 ms, mono, 16 kHz audio. The experiment uses the same PCM16 detector settings. Its own barge-in rule gives playback a 300 ms startup window, then requires three consecutive voiced frames and calls `AgentSession.interrupt()` once per speech handle. The worker observes the existing RoomIO audio as it passes to STT, including during the startup window. Silero still detects turn boundaries. LiveKit's completed-turn handling remains available if the fast detector misses. The experimental path cuts playback without the native false-interruption resume.

On the native dialogue, the initial greeting is protected from fast interruption. The existing STT and completed-turn handling still process speech during that greeting. Use the next agent reply to test WaveWord.

The reference's three-second audio buffer, silence counter and CNN-LSTM classifier belong to its wake-word path. The worker only buffers enough of the existing stream to form complete WebRTC VAD frames.

[WaveWord reference at the inspected revision](https://github.com/iamdinhthuan/WaveWord_Detection/blob/4daa97c9d06b0269b43913f6a5f486b940f64eb3/predict.py)
