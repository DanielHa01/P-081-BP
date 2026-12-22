import json
import re
import subprocess
import sys
from pathlib import Path

from .dataset import digest, read_json
from .evidence import ROOT, SCHEMA_VERSION, checksum, private_path, run_lock, validate_artifact, write_json
from .scoring import turn_scores

BROWSER_ACTIONS = {"CLICK_CONFIRM", "VOICE_BUTTON_CONFIRM", "DISCONNECT", "RECONNECT", "MANUAL_INPUT"}


def build_matches(expected, observed, browser):
    components = ("backend", "frontend") if browser else ("backend",)
    return isinstance(observed, dict) and all(
        component in expected and expected[component] == observed.get(component) for component in components
    )


def capability_gap(case, fixture, caps):
    if not isinstance(caps, dict) or not caps:
        return "mode unsupported"
    actions = {turn["action"]["kind"] for turn in case.get("turns", [])}
    actions -= set(caps.get("actions", []))
    fault_keys = {f"{fault['stage']}:{fault['effect']}" for fault in fixture.get("faults", [])}
    fault_keys -= set(caps.get("faults", []))
    measurements = set()
    if "reference_text" in case:
        measurements.add("speech")
    if case.get("primary_group") == "noise_only":
        measurements.add("turn_detection")
    missing = sorted(actions | fault_keys | (measurements - set(caps.get("measurements", []))))
    if fixture and not caps.get("fixtures"):
        missing.append("fixture setup")
    if fixture and "fixture_state" in caps:
        missing.extend(sorted(set(fixture.get("initial_state", {})) - set(caps["fixture_state"])))
    if fixture and caps.get("required_clock_mode") and fixture.get("initial_state", {}).get("clock_mode") != caps["required_clock_mode"]:
        missing.append(f"fixture clock mode {caps['required_clock_mode']}")
    return ", ".join(missing) if missing else None


def can_reserve(ledger, reserve, limits):
    return set(reserve) <= limits.keys() and all(
        sum(entry["reserve"].get(name, 0) for entry in ledger) + amount <= limits[name]
        for name, amount in reserve.items()
    )


def _limits(mapping):
    return isinstance(mapping, dict) and all(type(value) is int and value >= 0 for value in mapping.values())


def _validate_plan(plan, dataset, policy, release_id, git_sha):
    required = {"environment", "release", "harness", "partitions", "limits"}
    if not isinstance(plan, dict) or not required <= plan.keys():
        raise ValueError("QA plan requires environment, release, harness, partitions and limits")
    if not isinstance(plan["environment"], str) or not plan["environment"].strip():
        raise ValueError("QA plan requires an environment identifier")
    validate_artifact("identity", {key: plan[key] for key in ("release", "harness")})
    release = plan["release"]
    if (release["id"], release["git_sha"]) != (release_id, git_sha):
        raise ValueError("QA plan does not match the requested release ID and Git SHA")
    if any(component["git_sha"] != git_sha for component in release["builds"].values()):
        raise ValueError("Every product build must be tied to the release Git SHA")
    if not _limits(plan["limits"]):
        raise ValueError("QA plan limits must be nonnegative integer amounts")
    entries = []
    seen = set()
    cases = dataset.case_modes()
    if not isinstance(plan["partitions"], dict) or not plan["partitions"]:
        raise ValueError("QA plan requires a nonempty partitions object")
    for key, partition in plan["partitions"].items():
        if not re.fullmatch(r"[\w-]{1,96}", key, re.ASCII) or not isinstance(partition, list) or not partition:
            raise ValueError("Invalid QA partition")
        for row in partition:
            if not isinstance(row, dict) or not {"case_id", "mode", "reserve"} <= row.keys():
                raise ValueError("QA partition row requires case_id, mode and reserve")
            pair = (row["case_id"], row["mode"])
            if pair not in cases or pair in seen:
                raise ValueError(f"Unknown or duplicate planned case/mode: {pair}")
            reserve = row["reserve"]
            if not _limits(reserve) or reserve.get("attempts") != 1 or not set(reserve) <= plan["limits"].keys():
                raise ValueError(f"Invalid budget reservation for {pair}")
            retries = row.get("max_attempts", 1)
            if type(retries) is not int or retries <= 0:
                raise ValueError(f"Invalid max_attempts for {pair}")
            browser = row.get("browser", False) or any(
                turn["action"]["kind"] in BROWSER_ACTIONS for turn in cases[pair].get("turns", [])
            )
            entries.append({**row, "partition": key, "browser": bool(browser), "max_attempts": retries})
            seen.add(pair)
    for required in policy["required_cases"]:
        if (required["case_id"], required["mode"]) not in seen:
            raise ValueError(f"Policy case/mode is missing from the QA plan: {required}")
    return entries


class ProcessDriver:
    """Call an operator-selected QA integration. Dataset data is never executed as code."""

    treatment = "qa"

    def __init__(self, script, timeout):
        self.script = Path(script).resolve(strict=True)
        self.timeout = timeout

    def identity(self):
        process = subprocess.run(
            ["git", "-c", f"safe.directory={ROOT.as_posix()}", "rev-parse", "HEAD"],
            cwd=ROOT, capture_output=True, encoding="ascii", check=True,
        )
        package = Path(__file__).parent
        files = {path.name: digest(path) for path in sorted(package.iterdir())
                 if path.is_file() and path.suffix in {".py", ".json"}}
        if self.script.name in {"qa_journey.py", "qa_suite.py"}:
            for name in ("voice_replay.py", "trace_export.py"):
                files[f"voice/{name}"] = digest(package.parent / "voice" / name)
        return {"git_sha": process.stdout.strip(),
                "digest": checksum({"package": files, "driver": digest(self.script)})}

    def __call__(self, request):
        if self.script == Path(__file__).with_name("qa_suite.py").resolve():
            from .qa_suite import dispatch

            def invoke(name, payload):
                return ProcessDriver(self.script.with_name(f"qa_{name}.py"), self.timeout)(payload)

            return dispatch(request, invoke)
        result = subprocess.run(
            [sys.executable, str(self.script)], input=json.dumps(request), encoding="utf-8",
            capture_output=True, timeout=self.timeout, check=False,
        )
        if result.returncode:
            raise ValueError(f"QA driver exited with status {result.returncode}")
        response = json.loads(result.stdout)
        if not isinstance(response, dict):
            raise ValueError("QA driver must return a JSON object")
        return response


def _attempt(driver, request, entry, release, treatment):
    spans = []
    try:
        response = driver(request)
        runtime = response.get("runtime", {})
        provider_profile = response.get("provider_profile")
        verified = build_matches(release["builds"], runtime, entry["browser"])
        verified = verified and provider_profile == release["provider_profile"]
        observation = response.get("observation", {})
        spans = response.get("spans", [])
        details = {"runtime": runtime, "provider_profile": provider_profile}
        usage = response.get("usage", {})
        valid_usage = _limits(usage) and can_reserve([], usage, entry["reserve"])
        if treatment == "qa":
            valid_usage = valid_usage and usage.keys() == entry["reserve"].keys() and usage.get("attempts") == 1
        if not valid_usage:
            return (details, spans, observation, usage if _limits(usage) else {}, verified,
                    "error", "budget", "Driver usage is incomplete or exceeded its reservation")
        if not verified and treatment == "qa":
            return details, spans, observation, usage, False, "error", "provenance", "Attempt runtime mismatch"
        status = response.get("execution_status", "completed")
        failure = response.get("failure_kind")
        if treatment == "qa" and status == "completed" and (not spans or failure is not None):
            return details, spans, observation, usage, verified, "error", "harness", "Completed attempt lacks trace evidence"
        return details, spans, observation, usage, verified, status, failure, response.get("reason")
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        return {}, spans, {}, {}, False, "error", "harness", "QA driver failed or timed out"


def run_release(dataset, policy, plan, release_id, git_sha, batch, output, driver, partition=None):
    output = private_path(output)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", batch):
        raise ValueError("Invalid batch ID")
    entries = _validate_plan(plan, dataset, policy, release_id, git_sha)
    if partition is not None and partition not in plan["partitions"]:
        raise ValueError(f"Unknown partition: {partition}")
    release = plan["release"]
    treatment = driver.treatment
    conditions = plan.get("qa_conditions", {"class": "fixture"})
    if treatment == "qa":
        if (plan.get("batch") != batch or not plan.get("evidence_dir")
                or private_path(plan["evidence_dir"]) != output or not Path(plan["evidence_dir"]).is_absolute()):
            raise ValueError("Use the batch ID and absolute private evidence directory pinned in the approved QA plan")
        if not isinstance(plan.get("qa_conditions"), dict) or not conditions:
            raise ValueError("Approved QA plan must specify comparable QA conditions")
        if driver.identity() != plan["harness"]:
            raise ValueError("Running harness or driver does not match the identity pinned in the QA plan")
    cases = dataset.case_modes()
    run_id = checksum({"batch": batch, "plan": plan, "dataset": dataset.sha256, "policy": policy})[:24]
    metadata = {
        "run": {"id": run_id, "class": treatment, "batch": batch}, "release": release,
        "environment": plan["environment"], "qa_conditions_sha256": checksum(conditions),
        "harness": plan["harness"], "plan_sha256": checksum(plan),
        "dataset": {"version": dataset.manifest["dataset_version"], "description": dataset.manifest["description"],
                    "sha256": dataset.sha256},
        "policy": policy, "cases": [{**entry, "gold": cases[(entry["case_id"], entry["mode"])]} for entry in entries],
    }
    metadata_path = output / "run.json"
    ledger_path = output / "ledger.json"
    with run_lock(output):
        if metadata_path.exists() and read_json(metadata_path) != metadata:
            raise ValueError("Evidence directory is already bound to a different run")
        ledger = read_json(ledger_path) if ledger_path.exists() else []
        preflight = driver({"action": "preflight", "environment": plan["environment"], "qa_conditions": conditions})
        if treatment == "qa" and (preflight.get("environment") != plan["environment"]
                or not build_matches(release["builds"], preflight.get("runtime"), any(row["browser"] for row in entries))
                or preflight.get("provider_profile") != release["provider_profile"]):
            raise ValueError("Preflight QA environment, actual builds or provider profile do not match the approved plan")
        if treatment == "qa":
            dimensions = preflight.get("budget_dimensions")
            if (preflight.get("quota_enforced") is not True or preflight.get("qa_isolated") is not True
                    or preflight.get("qa_conditions") != conditions or not isinstance(dimensions, list)
                    or not all(isinstance(key, str) and key for key in dimensions)):
                raise ValueError("QA driver must attest isolation, comparable conditions and pre-call quota enforcement")
            required = {"attempts", *dimensions}
            if any(required != row["reserve"].keys() for row in entries):
                raise ValueError("Every QA reservation must specify all declared budget dimensions")
        write_json(metadata_path, metadata)
        gaps = {}
        for entry in entries:
            pair = (entry["case_id"], entry["mode"])
            case = cases[pair]
            fixture = dataset.fixtures.get(case.get("fixture_ref"), {})
            kind = "speech" if "reference_text" in case else "journey"
            capabilities = preflight.get("case_modes", {}).get(kind, preflight.get("modes", {})).get(pair[1])
            gap = capability_gap(case, fixture, capabilities)
            if gap is None and entry["browser"] and not capabilities.get("browser"):
                gap = "browser actions"
            if gap:
                gaps[f"{pair[0]}:{pair[1]}"] = f"Adapter missing: {gap}"
        write_json(output / "preflight.json", gaps)
        for entry in entries:
            case_id, mode = pair = (entry["case_id"], entry["mode"])
            if partition is not None and entry["partition"] != partition or f"{case_id}:{mode}" in gaps:
                continue
            case = cases[pair]
            previous = [row for row in ledger if (row["case_id"], row["mode"]) == pair]
            for index in range(len(previous), entry["max_attempts"]):
                if previous and previous[-1].get("execution_status") == "completed":
                    break
                reserve = entry["reserve"]
                if not can_reserve(ledger, reserve, plan["limits"]):
                    gaps[f"{case_id}:{mode}"] = "Approved run budget exhausted"
                    break
                attempt_id = f"a{len(ledger) + 1:06d}"
                record = {"case_id": case_id, "mode": mode, "attempt_id": attempt_id,
                          "partition": entry["partition"], "reserve": reserve}
                base_trace = {"schema_version": SCHEMA_VERSION, "artifact_type": "gsm08_release_trace",
                              "run_id": run_id, "case_id": case_id, "mode": mode, "attempt_id": attempt_id,
                              "partition": entry["partition"], "treatment": treatment, "gold": case}
                pending_path = output / "pending" / f"{attempt_id}.json"
                pending = {**base_trace, "execution_status": "error", "failure_kind": "harness",
                           "reason": "Interrupted before final driver evidence", "runtime": {}, "build_verified": False,
                           "observation": {}, "spans": [{"span_id": "harness-start", "turn_id": None, "stage": "harness",
                               "status": "observed", "at_ms": 0, "data": {"quota_reserved": True}}], "usage": {}}
                write_json(pending_path, pending)
                record["trace"] = {"path": pending_path.relative_to(output).as_posix(), "sha256": digest(pending_path)}
                ledger.append(record)
                previous.append(record)
                write_json(ledger_path, ledger)
                fixture = dataset.fixtures.get(case.get("fixture_ref"), {})
                audio_refs = {}
                turn_inputs = {}
                for label in case.get("turns", [case]):
                    source = dataset.speech[label["speech_case_id"]] if "speech_case_id" in label else label
                    turn_inputs[label.get("id", "speech")] = {
                        "text": label.get("customer_reference", source.get("reference_text")),
                        "audio_ref": source.get("audio_ref"),
                        "speech_segments_ms": source.get("speech_segments_ms", []),
                    }
                    if mode == "audio" and "audio_ref" in source:
                        ref = source["audio_ref"]
                        audio_refs[ref] = str(dataset.audio_paths[ref])
                request = {"action": "attempt", "run_id": run_id, "attempt_id": attempt_id, "mode": mode,
                           "case": case, "fixture": fixture, "audio": audio_refs, "turn_inputs": turn_inputs,
                           "reservation": reserve,
                           "browser": entry["browser"], "environment": plan["environment"], "index": index,
                           "qa_conditions": conditions, "release": release}
                runtime, spans, observation, usage, verified, status, failure, reason = _attempt(
                    driver, request, entry, release, treatment
                )
                if not spans:
                    spans = [{"span_id": "harness-status", "turn_id": None, "stage": "harness",
                              "status": "error" if status == "error" else "skipped", "at_ms": None,
                              "data": {"reason": reason}}]
                trace = {**base_trace, "execution_status": status, "failure_kind": failure,
                         "reason": reason, "runtime": runtime, "build_verified": verified,
                         "observation": observation, "spans": spans, "usage": usage}
                try:
                    validate_artifact("trace", trace)
                    if status == "completed":
                        trace["observation"]["turn_scores"] = turn_scores(case, mode, observation)
                    if len({span["span_id"] for span in spans}) != len(spans):
                        raise ValueError("Duplicate span ID")
                except (ValueError, TypeError, KeyError, AttributeError):
                    trace.update(execution_status="error", failure_kind="harness", reason="Invalid driver evidence",
                                 runtime={}, observation={}, usage={}, build_verified=False,
                                 spans=[{"span_id": "harness-status", "turn_id": None, "stage": "harness",
                                         "status": "error", "at_ms": None, "data": {"reason": "Invalid driver evidence"}}])
                trace_path = output / "traces" / f"{attempt_id}.json"
                write_json(trace_path, trace)
                record.update(trace={"path": trace_path.relative_to(output).as_posix(), "sha256": digest(trace_path)},
                              execution_status=trace["execution_status"])
                write_json(ledger_path, ledger)
                pending_path.unlink(missing_ok=True)
                if trace["failure_kind"] != "provider":
                    break
        write_json(output / "preflight.json", gaps)
    return output
