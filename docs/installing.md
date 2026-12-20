# Installing the team

The README's Install section is the short version. This page has every way to install, the optional parts, and how the team runs in cloud sessions.

## New to Claude Code?

Start with the Claude desktop app: install it from https://claude.ai/download, sign in, open the **Code** tab and pick your project's folder. The VS Code extension and the `claude` command in a terminal do the same job and share the same settings, so you can switch later. The setup guide `plugins/bht-team/skills/setup-guides/guides/local-claude.md` walks through all three, and its step 8 adds the plugin with two `/plugin` commands.

## The plugin (every repo on a computer)

The plugin gives every repo on a computer the team at once. Once it is listed in Anthropic's plugin directory, add it from the plugins page on claude.ai or with `/plugin directory` in Claude Code; Claude Code then loads it as a synced plugin. From this repository's marketplace, add it at the release you want:

```
claude plugin marketplace add behivetech/bht-agent-team#v3.0.1
claude plugin install bht-team@bht-agent-team
```

The optional extras plugin (the bht-cli MCP server, the Codex and named-command second opinions, the installer and repo vendoring, the cloud setup script, the npm publishing helpers) needs node, python3, `gh` and, for the second opinion, the Codex CLI on your computer (and Docker, for the Codex container). Install it only when you want what it adds; it installs the core plugin too:

```
claude plugin install bht-team-extras@bht-agent-team
```

For local development, add the checkout directory instead: `claude plugin marketplace add /path/to/bht-agent-team`. Plugins from a directory marketplace load in place, so edits apply on `/reload-plugins` without a version bump. A hosted install stays on the release it has until it's updated (`docs/updating.md`).

The first Claude Code session after install opens a short welcome: what the team is, the standards behind it, how a feature flows and what you decide at each gate, what this repo has set up and what not yet (with the guide for each), and what to try first. It shows once per computer; `/bht-team:welcome` shows it again.

Once per repo: `/bht-team:setup-project` with the plugin, or `/bht-setup-project` in a repo with its own copy from `init`, sets the repo up in one short conversation. It reads what the repo already shows (the lockfile gives the package manager, `package.json` gives the commands, the remote gives the code host) and asks only what it could not read: the branch flow (the release train, so heavy checks and deploys run once per release, or a simpler main-only flow), the data the repo handles, who designs, QA, hosting and where components come from, explaining each first. A new repo gets the house style and is told so; an existing repo is asked once whether to adopt it or keep its own conventions. It then shows the toolset profile it would write (`.claude/bht-profile.json`) and writes it on a yes; a step set to `none` is skipped with one line and never blocks. It runs no script and installs no tool. After that, each shown before it is written, it creates the workflow labels, the feature issue template, the compliance doc and a starter CLAUDE.md, records the GitHub Projects the repo plans in, and, for a repo on the `@behivetech` components (`components: behivetech`), offers to add the base packages to its React apps and asks whether you want your own component registry (for components no published package covers yet; "no" is fine). Setup ends by putting every file it wrote or changed on a new branch and opening one pull request into your base branch, with no further question (each file already had its own yes). It never merges: that is your step. With no GitHub remote or sign-in, it commits on the branch and tells you how to push and open the pull request. A file you had already edited is left out of the commit and named. A profile written by plugin 2.x is upgraded in the same conversation: every key that would be renamed, dropped or added is shown first.

## A repo's own copy (with the extras plugin's installer)

A repo can carry its own copy of the team instead of relying on the plugin, which is how the team runs in cloud sessions. In your project's folder (a git repository; on GitHub for the labels and the pull request), on the branch its pull requests go into:

```
npx @behivetech/agent-team init
```

It looks at the repo (its GitHub remote and the branch the pull request goes into, the package manager, what's already in `.claude/`, the Claude Code version) and prints every file and line it would add. Nothing is written until you type yes. Then it:

- copies the team into `.claude/` under its own names: agents in `.claude/agents/bht/`, skills as `.claude/skills/bht-*/`, and the hook scripts, docs, version record and logs in `.claude/bht/`. A file that's already there and isn't the team's own is never overwritten: it's skipped, with the difference shown.
- only adds lines to the files it shares with you: the hook entries in `.claude/settings.json`, `@bht/STANDARDS.md` in `.claude/CLAUDE.md`, and `bht/logs/` in `.claude/.gitignore`. Your root `CLAUDE.md` and everything outside `.claude/` stay as they are.
- creates the GitHub labels the issue workflow needs, and says which.
- commits on a new branch, pushes it and opens one pull request. Its description is the security review: every hook, when it fires, what it reads and writes, whether it touches the network, which secrets it needs (none), and how to uninstall (revert the commit).

`--dry-run` prints the changes and stops. `--branch <name>` picks the branch (default `bht/agent-team`). The pull request goes into `--base <name>` when given, else `branches.base` from `.claude/bht-profile.json`; a repo with no profile and a `dev` branch is asked which, and otherwise it goes into GitHub's default branch, and init says so. When the `bht-team` or `bht-team-extras` plugin is turned on for the repo or the computer, the repo already has the team, so init stops before writing anything; `--vendor-anyway` makes the copy regardless (for cloud sessions), and you turn the plugin off for the repo after the merge. `--yes` confirms without a prompt, for scripts; the changes are still printed. A repo on npm, yarn or bun gets a note on why pnpm, never a stop. Without a GitHub remote or a signed-in `gh`, init commits on the branch and leaves the push and the pull request to you. The installer needs Node 18 or newer (22.21 or newer behind a proxy) and git; it notes anything else that's missing.

Every hook runs through `.claude/bht/scripts/run-hook.sh`, which logs each run to `.claude/bht/logs/hooks.log` (gitignored). The hooks act once the repo is set up (`.claude/bht-profile.json` exists); before that they do nothing. From then on the lint-config guard fails closed and every other hook fails open (`docs/hooks.md`).

After the pull request is merged:

```
npx @behivetech/agent-team verify
```

It checks the copy: every file there, each hook doing its job and logging (a broken guard blocking, any other broken hook letting the action through), every agent and skill loading, and the labels a sample issue walks through. `--live` walks a real sample issue in GitHub, then closes it. `.claude/bht/GETTING-STARTED.md` has the first prompts to try.

Use the plugin or a repo's own copy in a repo, not both: with both, the hooks run twice, so turn the plugin off (`/plugin`) in a repo that carries its own copy.

## The project token (only for cloud sessions)

A board is optional. When the repo names a GitHub Project, planning puts every issue in it; when it names none, planning says so once and goes on. On your computer placement works through your own `gh` sign-in and needs nothing more. A Claude Code cloud session can't make that kind of request, so there the extras plugin's server starts a small workflow in your repo, and that needs one repository secret, `BHT_PROJECT_TOKEN`; without it, a cloud session skips placement and tells you which issues to place. Create it only if you plan from cloud sessions, when an agent asks for it; the GitHub guide (`plugins/bht-team/skills/setup-guides/guides/github.md`, part E) has every step. The token goes into GitHub's settings page, never into a chat or a file.

## What you can skip

Each of these is optional. Say no (or "later") and the team works without it:

- **Figma.** With the design step off, an issue never waits on a designer. A team with its own designers supplies each design as a link on the issue instead.
- **The QA agent.** Off until you have a staging site and want release checks; a release then reports QA as skipped.
- **Vercel.** Recommended, not required: name another host, or none yet.
- **Codex.** Off unless the profile names it (`secondOpinion`) and the extras plugin is installed: then the reviewer asks OpenAI's Codex for a second opinion on risky pull requests (`docs/review-and-compliance.md`). With `secondOpinion.container: true` Codex runs in a Docker container that sees only the exported diff, which needs Docker installed and running. Copilot (`secondOpinion.tool: copilot`) needs only GitHub access and Copilot code review on the repo or account; a named command needs the extras plugin and your own consent (`SECOND_OPINION_COMMAND_ALLOWED`).
- **Copilot, or a command your repo names.** The other two choices for the second opinion: Copilot needs only GitHub access, a command needs the extras plugin. You choose the tool in setup; nothing picks it for you.
- **Your own component registry.** Only with `components: behivetech`: without one, a component no published package covers is built inside your app.
- **Cloud sessions.** Everything works from your own computer.

## Your computer or the cloud

- **A local session** (the desktop app, VS Code or the terminal) uses the plugin installed on your computer and your own `gh` sign-in. Setup and planning run best here.
- **A cloud session** (Claude Code on the web, and routines) runs on Anthropic's machines and doesn't load plugins from your computer. A repo that should run there carries its own copy of the team (`npx @behivetech/agent-team init`, above), plus a one-time cloud environment (`plugins/bht-team/skills/setup-guides/guides/cloud-environment.md`). init's copy doesn't include the bht-cli tool server yet, which planning into a GitHub Project needs in the cloud; until it does, `plugins/bht-team-extras/scripts/vendor-into-repo.sh <repo>` adds it. That script writes the agents, skills, hook scripts and hook settings into the repo's `.claude/` and disables the plugin there so nothing loads twice. Commit the result and re-run after every change here. `plugins/bht-team-extras/cloud/README.md` has the environment setup.
