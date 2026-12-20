---
name: extras-scripts
description: Where the scripts of the optional bht-team-extras plugin are, so a bht-team agent or skill can run one - the Codex second opinion (codex-review.sh), the npm publishing helpers (npm-publish-batches.sh, npm-trust-all.sh) and the project sync script setup copies into a repo (project-sync.py). Load it when a bht-team agent or skill names one of these scripts.
user-invocable: false
---

The core `bht-team` plugin names these scripts but does not carry them: they need programs on the computer (python3, gh, npm, the Codex CLI), so they live in this optional plugin. Each path below is this plugin's own folder. Run each one exactly as the agent or skill that sent you here says, from the repo root.

| Script | Path | Used by |
| --- | --- | --- |
| The second opinion: Codex (on the computer or in its Docker container), a named command, and the guards for Copilot (`--scan`) | `${CLAUDE_PLUGIN_ROOT}/scripts/codex-review.sh` | the reviewer agent, section 6, when the profile names `secondOpinion.tool` `codex`, `command` or `copilot` |
| Trusted publishers on every package | `${CLAUDE_PLUGIN_ROOT}/scripts/npm-trust-all.sh` | the npm-publishing skill, part C |
| Publishing in batches of 9 | `${CLAUDE_PLUGIN_ROOT}/scripts/npm-publish-batches.sh` | the npm-publishing skill, part D |
| The project sync script for cloud sessions | `${CLAUDE_PLUGIN_ROOT}/scripts/project-sync.py` | setup-project's `repo-setup.md`: copied to `.github/bht-project-sync.py` |

`codex-review.sh --build-image` builds the Codex container image (the one command the setup guide `second-opinion.md` shows before it is run); `--print-dockerfile` prints its Dockerfile.

The bht-cli server of this plugin offers the second opinion as the `codex_review` tool too; where its tools are listed in the session, the tool is the first choice, as the reviewer says.
