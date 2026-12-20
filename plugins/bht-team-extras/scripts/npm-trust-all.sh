#!/usr/bin/env bash
# Add the same GitHub Actions trusted publisher to every public package of a workspace (npm, pnpm, yarn or
# bun: the package manager the repo profile names, else package.json's, else the lockfile's) that already
# exists on npm (npm-publishing skill). Run it on the owner's computer, signed in to npm
# (`npm whoami`), with npm 11.15.0 or newer. npm asks for two-factor on the first package; the owner
# approves it and can choose to skip two-factor for the next 5 minutes. Never type a code for them.
#
# It shows the packages first. Without --dry-run it acts only from the tip of the production branch
# (`branches.production` in the profile on the remote's default branch) with a clean tree, as
# npm-publish-batches.sh does, and only when every package goes to registry.npmjs.org over https:
# the trusted publisher is an npmjs setting.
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
case "$REPO" in */*) ;; *) echo "the repository must be owner/repo" >&2; exit 2 ;; esac
case "$REPO$FILE" in *[!A-Za-z0-9._/-]*|-*) echo "the repository and the workflow file may hold only letters, digits and . _ / -" >&2; exit 2 ;; esac

# The public packages, through the package manager the profile names (else package.json's, else the lockfile's).
HELPER="$(cd "$(dirname "$0")" && pwd)/npm-workspace-packages.py"
GUARD="$(cd "$(dirname "$0")" && pwd)/_npm-guard.sh"
ROOT="$(pwd)"
# shellcheck source=_npm-guard.sh
. "$GUARD"
# The checkout is checked before any package manager runs: its answers come from files in this tree.
if ! guard_first; then
  if [ "$DRY" -eq 0 ]; then
    echo "Nothing was changed: $GUARD_REASON" >&2
    exit 1
  fi
  echo "Note: a real run would change nothing: $GUARD_REASON"
fi
list=$(python3 -I "$HELPER" list "$ROOT")

# The list comes first, so the owner sees what the run is about to touch.
NAMES=(); ELSEWHERE=()
while IFS=$'\t' read -r name version path reg where kind; do
  [ -n "$name" ] || continue
  NAMES+=("$name")
  [ "$kind" = npmjs ] || ELSEWHERE+=("$name -> $reg (set in $where)")
done <<<"$list"
if [ "${#NAMES[@]}" -eq 0 ]; then
  echo "No public packages found, so there is nothing to trust."
  exit 0
fi
echo "Packages (${#NAMES[@]}):"
printf '  %s\n' "${NAMES[@]}"

if [ "${#ELSEWHERE[@]}" -gt 0 ]; then
  echo "These packages would not be published to registry.npmjs.org over https, and a trusted publisher is an npmjs setting:" >&2
  printf '  %s\n' "${ELSEWHERE[@]}" >&2
  if [ "$DRY" -eq 0 ]; then echo "Nothing was changed." >&2; exit 1; fi
fi

ERR=$(mktemp)
trap 'rm -f "$ERR"' EXIT
DONE=(); MISSING=()
first=1
for name in "${NAMES[@]}"; do
  if ! npm view "$name" name --registry https://registry.npmjs.org/ >/dev/null 2>"$ERR"; then
    if grep -q 'E404' "$ERR"; then MISSING+=("$name"); continue; fi
    if grep -qE 'ENOTFOUND|ECONNREFUSED|EAI_AGAIN|ETIMEDOUT|ECONNRESET|EAI_FAIL|network' "$ERR"; then
      echo "Could not reach the registry to ask about $name (are you offline?), so it was not trusted (${#DONE[@]} done before it)." >&2
    else
      echo "Could not ask npm about $name, so it was not trusted (${#DONE[@]} done before it): $(grep -m1 -E '^npm (error|ERR!)' "$ERR" | cut -c1-200)" >&2
    fi
    exit 1
  fi
  if [ "$DRY" -eq 1 ]; then
    # The guarded expansion: bash 3.2 (macOS) treats an empty array as unset under `set -u`.
    echo "would run: npm trust github $name --repo $REPO --file $FILE ${ENV_ARGS[@]+"${ENV_ARGS[*]} "}--allow-publish --yes"
  else
    if ! guard_again; then
      echo "Stopped before trusting $name (${#DONE[@]} done): $GUARD_REASON" >&2
      exit 1
    fi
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
