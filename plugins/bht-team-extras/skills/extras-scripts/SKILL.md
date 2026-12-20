---
name: extras-scripts
description: Where the scripts of the optional bht-team-extras plugin are, so a bht-team agent or skill can run one - the Codex second opinion (codex-review.sh), the npm publishing helpers (npm-publish-batches.sh, npm-trust-all.sh) and the project sync script setup copies into a repo (project-sync.py). Load it when a bht-team agent or skill names one of these scripts.
user-invocable: false
---

The core `bht-team` plugin names these scripts but does not carry them: they need programs on the computer (python3, gh, npm, the Codex CLI), so they live in this optional plugin. Each path below is this plugin's own folder. Run each one exactly as the agent or skill that sent you here says, from the repo root.

| Script | Path | Used by |
| --- | --- | --- |
| The Codex second opinion | `${CLAUDE_PLUGIN_ROOT}/scripts/codex-review.sh` | the reviewer agent, section 6, when the profile names `secondOpinion.tool: codex` |
| Trusted publishers on every package | `${CLAUDE_PLUGIN_ROOT}/scripts/npm-trust-all.sh` | the npm-publishing skill, part C |
| Publishing in batches of 9 (a safe pace from experience, not a documented npm limit) | `${CLAUDE_PLUGIN_ROOT}/scripts/npm-publish-batches.sh` | the npm-publishing skill, part D |
| The project sync script for cloud sessions | `${CLAUDE_PLUGIN_ROOT}/scripts/project-sync.py` | setup-project's `repo-setup.md`: copied to `.github/bht-project-sync.py` |

The two npm scripts work with npm, pnpm, yarn and bun workspaces, using the package manager the repo profile names (else the lockfile's). The batch script, without `--dry-run`, publishes nothing unless the checkout is exactly the tip of `branches.production` (read from the remote default branch's profile, with no uncommitted or untracked files, checked again before each package), and refuses a package whose registry is not registry.npmjs.org over https unless `--registry-ok <host>` names it (a bare host means https; `http://host:port` allows http). It also refuses `publishConfig` keys it does not read and registry settings in a package's own config file, passes the registry as the scope's too, and checks the manager's dry run against it before each publish. The checkout is checked before any package manager runs. A dry run needs the registry reachable to tell what is already published. `npm-trust-all.sh` has the same checks. `_npm-guard.sh` is a helper those two load, not a script to run. Its pace, at most 9 packages per batch and about 10 minutes between batches, is a safe pace learned from experience, not a limit npm documents; it is kept because it costs minutes where an account lock costs days. Run them only on the owner's yes for the release.

The bht-cli server of this plugin offers the Codex second opinion as the `codex_review` tool too; where its tools are listed in the session, the tool is the first choice, as the reviewer says.
