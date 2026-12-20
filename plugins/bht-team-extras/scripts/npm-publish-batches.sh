#!/usr/bin/env bash
# Publish a workspace's public packages whose current version isn't on npm yet, at most 9 packages per
# batch with 10 minutes 20 seconds between batches. That pace is not a limit npm documents: it is a safe
# pace learned from experience (npm locked an account that published many packages fast, for first
# publishes and updates alike), and it is kept because it costs minutes where a lock costs days
# (npm-publishing skill). It works with npm, pnpm, yarn and bun workspaces, using the package manager
# the repo profile names (`packageManager`), else the lockfile's.
#
# Run it from the repo root, only on the owner's yes for this release. Without --dry-run it publishes
# nothing, and says why, when the working tree has uncommitted changes or the branch is not the profile's
# `branches.production`. It names the registry when that is not registry.npmjs.org. A failed publish stops
# the run; run it again and it starts from the packages that are still missing.
#
# Usage: npm-publish-batches.sh [--dry-run] [--batch-size <1-9>]
set -euo pipefail
BATCH=9
DRY=0
WAIT=620
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --batch-size)
      if [ $# -lt 2 ]; then echo "--batch-size needs a number from 1 to 9" >&2; exit 2; fi
      BATCH="$2"; shift 2 ;;
    -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
case "$BATCH" in
  [1-9]) ;;
  *) echo "--batch-size must be 1 to 9: more than that in one batch is faster than the safe pace this script keeps" >&2; exit 2 ;;
esac

HELPER="$(cd "$(dirname "$0")" && pwd)/npm-workspace-packages.py"
ROOT="$(pwd)"
# Each of these stops the run (set -e) with the helper's own message when it cannot answer, so a failed
# read can never look like "nothing to publish".
MANAGER=$(python3 -I "$HELPER" manager "$ROOT")
list=$(python3 -I "$HELPER" list "$ROOT")
REGISTRY=$(python3 -I "$HELPER" registry "$ROOT")

# A real run publishes only from a clean tree on the profile's production branch; a dry run says what
# a real run would do.
refusal() {
  git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "this folder is not a git checkout, so its branch and tree cannot be checked"; return; }
  local dirty branch want
  dirty=$(git -C "$ROOT" status --porcelain | grep -v '^?? \.claude/worktrees/' || true)
  if [ -n "$dirty" ]; then
    echo "the working tree has uncommitted changes (git status lists them), and a release is published from a clean tree:"
    echo "$dirty" | head -5
    return
  fi
  want=$(python3 -I "$HELPER" production-branch "$ROOT")
  [ -n "$want" ] || want=$(git -C "$ROOT" symbolic-ref --short -q refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##' || true)
  if [ -z "$want" ]; then
    echo "the production branch is not known: set \`branches.production\` in .claude/bht-profile.json"
    return
  fi
  branch=$(git -C "$ROOT" symbolic-ref --short -q HEAD || true)
  if [ "$branch" != "$want" ]; then
    echo "this is ${branch:-a detached HEAD}, and a release is published from the production branch, $want (\`branches.production\` in the profile)"
  fi
}
REASON=$(refusal)
if [ -n "$REASON" ]; then
  if [ "$DRY" -eq 0 ]; then
    echo "Nothing was published: $REASON" >&2
    exit 1
  fi
  echo "Note: a real run would publish nothing: $REASON"
fi

# npm writes warnings (such as "npm warn Unknown project config" for pnpm-only .npmrc keys) to
# stderr, so the answer is read from stdout alone and errors from stderr alone.
ERR=$(mktemp)
trap 'rm -f "$ERR"' EXIT
cannot_ask() {
  echo "Could not ask npm about $1, so nothing was published:" >&2
  cat "$ERR" >&2
  exit 1
}

# The registry a package goes to: the one it names in `publishConfig`, else the manager's. Every one that
# is not registry.npmjs.org is named before anything is published.
OTHER=()
note_registry() {
  # registry.yarnpkg.com is yarn's default name for the npm registry itself.
  case "$1" in *://registry.npmjs.org|*://registry.npmjs.org/*|*://registry.yarnpkg.com|*://registry.yarnpkg.com/*) return 0 ;; esac
  case " ${OTHER[*]-} " in *" $1 "*) ;; *) OTHER+=("$1") ;; esac
  return 0
}
[ -z "$REGISTRY" ] || note_registry "$REGISTRY"

PENDING=(); NEW=()
while IFS=$'\t' read -r name version path override; do
  [ -n "$name" ] || continue
  reg="$REGISTRY"; [ -z "${override:-}" ] || [ "$override" = "-" ] || reg="$override"
  [ -z "$reg" ] || note_registry "$reg"
  if out=$(npm view "$name@$version" version --registry "$reg" 2>"$ERR"); then
    if [ "$out" = "$version" ]; then continue; fi  # this version is already on npm
    # Exit 0 with no version: the package exists and this version isn't out yet.
    if [ -n "$out" ]; then cannot_ask "$name@$version"; fi
  elif ! grep -q 'E404' "$ERR"; then
    cannot_ask "$name@$version"
  fi
  PENDING+=("$name"$'\t'"$version"$'\t'"$path"$'\t'"$reg")
  if ! npm view "$name" name --registry "$reg" >/dev/null 2>"$ERR"; then
    if grep -q 'E404' "$ERR"; then NEW+=("$name"); else cannot_ask "$name"; fi
  fi
done <<<"$list"

if [ "${#OTHER[@]}" -gt 0 ]; then
  echo "Registry: ${OTHER[*]} is not registry.npmjs.org. The packages below are asked about and published there, and the pace kept here was learned on npmjs, so check what that registry allows."
fi
TOTAL=${#PENDING[@]}
if [ "$TOTAL" -eq 0 ]; then
  echo "Nothing to publish: every public package's version is already on npm."
  exit 0
fi
BATCHES=$(( (TOTAL + BATCH - 1) / BATCH ))
echo "Publishing $TOTAL package(s) in $BATCHES batch(es) of at most $BATCH (package manager: $MANAGER)."
if [ "$BATCHES" -gt 1 ]; then
  echo "Waiting 10m20s between batches so npm doesn't lock the account (a safe pace learned from experience, not a limit npm publishes): about $(( (BATCHES - 1) * WAIT / 60 + 1 )) minutes in all."
fi
if [ "${#NEW[@]}" -gt 0 ]; then
  echo "Never published before (trusted publishing can't do a package's first publish; the owner publishes these, or sets them up first): ${NEW[*]}"
fi

i=0
for entry in "${PENDING[@]}"; do
  IFS=$'\t' read -r name version path reg <<<"$entry"
  if [ "$i" -gt 0 ] && [ $(( i % BATCH )) -eq 0 ]; then
    echo "Batch $(( i / BATCH )) of $BATCHES done. Waiting 10m20s before the next one."
    if [ "$DRY" -eq 0 ]; then sleep "$WAIT"; fi
  fi
  if [ "$DRY" -eq 1 ]; then
    echo "would publish $name@$version ($path)"
  else
    echo "publishing $name@$version"
    # The tree and the branch were checked above, so the manager's own git checks are not asked again.
    case "$MANAGER" in
      pnpm) (cd "$path" && pnpm publish --no-git-checks) ;;
      npm) (cd "$path" && npm publish) ;;
      bun) (cd "$path" && bun publish) ;;
      yarn)
        if [ "$(cd "$path" && yarn --version | cut -d. -f1)" = 1 ]; then
          (cd "$path" && yarn publish --non-interactive --new-version "$version" --no-git-tag-version)
        else
          (cd "$path" && yarn npm publish)
        fi ;;
    esac
  fi
  i=$(( i + 1 ))
done
echo "Done: $TOTAL package(s)."
