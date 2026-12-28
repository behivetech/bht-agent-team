# When e2e runs (the profile has an `e2e` object)

Read this when the profile has an `e2e` object (the E2E row of the table in `SKILL.md`, a fix that may touch what e2e covers, or the last gate), and when you must say what `e2e: none` means for the run.

Read from `skills/work-issue/SKILL.md` (section 2) and "When e2e runs" at the end of this file only when the profile has an `e2e` object.

E2E is the slowest and costliest check, so it runs on code that has already passed review, not beside it:
- **First run:** after the PR is marked ready with a clean posted verdict (no open must-fix) on the current head, and only when the PR touches what e2e covers (the list in the E2E row of the table in section 2: UI, routes, auth, data the app reads, the e2e harness; a change to the harness is never "config"). A docs, config or agent-files PR needs none; say "e2e not needed: <why>" in the report.
- **After a fix:** a fix for a review finding re-runs e2e only when it changes what e2e covers. A fix for an e2e failure re-runs the specs for that area first (e2e-runner locally with those spec files, or against a preview the owner deployed (`hosting.previewCommand` in the profile) and gave you the address of; with `hosting: none` there is no preview, so the run is local) before the gate. Never re-run on every push.
- **Pushes:** batch a round's fixes into one push, after verifying them locally, and run e2e after that push. Every push restarts CI and makes an e2e result stale (ci-cd-standards, Pushes).
- **Head moved:** an e2e result counts only for the head it ran on; a later commit outside what e2e covers keeps the earlier result, and the report says which head it ran on.

"Ready for e2e" means: run e2e-runner locally, or against a preview the owner deployed and gave you the address of.

## When e2e runs

Read `e2e` in the profile first. When it is `none` (or the key is missing; in a profile in the old format, when it has no `e2e` object), there is no end-to-end step: the pull request is marked ready on the clean review without waiting for one, `bht-team:e2e-runner` is never launched, the last gate does not wait for an end-to-end result, and the handoff and your report carry `e2e skipped: the profile names no end-to-end tool`. Reason: no step may wait on a tool the repo has not named. The rest applies only with an `e2e` object: follow this file, `e2e.md`, from its top.
