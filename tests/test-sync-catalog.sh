#!/usr/bin/env bash
# Offline tests from the repository root. No network or real sudo.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export PATH="$work:$PATH" PUBLISH_PUBLIC=/fixture/publish PUBLIC_SNAPSHOT=/fixture/public.json
cat > "$work/id" <<'EOF'
#!/bin/sh
test "$mode" != root || { echo root; exit; }
echo catalog-sync
EOF
cat > "$work/curl" <<'EOF'
#!/bin/sh
case "$*" in *'POST http://127.0.0.1:15000/api/costs/refresh-base') ;; *) exit 2 ;; esac
case "$mode" in timeout) exit 28 ;; redirect) echo 302 ;; *) echo 204 ;; esac
EOF
cat > "$work/sudo" <<'EOF'
#!/bin/sh
case "$*" in
  '-n -- /fixture/publish') test "$mode" != publish || exit 1; echo progress ;;
  '-n -- /usr/bin/cat /fixture/public.json')
    case "$mode" in
      partial) printf partial; exit 1 ;;
      empty) exit 0 ;;
      stale) echo '{"publishedAt":1,"resources":[{}]}' ;;
      *) printf '{"publishedAt":%s,"resources":[{}]}' "$(date +%s)" ;;
    esac ;;
  *) exit 2 ;;
esac
EOF
chmod +x "$work/"*
for mode in root timeout redirect publish partial empty stale; do
  if mode=$mode sh scripts/sync-catalog.sh > "$work/out" 2> "$work/err"; then exit 1; fi
  test ! -s "$work/out"
done
mode=ok sh scripts/sync-catalog.sh > "$work/out" 2> "$work/err"
grep -qx progress "$work/err"
python3 -c 'import json,sys; assert json.load(sys.stdin)["resources"] == [{}]' < "$work/out"
