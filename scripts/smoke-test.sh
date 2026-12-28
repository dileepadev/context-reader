#!/usr/bin/env bash
# Checks a running stack from the outside: ENV_FILE=demo.env docker compose up --build --wait
#
# Uploads a small document, asks about it, restarts the backend and asks again. The document
# stays in the stack; `docker compose down --volumes` removes it with everything else.
set -euo pipefail
cd "$(dirname "$0")/.."

API=http://localhost:8000
WEB=http://localhost:3000

step() { printf '• %s\n' "$1"; }
fail() { printf '✗ %s\n' "$1" >&2; exit 1; }

ask() {
  curl -fsS --max-time 60 --get "$API/chat" --data-urlencode "query=When does the smoke test canteen open?"
}

check_answer() {
  local answer
  answer=$(ask)
  grep -q '^event: done' <<<"$answer" || fail "The answer didn't finish: $answer"
  grep -q '"citations": \[[0-9]' <<<"$answer" || fail "The answer cites no source: $answer"
}

step "The API and everything it depends on is healthy"
curl -fsS "$API/health" || fail "See the message above, or: docker compose logs backend"
echo

step "The web app loads and may only talk to the API"
headers=$(curl -fsSI "$WEB")
grep -qi "content-security-policy:.*connect-src 'self' $API" <<<"$headers" || fail "$headers"

step "A document can be uploaded"
file=$(mktemp --suffix=.txt)
trap 'rm -f "$file"' EXIT
echo "The smoke test canteen opens at seven and closes at three." >"$file"
curl -fsS -o /dev/null -F "file=@$file;filename=smoke-test.txt" "$API/upload"

step "It can be asked about"
check_answer

step "It is still there after a restart"
docker compose restart backend >/dev/null 2>&1
curl -fsS --retry 30 --retry-delay 1 --retry-all-errors -o /dev/null "$API/health/live" 2>/dev/null ||
  fail "The backend didn't come back"
check_answer

step "Nothing runs as root"
for service in backend frontend; do
  [ "$(docker compose exec -T "$service" id -u)" != 0 ] || fail "$service runs as root"
done

echo "✓ All good"
