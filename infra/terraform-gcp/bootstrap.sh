#!/usr/bin/env bash
set -euo pipefail
if [[ -f /etc/gsm08/bootstrap-ready ]]; then
  exit 0
fi
export DEBIAN_FRONTEND=noninteractive
apt-get -o DPkg::Lock::Timeout=120 update -q
apt-get -o DPkg::Lock::Timeout=120 install -qy docker.io docker-compose-v2 ca-certificates curl jq caddy
systemctl enable --now docker
systemctl disable --now caddy
install -d -m 0750 /etc/gsm08 /var/lib/gsm08-observability
docker network inspect gsm08-observability >/dev/null 2>&1 ||
  docker network create --subnet 172.29.251.0/29 --gateway 172.29.251.1 gsm08-observability
curl -fsSL --retry 3 https://dl.google.com/cloudagents/add-google-cloud-ops-agent-repo.sh -o /tmp/gsm08-ops-install.sh
bash /tmp/gsm08-ops-install.sh --also-install
cat >/etc/google-cloud-ops-agent/config.yaml <<'EOF'
logging:
  receivers:
    gsm08:
      type: files
      include_paths:
        - /var/lib/gsm08-observability/operational.jsonl
        - /var/lib/gsm08-observability/diagnostic.jsonl
  processors:
    gsm08_json:
      type: parse_json
  service:
    pipelines:
      gsm08:
        receivers: [gsm08]
        processors: [gsm08_json]
combined:
  receivers:
    otlp:
      type: otlp
      grpc_endpoint: 127.0.0.1:4317
      metrics_mode: googlecloudmonitoring
metrics:
  service:
    pipelines:
      otlp:
        receivers: [otlp]
traces:
  service:
    pipelines:
      otlp:
        receivers: [otlp]
EOF
systemctl restart google-cloud-ops-agent
touch /etc/gsm08/bootstrap-ready
printf '%s\n' 'gsm08 bootstrap complete'
