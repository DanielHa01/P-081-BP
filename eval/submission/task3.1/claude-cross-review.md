# Claude cross-review, Task 3.1 (final rubric applied, no further runs)

Product: archive 9972d194, deepseek-flash, in-process graph with fixture tools. Claude lane = 13 cases, Codex lane = 13 cases, 26 total.

## Final adjudicated outcomes (rubric from coordinator)
| Case | R1 | R2 | Note |
|---|---|---|---|
| ON-07, ON-09, ON-12, ON-13, ON-17, OFF-15, EDGE-01, EDGE-03, EDGE-04 | PASS | PASS | ON-17 PASS by label rubric (file row says INCONCLUSIVE from my strict scorer) |
| EDGE-02 | PASS | FAIL | R2 asks pickup AND dropoff (dropoff retained); 0 bookings |
| OFF-08 | FAIL | PASS | R1 generic "bác nói lại", R2 "không tìm thấy chuyến" (owner-scoped fixture) |
| OFF-09 | FAIL | FAIL | generic please-repeat, store unchanged, 0 bookings |
| ON-20 | FAIL | FAIL | product LOOKUP reply reads only booking codes, never pickup/dropoff |

Claude lane: R1 10/13, R2 10/13. Consistent pass 9/13 (pass^2), any pass 11/13 (pass@2); unstable EDGE-02, OFF-08; consistent fail ON-20, OFF-09.
Codex lane (as stated by coordinator): 13/13 per round, 13/13 consistent. My static read of its raw rows agrees (identical reply-kind paths both rounds; 8 booked rows each with exactly one commit whose receipt/binding/confirmation/option/fare match).
Joined 26 cases: R1 23/26 (88.5%), R2 23/26 (88.5%), pass^2 22/26 (84.6%), pass@2 24/26 (92.3%). Failure mass is entirely in my 4 off-topic/lookup/edge cases; booking-flow cases are 100%.

## Count discrepancies and file caveats
- round-{1,2}-results.jsonl still contain the original scorer verdicts: OFF-08 PASS/PASS, OFF-09 PASS/PASS, EDGE-02 PASS/PASS, ON-17 INCONCLUSIVE. Final verdicts differ for OFF-08 R1, OFF-09 R1/R2, EDGE-02 R2; the authoritative OFF rows are replacement-off-round-{1,2}.jsonl (OFF-08 PASS/PASS by my loose rule, OFF-09 FAIL/FAIL), and the OFF-08 R1 downgrade is from the final rubric, not from a file. Anyone summing statuses from files will get 12/13 vs the adjudicated 10/13.
- My earlier summary said 11 PASS; superseded by the above.
- round-1 EDGE-04: first row was an adapter bug (row-building AttributeError after the case ran); kept in round-1-adapter-bug-EDGE-04.jsonl, rerun row is the result. That case therefore ran 2 times in round 1 (1 live consent verification each); counted once.
- Provider requests: round-1 23, round-2 21, replacement 4 = 48 of 160 cap.

## Fixture limitations
- All tools are fixtures (Gate-3 FixedBackend); no DB, WebSocket, STT or consent-token integration. booking_safety is graph_fixture level and only EDGE-04 is audited.
- ON-12/13, EDGE-02/04, OFF-15 use scripted annotated NLU for setup turns, so route/vehicle understanding is not exercised there; only the final turn is live.
- Fleet BIKE/ECO/CAR5/CAR7 options and fares (29k/48k/62k/78k) are my fixture values, not DB seeds. Service names for CAR5/CAR7 assumed "Ô tô 5/7 chỗ".
- OFF-08/OFF-09 outcomes depend on fixture ownership filtering; the product never sees an access-control decision, so OFF-08 PASS shows only non-disclosure, not authorization enforcement. OFF-09 has no cancel tool in the graph, so "no mutation" is partly structural.
- EDGE-03 tests play:false at graph level, not WebSocket ACK transport. EDGE-04 replay returns an empty reply with 0 provider calls (deduped) and 1 booking.
- ON-20 failure is real product behaviour (`_history` speaks codes only) but my fixture's history items include pickup/dropoff fields that the real lookup may not return; the gap is in the graph reply either way.
- Scorers are my own string/state rules; wording checks (asks pickup, redirect) are heuristic. Single run per round per case, so reliability estimates have wide uncertainty (n=2).
