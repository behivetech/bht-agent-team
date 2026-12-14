#!/bin/sh
# PreToolUse on Edit|Write|MultiEdit. In a repo set up for the team, lint and formatter
# configuration is the person's: an agent fixes the code, not the rule, because an agent that may
# loosen a rule to get a green build will. Exit 2 blocks the call and stderr is the reason Claude
# is given; the reason names the override.
#
# - A repo is set up when .claude/bht-profile.json exists in the project folder or in a folder above
#   the file being edited. Anywhere else the guard does nothing and prints nothing.
# - It fails closed: in a set-up repo, when it cannot tell which file the edit is for (no awk, input
#   it cannot read, its helper missing), it blocks and names the override.
# - The file path is untrusted. It is compared as text and never run, expanded or printed.
# - BHT_ALLOW_LINT_CONFIG=1 in the environment lifts the guard for a deliberate change.
#
# Needs a POSIX shell, awk and tr. Reads stdin; writes nothing but the reason.

[ "${BHT_ALLOW_LINT_CONFIG:-0}" = 1 ] && exit 0

case $0 in */*) HERE=${0%/*} ;; *) HERE=. ;; esac
BHT_PROJECT=
OVERRIDE='To lift the guard for a deliberate change, the person sets BHT_ALLOW_LINT_CONFIG=1 in the environment Claude Code starts from.'

block() {
  printf '%s\n' "Blocked by the bht-team lint-config guard: $1 $OVERRIDE" >&2
  exit 2
}

# The guard could not decide. Whether the repo is set up is all it can still ask, and only of the
# project folder, since the file is what it could not read.
undecided() {
  [ -f "${BHT_PROJECT:-${CLAUDE_PROJECT_DIR:-$PWD}}/.claude/bht-profile.json" ] || exit 0
  block "$1, so it cannot tell whether this edit changes lint or formatter configuration, and it blocks to be safe. An agent fixes the code, not the rule."
}

BHT_INPUT=$(cat 2>/dev/null)
# The JSON reader and path helpers every hook shares live in _hook-lib.sh, which ships beside this
# script in the team's scripts folder. HERE is that folder, taken from the path this script was started
# with ($0) and never from the hook input, so the input cannot point the hook at another file.
[ -r "$HERE/_hook-lib.sh" ] || undecided "its helper file _hook-lib.sh is missing"
. "$HERE/_hook-lib.sh"
bht_project_dir

bht_json_get tool_input.file_path || undecided "it could not read the file path from the hook input"
FILE=$BHT_VALUE
[ -n "$FILE" ] || undecided "the hook input names no file"

# The path as the edit tools will resolve it: a relative one against the working directory, then
# "//", "." and ".." taken out, so that eslint.config.js/. or .prettierrc// is the file it names.
case $FILE in
  /*) ;;
  *)
    if bht_json_get cwd; then BASE=$BHT_VALUE; else BASE=$PWD; fi
    FILE=$BASE/$FILE
    ;;
esac
bht_normalize "$FILE" || undecided "it could not resolve the file path"

# The file's own name: what follows the last slash, of either kind. Compared in lower case, because
# on a file system that ignores case ESLint.Config.JS is the same file as eslint.config.js.
NAME=${BHT_PATH##*/}
NAME=${NAME##*\\}
[ -n "$NAME" ] || undecided "the file path names no file"
LOWER=$(printf '%sx' "$NAME" | LC_ALL=C tr 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' 'abcdefghijklmnopqrstuvwxyz' 2>/dev/null) || LOWER=
[ -n "$LOWER" ] || undecided "it could not compare the file name"
LOWER=${LOWER%x}

case $LOWER in
  eslint.config.* | .eslintrc | .eslintrc.* | .eslintignore) ;;
  stylelint.config.* | .stylelintrc | .stylelintrc.* | .stylelintignore) ;;
  prettier.config.* | .prettierrc | .prettierrc.* | .prettierignore) ;;
  biome.json | biome.jsonc | .editorconfig) ;;
  lint-staged.config.* | .lintstagedrc | .lintstagedrc.*) ;;
  *) exit 0 ;;
esac

REASON='the file being edited is lint or formatter configuration, and an agent fixes the code, not the rule. Fix the code so that it passes, or tell the person which rule should change and why.'

[ -f "$BHT_PROJECT/.claude/bht-profile.json" ] && block "$REASON"

# Not in a set-up project folder: the repo the file itself sits in may still be one.
[ "${#BHT_PATH}" -le "$BHT_PATH_MAX" ] || exit 0
bht_profile_above "${BHT_PATH%/*}" && block "$REASON"
exit 0
