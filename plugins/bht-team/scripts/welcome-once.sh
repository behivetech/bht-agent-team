#!/bin/sh
# SessionStart (startup): the first session after install asks Claude to run the welcome skill, once.
# It belongs to the computer, not to a repo, so it is the one hook that does not look for a profile.
# The marker lives under ~/.claude/ (or $CLAUDE_CONFIG_DIR). Cloud sessions and CI runners start
# with a fresh home folder every time, so the marker would never stick: they never show it, and a
# headless run's output stays clean. /bht-team:welcome shows the walkthrough again at any time.
#
# Needs a POSIX shell, mkdir and date. Reads nothing from stdin and runs nothing it was handed.

[ "${CLAUDE_CODE_REMOTE:-}" = true ] && exit 0
case ${CI:-} in '' | false | 0) ;; *) exit 0 ;; esac
DIR=${CLAUDE_CONFIG_DIR:-${HOME:-}/.claude}/bht-team
MARK=$DIR/welcome-shown
[ -e "$MARK" ] && exit 0
# Record it before asking, so a session that ends early never repeats it. If the marker can't be
# written, stay quiet: a welcome on every session would be worse than none.
mkdir -p "$DIR" 2>/dev/null && date -u +%Y-%m-%dT%H:%M:%SZ >"$MARK" 2>/dev/null || exit 0
# additionalContext reaches Claude before the first prompt; the person never sees it.
printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"This is the first Claude Code session since the BEhive Tech agent team (bht-team) was installed. In your first reply, load the bht-team:welcome skill and walk the user through it, then carry on with what they asked. It runs once; /bht-team:welcome shows it again."}}'
exit 0
