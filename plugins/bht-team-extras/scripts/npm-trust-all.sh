#!/usr/bin/env bash
# Add the same GitHub Actions trusted publisher to every public package of a workspace (npm, pnpm, yarn or
# bun: the package manager the repo profile names, else the lockfile's) that already exists on npm
# (npm-publishing skill). Run it on the owner's computer, signed in to npm
# (`npm whoami`), with npm 11.15.0 or newer. npm asks for two-factor on the first package; the owner
# approves it and can choose to skip two-factor for the next 5 minutes. Never type a code for them.
#
# Usage: npm-trust-all.sh <owner/repo> <workflow file, e.g. release.yml> [--env <name>] [--dry-run]
set -euo pipefail
REPO="${1:?usage: npm-trust-all.sh <owner/repo> <workflow file> [--env <name>] [--dry-run]}"
FILE="${2:?usage: npm-trust-all.sh <owner/repo> <workflow file> [--env <name>] [--dry-run]}"
shift 2
ENV_ARGS=(); DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --env) ENV_ARGS=(--env "${2:?--env needs a name}"); shift 2 ;;
    --dry-run) DRY=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
case "$FILE" in *.yml|*.yaml) ;; *) echo "the workflow file name must end in .yml or .yaml" >&2; exit 2 ;; esac

# The public packages, through the package manager the profile names (else the lockfile's).
HELPER="$(cd "$(dirname "$0")" && pwd)/npm-workspace-packages.py"
list=$(python3 -I "$HELPER" list "$(pwd)")
names=$(printf '%s\n' "$list" | cut -f1)

ERR=$(mktemp)
trap 'rm -f "$ERR"' EXIT
DONE=(); MISSING=()
first=1
for name in $names; do
  if ! npm view "$name" name >/dev/null 2>"$ERR"; then
    if grep -q 'E404' "$ERR"; then MISSING+=("$name"); continue; fi
    echo "Could not ask npm about $name, so it was not trusted (${#DONE[@]} done before it):" >&2
    cat "$ERR" >&2
    exit 1
  fi
  if [ "$DRY" -eq 1 ]; then
    # The guarded expansion: bash 3.2 (macOS) treats an empty array as unset under `set -u`.
    echo "would run: npm trust github $name --repo $REPO --file $FILE ${ENV_ARGS[@]+"${ENV_ARGS[*]} "}--allow-publish --yes"
  else
    [ "$first" -eq 1 ] || sleep 2  # npm asks for a pause between calls to avoid rate limits
    first=0
    npm trust github "$name" --repo "$REPO" --file "$FILE" ${ENV_ARGS[@]+"${ENV_ARGS[@]}"} --allow-publish --yes
  fi
  DONE+=("$name")
done
echo "Trusted publisher set on ${#DONE[@]} package(s)."
if [ "${#MISSING[@]}" -gt 0 ]; then
  echo "Not on npm yet, so skipped (publish each once first, then run this again): ${MISSING[*]}"
fi
