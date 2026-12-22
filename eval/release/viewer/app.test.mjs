import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const sandbox = { module: { exports: {} }, crypto: webcrypto, TextDecoder };
const source = readFileSync(new URL("./app.js", import.meta.url), "utf8");
vm.runInNewContext(source, sandbox);
const viewer = sandbox.module.exports;

function comparison() {
  return {
    schema_version: "1.0",
    artifact_type: "gsm08_release_comparison",
    baseline: {
      release: { id: "release-a", git_sha: "a123" },
      sample: { scored: 2, planned: 2 },
      cases: [
        { case_id: "route-edit", mode: "transcript", status: "scored" },
        { case_id: "route-edit", mode: "audio", status: "scored" },
      ],
      traces: { shared: { path: "baseline/trace.json", sha256: "a".repeat(64) } },
    },
    candidate: {
      release: { id: "release-b", git_sha: "b123" },
      sample: { scored: 1, planned: 2 },
      cases: [
        {
          case_id: "route-edit",
          mode: "transcript",
          status: "scored",
          violations: ["Missing valid consent"],
          attempts: [{ attempt_id: "retry-1", trace_id: "shared" }],
        },
      ],
      traces: { shared: { path: "candidate/trace.json", sha256: "b".repeat(64) } },
    },
    metrics: {
      wer: {
        baseline: 0,
        candidate: null,
        delta: null,
        unit: "ratio",
        evidence: [{ case_id: "route-edit", mode: "audio" }],
      },
    },
    verdict: { status: "FAIL", reasons: ["Missing valid consent"] },
  };
}

test("presents missing coverage and preserves the computed verdict", () => {
  const view = viewer.loadComparison(JSON.stringify(comparison()));
  assert.equal(view.verdict.status, "FAIL");
  assert.equal(view.verdict.reasons[0], "Missing valid consent");
  assert.equal(view.baseline.sampleLabel, "2 / 2");
  assert.equal(view.candidate.sampleLabel, "1 / 2");
  assert.equal(view.metrics[0].coverageLabel, "Thiếu dữ liệu");
});

test("shows paired cases and per-release sample counts from the comparison", () => {
  const input = comparison();
  Object.assign(input.metrics.wer, { baseline_samples: 3, candidate_samples: 0, paired_cases: 0 });
  const view = viewer.loadComparison(JSON.stringify(input));
  assert.equal(view.metrics[0].coverageLabel, "Baseline 3 · Candidate 0 · 0 ca ghép cặp");
});

test("formats an observed zero separately from a missing value", () => {
  const view = viewer.loadComparison(JSON.stringify(comparison()));
  assert.equal(view.metrics[0].baselineLabel, "0");
  assert.equal(view.metrics[0].candidateLabel, "Thiếu dữ liệu");
  assert.equal(view.metrics[0].deltaLabel, "Thiếu dữ liệu");
});

test("labels ratio differences in percentage points", () => {
  assert.equal(viewer.formatMetricValue(0.25, "ratio"), "25%");
  assert.equal(viewer.formatMetricValue(-0.125, "ratio", true), "−12,5 điểm %");
  assert.equal(viewer.formatMetricValue(1, "ratio", true), "+100 điểm %");
  assert.equal(viewer.formatMetricValue(0, "ratio"), "0%");
  assert.equal(viewer.formatMetricValue(null, "ms"), "Thiếu dữ liệu");
});

test("keeps small costs and signed cost differences visible", () => {
  assert.equal(viewer.formatMetricValue(0.0042, "USD"), "0,0042 USD");
  assert.equal(viewer.formatMetricValue(0.0000004, "USD"), "0,0000004 USD");
  assert.equal(viewer.formatMetricValue(-0.0003, "USD", true), "−0,0003 USD");
});

test("keeps cost and both latency percentiles in the overview when measurements are missing", () => {
  const input = comparison();
  input.metrics.response_latency_ms = { baseline: 1400, candidate: 1200, delta: -200, unit: "ms" };
  const view = viewer.loadComparison(JSON.stringify(input));
  const { cost, performance } = viewer.operationalMetrics(view.metrics);
  assert.equal(cost.id, "cost_per_successful_request_usd");
  assert.equal(cost.candidate, null);
  assert.equal(performance.length, 6);
  assert.equal(performance.find((row) => row.id === "response_latency_p50_ms").candidate, null);
  assert.equal(performance.find((row) => row.id === "response_latency_ms").candidate, 1200);
});

test("distinguishes changes in scenario outcomes from unchanged coverage", () => {
  const input = comparison();
  input.baseline.cases[0].scenario_result = "pass";
  input.candidate.cases[0].scenario_result = "fail";
  const view = viewer.loadComparison(JSON.stringify(input));
  assert.equal(viewer.filterCases(view, { changed: true, status: "fail" }).length, 1);
  assert.equal(viewer.filterCases(view, { changed: true, status: "pass" }).length, 0);
});

test("rejects unsupported artifact types and versions", () => {
  const wrongType = { ...comparison(), artifact_type: "gsm08_release_evaluation" };
  const wrongVersion = { ...comparison(), schema_version: "2.0" };
  assert.throws(() => viewer.loadComparison(JSON.stringify(wrongType)), /artifact/);
  assert.throws(() => viewer.loadComparison(JSON.stringify(wrongVersion)), /phiên bản/);
});

test("selects metric evidence by both case ID and mode", () => {
  const view = viewer.loadComparison(JSON.stringify(comparison()));
  const evidence = viewer.filterCases(view, { metric: "wer" });
  assert.equal(evidence.length, 1);
  assert.equal(evidence[0].mode, "audio");
  assert.equal(evidence[0].candidate, null);
  assert.equal(viewer.filterCases(view, { mode: "audio", status: "violation" }).length, 0);
  assert.equal(viewer.filterCases(view, { status: "violation", caseId: "EDIT" }).length, 1);
  assert.equal(viewer.filterCases(view, { status: "not_run" }).length, 1);
});

test("looks up an attempt's trace within its release", () => {
  const view = viewer.loadComparison(JSON.stringify(comparison()));
  const attempt = view.candidate.cases[0].attempts[0];
  const ref = viewer.traceReference(view.candidate, attempt);
  assert.equal(ref.path, "candidate/trace.json");
  assert.equal(ref.sha256, "b".repeat(64));
  assert.equal(viewer.traceReference(view.candidate, {}), null);
});

test("only opens a hashed trace when the file bytes match", async () => {
  const bytes = new TextEncoder().encode("{}\n");
  const expected = "ca3d163bab055381827226140568f3bef7eaac187cebd76878e0b63e9e442356";
  const result = await viewer.readTrace(bytes, expected.toUpperCase());
  assert.equal(result.verified, true);
  assert.equal(result.text, "{}");
  await assert.rejects(viewer.readTrace(bytes, "0".repeat(64)), /SHA-256/);
});

test("groups spans by their turn without losing spans outside a turn", async () => {
  const trace = {
    spans: [
      { span_id: "start", turn_id: null },
      { span_id: "first", turn_id: "turn-1" },
      { span_id: "second", turn_id: "turn-1" },
    ],
  };
  const result = await viewer.readTrace(new TextEncoder().encode(JSON.stringify(trace)));
  assert.equal(result.turns.length, 2);
  assert.equal(result.turns[0][1][0].span_id, "start");
  assert.equal(result.turns[1][0], "turn-1");
  assert.equal(result.turns[1][1][1].span_id, "second");
});

test("keeps unverified trace JSON as plain text", async () => {
  const bytes = new TextEncoder().encode('{"turn":"<img src=malicious>"}');
  const result = await viewer.readTrace(bytes);
  assert.equal(result.verified, false);
  assert.equal(JSON.parse(result.text).turn, "<img src=malicious>");
  await assert.rejects(viewer.readTrace(new TextEncoder().encode("invalid")), /JSON/);
});

test("ships an offline demo with matching comparison and trace files", async () => {
  const bundleSource = readFileSync(new URL("./demo/data.js", import.meta.url), "utf8");
  const { gsm08Demo: demo } = vm.runInNewContext(`${bundleSource}\n;({ gsm08Demo })`);
  assert.equal(demo.profile, "seed");
  const json = readFileSync(new URL("./demo/comparison.json", import.meta.url), "utf8");
  assert.equal(JSON.stringify(demo.comparison), JSON.stringify(JSON.parse(json)));
  const view = viewer.loadComparison(json);
  assert.equal(view.verdict.status, "INCONCLUSIVE");
  assert.ok(view.cases.length >= 20);
  assert.ok(view.metrics.every((metric) => Number.isFinite(metric.baseline) && Number.isFinite(metric.candidate)));
  assert.ok(view.metrics.some((metric) => metric.id === "wer" && metric.delta < 0));
  assert.ok(view.cases.some((row) => row.baseline?.scenario_result === "fail"));
  for (const side of ["baseline", "candidate"]) {
    for (const reference of Object.values(view[side].traces)) {
      const bytes = readFileSync(new URL(`./demo/${side}/${reference.path}`, import.meta.url));
      assert.equal(bytes.toString("utf8"), demo.traces[side][reference.path]);
      assert.equal((await viewer.readTrace(bytes, reference.sha256)).verified, true);
    }
  }
});
