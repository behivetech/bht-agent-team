# bht-team-extras

Optional tools for the `bht-team` plugin that need programs on your computer: node for the bht-cli MCP server, python3 and `gh` for its scripts, the Codex CLI for the second opinion, npm for the publishing helpers. The core plugin works without any of them; install this one when you want what it adds. It depends on `bht-team`, so installing it installs the core plugin too.

```
/plugin marketplace add behivetech/bht-agent-team#v<version>
/plugin install bht-team-extras@bht-agent-team
```

Replace `<version>` with the release you want, such as `3.0.0`.

## What it holds

| Folder | What it is |
| --- | --- |
| `mcp/`, `.mcp.json` | the bht-cli MCP server (below) |
| `scripts/codex-review.sh`, `codex-review.py` | the reviewer's second opinion: Codex (on the computer, or in a Docker container that sees only the export, built with `--build-image`), a command the profile names, and the guards for Copilot (`--scan`); run only for the tool the repo profile names in `secondOpinion.tool`; a command runs only where you set `SECOND_OPINION_COMMAND_ALLOWED` in your own environment (never a repo file; the skip prints the value), and existing Codex users set no new variable |
| `scripts/repo-profile.py` | the repo profile next to live detection, for the server's `repo_profile` tool; it writes nothing (the profile is the setup-project skill's) |
| `scripts/project-sync.py` | GitHub Project placement; setup copies it to a repo as `.github/bht-project-sync.py` for cloud sessions |
| `scripts/npm-publish-batches.sh`, `npm-trust-all.sh`, `npm-workspace-packages.py` | the npm-publishing skill's helpers, for npm, pnpm, yarn and bun workspaces (the Python file lists the packages and the manager for both) |
| `scripts/pq-handshake.sh` | a report-only check of the TLS key exchange and certificate result each host you name gives this computer; the security-standards skill's post-quantum section points to it |
| `scripts/security-scan.py` | a report-only scan of a repo's base branch with four free tools (osv-scanner, gitleaks, Semgrep, zizmor): the critical and high findings of each repo folder you name, read from git, so the checkout is not changed; the setup guide `scanners.md` says when to use it |
| `scripts/setup-project.sh`, `run-hook.sh` | the installer's repo refresh and the hook runner |
| `scripts/update-notice.sh`, `update-notice.py` | the version 2 update notice, no longer hooked and not copied into a repo by `init` (nothing there would run it) |
| `skills/extras-scripts/` | where these scripts are, for the core plugin's agents and skills (`bht-team-extras:extras-scripts`) |
| `installer/` | the `npx @behivetech/agent-team` installer and its tests; the npm package is built from the repository's root `package.json` |
| `cloud/` | the cloud environment's setup script and notes |

The installer reads the core plugin's agents, skills, hooks and templates from the `bht-team` folder beside this one, as the repository and the npm package lay them out.

## The installer

`npx @behivetech/agent-team@<version> init` copies the team into a repo's `.claude/` folder through one pull request, `npx @behivetech/agent-team@<version> update` moves the core plugin to a new release (and the extras plugin too, only when it is already installed) and refreshes the repo, and `init --update` refreshes a repo's own copy. `<version>` is an exact version (the newest tag on `main`), never `@latest`: `npx` runs whatever npm serves at that moment, even for `--dry-run`. The repository's `docs/updating.md` says how to check a version before running it, and `docs/installing.md` and `docs/updating.md` cover both commands.

## A copy of the team in the repo, for cloud sessions

Cloud sessions don't load plugins from your computer, so a repo that runs there carries its own copy of the team. One command makes it: `npx @behivetech/agent-team@<version> init`, in the repo's folder. It opens a pull request with the team's files, the bht-cli tool server (cloud sessions need it to put issues in a GitHub Project) and its entry in `.mcp.json`; merge it. After a new release, `npx @behivetech/agent-team@<version> init --update` refreshes the copy through a pull request of its own.

`init` stops when the `bht-team` or `bht-team-extras` plugin is turned on for the repo or the computer, so nothing loads twice; with `--vendor-anyway` it makes the copy and leaves turning the plugin off to you.

There used to be a second way, `vendor-into-repo.sh`. It is gone: a repo that has its copy (a `.claude/bht-team/` folder) moves to `init` by the steps in `docs/updating.md`, "A copy made by the old vendor script".

## The bht-cli MCP server

`mcp/` is a small MCP server this plugin starts (`.mcp.json`), and `init` copies into each repo's `.claude/bht/mcp/` with an entry in the repo's `.mcp.json`. It exists because the Bash sandbox and the cloud proxy break the commands the agents depend on: `gh` fails TLS in the local sandbox when a command is chained, the cloud proxy rejects GraphQL, and Codex needs network and `~/.codex`. MCP servers run outside the Bash sandbox and the tools call GitHub over REST, so the same tools work locally and in the cloud. It does not get around a cloud session's domain allowlist.

| Tool | Does | Guard |
| --- | --- | --- |
| `repo_profile` | the repo profile next to live detection: missing keys, drift, suggestions | read-only |
| `pr_context`, `pr_diff` | PR base, head, files, checks, reviewer markers (counted from a trusted author, or only from the profile's `reviewLogin` on the base branch when it names one); the diff, or only what changed since a sha | read-only |
| `thread_read` | an issue or a pull request with every comment, review and inline comment: id, author, `trusted` worked out in code (write access, looked up), GitHub's times, a hash of each body, and the label changes with who made them; says when a list was cut short | read-only; the audit after a builder (work-issue) reads it |
| `pr_alerts` | the scanners' alerts for one PR: vulnerable packages the diff adds, open secret alerts in its commits and text, open code-scanning alerts on the analysis of its head; a kind that cannot be read answers `unreadable`, never an empty list | read-only; a secret alert is returned by type and location only: the value is never read out, and the call fails if one reaches the result |
| `issue_read`, `issue_list`, `github_get` | issues with comments; issues by label; any GET inside the repo's API | read-only; `github_get` stays inside `repos/<repo>/` and refuses any secret-scanning path (those alerts carry the secret's value; use `pr_alerts`) (the checkout's own repo; another one only when the owner lists it in `BHT_CLI_ALLOWED_REPOS`) and refuses traversal and percent-encoding |
| `post_review`, `issue_comment` | a PR review comment; an issue comment | review is COMMENT only, never approve; the reviewer marker is kept as the body's last line (a "Generated by Claude Code" footer after it is moved above, and `pr_context` reads a marker past such a footer) |
| `issue_labels` | add and remove labels | refuses the two gate labels (`design-approved`, `contract-approved`) always, and any other label `plugins/bht-team/templates/labels.json` marks `humanOnly` (the file can add a gate, never lift one) |
| `project_add_item`, `project_set_field` | add issues to a GitHub Project and set its fields, a batch per call (`scripts/project-sync.py`) | GraphQL locally; where the proxy refuses GraphQL, one dispatch of the repo's `bht-project-sync.yml` per batch (dispatch-only, `contents: read`, 5-minute timeout, counts-only log, `BHT_PROJECT_TOKEN` in one step), then it waits up to three minutes for the run and reports how it ended; every issue and field is checked before the first write |
| `codex_budget`, `codex_review` | Codex usage and tier; the reviewer's second opinion (Codex, a named command, or the Copilot guards) | everything `scripts/codex-review.sh` enforces |

**The server acts only on its checkout's own repository.** Every tool takes an optional `repo`; a `repo` that is not the checkout's `origin` (compared without regard to case) is refused, so a tool call cannot reach another repository the signed-in person can. `origin` is read from an `https://github.com/...` or `git@github.com:...` address, or from an ssh address whose host is an alias that `ssh -G` resolves to github.com; any other host, or a failure to resolve, is not GitHub. To let the server act on others on purpose (a fork whose issues live upstream, a docs repo), list them in `BHT_CLI_ALLOWED_REPOS`: owner and name with a slash, split on commas or spaces. The server reads it from the environment it starts with, so it is set in the environment Claude Code starts from (your shell, or your own settings, never a file the repo commits: everyone who clones the repo would read it). It is not kept in the committed `.mcp.json` entry: `init` removes it from there and names it in the plan. Leave it unset otherwise. A checkout with no GitHub `origin` can act on a repo only when it is listed. A Project's owner must be the repo's owner, the signed-in user, or listed in `BHT_CLI_ALLOWED_PROJECT_OWNERS` (split the same way). The server does not follow a redirect (for example from a renamed repo): it reports it and the repo's current name is to be used.

**The Project sync dispatch is outside a repo's ask rules.** In a cloud session, `project_add_item` and `project_set_field` start the repo's `bht-project-sync.yml` workflow from a script the server runs (`scripts/project-sync.py`, through `gh api`), not from a Bash call the session makes. A permission rule that asks before a workflow dispatch (for example on `gh workflow run` or the dispatches endpoint) never sees it, so it does not cover this dispatch. The guard on it is the tool itself: the workflow is dispatch-only with `contents: read`, only the repo's own workflow named `bht-project-sync.yml` is started, and the server acts only on its own repo (above). If the repo does not have that workflow, adding it is the owner's decision (the setup guide `github.md`, part E): the agent asks and does not add it.

`issue-labels.sh` (in the core plugin's `scripts/` folder), the REST label script for cloud sessions, is stricter than the server in two ways: it reads `origin` only from github.com addresses (not the ssh aliases the server resolves with `ssh -G`), and it refuses any label that is not printable ASCII (an emoji label, which the server allows). It refuses the two gate labels (`design-approved`, `contract-approved`, plus any more `plugins/bht-team/templates/labels.json` marks `humanOnly`) as the `issue_labels` tool does, and stops with a non-zero exit when removing a label fails for any reason other than the issue not having it (a 404).

There is deliberately no "run a command" tool: that would undo the sandbox. Writes are comments, labels and Project placement only; commits, pushes, PR creation and merges stay outside. It is TypeScript, `@modelcontextprotocol/sdk` and `zod`, bundled by tsup. The bundle includes every dependency and `mcp/dist/` is committed, because the plugin and the repo's own copies run the bundle with no `node_modules` beside it. After changing `mcp/src`: `pnpm --dir mcp build`, `pnpm --dir mcp test`, `pnpm --dir mcp check-types`, and commit `mcp/dist/` with the source. `mcp/bin/bht-cli.sh` finds node even on a bare PATH (the node on PATH, else the newest under `~/.nvm`, else Volta, else pnpm's global runtime from `pnpm runtime set node <v> -g` under `$PNPM_HOME`, `~/.local/share/pnpm` or `~/Library/pnpm`; Node 18 or newer) and passes proxy settings through to node's fetch; when `HTTPS_PROXY`/`HTTP_PROXY` is set it needs Node 22.21 or newer, where `NODE_USE_ENV_PROXY` exists, and refuses an older one instead of failing on every call. `init` copies the bundle as `.claude/bht/mcp/bundle/index.js`, since nearly every repo gitignores `dist/`, and the launcher looks there first. Codex never gets this server: `codex-review.py` runs it with `--ignore-user-config`. In a vendored repo, interactive sessions ask once before starting a project `.mcp.json` server.

Agents name the tools as `mcp__plugin_bht-team-extras_bht-cli__*` here; `init` rewrites that to `mcp__bht-cli__*` for repos.

License: MIT (`LICENSE`).
