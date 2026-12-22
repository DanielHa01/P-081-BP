"""Scan tracked files for hardcoded PII and secrets, risky tracked files, and raw-input logging.

    python privacy/pii_scan.py              # print findings as JSON lines
    python privacy/pii_scan.py --summary    # counts only

Only files tracked by git are scanned (git ls-files), so local .env files and caches are out of
scope by design. Matches are printed masked: the scanner never re-publishes a secret it finds.
PII detection reuses src/agents/pii.py, the same rules that mask text before the LLM.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agents.pii import PiiMask  # noqa: E402

SECRET_PATTERNS = {
    "GROQ_KEY": re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    "OPENAI_STYLE_KEY": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "GOOGLE_API_KEY": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "AWS_ACCESS_KEY": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GITHUB_TOKEN": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "PRIVATE_KEY": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "ASSIGNED_SECRET": re.compile(
        r"""(?i)\b(?:api[_-]?key|secret|token|password|passwd)\b["']?\s*[:=]\s*["']([^"'\s$<>{}]{12,})["']"""),
}
PLACEHOLDER_SECRET = re.compile(r"(?i)(example|placeholder|changeme|dummy|fake|test|sample|synthetic|your[_-]|xxx|redacted|\*\*\*)")
SAFE_EMAIL_DOMAINS = re.compile(r"(?i)@(?:[\w-]+\.)*(?:example\.(?:com|org|net|vn)|invalid|test|local|localhost)$"
                                r"|@users\.noreply\.github\.com$|^noreply@|^git@github\.com$")
RISKY_FILES = re.compile(r"(?i)(^|/)(\.env(\.[\w-]+)?|[\w.-]*credentials?[\w.-]*\.json|[\w.-]*service[-_]account[\w.-]*\.json"
                         r"|[\w.-]+\.(pem|key|p12|pfx|jks|keystore|sqlite3?|db|dump|bak))$")
ALLOWED_RISKY = re.compile(r"(?i)\.env\.example$|\.env\.[\w-]*example$")
RECORDED_MEDIA = re.compile(r"(?i)\.(wav|mp3|m4a|ogg|flac|webm|mkv|mp4|mov)$")
SKIP = re.compile(r"(?i)(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|.*\.min\.js|.*\.map)$"
                  r"|\.(png|jpe?g|gif|webp|ico|pdf|pptx|xlsx|docx|woff2?|ttf|otf|zip|gz|wav|mp3|m4a|ogg|flac|webm|mkv|mp4|mov)$")
LOG_CALL = re.compile(r"\b(?:print|log(?:ger)?\.(?:debug|info|warning|error|exception|critical)|logging\.\w+|console\.(?:log|info|warn|error))\s*\(")
RAW_INPUT = re.compile(r"\b(transcript|utterance|raw_input|user_input|password|otp|email|phone|query|text)\b", re.IGNORECASE)
# Sample paths that must never be committable; checked with `git check-ignore`.
REQUIRED_IGNORES = (".env", "frontend/.env.local", ".venv/cache", "certs/server.pem", "certs/server.key",
                    "credentials.json", "gcp-service-account.json", "keys/client.p12")
# Reviewed by hand on 27/11/2026. Findings that match stay in the output as REVIEWED, with the reason.
REVIEWED_VALUES = {
    "your@vinuni.edu.vn": "Chuỗi hướng dẫn cấu hình git, không phải địa chỉ thật",
    "demo@yourapp.com": "Ví dụ trong giáo trình",
    "attacker@evil.com": "Dữ liệu tấn công giả trong test guardrail",
}
REVIEWED_PATHS = {
    "tests/test_pii_masking.py": "Mẫu PII giả dùng để kiểm lớp mask",
    "privacy/README.md": "Ví dụ minh họa lớp mask",
    "tests/test_agents/test_guardrails.py": "Key giả dùng để kiểm guardrail của template",
    "docs/guide/": "Giáo trình AI20K: ví dụ code có key mẫu `sk-abc123...`",
    "docs/guide/chapter-11.md": "Giáo trình: ví dụ regex số điện thoại",
    "src/agents/pii.py": "Ví dụ định dạng trong comment của lớp mask",
    "privacy/pii_scan_report.md": "Báo cáo trích các số cần đổi để chủ code tìm được",
    "tests/test_voice_audit_log.py": "Số giả để kiểm audit log không chứa lời nói",
}


def tracked_files():
    output = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [name for name in output.decode("utf-8").split("\0") if name]


def masked(value):
    value = value.strip()
    return value[:4] + "…" + value[-2:] if len(value) > 8 else value[:2] + "…"


EMULATOR_RANGE = re.compile(r"^0900000\d{3}$")


def reviewed_value(value):
    if value is None:
        return None
    digits = re.sub(r"\D", "", value)
    national = "0" + digits[2:] if digits.startswith("84") else digits
    if EMULATOR_RANGE.match(national):
        return "Dải số thử 0900000xxx của Firebase Auth emulator"
    return REVIEWED_VALUES.get(value)


def finding(kind, severity, path, line=None, detail="", value=None):
    reason = reviewed_value(value) or next(
        (why for prefix, why in REVIEWED_PATHS.items() if path == prefix or (prefix.endswith("/") and path.startswith(prefix))),
        None) if kind.startswith(("PII_", "ASSIGNED_SECRET", "OPENAI_STYLE_KEY")) else None
    return {"kind": kind, "severity": "REVIEWED" if reason else severity, "path": path, "line": line,
            "detail": detail, "reviewed": reason}


def scan_text(path, text):
    findings = []
    for number, line in enumerate(text.splitlines(), 1):
        for kind, pattern in SECRET_PATTERNS.items():
            for match in pattern.finditer(line):
                value = match.group(1) if match.groups() else match.group()
                if kind == "ASSIGNED_SECRET" and PLACEHOLDER_SECRET.search(value):
                    continue
                findings.append(finding(kind, "HIGH", path, number, masked(value), value))
        mask = PiiMask()
        mask.text(line)
        for value, token in mask._placeholders.items():  # noqa: SLF001 — scanner reads the same detector the runtime uses
            kind = token.strip("<>").rsplit("_", 1)[0]
            if kind == "EMAIL" and SAFE_EMAIL_DOMAINS.search(value):
                continue
            severity = "HIGH" if kind in {"ID", "CARD"} else "MED"
            findings.append(finding(f"PII_{kind}", severity, path, number, masked(value), value))
        if path.endswith((".py", ".ts", ".tsx", ".js")) and LOG_CALL.search(line) and RAW_INPUT.search(line):
            findings.append(finding("LOGS_USER_INPUT", "LOW", path, number, line.strip()[:120]))
    return findings


def scan():
    findings = []
    files = tracked_files()
    for path in files:
        if RISKY_FILES.search(path) and not ALLOWED_RISKY.search(path):
            findings.append(finding("TRACKED_SECRET_FILE", "HIGH", path))
        if RECORDED_MEDIA.search(path):
            findings.append(finding("TRACKED_RECORDING", "MED", path, detail="recorded voice or screen capture"))
        if SKIP.search(path):
            continue
        try:
            text = (ROOT / path).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        findings += scan_text(path, text)
    for sample in REQUIRED_IGNORES:
        if subprocess.run(["git", "check-ignore", "-q", "--no-index", sample], cwd=ROOT).returncode != 0:
            findings.append(finding("GITIGNORE_MISSING", "MED", ".gitignore", detail=sample))
    return files, findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args(argv)
    files, findings = scan()
    if args.summary:
        counts = Counter((item["severity"], item["kind"]) for item in findings)
        print(f"{len(files)} tracked files, {len(findings)} findings")
        for (severity, kind), count in sorted(counts.items()):
            print(f"  {severity:<4} {kind:<20} {count}")
    else:
        for item in findings:
            print(json.dumps(item, ensure_ascii=False))
    return 1 if any(item["severity"] == "HIGH" for item in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
