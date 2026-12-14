---
name: work-issue
description: "Drive a GitHub issue to its next human gate by reading its labels and running the right agents in turn (ux, backend contract, backend build, frontend, one round of review on the draft pull request, at most two fix rounds, e2e). Use when the user says \"work issue N\", \"work on #N\", \"what's next on N\", or pastes an issue link. Keeps going until a human gate (design approval, contract approval, or a reviewed PR ready to merge) and stops there."
argument-hint: <issue number> [--repo owner/name] [--step]
allowed-tools: Bash(gh *), Bash(git *), Read, Grep, Glob, Skill(bht-team:setup-guides), Skill(bht-team:refine-issue *), Skill(bht-team:issue-spec), mcp__plugin_bht-team_bht-cli__*
---

# Work issue $ARGUMENTS

Drive issue $0 to its next human gate. You are the orchestrator; the agents do the work. Load the issue-spec skill if it is not already in context. With `--step`, advance exactly one step and stop, as before.

Every round of review costs about what a small build costs, so the flow is built to end in one: every opinion arrives in round 1, a fix fixes the kind of problem rather than the cases listed, and two fix rounds is the cap.

## 1. Read the state

```
gh issue view $0 --json number,title,labels,body,state --jq '{n:.number,t:.title,s:.state,l:[.labels[].name]}'
gh issue view $0 --comments
```

With the bht-cli MCP server, use `issue_read` for the issue and, when it has a PR, `pr_context` for it (head sha, draft state, checks, reviewer markers) instead. An issue that is `in-progress` may have a pushed branch with no PR, or a draft PR under review: look for both (`git ls-remote --heads origin '*/$0-*'`, the branch a builder returned this run, and `gh pr list --head <branch> --state open --json number,isDraft`). Also read the epic named in Part of and every `Blocked by #n` issue's state. Then decide:

- Issue closed: say so and stop.
- Any `Blocked by` issue still open: report the blocker, add `blocked` if missing, stop.
- No feature-format body (missing Acceptance criteria): run `/bht-team:refine-issue $0` first, or tell the user it needs refining. Stop.

## 2. Pick the step from the labels

Evaluate in this order; take the first that matches. Rows marked **gate** end the run.

| Labels | Step | Agent |
| --- | --- | --- |
| `design-review` without `design-approved`, and no new human comment since the last ux handoff | **gate**: waiting on the human to approve the frames | none |
| `contract-review` without `contract-approved`, same condition | **gate**: waiting on the human to approve the contract | none |
| `design-review` with a newer human comment, Figma on (see "When Figma is off" below; with Figma off, post that handoff instead) | Revise the design per the comments | `bht-team:ux` |
| `contract-review` with a newer human comment | Revise the contract per the comments | `bht-team:backend` (contract mode) |
| `needs-design` and no `design-approved`, and Figma is not on (see "When Figma is off" below) | No design step in this repo: post that handoff (ask the owner to drop the label or attach a design), then keep evaluating from the `needs-contract` row below, which still runs. If no row below matches, the run ends here, waiting on the owner | none |
| `needs-design` and no `design-approved`, Figma on | Design | `bht-team:ux` |
| `needs-contract` and no `contract-approved` | Contract | `bht-team:backend` (contract mode) |
| Gates all approved (or `ready`), nothing built yet, the issue's work touches auth or sessions, permissions, secrets or env handling, CI workflows or release scripts, and no plan review on the issue | Plan review before any code exists (see "The plan review" below) | `bht-team:reviewer` (plan review) |
| Gates all approved (or `ready`), nothing built yet (not `in-progress`/`in-review`), and the issue has data/API/auth work | Build backend | `bht-team:backend` (build mode); set `in-progress` |
| Gates all approved and backend done (or none needed), UI work remains | Build frontend | `bht-team:frontend` |
| `in-progress`, the build is pushed and no pull request covers the branch, or only the contract's draft does | Open the draft pull request, then go on to round 1 (see "The draft pull request" below) | you |
| `in-progress`, the draft PR is open and no private report covers its head | Round 1: every opinion, before any fix (see "The review step" below); nothing is posted but the second opinion's request | `bht-team:security-reviewer` (high-risk only), then `bht-team:reviewer` (report only), which asks Codex at the start of its own pass |
| `in-progress`, the latest private report has must-fix items, and fewer than two fix rounds have run on this branch | One fix round: every must-fix, grouped by root cause, in one batch and one push (see "Fix the kind, not the cases" below) | the builder that owns the files (`bht-team:frontend` or `bht-team:backend`), with the report as input |
| `in-progress`, a fix round has pushed and no re-check covers the new head | Re-check the fix and the earlier findings only | `bht-team:re-reviewer`, with the earlier report |
| `in-progress`, must-fix items are still open after two fix rounds | **gate**: stop and ask the owner (see "Two fix rounds, then stop" below) | none |
| `in-progress`, the latest private report is clean (0 must-fix) on the branch head | The closing review: post the verdict to the draft PR, mark it ready, set `in-review` (see "The closing review" below) | `bht-team:reviewer` (publish) |
| `in-review`, a reviewer marker says `codex=requested` and no later marker says `ran` or `skipped` (`pr_context` returns it as `codexRequestedHead`) | Resolve the second opinion: read the answer for the requested head and post one review with `codex=ran` or `codex=skipped` (reviewer, section 6, "Reading the App's answer" and "Reading Copilot's answer"). A must-fix it confirms goes to the fix row below | `bht-team:reviewer` |
| `in-review`, a second review is due (see "After the pull request exists" below: a fix that is more than trivial after a red CI check, changes the owner asked for, or a high-risk PR) and the PR head is past the last posted verdict (the newest review whose last line is `<!-- bht-reviewer head=<sha> ... -->`; compare that sha with the PR's `headRefOid`, or `lastReviewedHead` in `pr_context`), or the PR has no posted verdict | Review the new head privately, fix until clean, then post one updated verdict (see "After the pull request exists" below) | `bht-team:re-reviewer` when the change is the fix for findings in a report you still hold, else `bht-team:reviewer` (report only) scoped to the delta; then `bht-team:reviewer` (publish) |
| `in-review` with must-fix items in the posted verdict, changes the owner asked for in a PR comment or review newer than it, a red CI check, or e2e failures, and no fix commit since | Fix, one batch and one push; the row above then re-checks it when a second review is due | the builder that owns the files (`bht-team:frontend` or `bht-team:backend`), with the findings, the owner's comments or the failures as input |
| `in-review`, the posted verdict is clean and stands for the current head ("After the pull request exists"), the PR touches what e2e covers (UI, routes, auth, data the app reads, the e2e harness), and no PR e2e result (the CI run from `run-e2e`, covering the affected apps' suites; without CI e2e, the affected area's specs) on a head at or after the last commit that changed what e2e covers (a commit outside it, such as docs, keeps the earlier result) | E2E, once the code is reviewed and its fixes are in: the affected area's specs first when the run follows an e2e fix, then the PR e2e run (see "When e2e runs" below); never the full suite on a PR | `bht-team:e2e-runner` |
| `in-review`, the posted verdict is clean and stands for the current head (including any must-fix the reviewer confirmed from a second opinion), e2e clean or not needed (a PR e2e pass on a head at or after the last commit that changed what e2e covers), CI green | **gate**: ready for the human to review and merge | none |

The two gates run in parallel: when an issue has both `needs-design` and `needs-contract` outstanding, launch ux and backend in one message.

### When Figma is off

Read the `## Design` section of the repo's CLAUDE.md before you route `needs-design` or a design revision. Figma is on only when it says `Figma: on` and gives a design file link. When the section is missing, says `Figma: off`, or still holds a `<placeholder>`, never launch `bht-team:ux`. Instead, once per label change (skip it when such a comment is already newer than the last change to the issue's labels), post one handoff comment on the issue:

- **Done:** nothing designed: this repo has no Figma design step (CLAUDE.md `## Design` <is missing, says off, or isn't filled in>).
- **Decisions:** none.
- **Open questions:** remove `needs-design` and the build goes on without a design step; or attach a design (an image or a link in a comment) and add `design-approved`; or turn the design step on with `/bht-team:setup-project --refresh` (setup-guides `figma.md`).
- **Next label:** the design label it has now (`needs-design` or `design-review`), unchanged.

Add no label and remove none. Then say the same to the user in one line. When the issue also has `needs-contract` outstanding, the contract step still runs this time; nothing else runs until the owner answers.

## 3. Launch the agent, then loop

Resolve the base branch once: `branches.base` in `.claude/bht-profile.json`, else the repository's default branch (`gh api repos/{owner}/{repo} --jq .default_branch`; with `--repo`, run it as `GH_REPO=owner/name gh api ...`). Branches start from it and the PR targets it.

Give the agent only what it needs: the repo path, the issue number, the base branch, the mode (for backend), the branch, the PR number when one exists, and the exact test commands from the profile (else CLAUDE.md) for the runners. Do not paste the issue body; the agent reads it. Run it in the foreground. Where the repo's hooks run tests on push, run one builder at a time per repo; parallel builders only when they touch disjoint packages and no shared file (ci-cd-standards, Scope every check).

A builder does not open the pull request and does not review its own diff: the reviewers run once, on the pushed head, and a self-review before the push duplicates them. It verifies its work with the repo's own checks, pushes the branch and returns the head sha, the PR title, the path of the pull request body (`PR_BODY.md`, uncommitted, at the root of its worktree) and its Done, Decisions and Open questions. Keep those: they become the one handoff comment. It posts no handoff and changes no label, so `in-progress` stays on the issue. When the repo's PR template (`.github/pull_request_template.md`) has a QA-notes checkbox, check that `PR_BODY.md` carries it, ticked "updated" or "not affected" with one line why, and send the builder back if not. A repo without that checkbox in its template has nothing to check here. In every repo, check that `PR_BODY.md` ends with the `## Removed / Left behind` section when the builder removed or replaced something, deferred something or named an owner step, and that each thing left behind names the event it waits on and an open tracking issue; send the builder back if not, since the reviewer holds a leftover as a must-fix (its section 5, item 13). When backend returns and UI work remains, run frontend on the same branch before any review.

Then follow "The draft pull request", "The review step", "The closing review" and "When e2e runs", in that order. When CLAUDE.md says the repo's CI runs e2e from the `run-e2e` label (once the e2e-pr workflow exists), "ready for e2e" means: add the label to the PR, then read the `e2e` check and its comment on the PR for the result; a fix that needs re-testing gets the label again, not every push. Tell e2e-runner to do it that way. Without that line in CLAUDE.md the label does nothing: run e2e-runner locally or against a preview as before.

### The plan review

Security, secrets and CI work is where a design change arrives in the middle of a review and costs every round already spent, so it is settled before any code exists. When the row above matched, run `bht-team:reviewer` told **plan review**, with the issue number, the contract PR when there is one, and the base branch. It reads the issue, the contract and the files the plan names, nothing else, and returns design-level findings and Owner decision lines only: no code review, no posting, no labels.

Then: a finding that changes the plan goes back to the plan (`/bht-team:refine-issue $0`, or backend in contract mode when it is the contract that changes) before the build starts; an Owner decision line goes to the owner, and the run stops there when the build cannot start without the answer. Post one comment on the issue naming what the plan review changed, so a later run does not repeat it, and say in your report that it ran. Then build.

### The draft pull request

Open the pull request as a draft as soon as the build is pushed, before round 1:

1. `gh pr create --draft --body-file PR_BODY.md` against the base branch with the builder's title (over REST as in issue-spec, with `draft=true`). It carries `Closes #<issue>`, the QA-notes checkbox where the repo has one, and the `Removed / Left behind` section where the builder wrote one. When the branch already has the contract's draft PR, that is the PR: replace its body, never open a second one. Then remove the file (`git -C <worktree> clean -f PR_BODY.md`).
2. Leave it a draft until the closing review. Drafts get no CI (ci-cd-standards, "Usage budget": a `pull_request` job that runs on drafts is a finding), so the fix rounds cost no CI runs, and the second opinion can read the PR on GitHub from round 1.
3. The labels do not move: `in-progress` stays until the PR is marked ready.

The draft PR exists so that the review's last report posts straight to it as the verdict. It is not a handoff: nobody is asked to look at a draft, and no review, comment or label goes on it during the rounds.

### The review step

The review runs once on the first pushed head, and the rounds after it only check fixes. Everything stays private until the verdict is clean: the reviewers report to you, and nothing goes to GitHub (no review, no comment, no label change) except the second opinion's request comments, which the reviewer posts in round 1.

The target is the branch head H (`git rev-parse origin/<branch>` after a fetch), its range against the base (`origin/<base>...H`) and the worktree that is at H.

**Match the review to the risk.** Decide the tier once, from the diff at the first head:

- **Docs-only or move-only** (documentation, comments, or files moved with their content unchanged: no behaviour change): one `bht-team:reviewer` pass, report only. No security-reviewer, no second opinion. Say which it was in your report.
- **High-risk** (the reviewer's section 6 list: auth or sessions, permissions, schema or migrations, personal or health data, payments, secrets or env handling, webhooks, caching or concurrency, CI workflows or release scripts, a published package's public API, the agent team's own tools): the full round 1 below, and the plan review already ran before the build.
- **Everything else:** the full round 1, with the security-reviewer left out.

**Round 1: every opinion, before any fix.** Everything that has an opinion on this head gives it now, so one fix round can carry the lot. What costs rounds is never two agents inside one round; it is an opinion that arrives after the others have passed:

1. `bht-team:security-reviewer`, on a high-risk change whose PR targets the base branch (see "Child pull requests into a feature branch" below). Brief it with the PR number, the branch, H, the base, the range and the worktree path only: never another reviewer's output. It runs first because the reviewer verifies what it found.
2. `bht-team:reviewer`, told **report only**, with the PR number, the branch, H, the base, the range, the worktree path and the path of the security report. It asks for the second opinion before its own checks (reviewer, section 6), so Codex's two passes run while it reviews; then it verifies every finding, its own and the other two's, and returns one report that covers the lot.

Nothing waits for a later round: a reviewer that cannot get an opinion now (Codex pending past its ten minutes, the security-reviewer failed) says so in the report, and the closing review resolves it.

Write each report to a file in the scratchpad (`review-<issue>-<head7>-security.md`, `...-reviewer.md`), as the agent returned it. The reviewer's report is the one the closing review posts.

**Fix the kind, not the cases.** The reports group their must-fix items by root cause: the cause, then every instance under it. The brief you give the builder names the cause, never the list of examples: fix each cause as a whole, search the repo for every other instance of it, and add one test that fails on the whole kind rather than one test per example. A fix that closes only the listed file:lines is what buys the next round, and the re-check looks for exactly that.

**The rounds.**

1. **Must-fix items: one fix round.** Give the builder that owns the files the report path and the root causes. One round carries every must-fix, and the report's should-fix items with them since it is pushing anyway: one batch, verified locally, one push, and it returns the new head.
2. **The re-check:** `bht-team:re-reviewer` on the new head, with the earlier report's path and the head it covered. It reads only the fix commits and those findings: whether each root cause is closed everywhere, whether the test covers the kind, and whether the fix itself is sound. It does not resume the reviewer and does not re-read the branch. Run the security-reviewer a second time only when the fix changed the design of what it reported on, rather than closing it as described, and then scoped to those findings.
3. **Clean** (0 must-fix): the branch is ready. Should-fix items and nits never start a round of their own, and no "cheap items" commit goes in after a clean verdict: what is left goes to the follow-up issue. Go on to "The closing review".

**Two fix rounds, then stop.** At most two. After round 2, every should-fix and nit still open goes to the follow-up issue, whatever its size. A must-fix still open after round 2 ends the run: post one handoff comment on the issue with the open findings (the root cause, the instances as file:line, and the failing scenario), add `blocked`, remove `in-progress`, and ask the owner, naming the choice (fix it by hand, re-plan the issue, or accept it as a follow-up). Three rounds on the same finding was the old cap; it bought nothing but tokens.

**No new scope during review.** Once round 1 starts, the design does not change. A reviewer suggestion that changes it becomes a follow-up issue, not part of this one, even when it is right. The exception is an acceptance criterion the issue cannot meet without it: then stop the review, go back to the plan (`/bht-team:refine-issue $0`, or backend in contract mode when the contract changes), and restart review once from round 1 with the rounds counter reset. A second restart ends the run and asks the owner. A leftover is never deferred this way: what the change replaced and did not remove stays a must-fix (the reviewer's section 5, item 13).

**The follow-up issue** holds everything deferred: should-fix items and nits left at a clean verdict or after round 2, the theoretical findings the security-reviewer marked as such, and the design suggestions "No new scope" turned away. One per issue (per epic where it has one), created the first time there is something to put in it and appended to after that, never a second one:

- Title `chore: deferred review items from #<issue>`, `Part of` the epic, label `ready`.
- Acceptance criteria: one `- [ ]` per deferred item, each naming the issue it came from, the file:line and the fix, so the issue is workable as it stands.
- Link it from the handoff comment, and fix the whole list in one run later.

Keep the Lessons lines of every report; they go into the one handoff and your final report, and from there into the plugin's `review-lessons` skill in its next PR.

The tradeoff: the PR is a draft while the rounds run, so CI first reports when the closing review marks it ready, and a red check then costs one more cycle. That is accepted, because the local hooks already run lint, tests and type checks before each push, and the reviewer's CI prediction check runs the format and lint checks on the changed files at the head; what is left for CI is what only CI runs.

A new run starts without the private reports, since the scratchpad belongs to the session. An issue that is `in-progress` with a pushed branch and a draft PR carrying no review is then treated as built and not yet reviewed: run round 1 on the branch head. Whatever the build left unfinished comes back as a must-fix (an unmet acceptance criterion) and goes to the builder. When the last push is recent and you did not make it, ask the user whether another session is still building before you start. If `PR_BODY.md` is gone and no PR carries its content, the builder of the next fix round rewrites it; with no fix round, write it yourself from the issue and the commits, `Removed / Left behind` section included.

### The closing review

Only when the private verdict is clean on H, and H is still the branch head. One run, in this order:

1. **One review.** Run `bht-team:reviewer` told **publish**, with the PR number, the worktree path and the path of the clean report (the re-reviewer's, when a fix round was the last thing to run). It does not review again: when the PR head is the head that report covers, it reads CI, asks for the second opinion again only when the code changed in a real way since round 1 (a fix that changed behaviour, not a formatting or test-only fix: it says which it was), and posts one review whose content is that report and whose very last line is `<!-- bht-reviewer head=<sha> codex=<...> -->`. Check with `pr_context` that `lastReviewedHead` is the PR head; if it is not, the marker is not the body's last line, and that is a defect to report, not to post around.
2. **Mark it ready** (`gh pr ready <pr>`), after the verdict is posted, so CI starts once and on a reviewed head. Where only REST is available a draft cannot be marked ready: say that in the handoff and leave it to the owner.
3. **One handoff** on the issue, from you (issue-spec, Handoff comment): Done (the PR link, what was built, what was removed and what is left behind with its tracking issue, the verdict and the head it covers, how many fix rounds it took), Decisions (the builders' and yours), Open questions (the builders', and the reviewer's Owner decision lines), the follow-up issue's link when there is one, the Lessons lines when there are any, Next label `in-review`.
4. **Labels:** remove `in-progress`, add `in-review`, in one call.
5. Go on with CI and e2e as below. A failing check or a must-fix from the second opinion is handled as "After the pull request exists".

There is no separate publish run that re-reads the pull request: the closing review is the review step's last step, in the same session that holds the report.

### Child pull requests into a feature branch

A child PR is one whose base is not `branches.base`: a Feature's Stories (or an epic's issues) building on a feature branch, which the Feature's Decisions (`Feature branch: ...`), the epic or the user names; the child's branch starts from it and its PR targets it. The final PR of the feature branch into the base gets CI, e2e and the owner's review, so a child does not get release-grade treatment:
- One `bht-team:reviewer` pass (report only), with a fix round only for must-fix items, and the re-reviewer for its re-check. No `bht-team:security-reviewer` and no second opinion per child: both run once, on the final PR into the base. Give the reviewer the feature branch as the base, so its publish pass asks for none.
- CI and e2e are read only where the repo runs them for that base; where they run only on PRs into the base, the rows above treat them as not needed, and the report says "CI and e2e run on the final PR".
- At 0 must-fix, with the review and the handoff posted, you may squash-merge the child when the owner authorized merging children for this Feature or epic (`Merge Story PRs into it: yes` in the Feature's Decisions). Without that, it stops at the gate like any PR.
- The gate for the human is the final PR into the base: run the whole review step on it (security-reviewer and second opinion where the reviewer's section 6 says so), then CI and e2e, and never merge it.

### After the pull request exists

The same pattern, whatever moved the head or asked for a change: the owner's comments or review on the PR, a red CI check, an e2e failure, a must-fix the reviewer confirmed from the second opinion.

1. The builder that owns the files fixes everything asked for in one batch, verifies locally, pushes once and returns. It posts nothing.
2. **Decide whether a second review is worth it.** The verdict posted when the PR was marked ready stands unless one of these holds:
   - **CI failed and the fix is more than trivial.** A trivial fix changes no behaviour: formatting, a lint autofix, a typo, a snapshot or lockfile refresh, a test-only correction of a few lines. Read `git diff <reviewed head>..<head>` and decide; say which it was in your report. The same test applies to a fix for an e2e failure.
   - **The owner asked for changes** in a PR comment or review, and the builder has pushed them.
   - **The PR is high-risk** (the tier list in "The review step": auth, data, CI workflows, a new public API and the rest). There one pass on the final head is wanted however small the change since the posted verdict: run it once, after CI is green and the fixes are in, not after every push.
   - A must-fix the reviewer confirmed from the second opinion is a review finding, so its fix is reviewed.

   When none holds, stop here: no reviewer runs, nothing is posted, and your report names the reviewed head and the current head and says why the verdict stands.
3. Otherwise re-check the new head privately: `bht-team:re-reviewer` with the report you hold when the change is the fix for its findings, else `bht-team:reviewer` told report only and scoped to `<last posted verdict head>..<head>`. The two-round cap holds here too, counted per cycle of changes.
4. When it is clean, run `bht-team:reviewer` told **publish** once: one updated verdict on the PR, for however many rounds it took.
5. Post a handoff comment on the issue only when the cycle changed a Decision or left an Open question for the owner; a cycle that only fixed what was asked needs none. Reply to the owner's review threads only where a requested change was not made, saying why.

### When e2e runs

E2E is the slowest and costliest check, so it runs on code that has already passed review, not beside it:
- **First run:** after the PR is marked ready with a clean posted verdict (no open must-fix) on the current head, and only when the PR touches what e2e covers. A docs, config or agent-files PR needs none; say "e2e not needed: <why>" in the report.
- **After a fix:** a fix for a review finding re-runs e2e only when it changes what e2e covers. A fix for an e2e failure re-runs the specs for that area first (e2e-runner locally with those spec files, or against a preview the owner deployed (`pnpm deploy:preview`)), then once through CI (the `run-e2e` label where CI runs it; CI picks the affected apps' suites) before the gate. Never relabel on every push.
- **Pushes:** batch a round's fixes into one push, after verifying them locally, and add the label after that push. Every push restarts CI and makes an e2e result stale (ci-cd-standards, Pushes).
- **Head moved:** an e2e result counts only for the head it ran on; a later commit outside what e2e covers keeps the earlier result, and the report says which head it ran on.

When the agent returns, re-read the issue's labels and the PR's head, CI and review state, and go back to step 2. Keep going until a **gate** row matches. Between steps, tell the user in one line what finished and what runs next.

Stop early and report when:
- must-fix items are still open after two fix rounds, as "Two fix rounds, then stop" says, or a CI failure survives two of them;
- a reviewer finding would change the design and the issue cannot meet an acceptance criterion without it, for the second time in this run;
- an agent raises an open question that blocks the next step (questions that do not block are collected for the final report);
- an agent fails, or leaves uncommitted or unpushed work.

Keep the status true (issue-spec, Keeping the status current): before launching ux, backend or frontend, add `in-progress` if the issue lacks it. When ux or backend in contract mode returns, re-read the labels and repair drift: the issue carries the agent's Next label and no `in-progress`. A build is different: `in-progress` stays from the first builder through the draft PR, every private round and every fix round, and comes off only when the closing review marks the PR ready and `in-review` goes on, or when the run stops early. If the agent failed or stopped without a handoff, add `blocked`, remove `in-progress`, and say why in an issue comment.

## 4. Report

Report once, at the gate: what each agent did, which review tier the change got, how many fix rounds ran and what they caught, what went on the follow-up issue (with its link), the decisions, the open questions, the PR link and its review and CI state, and which label the issue now carries. Say exactly what the human must do next (`gh issue edit $0 --add-label design-approved`, comments on the frames or the contract PR, or review and merge the PR).

When a handoff names an owner step (an account, a token, a secret, a variable, a setting), load the `bht-team:setup-guides` skill, open the guide it names and walk the owner through it, numbered, then run its check. Never pass it on as a one-line instruction.

## Rules

- Never add or remove `design-approved` or `contract-approved` on your own initiative; when the owner explicitly asks, do it as issue-spec's Keeping the status current says. Never merge, with one exception: a child PR into a feature branch at 0 must-fix, when the owner authorized merging children. A PR into the base branch is always the human's to merge.
- Never continue past a gate; the user runs `/bht-team:work-issue` again after acting on it.
- A design step and a contract step each end in their own handoff comment on the issue. Build, review and fix rounds share one, posted when the closing review marks the PR ready; what a builder or reviewer says during the rounds is never posted.
- The PR opens as a draft before the review and is marked ready on the clean verdict. It gets one review comment then, and one more per later cycle of changes: never one per fix round.
- A PR is ready at 0 must-fix. Should-fix items and nits ride along with a must-fix round or go to the one follow-up issue; they never start a round.
- Two fix rounds is the cap, and the design does not change once round 1 has started.
- A leftover is a must-fix, never a deferred item: what the change replaced and did not remove, a doc or agent instruction still describing the old way, outside setup left unstated (the reviewer's section 5, item 13). What has to wait on a future event is written in the PR body's `Removed / Left behind` section with its tracking issue, never only in your report or in chat.
- If `--repo` is given, pass it to every `gh issue` and `gh pr` call and set `GH_REPO=owner/name` for every `gh api` call (which has no `--repo` flag); otherwise `gh` uses the current repo.
