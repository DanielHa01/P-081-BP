"""Fill missing local Docker settings; never print or replace configured secrets."""

import os
import secrets
from pathlib import Path
from tempfile import NamedTemporaryFile


def read_values(path: Path) -> dict[str, str]:
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.strip().removeprefix("export ").partition("=")
            if separator and not key.startswith("#"):
                values[key.strip()] = value.split(" #", 1)[0].strip().strip("\"'")
    return values


def prepare_env(root: Path) -> list[str]:
    path = root / ".env"
    if not path.exists():
        path.write_text((root / ".env.example").read_text(encoding="utf-8-sig"), encoding="utf-8")
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            owner = root.stat()
            os.chown(path, owner.st_uid, owner.st_gid)
    path.chmod(0o600)
    values = read_values(path)
    browser_token = values.get("VITE_VIETMAP_TILEMAP_KEY") or read_values(root / "frontend/.env.local").get("VITE_VIETMAP_TILEMAP_KEY", "")
    defaults = {
        "GSM_RUNTIME_UID": str(root.stat().st_uid or 1000),
        "GSM_PG_PASSWORD": secrets.token_hex(24),
        "GSM_JWT_SECRET": secrets.token_hex(32),
        "GSM_SEED_CUSTOMER_EMAIL": "customer@example.test",
        "GSM_SEED_CUSTOMER_PASSWORD": secrets.token_urlsafe(24),
        "GSM_SEED_OPERATOR_EMAIL": "operator@example.test",
        "GSM_SEED_OPERATOR_PASSWORD": secrets.token_urlsafe(24),
        "VITE_VIETMAP_TILEMAP_KEY": browser_token,
    }
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    filled = []
    for key, value in defaults.items():
        if values.get(key) or not value:
            continue
        found = False
        for index, line in enumerate(lines):
            if line.strip().removeprefix("export ").partition("=")[0].strip() == key:
                lines[index] = f"{key}={value}"
                found = True
        if not found:
            lines.append(f"{key}={value}")
        filled.append(key)
    if filled:
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o600)
    return filled


def stage_usage(root: Path) -> None:
    staging = root / ".docker-local/usage"
    owner = root.stat()
    for directory in [staging.parent, staging, staging / "voice-booking"]:
        directory.mkdir(parents=True, exist_ok=True)
        # The host-private parent protects metadata; the mounted subtree must also
        # be readable when ADC requires a runtime UID different from its owner.
        directory.chmod(0o700 if directory == staging.parent else 0o755)
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            os.chown(directory, owner.st_uid, owner.st_gid)
    configured = read_values(root / ".env").get("GSM_VOICE_USAGE_DIR") or ".venv"
    native = Path(configured)
    if not native.is_absolute():
        native = root / native
    names = ("voice-booking/google-usage.jsonl", "nlu-trial-usage.jsonl", "deepseek-nlu-usage.jsonl")
    if configured != ".venv" and not native.exists():
        if not any((staging / name).is_file() for name in names):
            raise ValueError("Existing GSM_VOICE_USAGE_DIR is inaccessible; stage its usage ledgers in .docker-local/usage first.")
    for name in names:
        source = native / name
        target = staging / name
        if source.is_file():
            stream = NamedTemporaryFile(dir=target.parent, delete=False)
            temporary = Path(stream.name)
            try:
                with stream:
                    stream.write(source.read_bytes())
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, target)
            finally:
                temporary.unlink(missing_ok=True)
        if target.is_file():
            target.chmod(0o644)
            if hasattr(os, "geteuid") and os.geteuid() == 0:
                os.chown(target, owner.st_uid, owner.st_gid)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    filled = prepare_env(root)
    stage_usage(root)
    print("Local settings initialized: " + (", ".join(filled) or "already configured"))
    print("Existing nonempty settings preserved; no credentials displayed.")
    print("Supply VIETMAP_API_KEY, VITE_VIETMAP_TILEMAP_KEY, DEEPSEEK_API_KEY and Google project/ADC before starting.")
