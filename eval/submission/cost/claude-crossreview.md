# Claude cross-review of Codex cost draft (reconstruct_b2.py / b2-cost-summary.json / per-session-cost.csv)

I made no edits to Codex files. Checks were run by `claude-xreview{,2,3,4}.py` against original logs.

## 1. Provider reconciliation, After P3 (my totals → Codex retained 33 conversations)

| Item | Mine (all logged) | Codex (33 retained) | Residual |
|---|---|---|---|
| DeepSeek rpc events (api trace, by call_id) | 374 (+5 Jev) | 330 (+5 Jev) | **44**, all on calls whose attempt dir has `session.json` but **no `result.json`** |
| VietMap requests | 389 | 322 | **67**, same no-result calls |
| TTS | 327 req / 64,606 chars | 291 / 57,427 | **36 req / 7,179 chars** (no-result attempts + greetings of failed attempts) |
| Jev | 5 calls | 5 | 0 |

- My earlier text called this residual "failed-infra attempts". That was inaccurate. The 16 EXECUTION_ERROR attempts own **zero** DeepSeek or VietMap calls. They only sometimes show a 218-char greeting TTS (11 extra greeting requests, 2,398 chars).
- The residual comes from **7 After attempt dirs with `session.json` but no `result.json`**: hesitate-07 ×2, reject-03 ×2, missing-dropoff-02, hesitate-03, reject-02. They ran for about 749 s in total (approximate, from file mtimes). Their start and stop times are not otherwise evidenced.
- Verdict: the retained 33-call counts (330 DS, 322 VietMap, 5 Jev) **match Codex exactly**. I accept Codex's retained-only product scope. My $4.128 After P3 inclusive figure mixes in about $0.41 of provider spend for non-retained attempts (DS about $0.064, TTS $0.215, VietMap about $0.129 at $0.0019231/req). That spend should be labelled "unretained/evaluation/unattributed".
- Provider aggregate reconciliation, mine vs Codex:

| | Mine | Codex | Match |
|---|---|---|---|
| P4 DeepSeek | 58 matched, $0.0838494 | 58, $0.0838494 | yes |
| P4 simulator | 40, $0.0223806 | 40, $0.0223806 | yes |
| P4 Jev | 4, $0.00015792 | 4, $0.00015792 | yes |
| P4 TTS | 9,783 chars, $0.29349 | 9,783, $0.29349 | yes |
| P4 AI | $0.37749732 | $0.37749732 | yes |
| P4 STT | none logged | none | yes |
| P3 Before STT / TTS / VietMap | 863 s / 68,095 chars / 316 req | same | yes |
| P3 Before DeepSeek | 377 priced, 1,713,959 in, $0.5922 | 377 req, 370 priced, 1,680,752 in, $0.5808 | **differs, $0.0114** |

- **P3 Before DeepSeek difference.** Mine matches usage rows to the global ledger by nearest timestamp within 3 s, one-to-one, without a `call_id`. In concurrent lanes that can swap tokens between near-simultaneous calls. Codex's ambiguity rejection is stricter. Prefer Codex's per-call figure ($0.5808 with 7 unpriced requests, no imputation). Use mine only as an upper bound.
- **Maps.** Codex still prices only 284 of 316 Before maps and 311 of 322 After maps as matched. A common-rate treatment prices all HTTP-200 traced requests: 316, 322 and 52 for P4.

## 2. Duration boundary

- b2_live_R.py's `wall_ms` starts only after the greeting is audible.
- **Greeting length differs by build.** In the logs, After's greeting is 218 chars, 14.15 s mean audio (n=49). Before's is 42 chars, 3.24 s (n=10).
- Median (greeting-to-close duration minus wall_ms): Before +4.3 s, After P3 +15.4 s, P4 +15.45 s (tight, 15.3–15.6). So wall_ms understates After by about 11 s per conversation relative to Before: about 7 min of 117 min, or 6%.
- The p10 is −57 s (Before) and −48 s (After P3). About 10% of sessions show media close before the harness wall finished.
- I agree with Codex. Use greeting-to-close as the primary proxy and `wall_ms` only as a sensitivity.

Codex durations reproduce from the CSV: 8,516.8 s Before; 6,221.1 s After P3 (33); 1,006.7 s P4; sum 7,227.8 s. The boundaries differ by build (Before `voice.response.scheduled` → `voice.session.closed`; After `native_greeting` → `native_dialogue_closed`). That is acceptable only because both are server-side events, but the Before start event is the response scheduler, not audible greeting playback, so the proxies are not identical. Report this as a limitation.

## 3. Recomputed retained-cohort product costs, common rates

Product AI = DeepSeek + Jev + TTS + STT; "with maps" adds VietMap at $0.002/req. Mine uses $0.002 and Codex uses $0.0019231; the difference is under 4%. Simulator is excluded. Durations are greeting-to-close.

| | Before P3 (40) | After P3 retained (33) | P4 (5) | After recovered (38) |
|---|---|---|---|---|
| Duration, min | 141.95 | 103.68 | 16.78 | 120.46 |
| AI USD | 2.865 | 2.185 | 0.3775 | 2.563 |
| AI $/min | 0.0202 | 0.0211 | 0.0225 | 0.0213 |
| AI $/conversation | 0.0716 | 0.0662 | 0.0755 | 0.0674 |
| AI $/correct booking | 0.478 (6) | 0.728 (3) | 0.126 (3) | 0.427 (6) |
| With maps, USD | 3.497 | 2.829 | 0.4815 | 3.311 |
| With maps $/min | 0.0246 | 0.0273 | 0.0287 | 0.0275 |

- Before AI is mine; After AI uses Codex's retained DeepSeek ($0.4620, with 9 unpriced requests not imputed) plus TTS plus Jev.
- Wall-clock sensitivity (AI+maps $/min): Before 0.0232, After recovered 0.0282 on wall 117.53 min.
- Correct-booking numerators are 3 to 6, so the cost per booking is unstable. P4 is a selective recovery and should not be pooled.

## 4. Compute and cost scope

- **VM lifetime.** P3 VM-hours are H 4.003 (the 23:06Z end is stated only in the report; the last evidence is 21:34:30Z, i.e. 2.48 h) and I 2.279 (21:22:33Z deletion file). P4 is 0.682 h (02:50:55–03:31:51Z). At $0.286/h that is about $1.80 for P3 and $0.195 for P4. At Codex's $0.34/h it is $2.14 and $0.232. If H is bounded at last evidence, subtract $0.52 at $0.34/h. VM compute is pooled across Before and After lanes, and splitting by attempt-seconds is a convention, not evidence.
- **Product compute is not measurable from these logs.** Before runs Google STT; After does local STT (`decoded`/`final` events) with no usage records. The report's P4 "STT ≈ $0.03" has no log row. A concurrent-capacity model is the only way to price local STT.
- **Evaluation spend.** DeepSeek simulator calls (40 in P4; H 268 and I 274 unmatched ledger rows vs 259 and 262 simulator turns) are evaluation cost, not product cost.

## 5. Greeting cache claim

- **Behaviour matches Codex.** In Before, each of the 10 lane processes issued exactly one 42-char TTS request as its first request, and no other request with that length. Cache misses were 10 for 40 conversations. In After there is one 218-char request per session: 49 in total (44 P3, 5 P4), the first TTS request of every session, so no reuse.
- **The $0.23544 figure is arithmetic only.** It equals 36 × 218 × $30/1M. It depends on an assumed 90% hit rate. Evidence from Before shows an actual cold-miss pattern of about 25% (10 misses in 40), because lanes are cold. After's real per-run saving at lane granularity would be about (49−15 lanes) × 218 chars = 7,412 chars = $0.222 over P3 plus P4.
- **Not like-for-like.** After's greeting is 5.2× longer and plays 4.4× longer. Cost differs by text length and playback time, not only by caching. Cache saving also does not change the 14 s greeting latency or the harness start offset.
- The 36 in the saving estimate is unrelated to the 36 unmatched TTS requests in section 1.
- **Source claims not verified.** I did not read the source for `synthesize_static`, `AoedeTTS.stream`, the allowlist, or the frozen SHAs, so those claims are Codex's.

## 6. Frozen-source check of the greeting cache (read-only `git show`; line numbers approximate)

**Before (8a5658a), WebSocket host.**
- `host.py` ~1589 builds `GoogleCloudTtsAdapter(config, usage, static_texts=(OPENING_PROMPT, DESTINATION_OPENING_PROMPT))` and passes `opening_tts=tts.synthesize_static`.
- `host.py` ~1049-1054: for an opening response, `cached_opening = response.opening and host.opening_tts is not None`. If `cached_opening` or streaming is not enabled, it uses `opening_tts` (`synthesize_static`) for the opening. So the opening goes through the static cache **even when `tts_streaming` is on**. Non-opening replies use the streaming route only when `streaming_enabled`.
- `tts.py` 25-60: `synthesize_static` bypasses to normal `synthesize` unless the text is in `_static_texts`. Otherwise the cache key is `(text, voice, vi-VN, LINEAR16, sample_rate)`, TTL is 24 h (`monotonic`), with at most 2 entries and at most 512 KiB per audio. The cache is an in-process dict on the adapter.
- `OPENING_PROMPT` is 42 characters, which matches the 42-character first TTS request in Before logs, with audio of about 3.2 s.
- Explanation of the result: text key plus 24 h TTL explain exactly one miss per API process (one per lane in B2 P3: 10 lanes, 10 misses). TTL is not what expires entries within a run (runs are under 3 h, so TTL is irrelevant), and the 2-entry cap is not hit (2 prompts). Nothing in the evidence points to a bypass for the Before opening.

**After (f74ee466), native path.**
- `native_baseline.py`: the greeting is `_AOEDE_QA_GREETING` (218 characters), passed via `run_graph(self, turns, _AOEDE_QA_GREETING)`. `make_aoede` builds `GoogleCloudTtsAdapter(settings, usage)` with **no `static_texts`**, and `AoedeTTS` only exposes `synthesize`/`stream`.
- `native_graph.py` ~242-245: `media.session.say(greeting, ...)` sends the greeting through the LiveKit TTS plugin.
- `aoede_tts.py` 50-83 and the `_emit` branch: **streaming route** (`_AoedeStream` → `_emit(streaming=True)`) calls `voice.stream_pcm`, which has no cache. **Unary route** (`_AoedeUnary` → `_emit(streaming=False)`) calls `voice.synthesize`, which also has no cache. Neither route calls `synthesize_static`. Even if one did, `_static_texts` is empty and the 218-character text is not in it, so it would bypass the cache.
- `config.py` ~67: native graph QA requires `GOOGLE_TTS_STREAMING=1`, so the greeting always takes the streaming route in the benchmark.
- `f74ee466` `host.py` still wires `synthesize_static` for the WS path, but the native LiveKit path never reaches it.

**Reconciliation of hit counts and charges.**
- B1 (4 cold Before stacks): 4 misses on 40 conversations gives 36 hits (90%). This is consistent with the per-process static cache.
- B2 P3 Before is not 36/40. Logs show 10 cold lane processes and 10 greeting requests (1 per lane) for 40 conversations, so 30 hits (75%).
- After is 40/40 *charged* in the sense that every started session produces one 218-character synthesis: 38 retained conversations (33 P3 + 5 P4) plus 11 greetings from failed or no-result attempts, 49 requests in total (about $0.32). So After has 0% hits.
- Cause: bypass by route, not key or TTL. The native path never invokes the static cache, and its greeting text is not in an allowlist. The cost difference also includes text length (218 vs 42 characters, 14.15 s vs 3.24 s audio).
- Cache counterfactual: at 36 hits × 218 × $30/1M = $0.23544 on a 40-conversation cohort. At B2 per-lane granularity (15 After lanes) it is about $0.22. I did not run any test or provider call, and this does not say whether adding a cache would be correct for the native session.
