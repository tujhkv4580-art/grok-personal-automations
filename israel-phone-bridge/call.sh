#!/usr/bin/env bash
# Usage: call.sh <E.164 number> <instructions-file> [--confirm] [--dry-run] [--voice ara] [--style custom|support|restaurant-book] [--max-min 10]
# Without --confirm or --dry-run NOTHING is dialed (safety guard). Never prints secrets.
set -euo pipefail
BASE="$(cd "$(dirname "$0")" && pwd)"
RUN="$BASE/run"; mkdir -p "$RUN" "$BASE/calls"; chmod 700 "$RUN"
PORT="${PORT:-3000}"
NUM="${1:-}"; INSTR="${2:-}"; shift $(( $# >= 2 ? 2 : $# )) || true
CONFIRM=0; DRY=0; VOICE=""; STYLE="custom"; MAXMIN=10
while [ $# -gt 0 ]; do case "$1" in
  --confirm) CONFIRM=1;; --dry-run) DRY=1;;
  --voice) VOICE="$2"; shift;; --style) STYLE="$2"; shift;; --max-min) MAXMIN="$2"; shift;;
  *) echo "unknown flag $1" >&2; exit 2;; esac; shift; done
[[ "$NUM" =~ ^\+[1-9][0-9]{7,14}$ ]] || { echo "usage: call.sh <E.164-number> instructions.txt [--confirm|--dry-run]" >&2; exit 2; }
[ -f "$INSTR" ] || { echo "instructions file not found" >&2; exit 2; }
[ $CONFIRM = 1 ] || [ $DRY = 1 ] || { echo "Refusing to dial without --confirm (or use --dry-run)." >&2; exit 3; }

CALLER_NAME="${CALLER_NAME:-the account holder}"
AGENT_NAME="${AGENT_NAME:-an AI assistant}"

# ---- WORKER MODE (preferred): anomalyco/phonecall on Cloudflare Workers + xAI SIP. Used when configured. ----
PC="node $BASE/src/anomaly/cli/phonecall.mjs"
if [ -n "${PHONECALL_URL:-}" ] || [ -f "$HOME/.config/phonecall/config.json" ]; then
  HE="LANGUAGE: The person you call speaks Hebrew. Speak natural, polite Israeli Hebrew from your first word, unless they switch language. Short sentences. Say at the start, in Hebrew, that you are an AI assistant calling for ${CALLER_NAME}. Never claim to be human. Never agree to payments or give ID/card/bank details; anything not covered in the goal -> ask via request_input."
  BF="$(mktemp "$RUN/brief.XXXXXX")"; { echo "$HE"; echo; cat "$INSTR"; } > "$BF"
  if [ $DRY = 1 ]; then echo "[dry-run][worker] would call ${NUM:0:5}****${NUM: -3}, brief $(wc -c <"$BF") bytes. NOT dialed." >&2; rm -f "$BF"; exit 0; fi
  JOB=$($PC call "$NUM" --brief-file "$BF" --for "$CALLER_NAME" --as "$AGENT_NAME" ${VOICE:+--voice "$VOICE"} --max-minutes "$MAXMIN" | jq -r .job_id); rm -f "$BF"
  echo "[worker] job $JOB" >&2
  while :; do
    R=$($PC watch "$JOB" 2>>"$RUN/watch.log")
    T=$(echo "$R" | jq -r .type)
    if [ "$T" = input_request ]; then echo "$R"; echo "[worker] agent asks a question; answer with: node $BASE/src/anomaly/cli/phonecall.mjs reply $JOB <qid> \"...\" then: node '$BASE/src/anomaly/cli/phonecall.mjs' watch $JOB" >&2; exit 10; fi
    [ "$T" = done ] && break
  done
  OUT="$BASE/calls/$(date +%Y%m%d-%H%M%S)_${NUM: -4}"
  $PC transcript "$JOB" > "$OUT.txt"; echo "$R" | jq . > "$OUT.report.json"; chmod 600 "$OUT".*
  echo "$R" | jq -c '{job_id: .job_id, summary: .report.summary, transcript: "'"$OUT.txt"'"}'; exit 0
fi

# load secrets: env vars win, else $BASE/.env (chmod 600)
[ -f "$BASE/.env" ] && { set -a; . "$BASE/.env"; set +a; }
MISSING=""
for v in TWILIO_ACCOUNT_SID TWILIO_AUTH_TOKEN TWILIO_PHONE_NUMBER XAI_API_KEY; do [ -n "${!v:-}" ] || MISSING="$MISSING $v"; done
if [ -n "$MISSING" ] && [ $DRY = 0 ]; then echo "Missing secrets (unset):$MISSING" >&2; exit 4; fi
[ -n "$MISSING" ] && echo "[dry-run] unset secrets:$MISSING (server will use placeholders)" >&2

# bridge operator key (generated once, never committed)
[ -f "$BASE/.bridge_key" ] || { umask 077; head -c 24 /dev/urandom | base64 | tr -d '/+=\n' > "$BASE/.bridge_key"; }
BRIDGE_API_KEY="$(cat "$BASE/.bridge_key")"

healthy() { curl -fs -m 3 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; }
host_of() { grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$RUN/tunnel.log" 2>/dev/null | tail -1 | sed 's#https://##'; }

ensure_up() {
  if healthy && pgrep -f "$BASE/cloudflared tunnel" >/dev/null && [ -n "$(host_of)" ] \
     && [ "$(curl -fs "http://127.0.0.1:$PORT/health" | jq -r .publicHost)" = "$(host_of)" ]; then return; fi
  pkill -f "$BASE/src/jeff/src/server.js" 2>/dev/null || true
  pkill -f "$BASE/cloudflared tunnel" 2>/dev/null || true
  sleep 1; : > "$RUN/tunnel.log"
  # quick tunnels are rate-limited (HTTP 429) by Cloudflare: retry with backoff
  if [[ ! -x "$BASE/cloudflared" ]]; then
    echo "cloudflared binary is not included in this repo. Install it, or use the Worker backend (PHONECALL_URL)." >&2
    exit 5
  fi
  for attempt in 1 2 3 4 5 6; do
    : > "$RUN/tunnel.log"
    nohup "$BASE/cloudflared" tunnel --url "http://127.0.0.1:$PORT" --no-autoupdate --protocol http2 >"$RUN/tunnel.log" 2>&1 &
    for i in $(seq 1 25); do [ -n "$(host_of)" ] && break; grep -q "provisioning failed" "$RUN/tunnel.log" && break; sleep 1; done
    [ -n "$(host_of)" ] && break
    pkill -f "$BASE/cloudflared tunnel" 2>/dev/null || true
    echo "[tunnel] attempt $attempt failed (rate limit?), retrying in $((attempt*45))s" >&2; sleep $((attempt*45))
  done
  HOST="$(host_of)"; [ -n "$HOST" ] || { echo "tunnel failed (see run/tunnel.log)" >&2; exit 5; }
  ( cd "$RUN" && env PORT="$PORT" PUBLIC_HOST="$HOST" BRIDGE_API_KEY="$BRIDGE_API_KEY" \
      TWILIO_ACCOUNT_SID="${TWILIO_ACCOUNT_SID:-placeholder}" TWILIO_AUTH_TOKEN="${TWILIO_AUTH_TOKEN:-placeholder}" \
      TWILIO_FROM_NUMBER="${TWILIO_PHONE_NUMBER:-+15555550100}" XAI_API_KEY="${XAI_API_KEY:-placeholder}" \
      XAI_VOICE="${XAI_VOICE:-ara}" \
      nohup node "$BASE/src/jeff/src/server.js" >"$RUN/server.log" 2>&1 & )
  for i in $(seq 1 20); do healthy && break; sleep 1; done
  healthy || { echo "server failed (see run/server.log)" >&2; exit 5; }
  # wait for DNS of the quick tunnel to propagate
  for i in $(seq 1 30); do curl -fs -m 4 "https://$HOST/health" >/dev/null 2>&1 && break; sleep 2; done
}
ensure_up
echo "[bridge] up, public host: $(host_of)" >&2

if [ $DRY = 1 ]; then
  echo "[dry-run] health via tunnel: $(curl -fs -m 8 "https://$(host_of)/health" | jq -c '{ok,publicHostSet,authRequired,hmacAuth}')" >&2
  echo "[dry-run] would call ${NUM:0:5}****${NUM: -3} with instructions file $(basename "$INSTR") ($(wc -c <"$INSTR") bytes), style=$STYLE, max ${MAXMIN} min. NOT dialed." >&2
  exit 0
fi

export BRIDGE_URL="http://127.0.0.1:$PORT" BRIDGE_API_KEY NUM INSTR STYLE VOICE MAXMIN CALLS_DIR="$BASE/calls"
export CALLER_NAME AGENT_NAME
exec node "$BASE/call.mjs"
