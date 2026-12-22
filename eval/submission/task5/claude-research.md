# Task 5 — Competitor public-documentation research (Claude)

- Access date: 2026-12-09 (all pages below fetched this date, public, unauthenticated)
- Scope: PolyAI, Retell AI, Vapi. Public docs/pricing only. No trials, no API calls, no product or completed-evidence changes.
- Method note: pages were read via a fetch tool that returns model-summarised excerpts, so quotes are short fragments and **must be re-verified by Codex's independent link check** (especially numbers). Pages not opened are marked "not read" and no claim is made from them.
- Chapter 10 requirement (`docs/guide/chapter-10.md` §"Benchmark với con người và với đối thủ", ~L713-715): pick 2-3 competitors; run the SAME golden dataset on them if a trial exists -> 3-column table; if no trial, compare features + the vendor's **public benchmark** + an honest gap analysis (tradeoffs stated). Chapter 10 also requires a 4-tuple benchmark spec (request/environment/stopping/scorer). Because no trials are allowed here, this is the "no trial" path: feature + public-claim comparison only.

## 1. Headline comparison

| Dimension | PolyAI | Retell AI | Vapi |
|---|---|---|---|
| Vendor latency claim | "<300ms model response, voice to voice" (home); "under 300ms median first-token latency" (pricing); RAVEN-3.5 card "~280-600ms Cascade latency" | "as low as 600ms", user stops speaking -> agent begins responding (docs) | "Ideally ... voice-to-voice clocks in at <500-700ms" (docs) |
| Vietnamese | **Not listed** on any page read; only "20+" / "24+ languages" counts | **Listed**: `vi-VN`; TTS Platform/MiniMax/Cartesia/Fish/ElevenLabs(flash v2.5, not multilingual_v2)/OpenAI; ASR Deepgram/Azure/Soniox/AssemblyAI | **Partially verified**: STT Deepgram `vi` (Nova 3/2, not Flux), Google `Vietnamese`; TTS Vietnamese **unverified** (docs say test per voice) |
| Pricing public? | Yes + Enterprise custom | Yes + Enterprise custom | Yes + Premier custom |
| Entry price | PAYG platform 9.5c+/min; plans $49/$199/$299 | $0.07-$0.31/min PAYG, $10 free credit | $0.05/min hosting + pass-through models |
| Handoff | "hand off to a human with full context"; live-agent handoff only Scale+ tier | cold / warm / agentic-warm transfer (phone only) | blind + warm transfer modes; handoff tool + Squads between assistants |
| Interruption | "First to respond, last to interrupt" (marketing); barge-in behaviour not confirmed | Interruption Sensitivity 0-1 (0 = cannot interrupt) | Stop Speaking Plan numWords/voiceSeconds(0.2)/backoffSeconds(1) |
| Compliance | SOC 2+ Type 2, ISO 27001, PCI DSS, GDPR, HIPAA (Enterprise per pricing) | SOC 2 Type 1&2, GDPR, HIPAA w/ BAA | SOC 2 Type II, GDPR page, HIPAA add-on $2,000/mo |

## 2. PolyAI

URLs (all read, HTTP 200): https://poly.ai/ · https://poly.ai/pricing · https://poly.ai/security · https://docs.poly.ai/ · https://docs.poly.ai/llms.txt · https://docs.poly.ai/learn/maintain/multi-language-updates.md · https://docs.poly.ai/troubleshoot/faq-technical.md
Not read: case-study pages, Raven/Dialog-RSN-1 model pages, handoffs page, https://docs.poly.ai/behavior/guardrails/introduction.md, https://docs.poly.ai/behavior/language/multilingual.md.

**Latency boundary & caveats**
- "<300ms model response, voice to voice" — home page; no measurement method stated. Pricing page says "under 300ms median first-token latency" — a *model first-token* statistic, not the same boundary as voice-to-voice. The two phrasings differ; do not treat as one number.
- Dialog-RSN-1 card: "<300ms In production", turn-taking accuracy 89.8, WER 3.7% — no dataset/language stated. RAVEN-3.5 card: "~280-600ms Cascade latency", "70.8 Dialog-Eval quality"; Dialog-Eval described as "independently judged benchmark" — not verified by us.
- Caveat: median vs p95 not given; network/telephony leg inclusion not stated.

**Vietnam / ASR / TTS**: Vietnamese not listed. Language detection automatic via ASR. ASR provider not named in pages read (Dialog-Owl-1 STT listed, waitlist). TTS providers named: ElevenLabs, Cartesia, Hume, Rime, Minimax, PlayHT, Google TTS. Vietnam support is therefore **unconfirmed**, not "unsupported".

**Interruption**: marketing "First to respond, last to interrupt"; docs mention barge-in in Cartesia/streaming-TTS guides (not read). No configurable parameters verified.

**Handoff**: "resolve what it can, then hand off to a human with full context". Pricing table: live agent handoff Scale tier and above.

**Integrations**: LiveKit guide says Dialog-RSN-1 "replaces the speech-to-text plugin, the turn detector and the LLM" (relevant to LiveKit-based comparison). Other integrations not read.

**Safety**: "Governed every turn: Guardrails, PII redaction, human-in-the-loop"; data residency "US, UK, EU, APAC — no cross-region transfer"; "Never trained on without opt-in. Never sold."; NCSC-aligned, third-party pen tests.

**Pricing** (https://poly.ai/pricing): Essentials $49/mo (250 min, then 30c/min); Plus $199/mo (1,000 min, then 25c); Scale $299/mo/location (1,500 min, then 20c); Enterprise custom. PAYG: Model API 2c/min (Dialog-RSN-1 only); Platform 9.5c+/min (platform 5c + RSN-1 3c + standard voice 1.5c); $20 free credit. HIPAA/BAA, SSO, PCI capture, regional storage, uptime SLA Enterprise-only.

**Outcome claims (vendor-stated, methodology not shown)**: "90% of calls resolved end to end ... on our largest deployments" (no definition of "resolved"); 99.994% uptime trailing 12 months; customer logos with PG&E 35,000 labor hours saved, UniCredit +14 NPS, Audibel 44% fewer abandoned calls, etc. These are selected-customer results, not comparable task success.

## 3. Retell AI

URLs read: https://www.retellai.com/pricing · https://docs.retellai.com/ · https://docs.retellai.com/llms.txt · https://docs.retellai.com/build/language-support.md · https://docs.retellai.com/general/orchestration_overview · https://docs.retellai.com/reliability/check-estimated-latency.md · https://docs.retellai.com/build/handle-background-noise.md · https://docs.retellai.com/build/single-multi-prompt/transfer-call.md
Failed: https://docs.retellai.com/general/language-support (404; use /build/language-support.md).
Not read: /general/compliance.md, MCP, Cal.com, custom-LLM (/integrate-llm/overview.md), /reliability/check-actual-latency.md, voice-provider pages.

**Latency boundary & caveats**: "as low as 600ms, measured from when the user stops speaking to when the AI agent begins responding." Boundary is clear (end-of-user-speech -> start of agent response) but "as low as" = best case, not median/p95. Dashboard shows per-agent "Estimated Latency" with TTS/LLM/transcription breakdown; real calls report P50/P90/P99 (page not read). Pricing page carries no latency number.

**Vietnam/ASR/TTS**: Vietnamese `vi-VN` listed (details in table). Docs: a language must be supported by **both** a TTS and an ASR provider. `eleven_multilingual_v2` excludes Vietnamese; `eleven_flash_v2_5` includes it. Retell "auto-routes across providers" for ASR by default. Listing a language is not evidence of Vietnamese accent/number/address accuracy.

**Interruption**: Interruption Sensitivity 0-1 (API default 1; new dashboard agents 0.9); denoising modes (default "Remove noise"; "Remove noise + background speech" +$0.005/min); "Context-aware turn-taking with configurable thresholds".

**Handoff**: transfer to E.164 or SIP URI; cold (SIP INVITE default or REFER), warm (agent stays, whisper/three-way message), agentic warm (second "transfer agent"). Phone calls only, not web calls.

**Integrations**: HubSpot, Salesforce, Zendesk, Cal.com tools; MCP; custom LLM (listed in index, pages not read).

**Safety/compliance**: SOC 2 Type 1 and Type 2, GDPR, HIPAA with signed BAA; add-ons Safety Guardrails +$0.005/min, PII Removal +$0.01/min. Guardrail effectiveness not documented with numbers.

**Pricing** (https://www.retellai.com/pricing): headline $0.07-$0.31/min; voice infra $0.055/min; TTS $0.015 (platform/Cartesia/OpenAI/etc.) to $0.10 (ElevenLabs v3/v4); LLM e.g. GPT 5.4 mini $0.024, GPT 5.4 $0.08, Claude 4.6 sonnet $0.08; telephony $0.015/min (Twilio), no charge SIP/custom; KB +$0.005; denoise +$0.005; QA $0.10/min; 20 free concurrent calls, extra $8/concurrency/month; billed during silence/hold; 10 s minimum billing on very short calls; $10 free credit; Enterprise custom.

## 4. Vapi

URLs read: https://vapi.ai/pricing · https://docs.vapi.ai/documentation/resources/how-vapi-works · https://docs.vapi.ai/customization/speech-configuration · https://docs.vapi.ai/call-forwarding · https://docs.vapi.ai/squads · https://docs.vapi.ai/providers/transcriber/overview · …/transcriber/deepgram · …/transcriber/google · https://docs.vapi.ai/providers/voice/overview · https://docs.vapi.ai/providers/integrations · https://docs.vapi.ai/tools/integrations/llms.txt · https://docs.vapi.ai/security-and-privacy/soc · …/GDPR · …/hipaa · https://docs.vapi.ai/llms.txt
Failed: https://docs.vapi.ai/customization/voice-latency (404).
Not read: Azure/Gladia STT pages, ElevenLabs/Cartesia/Azure voice pages, EU-region and ZDR pages, any guardrails page (none seen in llms.txt; not searched).

**Latency boundary & caveats**: "Ideally the whole flow voice-to-voice clocks in at <500-700ms" — aspirational ("Ideally"), whole pipeline transcriber->model->voice, no per-component breakdown, no percentile, no measured sample.

**Vietnam/ASR/TTS**: Deepgram Nova 3/Nova 2 `vi` supported (not Flux); Google transcriber `Vietnamese` (defaults to English unless language set; `Multilingual` option). 12 transcriber and 15+ voice providers are selectable. Docs: "Language support can vary by model and voice. Test your selected voice with the language you plan to use." Vietnamese TTS **not verified**.

**Interruption/turn-taking**: Start Speaking Plan `waitSeconds` default 0.4 s; smart endpointing (Deepgram Flux, AssemblyAI, custom, LiveKit/Vapi text-based); Stop Speaking Plan `numWords` (0 = immediate), `voiceSeconds` 0.2, `backoffSeconds` 1. Note: numWords counts words — page lists per-word handling for Japanese/Chinese/Cantonese/Thai; Vietnamese not mentioned.

**Handoff**: `transferCall` modes blind (default), blind+summary-in-SIP-header, several warm modes (some Twilio-only; warm-transfer-experimental assistant-based); `handoff` tool and Squads for assistant-to-assistant; fallbackPlan on Vapi numbers/BYO SIP.

**Integrations**: Make, n8n, Google Calendar/Sheets, Slack, GoHighLevel; API Request, MCP, Function tools; custom LLM ("plug in your server to act as the LLM"). Note WebRTC via Daily, WebSockets listed free.

**Safety/compliance**: SOC 2 Type II (Security, Availability, Confidentiality; Pay-Go and Enterprise); GDPR page (SCCs for non-EU transfers); HIPAA is a paid org-wide add-on, mutually exclusive with ZDR, restricts providers.

**Pricing** (https://vapi.ai/pricing): $0.05/min hosting, models pass-through at cost; Core $29/mo (10 concurrent); Pro 10% of hosting fee, $999/mo min, 30 concurrent, 99% SLA; Premier custom, 99.9% SLA; 4 concurrent included on base, add-on $10/line/mo; HIPAA add-on $2,000/mo; Twilio pass-through inbound $0.008 / outbound $0.014 per min; example 1,000 min with Deepgram+OpenAI+ElevenLabs ≈ $82-$129/mo. Real cost = hosting + STT + LLM + TTS + telephony, so not directly comparable to Retell/PolyAI bundles.

## 5. Latency comparability (do NOT rank on these)

| Vendor | Number | Boundary | Statistic |
|---|---|---|---|
| PolyAI | <300ms | "voice to voice" (home) / "first-token" (pricing) | unspecified / median |
| Retell | as low as 600ms | user stops speaking -> agent starts responding | best case |
| Vapi | <500-700ms | whole voice-to-voice pipeline | "ideally" target |

Boundaries, percentiles, regions, model choices and telephony legs differ and none is an independently measured, same-workload number. Any table must label them "vendor claim, non-comparable". For our own system compare only against our measured boundary (e.g. end-of-user-speech -> first PCM byte) and say so.

## 6. Unavailable — recorded, not inferred

- **Comparable task success** (e.g. correct Vietnamese address capture, slot-fill accuracy, task completion on our golden dataset): NOT publicly available for any of the three. PolyAI's "90% resolved" is on unnamed "largest deployments" with undefined "resolved"; Retell and Vapi publish none. We have no trial, so cannot run our golden set.
- **Reliability** (p95 latency under load, error/drop rate, ASR WER on Vietnamese, barge-in false-trigger rate): not publicly available per vendor for Vietnamese. Only PolyAI uptime (99.994% trailing 12 months, self-reported) and Vapi SLA tiers (99% Pro / 99.9% Premier, contractual not measured) exist. Retell's per-call P50/P90/P99 is a feature of one's own call history, not a public benchmark.
- **Vietnamese quality** for PolyAI (any), Retell (accuracy), Vapi TTS: no public evidence.
- **Safety effectiveness** (guardrail pass rates): none published for any.

## 7. Honest gap analysis implications for Chapter 10

- Use the "no trial" path: feature/pricing/public-claim comparison, explicitly labelled vendor-stated; no performance ranking.
- Strongest verifiable Vietnamese-relevant differentiator: Retell documents `vi-VN` with named providers; Vapi is provider-dependent (STT yes, TTS unverified); PolyAI is unconfirmed.
- Our tradeoffs must come from our own measured data (separate runs), not from vendor numbers.
- Cost model differs: Retell and PolyAI bundle; Vapi is $0.05 + pass-through, so total/min needs a stated stack assumption.

## 8. Items for Codex cross-check

1. Re-verify every number in the tables (esp. Retell $0.055/TTS/LLM prices, PolyAI plan prices, Vapi HIPAA $2,000).
2. Open the unread pages listed above before relying on absence claims (PolyAI Vietnamese, Vapi voice Vietnamese, Vapi guardrails).
3. Confirm Retell `language-support` Vietnamese row (ASR Deepgram/Azure/Soniox/AssemblyAI) and that the 404 URL is superseded.
4. Pricing and docs change often; values valid as of 2026-12-09 only.
