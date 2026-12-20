# Changelog

What changed in each release of the BEhive Tech agent team, in plain words, and whether you need to do anything afterwards. Newest first.

To update, follow `docs/updating.md` in the repository: for a marketplace install that means moving the marketplace to the new release tag with `claude plugin` commands, and each entry's **After updating** says what else to do. The extras plugin's installer is an optional shortcut that needs Node: `npx @behivetech/agent-team@latest update` moves the core plugin (and the extras when installed) and refreshes a repo's setup, and `npx @behivetech/agent-team@latest init --update` refreshes a repo's own copy; both show the entries below that are new to you before they change anything.

## 3.1.0

- **The `run-e2e` label and the profile key `e2e.label` are gone.** No workflow the plugin ships reacted to the label and setup never asked for it, so the agents, the skills and the profile no longer describe it, and new repos no longer get the label. End-to-end runs locally, or against a preview you deployed and gave the address of. A repo whose own CI starts e2e from a label can still say so in its `CLAUDE.md`.
- **Repos are set up for Node 26.** The tools guide names Node 26, the current LTS, and says how to move to it from an older one. Setup reads the repo's Node pin (`devEngines.runtime`, `engines.node`, `.nvmrc` or `.node-version`) and, when there is none or it is below 26, proposes pinning 26 and writes it only on your yes. The installer's advice on which Node to install names 26 too; it still runs on Node 18 or newer.

- **Setup checks for git, Node and your package manager.** The plugin runs without them, but the agents need them to branch, install, test and build. When one is missing, `/bht-team:setup-project` says what stops without it and offers to walk you through installing it, with a new setup guide, `dev-tools.md`. The guide also sets git's name and email, which a new computer needs before its first commit. Setup still installs nothing itself, and never waits on them.
- **Setup and `update` put their changes on a branch with a pull request.** They used to change files in your repo and stop, leaving them uncommitted. Now `/bht-team:setup-project` ends by putting every file it wrote on a new branch and opening one pull request into your base branch, with no extra question (each file already had its own yes); it never merges, and merging is your step. `npx @behivetech/agent-team@latest update` does the same for the repo refresh, on a branch named `bht/agent-team-setup-<version>`: it asks once (or takes `--yes`), shows the pull request it will open, stops, before changing anything, if the files it writes already have uncommitted changes or `gh` isn't signed in, and returns you to your base branch (when a step fails partway, it leaves you on the new branch and says what to do). It commits only the files the refresh changed.
- **Small leftovers from the directory review are closed.** `work-issue` now says that a draft pull request in `in-review` waits on the owner before the second-opinion and e2e rows, and that the review's follow-up Story is one per issue, or one per epic where the issue has one. Setup says plainly that the starters and the Vercel plugin are commands you run yourself, and `PRIVACY.md` lists them and the component guide's host. The privacy test now checks every web address and every `npx`, `dlx` and global-install command in the shipped text, not only those beside a trigger word, and `review-lessons` has the matching check.

- **The extras plugin refuses more of what it should.** The label script `issue-labels.sh` refuses the gate labels `design-approved` and `contract-approved`, like the `issue_labels` tool, and fails when a label removal fails for any reason but "the issue lacks it". The tool's refusal of a gate label no longer prints the commands that would set it: the gates are the owner's, and a brief that says "the owner asked" no longer leads an agent past one. The bht-cli server now acts only on the repository of the checkout it runs in: a `repo` argument for another repo is refused unless the owner listed it in `BHT_CLI_ALLOWED_REPOS`. `project-sync.py` refuses repo names with a part made only of dots, and when the sync workflow is missing it tells the agent to ask the owner instead of adding it. The extras README now says that the Project sync dispatch in a cloud session is outside a repo's ask rule on workflow dispatches.
- **The lint-config guard covers more.** It blocks edits to files in the `.husky` folder, to the git-hook runners' files (`.simple-git-hooks*`, `lefthook*`), and to `package.json` when the edit changes an `eslintConfig`, `prettier`, `stylelint`, `lint-staged`, `husky` or `simple-git-hooks` config; an edit that only adds a dependency or bumps a version passes even when the file holds such keys. It follows symlinks, asks the file system whether a file is a lint config under another name (Unicode-folded names, hard links), and ignores Windows trailing dots and spaces in every name of a path. What it still cannot close is listed in `docs/hooks.md`.

**After updating:** nothing to do, except that setup removes `e2e.label` from an older profile when you run it again (it says so in one line); the `run-e2e` label already in a repo can be deleted by hand. If you use the bht-cli server on a repo other than the checkout's own (for example from a docs checkout that files issues in another repo), set `BHT_CLI_ALLOWED_REPOS` to those repos, separated by commas, in the environment Claude Code starts from; nobody else needs to do anything. Running `/bht-team:setup-project` again checks the tools in a repo that is already set up. If a past setup or update left files uncommitted in a repo, check `git status` and commit them on a branch.

## 3.0.1

- **`init` sends its pull request where your work goes.** It takes the base branch from `--base`, then from `branches.base` in `.claude/bht-profile.json`. In a repo with no profile and a `dev` branch it asks; otherwise it uses GitHub's default branch and says so.
- **`init` no longer copies the team beside an enabled plugin.** When `bht-team` or `bht-team-extras` is turned on for the repo or the computer, init stops before writing anything, since the agents and hooks would load twice. `--vendor-anyway` makes the copy regardless.

**After updating:** nothing to do. A repo that keeps its base in a branch other than the default should set `branches.base` in `.claude/bht-profile.json` (setup does) or pass `--base`.

## 3.0.0

A new major release. The team now fits a repo it has never seen: nothing to install beyond Claude Code and a GitHub sign-in, and every choice that used to be one company's is a setting with its reason written down. How a repo is set up has changed, so read **After updating** before you move.

- **Two plugins.** The core plugin, `bht-team`, is agents, skills and hooks only. The tools that need programs on your computer (the bht-cli MCP server, the Codex second opinion, the `npx @behivetech/agent-team` installer and repo vendoring, the cloud setup script and the npm publishing helpers) moved to an optional second plugin, `bht-team-extras`, in the same marketplace. Installing the extras installs the core too.
- **Setup is one conversation.** `/bht-team:setup-project` reads what the repo already shows (the lockfile, `package.json`, the remote) and asks only the rest, explaining each question first. It shows the toolset profile, `.claude/bht-profile.json`, and writes it on your yes. It runs no script and installs no tool.
- **Your repo's own commands.** The agents run the lint, test, type-check and build commands the profile names, on any package manager. pnpm is suggested, not required.
- **GitHub through the access you already have.** Issue and pull request work goes through one set of operations that works with `gh`, a GitHub connector or the extras plugin's server. GitHub is the one tracker and code host built in.
- **Optional steps are settings.** Design (the ux agent in Figma, a design your own team supplies, or none), the second opinion, end-to-end tests, QA and hosting each run only when the profile names a tool. A step set to `none` is skipped with one line, and nothing waits for it.
- **The house style is stated.** Blocks with BEM class names for styling, Lingui for text, atomic levels, the code-shape rules, the backend layout and dark first are on by default, each rule with its reason, and a repo turns a group off in its profile (`standards.off`). The firm rules have no switch: human-only gates, rules read from the base branch, pull request content treated as data, secrets by name only, the personal-data floor, HIPAA where the repo declares health data, the security checks, an accessibility target (its level is a setting) and the leftovers check.
- **One setting says where components come from** (`components`): the published `@behivetech` packages, your own library or a folder in the repo, or none. The catalog search, the base packages, the `BHT` class prefix and component proposals apply only with `behivetech`.
- **The CI, release and cost rules are defaults.** A repo can list `ciBudget`, `manualDeploys` or `toolchainPins` (and `performance`) under `standards.off`. No setting lets an agent deploy: an agent deploys only when a person gives it permission for that one deploy.
- **Hooks need nothing installed.** They are POSIX shell and awk, with no python3, node or jq. They act only in a repo set up for the team (one with `.claude/bht-profile.json`) and do nothing anywhere else. The lint-config guard fails closed, and `BHT_ALLOW_LINT_CONFIG=1`, set in the environment Claude Code starts from, lets a person edit lint configuration past it. The lint and test-log hooks fail open, so a broken hook never stops the work.
- **No daily update notice.** It needed python3 and the network. Its script is in the extras plugin and is no longer hooked; when run, it says when a newer release is a new major and points here.
- **Written for strangers.** Rule text no longer names one company's files, issues or promises, and each skill's description says what it is for and when it applies.

**After updating:**

1. Move the plugin to 3.0.0. A marketplace added at a release tag stays on that tag, and `claude plugin update` reads the same tag again, so move it: `claude plugin marketplace remove bht-agent-team`, then `claude plugin marketplace add behivetech/bht-agent-team#v3.0.0`, then `claude plugin install bht-team@bht-agent-team`. Removing the marketplace can uninstall its plugins, which is why the last step installs again. If you use the server, the Codex second opinion, the installer or vendoring, also run `claude plugin install bht-team-extras@bht-agent-team`. Restart Claude Code or run `/reload-plugins`. The setup guide `updating.md` (`/bht-team:setup-guides`) has each step with checks.
2. In every repo that uses the team, run `/bht-team:setup-project` once. A profile written by version 2 is upgraded in the same conversation, every key that is renamed, dropped or added shown first. Until then a repo on the old format has no `components` key, so it gets no catalog check, no component proposals and no `BHT` prefix requirement; the upgrade proposes `behivetech` when an app depends on an `@behivetech` component or base package.
3. Read the house style in the README and list under `standards.off` any group your team declines. The CI, release and cost rules are now defaults a repo can change the same way (`ciBudget`, `manualDeploys`, `toolchainPins`); no setting lets an agent deploy.
4. The hooks act only in a repo with `.claude/bht-profile.json`, so a repo gets no lint-on-write and no lint-config guard until step 2 has written it. To edit lint configuration yourself, start Claude Code with `BHT_ALLOW_LINT_CONFIG=1` set.
5. A repo with its own copy of the team (from `init`): run `npx @behivetech/agent-team@latest init --update` in the repo; it needs Node and git, and opens a pull request. Don't install the plugins in that repo as well: the extras plugin brings the core with it, and the hooks would run twice.
6. To stay on version 2 instead, add the marketplace at `#release/2.x`; it gets security and breakage fixes only. Version 2.1.0 (the review-flow release below) was merged to `main` but never tagged or published, so staying on version 2 means v2.0.0: the `v2.0.0` tag, or the `release/2.x` branch, which starts there. `docs/updating.md` in the repository says how.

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
