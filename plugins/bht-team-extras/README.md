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
| `scripts/codex-review.sh`, `codex-review.py` | the reviewer's Codex second opinion, run only when the repo profile names `secondOpinion.tool: codex` |
| `scripts/repo-profile.py` | the repo profile next to live detection, for the server's `repo_profile` tool; it writes nothing (the profile is the setup-project skill's) |
| `scripts/project-sync.py` | GitHub Project placement; setup copies it to a repo as `.github/bht-project-sync.py` for cloud sessions |
| `scripts/npm-publish-batches.sh`, `npm-trust-all.sh` | the npm-publishing skill's helpers |
| `scripts/vendor-into-repo.sh`, `setup-project.sh`, `run-hook.sh`, `issue-labels.sh` | a repo's own copy of the team, and the installer's repo refresh |
| `scripts/update-notice.sh`, `update-notice.py` | the version 2 update notice, no longer hooked |
| `skills/extras-scripts/` | where these scripts are, for the core plugin's agents and skills (`bht-team-extras:extras-scripts`) |
| `installer/` | the `npx @behivetech/agent-team` installer and its tests; the npm package is built from the repository's root `package.json` |
| `cloud/` | the cloud environment's setup script and notes |

The installer and the vendoring script read the core plugin's agents, skills, hooks and templates from the `bht-team` folder beside this one, as the repository and the npm package lay them out.

## The installer

`npx @behivetech/agent-team init` copies the team into a repo's `.claude/` folder through one pull request, `npx @behivetech/agent-team@latest update` moves the core plugin to a new release (and the extras plugin too, only when it is already installed) and refreshes the repo, and `init --update` refreshes a repo's own copy. The repository's `docs/installing.md` and `docs/updating.md` cover both. The installer is on the public npm registry. If npx answers `404 Not Found`, an `.npmrc` (the repo's or your own) points the `@behivetech` scope at another registry that doesn't have it. Add `--registry=https://registry.npmjs.org` after `npx`, as in `npx --registry=https://registry.npmjs.org @behivetech/agent-team init`.

## A copy of the team in the repo, for cloud sessions

Cloud sessions don't load plugins from your computer, so a repo that runs there carries its own copy of the team. Two ways make it:

- `npx @behivetech/agent-team init`, in the repo's folder: it opens a pull request with the team's files; merge it. That copy doesn't include the bht-cli tool server yet, which cloud sessions need to put issues in a GitHub Project.
- Until it does, for a repo that plans into a GitHub Project from the cloud: in a checkout of the agent team's repository, run `plugins/bht-team-extras/scripts/vendor-into-repo.sh /path/to/your-repo`. It also copies the server. Commit and push the new `.claude/` files, and run it again after each update.

The vendor script turns the `bht-team` and `bht-team-extras` plugins off for that repo, so nothing loads twice on a computer that also has them; `init` stops when either is on, and with `--vendor-anyway` makes the copy and leaves turning the plugin off to you.

## The bht-cli MCP server

`mcp/` is a small MCP server this plugin starts (`.mcp.json`), and vendoring copies into each repo's `.claude/bht-team/mcp/` with an entry in the repo's `.mcp.json`. It exists because the Bash sandbox and the cloud proxy break the commands the agents depend on: `gh` fails TLS in the local sandbox when a command is chained, the cloud proxy rejects GraphQL, and Codex needs network and `~/.codex`. MCP servers run outside the Bash sandbox and the tools call GitHub over REST, so the same tools work locally and in the cloud. It does not get around a cloud session's domain allowlist.

| Tool | Does | Guard |
| --- | --- | --- |
| `repo_profile` | the repo profile next to live detection: missing keys, drift, suggestions | read-only |
| `pr_context`, `pr_diff` | PR base, head, files, checks, reviewer markers; the diff, or only what changed since a sha | read-only |
| `issue_read`, `issue_list`, `github_get` | issues with comments; issues by label; any GET inside the repo's API | read-only; `github_get` stays inside `repos/<repo>/` (the session's repo unless `repo` is given) and refuses traversal and percent-encoding |
| `post_review`, `issue_comment` | a PR review comment; an issue comment | review is COMMENT only, never approve; the reviewer marker is kept as the body's last line (a "Generated by Claude Code" footer after it is moved above, and `pr_context` reads a marker past such a footer) |
| `issue_labels` | add and remove labels | refuses the `humanOnly` labels in the core plugin's `plugins/bht-team/templates/labels.json` (the two gate labels when that file is not beside the server) |
| `project_add_item`, `project_set_field` | add issues to a GitHub Project and set its fields, a batch per call (`scripts/project-sync.py`) | GraphQL locally; where the proxy refuses GraphQL, one dispatch of the repo's `bht-project-sync.yml` per batch (dispatch-only, `contents: read`, 5-minute timeout, counts-only log, `BHT_PROJECT_TOKEN` in one step), then it waits up to three minutes for the run and reports how it ended; every issue and field is checked before the first write |
| `codex_budget`, `codex_review` | Codex usage and tier; the reviewer's second opinion | everything `scripts/codex-review.sh` enforces |

There is deliberately no "run a command" tool: that would undo the sandbox. Writes are comments, labels and Project placement only; commits, pushes, PR creation and merges stay outside. It is TypeScript, `@modelcontextprotocol/sdk` and `zod`, bundled by tsup. The bundle includes every dependency and `mcp/dist/` is committed, because the plugin and the vendored copies run `mcp/dist/index.js` with no `node_modules` beside it. After changing `mcp/src`: `pnpm --dir mcp build`, `pnpm --dir mcp test`, `pnpm --dir mcp check-types`, and commit `mcp/dist/` with the source. `mcp/bin/bht-cli.sh` finds node even on a bare PATH (the node on PATH, else the newest under `~/.nvm`, else Volta, else pnpm's global runtime from `pnpm runtime set node <v> -g` under `$PNPM_HOME`, `~/.local/share/pnpm` or `~/Library/pnpm`; Node 18 or newer) and passes proxy settings through to node's fetch; when `HTTPS_PROXY`/`HTTP_PROXY` is set it needs Node 22.21 or newer, where `NODE_USE_ENV_PROXY` exists, and refuses an older one instead of failing on every call. Vendoring copies the bundle as `.claude/bht-team/mcp/bundle/index.js`, since nearly every repo gitignores `dist/`, and the launcher looks there first. Codex never gets this server: `codex-review.py` runs it with `--ignore-user-config`. In a vendored repo, interactive sessions ask once before starting a project `.mcp.json` server.

Agents name the tools as `mcp__plugin_bht-team-extras_bht-cli__*` here; the vendor script rewrites that to `mcp__bht-cli__*` for repos.

License: MIT (`LICENSE`).
