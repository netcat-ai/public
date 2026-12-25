#!/bin/sh
# Sent on stdin by Actions. The restricted login checks this file's digest,
# supplies fixed site paths and runs it as the unprivileged sync user.
set -eu
umask 077
: "${PUBLISH_PUBLIC:?}" "${PUBLIC_SNAPSHOT:?}"
test "$(id -un)" = catalog-sync
started=$(date +%s)
code=$(curl -q --noproxy '*' -fsS --connect-timeout 5 --max-time 120 \
  -o /dev/null -w '%{http_code}' -X POST http://127.0.0.1:15000/api/costs/refresh-base </dev/null)
case "$code" in 2[0-9][0-9]) ;; *) exit 1 ;; esac
# Reuse the site's atomic, filtered export; never return a previous snapshot.
sudo -n -- "$PUBLISH_PUBLIC" </dev/null >&2
snapshot=$(sudo -n -- /usr/bin/cat "$PUBLIC_SNAPSHOT" </dev/null)
printf '%s' "$snapshot" | python3 -I -c '
import json, sys, time
s = json.load(sys.stdin)
t = s["publishedAt"]
if type(t) is not int or not int(sys.argv[1]) <= t <= int(time.time()) or not s["resources"]:
    sys.exit("stale or incomplete public snapshot")
' "$started"
printf '%s' "$snapshot"
