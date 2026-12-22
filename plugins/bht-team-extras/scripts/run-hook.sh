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
# - Exit 0 and exit 2 pass through as the script gave them (2 is a guard's own block).
# - When a hook breaks (its script is missing or ends some other way), the lint-config guard fails
#   closed in a repo set up for the team: the edit is blocked and the reason names the override. The
#   other hooks fail open: one line on stderr and in the log, and the action goes through, because a
#   hook that can only break must not stop the work. In a repo with no .claude/bht-profile.json
#   nothing blocks.
# - Nothing is logged through a link: the logs folder must resolve (physically) to the project's own
#   .claude/bht/logs, and hooks.log must not be a symlink or have a second hard link; otherwise the line is not
#   written and one line on stderr says so.
# - A log that cannot be written is said once on stderr and stops nothing. After a block the log line
#   is written in the background, once the block is final, and a failure to write it is not said.
#
# Needs a POSIX shell, awk, date and mkdir. Without awk the log line holds "-" where a field would be.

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

# The three fields of the hook input the log keeps (event, tool, file path), read in one pass and
# joined by tabs: no control character, at most 300 bytes each, "-" for one that is absent.
BHT_AWK_FIELDS='
END {
  K[1] = "hook_event_name"; K[2] = "tool_name"; K[3] = "tool_input.file_path"
  for (i = 1; i <= 3; i++) WANT[K[i]] = 1
  ok = scan()
  ORS = ""
  for (i = 1; i <= 3; i++) {
    v = ""
    if (ok && SEEN[K[i]] == 1 && TYPE[K[i]] == "s") {
      v = decode(RAW[K[i]])
      if (DECODE_BAD) v = ""
      for (c = 1; c < 32; c++) v = repl(v, sprintf("%c", c), "")
      v = substr(repl(v, sprintf("%c", 127), ""), 1, 300)
    }
    print ((v == "") ? "-" : v) ((i < 3) ? "\t" : "")
  }
}
'
TAB=$(printf '\tx')
TAB=${TAB%x}
FIELDS="-$TAB-$TAB-"
read_fields() {
  [ "$HAVE_LIB" = 1 ] || return 0
  bht_fields=$(printf '%s' "$BHT_INPUT" | LC_ALL=C awk "$BHT_AWK_LIB$BHT_AWK_FIELDS" 2>/dev/null) || return 0
  case $bht_fields in *"$TAB"*"$TAB"*) FIELDS=$bht_fields ;; esac
}

# Where a log line may go: the logs folder, resolved physically (every link followed), must be the project's own
# .claude/bht/logs (the project is the folder above this script's `.claude/bht/scripts`, resolved physically), and
# hooks.log must not be a symlink or have a second hard link. A committed link there could otherwise send the write anywhere.
# What this does not close: a link swapped in between this check and the append (a race), which needs a second process
# at the right moment; docs/hooks.md says so.
log_target_ok() {
  [ -L "$LOGS" ] && return 1
  mkdir -p "$LOGS" 2>/dev/null || return 2
  bht_logs=$(CDPATH='' cd -P -- "$LOGS" 2>/dev/null && pwd -P) || return 1
  bht_here=$(CDPATH='' cd -- "$HERE" 2>/dev/null && pwd) || return 1
  case $bht_here in
    */.claude/bht/scripts)
      bht_proj=$(CDPATH='' cd -P -- "${bht_here%/.claude/bht/scripts}" 2>/dev/null && pwd -P) || return 1
      bht_want=$bht_proj/.claude/bht/logs ;;
    *) bht_want=$(CDPATH='' cd -P -- "$HERE/.." 2>/dev/null && pwd -P)/logs ;;
  esac
  [ "$bht_logs" = "$bht_want" ] || return 1
  [ -L "$LOG" ] && return 1
  if [ -e "$LOG" ]; then
    bht_ls=$(ls -ld "$LOG" 2>/dev/null) || return 1
    set -f  # the words of ls's line are not patterns
    set -- $bht_ls
    set +f
    [ "${2:-1}" = 1 ] || return 1
  fi
  return 0
}

log_line() {
  read_fields
  log_target_ok
  case $? in
    0) ;;
    2) printf '%s\n' "bht-team hook ${NAME:-run-hook}: could not write the log .claude/bht/logs/hooks.log" >&2; return 0 ;;
    *)
      printf '%s\n' "bht-team hook ${NAME:-run-hook}: .claude/bht/logs or hooks.log is a symlink, has a second hard link or lies outside the project's .claude/bht, so nothing was logged" >&2
      return 0
      ;;
  esac
  printf '%s\t%s\t%s\t%s\t%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$NAME" "$FIELDS" "$1" "$2" >>"$LOG" 2>/dev/null ||
    printf '%s\n' "bht-team hook ${NAME:-run-hook}: could not write the log .claude/bht/logs/hooks.log" >&2
}

# A block is final before anything is logged: reading the input again for the log takes time, and a
# hook cut off by its time limit lets the edit through. So the reason goes out first and the log line
# is written by a job of its own, detached from Claude Code's pipes, while this script exits 2.
block_and_log() {
  ( log_line "$1" "$2" ) </dev/null >/dev/null 2>&1 &
  exit 2
}

# The hook did not do its job. $1 is the status to log, $2 what went wrong.
broken() {
  case $NAME in
    guard-lint-config.sh)
      if [ -f "$PROFILE" ] && [ "${BHT_ALLOW_LINT_CONFIG:-0}" != 1 ]; then
        printf '%s\n' "Blocked by the bht-team lint-config guard: $2, so it cannot tell whether this edit changes lint or formatter configuration, and it blocks to be safe. An agent fixes the code, not the rule. $OVERRIDE Details: .claude/bht/logs/hooks.log" >&2
        block_and_log "$1" "error: $2 (blocked)"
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
    # Only the two guards block (the lint-config guard, and the subagent guard, which names itself in
    # its reason). A hook that fails open and still ends with 2 has broken.
    case $NAME in guard-lint-config.sh | guard-subagent-posts.sh) ;; *) broken 2 "the script $NAME ended with exit 2" ;; esac
    case $ERR in
      *BHT_ALLOW_LINT_CONFIG* | *'Blocked by the bht-team subagent guard'*) ;;
      *) broken 2 "the script $NAME ended with exit 2 and gave no reason" ;;
    esac
    block_and_log 2 blocked
    ;;
  *) broken "$STATUS" "the script $NAME ended with exit $STATUS" ;;
esac
