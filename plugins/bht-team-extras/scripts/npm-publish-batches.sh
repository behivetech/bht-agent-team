#!/usr/bin/env bash
# Publish a workspace's public packages whose current version isn't on npm yet, at most 9 packages per
# batch with 10 minutes 20 seconds between batches. That pace is not a limit npm documents: it is a safe
# pace learned from experience (npm locked an account that published many packages fast, for first
# publishes and updates alike), and it is kept because it costs minutes where a lock costs days
# (npm-publishing skill). It works with npm, pnpm, yarn and bun workspaces, using the package manager
# the repo profile names (`packageManager`), else package.json's, else the lockfile's.
#
# Run it from the repo root, only on the owner's yes for this release. Without --dry-run it publishes
# nothing, and says why, unless HEAD is the tip of the production branch as the remote has it (the name is
# `branches.production` in the profile on the remote's default branch: there is no fallback) and the tree is
# clean; the same check is repeated before every publish, against the same commit. Each package goes to the
# registry its manager resolves for it (the package's `publishConfig`, its scope's registry, then the
# manager's), passed to the publish command; any registry other than registry.npmjs.org over https stops
# a real run unless --registry-ok names its host. A failed publish stops the run; run it again and it
# starts from the packages that are still missing.
#
# Before each real publish the package manager is asked, with a dry run, where this package would go (yarn 4 has no
# dry run: its configuration is read again with the publish's environment), and the publish stops when that is not
# the registry that was checked. A dry run of this script asks npm which versions are published, so it needs the
# registry to be reachable. A dry run of a checkout that fails the checks above lists nothing and says so: listing runs the
# package manager there, which executes the checkout's own hooks.
#
# Usage: npm-publish-batches.sh [--dry-run] [--batch-size <1-9>] [--registry-ok <host[:port]>]...
#   --registry-ok names a registry host that is not registry.npmjs.org. A bare host means https; write
#   http://host[:port] to allow plain http.
set -euo pipefail
BATCH=9
DRY=0
WAIT=620
OK_HOSTS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --batch-size)
      if [ $# -lt 2 ]; then echo "--batch-size needs a number from 1 to 9" >&2; exit 2; fi
      BATCH="$2"; shift 2 ;;
    --registry-ok)
      if [ $# -lt 2 ]; then echo "--registry-ok needs a host name, like npm.example.com" >&2; exit 2; fi
      if ! [[ "$2" =~ ^(https?://)?[A-Za-z0-9][A-Za-z0-9.-]*(:[0-9]+)?$ ]]; then
        echo "--registry-ok needs a host name (and port), like npm.example.com (https), or http://host:port, not '$2'" >&2; exit 2
      fi
      OK_HOSTS+=("$2"); shift 2 ;;
    -h|--help) sed -n '2,27p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
case "$BATCH" in
  [1-9]) ;;
  *) echo "--batch-size must be 1 to 9: more than that in one batch is faster than the safe pace this script keeps" >&2; exit 2 ;;
esac

HELPER="$(cd "$(dirname "$0")" && pwd)/npm-workspace-packages.py"
GUARD="$(cd "$(dirname "$0")" && pwd)/_npm-guard.sh"
ROOT="$(pwd)"
# shellcheck source=_npm-guard.sh
. "$GUARD"
# Each of these stops the run (set -e) with the helper's own message when it cannot answer, so a failed
# read can never look like "nothing to publish".
MANAGER=$(python3 -I "$HELPER" manager "$ROOT")

# The checkout is checked before any package manager runs: the manager's answers come from files in this tree.
if ! guard_first; then
  if [ "$DRY" -eq 0 ]; then
    echo "Nothing was published: $GUARD_REASON" >&2
    exit 1
  fi
  echo "Note: a real run would publish nothing: $GUARD_REASON"
  # Listing the packages runs the package manager in this checkout, and that executes the checkout's own code (.pnpmfile.cjs,
  # yarnPath, lifecycle scripts), which a checkout that fails these checks has not earned.
  echo "The package listing was skipped, because the package manager would run this checkout's own hooks (.pnpmfile.cjs, yarnPath, lifecycle scripts) and it failed the checks above."
  exit 0
fi
if [ "$MANAGER" = yarn ]; then
  yarn_path=$(python3 -I "$HELPER" yarn-path "$ROOT")
  if [ -n "$yarn_path" ]; then
    echo "Note: yarn runs the release file this repo commits ($yarn_path, from yarnPath in .yarnrc.yml), so what yarn says about registries comes from that file."
  fi
fi
list=$(python3 -I "$HELPER" list "$ROOT")

# Registries first: a real run goes no further while one package would go somewhere the owner did not name.
allowed() { python3 -I "$HELPER" allowed "$1" ${OK_HOSTS[@]+"${OK_HOSTS[@]}"}; }
STRANGE=(); NAMED=()
while IFS=$'\t' read -r name version path reg where kind; do
  [ -n "$name" ] || continue
  [ "$kind" = npmjs ] && continue
  if allowed "$reg"; then
    NAMED+=("$name -> $reg (set in $where; named with --registry-ok)")
  else
    STRANGE+=("$name -> $reg (set in $where)")
  fi
done <<<"$list"
if [ "${#STRANGE[@]}" -gt 0 ]; then
  echo "Registry: these packages would not go to registry.npmjs.org over https:" >&2
  printf '  %s\n' "${STRANGE[@]}" >&2
  if [ "$DRY" -eq 0 ]; then
    echo "Nothing was published. If that is the registry you mean, run this again with --registry-ok <host> (once per host); otherwise fix where it is set." >&2
    exit 1
  fi
  echo "A real run would stop here unless --registry-ok names the host(s). They are not asked about below." >&2
fi
if [ "${#NAMED[@]}" -gt 0 ]; then
  echo "Registry: these packages go to a registry you named, not registry.npmjs.org over https. The pace kept here was learned on npmjs, so check what that registry allows:"
  printf '  %s\n' "${NAMED[@]}"
fi

# npm writes warnings (such as "npm warn Unknown project config" for pnpm-only .npmrc keys) to
# stderr, so the answer is read from stdout alone and errors from stderr alone.
ERR=$(mktemp)
trap 'rm -f "$ERR"' EXIT
cannot_ask() {
  if grep -qE 'ENOTFOUND|ECONNREFUSED|EAI_AGAIN|ETIMEDOUT|ECONNRESET|EAI_FAIL|network' "$ERR"; then
    echo "Could not reach the registry to ask whether $1 is published (are you offline?), so nothing was published. A dry run needs the registry to be reachable." >&2
  else
    echo "Could not ask npm about $1, so nothing was published: $(grep -m1 -E '^npm (error|ERR!)' "$ERR" | cut -c1-200)" >&2
  fi
  exit 1
}

PENDING=(); NEW=()
while IFS=$'\t' read -r name version path reg where kind; do
  [ -n "$name" ] || continue
  allowed "$reg" || continue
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

TOTAL=${#PENDING[@]}
if [ "$TOTAL" -eq 0 ] && [ "${#STRANGE[@]}" -gt 0 ]; then
  echo "Nothing more is listed: the packages above were not asked about, because a real run would refuse their registry."
  exit 0
fi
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

# Where would this package go? Asked of the manager itself, with the same flags the publish will have.
norm() { local u="${1%/}"; printf '%s' "$u" | tr 'A-Z' 'a-z'; }
publish_one() {
  local name="$1" path="$2" version="$3" reg="$4" scope="" target="" out
  case "$name" in @*/*) scope="${name%%/*}" ;; esac
  cd "$path"
  # The tree and the branch were checked, so the manager's own git checks are not asked again. The registry is passed
  # twice, as the default and as the package's scope registry (a scope's registry beats the default), and where the
  # manager has a dry run it says where the publish would go before the real one is made.
  case "$MANAGER" in
    pnpm)
      local sc=(); [ -n "$scope" ] && sc=("--config.$scope:registry=$reg")
      out=$(pnpm ${sc[@]+"${sc[@]}"} publish --dry-run --no-git-checks --registry "$reg" 2>&1 || true)
      target=$(printf '%s\n' "$out" | sed -n 's/.*→ \(.*\)$/\1/p' | head -1)
      confirm_target "$name" "$target" "$reg" || return 1
      confirm_package "$name" "$version" "$out" || return 1
      pnpm ${sc[@]+"${sc[@]}"} publish --no-git-checks --registry "$reg" ;;
    npm)
      local sc=(); [ -n "$scope" ] && sc=("--$scope:registry=$reg")
      out=$(npm publish --dry-run --registry "$reg" ${sc[@]+"${sc[@]}"} 2>&1 || true)
      target=$(printf '%s\n' "$out" | sed -n 's/.*Publishing to \([^ ]*\) with.*/\1/p' | head -1)
      confirm_target "$name" "$target" "$reg" || return 1
      confirm_package "$name" "$version" "$out" || return 1
      npm publish --registry "$reg" ${sc[@]+"${sc[@]}"} ;;
    bun)
      out=$(bun publish --dry-run --registry "$reg" 2>&1 || true)
      target=$(printf '%s\n' "$out" | sed -n 's/^Registry: \(.*\)$/\1/p' | head -1)
      confirm_target "$name" "$target" "$reg" || return 1
      bun publish --registry "$reg" ;;
    yarn)
      if [ "$(yarn --version | cut -d. -f1)" = 1 ]; then
        # No dry run. The scope's registry goes in the environment, where yarn 1 reads it above its config files.
        if [ -n "$scope" ]; then
          env "npm_config_$scope:registry=$reg" yarn publish --non-interactive --new-version "$version" --no-git-tag-version --registry "$reg"
        else
          yarn publish --non-interactive --new-version "$version" --no-git-tag-version --registry "$reg"
        fi
      else
        # yarn 4 has no dry run and no way to override a scope's registry from the outside: its configuration is read
        # again, with the environment the publish will have, and the publish stops when it names another registry.
        python3 -I "$HELPER" verify "$ROOT" "$path" "$reg" || return 1
        YARN_NPM_PUBLISH_REGISTRY="$reg" yarn npm publish
      fi ;;
  esac
}
# The dry run of npm and pnpm prints a line "📦 name@version": the package that would be published. It must be the one listed.
# bun's dry run prints no such line (only its registry), and yarn has no dry run, so nothing is compared for those two.
confirm_package() {
  local found
  found=$(printf '%s\n' "$3" | sed -n 's/.*📦[[:space:]]*\([^[:space:]]*\).*/\1/p' | head -1)
  if [ -z "$found" ]; then
    echo "Could not tell which package and version $1@$2 would publish (the dry run named none), so it was not published." >&2
    return 1
  fi
  if [ "$found" != "$1@$2" ]; then
    echo "The dry run would publish $found, not $1@$2, the version that was listed, so it was not published." >&2
    return 1
  fi
}
confirm_target() {
  if [ -z "$2" ]; then
    echo "Could not tell where $1 would be published (the dry run named no registry), so it was not published." >&2
    return 1
  fi
  if [ "$(norm "$2")" != "$(norm "$3")" ]; then
    echo "$1 would be published to $2, not to $3, the registry that was checked, so it was not published." >&2
    return 1
  fi
}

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
    # After the waits, the same commit, the same clean tree and the same production tip, or nothing more is published.
    if ! guard_again; then
      echo "Stopped before publishing $name@$version ($i of $TOTAL done): $GUARD_REASON" >&2
      exit 1
    fi
    echo "publishing $name@$version"
    (publish_one "$name" "$path" "$version" "$reg")
  fi
  i=$(( i + 1 ))
done
echo "Done: $TOTAL package(s)."
