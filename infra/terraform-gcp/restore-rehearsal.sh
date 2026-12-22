#!/usr/bin/env bash
set -euo pipefail
umask 077
incoming=${1:?Supply a directory containing the sealed archives and source SHA256SUMS}
cd "$incoming"
grep '  payload\.cms$' source.sha256 | sha256sum -c -
destination=/var/lib/gsm08-migration/restore
install -d -m 0700 "$destination"
openssl cms -decrypt -binary -inform DER -in payload.cms \
  -recip /run/gsm08-import/public.pem -inkey /run/gsm08-import/private.pem |
  tar -xf - -C "$destination"
(
  cd "$destination"
  sha256sum -c SHA256SUMS
)
postgres_image=postgres@sha256:ce81150802644ddfac1db4da9e63be6f2a3818aa6ee98a7a28838aeea65dc37a
docker volume create gsm08-migration-rehearsal-restore
docker run --detach --name gsm08-migration-restore --network none \
  -e POSTGRES_USER=gsm08 -e POSTGRES_DB=gsm08 -e POSTGRES_HOST_AUTH_METHOD=trust \
  -v gsm08-migration-rehearsal-restore:/var/lib/postgresql/data "$postgres_image" \
  -c listen_addresses=''
for i in {1..45}; do
  if docker exec gsm08-migration-restore pg_isready -U gsm08 -d gsm08 >/dev/null 2>&1; then break; fi
  sleep 2
done
docker exec -i gsm08-migration-restore pg_restore --exit-on-error --single-transaction -U gsm08 -d gsm08 <"$destination/postgres.dump"
docker exec -i gsm08-migration-restore psql -X -v ON_ERROR_STOP=1 -U gsm08 -d gsm08 <<'SQL'
SELECT current_setting('server_version') AS version, count(*) AS user_tables
FROM pg_stat_user_tables;
SELECT (SELECT count(*) FROM public.gsm_migrations) AS migration_rows,
       (SELECT count(*) FROM public.users) AS users,
       (SELECT count(*) FROM public.bookings) AS bookings,
       (SELECT count(*) FROM public.confirmation_requests) AS confirmations,
       (SELECT count(*) FROM public.idempotency_records) AS idempotency_records;
SELECT count(*) AS unvalidated_constraints
FROM pg_constraint WHERE connamespace = 'public'::regnamespace AND NOT convalidated;
SQL
docker stop gsm08-migration-restore >/dev/null
