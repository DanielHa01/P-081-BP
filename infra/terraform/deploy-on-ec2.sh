set -euo pipefail
umask 077

backend_image="$1"
web_image="$2"
hostname="$3"
voice_enabled="$4"
export GSM_PILOT_ENV_FILE=/etc/gsm08/pilot.env
export GSM_RELEASE_ORIGIN="https://$hostname"
export GSM_RELEASE_IMAGE="$backend_image"

if [[ ! -s "$GSM_PILOT_ENV_FILE" || "$(stat -c '%u:%a' "$GSM_PILOT_ENV_FILE")" != 0:600 ]]; then
  echo "Create /etc/gsm08/pilot.env as root with mode 0600 before deploying." >&2
  exit 1
fi

repository_file=/etc/gsm08/dockerhub-repository
if [[ ! -s "$repository_file" || "$(stat -c '%u' "$repository_file")" != 0 ]]; then
  echo "Set the approved Docker Hub namespace/repository in $repository_file." >&2
  exit 1
fi
repository="$(<"$repository_file")"
if [[ "${backend_image%@*}" != "docker.io/$repository" || "${web_image%@*}" != "docker.io/$repository" ]]; then
  echo "Both images must come from the approved Docker Hub repository." >&2
  exit 1
fi

install -d -m 0700 /var/lib/gsm08
exec 9>/var/lib/gsm08/deploy.lock
flock -w 30 9

stage="$(mktemp -d /var/lib/gsm08/release.XXXXXX)"
web_container=""
cleanup() {
  if [[ -n "$web_container" ]]; then
    docker rm "$web_container" >/dev/null || true
  fi
  rm -rf -- "$stage"
}
trap cleanup EXIT

docker pull "$backend_image"
docker pull "$web_image"
web_container="$(docker create "$web_image")"
docker cp "$web_container:/release/." "$stage/"
cd "$stage"
test -s frontend/dist/index.html

compose_files=(-f compose.pilot.yml -f compose.production.yml -f compose.ec2.yml)
if [[ "$voice_enabled" == true ]]; then
  if [[ ! -s /etc/gsm08/compose.voice.yml ]]; then
    echo "Create /etc/gsm08/compose.voice.yml before deploying voice." >&2
    exit 1
  fi
  systemctl is-active --quiet gsm08-imds-guard.service
  iptables -w -t mangle -C FORWARD -d 169.254.169.254/32 -j GSM08-IMDS
  iptables -w -t mangle -C GSM08-IMDS -i br-gsm08-imds -s 172.29.250.2/32 -j RETURN
  iptables -w -t mangle -C GSM08-IMDS -j DROP
  compose_files+=(-f /etc/gsm08/compose.voice.yml)
fi

dc() {
  docker compose -p gsm08-pilot --env-file "$GSM_PILOT_ENV_FILE" "${compose_files[@]}" "$@"
}

cat >compose.ec2.yml <<'YAML'
services:
  api:
    restart: unless-stopped
    environment:
      FORWARDED_ALLOW_IPS: ${GSM_PROXY_IP:-127.0.0.1}
  postgres:
    restart: unless-stopped
  redis:
    restart: unless-stopped
YAML

dc config --services >/dev/null
dc up -d --wait --wait-timeout 180 postgres redis
GSM_PROXY_IP="$(
  docker inspect "$(dc ps -q postgres)" |
    python3 -c 'import json, sys; networks = json.load(sys.stdin)[0]["NetworkSettings"]["Networks"]; print(networks["gsm08-pilot_default"]["Gateway"])'
)"
if [[ ! "$GSM_PROXY_IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Could not determine the private Docker bridge gateway." >&2
  exit 1
fi
if [[ "$voice_enabled" == true ]]; then
  GSM_PROXY_IP="$GSM_PROXY_IP,172.29.250.1"
fi
export GSM_PROXY_IP
dc up -d --no-build --pull never --wait --wait-timeout 240 api
dc run --rm --no-deps -T --interactive=false migrate python -m src.gsm.db seed-pilot-catalog

curl -fsS --retry 4 --retry-delay 2 --max-time 10 \
  --resolve "$hostname:443:127.0.0.1" "$GSM_RELEASE_ORIGIN/ready" >/dev/null

web_root=/srv/gsm08
index_tmp="$web_root/.index-${web_image##*:}"
find frontend/dist -mindepth 1 -maxdepth 1 ! -name index.html -exec cp -a -t "$web_root/" -- {} +
install -m 0644 frontend/dist/index.html "$index_tmp"
mv -f -- "$index_tmp" "$web_root/index.html"
curl -fsS --max-time 10 --resolve "$hostname:443:127.0.0.1" "$GSM_RELEASE_ORIGIN/login" >/dev/null
echo "GSM-08 is serving $GSM_RELEASE_ORIGIN"
