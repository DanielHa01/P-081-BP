#!/usr/bin/env bash
# Run from an authorized SSM command with the destination's public certificate.
set -euo pipefail
umask 077
[[ $# = 1 ]]
cert=$1
stage=$(mktemp -d /run/gsm08-export.XXXXXXXX)
transfer=$(mktemp -d /var/tmp/gsm08-ciphertext.XXXXXXXX)
trap 'rm -rf -- "$stage" "$transfer"' EXIT
mkdir -m 0700 "$stage/payload" "$transfer/serve"
payload=$stage/payload
docker exec gsm08-pilot-postgres-1 pg_dump -U gsm08 -d gsm08 --format=custom >"$payload/postgres.dump"
test -s "$payload/postgres.dump"
docker exec -i gsm08-pilot-postgres-1 pg_restore --list <"$payload/postgres.dump" >"$payload/postgres.toc"
tar -C /srv/gsm08 -cf "$payload/frontend.tar" .
install -m 0600 /etc/gsm08/pilot.env /etc/gsm08/compose.voice.yml "$payload"
for spec in compose.pilot.yml compose.production.yml compose.ec2.yml; do
  install -m 0600 "/var/lib/gsm08/api-observability/$spec" "$payload"
done
image=ama2352/gsm08:api-e2e-3703601e72d9df26e7c8eb9fa905c9a826578d54
expected=sha256:b75322dc5116dbfa58c50baccf9c10f5fbfdb0d693af2a3c2be2824c213b53cd
test "$(docker image inspect --format '{{.Id}}' "$image")" = "$expected"
docker image save "$image" | gzip -1 > "$transfer/backend-image.tar.gz"
(
  cd "$payload"
  sha256sum postgres.dump postgres.toc frontend.tar pilot.env compose*.yml > SHA256SUMS
)
tar -C "$payload" -cf - . |
  openssl cms -encrypt -binary -aes-256-cbc -stream -outform DER -out "$transfer/serve/payload.cms" "$cert"
openssl cms -encrypt -binary -aes-256-cbc -stream -in "$transfer/backend-image.tar.gz" -outform DER -out "$transfer/serve/backend-image.cms" "$cert"
rm -- "$transfer/backend-image.tar.gz"
sha256sum "$transfer/serve/"*.cms
# The transfer endpoint serves ciphertext only and accepts loopback connections only.
timeout 900 python3 -m http.server 39143 --bind 127.0.0.1 --directory "$transfer/serve" || [[ $? = 124 ]]
