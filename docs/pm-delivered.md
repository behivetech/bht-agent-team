# The merge workflow: pm-delivered

`.github/workflows/pm-delivered.yml` moves a tracker (pm) item when the pull request that delivers it merges into `main`. It is this repository's own setup. The plugin does not install it for anyone.

## What it does

A push to `main` starts it. It reads which pull request that commit merged, from GitHub (a merge commit, which this repository uses, or a squash; a direct push with no pull request is skipped and writes nothing). It acts only when the pull request's body has exactly one `Delivers ATEAM-<n>` line and was not edited after the merge (anyone with write access can edit a body, so an edited one could name another item). Otherwise it writes nothing and ends clean.

For that one item:

- It writes one comment whose first line is `Merged into main: <pull request URL>`, then a blank line and `Pull request #<n>`. Nothing the pull request says goes in. It writes the comment once at most.
- It moves a Story or a Task to the status named exactly `Ready to release` (category `release`) and takes the labels `in-progress` and `in-review` off. A Feature or an Epic gets the comment only.
- An item already in `Ready to release` or `Done` keeps its status and labels.
- A project with no `Ready to release` status stops the run with nothing written.
- A second run changes nothing, except that it moves an item reopened since back to `Ready to release`: never re-run an old run for such an item.

The script is `scripts/pm-mark-delivered.mjs` (logic in `scripts/lib/pm-delivered.mjs` and `scripts/lib/pm-delivered-text.mjs`). The pm host, the project key (`ATEAM`) and the base branch are named constants at the top of `scripts/lib/pm-delivered.mjs`. Its tests are `scripts/lib/*.test.mjs` (run by `npm run test:all`, with a fake in place of pm and GitHub) and `tests/test_pm_delivered_workflow.py`. The package does not ship any of these files.

## What the workflow is held to

- Trigger: `push` to `main` only, never `pull_request` or `pull_request_target`, so no fork's code or text reaches the secret.
- `permissions: {}` at the top. The one job has `contents: read` and `pull-requests: read`, `timeout-minutes: 5`, `environment: pm-ateam`, and a concurrency group per commit with no cancel (a group per ref keeps one pending run and would drop a merge).
- It runs only while the repository variable `PM_DELIVERED` is `on`, so no run binds its Environment before the owner has set it up.
- The pm token (`PM_TOKEN_ATEAM`) is limited to ATEAM and lives only in the Environment `pm-ateam`, which only `main` can use. It is named in one step's `env` and nowhere else.
- The pull request's text is data: it never goes in a `run:` line, a URL, the log or a pm comment. The log holds only fixed reason codes, a pull request number, a key that passed the key pattern and an HTTP status.
- Plain Node, no install, no dependency cache; every action is pinned to a full commit id. `zizmor.yml` checks the file on a pull request.

## Turning it on

The workflow stays off until the owner does these steps in the repository's settings:

1. Create the Environment `pm-ateam`.
2. Set its deployment branches to `main` only (selected branches, one rule: `main`).
3. Add the Environment secret `PM_TOKEN_ATEAM`: a pm token limited to the ATEAM project with read and write on items.
4. Add the repository variable `PM_DELIVERED` with the value `on`.

Until then the session moves the item by hand after the merge. To turn it off again, delete the variable or set it to anything but `on`.
