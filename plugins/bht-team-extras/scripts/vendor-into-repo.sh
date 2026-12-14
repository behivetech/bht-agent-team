#!/usr/bin/env bash
# Copy the team into a repo's own .claude/ folder so it loads anywhere the repo is cloned,
# cloud sessions included, with no plugin install. Re-run after every change to this repo;
# the copies are generated and must not be edited in place.
#
# Usage: vendor-into-repo.sh <path-to-repo-checkout>
#
# What it writes in the target repo:
#   .claude/agents/<name>.md            the agents (bare names: ux, frontend, reviewer, security-reviewer, re-reviewer, ...)
#   .claude/skills/<name>/              the skills except setup-project, with their reference files (bare names: /work-issue, /status, ...)
#   .claude/bht-team/scripts/           the hook scripts
#   .claude/bht-team/VENDORED           marker with the source commit
#   .claude/bht-team/mcp/, templates/   the bht-cli MCP server and the labels it guards
#   .claude/bht-profile.md              the guide to the repo profile (never the profile itself)
#   .mcp.json                           a bht-cli entry merged in, other servers kept
#   .prettierignore                     one line so lint-staged never rewrites the bundle
#   .claude/settings.json               hooks merged in; the bht-team plugin disabled for this repo
set -eu
TARGET="${1:?usage: vendor-into-repo.sh <repo path>}"
# This plugin's folder (plugins/bht-team-extras), and the core plugin's beside it (plugins/bht-team): the
# agents, skills, hooks and templates are the core's; the server and the scripts beyond the hooks are this one's.
# Both sit under plugins/ in a checkout of the repo and in the npm package.
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CORE="$(cd "$HERE/../bht-team" 2>/dev/null && pwd)" || { echo "the bht-team plugin's folder is not beside $HERE: run this from a checkout of behivetech/bht-agent-team" >&2; exit 1; }
[ -d "$TARGET/.git" ] || [ -f "$TARGET/.git" ] || { echo "$TARGET is not a git checkout" >&2; exit 1; }

# Rewrite plugin-only references for the vendored copies:
#   bht-team:<name>        -> <name>            (agents and skills lose the plugin namespace;
#   bht-team-extras:<name> -> <name>             the extras plugin's too)
#   mcp__plugin_bht-team-extras_bht-cli__ -> mcp__bht-cli__  (plugin MCP tool names -> project MCP tool names)
#   ${CLAUDE_PLUGIN_ROOT}  -> ${CLAUDE_PROJECT_DIR}/.claude/bht-team
rewrite() { sed -e 's/mcp__plugin_bht-team-extras_bht-cli__/mcp__bht-cli__/g' -e 's/bht-team-extras:/''/g' -e 's/bht-team:/''/g' -e 's#\${CLAUDE_PLUGIN_ROOT}#${CLAUDE_PROJECT_DIR}/.claude/bht-team#g' "$1"; }

mkdir -p "$TARGET/.claude/agents" "$TARGET/.claude/skills" "$TARGET/.claude/bht-team/scripts"
for f in "$CORE"/agents/*.md; do rewrite "$f" > "$TARGET/.claude/agents/$(basename "$f")"; done
for d in "$CORE"/skills/*/ "$HERE"/skills/*/; do
  n=$(basename "$d")
  # setup-project is the one-time per-repo bootstrap and runs from the plugin; it has no place in a repo's copy.
  [ "$n" = "setup-project" ] && continue
  # The whole skill folder, stale files removed. SKILL.md is rewritten for bare names; reference
  # files (setup-guides/guides/*.md) are copied as they are, because they are written for people
  # and say themselves what differs in a vendored repo. Symlinks are copied as their target.
  rm -rf "$TARGET/.claude/skills/$n"
  mkdir -p "$TARGET/.claude/skills/$n"
  rewrite "$d/SKILL.md" > "$TARGET/.claude/skills/$n/SKILL.md"
  (cd "$d" && find . \( -type f -o -type l \) ! -path '*/.*' ! -path ./SKILL.md | sed 's#^\./##') | while IFS= read -r rel; do
    mkdir -p "$TARGET/.claude/skills/$n/$(dirname "$rel")"
    cp -pL "$d/$rel" "$TARGET/.claude/skills/$n/$rel"
  done
done
# Scripts the plugin once copied and has since dropped. Each is named: nothing else in the folder is removed.
rm -f "$TARGET/.claude/bht-team/scripts/filter-test-output.py"
for f in "$CORE"/scripts/*.sh "$HERE"/scripts/*.sh "$HERE"/scripts/*.py; do
  case "$(basename "$f")" in vendor-into-repo.sh|setup-project.sh) continue ;; esac
  rewrite "$f" > "$TARGET/.claude/bht-team/scripts/$(basename "$f")"
  chmod +x "$TARGET/.claude/bht-team/scripts/$(basename "$f")"
done
# The MCP server: the launcher and the committed bundle (dist/index.js has every dependency in it),
# so the copy needs no install. It lands as mcp/bundle/index.js because nearly every repo gitignores
# dist/; the launcher looks there first. It finds scripts/ and templates/ relative to itself, so
# keep the same layout under .claude/bht-team/. Build first (pnpm --dir mcp build) after changes.
[ -f "$HERE/mcp/dist/index.js" ] || { echo "mcp/dist/index.js missing: run pnpm --dir mcp install && pnpm --dir mcp build" >&2; exit 1; }
rm -rf "$TARGET/.claude/bht-team/mcp"
mkdir -p "$TARGET/.claude/bht-team/mcp/bundle" "$TARGET/.claude/bht-team/templates"
cp -R "$HERE/mcp/bin" "$TARGET/.claude/bht-team/mcp/"
cp "$HERE/mcp/dist/index.js" "$TARGET/.claude/bht-team/mcp/bundle/index.js"
# Most repos run prettier --write on every staged file; it must never touch the bundle.
if grep -q '"prettier"' "$TARGET/package.json" 2>/dev/null || ls "$TARGET"/.prettierrc* "$TARGET"/prettier.config.* >/dev/null 2>&1; then
  if ! grep -qxF '.claude/bht-team/mcp/bundle/' "$TARGET/.prettierignore" 2>/dev/null; then
    # A trailing newline first, or the line would be glued to the file's last line.
    [ ! -s "$TARGET/.prettierignore" ] || [ -z "$(tail -c1 "$TARGET/.prettierignore")" ] || printf '\n' >> "$TARGET/.prettierignore"
    printf '.claude/bht-team/mcp/bundle/\n' >> "$TARGET/.prettierignore"
  fi
fi
cp "$CORE/templates/labels.json" "$CORE/templates/bht-profile.schema.json" "$TARGET/.claude/bht-team/templates/"
python3 -I - "$TARGET/.mcp.json" <<'PY'
import json, os, sys
path = sys.argv[1]
config = json.load(open(path)) if os.path.exists(path) else {}
config.setdefault("mcpServers", {})["bht-cli"] = {
    "command": "bash",
    "args": ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht-team/mcp/bin/bht-cli.sh"],
    "timeout": 660000,
}
json.dump(config, open(path, "w"), indent=2)
open(path, "a").write("\n")
PY

# The profile guide is generic, so it is refreshed here. The profile and the compliance doc are
# the repo's own answers: this script never writes .claude/bht-profile.json or the compliance doc.
cp "$CORE/templates/bht-profile.md.template" "$TARGET/.claude/bht-profile.md"
# The source commit, or the package version when this script runs from the npm package (not a git
# checkout). A repo that uses `npx @behivetech/agent-team init` gets its copy that way instead.
SOURCE="$(git -C "$HERE" rev-parse --short HEAD 2>/dev/null || true)"
[ -z "$SOURCE" ] || SOURCE="commit $SOURCE"
[ -n "$SOURCE" ] || SOURCE="version $(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$HERE/../../package.json" 2>/dev/null || echo unknown)"
printf 'Generated by bht-agent-team/plugins/bht-team-extras/scripts/vendor-into-repo.sh from %s on %s.\nDo not edit these copies; change behivetech/bht-agent-team and re-run the script.\n' \
  "$SOURCE" "$(date -u +%Y-%m-%d)" > "$TARGET/.claude/bht-team/VENDORED"

# Hooks: merge into the repo's .claude/settings.json and switch the plugin off for this repo
# so the agents, skills and hooks do not load twice on a machine that also has the plugin.
rewrite "$CORE/hooks/hooks.json" > "$TARGET/.claude/bht-team/hooks.json"
python3 -I - "$TARGET/.claude/settings.json" "$TARGET/.claude/bht-team/hooks.json" <<'PY'
import json, re, sys, os
settings_path, hooks_path = sys.argv[1], sys.argv[2]
settings = json.load(open(settings_path)) if os.path.exists(settings_path) else {}
hooks = json.load(open(hooks_path))["hooks"]
merged = settings.setdefault("hooks", {})
# An earlier vendoring wrote its own entries. Those this release no longer ships (a hook that was
# dropped, or the same script under a command written another way) go first, or the hook would run twice.
# Only an entry that runs a script the plugin has wired as a hook counts as one of its own: a repo
# may point its own hook at another copied script (issue-labels.sh, say), and that entry stays.
shipped = {h.get("command") for groups in hooks.values() for g in groups for h in g["hooks"]}
ours = re.compile(r"/\.claude/bht-team/scripts/(welcome-once\.sh|update-notice\.sh|guard-lint-config\.sh|lint-on-write\.sh"
                  r"|filter-test-output\.sh|filter-test-output\.py|run-hook\.sh)(?![\w.-])")
for event in list(merged):
    groups = []
    for g in merged[event]:
        own = [h for h in g.get("hooks", []) if ours.search(str(h.get("command", ""))) and h.get("command") not in shipped]
        if own:
            g = {**g, "hooks": [h for h in g["hooks"] if h not in own]}
        if not own or g["hooks"]:
            groups.append(g)
    if groups:
        merged[event] = groups
    else:
        del merged[event]
for event, groups in hooks.items():
    existing = merged.setdefault(event, [])
    have = {h.get("command") for g in existing for h in g.get("hooks", [])}
    for g in groups:
        g = {k: v for k, v in g.items()}
        g["hooks"] = [h for h in g["hooks"] if h.get("command") not in have]
        if g["hooks"]:
            existing.append(g)
settings.setdefault("enabledPlugins", {})["bht-team@bht-agent-team"] = False
settings["enabledPlugins"]["bht-team-extras@bht-agent-team"] = False
json.dump(settings, open(settings_path, "w"), indent=2)
open(settings_path, "a").write("\n")
PY
rm "$TARGET/.claude/bht-team/hooks.json"
rm -rf "$TARGET/.claude/skills/setup-project"
echo "vendored into $TARGET/.claude (agents: $(ls "$CORE"/agents | wc -l | tr -d ' '), skills: $(ls -d "$TARGET"/.claude/skills/*/ | wc -l | tr -d ' '))"
echo "names in this repo: agents pm, ux, frontend, backend, reviewer, security-reviewer, re-reviewer, test-runner, e2e-runner, qa; skills /work-issue, /plan-epic, /audit-planning, /plan-feature, /refine-issue, /status, /qa-release, /welcome"
