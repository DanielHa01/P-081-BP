from .evidence import SCHEMA_VERSION, checksum, validate_artifact
from .report import SCORER_VERSION, aggregate, policy_verdict, validate_report
from .scoring import METRICS


def _pair(row):
    return row["case_id"], row["mode"]


def compare_regions(baseline, candidate, comparable):
    def samples(report):
        groups = {}
        for row in report.get("diagnostics", {}).get("cases", []):
            if row["kind"] != "speech" or row["mode"] != "audio":
                continue
            region = row["conditions"].get("region") or "unknown"
            group = groups.setdefault(region, {})
            for turn in row["turns"]:
                if "wer" in turn:
                    group[row["case_id"]] = turn
        return groups

    left, right = samples(baseline), samples(candidate)
    rows = []
    for region in sorted(left.keys() | right.keys()):
        a, b = left.get(region, {}), right.get(region, {})
        cases = sorted(a.keys() & b.keys()) if comparable else []
        def wer(group):
            words = sum(group[key]["reference_words"] for key in cases)
            errors = sum(group[key][field] for key in cases for field in ("substitutions", "deletions", "insertions"))
            return errors / words if words else None
        before, after = wer(a), wer(b)
        rows.append({"region": region, "case_ids": cases, "baseline": before, "candidate": after,
                     "delta": after - before if cases else None})
    return rows


def compare_reports(baseline, candidate, policy):
    validate_report(baseline)
    validate_report(candidate)
    reasons = []
    for label, left, right in (
        ("Dataset fingerprint", baseline["dataset"]["sha256"], candidate["dataset"]["sha256"]),
        ("Scorer version", baseline["scorer_version"], candidate["scorer_version"]),
        ("QA environment", baseline["environment"], candidate["environment"]),
        ("QA conditions", baseline["qa_conditions_sha256"], candidate["qa_conditions_sha256"]),
        ("Harness build", baseline["harness"]["digest"], candidate["harness"]["digest"]),
        ("Publication mode", baseline["publication"], candidate["publication"]),
        ("Planned case/mode pairs", set(map(_pair, baseline["cases"])), set(map(_pair, candidate["cases"]))),
        ("Evidence class", baseline["run"]["class"], candidate["run"]["class"]),
    ):
        if left != right:
            reasons.append(f"{label} differs")
    if baseline["scorer_version"] != SCORER_VERSION or candidate["scorer_version"] != SCORER_VERSION:
        reasons.append("Scorer version is unavailable for paired aggregation")
    for artifact in (baseline, candidate):
        if artifact["policy"]["sha256"] != checksum(policy):
            reasons.append(f"Loaded policy differs from the policy pinned for {artifact['release']['id']}")
    left_profile, right_profile = (row["release"]["provider_profile"] for row in (baseline, candidate))
    profile_diff = {key for key in left_profile.keys() | right_profile.keys()
                    if key not in left_profile or key not in right_profile or left_profile[key] != right_profile[key]}
    if undeclared := profile_diff - set(policy["allowed_provider_changes"]):
        reasons.append(f"Undeclared provider profile differences: {', '.join(sorted(undeclared))}")
    comparable = not reasons
    metrics = {}
    for name in sorted(baseline["metrics"].keys() | candidate["metrics"].keys()):
        left, right = baseline["metrics"].get(name, {}), candidate["metrics"].get(name, {})
        metadata = right or left
        left_rows = {_pair(row): row["samples"] for row in left.get("contributions", [])}
        right_rows = {_pair(row): row["samples"] for row in right.get("contributions", [])}
        pairs = sorted(left_rows.keys() & right_rows.keys()) if comparable else []
        can_pair = name in METRICS and left.get("method") == right.get("method") and left.get("unit") == right.get("unit")
        if pairs and can_pair:
            left_samples = [sample for pair in pairs for sample in left_rows[pair]]
            right_samples = [sample for pair in pairs for sample in right_rows[pair]]
            kind = METRICS[name]["aggregation"]
            before, _, _ = aggregate(kind, left_samples)
            after, _, _ = aggregate(kind, right_samples)
            denominator = (len(left_samples), len(right_samples))
        else:
            pairs = []
            before, after = left.get("value"), right.get("value")
            denominator = (left.get("sample_count", 0), right.get("sample_count", 0))
        metrics[name] = {
            "baseline": before, "candidate": after,
            "delta": after - before if pairs and before is not None and after is not None else None,
            "unit": metadata["unit"], "description": metadata["description"], "paired_cases": len(pairs),
            "baseline_samples": denominator[0], "candidate_samples": denominator[1],
            "evidence": [{"case_id": case, "mode": mode} for case, mode in sorted(left_rows.keys() | right_rows.keys())],
        }
    verdict = policy_verdict(candidate["run"]["class"], candidate["cases"], candidate["metrics"], policy)
    if not comparable:
        verdict = {"status": "INCONCLUSIVE", "reasons": reasons}
    elif verdict["status"] == "PASS":
        required = {(row["case_id"], row["mode"]) for row in policy["required_cases"]}
        baseline_scored = {_pair(row) for row in baseline["cases"] if row["status"] == "scored"}
        missing_metrics = [name for name in sorted(set(policy["required_metrics"]) | policy["thresholds"].keys())
                           if metrics.get(name, {}).get("delta") is None]
        if required - baseline_scored or missing_metrics:
            verdict = {"status": "INCONCLUSIVE", "reasons": [
                *[f"Baseline case unscored: {case}/{mode}" for case, mode in sorted(required - baseline_scored)],
                *[f"Required metric has no paired comparison: {name}" for name in missing_metrics],
            ]}
    comparison = {"schema_version": SCHEMA_VERSION, "artifact_type": "gsm08_release_comparison",
                  "description": "Paired GSM-08 product release benchmark comparison", "metrics": metrics,
                  "comparable": comparable, "verdict": verdict}
    if "diagnostics" in baseline and "diagnostics" in candidate:
        comparison["regional_comparison"] = compare_regions(baseline, candidate, comparable)
    for label, report in (("baseline", baseline), ("candidate", candidate)):
        comparison[label] = {key: report[key] for key in ("release", "sample", "cases", "traces")}
        if "diagnostics" in report:
            comparison[label]["diagnostics"] = report["diagnostics"]
    validate_artifact("comparison", comparison)
    return comparison
