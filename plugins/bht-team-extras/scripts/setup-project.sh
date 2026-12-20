#!/usr/bin/env bash
# The installer's `update` command runs this; the setup-project skill does not (it sets a repo up in a
# conversation, with no script). Creates the labels, adds the feature issue template, the guide to the
# repo profile, the compliance doc template, and a CLAUDE.md from the template if none exists. It never
# writes the profile itself: /bht-team:setup-project writes it (version 2), on the owner's yes. Safe to re-run (--refresh). The branch flow, the design
# step, QA and hosting are profile keys the skill asks about, so this script says nothing of them.
# The project sync workflow is copied only on the owner's yes: --project-sync asks for it, and a repo that
# already has it gets the current copy. Otherwise the script adds no workflow and says so in one line.
# Usage: setup-project.sh <owner/repo> [<local checkout path>] [--refresh] [--project-sync]
set -eu
# --refresh is the skill's word for "run it again"; the script is idempotent either way.
PROJECT_SYNC=0
ARGS=(); for a in "$@"; do
  case "$a" in --refresh) ;; --project-sync) PROJECT_SYNC=1 ;; *) ARGS+=("$a") ;; esac
done
set -- ${ARGS[@]+"${ARGS[@]}"}
REPO="${1:?usage: setup-project.sh <owner/repo> [<path>] [--refresh] [--project-sync]}"
DIR="${2:-.}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
# The team's templates: beside scripts/ in a repo's own copy of the team (.claude/bht), else in the core
# bht-team plugin's folder next to this one (plugins/ in a checkout of the repo and in the npm package).
TEAM="$HERE"
[ -d "$TEAM/templates" ] || TEAM="$(cd "$HERE/../bht-team" 2>/dev/null && pwd)" || TEAM="$HERE"

# Every stop ends with the help line, and names the setup guide that fixes it when one does
# (skills/setup-guides/guides/), so an owner who isn't technical is never left with a bare error.
fail() { # <what went wrong> [<guide>]
  echo "setup-project stopped: $1" >&2
  [ -z "${2:-}" ] || echo "Guide: setup-guides: $2" >&2
  echo "Stuck? BEhive Tech can help: https://www.behivetech.com/contact" >&2
  exit 1
}
command -v gh >/dev/null 2>&1 || fail "gh, the GitHub CLI, is not installed." "github.md (part A)"
command -v python3 >/dev/null 2>&1 || fail "python3 is not installed; reading the labels needs it."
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
for l in json.load(open(sys.argv[1])): print("\t".join([l["name"], l["color"], l["description"]]))' "$TEAM/templates/labels.json")" ||
  fail "templates/labels.json could not be read; the lines above say why."
while IFS=$'\t' read -r name color desc; do
  gh label create "$name" --repo "$REPO" --color "$color" --description "$desc" --force >/dev/null ||
    fail "could not create the label $name on $REPO (the signed-in account needs write access to the repo)." "github.md (part A)"
  echo "  $name"
done <<< "$LABELS"

mkdir -p "$DIR/.github/ISSUE_TEMPLATE"
# feature.yml is a common name, so one already there is replaced only when it is the team's own: it
# starts with the team's marker line, or it is the 1.0.0 copy, which had no marker. Anything else is the owner's.
TEAM_TEMPLATE="$TEAM/templates/.github/ISSUE_TEMPLATE/feature.yml"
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
cp "$TEAM/templates/bht-profile.md.template" "$DIR/.claude/bht-profile.md"
# The profile is written in the setup conversation (version 2), on the owner's yes. This script knows only
# the old format, so it never writes one: it leaves the file as it is, or its absence, and says so.
if [ -f "$DIR/.claude/bht-profile.json" ]; then
  echo "Profile: $DIR/.claude/bht-profile.json was left as it is; /bht-team:setup-project (/bht-setup-project in a repo with its own copy of the team) keeps it up to date."
else
  echo "Profile: none yet. Run /bht-team:setup-project (/bht-setup-project in a repo with its own copy of the team) in a Claude Code session to write it."
fi
if [ ! -f "$DIR/.claude/bht-compliance.md" ]; then
  cp "$TEAM/templates/bht-compliance.md.template" "$DIR/.claude/bht-compliance.md"
  echo "Compliance doc: $DIR/.claude/bht-compliance.md created from template; fill it in"
fi

# Project placement from cloud sessions: the dispatch-only relay workflow and the script it runs. A workflow
# goes into a repo only on the owner's yes (--project-sync), or as a refresh of the copy the repo already has.
SYNC_WORKFLOW="$DIR/.github/workflows/bht-project-sync.yml"
SYNC_SCRIPT="$DIR/.github/bht-project-sync.py"
# The workflow alone decides a refresh: a leftover script without it does not bring the workflow back.
if [ "$PROJECT_SYNC" = 1 ] || [ -f "$SYNC_WORKFLOW" ]; then
  mkdir -p "$DIR/.github/workflows"
  cp "$TEAM/templates/.github/workflows/bht-project-sync.yml" "$SYNC_WORKFLOW"
  cp "$HERE/scripts/project-sync.py" "$SYNC_SCRIPT"
  echo "Project sync: $SYNC_WORKFLOW and $SYNC_SCRIPT (commit both)"
  echo "  Cloud sessions place issues in your GitHub Project through it once the BHT_PROJECT_TOKEN repo secret exists (setup-guides: github.md, part E)."
  echo "  Free baseline: in the Project, open Workflows, turn on Auto-add to project with the filter is:issue label:epic."
else
  echo "Project sync: not added (this repo has no project sync workflow; /bht-team:setup-project adds it on your yes, or run this script with --project-sync)."
fi

if [ ! -f "$DIR/CLAUDE.md" ]; then
  cp "$TEAM/templates/CLAUDE.md.template" "$DIR/CLAUDE.md"
  echo "CLAUDE.md created from template; fill in the placeholders"
else
  echo "CLAUDE.md exists; add the 'Agent team', 'Repo facts for the agents', 'Projects', 'Deploy', 'Component registry' and 'Release and QA' sections from templates/CLAUDE.md.template if missing"
fi
# A line under `## Projects` that is exactly `- Projects: none` is the owner's answer (a repo that plans without a
# board), not a gap. Any other line, a longer one included, is not the choice. A Windows line ending is ignored.
if awk '{sub(/\r$/, "")} /^## /{inp = ($0 == "## Projects")} inp && $0 == "- Projects: none"{found=1} END{exit !found}' "$DIR/CLAUDE.md"; then
  :
elif ! grep -q '^## Projects' "$DIR/CLAUDE.md" || grep -q '<owner>/<number>' "$DIR/CLAUDE.md"; then
  echo "Projects: CLAUDE.md lists no GitHub Project yet. Planning still runs and places nothing on a board; add '## Projects' (owner/number) to have issues placed."
fi
# '## Component registry' belongs to one component source, `behivetech`, so the line is printed only
# when the profile names that source. Any other value, no value and no profile: nothing to choose.
COMPONENTS="$(python3 -I -c 'import json,sys
try: v = json.load(open(sys.argv[1])).get("components", "")
except Exception: v = ""
print(v if isinstance(v, str) else "")' "$DIR/.claude/bht-profile.json" 2>/dev/null || true)"
case "$COMPONENTS" in
  behivetech | @behivetech | @behivetech/*)
    if ! grep -q '^## Component registry' "$DIR/CLAUDE.md" || grep -q 'Component registry: <owner/repo' "$DIR/CLAUDE.md"; then
      echo "Component registry: not chosen yet. setup-project explains what one is and asks; until then a component no published package covers is built in the app."
    fi ;;
esac
