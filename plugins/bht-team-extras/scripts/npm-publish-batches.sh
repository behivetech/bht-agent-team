#!/usr/bin/env bash
# Publish a pnpm workspace's public packages whose current version isn't on npm yet, at most
# 9 packages per batch with 10 minutes 20 seconds between batches. npm locks accounts that
# publish too many packages too fast, for first publishes and updates alike (npm-publishing skill).
#
# Run it from the repo root, only on the owner's yes for this release. A failed publish stops the
# run; run it again and it starts from the packages that are still missing.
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
    -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
case "$BATCH" in
  [1-9]) ;;
  *) echo "--batch-size must be 1 to 9: npm locks accounts that publish more packages than that at once" >&2; exit 2 ;;
esac

# name<TAB>version<TAB>path for every workspace package that isn't private.
public_packages() {
  pnpm -r ls --depth -1 --json | node -e '
    let s = ""; process.stdin.on("data", d => s += d).on("end", () => {
      for (const p of JSON.parse(s)) {
        if (p.private || !p.name || !p.version) continue;
        console.log([p.name, p.version, p.path].join("\t"));
      }
    });'
}

# Read the listing first: set -e and pipefail stop the run here when pnpm or the parse fails, so a
# failed read can never look like "nothing to publish".
list=$(public_packages)

# npm writes warnings (such as "npm warn Unknown project config" for pnpm-only .npmrc keys) to
# stderr, so the answer is read from stdout alone and errors from stderr alone.
ERR=$(mktemp)
trap 'rm -f "$ERR"' EXIT
cannot_ask() {
  echo "Could not ask npm about $1, so nothing was published:" >&2
  cat "$ERR" >&2
  exit 1
}

PENDING=(); NEW=()
while IFS=$'\t' read -r name version path; do
  [ -n "$name" ] || continue
  if out=$(npm view "$name@$version" version 2>"$ERR"); then
    if [ "$out" = "$version" ]; then continue; fi  # this version is already on npm
    # Exit 0 with no version: the package exists and this version isn't out yet.
    if [ -n "$out" ]; then cannot_ask "$name@$version"; fi
  elif ! grep -q 'E404' "$ERR"; then
    cannot_ask "$name@$version"
  fi
  PENDING+=("$name"$'\t'"$version"$'\t'"$path")
  if ! npm view "$name" name >/dev/null 2>"$ERR"; then
    if grep -q 'E404' "$ERR"; then NEW+=("$name"); else cannot_ask "$name"; fi
  fi
done <<<"$list"

TOTAL=${#PENDING[@]}
if [ "$TOTAL" -eq 0 ]; then
  echo "Nothing to publish: every public package's version is already on npm."
  exit 0
fi
BATCHES=$(( (TOTAL + BATCH - 1) / BATCH ))
echo "Publishing $TOTAL package(s) in $BATCHES batch(es) of at most $BATCH."
if [ "$BATCHES" -gt 1 ]; then
  echo "Waiting 10m20s between batches so npm doesn't lock the account: about $(( (BATCHES - 1) * WAIT / 60 + 1 )) minutes in all."
fi
if [ "${#NEW[@]}" -gt 0 ]; then
  echo "Never published before (trusted publishing can't do a package's first publish; the owner publishes these, or sets them up first): ${NEW[*]}"
fi

i=0
for entry in "${PENDING[@]}"; do
  IFS=$'\t' read -r name version path <<<"$entry"
  if [ "$i" -gt 0 ] && [ $(( i % BATCH )) -eq 0 ]; then
    echo "Batch $(( i / BATCH )) of $BATCHES done. Waiting 10m20s before the next one."
    if [ "$DRY" -eq 0 ]; then sleep "$WAIT"; fi
  fi
  if [ "$DRY" -eq 1 ]; then
    echo "would publish $name@$version ($path)"
  else
    echo "publishing $name@$version"
    (cd "$path" && pnpm publish --no-git-checks)
  fi
  i=$(( i + 1 ))
done
echo "Done: $TOTAL package(s)."
