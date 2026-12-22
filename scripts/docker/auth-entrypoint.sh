#!/bin/sh
set -eu
if [ -f /data/auth/firebase-export-metadata.json ]; then
  set -- --import /data/auth
else
  set --
fi
exec firebase emulators:start --only auth --project demo-gsm08 --config /app/firebase.json \
  --export-on-exit /data/auth "$@"
