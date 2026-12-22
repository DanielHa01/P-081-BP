# GSM-08 B2 offline cost audit (Claude, independent; Codex calculations not consulted)

Sources: original logs only, `fullbench/results/rb/{P3/H/current, P3/I/final, P4/final}` (`result.json`, `usage-*/` audit + google-usage, `trace.tts-usage.jsonl`, `provider-B/*.jsonl` ledgers, `api-*.log` GSM_VOICE_TRACE), VM times from `phase3/*utc.txt`, `phase4/*utc.txt`. `report/B2-FINAL-REPORT.vi.md` read only for the scope and the claims being checked. Zero new requests/VMs. Scripts and outputs: `claude-cost-audit.py`, `claude-cost-final.py`, `claude-cost-extra.py`, `claude-cost-raw.json`, `claude-cost-summary.json`.

## 1. Units reconstructed (counts come from logs; none from the report)

| | Before P3 | After P3 | P4 recovery | After post-recovery (P3+P4) |
|---|---|---|---|---|
| Attempts (result.json) | 40 | 49 | 5 | 54 |
| Conversations (non-EXECUTION_ERROR) | 40 | 33 | 5 | 38 |
| Elapsed minutes, all attempts (wall_ms; error attempts via file mtime) | 150.87 | 110.74 | 15.49 | 126.23 |
| Elapsed minutes, conversations only | 150.87 | 102.04 | 15.49 | 117.53 |
| Raw bookings (BOOKING_COMPLETED) | 11 | 5 | 4 | 9 |
| Correct bookings (both points not FAIL) | 6 | 3 | 3 | 6 |
| Booking cases executed | 17 | 12 | 5 | 17 |
| Task PASS | 8 | 7 | 3 | 10 |
| DeepSeek product requests / in / out tokens | 377 / 1,713,959 / 65,042 | 383 / 1,506,991 / 61,138 | 62 / 241,382 / 9,529 | 445 / 1,748,373 / 70,667 |
| Google TTS characters (all success) | 68,095 | 64,606 | 9,783 | 74,389 |
| Google STT seconds | 863 (317 calls) | none logged | none logged | none logged |
| VietMap requests (api trace, all 200) | 316 | 389 | 52 | 441 |

Booking counts reproduce the report (Before 11/17 raw, 6/17 correct; After 9/17 raw, 6/17 correct).

## 2. Cost (USD; unit counts from logs × stated assumed prices, not invoices)

Prices used: DeepSeek $0.30/M in, $1.20/M out and Jev $0.042/M in (constants hard-coded in `meter-B/sitecustomize.py`); TTS $30/M chars; STT $0.016/min; VietMap $0.002/req; VM $0.286/h (e2-standard-8). The last four are list or report-implied, not billing evidence.

| | Before P3 | After P3 | P4 | After post-recovery |
|---|---|---|---|---|
| DeepSeek (product) | 0.592 | 0.526 | 0.084 | 0.609 |
| Google TTS | 2.043 | 1.938 | 0.294 | 2.232 |
| Google STT | 0.230 | 0 | 0 | 0 |
| VietMap | 0.632 | 0.778 | 0.104 | 0.882 |
| Jev | 0.0001 | 0.0001 | 0.0002 | 0.0002 |
| **Product-direct** | **3.497** | **3.242** | **0.482** | **3.723** |
| Simulator DeepSeek (harness) | 0.156 | 0.134 | 0.022 | 0.156 |
| VM compute (allocated) | 1.044 | 0.753 | 0.195 | 0.948 |
| **Inclusive** | **4.697** | **4.128** | **0.699** | **4.827** |

Totals: Phase 3 = $8.825 (report ≈ $8.8, matches). P4 = $0.699 (report ≈ $0.75; the gap is the report's $0.03 STT, for which there is no log row). P3+P4 = $9.524 (report ≈ $9.5, matches).

| Metric | Before P3 | After P3 | P4 | After post-recovery |
|---|---|---|---|---|
| Product-direct $/elapsed min | 0.0232 | 0.0293 | 0.0311 | 0.0295 |
| Inclusive $/elapsed min | 0.0311 | 0.0373 | 0.0451 | 0.0382 |
| Product-direct $/conversation | 0.0874 (3.497/40) | 0.0982 (3.242/33) | 0.0963 (0.482/5) | 0.0980 (3.723/38) |
| Inclusive $/conversation | 0.1174 (4.697/40) | 0.1251 (4.128/33) | 0.1398 (0.699/5) | 0.1270 (4.827/38) |
| Product-direct $/correct booking | 0.583 (3.497/6) | 1.081 (3.242/3) | 0.160 (0.482/3) | 0.621 (3.723/6) |
| Inclusive $/correct booking | 0.783 (4.697/6) | 1.376 (4.128/3) | 0.233 (0.699/3) | 0.805 (4.827/6) |
| Inclusive $/raw booking | 0.427 (4.697/11) | 0.826 (4.128/5) | 0.175 (0.699/4) | 0.536 (4.827/9) |

Per-minute denominators include error-attempt minutes (After P3 had 8.7 min over 16 attempts). Per-conversation denominators exclude them, while the numerators include their cost. "Inclusive compute" means VM hours plus harness simulator DeepSeek. Excluded: disk, egress, Cloud Logging and observability-overlay charges, and operator time.

## 3. Evidence gaps and caveats

1. **No billing evidence.** Every dollar figure is units × assumed price. TTS is about 50% of the cost, so the TTS price dominates any error. The DeepSeek rates are the meter's reservation constants and ignore cache-hit pricing (cache fields were not logged).
2. **H VM end time is unverified.** Only the report says VM H self-deleted at 23:06Z. The last H work in the evidence is 21:34:30Z (ledger last row 21:34:27Z), because the H sync was truncated. VM-hours for H are 4.00 (report) vs 2.48 (last evidence). Using 2.48 lowers P3 inclusive by $0.44, to 3.95 for After P3 and 4.44 for Before. This is mostly idle tail, and it is split by attempt-seconds, so it affects Before and After about equally.
3. **After STT is not paid or logged.** No STT usage row exists for any After attempt. The trace shows local decode events (`decoded`, `interim`, `final`). The report's P4 "STT ≈ $0.03" has no support. Before STT is Google chirp_2: 863 s over 317 calls. After's STT compute is hidden in VM time, so per-minute cost is not like-for-like across architectures.
4. **Shared DeepSeek ledger.** The ledger mixes product and simulator calls and has no build tag. I split it by timestamp-matching `usage-*/deepseek-nlu-usage.jsonl` rows (Before 377/377 matched; After P3 378/383; P4 58/62) and treated the remainder as simulator calls. The remainder is H 268 rows vs 259 simulator turns, I 274 vs 262, and P4 40 vs 40 (exact). Excess rows of 9 (H) and 12 (I) are unattributed and were allocated as simulator spend. Jev (9 calls, ≈$0.0003) is not attributable to a build.
5. **Unfinished reservations.** There are 4 unfinished product DeepSeek calls in After P3 (ledger: H 1, I 3 unfinished) with no token count. The cost is under $0.01 even at the reservation bound.
6. **H tail truncation.** VietMap ledger P3 = 709, api trace = 705 (316 + 389), so 4 requests are lost at the H tail. Cost impact is under $0.01.
7. **Elapsed minutes.** They are the harness `wall_ms` and include the simulator and synthetic voice, so they are not billable provider time or a latency-grade measure. The 16 EXECUTION_ERROR attempts have no wall_ms. I used result-minus-ready file mtimes: 14 of them are about 35 s each (fixed wait, `NO_READY_SESSION_OR_AUDIBLE_GREETING`), plus one JSONDecodeError and one OperationalError.
8. **Build attribution is by log file** (`usage-base` vs `usage-opt`, `api-base.log` vs `api-opt.log`). Per-scenario provider cost is not computed. A `call_id` join of the api traces to `session.json` would allow it.
9. **Cohort comparability.**
   - Before has 40 conversations. After has 38 (2 partial-price scenarios lost) after 16 failed attempts (11 on H, 5 on I). The 5 recovered sessions ran on 1 lane/VM at higher VM cost per minute ($0.0451 vs about $0.037), while Before ran 4 lanes/VM. The recovery is After-only and selective, and the report says so.
   - Behaviour changes the cost mix. Before has 12 AGENT_HANDOFF terminations at an average of 208 s; After has 3 at 124 s. Average seconds per conversation are 226.3 for Before and 185.6 for After (28.6 vs 22.8 s per turn).
   - On the 38 shared scenarios Before is 143.2 min vs After 117.5 min. The booking numerators are tiny (3 to 6), so cost per booking is unstable. P3-original After cost per correct booking ($1.08 to 1.38 on 3 bookings) is not comparable with Before ($0.58 to 0.78 on 6).
   - After includes an observability overlay, whose Cloud Logging cost is not counted.
10. **Five recoveries.** P4 cost is $0.482 product-direct and $0.699 inclusive for 5 sessions (3 PASS, 2 FAIL, 4 raw bookings, 3 correct). Their P3 failed attempts were 10 of the 16 EXECUTION_ERROR attempts (2 each), costing about 70 s of wall time and almost no provider spend. The recovery's cost per correct booking ($0.233 inclusive) should not be pooled with Phase 3 without caveats.

## 3b. Correction after cross-review (see `claude-crossreview.md`)

Gap 9's "16 failed attempts" cost wording is wrong. The 16 EXECUTION_ERROR attempts own no DeepSeek or VietMap calls. The extra After P3 spend (44 DeepSeek, 67 VietMap, 36 TTS requests / 7,179 chars, about $0.41) belongs to 7 attempts that have `session.json` but no `result.json` (about 749 s by mtimes). Retained-33 product counts (330 DeepSeek, 322 VietMap, 5 Jev, 57,427 TTS chars) match Codex. The table in section 2 is therefore all-logged spend, not retained-conversation spend.

## 4. Greeting-related finding for cross-review

14 of 16 After EXECUTION_ERROR attempts have reason `NO_READY_SESSION_OR_AUDIBLE_GREETING` (11 on H, 5 on I in total errors; the other 2 are JSONDecodeError and OperationalError). They are all After, each about 35 s, with no conversation and no result scoring. Cross-review of Codex's greeting findings is pending until the coordinator shares them.
