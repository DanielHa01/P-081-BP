# QA load stage 5 (evaluation only) - 2026-12-07
Image gsm08-local:api-8a5658a (sha256:6b331e84...c083), recovered gsm08-qa-load compose + actual-usage DeepSeek receipt overlay (SHA256SUMS 04a0e8b2...), same 4 Can Tho WAVs, one scripted booking/session, 5 concurrent runner containers (starts within 0.2 s: 05:15:19.237-.439Z).
- qa1 replay (dir stage1-replay, dir label qa5-20261207): launch-script bug started ONLY runner 1; 05:10:47.291Z-05:14:45.143Z; exit 0, booking confirmed SIMULATED; 14 STT s, 891 TTS chars, 7 DeepSeek receipts (hit 22144 / miss 1889 / out 966 tok), measured 0.03139 USD.
- stage5 (stage5/qa5b-20261207): GO 05:15:17.556Z, end 05:17:02.299Z. 2/5 sessions OK (s2, s5), 3/5 failed (s1 TTS_FAILED turn1 after app log google_voice_usage_write_failed service=tts; s3 turn-3 readiness assert, s4 turn-4 "Hien khong co xe phu hop" -> no booking).
- spend measured stage5: STT 60 s, TTS 3606 chars, DeepSeek 29 receipts (hit 89600/miss 7644/out 3998) = 0.12799 USD. Cumulative 0.15938 of 0.75.
- Stage 10 NOT run (stage 5 not stable).
