#!/usr/bin/env bash
# Offline smoke test, run from the repository root.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export HOME="$work" CATALOG_HOST=192.0.2.1 CATALOG_KNOWN_HOSTS=fixture
mkdir "$work/bin" "$work/public"
export PATH="$work/bin:$PATH"
cat > "$work/bin/ssh" <<'SH'
#!/usr/bin/env bash
set -eu
[[ "$*" == *StrictHostKeyChecking=yes* && "$*" == *catalog-sync@192.0.2.1* ]]
[[ $mode != disconnect ]] || exit 255
exec sh -c "${!#}"
SH
cat > "$work/bin/curl" <<'SH'
#!/bin/sh
case "$*" in *"POST http://127.0.0.1:15000/api/costs/refresh-base"*) ;; *) exit 2 ;; esac
case "$mode" in timeout) exit 28 ;; redirect) echo 302 ;; *) echo 204 ;; esac
SH
cat > "$work/bin/python3" <<'SH'
#!/bin/sh
set -eu
cmp - "$EXPORTER"
case "$mode" in partial) printf partial; exit 1 ;; empty) exit 0 ;; *) printf fresh ;; esac
SH
chmod +x "$work/bin/"*
export EXPORTER="$PWD/scripts/export-public-gateway-config.py"
site="$work/public/agentgateway.json"
printf old > "$site"
for mode in disconnect timeout redirect partial empty; do
  if mode=$mode bash scripts/sync-catalog.sh > "$work/result"; then exit 1; fi
  [[ ! -s $work/result && $(cat "$site") == old ]]
done
mode=ok bash scripts/sync-catalog.sh > "$work/result"
[[ $(cat "$site") == fresh ]]
cmp "$work/result" "$site"
[[ -z $(find "$work/public" -name '.catalog.*') ]]
