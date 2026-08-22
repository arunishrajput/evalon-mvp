#!/usr/bin/env bash
# Fast manual check for the auth + hackathon + criteria API, against whatever
# is running at $BASE_URL (defaults to the local Compose stack). Walks
# register -> login -> create hackathon -> set criteria -> join, printing the
# status code at each step. Safe to re-run: every account is unique per run.
#
#   ./scripts/smoke_api.sh
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000/api/v1}"
STAMP=$(date +%s)
ADMIN_EMAIL="smoke_admin_${STAMP}@evalon.dev"
PARTICIPANT_EMAIL="smoke_participant_${STAMP}@evalon.dev"
PASSWORD="smoketest123"

step() { printf '\n== %s ==\n' "$1"; }

req() {
  # req METHOD PATH [JSON_BODY] [TOKEN]
  local method="$1" path="$2" body="${3:-}" token="${4:-}"
  local args=(-sS -o /tmp/smoke_api_response.json -w '%{http_code}' -X "$method" "${BASE_URL}${path}")
  args+=(-H "Content-Type: application/json")
  [[ -n "$token" ]] && args+=(-H "Authorization: Bearer ${token}")
  [[ -n "$body" ]] && args+=(-d "$body")
  local code
  code=$(curl "${args[@]}")
  printf '%s %s -> %s\n' "$method" "$path" "$code"
  cat /tmp/smoke_api_response.json
  echo
}

json_field() { python3 -c "import json,sys; print(json.load(open('/tmp/smoke_api_response.json'))$1)"; }

step "register admin"
req POST /auth/register "{\"email\":\"${ADMIN_EMAIL}\",\"password\":\"${PASSWORD}\",\"role\":\"admin\"}"
ADMIN_TOKEN=$(json_field "['access_token']")

step "login admin"
req POST /auth/login "{\"email\":\"${ADMIN_EMAIL}\",\"password\":\"${PASSWORD}\"}"

step "create hackathon"
req POST /hackathons '{"title":"Smoke Test Hackathon"}' "$ADMIN_TOKEN"
HACKATHON_ID=$(json_field "['id']")

step "set criteria (weights sum to 1.0)"
req PUT "/hackathons/${HACKATHON_ID}/criteria" \
  '{"criteria":[{"name":"Code Quality","weight":0.4},{"name":"Innovation","weight":0.35},{"name":"Understanding","weight":0.25}]}' \
  "$ADMIN_TOKEN"

step "register participant"
req POST /auth/register "{\"email\":\"${PARTICIPANT_EMAIL}\",\"password\":\"${PASSWORD}\"}"
PARTICIPANT_TOKEN=$(json_field "['access_token']")

step "participant joins hackathon"
req POST "/hackathons/${HACKATHON_ID}/join" "" "$PARTICIPANT_TOKEN"

echo
echo "Smoke test complete."
