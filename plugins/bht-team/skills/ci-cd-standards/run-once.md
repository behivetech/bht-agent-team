# Where a check runs and when to push

Read this when you add, move or remove a workflow, a hook, a scanner step or a label trigger, and when you push to an open pull request.

## Each check runs once, at one point in the flow

**Group:** `ciBudget`. **Reason:** cost. A check that runs twice on the same commit spends its minutes twice and tells nothing new. The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").

- Lint, unit tests, type checks and builds run on PRs into the base branch (`branches.base`), and in the pre-push and pre-commit hooks. Nowhere else.
- A release PR (into `staging`, or `staging` into `main`) carries code that already passed on its own PR. It does not re-run them, unless it holds commits that are not on the base branch: a hotfix cut from production, or a cherry-pick. Those combinations were never tested together, so CI runs, scoped with `--affected` against the base branch. Merge commits and the release bot's version commit do not count. `staging` into `main` carries what `staging` already had, so it never runs CI. **In every repo:** a release PR that carries commits not on the base branch runs CI, because that combination of commits was never tested together.
- A push to production runs no checks: only migrate, deploy and publish.
- A required check the flow does not need on that PR is skipped with a job-level `if`, never deleted. A skipped required check passes. **In every repo:** a required check is never deleted, because a missing one blocks the merge forever.
- Publishing needs built packages, so the release build stays. It should hit the shared cache, not rebuild.
- No two workflows, and no workflow and a hook, do the same job on the same commit. When you add a check, name the one place it runs and remove it from anywhere else.
- A scanner the profile names (`scanners`) is a check like any other: one tool for each kind of check, run once, on a pull request it concerns (a workflow scanner only when a workflow changes), never on a draft. A scanner with a free limit runs on each release by hand, not on each pull request. Two tools on one kind of check are kept only where the setup guide `scanners` gives the reason (workflow files: zizmor and CodeQL). The reviewers read the scanner's result and do not repeat its check (security-standards, "Scanners: who does each check"); that is a saving in review, and it changes nothing about what runs here.

## Labels never start work they are not for

**Group:** `ciBudget`. **Reason:** cost. Labels change many times on one pull request in this workflow, so a label that starts CI re-runs it each time.

- A label never starts lint, tests or builds. The CI workflow has no `labeled`/`unlabeled` trigger.
- A workflow that does listen to labels acts only on its own label, through a job-level `if` on `github.event.label.name` (the QA labels for a QA status). GitHub cannot filter by label name in `on:`, so any other label leaves a skipped run and starts no runner. That is the floor; nothing more is acceptable.
- A label that marks a state and is removed by the run that read it must be removed with the workflow's own token, so the removal starts nothing.
- Issue labels trigger nothing: no workflow listens to `issues` events unless that is its whole job.
- A PR under the changeset paths that releases nothing commits an empty changeset (`changeset --empty`, run through the repo's package manager). It does not carry a skip label: a label the CI must read is a label that re-runs the CI.

## Pushes

**Group:** `ciBudget`. **Reason:** cost. Each push to an open PR starts its CI again, so three pushes for one round of fixes pay for three runs and read one. The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").

- Every push to an open PR restarts its CI and makes its e2e result stale.
- Write all the fixes for a round, verify them locally once (the hooks run the affected checks), then push once.
- Do not push while CI or e2e is running on the head unless the push fixes that run.
- Run e2e after the last push of the round, never before.
- Prefer one PR per piece of work. A change that must land in another repo first (a vendored plugin, a shared package) is the only reason to split. Vendor it from that repo's default branch after it merges, never from a branch. **In every repo:** vendored code comes from the default branch after it merges, never from a branch, because a branch can still change or be thrown away, so the copy would be of code nobody reviewed.
