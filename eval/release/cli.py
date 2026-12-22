import argparse
import subprocess
import sys
import wave
from pathlib import Path

from .compare import compare_reports
from .dataset import load_dataset, read_json
from .demo import run_demo
from .evidence import load_policy, private_path, run_lock, write_json
from .report import build_report, validate_report
from .runner import ProcessDriver, run_release


def _inputs(parser):
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--audio-root", type=Path, help="Root directory of separately stored WAV files")


def _parser():
    parser = argparse.ArgumentParser(description="GSM-08 product release benchmark")
    commands = parser.add_subparsers(dest="command", required=True)
    _inputs(commands.add_parser("validate-dataset", help="Verify the dataset without invoking providers"))
    validate_report_args = commands.add_parser("validate-report", help="Check the report schema and evidence references")
    validate_report_args.add_argument("--input", type=Path, required=True)
    fingerprint = commands.add_parser("fingerprint", help="Identify the running harness and local QA driver")
    fingerprint.add_argument("--driver", type=Path, required=True)
    preflight = commands.add_parser("preflight", help="Read actual product identity and QA driver capabilities")
    preflight.add_argument("--driver", type=Path, required=True)
    preflight.add_argument("--environment", required=True)
    preflight.add_argument("--output", type=Path, required=True)
    plan = commands.add_parser("prepare-plan", help="Build a QA plan from validated inputs and explicit reservations")
    _inputs(plan)
    for name in ("preflight", "budget", "evidence-dir", "output"):
        plan.add_argument(f"--{name}", type=Path, required=True)
    plan.add_argument("--release", required=True)
    plan.add_argument("--batch", required=True)
    demo = commands.add_parser("demo", help="Build paired synthetic reports and full local viewer evidence")
    demo.add_argument("--output-dir", type=Path, required=True)
    demo.add_argument("--profile", choices=("smoke", "seed"), default="smoke", help="Use the detailed viewer dataset with seed")
    demo.add_argument("--viewer-assets", type=Path, help="Export the synthetic comparison and traces for offline viewing")
    run = commands.add_parser("run", help="Run the approved QA plan with a local driver")
    _inputs(run)
    for name in ("release", "git-sha", "batch"):
        run.add_argument(f"--{name}", required=True)
    for name in ("policy", "qa-plan", "driver", "output-dir"):
        run.add_argument(f"--{name}", type=Path, required=True)
    run.add_argument("--partition")
    run.add_argument("--attempt-timeout", type=int, default=180)
    run.add_argument("--allow-live", action="store_true", help="Acknowledge use of the approved QA integration")
    report = commands.add_parser("report", help="Rebuild a report from retained evidence")
    report.add_argument("--evidence-dir", type=Path, required=True)
    report.add_argument("--output", type=Path, required=True)
    report.add_argument("--shareable", action="store_true", help="Omit private case fields for release archives")
    compare = commands.add_parser("compare", help="Compare a baseline and candidate and return the release gate verdict")
    for name in ("baseline", "candidate", "policy", "output"):
        compare.add_argument(f"--{name}", type=Path, required=True)
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        if args.command == "validate-dataset":
            dataset = load_dataset(args.manifest, args.audio_root)
            print(f"{dataset.manifest['dataset_version']} {dataset.sha256} ({len(dataset.case_modes())} case/mode pairs)")
        elif args.command == "validate-report":
            validate_report(read_json(args.input))
            print(f"Valid report: {args.input}")
        elif args.command == "prepare-plan":
            dataset = load_dataset(args.manifest, args.audio_root)
            pre, budget = read_json(args.preflight), read_json(args.budget)
            plan = prepare_plan(dataset, pre, budget, args.release, args.batch, private_path(args.evidence_dir))
            write_json(private_path(args.output), plan)
            print(args.output)
        elif args.command == "preflight":
            driver = ProcessDriver(args.driver, 60)
            info = driver({"action": "preflight", "environment": args.environment})
            write_json(private_path(args.output), {**info, "harness": driver.identity()})
            print(args.output)
        elif args.command == "fingerprint":
            from .evidence import stable_bytes

            print(stable_bytes(ProcessDriver(args.driver, 1).identity()).decode().rstrip())
        elif args.command == "demo":
            output = private_path(args.output_dir)
            run_demo(output, args.viewer_assets, profile=args.profile)
            print(output / "comparison.json")
        elif args.command == "run":
            if not args.allow_live or args.attempt_timeout <= 0:
                raise ValueError("QA run requires --allow-live and a positive timeout")
            dataset = load_dataset(args.manifest, args.audio_root)
            root = run_release(dataset, load_policy(args.policy), read_json(args.qa_plan), args.release, args.git_sha,
                               args.batch, args.output_dir, ProcessDriver(args.driver, args.attempt_timeout), args.partition)
            with run_lock(root):
                write_json(root / "evaluation.json", build_report(root))
            print(root / "evaluation.json")
        elif args.command == "report":
            if not (args.evidence_dir / "run.json").is_file():
                raise ValueError("Evidence directory is missing run.json")
            output = args.output if args.shareable else private_path(args.output)
            with run_lock(args.evidence_dir):
                write_json(output, build_report(args.evidence_dir, shareable=args.shareable))
            print(output)
        else:
            baseline, candidate = read_json(args.baseline), read_json(args.candidate)
            output = args.output
            if any(item.get("publication") != "shareable" for item in (baseline, candidate)):
                output = private_path(output)
            comparison = compare_reports(baseline, candidate, load_policy(args.policy))
            write_json(output, comparison)
            print(comparison["verdict"]["status"])
            return {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 2}[comparison["verdict"]["status"]]
    except (OSError, ValueError, wave.Error, EOFError, subprocess.SubprocessError) as error:
        print(f"release eval: {error}", file=sys.stderr)
        return 2
    return 0


def prepare_plan(dataset, pre, budget, release_id, batch, evidence_dir):
    from .runner import _validate_plan

    if not isinstance(budget, dict) or not {"limits", "reservations"} <= budget.keys():
        raise ValueError("Budget needs limits and reservations by speech/audio, journey/audio or journey/transcript")
    partitions = {}
    for (case_id, mode), case in dataset.case_modes().items():
        kind = "speech" if "reference_text" in case else "journey"
        spec = budget["reservations"].get(f"{kind}/{mode}")
        if spec is None:
            continue
        row = {"case_id": case_id, "mode": mode, "reserve": spec}
        partitions.setdefault(f"{kind}-{mode}", []).append(row)
    if not partitions:
        raise ValueError("No budgeted modes match the dataset")
    release = {"id": release_id, "git_sha": pre["runtime"]["backend"]["git_sha"],
               "builds": pre["runtime"], "provider_profile": pre["provider_profile"]}
    plan = {"release": release, "batch": batch, "environment": pre["environment"],
            "harness": pre["harness"], "qa_conditions": pre["qa_conditions"],
            "evidence_dir": str(evidence_dir), "limits": budget["limits"], "partitions": partitions}
    _validate_plan(plan, dataset, {"required_cases": []}, release_id, release["git_sha"])
    dimensions = {"attempts", *pre["budget_dimensions"]}
    if set(budget["limits"]) != dimensions or any(set(row["reserve"]) != dimensions
            for rows in partitions.values() for row in rows):
        raise ValueError("Budget dimensions must match preflight")
    return plan
