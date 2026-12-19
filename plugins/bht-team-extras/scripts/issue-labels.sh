#!/usr/bin/env bash
# Change an issue's labels over REST, so it works in cloud sessions where the proxy
# rejects GraphQL (which `gh issue edit` uses). Removing a label the issue lacks (a 404) is not an
# error; any other failure stops the script with a non-zero exit. Like the MCP `issue_labels` tool, it
# refuses the human-only gate labels in either direction: they are the owner's to change.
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
# The gates, checked before anything changes. GitHub label names are case-insensitive.
for l in ${ADD[@]+"${ADD[@]}"} ${REMOVE[@]+"${REMOVE[@]}"}; do
  key=$(printf '%s' "$l" | tr 'A-Z' 'a-z' | tr -d ' \t')
  case $key in
    design-approved | contract-approved)
      echo "issue-labels.sh: refusing '$l': it is a human-only gate label, the owner's to change." >&2
      exit 3
      ;;
  esac
done
for l in ${REMOVE[@]+"${REMOVE[@]}"}; do
  if ! err=$(gh api -X DELETE "repos/$REPO/issues/$N/labels/$l" 2>&1 >/dev/null); then
    case $err in
      *"HTTP 404"*) ;; # the issue lacks the label
      *) echo "issue-labels.sh: removing '$l' failed: $err" >&2; exit 1 ;;
    esac
  fi
done
if [ ${#ADD[@]} -gt 0 ]; then
  args=(); for l in "${ADD[@]}"; do args+=(-f "labels[]=$l"); done
  gh api -X POST "repos/$REPO/issues/$N/labels" "${args[@]}" >/dev/null
fi
echo "issue #$N labels now: $(gh api "repos/$REPO/issues/$N" --jq '[.labels[].name]|join(", ")')"
