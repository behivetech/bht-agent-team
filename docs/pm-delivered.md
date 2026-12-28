# The merge workflow: pm-delivered

`.github/workflows/pm-delivered.yml` moves a tracker (pm) item when the pull request that delivers it merges into `main`. It is this repository's own setup. The plugin does not install it for anyone.

## What it does

A push to `main` starts it. It reads which pull request that commit merged, from GitHub (a merge commit, a squash or a rebase merge; a push with no pull request behind it is skipped and writes nothing). It acts only when the pull request's body has exactly one `Delivers ATEAM-<n>` line and was not edited at or after the merge (anyone with write access can edit a body, so an edited one could name another item). Otherwise it writes nothing and ends clean.

For that one item:

- It writes one comment whose first line is `Merged into main: <pull request URL>`, then a blank line and `Pull request #<n>`. Nothing the pull request says goes in. It writes the comment once at most.
- It moves a Story or a Task to the status named exactly `Ready to release` (category `release`) and takes the labels `in-progress` and `in-review` off. A Feature or an Epic gets the comment only.
- An item already in `Ready to release` or `Done` keeps its status and labels.
- A project with no `Ready to release` status stops the run with nothing written.
- An item that already has this pull request's comment is moved only if its activity shows no status change at or after that comment (a first run whose move failed). A status change since means the owner reopened it on purpose, so it is left alone; so is an item whose activity cannot settle it (a list cut short, a time it cannot read). The log says which, with a fixed reason code. A second run changes nothing else. The session's own step follows the same rule (the Closing paragraph of the adapter). A re-run replays the old commit's code with today's secret, so old runs are not re-run.
- A missing secret fails the run (exit 1) with a message that names `PM_TOKEN_ATEAM` and the Environment `pm-ateam`, never a value.

The script is `scripts/pm-mark-delivered.mjs` (logic in `scripts/lib/pm-delivered.mjs` and `scripts/lib/pm-delivered-text.mjs`). The pm host, the project key (`ATEAM`) and the base branch are named constants at the top of `scripts/lib/pm-delivered.mjs`. Its tests are `scripts/lib/*.test.mjs` (run by `npm run test:all`, with a fake in place of pm and GitHub) and `tests/test_pm_delivered_workflow.py`. The package does not ship any of these files.

## What the workflow is held to

- Trigger: `push` to `main` only, never `pull_request` or `pull_request_target`, so no fork's code or text reaches the secret.
- `permissions: {}` at the top. The one job has `contents: read` and `pull-requests: read`, `timeout-minutes: 5`, `environment: pm-ateam`, and a concurrency group per commit with no cancel (a group per ref keeps one pending run and would drop a merge).
- It runs only while the repository variable `PM_DELIVERED` is `on`. The variable does not guard the Environment: a copy of the workflow on a branch could create `pm-ateam` empty first, so the deployment branch rule (step 1 below) is what keeps the secret to `main`.
- The pm token (`PM_TOKEN_ATEAM`) is limited to ATEAM and lives only in the Environment `pm-ateam`, which only `main` can use. It is named in one step's `env` and nowhere else.
- Every request, to pm and to GitHub, treats a redirect as an error, so the token header is never sent on to another host.
- The pull request's text is data: it never goes in a `run:` line, the log or a pm comment, and only a key that passed the key pattern goes in a pm URL and the log. The log holds only fixed reason codes, a pull request number, that key and an HTTP status.
- Plain Node, no install, no dependency cache; every action is pinned to a full commit id. `zizmor.yml` checks the file on a pull request.

## Turning it on

The workflow stays off until the owner does these steps in the repository's settings:

1. Create the Environment `pm-ateam`, or if it already exists check that it has exactly one deployment branch rule, `main` (a branch copy of the workflow could have created it empty).
2. Set its deployment branches to `main` only (selected branches, one rule: `main`).
3. Add the Environment secret `PM_TOKEN_ATEAM`: a pm token limited to the ATEAM project with read and write on items, with an expiry.
4. Add the repository variable `PM_DELIVERED` with the value `on`.

The session's own after-merge step runs whether or not the workflow is on: it is the one place that says it (the Closing paragraph of `.claude/bht-adapters/tracker-pm.md`), and it changes nothing the workflow already did. To turn the workflow off again, delete the variable or set it to anything but `on`.

## What stays open

- Every merge into `main` runs `main`'s code with the token, whoever merged.
- The `main` ruleset asks for a pull request with no required approval. So any merged change to a workflow, or to code the job runs, could send the token elsewhere.
- What limits it: the token is limited to ATEAM items (read and write) and should carry an expiry; the owner merges every pull request and agents never merge. That last part is a rule and a hook of the plugin, not a GitHub setting.
- An option for the owner, not set here: a required reviewer on the Environment, as the `npm-release` Environment has, at the cost of one approval click per merge.
