# Changelog

What changed in each release of the BEhive Tech agent team, in plain words, and whether you need to do anything afterwards. Newest first.

To update: `npx @behivetech/agent-team@latest update` (the plugin) or `npx @behivetech/agent-team@latest init --update` (a repo's own copy). It shows the entries below that are new to you before it changes anything.

## 2.1.0

Review rounds got expensive: one pull request ran eleven of them. This flow is built to take four or five.

- **Every opinion in the first round.** The reviewer, the security review on risky changes and Codex's second opinion now all run on the first pushed commit, so every finding comes back at once. Codex used to be asked only after everything else had passed, and what it found then cost further rounds.
- **Fixes aim at the cause, not the cases.** Findings come back grouped by root cause, and a fix round fixes the whole kind with one test that covers it, instead of patching the examples the review happened to list.
- **Two fix rounds, then stop.** After the second, the small items go to one follow-up issue, and anything still broken stops the run and asks you rather than starting a third.
- **A cheaper re-check.** A fresh, smaller agent (`re-reviewer`) checks the fix against the earlier report, instead of the reviewer resuming and re-reading its whole earlier pass.
- **The pull request opens as a draft** before the review, so the last report posts straight to it as its one review and there is no separate publishing run afterwards. Drafts get no CI, so the rounds still cost none.
- **The design stops changing once review starts.** A suggestion that would change it becomes a follow-up issue, and work on auth, secrets or CI gets a short plan review before any code exists, where a design change is cheap.
- **The review fits the risk.** A docs-only or move-only change gets one reviewer pass and nothing else, and the builders no longer review their own diff with `/code-review` when the reviewers are going to run on the same head anyway.

**After updating:** nothing to do. The next `/bht-team:work-issue` run uses the new flow; a repo with its own copy of the team picks it up the next time you run `init --update`.

## 2.0.0

`init` now puts the team in your repo instead of on your computer, through one pull request you review.

- **One command, one pull request:** `npx @behivetech/agent-team init`, run in your repo, shows every file and line it would add and changes nothing until you say yes. It copies the agents, skills and hooks into `.claude/` under their own names, creates the GitHub labels the workflow needs, and opens one pull request. `--dry-run` shows the changes and stops.
- **The pull request is the security review:** its description lists every hook, when it fires, what it reads and writes, whether it touches the network and which secrets it needs (none), and says how to uninstall: revert the commit.
- **Nothing of yours is overwritten:** a file that's already there is skipped, with the difference shown. Your `.claude/settings.json`, `.claude/CLAUDE.md` and `.claude/.gitignore` only get lines added, and the root `CLAUDE.md` isn't touched.
- **Hooks log and fail closed:** every hook run is logged to `.claude/bht/logs/hooks.log` (not committed), and a hook that breaks blocks the action instead of letting it through.
- **`npx @behivetech/agent-team verify`** checks a repo's copy: the files, each hook firing, every agent and skill loading, and the label states an issue walks through (`--live` walks a real sample issue).
- **pnpm is a suggestion:** a repo on npm, yarn or bun gets the reasons for pnpm, never a stop.
- **Nothing left behind:** a change now counts as done only when what it replaced is removed, everything that describes it is updated, and the setup it needs outside the repo is accounted for. The reviewer searches for leftovers on every pull request (old code, scripts, workflows, settings and variables still in place; docs and agent instructions that still describe the old way; a "later" with no reason and no tracking issue; tests of what was removed) and none of them can pass review. The builders clear them before review, and each pull request says what was removed and what is left under **Removed / Left behind**.
- **Repo setup comes with the copy:** the copy includes `/bht-setup-project`, which records the GitHub Project the repo plans in, writes the repo profile and asks about Figma, the QA agent and the release flow. Run it once after the pull request merges (the getting-started list says when), and again with `--refresh` whenever the team says a setting is missing. The CLAUDE.md, profile guide and issue form it writes use the copy's own `bht-` names.
- **Changed:** `init` no longer installs the plugin, asks the setup questions itself or takes `--vendor`. To install the plugin, use the two commands in the README; for the plugin's repo setup, `/bht-team:setup-project`.

**Looking ahead:** the next major release, 3.0.0, changes how a repo is set up and moves the installer, the MCP server and the Codex second opinion into an optional add-on. Version 2 stays available on the `release/2.x` branch for security and breakage fixes; the README (Staying up to date) says how to stay on it.

**After updating:** a repo that has its own copy from `init` updates with `npx @behivetech/agent-team@latest init --update`, which opens a pull request too. With the plugin, nothing changes: `npx @behivetech/agent-team@latest update` works as before. Expect pull requests to carry a short "Removed / Left behind" section, and reviews to hold a pull request until its leftovers are gone.

## 1.0.0

The first public release.

- **The team:** nine agents (planning, design, frontend, backend, review, security review, tests, end-to-end tests and QA) that work through GitHub issues, with you approving at the gates.
- **One-command install:** `npx @behivetech/agent-team init` checks your computer, explains each setup question before asking it, installs the plugin and sets up your repo.
- **A first-session welcome** that explains the team, the standards behind it and what to try first. `/bht-team:welcome` shows it again.
- **Setup guides** written for people who aren't technical, for every step only you can do: GitHub, environment variables, Claude Code on your computer and in the cloud, Vercel, the release train, Figma, the QA agent, npm publishing and updating.
- **Budget-safe by default:** nothing builds, deploys or runs checks on every push. Deploys happen when you ask, and the release train keeps the heavy checks to once per release.
- **Updates on your terms:** releases are versioned. Once a day, a session tells you in one line when a newer one exists; nothing updates on its own.

**After updating:** nothing to do. This is the first versioned release; installs from before it move to 1.0.0 the first time they update.
