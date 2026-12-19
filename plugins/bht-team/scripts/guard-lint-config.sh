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
# - It looks at the name as typed and at the real path it resolves to (symlinks followed), and ignores
#   what Windows ignores at the end of a name (dots, spaces, a trailing backslash, an ":stream").
# - Besides the config files it blocks anything under .husky/, and an edit of package.json whose input
#   names a lint config key (eslintConfig, or a prettier, stylelint, lint-staged, husky or
#   simple-git-hooks key holding an object or a path). A shell hook cannot parse JSON, so an edit that
#   changes a value inside such a key without quoting the key is a known gap: docs/hooks.md.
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

REASON='the file being edited is lint or formatter configuration, and an agent fixes the code, not the rule. Fix the code so that it passes, or tell the person which rule should change and why.'

# lower TEXT: LOWER becomes TEXT in lower case, because on a file system that ignores case
# ESLint.Config.JS is the same file as eslint.config.js.
lower() {
  LOWER=$(printf '%sx' "$1" | LC_ALL=C tr 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' 'abcdefghijklmnopqrstuvwxyz' 2>/dev/null) || LOWER=
  [ -n "$LOWER" ] || return 1
  LOWER=${LOWER%x}
}

# trim_tail TEXT: TRIMMED is TEXT without the dots, spaces and backslashes Windows ignores at the end
# of a name, so that eslint.config.js\. and eslint.config.js. are the file eslint.config.js.
trim_tail() {
  TRIMMED=$1
  while :; do
    case $TRIMMED in
      *[.\ ]) TRIMMED=${TRIMMED%?} ;;
      *'\') TRIMMED=${TRIMMED%?} ;;
      *) break ;;
    esac
  done
}

# package.json holds lint config in keys. True when the hook input names one: eslintConfig, or one of
# prettier, stylelint, lint-staged, husky and simple-git-hooks with an object, an array or a path as
# its value (a dependency version, "prettier": "^3", is not config). The input is JSON, so a quote
# inside it is written as backslash-quote; the patterns below skip over that pair.
package_json_lint_keys() {
  printf '%s' "$BHT_INPUT" | awk '
    /"eslintConfig[^A-Za-z0-9 :]+[ ]*:/ { found = 1 }
    /"(prettier|stylelint|lint-staged|husky|simple-git-hooks)[^A-Za-z0-9 :]+[ ]*:[ ]*([{[]|[^A-Za-z0-9 :{[.@]+[.@])/ { found = 1 }
    END { exit found ? 0 : 1 }
  ' 2>/dev/null
}

# is_lint PATH: true when PATH (absolute, normalized) is lint or formatter configuration.
is_lint() {
  trim_tail "$1"
  lower "$TRIMMED" || undecided "it could not compare the file name"
  slashed=$(printf '%sx' "$LOWER" | tr '\\' / 2>/dev/null) || undecided "it could not compare the file name"
  case $slashed in
    */.husky/*) return 0 ;;
  esac
  NAME=${LOWER##*/}
  NAME=${NAME##*\\}
  NAME=${NAME%%:*}
  trim_tail "$NAME"
  NAME=$TRIMMED
  [ -n "$NAME" ] || undecided "the file path names no file"
  case $NAME in
    eslint.config.* | .eslintrc | .eslintrc.* | .eslintignore) return 0 ;;
    stylelint.config.* | .stylelintrc | .stylelintrc.* | .stylelintignore) return 0 ;;
    prettier.config.* | .prettierrc | .prettierrc.* | .prettierignore) return 0 ;;
    biome.json | biome.jsonc | .editorconfig) return 0 ;;
    lint-staged.config.* | .lintstagedrc | .lintstagedrc.*) return 0 ;;
    package.json) package_json_lint_keys && return 0 ;;
  esac
  return 1
}

# real_path PATH: RESOLVED becomes PATH with every symlink followed, in its folders and in the file
# itself, so a link named notes.txt that points at eslint.config.js is that file. A path that does not
# exist (yet) is kept as it is. Needs only cd, pwd and ls.
real_path() {
  rp=$1
  hops=0
  while :; do
    dir=${rp%/*}
    base=${rp##*/}
    [ -n "$dir" ] || dir=/
    if [ -d "$dir" ]; then
      rd=$(cd -P -- "$dir" 2>/dev/null && pwd -P) || return 1
      case $rd in /) rp=/$base ;; *) rp=$rd/$base ;; esac
    fi
    [ -L "$rp" ] || break
    hops=$((hops + 1))
    [ "$hops" -le 40 ] || return 1
    link=$(ls -ld -- "$rp" 2>/dev/null) || return 1
    link=${link##* -> }
    case $link in
      /*) rp=$link ;;
      *) rp=${rp%/*}/$link ;;
    esac
    bht_normalize "$rp" || return 1
    rp=$BHT_PATH
  done
  RESOLVED=$rp
}

ORIGINAL=$BHT_PATH
RESOLVED=$ORIGINAL
# A path that cannot be followed (a loop of links) is judged as typed; the real path adds a second look.
real_path "$ORIGINAL" || RESOLVED=$ORIGINAL

SETUP=
[ -f "$BHT_PROJECT/.claude/bht-profile.json" ] && SETUP=1
for CANDIDATE in "$ORIGINAL" "$RESOLVED"; do
  is_lint "$CANDIDATE" || continue
  [ -n "$SETUP" ] && block "$REASON"
  # Not in a set-up project folder: the repo the file itself sits in may still be one.
  [ "${#CANDIDATE}" -le "$BHT_PATH_MAX" ] || continue
  bht_profile_above "${CANDIDATE%/*}" && block "$REASON"
done
exit 0
