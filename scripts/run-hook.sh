#!/usr/bin/env bash
# Runs one of the team's hook scripts in a repo that carries its own copy of the team
# (`npx @behivetech/agent-team init`), logs what happened, and fails closed.
#
# Usage (from .claude/settings.json): bash "$CLAUDE_PROJECT_DIR/.claude/bht/scripts/run-hook.sh" <script>
#
# - One line per run goes to .claude/bht/logs/hooks.log: time, hook, event, tool, file path (when the
#   tool has one), exit status and outcome. Never the file's contents, the command or its output.
# - Exit 0 and exit 2 pass through as the script gave them (2 is the script's own block).
# - Anything else (the script is missing, crashed or can't run, python3 is missing, or the log can't be
#   written) is turned into exit 2, Claude Code's blocking exit: a PreToolUse check that can't run stops
#   the action instead of letting it through, and other events hand the error to Claude. stderr says
#   why and where the log is.
set -u
NAME="${1:-}"
HERE="$(cd "$(dirname "$0")" && pwd)"
LOGS="$(dirname "$HERE")/logs"
LOG="$LOGS/hooks.log"
INPUT="$(cat)"

field() {
  printf '%s' "$INPUT" | python3 -I -c 'import json,sys
try:
    d=json.load(sys.stdin)
except Exception:
    d={}
key=sys.argv[1]
v=d.get("tool_input",{}).get("file_path","") if key=="file_path" else d.get(key,"")
print(str(v).replace("\t"," ").replace("\n"," ")[:300])' "$1" 2>/dev/null
}

log_line() {
  mkdir -p "$LOGS" 2>/dev/null && printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$NAME" "$(field hook_event_name)" "$(field tool_name)" "$(field file_path)" "$1" "$2" >> "$LOG" 2>/dev/null
}

block() {
  echo "bht hook ${NAME:-<none>}: $1. Blocked to be safe (hooks fail closed). Details: .claude/bht/logs/hooks.log" >&2
  exit 2
}

case "$NAME" in
  ""|*/*|.*) log_line - "error: bad hook name" || true; block "no valid hook script was named" ;;
esac
[ -f "$HERE/$NAME" ] || { log_line - "error: script missing" || true; block "the script $NAME is missing"; }
# Every hook reads its input with python3; without it a check would quietly pass.
command -v python3 >/dev/null 2>&1 || { log_line - "error: python3 missing" || true; block "python3 isn't installed, so the hook can't read its input"; }

ERR="$(mktemp 2>/dev/null)" || block "could not make a temporary file"
OUT="$(printf '%s' "$INPUT" | bash "$HERE/$NAME" 2>"$ERR")"
STATUS=$?
case "$STATUS" in
  0) OUTCOME=ok ;;
  2) OUTCOME=blocked ;;
  *) OUTCOME="error" ;;
esac
log_line "$STATUS" "$OUTCOME" || { rm -f "$ERR"; block "could not write the log"; }
[ -n "$OUT" ] && printf '%s\n' "$OUT"
cat "$ERR" >&2
rm -f "$ERR"
case "$STATUS" in
  0|2) exit "$STATUS" ;;
  *) block "the script $NAME failed with exit $STATUS" ;;
esac
