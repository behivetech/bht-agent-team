# bht-agent-team

BEhive Tech's agent team as a Claude Code plugin: nine subagents, the GitHub-issue workflow that coordinates them, the standards they follow, and the hooks that enforce them. Install once; every repo on the machine gets it.

You describe a feature. The team plans it into GitHub issues, designs it, agrees the data contract, builds it, reviews it and opens a pull request. You approve at the gates (the design, the contract, the merge) and nothing ships without you.

## Getting started

### What you need

- **A Claude plan that includes Claude Code.** The agents run inside it.
- **A GitHub account and a repository on GitHub.** For this phase the team works only with GitHub: the repo, the issues and the planning board (a GitHub Project) all live there. Other trackers and hosts may come later.
- **React, and pnpm suggested.** The standards and components assume React. pnpm is suggested, not required: the agents run the commands the repo's profile names, whatever its package manager, and Turborepo and workspaces work best with pnpm. For a new app, Next.js with Turborepo is the suggested stack, because the agents carry skills for both; Astro and other React frameworks work, with less built-in guidance.
- **A Mac, Linux, or Windows through WSL.** The hooks are POSIX shell scripts and the other scripts are bash and Python, so plain Windows (PowerShell, or the desktop app without WSL) isn't supported yet. On Windows, install WSL (https://learn.microsoft.com/windows/wsl/install) and keep Claude Code, your tools and your repo inside it.
- **On your computer:** git, Node 18 or newer (22.21 or newer behind a proxy), python3, Claude Code's `claude` command, and `gh` (GitHub's command-line tool) signed in with the `repo` and `project` scopes. `init` itself needs only git and Node, and notes anything else that's missing.

### New to Claude Code?

Start with the Claude desktop app: install it from https://claude.ai/download, sign in, open the **Code** tab and pick your project's folder. The VS Code extension and the `claude` command in a terminal do the same job and share the same settings, so you can switch later. The setup guide `skills/setup-guides/guides/local-claude.md` walks through all three. The installer below runs in a terminal and needs Node, not the `claude` command. To use the plugin instead, add it with the two `/plugin` commands in step 8.

### Install

In your project's folder (a git repository; on GitHub for the labels and the pull request), on its default branch:

```
npx @behivetech/agent-team init
```

It looks at the repo (its GitHub remote and default branch, the package manager, what's already in `.claude/`, the Claude Code version) and prints every file and line it would add. Nothing is written until you type yes. Then it:

- copies the team into `.claude/` under its own names: agents in `.claude/agents/bht/`, skills as `.claude/skills/bht-*/`, and the hook scripts, docs, version record and logs in `.claude/bht/`. A file that's already there and isn't the team's own is never overwritten: it's skipped, with the difference shown.
- only adds lines to the files it shares with you: the hook entries in `.claude/settings.json`, `@bht/STANDARDS.md` in `.claude/CLAUDE.md`, and `bht/logs/` in `.claude/.gitignore`. Your root `CLAUDE.md` and everything outside `.claude/` stay as they are.
- creates the GitHub labels the issue workflow needs, and says which.
- commits on a new branch, pushes it and opens one pull request. Its description is the security review: every hook, when it fires, what it reads and writes, whether it touches the network, which secrets it needs (none), and how to uninstall (revert the commit).

`--dry-run` prints the changes and stops. `--branch <name>` picks the branch (default `bht/agent-team`). `--yes` confirms without a prompt, for scripts; the changes are still printed. A repo on npm, yarn or bun gets a note on why pnpm, never a stop. Without a GitHub remote or a signed-in `gh`, init commits on the branch and leaves the push and the pull request to you.

Every hook runs through `.claude/bht/scripts/run-hook.sh`, which logs each run to `.claude/bht/logs/hooks.log` (gitignored). The hooks act once the repo is set up (`.claude/bht-profile.json` exists); before that they do nothing. From then on the lint-config guard fails closed and every other hook fails open, as the Hooks section below says.

After the pull request is merged:

```
npx @behivetech/agent-team verify
```

It checks the copy: every file there, each hook doing its job and logging (a broken guard blocking, any other broken hook letting the action through), every agent and skill loading, and the labels a sample issue walks through. `--live` walks a real sample issue in GitHub, then closes it. `.claude/bht/GETTING-STARTED.md` has the first prompts to try.

### The plugin instead

To give every repo on a computer the team at once, add the plugin in Claude Code (with the release you want):

```
claude plugin marketplace add behivetech/bht-agent-team#v2.0.0
claude plugin install bht-team@bht-agent-team
```

Use one or the other in a repo: with both, the hooks run twice, so turn the plugin off (`/plugin`) in a repo that carries its own copy.

For local development, add the checkout directory instead: `claude plugin marketplace add /path/to/bht-agent-team`. Plugins from a directory marketplace load in place, so edits apply on `/reload-plugins` without a version bump. A hosted install stays on the release it has until it's updated (Updating, below).

The first Claude Code session after install opens a short welcome: what the team is, the standards behind it, how a feature flows and what you decide at each gate, what this repo has set up and what not yet (with the guide for each), and what to try first. It shows once per computer; `/bht-team:welcome` shows it again.

Once per repo: `/bht-team:setup-project` with the plugin, or `/bht-setup-project` in a repo with its own copy from `init`, sets the repo up in one short conversation. It reads what the repo already shows (the lockfile gives the package manager, `package.json` gives the commands, the remote gives the code host) and asks only what it could not read: the branch flow (the release train, so heavy checks and deploys run once per release, or a simpler main-only flow), the data the repo handles, who designs, QA, hosting and where components come from, explaining each first. A new repo gets the house style and is told so; an existing repo is asked once whether to adopt it or keep its own conventions. It then shows the toolset profile it would write (`.claude/bht-profile.json`) and writes it on a yes; a step set to `none` is skipped with one line and never blocks. It runs no script and installs no tool. After that, each shown before it is written, it creates the workflow labels, the feature issue template, the compliance doc and a starter CLAUDE.md, records the GitHub Projects the repo plans in, and, for a repo on the `@behivetech` components, offers to add the base packages to its React apps and asks whether you want your own component registry (for components no published package covers yet; "no" is fine). A profile written by plugin 2.x is upgraded in the same conversation: every key that would be renamed, dropped or added is shown first.

### The project token (only for cloud sessions)

A board is optional. When the repo names a GitHub Project, planning puts every issue in it; when it names none, planning says so once and goes on. On your computer placement works through your own `gh` sign-in and needs nothing more. A Claude Code cloud session can't make that kind of request, so there the plugin's server starts a small workflow in your repo, and that needs one repository secret, `BHT_PROJECT_TOKEN`; without it, a cloud session skips placement and tells you which issues to place. Create it only if you plan from cloud sessions, when an agent asks for it; the GitHub guide (`skills/setup-guides/guides/github.md`, part E) has every step. The token goes into GitHub's settings page, never into a chat or a file.

### What you can skip

Each of these is optional. Say no (or "later") and the team works without it:

- **Figma.** With the design step off, an issue never waits on a designer. A team with its own designers supplies each design as a link on the issue instead.
- **The QA agent.** Off until you have a staging site and want release checks; a release then reports QA as skipped.
- **Vercel.** Recommended, not required: name another host, or none yet.
- **Codex.** Off unless the profile names it (`secondOpinion`): then the reviewer asks OpenAI's Codex for a second opinion on risky pull requests. Without it the reviewer gives its verdict alone and says once that no second opinion is set up.
- **Your own component registry.** Without one, a component no published package covers is built inside your app.
- **Cloud sessions.** Everything works from your own computer.

### Your computer or the cloud

- **A local session** (the desktop app, VS Code or the terminal) uses the plugin installed on your computer and your own `gh` sign-in. Setup and planning run best here.
- **A cloud session** (Claude Code on the web, and routines) runs on Anthropic's machines and doesn't load plugins from your computer. A repo that should run there carries its own copy of the team (`npx @behivetech/agent-team init`), plus a one-time cloud environment (`skills/setup-guides/guides/cloud-environment.md`). init's copy doesn't include the bht-cli tool server yet, which planning into a GitHub Project needs in the cloud; until it does, `scripts/vendor-into-repo.sh` (Cloud sessions and routines, below) adds it.

### Staying up to date

Nothing updates on its own. When a newer release exists, a session tells you once that day. To see what's new and update a repo's own copy, run `npx @behivetech/agent-team@latest init --update` in its folder; it opens a pull request like the first install. For the plugin, it's `npx @behivetech/agent-team@latest update` (more under Updating, below).

**Staying on version 2.** The next major release, 3.0.0, changes how a repo is set up for the team and moves the tools the plugin bundles today (the installer, the MCP server and the Codex second opinion) into an optional add-on. Version 2 stays available on the `release/2.x` branch, which only gets security and breakage fixes. What to do depends on how you installed:

- **The plugin, added at a release tag** (`#v2.0.0`, as under "The plugin instead"): nothing. It stays on that tag. Don't run `update` once 3.0.0 is out, because it moves the plugin to the newest release.
- **The plugin, to get version 2's fixes as well:** add the marketplace at the branch instead. Removing a marketplace can uninstall its plugins, so install again afterwards:

  ```
  claude plugin marketplace remove bht-agent-team
  claude plugin marketplace add behivetech/bht-agent-team#release/2.x
  claude plugin install bht-team@bht-agent-team
  ```

  A marketplace added at a branch follows that branch, never `main`. A fix reaches you with `claude plugin marketplace update bht-agent-team`, then `claude plugin update bht-team@bht-agent-team`.
- **A repo's own copy** (from `init`): nothing. It changes only when you run `init --update`.

### Stuck?

BEhive Tech can help: https://www.behivetech.com/contact

## The team

| Agent | Model | Job |
| --- | --- | --- |
| `bht-team:pm` | Opus | Breaks plans into Epics, Features, Stories and Tasks (issue types plus sub-issues), places them in the project the repo's CLAUDE.md `## Projects` section assigns and the phase milestone, pushes back on a plan's shape, and audits the planning. Proposes before it creates; no file edits. |
| `bht-team:ux` | Opus | Opt-in: runs only when the profile says the agent designs (`design.by: agent`; setup-project asks). Designs each feature in Figma from the issue, in the file `design.file` names (variables, modes, instances only; the `figma-design-system` skill); posts frames for approval. With `design.by: supplied` the repo's design team supplies each design as a link on the issue, and with `design: none` there is no design gate. No file edits. |
| `bht-team:frontend` | Sonnet | Builds the approved design (the ux agent's frames, or the design the design team supplied) on the approved contract; pushes the branch and returns the PR body. |
| `bht-team:backend` | Sonnet | Contract mode: schema, API, auth as a draft PR. Build mode: implements it, pushes the branch and returns the PR body. |
| `bht-team:reviewer` | Opus | Reviews every pushed branch against the spec, frames, contract and standards before its PR is opened, verifies the other reviewers' findings, reports privately each round and posts the one review when the verdict is clean. Read-only. |
| `bht-team:security-reviewer` | Opus | Security-only pass on high-risk PRs with this team's threat model; returns findings to the reviewer. Read-only. |
| `bht-team:test-runner` | Haiku | Unit tests, lint, types, with the commands the repo's profile names; returns only failures. |
| `bht-team:e2e-runner` | Haiku | Opt-in: runs only when the profile has an `e2e` step. Playwright (or the tool `e2e.tool` names) locally (preferred) or against a preview it is given (it never deploys), or the CI e2e run through the label `e2e.label` names; returns only failures. |
| `bht-team:qa` | Sonnet | Opt-in: runs only when the profile has a `qa` step (setup-project asks). Checks the release PR (`branches.staging` into `branches.production` in the profile) in a real browser against the shipped issues' acceptance criteria and the app's QA notes, running only the smoke steps the release needs when the notes say which ("Which steps a release needs"); posts the QA report and sets `qa-passed` or `qa-failed`. Never merges. |

Each agent keeps its own memory at `~/.claude/agent-memory/<agent>/MEMORY.md`, shared across repos. Tell an agent "save that to your memory" after a correction. Once a week, skim each file: delete stale lines, promote lessons that held into the agent prompt or a skill here, commit.

## The flow

GitHub issues are the handoff. Each agent reads the issue and does one step; a design or contract step ends with a comment (Done, Decisions, Open questions, Next label) and a label move. A build is reviewed before its pull request exists: the builders push the branch and return to `/work-issue`, which runs the review and the fix rounds on the pushed branch with nothing posted, then opens the PR with one review comment (the final verdict) and one handoff comment on the issue. After that the posted verdict stands. A second review on the PR happens only when it is worth it (CI fails and the fix is more than trivial, you ask for changes, or the PR is high-risk), and then follows the same pattern: private rounds, one updated verdict. CI runs only on PRs, so its first result comes after the review; the local hooks have already run lint, tests and type checks before each push. Branches start from the repo's base branch (`branches.base` in `.claude/bht-profile.json`, else the repository's default branch) and PRs target it. When QA is on, a release PR (for example `staging` into `main`) goes `qa-review` ──qa──▶ `qa-passed` or `qa-failed`, and you decide and merge.

Five steps are optional, and each runs only when the profile names a tool for it: the design step (`design`: the ux agent, a design your own team supplies as a link on the issue, or `none`), the second opinion (`secondOpinion`), end-to-end tests (`e2e`), QA (`qa`) and hosting (`hosting`). A step set to `none` is skipped with one line that says so, and nothing waits for it: with `design: none` no issue gets `needs-design` and work goes straight to the build, with `e2e: none` the pull request opens without an end-to-end run, and with `qa` or `hosting` set to `none` `/bht-team:qa-release` reports that step as skipped.

```
needs-design ──ux──▶ design-review ──you: design-approved──┐
                                                          ├─▶ backend build ─▶ frontend build ─▶ review + fix rounds on the branch ─▶ PR opens: in-review ─▶ CI + e2e ─▶ you merge
needs-contract ──backend──▶ contract-review ──you: contract-approved──┘
```

Skills you run:

- `/bht-team:plan-epic <epic idea or plan doc>`: plan one Epic, or every Epic in a plan doc, as a typed tree (Epic, Feature, Story, Task) across the projects the repo's CLAUDE.md `## Projects` section maps, with phases as milestones; outline first, create on your yes. Large plans go to the `pm` agent.
- `/bht-team:audit-planning <epic|milestone|project>`: audit the planning's types, sizes, parents, phases and placement; fix on your yes.
- `/bht-team:plan-feature <idea>`: interview, explore, propose a Feature and its Stories, create on your yes.
- `/bht-team:refine-issue <n>`: turn a thin issue into the full format.
- `/bht-team:work-issue <n>`: drive an issue through design or contract, build, review and fixes until it reaches one of your gates (approval, or a reviewed PR to merge); `--step` does one step only.
- `/bht-team:qa-release <pr>`: run the `qa` agent on the release PR; one report per PR head. It reads `qa` and `hosting` from the profile: with either set to `none` it reports that step as skipped in one line (`QA skipped: the profile names no QA step`, `deploy skipped: the profile names no host`) and says how to turn it on.
- `/bht-team:status`: what is waiting on you, waiting on QA, ready, blocked, stale; epic progress.
- `/bht-team:welcome`: the welcome walkthrough again, including what this repo has set up and what it skips, read from its profile.

For every step only the owner can do (signing `gh` in, a token, a secret, an environment variable, the cloud environment, installing Claude Code, Claude in Chrome, Clerk, Neon), the agents open a guide from `setup-guides` (`/bht-team:setup-guides`) instead of a one-line instruction. Each guide says what the thing is, why it's needed, the exact steps, how to check it worked and what the common errors mean, written for someone who isn't technical.

Skills the agents carry: `issue-spec` (the format and the status flow, and how every agent reads the profile: the optional steps, and the rule groups of the house style a repo can turn off), `seams` (the tracker and code-host operations every agent names instead of a command, with GitHub built in through `gh`, a connector or the plugin's server), `planning-breakdown` (the four issue types and SAFe-derived sizing, sub-issue links, GitHub Projects mapped in the repo's CLAUDE.md `## Projects`, phases as milestones), `coding-standards` (including generators first: scaffold through the repo's generators, never by hand or from a copy), `frontend-standards` and `backend-architecture` (these three are the house style, on by default: every rule gives its reason and names its rule group, `styling`, `atomicLevels`, `codeShape`, `backendLayout` or `darkFirst`, which a repo can turn off in its profile; accessibility, security, personal data and the other rules that are not style hold in every repo and are marked so), `pii-compliance` (every repo, every PR), `hipaa-compliance` (only where the repo or issue names health data), `ci-cd-standards` (defaults a repo can turn off in its profile, each with cost as its reason: a usage budget with nothing on every push, drafts skip CI, timeouts and cancelling concurrency, no automatic deploys; each check once, only on what changed: turbo `--affected`, task inputs, transit nodes, e2e timing, batched pushes, one toolchain pin) and `security-standards` (OWASP ASVS and Top 10, CWE Top 25, CERT, threat modeling, Scorecard and SLSA) and `performance-standards` (a page loads only what it renders, every iframe counts as a whole app, mobile WebKit is the bar, budgets in CI; a default a repo can turn off on request, each rule with its reason) and `review-lessons` (the defects second opinions caught after us), plus `nextjs` (the App Router, server and client components, caching, proxy, metadata, fonts and images, env vars and deploys, for Next.js 16) and `turborepo` (workspaces, tasks, inputs and outputs, `--affected` and filters, caching, transit nodes), each loaded only in a repo that uses it, and `npm-publishing` (scopes, two-factor, trusted publishing and its 2-day first-publish window, provenance, changesets, at most 9 packages per batch 10m20s apart, with `scripts/npm-publish-batches.sh` and `scripts/npm-trust-all.sh`).

## The bht-cli MCP server

`mcp/` is a small MCP server the plugin starts (`.mcp.json`), and vendoring copies into each repo's `.claude/bht-team/mcp/` with an entry in the repo's `.mcp.json`. It exists because the Bash sandbox and the cloud proxy break the commands the agents depend on: `gh` fails TLS in the local sandbox when a command is chained, the cloud proxy rejects GraphQL, and Codex needs network and `~/.codex`. MCP servers run outside the Bash sandbox and the tools call GitHub over REST, so the same tools work locally and in the cloud. It does not get around a cloud session's domain allowlist.

| Tool | Does | Guard |
| --- | --- | --- |
| `repo_profile` | the repo profile next to live detection: missing keys, drift, suggestions | read-only |
| `pr_context`, `pr_diff` | PR base, head, files, checks, reviewer markers; the diff, or only what changed since a sha | read-only |
| `issue_read`, `issue_list`, `github_get` | issues with comments; issues by label; any GET inside the repo's API | read-only; `github_get` stays inside `repos/<repo>/` (the session's repo unless `repo` is given) and refuses traversal and percent-encoding |
| `post_review`, `issue_comment` | a PR review comment; an issue comment | review is COMMENT only, never approve; the reviewer marker is kept as the body's last line (a "Generated by Claude Code" footer after it is moved above, and `pr_context` reads a marker past such a footer) |
| `issue_labels` | add and remove labels | refuses the `humanOnly` labels in `templates/labels.json` |
| `project_add_item`, `project_set_field` | add issues to a GitHub Project and set its fields, a batch per call (`scripts/project-sync.py`) | GraphQL locally; where the proxy refuses GraphQL, one dispatch of the repo's `bht-project-sync.yml` per batch (dispatch-only, `contents: read`, 5-minute timeout, counts-only log, `BHT_PROJECT_TOKEN` in one step), then it waits up to three minutes for the run and reports how it ended; every issue and field is checked before the first write |
| `codex_budget`, `codex_review` | Codex usage and tier; the reviewer's second opinion | everything `scripts/codex-review.sh` enforces |

There is deliberately no "run a command" tool: that would undo the sandbox. Writes are comments, labels and Project placement only; commits, pushes, PR creation and merges stay outside. It is TypeScript, `@modelcontextprotocol/sdk` and `zod`, bundled by tsup. The bundle includes every dependency and `mcp/dist/` is committed, because the plugin and the vendored copies run `dist/index.js` with no `node_modules` beside it. After changing `mcp/src`: `pnpm --dir mcp build`, `pnpm --dir mcp test`, `pnpm --dir mcp check-types`, and commit `dist/` with the source. `bin/bht-cli.sh` finds node even on a bare PATH (the node on PATH, else the newest under `~/.nvm`, else Volta, else pnpm's global runtime from `pnpm runtime set node <v> -g` under `$PNPM_HOME`, `~/.local/share/pnpm` or `~/Library/pnpm`; Node 18 or newer) and passes proxy settings through to node's fetch; when `HTTPS_PROXY`/`HTTP_PROXY` is set it needs Node 22.21 or newer, where `NODE_USE_ENV_PROXY` exists, and refuses an older one instead of failing on every call. Vendoring copies the bundle as `mcp/bundle/index.js`, since nearly every repo gitignores `dist/`, and the launcher looks there first. Codex never gets this server: `codex-review.py` runs it with `--ignore-user-config`. In a vendored repo, interactive sessions ask once before starting a project `.mcp.json` server.

Agents name the tools as `mcp__plugin_bht-team_bht-cli__*` here; the vendor script rewrites that to `mcp__bht-cli__*` for repos.

## Compliance and the Codex second opinion

Each repo carries three files the agents read, all checked in:

- `.claude/bht-profile.json`: the toolset profile (the package manager and the commands, the branches, the tracker and the code host, the optional steps, where components come from, the house style rules that are off, the PR rules and the data the repo handles), schema in `templates/bht-profile.schema.json`. `setup-project` reads what the repo shows and asks for the rest; run again, it fills missing keys and shows drift without overwriting.
- `.claude/bht-profile.md`: the guide to every key (its values, its default, who reads it and what `none` does), copied by `setup-project` and by every vendor run.
- `.claude/bht-compliance.md`: the repo's personal-data inventory, vendors (DPA/BAA), rules and accepted exceptions. `pii-compliance` and `hipaa-compliance` set the floor; this doc holds the specifics.

The reviewer reads the profile and the compliance doc from the base branch, so a PR cannot change its own rules.

A second opinion is off unless the profile names a tool for it: with `"secondOpinion": "none"` (the default) the reviewer gives its verdict alone, says once that no second opinion is set up, and no diff leaves for another company. With `"secondOpinion": { "tool": "codex" }`, when the reviewer finds a PR ready to merge and the PR is high-risk or large, it asks Codex for one outside review through `scripts/codex-review.sh`, then checks each Codex finding itself before reporting it. The script reads the profile on the PR's base branch for itself and sends nothing unless that profile names Codex, so a PR cannot give itself the permission. Beyond that Codex is optional: the script finds the `codex` CLI (`$CODEX_BIN`, `PATH`, or the ChatGPT app), reads the usage snapshot Codex keeps in `~/.codex/sessions`, and runs a full pass, runs a lean pass, or skips depending on the 5-hour and weekly windows (thresholds in the script header). It never sends lockfiles, `.env*`, keys, seeds or fixtures, refuses a diff with a secret-looking string, and refuses health-data repos unless the compliance doc on the base branch records an agreement (BAA) that covers Codex in its vendor table and `CODEX_PHI_ALLOWED=1` is set on the computer. A skip is noted in the review, never a failure. One run does both of Codex's passes, a code review and a security review, each finding tagged `code` or `security`. Where the CLI is missing (cloud sessions) and the repo's profile sets `extras.codex.app` (the Codex GitHub App installed with automatic reviews off, plus a Codex cloud environment for the repo, which its security pass needs), the reviewer runs the same guards with `codex-review.sh <pr> --scan`, asks the App with two comments (`@codex review`, then `@codex security review`; the App answers one command per comment), marks its review `codex=requested`, and a later pass reads the App's answer. The App path is budget-gated too: the local usage snapshot when there is one, a weekly cap on App requests for the whole account, counted from the `@codex review` comments on every repo of `extras.codex.accounts` (`extras.codex.appWeekly`, default 5; past half of it only high-risk PRs ask), and an owner pause (`extras.codex.pausedUntil`). When Codex is skipped for budget and `extras.codex.copilotFallback` is set, the reviewer requests a Copilot review instead and reads it the same way. Neither the App nor Copilot is ever asked about a repo or an issue with health data: both read the whole pull request, and the agreement in the compliance doc covers Codex alone.

Two more reviewers back it: Claude Code's built-in `/code-review high`, which is strongest on error paths and cleanup and which the builder runs on its own diff before its first push, and, on high-risk PRs into the base branch, the `security-reviewer` agent, which follows the shape of Claude Code's `/security-review` but with this team's threat model (agent-pushed branches and tool arguments are untrusted, hardening gaps count). The security-reviewer reports to the reviewer, which verifies every finding before it reaches the builder, and only the final verdict reaches the PR. Leftovers are must-fix: what a change replaced and did not remove, a doc or agent instruction that still describes the old way, outside setup the PR does not account for, a "later" with no event and no tracking issue. The builders clear them before review and state them in the PR body under `Removed / Left behind`. A PR is ready at 0 must-fix: one fix round carries every must-fix in one push, and the should-fix items and nits left over go to one deferred list, fixed in one follow-up. A child PR into a feature branch gets one reviewer pass; the security-reviewer, the second opinion, CI and e2e run once, on the final PR into the base. The `review-lessons` skill, preloaded into both reviewers and both builders, holds every class of defect a second opinion has caught after our reviewer passed a PR, and grows by one line per confirmed finding. The `security-standards` skill (OWASP ASVS 5.0 and Top 10:2025, the 2025 CWE Top 25, SEI CERT rule families, CNCF/STRIDE threat modeling and the Rust secure-coding guides, OpenSSF Scorecard and SLSA) is the security reference for the reviewers and the backend agent, and coding-standards now has the don't-repeat-yourself and scalability rules the reviewer's design and code-health check (after Google's engineering practices) holds every PR to.

## Hooks (act only in a repo set up for the team)

The plugin is installed once per computer, so its hooks fire in every repo you open. They act in one kind of repo only: a repo set up for the team, which a hook knows by one test, that `.claude/bht-profile.json` exists in the project folder or in a folder above the file being written. In any other repo a hook does nothing and prints nothing, because a repo that never asked for the team must not be linted, guarded or slowed by it. The welcome is the one exception: it belongs to the computer, not to a repo.

The hooks are POSIX shell scripts (`sh`, the shell Claude Code starts a hook with) and read their input with awk and the shell's other standard tools. They need no python3, node, jq or package manager, because a hook that asks for a tool the computer lacks breaks every edit on it. They make no network call.

- **Welcome** (SessionStart, on startup): the first session after install on a computer asks Claude to open the `welcome` skill, once. The marker is `~/.claude/bht-team/welcome-shown` (delete it to see the welcome on the next start). Cloud sessions and CI runs (`CI` set) skip it, because their home folder is new each time and the welcome would show on every run.
- **Lint-config guard** (PreToolUse on Edit and Write): blocks an edit to ESLint, Stylelint, Prettier, Biome, EditorConfig or lint-staged configuration. Reason: an agent fixes the code, not the rule; an agent that may loosen a rule to get a green build will. The block gives that reason and names the override: set `BHT_ALLOW_LINT_CONFIG=1` in the environment Claude Code starts from, for a change you mean to make.
- **Lint on write** (PostToolUse on Edit and Write): runs the profile's `commands.lintFile` on the file just written, from the repo's root folder, and hands what the linter found back to the agent as a block reason. With no such key, or with `none`, it does nothing: the hook never guesses a linter. The path replaces `{file}` as one quoted argument, so a name with a space, a quote or a shell character is part of the name and never part of the command.
- **Test-log trimming** (PostToolUse on Bash): when a test command prints a long log, what the model sees is trimmed to the failure lines and the last lines, because long passing logs are the biggest waste of plan usage in an agent loop. Claude Code calls this hook after a command that ended with exit 0; the output of a failed command reaches the model as it is, since no hook can replace it.

When a hook cannot do its job, the two kinds of hook differ on purpose:

- The guard **fails closed**. In a set-up repo, when it cannot tell which file an edit is for (no awk on the computer, input it cannot read), it blocks the edit and names the override. Reason: a guard that lets an edit through whenever it is unsure is no guard.
- The lint and test-log hooks **fail open**. When their own machinery breaks (no awk, a profile they cannot read, a lint command that cannot start) they log one line and let the action through. Reason: they only add information, and a hook that can only break must not stop the work. The line goes to the hook's stderr, which Claude Code keeps in its debug log (`claude --debug`); a repo's own copy also has it in `.claude/bht/logs/hooks.log`.

Three limits are worth knowing. The guard covers the edit tools, not a shell command that rewrites a config file. A hook that Claude Code cannot start at all, or cuts off at its time limit, lets the action through: asking Claude Code to block in that case would also block every edit in repos that never asked for the team. And the lint command is the repo's own: it runs with your permissions, like the repo's other commands, so the profile is a file to read before you trust a repo you did not write. It sits under `.claude/`, which Claude Code lists as a protected path: in its default and accept-edits modes it asks you before an agent writes there.

The once-a-day update notice of version 2 is not a hook of this plugin any more. It needs python3 and the network, and a plugin installed from a directory is kept current by Claude Code. Its script (`scripts/update-notice.sh`) is still in the repo and no longer wired.

## Updating

Releases are versioned (`version` in `.claude-plugin/plugin.json`, a `v<version>` tag, and an entry in `CHANGELOG.md` that says in plain words what changed and whether anything is needed afterwards). Nothing updates on its own.

```
npx @behivetech/agent-team@latest update
```

That's for the plugin. A repo with its own copy (from `init`) updates with `npx @behivetech/agent-team@latest init --update` instead: it shows every change, replaces the team's own files with the new release's (files of yours stay as they are), removes the ones the release dropped, and opens a pull request; `update` points such a repo there and changes nothing.

Run it in a repo that uses the team. It shows the changelog entries newer than the release you have, moves the plugin to the new release's tag (Claude Code can't move a pinned marketplace in place, so it removes the `bht-agent-team` marketplace and adds it back at `v<version>`), re-runs the vendor script and stages the result where the repo carries its own copy, and refreshes the repo's setup: labels, templates, workflows, missing profile keys and missing CLAUDE.md sections, never a value you set. The `setup-guides` skill's `updating.md` walks an owner through it.

The plugin is pinned to a release tag on purpose, so Claude Code's marketplace auto-update has nothing to pull and every computer stays on the release you chose. The update command is the one way to move.

### Releasing (the owner)

1. Set the new version in `.claude-plugin/plugin.json` and `package.json` (a test keeps them equal), and add its entry at the top of `CHANGELOG.md`, ending with an **After updating:** line.
2. Merge, then tag the merge commit `v<version>` and push the tag.
3. The tag starts `.github/workflows/release-installer.yml`, which publishes `@behivetech/agent-team` to npmjs with trusted publishing. The npm-publishing skill has the rules, and the one-time first publish.

A fix for version 2 goes to `release/2.x`, not `main`, with a patch version (2.0.1, 2.0.2): Claude Code gives an install a new copy only when the version changes. Nothing else lands on that branch.

## Cloud sessions and routines

Cloud environments do not load plugins from your machine. Each repo that runs in the cloud carries its own copy of the team instead: `npx @behivetech/agent-team init` (Install, above). The older route, `scripts/vendor-into-repo.sh <repo>`, writes the agents, skills, hook scripts and hook settings into the repo's `.claude/` and disables the plugin there so nothing loads twice. Commit the result and re-run after every change here. `cloud/README.md` has the environment setup.

## Layout

```
.claude-plugin/plugin.json      plugin manifest; its version is the release, the same as package.json and the top of CHANGELOG.md
.claude-plugin/marketplace.json this repo as its own one-plugin marketplace
agents/                         one file per agent
skills/                         orchestrator skills + standards skills; setup-guides/guides/ holds one owner guide per topic
hooks/hooks.json, scripts/      the hooks and their scripts, plus codex-review and repo-profile
mcp/, .mcp.json                 the bht-cli MCP server and its registration
installer/, package.json        the `npx @behivetech/agent-team` installer; the npm package ships the plugin's files beside it
.github/workflows/              release-installer.yml publishes the installer to npmjs with trusted publishing
LICENSE, CHANGELOG.md           MIT; what changed in each release
SECURITY.md                     how to report a vulnerability in the plugin privately
templates/                      labels, feature issue template, CLAUDE.md template, repo profile schema and guide, compliance doc template
```

