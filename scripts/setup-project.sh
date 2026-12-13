#!/usr/bin/env bash
# Prepare a repo for the issue workflow: create the labels, add the feature issue template,
# write the repo profile (detected keys only; never overwrites), its guide, the compliance doc
# template, and a CLAUDE.md from the template if none exists. Safe to re-run (--refresh).
# Usage: setup-project.sh <owner/repo> [<local checkout path>]
set -eu
# --refresh is the skill's word for "run it again"; the script is idempotent either way.
ARGS=(); for a in "$@"; do [ "$a" = "--refresh" ] || ARGS+=("$a"); done
set -- ${ARGS[@]+"${ARGS[@]}"}
REPO="${1:?usage: setup-project.sh <owner/repo> [<path>] [--refresh]}"
DIR="${2:-.}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"

# Every stop ends with the help line, and names the setup guide that fixes it when one does
# (skills/setup-guides/guides/), so an owner who isn't technical is never left with a bare error.
fail() { # <what went wrong> [<guide>]
  echo "setup-project stopped: $1" >&2
  [ -z "${2:-}" ] || echo "Guide: setup-guides: $2" >&2
  echo "Stuck? BEhive Tech can help: https://www.behivetech.com/contact" >&2
  exit 1
}
command -v gh >/dev/null 2>&1 || fail "gh, the GitHub CLI, is not installed." "github.md (part A)"
command -v python3 >/dev/null 2>&1 || fail "python3 is not installed; the repo profile needs it."
gh auth token >/dev/null 2>&1 || fail "gh is not signed in to GitHub." "github.md (part A)"
# Only a 404 means a wrong name or no access; any other failure (network, proxy, rate limit, 5xx)
# shows gh's own message instead of sending the owner to fix a repo name that is right.
if ! GH_OUT="$(gh api "repos/$REPO" --jq .full_name 2>&1)"; then
  case "$GH_OUT" in
    *"HTTP 404"*) fail "$REPO is not reachable with this GitHub sign-in (wrong name, or the signed-in account has no access)." "github.md (Common errors: HTTP 404)" ;;
    *) echo "$GH_OUT" >&2; fail "could not read $REPO from GitHub; the lines above say why." ;;
  esac
fi
[ -d "$DIR" ] || fail "$DIR is not a folder; pass the local checkout of $REPO as the second argument."
# Planning shows an issue's type with GitHub issue types on an organization, title prefixes on a person.
case "$(gh api "repos/$REPO" --jq .owner.type 2>/dev/null || true)" in
  Organization) echo "Owner: an organization; planning uses GitHub issue types (Epic, Feature, Story, Task)" ;;
  User) echo "Owner: a personal account; planning uses the epic label and Epic:/Feature:/Story:/Task: title prefixes" ;;
  *) echo "Owner: unknown; planning reads it again when it runs" ;;
esac
# Any other failing step stops here too, with the help line instead of a bare shell error.
trap 'fail "the step on line $LINENO failed; the lines above say why."' ERR

echo "Labels on $REPO"
# Parsed first, so a broken labels.json stops the script instead of creating no labels quietly.
LABELS="$(python3 -I -c 'import json,sys
for l in json.load(open(sys.argv[1])): print("\t".join([l["name"], l["color"], l["description"]]))' "$HERE/templates/labels.json")" ||
  fail "templates/labels.json could not be read; the lines above say why."
while IFS=$'\t' read -r name color desc; do
  gh label create "$name" --repo "$REPO" --color "$color" --description "$desc" --force >/dev/null ||
    fail "could not create the label $name on $REPO (the signed-in account needs write access to the repo)." "github.md (part A)"
  echo "  $name"
done <<< "$LABELS"

mkdir -p "$DIR/.github/ISSUE_TEMPLATE"
# feature.yml is a common name, so one already there is replaced only when it is the team's own: it
# starts with the team's marker line, or it is the 1.0.0 copy, which had no marker. Anything else is the owner's.
TEAM_TEMPLATE="$HERE/templates/.github/ISSUE_TEMPLATE/feature.yml"
OWN_TEMPLATE="$DIR/.github/ISSUE_TEMPLATE/feature.yml"
if [ ! -f "$OWN_TEMPLATE" ] || head -n 1 "$OWN_TEMPLATE" | grep -q '^# bht-team issue template' ||
  [ "$(python3 -I -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$OWN_TEMPLATE")" = "5c01d7169370712ab0f7ac14c09bdc55aa5c877d11d67f5a5e5a8d3d5762fd43" ]; then
  if [ -f "$OWN_TEMPLATE" ] && ! cmp -s "$TEAM_TEMPLATE" "$OWN_TEMPLATE"; then
    echo "Issue template: $OWN_TEMPLATE replaced with the team's current copy (delete its first line to keep your own edits)"
  else
    echo "Issue template: $OWN_TEMPLATE"
  fi
  cp "$TEAM_TEMPLATE" "$OWN_TEMPLATE"
else
  echo "Issue template: $OWN_TEMPLATE is your own, so it was left as it is. The team's is $TEAM_TEMPLATE; copy over what you want."
fi

mkdir -p "$DIR/.claude"
cp "$HERE/templates/bht-profile.md.template" "$DIR/.claude/bht-profile.md"
REPORT="$(mktemp "${TMPDIR:-/tmp}/bht-profile-report.XXXXXX")"
python3 -I "$HERE/scripts/repo-profile.py" write "$DIR" > "$REPORT" ||
  fail "the repo profile could not be written; the lines above say why (often a malformed .claude/bht-profile.json or package.json)."
echo "Profile: $DIR/.claude/bht-profile.json (detection report: $REPORT)"
if [ ! -f "$DIR/.claude/bht-compliance.md" ]; then
  cp "$HERE/templates/bht-compliance.md.template" "$DIR/.claude/bht-compliance.md"
  echo "Compliance doc: $DIR/.claude/bht-compliance.md created from template; fill it in"
fi

# Project placement from cloud sessions: the dispatch-only relay workflow and the script it runs.
mkdir -p "$DIR/.github/workflows"
cp "$HERE/templates/.github/workflows/bht-project-sync.yml" "$DIR/.github/workflows/bht-project-sync.yml"
cp "$HERE/scripts/project-sync.py" "$DIR/.github/bht-project-sync.py"
echo "Project sync: $DIR/.github/workflows/bht-project-sync.yml and $DIR/.github/bht-project-sync.py (commit both)"
echo "  Cloud sessions place issues in your GitHub Project through it once the BHT_PROJECT_TOKEN repo secret exists (setup-guides: github.md, part E)."
echo "  Free baseline: in the Project, open Workflows, turn on Auto-add to project with the filter is:issue label:epic."

if [ ! -f "$DIR/CLAUDE.md" ]; then
  cp "$HERE/templates/CLAUDE.md.template" "$DIR/CLAUDE.md"
  echo "CLAUDE.md created from template; fill in the placeholders"
else
  echo "CLAUDE.md exists; add the 'Agent team', 'Repo facts for the agents', 'Projects', 'Deploy', 'Design', 'Component registry' and 'Release and QA' sections from templates/CLAUDE.md.template if missing"
fi
if ! grep -q '^## Projects' "$DIR/CLAUDE.md" || grep -q '<owner>/<number>' "$DIR/CLAUDE.md"; then
  echo "Projects: CLAUDE.md lists no GitHub Project yet. Planning stops until '## Projects' names one (owner/number)."
fi
# Hosting: CLAUDE.md '## Deploy' names the host (Vercel, another, or none yet).
if ! grep -q '^## Deploy$' "$DIR/CLAUDE.md" || grep -qE 'Host: (<Vercel|none yet)' "$DIR/CLAUDE.md"; then
  echo "Hosting: not chosen yet. setup-project recommends Vercel with no automatic builds or PR checks and asks (setup-guides: vercel.md)."
fi
# The design step is opt-in too: CLAUDE.md '## Design' says Figma on (with a file link) or off.
if ! grep -q '^## Design' "$DIR/CLAUDE.md" || grep -q 'Figma: <on or off>' "$DIR/CLAUDE.md" ||
  { grep -q '^- Figma: on' "$DIR/CLAUDE.md" && grep -q 'Design file: <' "$DIR/CLAUDE.md"; }; then
  echo "Design: not chosen yet. setup-project explains Figma and asks; until then work-issue won't send needs-design to the ux agent (setup-guides: figma.md)."
fi
# A registry of the owner's own is opt-in: CLAUDE.md '## Component registry' names it, or says off.
if ! grep -q '^## Component registry' "$DIR/CLAUDE.md" || grep -q 'Component registry: <owner/repo' "$DIR/CLAUDE.md"; then
  echo "Component registry: not chosen yet. setup-project explains what one is and asks; until then a component no published package covers is built in the app."
fi
# The branch and release flow: CLAUDE.md '## Release and QA' says 'Flow: release train' or 'Flow: main only'.
if ! grep -q '^- Flow: ' "$DIR/CLAUDE.md" || grep -q 'Flow: <release train' "$DIR/CLAUDE.md"; then
  echo "Release flow: not chosen yet. setup-project explains the release train (dev, release/<version> into staging, staging into main) and the main-only option, and asks (setup-guides: release-train.md)."
fi
# QA is opt-in: the choice lives in CLAUDE.md '## Release and QA' (on with every line filled, or off).
if ! grep -q '^## Release and QA' "$DIR/CLAUDE.md" || grep -q 'QA agent: <on or off>' "$DIR/CLAUDE.md"; then
  echo "QA agent: not chosen yet. setup-project explains it and asks; until then /bht-team:qa-release stops (setup-guides: qa-agent.md)."
fi
