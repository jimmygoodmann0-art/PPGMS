#!/usr/bin/env bash
# Asks the live site to send one attendance report. Used by .github/workflows/attendance-reports.yml.
#
#   URL=https://... TOKEN=... ops/send_attendance_report.sh <session> [dry-run: true|false]
#
# A free Render service sleeps when idle and answers 502 while it starts, sometimes for several minutes. So this first waits until the
# site is awake, and only then asks for the report. Asking again is safe: the site never sends a person the same report twice.
set -u
SESSION="${1:?session}"; DRY="${2:-false}"
WAKE_SECONDS="${WAKE_SECONDS:-600}"; WAKE_EVERY="${WAKE_EVERY:-10}"; ATTEMPTS="${ATTEMPTS:-4}"; PAUSE="${PAUSE:-30}"
if [ -z "${URL:-}" ] || [ -z "${TOKEN:-}" ]; then echo "Set the PPGMS_URL and PPGMS_CRON_TOKEN repository secrets."; exit 1; fi
URL="${URL%/}"; [ "$DRY" = "true" ] || DRY=false
OUT="$(mktemp)"; trap 'rm -f "$OUT"' EXIT

wake() {
  local start=$SECONDS code
  while :; do
    code=$(curl -s -o /dev/null -m 60 -w '%{http_code}' "$URL/api/v1/health/live/") || true
    if [ "$code" = 200 ]; then echo "The site is awake (after $((SECONDS - start)) seconds)."; return 0; fi
    if [ $((SECONDS - start)) -ge "$WAKE_SECONDS" ]; then echo "The site did not wake up within $WAKE_SECONDS seconds (last answer: $code)."; return 1; fi
    echo "Waiting for the site to wake up (answer: $code)"; sleep "$WAKE_EVERY"
  done
}

for attempt in $(seq 1 "$ATTEMPTS"); do
  wake || exit 1
  code=$(curl -sS -m 180 -o "$OUT" -w '%{http_code}' -X POST -H "X-Cron-Token: $TOKEN" -H "Content-Type: application/json" \
         -d "{\"session\":\"$SESSION\",\"dry_run\":$DRY}" "$URL/api/v1/internal/attendance-reports/run/") || true
  case "$code" in
    200)
      cat "$OUT"; echo
      problems=$(grep -oE '"problems": *[0-9]+' "$OUT" | grep -oE '[0-9]+$' || true)
      if [ -z "$problems" ]; then echo "The site's answer was not understood."; exit 1; fi
      echo "problems: $problems"; [ "$problems" -eq 0 ]; exit ;;
    400) cat "$OUT"; echo; echo "The site refused the request."; exit 1 ;;
    404) echo "The site did not accept the token. PPGMS_CRON_TOKEN must be the same here and on Render."; exit 1 ;;
  esac
  echo "Attempt $attempt of $ATTEMPTS failed (answer: $code)."
  [ "$attempt" -lt "$ATTEMPTS" ] && sleep "$PAUSE"
done
echo "The report was not sent."; exit 1
