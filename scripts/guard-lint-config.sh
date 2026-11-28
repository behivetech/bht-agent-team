#!/usr/bin/env bash
# PreToolUse on Edit|Write|MultiEdit. Lint and formatter configuration is owned
# by the human: rule changes go through them, never through an agent fixing a
# red build by loosening a rule. Exit 2 blocks the call; stderr is the reason.
# Set BHT_ALLOW_LINT_CONFIG=1 in the environment to lift the guard deliberately.
set -u
[ "${BHT_ALLOW_LINT_CONFIG:-0}" = "1" ] && exit 0
INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | python3 -I -c 'import json,sys
try:
    d=json.load(sys.stdin); print(d.get("tool_input",{}).get("file_path",""))
except Exception: print("")')
[ -z "$FILE" ] && exit 0
BASE=$(basename "$FILE")
case "$BASE" in
  eslint.config.*|.eslintrc|.eslintrc.*|.eslintignore|\
  stylelint.config.*|.stylelintrc|.stylelintrc.*|.stylelintignore|\
  prettier.config.*|.prettierrc|.prettierrc.*|.prettierignore|\
  biome.json|biome.jsonc|.editorconfig|lint-staged.config.*|.lintstagedrc|.lintstagedrc.*)
    echo "Blocked: $BASE is lint/format configuration, which agents must not change. Fix the code so it passes, or hand the rule change to the human with the reason. (Override for a deliberate change: BHT_ALLOW_LINT_CONFIG=1.)" >&2
    exit 2 ;;
esac
# eslint-disable comments are allowed in code only with a written reason; the
# reviewer treats an unexplained one as must-fix. Nothing to block here.
exit 0
