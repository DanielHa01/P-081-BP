#!/usr/bin/env bash
set -euo pipefail
cd "${1:?Supply the sealed backend image directory}"
grep '  backend-image\.cms$' source.sha256 | sha256sum -c -
openssl cms -decrypt -binary -inform DER -in backend-image.cms \
  -recip /run/gsm08-import/public.pem -inkey /run/gsm08-import/private.pem |
  gzip -d | docker load
image=ama2352/gsm08:api-e2e-3703601e72d9df26e7c8eb9fa905c9a826578d54
id=$(docker image inspect --format '{{.Id}}' "$image")
test "$id" = sha256:b75322dc5116dbfa58c50baccf9c10f5fbfdb0d693af2a3c2be2824c213b53cd
printf 'backend_image_id=%s\n' "$id"
