---
name: qa-release
description: Prepare a release for the owner's merge. Runs the qa agent on the release pull request (from `branches.staging` into `branches.production` in the repo's profile), which checks the shipped issues' acceptance criteria and the smoke steps the release needs on the staging site (every step when the app's QA notes do not say which), posts a QA report on the PR and sets qa-passed or qa-failed. Use when the user says "qa the release", "/qa-release 123", or when the "staging ready" comment appears on the PR. Skips a PR head that already has a complete report. QA and the deploy step run only when the profile names them, and with `qa` or `hosting` set to `none` that step is reported as skipped in one line.
argument-hint: <pr number> [--repo owner/name]
allowed-tools: Bash(gh *), Bash(test *), Read, Grep, Glob, Skill(bht-team:seams)
---

# QA release $ARGUMENTS

Run QA on pull request $0. You are the orchestrator; the `bht-team:qa` agent does the checking. Load the issue-spec and seams skills if they are not already in context: every read and write of the pull request and of an issue below is an operation of the seams skill, named and never written as a command. When `--repo owner/name` is given, every operation runs against that repository (on GitHub, the seams skill's `github.md` says how).

## 0. Which release steps run

Read the repo's profile, `.claude/bht-profile.json`, before anything else, and never `CLAUDE.md` for these settings. A release has two optional steps, and each key is the word `none` or one object (issue-spec, "Optional steps", says how a missing key and a profile in the old format read):

- **`qa`**, the QA step: the app under test (`qa.app`), the QA notes (`qa.notes`) and the names of three environment variables: the staging site URL (`qa.baseUrlEnv`), the QA account email (`qa.emailEnv`) and the QA account password (`qa.passwordEnv`).
- **`hosting`**, the deploy step: the host (`hosting.provider`) and, when recorded, the command that deploys production (`hosting.productionCommand`).

The release pull request goes from `branches.staging` (the head branch) into `branches.production` (the target branch), each with the default the profile's guide gives when the key is missing.

Report both steps on every run, one line each, so nobody has to wonder whether a step ran:

- **QA.** When `qa` is `none`, say `QA skipped: the profile names no QA step`, change nothing (no label, no claim, no comment), and run no agent. That is a normal result, not a failure, and it never blocks the release: the owner merges without a QA report. Then say, once:
  - What the QA agent would do: before a release it opens the staging site in a real browser and signs in with a test account, checks each shipped issue's acceptance criteria and a smoke checklist with a screenshot per check, posts a QA report on the release pull request and sets `qa-passed` or `qa-failed`. It never merges.
  - How to turn it on: run `/bht-team:setup-project` again and say yes to QA. It walks through setup-guides `qa-agent.md` (the branches, the staging address, a dedicated QA account, the QA notes, the labels, the cloud variables and allowed hosts) and records the names in the profile under `qa`.
- **Deploy.** When `hosting` is `none`, say `deploy skipped: the profile names no host`, and look for no preview and no deploy command. Otherwise name the step: the host and, when the profile records it, `hosting.productionCommand`, and say that the owner starts the deploy once the release is merged. This skill never deploys, and an agent runs that command only when a person gives it permission for that one deploy. Reason: a deploy changes what users see, so it is a person's choice each time.

With `qa` set to `none`, give the two lines and stop: steps 1 to 5 are the QA run. Otherwise go on, and give the deploy line with the outcome in step 4. Below, "the head branch", "the target branch" and "the QA variables" mean the values the profile records.

## 1. Read the state

`read-pull-request` on pull request $0: its state, its head and base branches, its head sha, its labels, its body and its comments.

Stop and say so when:

- The PR is closed or merged.
- Its head branch is not the head branch or its base branch is not the target branch: this skill checks a release, not a feature PR.

**Idempotent.** A report is complete when a comment from a trusted author contains `<!-- qa-report -->` and all 40 characters of the head sha in its heading (a short sha never matches), and the PR carries exactly one of `qa-passed` and `qa-failed` that matches the comment's verdict and no `qa-review`. Then tidy what an interrupted earlier run may have left, and nothing else: remove `in-progress` from the claim target (step 2 says how it is derived) when it is still there, and report that comment's link and verdict in one line and stop. A PR with such a report whose labels are wrong (verdict label missing or mismatched, or `qa-review` left behind) is a label-only repair: the agent's last step failed, so parse the report's verdict, go to step 3's repair, and never rerun the agent for a head that has its report. Anything else does not count and the run proceeds: a report for an older sha and an incomplete report (marker `<!-- qa-report-incomplete -->`, posted when evidence could not be published).

Then check the environment: `test -n` each of the three QA variables by name; never print a value. If one is unset, handle it as step 5 (blocked) with the claim target the PR, and say `QA stopped: <NAME> is not set in this environment` in the handoff and to the user, pointing to setup-guides `qa-agent.md` part F.

## 2. Claim

Claim one object, so the board shows who is working on what: the release's tracking issue when the PR body has exactly one `Refs #n` line, otherwise the PR itself. Call it the claim target. If the claim target already carries `in-progress`, a run is active (or one stopped without releasing, which `/status` flags as stale after a day): do not start a second agent against the same staging data. Say so with the claim target's latest comment time and stop; the user clears the stale label by hand when the earlier run is known dead. The one exception is the label-only repair from step 1 (a complete report for the current head with wrong labels): no agent runs there, so reuse the stale claim, do the repair, and release it in step 4. A `Refs` line is the tracker, never a shipped issue; the shipped issues are the `Closes #n` lines, which the agent reads.

Claim it in one call, removing `blocked` and adding `in-progress`: `set-status` when the claim target is the tracking issue, `label-pull-request` when it is the pull request.

Clear `blocked` on the PR too when the target is the tracking issue and the PR carries it: a retry after a blocked run is a resume (issue-spec, Keeping the status current). The `qa` agent sets the verdict labels on the PR; `in-progress` is yours to add and remove.

## 3. Run the agent

Launch `bht-team:qa` in the foreground with only: the PR number, the repo, and the head sha. When this session reaches the code host only by a way the agent's tools do not hold (a connector, say), add what `read-pull-request` returned, since the agent cannot read it itself. It reads the PR body, the issues, the QA notes and the environment itself; do not paste them. It returns the verdict, the comment link, the failed rows, the scope line and its open questions.

The agent sizes the smoke pass itself. When the app's QA notes have the section "Which steps a release needs", it always runs the core steps, runs an area's steps only when the shipped issues or the release diff touch that area, runs everything when something shared changed or when in doubt, trims the setup to what the chosen steps need, and gives a release that does not change the app only the core steps. After a fix lands on the head branch it re-checks only the rows that failed and the areas the fix touched, and carries the other rows over from the report of the earlier head. The shipped issues' acceptance criteria are all verified regardless. When the notes have no such section, it runs the whole checklist, as before. Do not tell it which steps to run or skip; that decision comes from the notes.

Then verify its work rather than trust the summary. Re-read the PR first: if `.head.sha` is no longer the sha you launched with, a push landed during the run. Remove any verdict label the agent set (`qa-passed`, `qa-failed`), re-add `qa-review` to the PR (the agent already removed it), add a line to the handoff, and run step 3 again on the new head (once). If the head moves a second time, treat it as step 5: release `in-progress` on the claim target, post the handoff saying the head keeps moving, Next label `qa-review`, and stop. Otherwise:

- First post what the agent handed back. When its tools could not reach the code host, it returns the report and the label change instead of posting them (seams, An agent that cannot reach the implementation): post the report with `comment-on-pull-request`, the body unchanged, then set the label with `label-pull-request`. Only then check the rest of this list. Reason: a returned report is not on the pull request yet, so checking first would read a finished run as one that left no report.
- A complete report comment exists on the PR, starts with the marker `<!-- qa-report -->` and carries the full 40-character head sha.
- When the report has a `**Scope:**` line (the notes have the scope section): every smoke step of the notes is still a row, as run, as `not run: area unchanged`, or as carried with the head it came from; every criterion of every shipped issue is a row with a result or a carry; and a `failed` verdict does not rest on an `area unchanged` row. A step missing from the table is an incomplete report: go to step 5.
- The PR carries exactly one of `qa-passed` and `qa-failed`, it matches the verdict line, and `qa-review` is gone. If not, correct it with one `label-pull-request` call: remove `qa-review`, `qa-passed` and `qa-failed`, and add the right one. When step 1 found a complete report for this head with wrong labels, this repair is the whole run: skip the agent and go to step 4.

If the agent failed, stopped without a report, or posted an incomplete report, go to step 5 as blocked.

## 4. Hand off

Post one comment on the claim target (the issue, or the PR when there is no tracking issue) with exactly the four headings:

```
### Done
<QA run on PR #<pr> at <sha>: the report link, the verdict, counts of pass / fail / not run, and with a scope from the notes the counts of `not run: area unchanged` and of rows carried, with the head they were carried from>

### Decisions
- <anything the agent decided: a limitation it excused, a check it skipped and why, the scope it chose and why>

### Open questions
- <what the owner must answer, or "none">

### Next label
`qa-passed` or `qa-failed`
```

Then release, removing only what you added: `in-progress`, with the operation that claimed it.

The verdict label lives on the PR only (issue-spec, Statuses and flow); a tracking issue gets the handoff comment and never `qa-passed` or `qa-failed`, since it can outlive the release. The Next label in the comment names the PR's label. Say the outcome to the user in one line: the verdict, the report link, and what the owner decides next. Then the deploy line from step 0: `deploy skipped: the profile names no host`, or the host and the command the owner starts once the release is merged. A failed report names the shipped issue; the fix goes on the head branch and the release PR runs again, then `/qa-release` runs again on the new head. That run is still one complete report for the new head; with the scope section in the notes it re-checks only what failed and what the fix touched and says which rows it carried, and without it the whole pass runs again.

## 5. Blocked

When QA cannot run (missing environment, agent failure, no evidence channel), add `blocked` and remove `in-progress` on the claim target, post the handoff saying why with the Next label `qa-review` (it stays waiting), and stop. `qa-review` stays on the PR, and the next run proceeds because no complete report exists for the head.

## Rules

- Never merge, approve or review the PR as a code review; the QA report informs the owner's merge and nothing else.
- Never add or remove `design-approved` or `contract-approved` on your own initiative; only when the owner explicitly asks (issue-spec, Keeping the status current).
- Never print or paste a credential; a report, comment or reply carries none.
- One complete report per head sha; never delete or edit an earlier report.
