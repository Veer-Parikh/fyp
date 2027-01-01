#!/usr/bin/env bash
# Runs every automated check. Independent parts run side by side. Needs Docker and Node.
#   scripts/check.sh          tests, types and both production images
#   scripts/check.sh stack    the same, then starts the stack and runs a real drill
set -uo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."
here=$(pwd -W 2>/dev/null || pwd)
out=$(mktemp -d)
trap 'rm -rf -- "${out:?}"' EXIT
failed=0

run() { docker run --rm --init -v "$here/backend:/srv/parallax" -v "$here/samples:/srv/samples:ro" -v "$here/sensor:/srv/sensor:ro" -w /srv/parallax -e PYTHONPATH=/srv/parallax parallax-dev "$@"; }
start() { name=$1; shift; ( "$@" >"$out/$name.log" 2>&1; echo $? >"$out/$name.code" ) & }
finish() {
  wait
  for code in "$out"/*.code; do
    name=$(basename "$code" .code)
    if [ "$(cat "$code")" = 0 ]; then echo "ok      $name"; else echo "FAILED  $name"; tail -n 30 "$out/$name.log"; failed=1; fi
  done
  rm -f -- "$out"/*.code
}

docker build -q --target dev -t parallax-dev backend >/dev/null || exit 1
# The archive is rebuilt when its sources are newer, so the tests never read an old one.
[ -f backend/archive.sqlite ] && [ -z "$(find backend/data backend/parallax/knowledge.py -maxdepth 1 -newer backend/archive.sqlite -type f)" ] || run python -m parallax.knowledge build data archive.sqlite || exit 1
[ -d frontend/node_modules ] || npm --prefix frontend ci --no-audit --no-fund || exit 1

for file in backend/tests/test_*.py; do start "backend $(basename "$file" .py)" run python -m pytest -q -p no:cacheprovider --tb=short "tests/$(basename "$file")"; done
start "frontend tests" npm --prefix frontend test
start "frontend types" npm --prefix frontend run types
start "compose file" docker compose --profile zap config --quiet
finish
start "production images" docker compose build
finish

if [ "${1:-}" = stack ]; then
  docker compose up -d --wait >/dev/null 2>&1 || { echo "FAILED  start"; docker compose logs --tail 60; exit 1; }
  start "live drill" python scripts/smoke.py "http://127.0.0.1:${PARALLAX_PORT:-3300}"
  finish
fi
exit $failed
