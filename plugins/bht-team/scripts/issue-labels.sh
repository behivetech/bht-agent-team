#!/usr/bin/env bash
# Change an issue's labels over REST, so it works in cloud sessions where the proxy
# rejects GraphQL (which `gh issue edit` uses).
#
# Usage: issue-labels.sh <issue> [--repo owner/name] [--remove <label>]... [--add <label>]...
#        issue-labels.sh --check [--repo owner/name] [--add <label>]...
#
# This is how the `gh` form of the seams skill writes labels (set-status, label-pull-request, and the
# labels of create-issue and update-issue), never a raw `gh api` call: the refusals below are made here, by
# the tool, and not left to the caller's memory. `--check` makes every refusal and touches nothing, so
# create-issue can run it before the issue exists (an issue is never created with a label this script
# would refuse).
#
# It refuses what the MCP `issue_labels` tool and server refuse:
# - the human-only gate labels (design-approved, contract-approved: the owner's to change), in either
#   direction, compared the way the server does (ends trimmed, lower case);
# - a label with a character that could change the API path or hide a look-alike: anything outside
#   printable ASCII, and % ? # /;
# - an issue number that is not digits, and a --repo that is not the checkout's own origin (the
#   same rule as the server: BHT_CLI_ALLOWED_REPOS lists others).
# Removing a label the issue lacks ("Label does not exist") is fine; any other failure exits non-zero.
set -eu
export LC_ALL=C
die() { echo "issue-labels.sh: $*" >&2; exit "${2:-2}"; }

N="${1:?usage: issue-labels.sh <issue>|--check [--repo owner/name] [--remove l]... [--add l]...}"; shift
CHECK=''
if [ "$N" = --check ]; then CHECK=1; N=0; fi
[[ $N =~ ^[0-9]+$ ]] || die "the issue must be a number, not '$N'"
REPO=''
ADD=(); REMOVE=()
while [ $# -gt 0 ]; do
  [ $# -ge 2 ] || die "$1 needs a value"
  case "$1" in
    --repo) REPO="$2" ;;
    --add) ADD+=("$2") ;;
    --remove) REMOVE+=("$2") ;;
    *) die "unknown argument: $1" ;;
  esac
  shift 2
done

lower() { printf '%s' "$1" | tr 'A-Z' 'a-z'; }

# The repo: the checkout's own, unless the owner allowed another (BHT_CLI_ALLOWED_REPOS).
if [ -z "$REPO" ]; then
  REPO='{owner}/{repo}'
else
  [[ $REPO =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "--repo must be owner/name, not '$REPO'"
  [[ ${REPO%%/*} =~ ^\.+$ || ${REPO##*/} =~ ^\.+$ ]] && die "--repo must be owner/name, not '$REPO'"
  origin=$(git -C "${CLAUDE_PROJECT_DIR:-$PWD}" remote get-url origin 2>/dev/null || true)
  slug=''
  [[ $origin =~ ^(https://([^@/]+@)?|git@|ssh://([^@/]+@)?)github\.com[:/]([^/]+/[^/]+)$ ]] && slug="${BASH_REMATCH[4]%.git}"
  ok=''
  [ -n "$slug" ] && [ "$(lower "$slug")" = "$(lower "$REPO")" ] && ok=1
  for allowed in $(printf '%s' "${BHT_CLI_ALLOWED_REPOS:-}" | tr ',' ' '); do
    [ "$(lower "$allowed")" = "$(lower "$REPO")" ] && ok=1
  done
  [ -n "$ok" ] || die "this script acts only on the checkout's own repo${slug:+ ($slug)}, not on $REPO; the owner can list another in BHT_CLI_ALLOWED_REPOS"
fi

# The gate labels: the two gates, always, plus any templates/labels.json marks humanOnly (the file is editable
# in a repo's own copy, so it can add a gate and never lift one).
GATES="design-approved contract-approved"
HERE="$(cd "$(dirname "$0")" && pwd)"
for f in "$HERE/../templates/labels.json" "$HERE/../../bht-team/templates/labels.json"; do
  if [ -f "$f" ]; then
    found=$(awk '/"humanOnly"[[:space:]]*:[[:space:]]*true/ && match($0, /"name"[[:space:]]*:[[:space:]]*"[^"]*"/) { s = substr($0, RSTART, RLENGTH); sub(/^"name"[[:space:]]*:[[:space:]]*"/, "", s); sub(/"$/, "", s); print s }' "$f")
    [ -n "$found" ] && GATES="$GATES $found"
    break
  fi
done

# Check every label before anything changes.
UNSAFE='[^ -~]'
for l in ${ADD[@]+"${ADD[@]}"} ${REMOVE[@]+"${REMOVE[@]}"}; do
  if [[ $l =~ $UNSAFE || $l == *[%?#/]* || -z $l ]]; then
    die "refusing the label '$(printf '%s' "$l" | tr -c ' -~' '?')': only printable ASCII without % ? # / is accepted"
  fi
  key=$(lower "$l")
  key="${key#"${key%%[![:space:]]*}"}"; key="${key%"${key##*[![:space:]]}"}"
  for g in $GATES; do
    [ "$key" = "$(lower "$g")" ] && die "refusing '$l': it is a human-only gate label, the owner's to change." 3
  done
done

# --check stops here: every refusal above has been made, and nothing has been written.
[ -z "$CHECK" ] || { echo "issue-labels.sh: these labels are accepted"; exit 0; }

encode() {
  local s="$1" out='' c i
  for ((i = 0; i < ${#s}; i++)); do
    c="${s:i:1}"
    case "$c" in
      [A-Za-z0-9._~-]) out+="$c" ;;
      *) out+=$(printf '%%%02X' "'$c") ;;
    esac
  done
  printf '%s' "$out"
}

for l in ${REMOVE[@]+"${REMOVE[@]}"}; do
  if ! err=$(gh api -X DELETE "repos/$REPO/issues/$N/labels/$(encode "$l")" 2>&1 >/dev/null); then
    case $err in
      *"Label does not exist"*) ;; # the issue lacks the label
      *) die "removing '$l' failed: $err" 1 ;;
    esac
  fi
done
if [ ${#ADD[@]} -gt 0 ]; then
  args=(); for l in "${ADD[@]}"; do args+=(-f "labels[]=$l"); done
  gh api -X POST "repos/$REPO/issues/$N/labels" "${args[@]}" >/dev/null
fi
now=$(gh api "repos/$REPO/issues/$N" --jq '[.labels[].name]|join(", ")') || die "could not read the labels back" 1
echo "issue #$N labels now: $now"
