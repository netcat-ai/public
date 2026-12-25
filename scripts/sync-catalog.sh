#!/usr/bin/env bash
# Run on the Actions runner. Only the filtered snapshot goes to stdout.
set -euo pipefail
: "${CATALOG_HOST:?missing catalog host}" "${CATALOG_KNOWN_HOSTS:?missing SSH host pin}"
[[ $CATALOG_HOST =~ ^[0-9]+(\.[0-9]+){3}$ ]] || exit 2
umask 077
pins=$(mktemp)
trap 'rm -f "$pins"' EXIT
printf '%s\n' "$CATALOG_KNOWN_HOSTS" > "$pins"

# The remote command is fixed. Its stdin is the checked-out Python exporter,
# not a command fetched from the server. The login shell must be POSIX-compatible.
ssh -T -F /dev/null -o BatchMode=yes -o ConnectTimeout=15 \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$pins" \
  -o GlobalKnownHostsFile=/dev/null -o UpdateHostKeys=no \
  -o ClearAllForwardings=yes -o ForwardAgent=no \
  "catalog-sync@$CATALOG_HOST" '
    set -eu
    umask 077
    test "$(id -u)" != 0
    cd "$HOME/public"
    tmp=$(mktemp .catalog.XXXXXXXX)
    trap "rm -f -- $tmp" EXIT
    status=$(curl -q --noproxy "*" -fsS --connect-timeout 5 --max-time 120 \
      -o /dev/null -w "%{http_code}" -X POST http://127.0.0.1:15000/api/costs/refresh-base </dev/null)
    case "$status" in 2??) ;; *) exit 1 ;; esac
    NO_PROXY="*" no_proxy="*" python3 -I - --stdout > "$tmp"
    test -s "$tmp"
    chmod 0644 "$tmp"
    test ! -d agentgateway.json
    mv -f -- "$tmp" agentgateway.json
    cat agentgateway.json
  ' < scripts/export-public-gateway-config.py
