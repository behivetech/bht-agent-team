#!/bin/sh
# Runs one of the team's hook scripts in a repo that carries its own copy of the team
# (`npx @behivetech/agent-team init`) and logs what happened.
#
# Usage (from .claude/settings.json): sh "$CLAUDE_PROJECT_DIR/.claude/bht/scripts/run-hook.sh" <script>
#
# - One line per run goes to .claude/bht/logs/hooks.log: time, hook, event, tool, file path (when the
#   tool has one), exit status and outcome. Never the file's contents, the command or its output.
#   The path comes from the hook input, so its control characters are dropped and it is cut short
#   before it is written: one run stays one line.
# - Exit 0 and exit 2 pass through as the script gave them (2 is the guard's own block).
# - When a hook breaks (its script is missing or ends some other way), the lint-config guard fails
#   closed in a repo set up for the team: the edit is blocked and the reason names the override. The
#   other hooks fail open: one line on stderr and in the log, and the action goes through, because a
#   hook that can only break must not stop the work. In a repo with no .claude/bht-profile.json
#   nothing blocks.
# - A log that cannot be written is said once on stderr and stops nothing.
#
# Needs a POSIX shell, awk, tr, cut, date and mkdir. Without awk, tr or cut the log line holds "-"
# where a field would be.

NAME=${1:-}
case $0 in */*) HERE=${0%/*} ;; *) HERE=. ;; esac
# From .claude/bht/scripts: the log folder is beside it, and the profile sits in .claude/, two folders up.
LOGS=$HERE/../logs
LOG=$LOGS/hooks.log
PROFILE=$HERE/../../bht-profile.json
OVERRIDE='To lift the guard for a deliberate change, the person sets BHT_ALLOW_LINT_CONFIG=1 in the environment Claude Code starts from.'
BHT_INPUT=$(cat 2>/dev/null)

HAVE_LIB=0
if [ -r "$HERE/_hook-lib.sh" ]; then
  . "$HERE/_hook-lib.sh"
  HAVE_LIB=1
fi

# One field of the hook input for the log: no control character, at most 300 bytes, "-" when absent.
field() {
  FIELD=
  if [ "$HAVE_LIB" = 1 ] && bht_json_get "$1"; then
    FIELD=$(printf '%s' "$BHT_VALUE" | LC_ALL=C tr -d '\000-\037\177' 2>/dev/null | LC_ALL=C cut -c 1-300 2>/dev/null) || FIELD=
  fi
  printf '%s' "${FIELD:--}"
}

log_line() {
  mkdir -p "$LOGS" 2>/dev/null && printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$NAME" "$(field hook_event_name)" "$(field tool_name)" "$(field tool_input.file_path)" "$1" "$2" >>"$LOG" 2>/dev/null ||
    printf '%s\n' "bht-team hook ${NAME:-run-hook}: could not write the log .claude/bht/logs/hooks.log" >&2
}

# The hook did not do its job. $1 is the status to log, $2 what went wrong.
broken() {
  case $NAME in
    guard-lint-config.sh)
      if [ -f "$PROFILE" ] && [ "${BHT_ALLOW_LINT_CONFIG:-0}" != 1 ]; then
        log_line "$1" "error: $2 (blocked)"
        printf '%s\n' "Blocked by the bht-team lint-config guard: $2, so it cannot tell whether this edit changes lint or formatter configuration, and it blocks to be safe. An agent fixes the code, not the rule. $OVERRIDE Details: .claude/bht/logs/hooks.log" >&2
        exit 2
      fi
      ;;
  esac
  log_line "$1" "error: $2 (let through)"
  printf '%s\n' "bht-team hook ${NAME:-run-hook}: $2; the action was let through. Details: .claude/bht/logs/hooks.log" >&2
  exit 0
}

case $NAME in
  '' | */* | .*) NAME=run-hook; broken - "no valid hook script was named" ;;
esac
[ -f "$HERE/$NAME" ] || broken - "the script $NAME is missing"

# The hook's stdout goes straight on to Claude Code. Its stderr is held, so that a guard that ends
# with exit 2 and no reason (a script cut short, a syntax error) is told apart from a guard that blocked.
{
  ERR=$(printf '%s' "$BHT_INPUT" | sh "$HERE/$NAME" 2>&1 1>&3)
  STATUS=$?
} 3>&1
[ -n "$ERR" ] && printf '%s\n' "$ERR" >&2
case $STATUS in
  0) log_line 0 ok; exit 0 ;;
  2)
    # Only the guard blocks. A hook that fails open and still ends with 2 has broken.
    [ "$NAME" = guard-lint-config.sh ] || broken 2 "the script $NAME ended with exit 2"
    case $ERR in
      *BHT_ALLOW_LINT_CONFIG*) ;;
      *) broken 2 "the script $NAME ended with exit 2 and gave no reason" ;;
    esac
    log_line 2 blocked
    exit 2
    ;;
  *) broken "$STATUS" "the script $NAME ended with exit $STATUS" ;;
esac
