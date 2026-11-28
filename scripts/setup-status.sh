#!/usr/bin/env bash
# Read-only: what the agent team has set up in a repo and what it hasn't yet, read from its
# CLAUDE.md sections and .claude/bht-profile.json. Each line: "done" or "todo", the item, and for
# a todo the guide that sets it up (paths relative to the plugin's skills/ folder).
# The same checks as the end of setup-project.sh; the welcome skill and anyone else can run it.
# Usage: setup-status.sh [<repo checkout path>]
set -u
DIR="${1:-.}"
C="$DIR/CLAUDE.md"
done_() { printf 'done\t%s\n' "$1"; }
todo() { printf 'todo\t%s\t%s\n' "$1" "$2"; }
line() { grep -m1 "^- $1" "$C" | sed "s/^- $1 *//"; }
# "<item>: <value>", or just "<item>" when the section has no such line.
chosen() { v="$(line "$2")"; done_ "$1${v:+: $v}"; }
# A repo that carries its own copy of the team (vendor-into-repo.sh) has no setup-project skill and
# the plugin is off there, so setup-project runs from a computer with the plugin installed.
if [ -f "$DIR/.claude/bht-team/VENDORED" ]; then
  # Split so vendor-into-repo.sh's rewrite, which drops the plugin prefix, leaves the plugin's command name whole.
  SETUP="run /bht-team"":setup-project <owner/repo> on a computer with the plugin installed (this repo carries its own copy of the team; setup-guides/guides/cloud-environment.md)"
else
  SETUP="run /bht-team:setup-project <owner/repo> in this repo"
fi

if [ ! -f "$C" ]; then
  todo "CLAUDE.md and the team's setup" "$SETUP"
  exit 0
fi
done_ "CLAUDE.md"
if [ -f "$DIR/.claude/bht-profile.json" ]; then done_ "Repo profile (.claude/bht-profile.json)"
else todo "Repo profile (.claude/bht-profile.json)" "$SETUP"; fi
if ! grep -q '^## Agent team' "$C"; then todo "The Agent team section in CLAUDE.md" "$SETUP"
else done_ "The Agent team section in CLAUDE.md"; fi
if ! grep -q '^## Projects' "$C" || grep -q '<owner>/<number>' "$C"; then
  todo "GitHub Project (planning stops until CLAUDE.md '## Projects' names one)" "setup-guides/guides/github.md, part F"
else done_ "GitHub Project"; fi
if ! grep -q '^## Deploy$' "$C" || grep -q 'Host: <Vercel' "$C"; then todo "Hosting" "setup-guides/guides/vercel.md"
else chosen "Hosting" "Host:"; fi
if ! grep -q '^## Design' "$C" || grep -q 'Figma: <on or off>' "$C" ||
  { grep -q '^- Figma: on' "$C" && grep -q 'Design file: <' "$C"; }; then todo "Design step (Figma on or off)" "setup-guides/guides/figma.md"
else chosen "Design step (Figma)" "Figma:"; fi
if ! grep -q '^## Component registry' "$C" || grep -q 'Component registry: <owner/repo' "$C"; then todo "Component registry (your own, or off)" "$SETUP"
else chosen "Component registry" "Component registry:"; fi
if ! grep -q '^- Flow: ' "$C" || grep -q 'Flow: <release train' "$C"; then todo "Branch and release flow" "setup-guides/guides/release-train.md"
else chosen "Branch and release flow" "Flow:"; fi
if grep -q '^- Publishes to npm: ' "$C" && ! grep -q 'Publishes to npm: <no' "$C"; then chosen "Publishes to npm" "Publishes to npm:"
else todo "Publishing to npm (only if this repo publishes packages)" "npm-publishing/SKILL.md"; fi
if ! grep -q '^## Release and QA' "$C" || grep -q 'QA agent: <on or off>' "$C"; then todo "QA agent (on or off)" "setup-guides/guides/qa-agent.md"
else chosen "QA agent" "QA agent:"; fi
