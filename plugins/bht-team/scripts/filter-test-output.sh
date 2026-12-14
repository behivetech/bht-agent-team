#!/bin/sh
# PostToolUse on Bash. When the command was a test run and its output is long, what Claude sees is
# replaced with the failure lines and the last lines. Long passing logs are the biggest waste of
# plan usage in an agent loop. Claude Code calls this hook after a command that ended with exit 0;
# the output of a failed command reaches Claude as it is, because no hook can replace it.
#
# - It acts only when the project folder holds .claude/bht-profile.json (a repo set up for the
#   team). Anywhere else it does nothing and prints nothing.
# - The command and its output are untrusted text. They are matched and copied, never run. The
#   output is copied in the escaped form it arrived in, so nothing has to be decoded and encoded.
# - It fails open: when its own machinery breaks it logs one line and leaves the output alone.
#
# Needs a POSIX shell and awk. Reads stdin; changes no file.

case $0 in */*) HERE=${0%/*} ;; *) HERE=. ;; esac
HOOK=filter-test-output
BHT_PROJECT=

BHT_INPUT=$(cat 2>/dev/null)

give_up() {
  [ -f "${BHT_PROJECT:-${CLAUDE_PROJECT_DIR:-$PWD}}/.claude/bht-profile.json" ] || exit 0
  printf '%s\n' "bht-team hook $HOOK: $1; the output was left as it is" >&2
  exit 0
}

# The JSON reader and path helpers every hook shares live in _hook-lib.sh, which ships beside this
# script in the team's scripts folder. HERE is that folder, taken from the path this script was started
# with ($0) and never from the hook input, so the input cannot point the hook at another file.
[ -r "$HERE/_hook-lib.sh" ] || give_up "the helper file _hook-lib.sh is missing"
. "$HERE/_hook-lib.sh"
bht_project_dir
[ -f "$BHT_PROJECT/.claude/bht-profile.json" ] || exit 0

# Exit 0 with nothing printed: nothing to trim. Exit 4: the input is not JSON it can read.
BHT_AWK_TRIM='
# Word characters around a name stand in for the word boundary awk patterns do not have.
function is_test_run(cmd,    c) {
  c = " " cmd " "
  if (c ~ /[^A-Za-z0-9_](vitest|jest|playwright|mocha|pytest|cargo test|go test)[^A-Za-z0-9_]/) return 1
  return c ~ /[^A-Za-z0-9_](pnpm|npm|yarn|npx|bun|turbo)([^A-Za-z0-9_|;&]|[^A-Za-z0-9_|;&][^|;&]*[^A-Za-z0-9_|;&])test/
}

# A line worth keeping: a failure, an error, a stack frame, a count or a summary. The line is still
# in its escaped form; its colour codes and escaped tabs and quotes are taken out for the match.
function is_kept(line,    m, l) {
  m = line
  if (length(m) > 4000) m = substr(m, 1, 2000) substr(m, length(m) - 1999)
  gsub(/\\u001[bB]\[[0-9;?]*[A-Za-z]/, "", m)
  gsub(/\\t/, "\t", m)
  gsub(/\\r/, "", m)
  gsub(STX, "\"", m)
  BLANK = (m ~ /^[ \t]*$/)
  if (BLANK) return 0
  l = tolower(m)
  if (l ~ /fail|assertionerror|error:|typeerror|referenceerror|expected|received|test files|tests[ \t]+[0-9]|snapshots|duration|passed|skipped|flaky|timed out|timeout|error ts[0-9]+|unhandled|elifecycle|exit code/) return 1
  if (l ~ /^[ \t]*-[ \t]*\[|^[ \t]+[0-9]+\)[ \t]/) return 1
  l = " " l " "
  if (l ~ /error[^a-z0-9_]|[^a-z0-9_]at .+:[0-9]+:[0-9]+\)? $/) return 1
  return (index(m, "✗") || index(m, "✘") || index(m, "×") || index(m, "●") || index(m, "✖") || index(m, "⨯") || l ~ /\\u(2717|2718|00d7|25cf|2716|2a2f)/)
}

END {
  WANT["tool_input.command"] = 1
  WANT["tool_response.stdout"] = 1
  WANT["tool_response.stderr"] = 1
  WANT["tool_response.interrupted"] = 1
  if (!scan()) exit 4
  if (SEEN["tool_input.command"] != 1 || TYPE["tool_input.command"] != "s") exit 0
  cmd = decode(RAW["tool_input.command"])
  if (DECODE_BAD || !is_test_run(cmd)) exit 0
  # The person, or an agent, already filtered it.
  if (cmd ~ /\|[ \t\n]*(grep|rg|tail|head|sed|awk|python)/) exit 0
  if (SEEN["tool_response.stdout"] > 1 || SEEN["tool_response.stderr"] > 1) exit 0
  has_out = (TYPE["tool_response.stdout"] == "s")
  has_err = (TYPE["tool_response.stderr"] == "s")
  if (!has_out && !has_err) exit 0
  text = has_out ? RAW["tool_response.stdout"] : ""
  if (has_err && RAW["tool_response.stderr"] != "") text = text "\\n" RAW["tool_response.stderr"]

  # Lines. The text is as scan keeps it: an escaped backslash is a marker, so every backslash
  # followed by n that is left is a line break.
  np = split(text, PIECE, "\\")
  for (i = 2; i <= np; i++) {
    if (substr(PIECE[i], 1, 1) == "n") PIECE[i] = "\n" substr(PIECE[i], 2)
    else PIECE[i] = "\\" PIECE[i]
  }
  n = split(joinparts(PIECE, np, ""), LN, "\n")
  if (n > 0 && LN[n] == "") n--
  if (n <= 120) exit 0

  kept = 0
  prev = 0
  for (i = 1; i <= n; i++) {
    hit = is_kept(LN[i])
    if (hit || (prev && !BLANK && kept < 400)) { KEPT[++kept] = i; prev = hit }
    else prev = 0
  }
  if (kept >= n * 0.8) exit 0

  m = 0
  for (i = 1; i <= kept && i <= 400; i++) BODY[++m] = rawjson(LN[KEPT[i]])
  t = 0
  for (i = (n > 15 ? n - 14 : 1); i <= n; i++) TAIL[++t] = rawjson(LN[i])
  out = "[bht-team hook: test output trimmed from " n " lines to the failure lines and the final summary. Re-run with | tail -n 200 if you need the raw log.]"
  out = out "\\n\\n" joinparts(BODY, m, "\\n") "\\n\\n--- last lines ---\\n" joinparts(TAIL, t, "\\n") "\\n"
  interrupted = (TYPE["tool_response.interrupted"] == "l" && RAW["tool_response.interrupted"] == "true") ? "true" : "false"
  print "{\"hookSpecificOutput\":{\"hookEventName\":\"PostToolUse\",\"updatedToolOutput\":{\"stdout\":\"" out "\",\"stderr\":\"\",\"interrupted\":" interrupted ",\"isImage\":false}}}"
}
'

TRIMMED=$(printf '%s' "$BHT_INPUT" | LC_ALL=C awk "$BHT_AWK_LIB$BHT_AWK_TRIM" 2>/dev/null) || give_up "could not read the hook input"
[ -n "$TRIMMED" ] && printf '%s\n' "$TRIMMED"
exit 0
