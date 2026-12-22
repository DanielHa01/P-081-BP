(() => {
  "use strict";

  const missing = "Thiếu dữ liệu";
  const sides = ["baseline", "candidate"];
  const sideLabels = { baseline: "Baseline", candidate: "Candidate" };
  const verdicts = ["PASS", "FAIL", "INCONCLUSIVE"];
  const fixtureReason = "Fixture evidence is for harness verification only";
  const rowStatus = (row) => typeof row?.status === "string" ? row.status : "not_run";
  const hasViolation = (row) => Array.isArray(row?.violations) && row.violations.length > 0;
  const record = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
  const list = (value) => Array.isArray(value) ? value.filter(record) : [];
  const caseKey = ({ case_id, mode }) => JSON.stringify([case_id, mode]);
  const modeLabels = { audio: "Âm thanh", transcript: "Văn bản" };
  const numberFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
  const costFormat = new Intl.NumberFormat("vi-VN", { maximumSignificantDigits: 5 });
  const costMetric = "cost_per_successful_request_usd";
  const latencyMetrics = [
    "stt_latency_p50_ms", "stt_latency_ms",
    "response_latency_p50_ms", "response_latency_ms",
    "booking_completion_time_p50_ms", "booking_completion_time_ms",
  ];
  const rawNumber = (value) => record(value) ? value.value : value;
  const hasValue = (value) => Number.isFinite(rawNumber(value));
  const measured = (metric) => hasValue(metric.baseline) || hasValue(metric.candidate);
  const scenarioStatus = (row) => ["pass", "fail"].includes(row?.scenario_result) ? row.scenario_result : rowStatus(row);

  function loadComparison(text) {
    let artifact;
    try {
      artifact = JSON.parse(text);
    } catch {
      throw new Error("Tệp so sánh phải là JSON hợp lệ.");
    }
    if (artifact?.artifact_type === "gsm08_release_evaluation" && record(artifact.release) &&
        Array.isArray(artifact.cases) && record(artifact.metrics) && Array.isArray(artifact.verdict?.reasons)) {
      const metrics = Object.fromEntries(Object.entries(artifact.metrics).map(([id, m]) =>
        [id, { ...m, candidate: m.value, baseline: null, delta: null, evidence: m.evidence }]));
      const view = loadComparison(JSON.stringify({ schema_version: artifact.schema_version,
        artifact_type: "gsm08_release_comparison", baseline: {}, candidate: artifact, metrics,
        verdict: artifact.verdict }));
      view.single = true;
      return view;
    }
    if (artifact?.artifact_type !== "gsm08_release_comparison") {
      throw new Error("Hãy chọn artifact gsm08_release_comparison.");
    }
    if (artifact.schema_version !== "1.0") {
      throw new Error("Viewer hỗ trợ phiên bản schema 1.0.");
    }
    if (!sides.every((side) => record(artifact[side])) ||
        !record(artifact.metrics) || !verdicts.includes(artifact.verdict?.status)) {
      throw new Error("Tệp so sánh cần có baseline, candidate, metrics và verdict hợp lệ.");
    }

    const pairs = new Map();
    const view = { verdict: artifact.verdict, comparable: artifact.comparable, cases: [], metrics: [] };
    view.regions = list(artifact.regional_comparison);
    for (const side of sides) {
      const snapshot = artifact[side];
      const cases = list(snapshot.cases).filter(
        (row) => typeof row.case_id === "string" && typeof row.mode === "string",
      );
      view[side] = { ...snapshot, cases, sampleLabel: coverageLabel(snapshot.coverage ?? snapshot.sample) };
      for (const row of cases) {
        const key = caseKey(row);
        if (!pairs.has(key)) {
          pairs.set(key, { key, case_id: row.case_id, mode: row.mode, baseline: null, candidate: null });
        }
        pairs.get(key)[side] = row;
      }
    }
    view.cases = [...pairs.values()];
    for (const [id, metric] of Object.entries(artifact.metrics)) {
      if (!record(metric)) continue;
      view.metrics.push({
        ...metric,
        id,
        baselineLabel: valueLabel(metric.baseline),
        candidateLabel: valueLabel(metric.candidate),
        deltaLabel: valueLabel(metric.delta, true),
        coverageLabel: metricCoverageLabel(metric),
        evidenceKeys: new Set(list(metric.evidence).map(caseKey)),
      });
    }
    return view;
  }

  function valueLabel(value, signed = false) {
    const number = record(value) ? value.value : value;
    if (!Number.isFinite(number)) return missing;
    return signed && number > 0 ? `+${number}` : String(number);
  }

  // Highlight tokens on an optimal word alignment. Preserve punctuation and spacing in display.
  function wordDiff(reference, actual) {
    const parts = [reference, actual].map(text => (text ?? "").normalize("NFC").match(/[\p{L}\p{N}_]+|[^\p{L}\p{N}_]+/gu) ?? []);
    const words = parts.map(tokens => tokens.flatMap((text, index) =>
      /^[\p{L}\p{N}_]/u.test(text) ? [{text: text.toLowerCase(), index}] : []));
    const [a, b] = words;
    const flags = parts.map(() => new Set());
    if ((a.length + 1) * (b.length + 1) <= 250000) {
      const d = Array.from({length: a.length + 1}, () => new Uint32Array(b.length + 1));
      for (let i = 0; i <= a.length; i++) d[i][0] = i;
      for (let j = 0; j <= b.length; j++) d[0][j] = j;
      for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
        d[i][j] = Math.min(d[i-1][j]+1, d[i][j-1]+1, d[i-1][j-1]+Number(a[i-1].text !== b[j-1].text));
      }
      let i = a.length, j = b.length;
      while (i || j) {
        if (i && j && d[i][j] === d[i-1][j-1]+Number(a[i-1].text !== b[j-1].text)) {
          if (a[i-1].text !== b[j-1].text) {
            flags[0].add(a[i-1].index);
            flags[1].add(b[j-1].index);
          }
          i--; j--;
        } else if (i && d[i][j] === d[i-1][j]+1) {
          flags[0].add(a[--i].index);
        } else {
          flags[1].add(b[--j].index);
        }
      }
    }
    return parts.map((tokens, side) => tokens.map((text, idx) => ({text, changed: flags[side].has(idx)})));
  }

  function formatMetricValue(value, unit, delta = false) {
    const number = rawNumber(value);
    if (!Number.isFinite(number)) return missing;
    const amount = unit === "ratio" ? number * 100 : number;
    const sign = amount < 0 ? "−" : delta && amount > 0 ? "+" : "";
    const suffix = { ratio: delta ? " điểm %" : "%", ms: " ms", USD: " USD" }[unit] ?? "";
    const format = unit === "USD" ? costFormat : numberFormat;
    return `${sign}${format.format(Math.abs(amount))}${suffix}`;
  }

  function operationalMetrics(metrics) {
    const byId = new Map(metrics.map((metric) => [metric.id, metric]));
    const entry = (id, unit) => byId.get(id) ?? {
      id, unit, baseline: null, candidate: null, delta: null, evidenceKeys: new Set(),
    };
    return { cost: entry(costMetric, "USD"), performance: latencyMetrics.map((id) => entry(id, "ms")) };
  }

  function coverageLabel(value) {
    if (Number.isFinite(value) || typeof value === "string") return String(value);
    if (!record(value)) return missing;

    const scored = value.scored ?? value.observed ?? value.count ?? value.numerator;
    const required = value.planned ?? value.required ?? value.total ?? value.expected ?? value.denominator;
    if (Number.isFinite(scored) && Number.isFinite(required)) return `${scored} / ${required}`;
    if (Number.isFinite(value.value)) return String(value.value);
    return missing;
  }

  function metricCoverageLabel(metric) {
    const { baseline_samples, candidate_samples, paired_cases } = metric;
    if ([baseline_samples, candidate_samples, paired_cases].every(Number.isFinite)) {
      return `Baseline ${baseline_samples} · Candidate ${candidate_samples} · ${paired_cases} ca ghép cặp`;
    }
    return coverageLabel(metric.coverage);
  }

  function caseChanged({ baseline, candidate }) {
    const snapshot = (row) => row && [scenarioStatus(row), row.violations ?? [], row.actual ?? null,
      list(row.attempts).map((attempt) => [rowStatus(attempt), attempt.failure_kind ?? null])];
    return JSON.stringify(snapshot(baseline)) !== JSON.stringify(snapshot(candidate));
  }

  function searchText(value) {
    return value.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "").replace(/đ/g, "d");
  }

  function filterCases(view, { metric = "", caseId = "", mode = "", status = "", changed = false } = {}) {
    const metricRow = view.metrics.find((row) => row.id === metric);
    const query = searchText(caseId.trim());
    return view.cases.filter((row) =>
      (!metricRow || metricRow.evidenceKeys.has(row.key)) &&
      (!query || searchText(`${row.case_id} ${row.candidate?.description ?? ""} ${row.baseline?.description ?? ""}`).includes(query)) &&
      (!mode || row.mode === mode) &&
      (!changed || caseChanged(row)) &&
      (!status || (status === "violation" ? hasViolation(row.candidate) : scenarioStatus(row.candidate) === status)),
    );
  }

  function traceReference(snapshot, attempt) {
    const id = attempt.trace_id;
    const indexed = typeof id === "string" && record(snapshot.traces) &&
      Object.hasOwn(snapshot.traces, id) ? snapshot.traces[id] : null;
    const ref = record(indexed) ? indexed : attempt.trace;
    const path = ref?.path ?? attempt.trace_path;
    const sha256 = ref?.sha256 ?? attempt.trace_sha256;
    return path || sha256 ? { id, path, sha256 } : null;
  }

  async function readTrace(bytes, sha256) {
    if (sha256 !== undefined && sha256 !== null) {
      if (typeof sha256 !== "string" || !/^[\da-f]{64}$/i.test(sha256)) {
        throw new Error("Mã SHA-256 của trace trong artifact không hợp lệ.");
      }
      if (!globalThis.crypto?.subtle) {
        throw new Error("Trình duyệt không hỗ trợ đối chiếu SHA-256 trong ngữ cảnh này.");
      }
      const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
      const actual = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
      if (actual !== sha256.toLowerCase()) {
        throw new Error("SHA-256 không khớp. Hãy chọn đúng tệp trace.");
      }
    }

    let trace;
    try {
      trace = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
    } catch {
      throw new Error("Tệp trace phải là JSON UTF-8 hợp lệ.");
    }
    const turns = new Map();
    for (const span of list(trace?.spans)) {
      const turn = span.turn_id ?? "";
      if (!turns.has(turn)) turns.set(turn, []);
      turns.get(turn).push(span);
    }
    const transcripts = new Map();
    if (typeof trace?.gold?.reference_text === "string") transcripts.set("speech", { expected: trace.gold.reference_text });
    for (const turn of list(trace?.gold?.turns)) {
      if (typeof turn.customer_reference === "string") transcripts.set(turn.id, { expected: turn.customer_reference });
    }
    for (const turn of list(trace?.observation?.turns)) {
      if (typeof turn.transcript === "string") {
        const id = typeof trace.gold?.reference_text === "string" ? "speech" : turn.turn_id;
        transcripts.set(id, { ...transcripts.get(id), actual: turn.transcript });
      }
    }
    return {
      verified: sha256 !== undefined && sha256 !== null,
      text: JSON.stringify(trace, null, 2),
      turns: [...turns],
      transcripts: [...transcripts],
      observed: list(trace?.observation?.turns),
      labels: list(trace?.gold?.turns),
      scores: list(trace?.observation?.turn_scores),
      outcome: trace?.observation?.outcome,
      mode: trace?.mode,
      usage: trace?.usage,
      cost: trace?.observation?.cost_breakdown,
    };
  }

  const metricTitles = {
    wer: "Tỷ lệ lỗi từ (WER)",
    response_latency_ms: "Độ trễ phản hồi (p95)",
    response_latency_p50_ms: "Độ trễ phản hồi (p50)",
    stt_latency_ms: "Độ trễ nhận dạng (p95)",
    stt_latency_p50_ms: "Độ trễ nhận dạng (p50)",
    booking_completion_time_ms: "Thời gian hoàn tất đặt xe (p95)",
    booking_completion_time_p50_ms: "Thời gian hoàn tất đặt xe (p50)",
    [costMetric]: "Chi phí mỗi yêu cầu thành công",
    booking_task_success_rate: "Tỷ lệ đặt xe thành công",
    provider_failure_rate: "Tỷ lệ lỗi provider",
    turn_detection: "Nhận diện lượt nói",
    transaction_error_rate: "Tỷ lệ lỗi giao dịch",
    tool_call_accuracy: "Độ chính xác gọi công cụ",
    final_slot_accuracy: "Độ đúng thông tin cuối",
    automation_rate: "Tỷ lệ tự xử lý",
  };
  const metricGroup = (id) => {
    if (id === costMetric) return "Chi phí";
    if (latencyMetrics.includes(id) || id === "wire_latency_ms" || id === "rpc_latency_ms") return "Hiệu năng";
    if (/^(wer|intent_accuracy|slot_accuracy|address_accuracy|turn_detection)/.test(id)) return "Thoại";
    if (/^(booking_|final_slot_|tool_call_|transaction_|scenario_)/.test(id)) return "Nghiệp vụ";
    return "Vận hành";
  };
  const metricName = ({ id, description }) => metricTitles[id] ?? description ?? id;

  function start() {
    const get = (id) => document.getElementById(id);
    const comparisonInput = get("comparison-input");
    const comparisonStatus = get("comparison-status");
    const results = get("results");
    const metricFilter = get("metric-filter");
    const caseFilter = get("case-filter");
    const modeFilter = get("mode-filter");
    const statusFilter = get("status-filter");
    const changedOnly = get("changed-only");
    const cases = get("case-rows");
    const caseTitle = get("case-title");
    const casePanels = get("case-panels");
    const traceTitle = get("trace-title");
    const traceInput = get("trace-input");
    const traceStatus = get("trace-status");
    const traceTurns = get("trace-turns");
    const traceRaw = get("trace-raw");
    const demo = globalThis.gsm08Demo;

    let view;
    let bundle;
    let localFiles = new Map();
    let activeCase;
    let activeTrace;
    let metricGroupFilter = "";
    let comparisonRequest = 0;
    let traceRequest = 0;

    function element(tag, value, className) {
      const node = document.createElement(tag);
      if (value !== undefined) node.textContent = value;
      if (className) node.className = className;
      return node;
    }

    function button(label, action, className = "text-button") {
      const node = element("button", label, className);
      node.type = "button";
      node.addEventListener("click", action);
      return node;
    }

    const statuses = {
      PASS: ["PASS", "good"],
      FAIL: ["FAIL", "bad"],
      INCONCLUSIVE: ["INCONCLUSIVE", "caution"],
      pass: ["Đạt", "good"],
      fail: ["Không đạt", "bad"],
      scored: ["Đã chấm", "neutral"],
      unscorable: ["Không chấm được", "caution"],
      not_run: ["Chưa chạy", "neutral"],
      completed: ["Hoàn tất", "good"],
      error: ["Lỗi thực thi", "caution"],
      unavailable: ["Không khả dụng", "caution"],
      violation: ["Vi phạm", "bad"],
    };

    function statusInfo(status) {
      return Object.hasOwn(statuses, status) ? statuses[status] : [status, "neutral"];
    }

    function statusBadge(status) {
      const [label, color] = statusInfo(status);
      return element("span", label, `badge ${color}`);
    }

    function caseBadges(row) {
      const badges = element("div", undefined, "badges");
      badges.append(statusBadge(scenarioStatus(row)));
      if (hasViolation(row)) badges.append(statusBadge("violation"));
      return badges;
    }

    function setStatus(node, message, error = false) {
      node.textContent = message;
      node.classList.toggle("error", error);
    }

    function setOptions(select, values, label, display = (value) => value) {
      select.replaceChildren(new Option(label, ""));
      for (const value of [...new Set(values)]) {
        select.append(new Option(display(value), value));
      }
    }

    function clearTrace() {
      activeTrace = undefined;
      traceRequest += 1;
      traceInput.value = "";
      get("trace-details").hidden = true;
      traceRaw.hidden = true;
      traceRaw.open = false;
      get("trace-output").textContent = "";
      traceTurns.replaceChildren();
      setStatus(traceStatus, "");
    }

    function addJSON(container, label, data) {
      if (data === undefined || data === null) return;
      const block = element("details", undefined, "json-detail");
      block.append(element("summary", label), element("pre", JSON.stringify(data, null, 2)));
      container.append(block);
    }

    async function showTrace(bytes, request) {
      const sha256 = activeTrace?.ref.sha256;
      try {
        const trace = await readTrace(await bytes, sha256);
        if (request !== traceRequest) return;
        setStatus(traceStatus, trace.verified ? "SHA-256 khớp." : "Trace không có SHA-256 để đối chiếu.");
        const focusTurn = activeTrace.turnId ?? trace.scores.find(row =>
          Object.values(row.checks ?? {}).includes(false) || row.wer > 0)?.turn_id;
        let selected;
        for (const [turn, transcript] of trace.transcripts) {
          const section = element("section", undefined, "transcript");
          if (turn === focusTurn) {
            selected = section;
            section.tabIndex = -1;
          }
          if (turn && turn !== "speech") section.append(element("h5", `Lượt ${turn}`));
          const grid = element("div", undefined, "two-columns");
          const aligned = typeof transcript.actual === "string" && typeof transcript.expected === "string"
            ? wordDiff(transcript.expected, transcript.actual) : null;
          for (const [key, heading] of [["expected", "Câu chuẩn"],
            ["actual", trace.mode === "transcript" ? "Transcript đưa vào agent" : "Nhận dạng thực tế"]]) {
            const column = element("div");
            const text = transcript[key];
            const content = element("p", text === "" ? "Không có lời nói" : text ?? missing);
            if (aligned && text) content.replaceChildren(...aligned[key === "expected" ? 0 : 1].map(token =>
              token.changed ? element("mark", token.text) : document.createTextNode(token.text)));
            column.append(element("h5", heading), content);
            grid.append(column);
          }
          section.append(grid);
          const score = trace.scores.find((row) => row.turn_id === turn);
          const observation = trace.observed.find((row) => row.turn_id === turn);
          const label = trace.labels.find((row) => row.id === turn);
          if (Number.isFinite(score?.wer)) section.append(element("p",
            `WER ${formatMetricValue(score.wer, "ratio")} · ${score.substitutions} thay · ${score.deletions} xóa · ${score.insertions} chèn / ${score.reference_words} từ chuẩn`));
          if (score?.expected_intent) section.append(element("p",
            `Intent kỳ vọng: ${score.expected_intent} · Thực tế: ${score.observed_intent ?? missing}`));
          if (score) addJSON(section, "Độ trễ (ms)", score.latency_ms);
          if (label) addJSON(section, "Nhãn kỳ vọng", label.expected);
          if (typeof observation?.reply === "string") section.append(element("p", `Agent: ${observation.reply}`));
          if (observation) {
            addJSON(section, "Tool và tham số", observation.tool_calls);
            addJSON(section, "Usage và chi phí", {usage: observation.usage ?? null,
              cost: observation.cost_breakdown ?? observation.estimated_cost_usd ?? null});
            addJSON(section, "Trạng thái và dữ liệu lượt", observation);
          }
          traceTurns.append(section);
        }
        for (const [turn, spans] of trace.turns) {
          const section = element("details", undefined, "trace-turn");
          section.open = true;
          section.append(element("summary", turn ? `Lượt ${turn}` : "Sự kiện ngoài lượt"));
          for (const span of spans) {
            const at = Number.isFinite(span.at_ms) ? ` · ${formatMetricValue(span.at_ms, "ms")}` : "";
            const elapsed = span.data?.end_ms - span.data?.start_ms;
            const duration = Number.isFinite(elapsed) && elapsed >= 0 ? ` · mất ${formatMetricValue(elapsed, "ms")}` : "";
            addJSON(section, `${span.stage ?? "Span"} · ${span.status ?? missing}${at}${duration}`, span);
          }
          traceTurns.append(section);
        }
        get("trace-output").textContent = trace.text;
        if (trace.outcome) addJSON(traceTurns, "Kết quả nghiệp vụ", trace.outcome);
        addJSON(traceTurns, "Usage của lần chạy", trace.usage);
        addJSON(traceTurns, "Chi phí của lần chạy", trace.cost);
        traceRaw.hidden = false;
        selected?.focus();
      } catch (error) {
        if (request === traceRequest) {
          setStatus(traceStatus, error.message, true);
          get("trace-file").hidden = false;
        }
      }
    }

    function selectTrace(side, label, ref, opener, turnId) {
      clearTrace();
      activeTrace = { ref, opener, turnId };
      traceTitle.textContent = `${sideLabels[side]} · Trace ${label}`;
      get("trace-reference").textContent = ref.path ?? ref.id ?? "";
      get("trace-details").hidden = false;
      const bundled = bundle?.traces?.[side];
      const text = bundled && ref.path && Object.hasOwn(bundled, ref.path) ? bundled[ref.path] : undefined;
      get("trace-file").hidden = typeof text === "string";
      traceTitle.focus();
      const file = localFiles.get(ref.path);
      if (file) {
        get("trace-file").hidden = true;
        void showTrace(file.arrayBuffer(), traceRequest);
      } else if (typeof text === "string") {
        setStatus(traceStatus, "Đang đối chiếu SHA-256…");
        void showTrace(new TextEncoder().encode(text), traceRequest);
      } else {
        setStatus(traceStatus, "Chọn tệp trace theo đường dẫn trên.");
      }
    }

    function renderCasePanel(pair, side) {
      const row = pair[side];
      const panel = element("section", undefined, "case-panel");
      const header = element("div", undefined, "case-panel-header");
      header.append(element("h4", sideLabels[side]), caseBadges(row));
      panel.append(header);
      if (!row) return panel;
      if (typeof row.reason === "string") panel.append(element("p", row.reason, "muted"));
      if (hasViolation(row)) {
        const violations = element("ul", undefined, "violations");
        for (const violation of row.violations) violations.append(element("li", violation));
        panel.append(violations);
      }

      const attempts = list(row.attempts);
      if (attempts.length) {
        const attemptList = element("ul", undefined, "attempts");
        for (const [index, attempt] of attempts.entries()) {
          const item = element("li");
          const label = attempt.attempt_id ?? String(index + 1);
          const ref = traceReference(view[side], attempt);
          const line = element("div", undefined, "attempt-line");
          line.append(element("span", `Lần ${index + 1}`), statusBadge(rowStatus(attempt)));
          item.append(line);
          if (typeof attempt.failure_kind === "string") item.append(element("p", attempt.failure_kind, "muted"));
          if (ref) {
            const traceButton = button("Xem trace", () => selectTrace(side, label, ref, traceButton));
            traceButton.setAttribute("aria-label", `Xem trace ${sideLabels[side]} ${label}`);
            line.append(traceButton);
          } else {
            item.append(element("p", "Thiếu trace", "muted"));
          }
          addJSON(item, "Kỳ vọng", attempt.expected);
          addJSON(item, "Thực tế", attempt.actual);
          addJSON(item, "Kết quả theo lượt", attempt.turns);
          attemptList.append(item);
        }
        panel.append(attemptList);
      } else {
        panel.append(element("p", "Chưa có lần thử.", "muted"));
      }
      addJSON(panel, "Kỳ vọng", row.expected);
      addJSON(panel, "Thực tế", row.actual);
      addJSON(panel, "Kết quả theo lượt", row.turns);
      return panel;
    }

    function pairDescription(pair) {
      return pair.candidate?.description ?? pair.baseline?.description ?? "";
    }

    function selectCase(pair, focus = false) {
      clearTrace();
      activeCase = pair?.key;
      get("case-empty").hidden = Boolean(pair);
      get("case-details").hidden = !pair;
      casePanels.replaceChildren();
      if (!pair) return;
      caseTitle.textContent = pair.case_id;
      get("case-description").textContent = [modeLabels[pair.mode] ?? pair.mode, pairDescription(pair)].filter(Boolean).join(" · ");
      casePanels.replaceChildren(...(view.single ? ["candidate"] : sides).map((side) => renderCasePanel(pair, side)));
      if (focus) caseTitle.focus();
    }

    function renderCases() {
      const filtered = filterCases(view, {
        metric: metricFilter.value, caseId: caseFilter.value, mode: modeFilter.value,
        status: statusFilter.value, changed: changedOnly.checked,
      });
      if (!filtered.some((row) => row.key === activeCase)) selectCase(filtered[0]);
      get("case-count").textContent = `${filtered.length} / ${view.cases.length} cặp ca và chế độ`;
      cases.replaceChildren();
      if (!filtered.length) {
        cases.append(element("li", "Không có ca phù hợp. Thử xóa bộ lọc.", "case-list-empty muted"));
        return;
      }
      for (const pair of filtered) {
        const item = element("li");
        const select = button(undefined, () => {
          selectCase(pair, true);
          for (const node of cases.querySelectorAll("button")) node.removeAttribute("aria-current");
          select.setAttribute("aria-current", "true");
        }, "case-select");
        select.setAttribute("aria-label", `Xem ca ${pair.case_id} (${pair.mode})`);
        if (activeCase === pair.key) select.setAttribute("aria-current", "true");
        const header = element("span", undefined, "case-item-head");
        header.append(element("strong", pair.case_id), element("span", modeLabels[pair.mode] ?? pair.mode));
        const states = element("span", undefined, "case-item-states");
        for (const side of sides) {
          const state = element("span");
          state.append(element("small", sideLabels[side]), statusBadge(scenarioStatus(pair[side])));
          states.append(state);
        }
        if (caseChanged(pair)) states.append(element("span", "Đổi kết quả/lần thử", "changed-label"));
        select.append(header, states);
        item.append(select);
        cases.append(item);
      }
    }

    function clearFilters() {
      metricFilter.value = "";
      caseFilter.value = "";
      modeFilter.value = "";
      statusFilter.value = "";
      changedOnly.checked = false;
    }

    function exploreMetric(metric) {
      clearFilters();
      metricFilter.value = metric.id;
      renderCases();
      get("cases-title").focus();
    }

    function deltaClass(metric) {
      if (!hasValue(metric.delta) || rawNumber(metric.delta) === 0) return "neutral";
      const increaseIsGood = /(^booking_task_success_rate$|accuracy|success_rate|^reliability$|^turn_detection$|^automation_rate$|^service_rate$|^scenario_pass_rate$)/.test(metric.id);
      const decreaseIsGood = /(^wer$|latency|_time|error|failure|violations|^cost_)/.test(metric.id);
      if (!increaseIsGood && !decreaseIsGood) return "neutral";
      return (rawNumber(metric.delta) > 0) === increaseIsGood ? "good" : "bad";
    }

    function renderMetricCard(metric, headingTag = "h3") {
      const card = element("article", undefined, "metric-card");
      card.append(element(headingTag, metricName(metric)));
      const value = element("div", undefined, "metric-value");
      value.append(element("strong", formatMetricValue(metric.candidate, metric.unit)),
        element("span", formatMetricValue(metric.delta, metric.unit, true), `delta ${deltaClass(metric)}`));
      card.append(value);

      const max = Math.max(metric.unit === "ratio" ? 1 : 0, ...sides.map((side) => rawNumber(metric[side]) || 0)) || 1;
      for (const side of sides) {
        const line = element("div", undefined, `meter-line ${side}`);
        const display = element("span", formatMetricValue(metric[side], metric.unit));
        if (hasValue(metric[side])) {
          const visual = element("meter");
          visual.max = max;
          visual.value = rawNumber(metric[side]);
          visual.setAttribute("aria-hidden", "true");
          line.append(element("span", sideLabels[side]), visual, display);
        } else {
          line.append(element("span", sideLabels[side]), element("span"), display);
        }
        card.append(line);
      }
      const explore = button("Xem ca", () => exploreMetric(metric), "metric-link");
      explore.setAttribute("aria-label", `Xem ca của ${metricName(metric)}`);
      explore.disabled = metric.evidenceKeys.size === 0;
      card.append(explore);
      return card;
    }

    function renderHighlights() {
      const ordered = ["wer", "booking_task_success_rate", "intent_accuracy", "final_slot_accuracy", "provider_failure_rate"];
      const available = view.metrics.filter((metric) => measured(metric) && metric.id !== costMetric && !latencyMetrics.includes(metric.id));
      const preferred = ordered.map((id) => available.find((metric) => metric.id === id)).filter(Boolean);
      const cards = [...new Set([...preferred, ...available])].slice(0, 4).map((metric) => renderMetricCard(metric));
      get("metric-highlights").replaceChildren(...cards);
      get("metric-highlights").hidden = !cards.length;
    }

    function renderMetricRow(metric, showCoverage) {
      const row = element("tr");
      const heading = element("th");
      heading.scope = "row";
      if (metric.evidenceKeys.size) heading.append(button(metricName(metric), () => exploreMetric(metric)));
      else heading.textContent = metricName(metric);
      if (showCoverage) heading.append(element("small", metric.id, "metric-id"));
      row.append(heading);
      for (const side of sides) {
        row.append(element("td", formatMetricValue(metric[side], metric.unit), hasValue(metric[side]) ? "number" : "muted"));
      }
      const delta = element("td");
      delta.append(element("span", formatMetricValue(metric.delta, metric.unit, true), `delta ${deltaClass(metric)}`));
      row.append(delta);
      if (showCoverage) row.append(element("td", metric.coverageLabel, "muted"));
      return row;
    }

    function renderCostAndPerformance() {
      const { cost, performance } = operationalMetrics(view.metrics);
      get("cost-card").replaceChildren(renderMetricCard(cost, "h4"));
      get("performance-rows").replaceChildren(...performance.map((metric) => renderMetricRow(metric, false)));
    }

    function renderMetricCategories() {
      const target = get("metric-categories");
      const groups = ["", ...new Set(view.metrics.map(({ id }) => metricGroup(id)))];
      target.replaceChildren(...groups.map((group) => {
        const item = button(group || "Tất cả", () => {
          metricGroupFilter = group;
          renderMetricCategories();
          renderMetrics();
          target.querySelector('[aria-pressed="true"]').focus();
        }, "segment");
        item.setAttribute("aria-pressed", String(metricGroupFilter === group));
        return item;
      }));
    }

    function renderMetrics() {
      const rows = get("metric-rows");
      const visible = view.metrics.filter((metric) =>
        (!metricGroupFilter || metricGroup(metric.id) === metricGroupFilter) && (!get("measured-only").checked || measured(metric)));
      rows.replaceChildren();
      if (!visible.length) {
        const cell = element("td", "Không có chỉ số phù hợp. Bỏ lọc chỉ số đã đo để xem thêm.", "muted");
        cell.colSpan = 5;
        rows.append(element("tr"));
        rows.lastChild.append(cell);
      }
      for (const metric of visible) rows.append(renderMetricRow(metric, true));
    }

    function renderComparison() {
      document.querySelector(".overview-band").hidden = Boolean(view.single);
      get("metrics").hidden = Boolean(view.single);
      const single = get("single-run");
      single.replaceChildren();
      single.hidden = !view.single;
      get("metrics-link").href = view.single ? "#single-run" : "#metrics";
      const performanceLink = document.querySelector('nav a[href="#cost-performance"]');
      performanceLink.hidden = Boolean(view.single);
      if (view.single) {
        single.append(element("h2", view.candidate.release.id), element("p",
          `${view.verdict.status} · ${view.candidate.sampleLabel} ca đã chấm · ${view.candidate.release.git_sha}`));
        for (const reason of view.verdict.reasons) single.append(element("p", reason));
        const table = element("table");
        for (const metric of view.metrics) {
          const tr = element("tr");
          const action = element("td");
          action.append(button("Xem ca", () => exploreMetric(metric)));
          tr.append(element("th", metricName(metric)), element("td", formatMetricValue(metric.candidate, metric.unit)),
            element("td", metric.reason || `${metric.sample_count} mẫu`), action);
          table.append(tr);
        }
        single.append(table);
      }
      const diagnostics = get("diagnostics");
      diagnostics.replaceChildren();
      if (view.regions.length) {
        diagnostics.append(element("h2", "Chênh lệch WER theo vùng"));
        for (const row of view.regions) diagnostics.append(element("p",
          `${row.region} · ${formatMetricValue(row.baseline, "ratio")} → ${formatMetricValue(row.candidate, "ratio")} · ${formatMetricValue(row.delta, "ratio", true)} · ${row.case_ids.length} clip ghép cặp`));
      }
      for (const side of view.single ? ["candidate"] : sides) {
        const data = view[side].diagnostics;
        if (!data) continue;
        diagnostics.append(element("h2", `STT và intent · ${view[side].release.id}`));
        if (data.paired_intent) addJSON(diagnostics, "Đối chiếu intent trên cùng trạng thái", data.paired_intent);
        if (data.voice_quality) {
          for (const [key, label] of [["address_resolution", "Độ đúng địa chỉ và lượt hỏi lại"],
            ["turn_detection", "Phát hiện lượt nói"], ["component_cost", "Chi phí theo thành phần"],
            ["component_latency", "Độ trễ theo thành phần"], ["corpus_wer", "WER theo điều kiện ghi âm"]]) {
            addJSON(diagnostics, label, data.voice_quality[key]);
          }
        }
        for (const row of [...list(data.wer_by_region), ...list(data.intent_by_mode)]) {
          const region = Object.hasOwn(row, "region");
          const details = element("details");
          const title = region ? `WER · ${row.region}` : `Intent · ${row.intent} · ${row.mode}`;
          details.append(element("summary", `${title} · ${formatMetricValue(region ? row.wer : row.accuracy, "ratio")} · ${row.scored}/${row.eligible} mẫu`));
          const refs = region ? row.case_ids.map(case_id => ({case_id})) : row.turn_refs;
          for (const ref of refs) {
            const pair = view.cases.find(p => p.case_id === ref.case_id && p.mode === (row.mode ?? "audio"));
            if (pair) {
              const link = button([ref.case_id, ref.turn_id].filter(Boolean).join(" · "), () => {
                selectCase(pair, true);
                const attempt = list(pair[side]?.attempts).find(item => ref.attempt_id
                  ? item.attempt_id === ref.attempt_id : item.status === "completed");
                const file = attempt && traceReference(view[side], attempt);
                if (file) selectTrace(side, attempt.attempt_id, file, link, ref.turn_id);
              });
              details.append(link);
            }
          }
          diagnostics.append(details);
        }
      }
      diagnostics.hidden = !diagnostics.childElementCount;
      get("verdict").replaceChildren(statusBadge(view.verdict.status));
      get("compatibility").hidden = view.comparable !== false;
      const reasonList = Array.isArray(view.verdict.reasons) ? view.verdict.reasons : [];
      const reasons = get("verdict-reasons");
      reasons.replaceChildren(...reasonList.map((reason) =>
        element("li", reason === fixtureReason
          ? "Dữ liệu giả lập dùng để kiểm tra harness." : typeof reason === "string" ? reason : JSON.stringify(reason))));
      reasons.hidden = !reasonList.length;
      const releases = get("releases");
      releases.replaceChildren();
      for (const side of sides) {
        const snapshot = view[side];
        const release = element("section", undefined, `release ${side}`);
        const role = element("p", sideLabels[side], "release-role");
        const sha = snapshot.release?.git_sha;
        const hash = element("code", typeof sha === "string" ? sha.slice(0, 8) : missing, "release-hash");
        if (typeof sha === "string") hash.title = sha;
        const id = element("div", undefined, "release-id");
        id.append(element("h3", snapshot.release?.id ?? missing), hash);
        release.append(role, id);
        const profile = snapshot.release?.provider_profile;
        const providers = element("div", undefined, "release-providers");
        for (const [field, name] of [["stt", "STT"], ["llm", "LLM"], ["tts", "TTS"], ["map", "Bản đồ"]]) {
          const provider = profile?.[`${field}_provider`];
          const model = profile?.[`${field}_model`];
          if (typeof provider === "string" && !provider.startsWith("sha256:")) {
            const title = typeof model === "string" && !model.startsWith("sha256:") ? `${provider} ${model}` : provider;
            providers.append(element("span", `${name} · ${title}`));
          }
        }
        if (providers.childElementCount) release.append(providers);
        const coverage = element("div", undefined, "release-coverage");
        coverage.append(element("span", "Ca đã chấm"), element("strong", snapshot.sampleLabel));
        release.append(coverage);
        const { scored, planned } = snapshot.sample ?? {};
        if (Number.isFinite(scored) && Number.isFinite(planned) && planned > 0) {
          const bar = element("meter");
          bar.max = planned;
          bar.value = scored;
          bar.setAttribute("aria-label", `${sideLabels[side]} có ${snapshot.sampleLabel} ca đã chấm`);
          release.append(bar);
        }
        releases.append(release);
      }

      const measuredCount = view.metrics.filter(measured).length;
      get("metric-summary").textContent = `${measuredCount} / ${view.metrics.length} chỉ số có dữ liệu`;
      get("metric-total").textContent = `(${view.metrics.length})`;
      metricGroupFilter = "";
      get("measured-only").checked = true;
      get("metric-details").open = false;
      setOptions(metricFilter, view.metrics.map((row) => row.id), "Tất cả chỉ số",
        (id) => metricName(view.metrics.find((row) => row.id === id)));
      setOptions(modeFilter, view.cases.map((row) => row.mode), "Tất cả chế độ", (id) => modeLabels[id] ?? id);
      const outcomes = view.cases.map((row) => scenarioStatus(row.candidate));
      if (view.cases.some((row) => hasViolation(row.candidate))) outcomes.push("violation");
      setOptions(statusFilter, outcomes, "Tất cả kết quả", (status) => statusInfo(status)[0]);
      clearFilters();
      selectCase(undefined);
      renderHighlights();
      renderCostAndPerformance();
      renderMetricCategories();
      renderMetrics();
      renderCases();
    }

    function openComparison(incoming, source, builtIn) {
      localFiles = new Map();
      view = incoming;
      bundle = builtIn;
      const badge = get("source-badge");
      const fixture = builtIn || (Array.isArray(view.verdict.reasons) && view.verdict.reasons.includes(fixtureReason));
      badge.hidden = !fixture;
      badge.textContent = builtIn?.profile === "seed" ? "Seed giả lập" : fixture ? "Dữ liệu giả lập" : "";
      renderComparison();
      results.hidden = false;
      setStatus(comparisonStatus, source);
      comparisonStatus.hidden = Boolean(builtIn);
    }

    function openDemo() {
      comparisonRequest += 1;
      try {
        openComparison(loadComparison(JSON.stringify(demo.comparison)), "", demo);
      } catch (error) {
        comparisonStatus.hidden = false;
        setStatus(comparisonStatus, error.message, true);
      }
    }

    comparisonInput.addEventListener("change", async () => {
      const file = comparisonInput.files[0];
      if (!file) return;
      const request = ++comparisonRequest;
      comparisonInput.value = "";
      comparisonStatus.hidden = false;
      setStatus(comparisonStatus, `Đang đọc ${file.name}…`);
      try {
        const incoming = loadComparison(await file.text());
        if (request === comparisonRequest) openComparison(incoming, file.name);
      } catch (error) {
        if (request === comparisonRequest) setStatus(comparisonStatus, error.message, true);
      }
    });

    get("run-folder").addEventListener("change", async (event) => {
      const files = [...event.target.files];
      event.target.value = "";
      const request = ++comparisonRequest;
      comparisonStatus.hidden = false;
      try {
        const report = files.find(file => file.webkitRelativePath.split("/").slice(1).join("/") === "evaluation.json");
        if (!report) throw new Error("Thư mục run cần chứa evaluation.json.");
        const incoming = loadComparison(await report.text());
        if (request !== comparisonRequest) return;
        openComparison(incoming, report.webkitRelativePath);
        localFiles = new Map(files.map(file => [file.webkitRelativePath.split("/").slice(1).join("/"), file]));
      } catch (error) {
        if (request === comparisonRequest) setStatus(comparisonStatus, error.message, true);
      }
    });

    traceInput.addEventListener("change", () => {
      const file = traceInput.files[0];
      if (!file || !activeTrace) return;
      traceInput.value = "";
      traceRaw.hidden = true;
      traceRaw.open = false;
      get("trace-output").textContent = "";
      traceTurns.replaceChildren();
      setStatus(traceStatus, `Đang đọc ${file.name}…`);
      void showTrace(file.arrayBuffer(), ++traceRequest);
    });

    for (const filter of [metricFilter, modeFilter, statusFilter, changedOnly]) filter.addEventListener("change", renderCases);
    caseFilter.addEventListener("input", renderCases);
    get("measured-only").addEventListener("change", renderMetrics);
    get("clear-filters").addEventListener("click", () => { clearFilters(); renderCases(); });
    get("close-trace").addEventListener("click", () => {
      const trigger = activeTrace?.opener;
      clearTrace();
      if (trigger?.isConnected) trigger.focus();
    });
    get("demo-button").hidden = !demo;
    if (demo?.profile === "smoke") get("demo-button").textContent = "Mở demo";
    get("demo-button").addEventListener("click", openDemo);
    if (demo) openDemo();
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { loadComparison, filterCases, formatMetricValue, operationalMetrics, traceReference, readTrace };
  }
  if (typeof document !== "undefined") start();
})();
