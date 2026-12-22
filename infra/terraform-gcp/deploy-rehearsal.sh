#!/usr/bin/env bash
# Run only on the isolated GCP target after restoring the AWS archive.
set -euo pipefail
umask 077
source_dir=/var/lib/gsm08-migration/restore
stage=/var/lib/gsm08-migration/synthetic
install -d -m 0700 "$stage" /srv/gsm08-rehearsal
cp "$source_dir"/compose.pilot.yml "$source_dir"/compose.production.yml "$stage/"
tar -xf "$source_dir/frontend.tar" -C /srv/gsm08-rehearsal
chmod 0755 /srv/gsm08-rehearsal
grep -q 'content="3703601e72d9df26e7c8eb9fa905c9a826578d54"' /srv/gsm08-rehearsal/index.html
python3 - "$source_dir/pilot.env" "$stage/rehearsal.env" <<'PY'
import re
import secrets
import sys
from pathlib import Path

allowed = re.compile(r"^(?:GOOGLE_(?:(?:STT|TTS)_[A-Z0-9_]+)|GSM_(?:SERVICE_REGION|SERVICE_BOUNDS|MAP_PROVIDER|NLU_[A-Z0-9_]+)|VIETMAP_API_KEY|DEEPSEEK_API_KEY|GROQ_API_KEY|TYPESAFE_API_KEY|OPENAI_API_KEY)$")
lines = [
    line for line in Path(sys.argv[1]).read_text().splitlines()
    if "=" in line and allowed.fullmatch(line.split("=", 1)[0])
]
lines += [
    f"GSM_JWT_SECRET={secrets.token_urlsafe(48)}",
    f"OTP_HMAC_SECRET={secrets.token_hex(32)}",
    f"GSM_PG_PASSWORD={secrets.token_hex(24)}",
    "GSM_PILOT_ENV_FILE=/var/lib/gsm08-migration/synthetic/rehearsal.env",
    "GSM_RELEASE_IMAGE=ama2352/gsm08:api-e2e-3703601e72d9df26e7c8eb9fa905c9a826578d54",
    "GSM_RELEASE_ORIGIN=https://g08va.duckdns.org",
    "SMTP_HOST=127.0.0.1",
    "SMTP_USER=probe@example.invalid",
    "SMTP_APP_PASSWORD=unused-synthetic-placeholder",
]
Path(sys.argv[2]).write_text("\n".join(lines) + "\n")
PY
cp "${1:?Pass the GCP Compose override}" "$stage/compose.gcp.yml"
cd "$stage"
compose=(docker compose -p gsm08-gcp-synthetic --env-file rehearsal.env -f compose.pilot.yml -f compose.production.yml -f compose.gcp.yml)
uid=$(docker run --rm --pull never --entrypoint id ama2352/gsm08:api-e2e-3703601e72d9df26e7c8eb9fa905c9a826578d54 -u)
install -d -m 0750 -o "$uid" /var/lib/gsm08-observability
for channel in operational diagnostic; do
  log="/var/lib/gsm08-observability/$channel.jsonl"
  if [[ ! -e "$log" ]]; then
    install -o "$uid" -m 0640 /dev/null "$log"
  fi
done
"${compose[@]}" up -d --wait postgres redis
"${compose[@]}" run --rm --no-deps --pull never migrate
"${compose[@]}" run --rm --no-deps --pull never migrate python -m src.gsm.db seed-pilot-catalog
"${compose[@]}" up -d --no-build --no-deps --pull never --wait api
curl --fail --silent http://127.0.0.1:8000/ready | jq '{status,release,capabilities}'
