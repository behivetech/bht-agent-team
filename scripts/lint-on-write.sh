#!/usr/bin/env bash
# PostToolUse on Edit|Write|MultiEdit. Lint the file the agent just wrote with
# the nearest ESLint (JS/TS) or Stylelint (CSS/SCSS) config, and hand problems
# back as a block reason so the agent fixes them before moving on. Silent when
# the file type has no linter or the project has none installed.
set -u
# shellcheck source=_node-path.sh
. "$(dirname "$0")/_node-path.sh"
INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | python3 -I -c 'import json,sys
try:
    d=json.load(sys.stdin); print(d.get("tool_input",{}).get("file_path",""))
except Exception: print("")')
[ -z "$FILE" ] || [ ! -f "$FILE" ] && exit 0
case "$FILE" in */node_modules/*|*/dist/*|*/.next/*|*/build/*|*/coverage/*) exit 0 ;; esac

EXT="${FILE##*.}"
case "$EXT" in
  js|jsx|mjs|cjs|ts|tsx|mts|cts|astro) KIND=eslint; PATTERNS="eslint.config.js eslint.config.mjs eslint.config.cjs eslint.config.ts eslint.config.mts .eslintrc .eslintrc.js .eslintrc.cjs .eslintrc.json .eslintrc.yml" ;;
  css|scss|sass) KIND=stylelint; PATTERNS="stylelint.config.js stylelint.config.mjs stylelint.config.cjs .stylelintrc .stylelintrc.json .stylelintrc.js .stylelintrc.cjs .stylelintrc.yml" ;;
  *) exit 0 ;;
esac

# Walk up from the file to find the nearest config; that directory is the cwd
# for the lint run so the project's own rules and plugins resolve.
DIR=$(dirname "$FILE"); CFG_DIR=""
while [ "$DIR" != "/" ]; do
  for p in $PATTERNS; do [ -e "$DIR/$p" ] && { CFG_DIR="$DIR"; break 2; }; done
  DIR=$(dirname "$DIR")
done
[ -z "$CFG_DIR" ] && exit 0

# Nearest installed binary, walking up from the config dir (monorepos hoist).
BIN=""; DIR="$CFG_DIR"
while [ "$DIR" != "/" ]; do
  [ -x "$DIR/node_modules/.bin/$KIND" ] && { BIN="$DIR/node_modules/.bin/$KIND"; break; }
  DIR=$(dirname "$DIR")
done
[ -z "$BIN" ] && exit 0
command -v node >/dev/null 2>&1 || exit 0

cd "$CFG_DIR" || exit 0
if [ "$KIND" = eslint ]; then
  OUT=$("$BIN" --no-warn-ignored --max-warnings 0 "$FILE" 2>&1); STATUS=$?
else
  OUT=$("$BIN" --max-warnings 0 "$FILE" 2>&1); STATUS=$?
fi
[ $STATUS -eq 0 ] && exit 0
# A crashed linter (missing plugin, bad config) is not the agent's problem to
# fix here; surface it as context instead of a block.
if printf '%s' "$OUT" | grep -qiE "Cannot find (module|package)|ConfigError|Oops! Something went wrong|ERR_MODULE_NOT_FOUND"; then
  printf '%s' "$OUT" | head -c 1500 | python3 -I -c 'import json,sys; print(json.dumps({"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"Linter could not run on this file (configuration problem, not a code problem):\n"+sys.stdin.read()}}))'
  exit 0
fi
printf '%s' "$OUT" | head -c 6000 | python3 -I -c 'import json,sys
out=sys.stdin.read()
print(json.dumps({"decision":"block","reason":"Lint failed on the file you just wrote. Fix these before moving on (do not add eslint-disable without a written reason, and never edit the lint config):\n"+out}))'
exit 0
