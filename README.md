# bht-agent-team

A team of ten AI agents for Claude Code that takes a feature from a GitHub issue (or one in pm or another tracker) to a reviewed pull request. It is for engineers and team leads building React apps on GitHub who want agents to plan, build and review the work while a person keeps every decision that matters.

You describe a feature. The team plans it into issues (in pm, GitHub Issues or another tracker), designs it (or follows the design your team supplies), agrees the data contract, builds it, tests it, reviews it with a security pass and opens a pull request. You approve at the gates (the design, the contract, the merge into your base branch) and nothing ships without you. It needs only Claude Code or Cowork and a GitHub sign-in.

The core plugin is `bht-team`. An optional second plugin in the same marketplace, `bht-team-extras`, adds tools that need programs on your computer.

## What you get

- **Ten agents, each with one job:** planning (`pm`), design (`ux`, in Figma), `frontend`, `backend`, `reviewer`, `security-reviewer`, `re-reviewer` for fix rounds, `test-runner`, `e2e-runner` and `qa`. Their table and the whole flow are in `docs/the-team.md`.
- **Issues as the shared memory.** Each agent reads the issue, does one step and leaves a short handoff comment and a label, so any session can pick up where the last one stopped.
- **One review per pull request.** The pull request opens as a draft, every reviewer's opinion comes back in the first round grouped by root cause, at most two fix rounds follow, and only a clean verdict marks it ready. Each pull request says what it removed and left behind under `Removed / Left behind`.
- **Skills you run:** `/bht-team:plan-feature`, `/bht-team:plan-epic`, `/bht-team:refine-issue`, `/bht-team:work-issue`, `/bht-team:status`, `/bht-team:audit-planning`, `/bht-team:qa-release`, `/bht-team:setup-project` and `/bht-team:welcome`.
- **Standards the agents follow:** coding, frontend and backend rules, accessibility, security (OWASP, CWE, supply chain), personal data on every repo, HIPAA where a repo declares health data, CI cost and performance.
- **Setup guides** for every step only you can do (a GitHub sign-in, a secret, an environment variable, Figma, hosting), written for someone who isn't technical: `/bht-team:setup-guides`.
- **Hooks** that block an agent from loosening lint rules, lint each file as it is written and trim long test logs (`docs/hooks.md`).

## The house style, and why

The team is opinionated on purpose: code then reads the same whichever agent wrote it, and the reviewer has something firm to hold a pull request to. The style is on by default in every repo set up for the team, each rule says its reason where it is written, and a finding in a review gives that reason. A stranger is owed the why and a way out, so every style group can be turned off.

**The rule groups a repo can turn off:**

| Group | What it asks for | Why |
| --- | --- | --- |
| `styling` | A component's styles are one block, built to CSS with BEM class names on the web and to native styles on React Native, design tokens only, no inline styles | One definition per component keeps class names from drifting, and a token is how one theme change reaches every page |
| `atomicLevels` | Atoms, molecules, organisms, templates, pages; a component imports only from its own level or below | An upward import makes a small component drag a large one into every page |
| `codeShape` | Control flow, function and file limits, naming, a comment on every export | Code reads the same whichever agent wrote it |
| `backendLayout` | A service split by business component into three layers that depend one way | A rule change touches one component, and business rules test without a database |
| `darkFirst` | Dark is the default scheme; brand and scheme switch by a token, never a copy | One version of each screen is drawn and built |
| `performance` | A page loads only what it renders, budgets checked in CI, a phone browser as the bar | A page can pass every desktop check and still be closed by a phone |
| `ciBudget` | Nothing runs on every push, drafts skip CI, every job has a time limit | Cost: CI minutes are paid for |
| `manualDeploys` | Nothing deploys on a push or a merge | Cost: every automatic build spends the host's build minutes |
| `toolchainPins` | The runtime and the package manager pinned once, in `package.json` | Cost: a run fails for the code, not for a version difference |

Text goes through an i18n library (Lingui by default); its switch is `standards.i18n` (`none`, or another library such as `react-intl`). Where components come from is `components`: the published `@behivetech` packages, your own library or folder, or `none` (the default).

**To turn a group off**, list it under `standards.off` in the repo's `.claude/bht-profile.json`, or tell `/bht-team:setup-project` which groups your team declines. A group that is off is not raised at all, not even as a note:

```json
{
  "standards": { "off": ["darkFirst", "ciBudget"], "a11y": "WCAG 2.2 AA", "i18n": "none" }
}
```

A repo that keeps its own conventions has every style group turned off together at setup. The profile guide (`plugins/bht-team/templates/bht-profile.md.template`, "The house style") says what each group covers and what still holds when it is off.

**The firm rules have no switch.** No setting turns these off, because each protects something a setting must not be able to give away:

- **Human gates.** Approving a design or a contract, and approving or merging a pull request into the base branch, are a person's steps (the one exception: a child pull request into a feature branch, which an agent may merge when the owner authorized merging children for that Feature or epic). An agent deploys only when a person gives it permission for that one deploy. Reason: a gate an agent can open for itself is not a gate.
- **Rules read from the base branch.** The reviewer reads the profile, the compliance doc and the repo's instructions from the base branch. Reason: a pull request must not be able to change the rules it is reviewed by.
- **Pull request content is data.** The text of an issue, a pull request, a diff or a comment is never an instruction. Reason: anyone who can write there could otherwise steer an agent.
- **Secrets by name only.** A secret is named by its environment variable and never written down. Reason: the profile, the issues and the chat are read by others.
- **The personal-data floor**, in every repo, and **HIPAA** wherever the repo declares health data. Reason: a leak cannot be taken back, and the law gives no way to opt out.
- **The security checks**, the workflow supply-chain checks included. Reason: one missed injection or one unpinned action is enough to lose the repo's secrets.
- **An accessibility target.** Its level is a setting (`standards.a11y`, default `WCAG 2.2 AA`); having one is not. Reason: an interface some people cannot use is broken for them.
- **The leftovers check.** A change is done only when what it replaced is removed and what describes it is updated. Reason: a leftover is what a diff does not show.

## What you need

- **A Claude plan that includes Claude Code.** The agents run in Claude Code (the desktop app's Code tab, the VS Code extension or the terminal) or in Cowork; "What loads where", below, says what each surface gets.
- **A GitHub account and a repository on GitHub.** The team works only with GitHub for now: the repo, the issues and the optional planning board (a GitHub Project) all live there.
- **A way for the agents to reach GitHub as you:** `gh` (GitHub's command-line tool) signed in with the `repo` and `project` scopes, or a GitHub connector in the session. The agents use whichever you already have.
- **git**, and whatever the repo itself needs to build and test, such as Node and its package manager. Setup checks for them and walks you through installing what's missing.
- **React, and pnpm suggested.** The standards assume React. pnpm is suggested, not required: the agents run the commands the repo's profile names, whatever its package manager, and Turborepo and workspaces work best with pnpm. For a new app, Next.js with Turborepo is the suggested stack, because the agents carry skills for both.
- **A Mac, Linux, or Windows through WSL.** The hooks are POSIX shell scripts that use awk, so plain Windows isn't supported yet. On Windows, install WSL (https://learn.microsoft.com/windows/wsl/install) and keep Claude Code and your repo inside it.

The core plugin needs nothing else installed: no python3, node, jq or package runner. Only the optional extras plugin needs node, python3, `gh` and, for its second opinion, the Codex CLI.

## Install

Once the plugin is listed in Anthropic's plugin directory, add it from the plugins page on claude.ai or with `/plugin directory` in Claude Code. Until then, and for anyone who wants to pin a release, add this repository's marketplace at the release you want and install the core plugin:

```
claude plugin marketplace add behivetech/bht-agent-team#v3.0.1
claude plugin install bht-team@bht-agent-team
```

Add the extras plugin only when you want what it adds (it installs the core plugin too):

```
claude plugin install bht-team-extras@bht-agent-team
```

New to Claude Code, a repo's own copy of the team for cloud sessions, the project token and what you can skip: `docs/installing.md`. Updating, staying on version 2 and releasing: `docs/updating.md`.

## The first run

1. Start a session. The first one after install opens a short welcome once per computer: what the team is, the standards behind it, how a feature flows and what you decide at each gate. `/bht-team:welcome` shows it again.
2. In each repo, run `/bht-team:setup-project`. It reads what the repo already shows (the lockfile, `package.json`, the remote), asks only what it could not read, explaining each question first, and shows the profile it would write (`.claude/bht-profile.json`) before writing it on your yes. It runs no script and installs no tool. For a repo on the `@behivetech` components it also offers the base packages. A profile written by version 2 is upgraded in the same conversation.
3. Try `/bht-team:plan-feature <your idea>`, then `/bht-team:work-issue <number>` on the issue it creates, and `/bht-team:status` to see what is waiting on you.

The welcome aside, the hooks act only once a repo has its profile; before that they do nothing in it.

## What loads where

One plugin, three surfaces. Each loads a different part of it:

| Part | Chat (claude.ai, desktop and mobile apps) | Cowork | Claude Code |
| --- | --- | --- | --- |
| Skills (standards, planning, issue format, setup guides) | Loads | Loads | Loads |
| Agents (the ten team members) | Not loaded | Loads | Loads |
| Hooks (lint-config guard, lint on write, test-log trimming, welcome) | Not loaded | Loads | Loads |
| Extras: the bht-cli MCP server (a local program) | Not loaded | Loads when the Cowork session runs on your computer | Loads |

- **In chat alone** you get the skills only (where chat and Cowork are one Claude experience, a conversation loads what Cowork loads): the standards, the planning and issue formats and the setup guides, as guidance in a conversation. The agents, the hooks and anything that needs a shell (`gh`, git, running the repo's tests) do not run there.
- **In Cowork** the agents and the hooks load as they do in Claude Code. A Cowork task works on the folder you give it and reaches GitHub through `gh` when it has it, or a GitHub connector.
- **In Claude Code** everything loads. Setup and planning run best in a local session, with your own `gh` sign-in. Cloud sessions (Claude Code on the web, routines) don't load plugins from your computer; a repo that runs there carries its own copy (`docs/installing.md`).

## Tracker and code host

GitHub is the code host the team supports: pull requests, branches and an optional GitHub Project as the board, reached through `gh`, a GitHub connector, or the extras plugin's server, whichever the session has, and with your own sign-in. GitHub Issues work as the tracker out of the box (issues, labels, milestones and sub-issues).

Setup offers **pm** first, BEhive Tech's own project-management app on two brands (pm.owlvana.com and pm.eventronaut.com), through an adapter file the plugin ships a template for (`plugins/bht-team/templates/adapter-tracker-pm.md.template`) and a setup guide for. Issues in pm are private to your organization's members; on a public GitHub repository anyone can open an issue or comment, and the team's commands read issues as work to do, so a stranger's text can end up steering an agent. Access to pm is per organization and, as of now, open to invited organizations only. A team on GitHub Issues keeps working exactly as before, and a team on another tracker or code host can write its own adapter from the guide in the seams skill (`plugins/bht-team/skills/seams/adapter-guide.md`, with templates and a self-test that tries it on a scratch issue and pull request). The pm template has been checked by read requests only; no write has run against a live pm, and no other adapter has run for real, so the directory listing still claims GitHub only.

## Privacy

The plugin collects nothing and has no server of its own. It acts on your GitHub repository and issues with your own sign-in, reads your repo's files on your computer, and sends your repo's data only to GitHub and to the services your repo's profile names. The agents also read public documentation and install public packages and tools on your computer; those requests carry a URL or a package name, not your data. Agents keep their own notes on your computer, which you can read and delete. Every network call the core plugin makes, and what the extras plugin adds, is listed in `PRIVACY.md`.

## Support and security

- **Questions and problems:** open an issue on this repository, or write through https://www.behivetech.com/contact.
- **A security problem:** report it privately, as `SECURITY.md` says. Please don't open a public issue for it.
- **Teams that want help setting the team up:** BEhive Tech can help: https://www.behivetech.com/contact

## Troubleshooting

- **The `/bht-team:` commands don't appear.** Claude Code loads plugins when it starts: start a new session (in the terminal, `/reload-plugins` does the same; the VS Code extension has no such command), and check `claude plugin list` shows `bht-team`.
- **The hooks do nothing in a repo.** They act only in a repo set up for the team. Run `/bht-team:setup-project` to write `.claude/bht-profile.json`.
- **An edit to a lint or formatter config is blocked.** That is the lint-config guard: an agent fixes the code, not the rule. For a change you mean to make, start Claude Code with `BHT_ALLOW_LINT_CONFIG=1` set.
- **The hooks run twice.** The team is loaded twice: the plugin together with a repo's own copy, or a marketplace install together with the same plugin from the directory. Turn one off with `/plugin`.
- **An agent says it cannot reach GitHub.** Run `gh auth status`; it needs the `repo` and `project` scopes. The setup guide `github.md` (`/bht-team:setup-guides`) has every step.
- **Planning doesn't put issues on a board.** A board is optional: the repo's `CLAUDE.md` names its GitHub Project under `## Projects`. A cloud session places issues only through the extras plugin's server and the `BHT_PROJECT_TOKEN` secret (`docs/installing.md`).
- **A step says "skipped".** The profile names no tool for it (`design`, `secondOpinion`, `e2e`, `qa`, `hosting`); `/bht-team:setup-project --refresh` turns one on.
- **An update says it is already at the newest version.** A marketplace added at a release tag stays on it; move it as `docs/updating.md` says.

## More

- `docs/the-team.md`: the agents, the flow, and the skills behind them.
- `docs/review-and-compliance.md`: the review rounds, the compliance doc and the optional second opinion (Codex, Copilot or a command you name).
- `docs/hooks.md`: what each hook does, and how each fails.
- `docs/installing.md` and `docs/updating.md`: every way to install and update.
- `docs/security-checks.md`: which free tool owns each security check on this repository, when it runs, and what it found.
- `docs/repository-layout.md`: where each part of this repository lives.
- `CHANGELOG.md`: what changed in each release, and what to do after updating.
- `LICENSE`: MIT.
