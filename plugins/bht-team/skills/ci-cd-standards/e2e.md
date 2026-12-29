# When end-to-end tests run

Read this when you add, change or review an end-to-end trigger, workflow or suite selection, decide whether e2e runs on a pull request, a release pull request or a schedule, or change the e2e harness.

## e2e

**Group:** `ciBudget`. **Reason:** cost. End-to-end is the slowest and costliest check, so it runs where it can gate something and nowhere else. The rules for the release PR and for production follow the flow (`branches.flow`). With `e2e: none` the repo has no end-to-end step, and nothing here is raised. The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").

- **PRs into the base branch:** e2e runs locally (e2e-runner), or against a preview the owner deployed and gave the address of, once the review is clean and its fixes are pushed, on the head that will merge. A repo whose own CI also runs it starts that run by hand (`workflow_dispatch`), not from a label.
  - It runs only the suites of the apps turbo reports affected.
  - It never runs on drafts, never on every push, and never beside an open review.
  - It is never the full suite: the full suite is too slow for a PR, and the affected run is what gates a merge into the base branch.
  - After a fix that changes what e2e covers, run it once more. After any other push, do not.
- **The release PR into `staging`:** the full suite against the real deployment and the release's own migrations, every release, once per release head.
  - It is never skipped or narrowed because the PRs ran e2e. **In every repo:** where the flow has a release PR, its full suite runs, because it is the only test that runs the way production does.
  - Avoiding a duplicate start (a bot's version commit landing on the release PR) is fine; skipping the suite is not.
- **The base branch, on a schedule (optional, per repo):** at most nightly, each affected app's whole suite, affected since the last passing nightly run (`turbo ls --affected` from that run's commit). Nothing runs when no app is affected; every suite runs when there is no earlier passing run, or when it or turbo cannot be read. It catches interactions that two separately tested PRs can miss, so a release brings fewer findings. A failure there is fixed on the base branch before the next release.
- **Production (`main`):** no e2e.
- The e2e harness itself (the e2e workflow, its scripts, the browser install, the shared fixtures) belongs to no app package, so turbo reports nothing for it. A change to it counts as affecting every app with a suite: list those paths and OR a `git diff --name-only` against the merge-base with turbo's answer, or declare them as `$TURBO_ROOT$` inputs of each app's e2e task. Otherwise a broken harness passes its own PR with nothing run. **In every repo:** a change to the harness counts as affecting every app with a suite, because a broken harness otherwise passes its own PR with nothing run.
- Playwright's `--only-changed` follows imports, and e2e specs do not import the app. So per-app suites are the narrowest safe selection. Split a suite by area only when its runtime calls for it.
