#!/usr/bin/env bash
# Change an issue's labels over REST, so it works in cloud sessions where the proxy
# rejects GraphQL (which `gh issue edit` uses). Removing a label the issue lacks is not an error.
#
# Usage: issue-labels.sh <issue> [--repo owner/name] [--remove <label>]... [--add <label>]...
set -eu
N="${1:?usage: issue-labels.sh <issue> [--repo owner/name] [--remove l]... [--add l]...}"; shift
REPO='{owner}/{repo}'
ADD=(); REMOVE=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO="$2" ;;
    --add) ADD+=("$2") ;;
    --remove) REMOVE+=("$2") ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift 2
done
for l in ${REMOVE[@]+"${REMOVE[@]}"}; do
  gh api -X DELETE "repos/$REPO/issues/$N/labels/$l" >/dev/null 2>&1 || true
done
if [ ${#ADD[@]} -gt 0 ]; then
  args=(); for l in "${ADD[@]}"; do args+=(-f "labels[]=$l"); done
  gh api -X POST "repos/$REPO/issues/$N/labels" "${args[@]}" >/dev/null
fi
echo "issue #$N labels now: $(gh api "repos/$REPO/issues/$N" --jq '[.labels[].name]|join(", ")')"
