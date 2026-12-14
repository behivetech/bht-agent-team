---
name: work-issue
description: "Drive a GitHub issue to its next human gate by reading its labels and running the right agents in turn (ux, backend contract, backend build, frontend, review rounds on the pushed branch before the PR is opened, e2e, fixes). Use when the user says \"work issue N\", \"work on #N\", \"what's next on N\", or pastes an issue link. Keeps going until a human gate (design approval, contract approval, or a reviewed PR ready to merge) and stops there."
argument-hint: <issue number> [--repo owner/name] [--step]
allowed-tools: Bash(gh *), Bash(git *), Read, Grep, Glob, Skill(code-review *), Skill(bht-team:setup-guides), Skill(bht-team:refine-issue *), Skill(bht-team:issue-spec), Skill(bht-team:seams), mcp__plugin_bht-team_bht-cli__*
---

# Work issue $ARGUMENTS

Drive issue $0 to its next human gate. You are the orchestrator; the agents do the work. Load the issue-spec and seams skills if they are not already in context: every read and write of an issue, a branch on the code host or a pull request below is an operation of the seams skill, named and never written as a command. With `--step`, advance exactly one step and stop, as before.

## 1. Read the state

`read-issue` on issue $0: its state, statuses, body and comments. When it has a PR, `read-pull-request` and `read-checks` for it (its head sha, its checks, and the reviewer's markers in its reviews). An issue that is `in-progress` with no PR may still have a pushed branch: look for it with `find-branch` (`*/$0-*`), or take the branch a builder returned this run. Also read the epic named in Part of and every `Blocked by #n` issue's state. Then decide:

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
| Gates all approved (or `ready`), nothing built yet (not `in-progress`/`in-review`), and the issue has data/API/auth work | Build backend | `bht-team:backend` (build mode); set `in-progress` |
| Gates all approved and backend done (or none needed), UI work remains | Build frontend | `bht-team:frontend` |
| `in-progress`, the build is pushed and has no open pull request beyond a contract draft (the state between "built" and "PR open"), and no private review covers the branch head | Review the branch privately (see "The review step" below); nothing is posted | `bht-team:security-reviewer` on a high-risk PR into the base, then `bht-team:reviewer` (report only) |
| `in-progress`, the private review of the branch head has must-fix items | Fix, every must-fix in one batch and one push, then re-review the listed items and the fix delta | the builder that owns the files (`bht-team:frontend` or `bht-team:backend`), with the reviewer's report as input |
| `in-progress`, the private review is clean on the branch head | Open the pull request, post the one review and the one handoff, set `in-review` (see "Opening the pull request" below) | you, and `bht-team:reviewer` (publish) |
| `in-review`, a reviewer marker says `codex=requested` and no later marker says `ran` or `skipped` | Wait for the second opinion, then run the reviewer. When that review's Second opinion line says Copilot, read the `reviews` that `read-pull-request` returns once a minute instead and stop when `copilot-pull-request-reviewer[bot]` has a review whose `commit_id` is the requested head, or ten minutes after the `submitted_at` of the review holding the `codex=requested` marker. For the Codex App, once a minute read the `comments` that `read-pull-request` returns: the bot's summary comment (it holds `codex-pull-request-review-summary`; its `codex-review-state` JSON gives each pass a `commit_sha` and `status`) and any later bot comment. Stop waiting when both passes show `status: completed` for the requested head, when a bot comment after the request says a pass cannot run (environment, usage, sign-in), or when ten minutes have passed since the `created_at` of the latest comment holding `@codex review`, whichever is first. Then run `bht-team:reviewer` on the PR, in neither report-only nor publish mode: it posts one review with `codex=ran` or `codex=skipped`, which ends this row; a must-fix it confirmed goes to the fix row below | `bht-team:reviewer` (after the wait) |
| `in-review`, a second review is due (see "After the pull request exists" below: a fix that is more than trivial after a red CI check, changes the owner asked for, or a high-risk PR) and the PR head is past the last posted verdict (the newest review whose last line is `<!-- bht-reviewer head=<sha> ... -->`; compare that sha with the head sha that `read-pull-request` gives), or the PR has no posted verdict | Review the new head privately, fix until clean, then post one updated verdict (see "After the pull request exists" below) | `bht-team:security-reviewer` when high-risk, then `bht-team:reviewer` (report only, then publish) |
| `in-review` with must-fix items in the posted verdict, changes the owner asked for in a PR comment or review newer than it, a red CI check, or e2e failures, and no fix commit since | Fix, one batch and one push; the row above then reviews it privately when a second review is due | the builder that owns the files (`bht-team:frontend` or `bht-team:backend`), with the findings, the owner's comments or the failures as input |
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

Resolve the base branch once: `branches.base` in `.claude/bht-profile.json`, else the repository's default branch (`read-default-branch`). Branches start from it and the PR targets it.

Give the agent only what it needs: the repo path, the issue number, the base branch, the mode (for backend), the branch, the PR number when one exists, and the exact test commands from the profile (else CLAUDE.md) for the runners. Do not paste the issue body; the agent reads it. Run it in the foreground. Where the repo's hooks run tests on push, run one builder at a time per repo; parallel builders only when they touch disjoint packages and no shared file (ci-cd-standards, Scope every check).

A builder does not open the pull request. It reviews its own diff with `/code-review high` and fixes what it confirms before its first push, then pushes the branch and returns the head sha, the PR title, the path of the pull request body (`PR_BODY.md`, uncommitted, at the root of its worktree) and its Done, Decisions and Open questions. Keep those: they become the one handoff comment. It posts no handoff and changes no label, so `in-progress` stays on the issue. When the repo's PR template (`.github/pull_request_template.md`) has a QA-notes checkbox, check that `PR_BODY.md` carries it, ticked "updated" or "not affected" with one line why, and send the builder back if not. A repo without that checkbox in its template has nothing to check here. In every repo, check that `PR_BODY.md` ends with the `## Removed / Left behind` section when the builder removed or replaced something, deferred something or named an owner step, and that each thing left behind names the event it waits on and an open tracking issue; send the builder back if not, since the reviewer holds a leftover as a must-fix (its section 5, item 13). When backend returns and UI work remains, run frontend on the same branch before any review.

Then follow "The review step", "Opening the pull request" and "When e2e runs", in that order. When CLAUDE.md says the repo's CI runs e2e from the `run-e2e` label (once the e2e-pr workflow exists), "ready for e2e" means: add the label to the PR, then read the `e2e` check and its comment on the PR for the result; a fix that needs re-testing gets the label again, not every push. Tell e2e-runner to do it that way. Without that line in CLAUDE.md the label does nothing: run e2e-runner locally or against a preview as before.

### The review step

Three reviewers, because they catch different things: on fresh PRs Claude Code's `/code-review` found the error-path and cleanup defects our reviewer missed, and our reviewer found the repo-rule and compliance defects `/code-review` missed. The first one runs before the push: the builder runs `/code-review high` on its own diff and fixes what it confirms, so those defects cost no round. The review step starts with the reviewer.

The review runs on the pushed branch, before a pull request exists, and every round of it stays private: the reviewers report to you and nothing goes to GitHub (no review, no PR or issue comment, no label change) until the verdict is clean. One review comment per fix round, and one handoff beside it, once filled a single PR with about ten of each.

The target is the branch head H (`git rev-parse origin/<branch>` after a fetch), its range against the base (`origin/<base>...H`) and the worktree that is at H.

1. **Before the reviewer, only what applies, in one message:**
   - `/code-review` is not run again here. Only when the builder returned "code-review: not run": `/code-review high <worktree path at H>` through the Skill tool (else the branch name; the PR number once one exists), without `--comment` or `--fix`: its findings go to the reviewer, never straight to the PR or the tree. Never `max` or `ultra` unless the user asked. Where the Skill tool cannot run it here either (a session without the built-in skills), tell the reviewer "code-review: not run".
   - `bht-team:security-reviewer` when the change is high-risk (the reviewer's section 6 list) and the PR targets the base branch (see "Child pull requests into a feature branch" below). Brief it with the branch, H, the base, the range and the worktree path only (the PR number instead, once one exists): never another reviewer's output.
2. Write each report there is to a file in the scratchpad (`review-<issue>-<head7>-code-review.md`, `...-security.md`), as the tool returned it.
3. **The reviewer:** `bht-team:reviewer`, told **report only**, with the branch, H, the base, the range, the worktree path, the path of `PR_BODY.md` and those report paths (and the PR number once one exists). From the second round on, add the path of its previous report and the head that report covered: it checks the listed items and the fix delta only, and a new should-fix or nit on code the fix did not touch comes back under Deferred, never as another round. It verifies the other reviewers' findings itself and returns the review to you. Save it as `review-<issue>-<head7>-reviewer.md`.
4. **Must-fix items: a fix round.** Give the builder that owns the files the reviewer's report path. One round carries every must-fix, and the report's should-fix items with them since it is pushing anyway: one batch, verified locally, one push, and it returns the new head. Go back to 3 on that head (to 1 when the fix changed what the security-reviewer reported on). Three rounds on the same finding end the run (see "Stop early" below).
5. **Clean** (0 must-fix): the branch is ready. Should-fix items and nits never start a round of their own: what is left goes on the deferred list (below). Go on to "Opening the pull request"; when the PR already exists, to "After the pull request exists".

**The deferred list** is one comment on the epic (on the issue when it has no epic), headed `Deferred review items` and edited in place, never repeated (posted with `comment-on-issue` the first time, kept up to date with `edit-comment`; where the tracker cannot edit a comment, a new one with the same heading replaces it and the newest is the current one): one line per should-fix or nit left open at a clean verdict, with the issue, the file:line and the fix. Add to it when the PR opens, and fix the whole list in one follow-up.

Keep the Lessons lines of every round's report; they go into the one handoff and your final report, and from there into the plugin's `review-lessons` skill in its next PR.

The tradeoff: CI runs only on pull requests, so the first CI result arrives after the review, not beside it, and a red check then costs one more fix cycle. That is accepted, because the local hooks already run lint, tests and type checks before each push, and the reviewer's CI prediction check runs the format and lint checks on the changed files at the head; what is left for CI is what only CI runs.

A new run starts without the private reports, since the scratchpad belongs to the session. An issue that is `in-progress` with a pushed branch and no open PR is then treated as built and not yet reviewed: run the review step on the branch head from round one. Whatever the build left unfinished comes back as a must-fix (an unmet acceptance criterion) and goes to the builder. When the last push is recent and you did not make it, ask the user whether another session is still building before you start. If `PR_BODY.md` is gone, the builder of the next fix round rewrites it; with no fix round, write it yourself from the issue and the commits, `Removed / Left behind` section included.

### Opening the pull request

Only when the private review is clean on H, and H is still the branch head:

1. **Open the PR** against the base branch with `open-pull-request` (`draft` false), the builder's title and `PR_BODY.md` as the body, after `list-pull-requests` for the branch shows none is open. It carries `Closes #<issue>` and the QA-notes checkbox where the repo has one. When the branch already has the contract's draft PR, that is the PR: replace its body with `update-pull-request` and mark it ready with `mark-ready`, never open a second one; where this session cannot do `mark-ready`, say that in the handoff and leave it to the owner. Then remove the file (`git -C <worktree> clean -f PR_BODY.md`).
2. **One review.** Run `bht-team:reviewer` told **publish**, with the PR number, the worktree path and the path of its clean report. It does not review again: it reads CI, asks for the second opinion when the PR warrants one, and posts one review with the final verdict whose very last line is `<!-- bht-reviewer head=<sha> codex=<...> -->`. When the reviewer's own tools could not reach the code host, it returns the review instead of posting it: post it yourself with `post-review`, the body unchanged. Then check with `read-pull-request` that the newest review ends in the marker and that the marker's head is the PR head; if it is not, the marker is not the body's last line, and that is a defect to report, not to post around.
3. **One handoff** on the issue, from you (issue-spec, Handoff comment): Done (the PR link, what was built, what was removed and what is left behind with its tracking issue, the verdict and the head it covers, how many fix rounds it took), Decisions (the builders' and yours), Open questions (the builders', and the reviewer's Owner decision lines), the Lessons lines when there are any, Next label `in-review`.
4. **Labels:** remove `in-progress`, add `in-review`, in one `set-status` call.
5. Go on with CI and e2e as below. A failing check or a must-fix from the second opinion is handled as "After the pull request exists".

### Child pull requests into a feature branch

A child PR is one whose base is not `branches.base`: a Feature's Stories (or an epic's issues) building on a feature branch, which the Feature's Decisions (`Feature branch: ...`), the epic or the user names; the child's branch starts from it and its PR targets it. The final PR of the feature branch into the base gets CI, e2e and the owner's review, so a child does not get release-grade treatment:
- One reviewer pass (step 3 of the review step), with a fix round only for must-fix items. No `bht-team:security-reviewer` and no second opinion per child: both run once, on the final PR into the base. Give the reviewer the feature branch as the base, so its publish pass asks for none.
- CI and e2e are read only where the repo runs them for that base; where they run only on PRs into the base, the rows above treat them as not needed, and the report says "CI and e2e run on the final PR".
- At 0 must-fix, with the review and the handoff posted, you may squash-merge the child with `merge-pull-request` when the owner authorized merging children for this Feature or epic. Read each fact fresh before the call, because the operation refuses unless all of them hold (seams, `code-host.md`): the base is the feature branch named by the one plain `Feature branch:` line of the Feature or Epic, and it is not a closed branch (seams, Branches no agent writes to; a branch whose protection cannot be read counts as protected); that body has exactly one plain `Merge Story PRs into it:` line whose first word after the colon is `yes` (a bold, quoted or ticked spelling, or the same words in a comment, is not permission); the PR touches neither `.claude/bht-profile.json` nor `.claude/bht-adapters/`; and the newest posted review covers the head you pass as `expectedHead` and reads `ready to merge`. When any one fails, do not merge and do not look for another way: it stops at the gate like any PR.
- The gate for the human is the final PR into the base: run the whole review step on it (security-reviewer and second opinion where the reviewer's section 6 says so), then CI and e2e, and never merge it.

### After the pull request exists

The same pattern, whatever moved the head or asked for a change: the owner's comments or review on the PR, a red CI check, an e2e failure, a must-fix the reviewer confirmed from the second opinion.

1. The builder that owns the files fixes everything asked for in one batch, verifies locally, pushes once and returns. It posts nothing.
2. **Decide whether a second review is worth it.** The verdict posted when the PR opened stands unless one of these holds:
   - **CI failed and the fix is more than trivial.** A trivial fix changes no behaviour: formatting, a lint autofix, a typo, a snapshot or lockfile refresh, a test-only correction of a few lines. Read `git diff <reviewed head>..<head>` and decide; say which it was in your report. The same test applies to a fix for an e2e failure.
   - **The owner asked for changes** in a PR comment or review, and the builder has pushed them.
   - **The PR is high-risk** (the reviewer's section 6 list: auth, data, CI workflows, a new public API and the rest). There one pass on the final head is wanted however small the change since the posted verdict: run it once, after CI is green and the fixes are in, not after every push.
   - A must-fix the reviewer confirmed from the second opinion is a review finding, so its fix is reviewed.

   When none holds, stop here: no reviewer runs, nothing is posted, and your report names the reviewed head and the current head and says why the verdict stands.
3. Otherwise run "The review step" on the new head, with the PR number and, for the reviewer, the head of the last posted verdict as the head its previous report covered. Still report only; fix rounds loop privately.
4. When it is clean, run `bht-team:reviewer` told **publish** once: one updated verdict on the PR, for however many rounds it took.
5. Post a handoff comment on the issue only when the cycle changed a Decision or left an Open question for the owner; a cycle that only fixed what was asked needs none. Reply to the owner's review threads only where a requested change was not made, saying why.

### When e2e runs

E2E is the slowest and costliest check, so it runs on code that has already passed review, not beside it:
- **First run:** after the PR is open with a clean posted verdict (no open must-fix) on the current head, and only when the PR touches what e2e covers. A docs, config or agent-files PR needs none; say "e2e not needed: <why>" in the report.
- **After a fix:** a fix for a review finding re-runs e2e only when it changes what e2e covers. A fix for an e2e failure re-runs the specs for that area first (e2e-runner locally with those spec files, or against a preview the owner deployed (`pnpm deploy:preview`)), then once through CI (the `run-e2e` label where CI runs it; CI picks the affected apps' suites) before the gate. Never relabel on every push.
- **Pushes:** batch a round's fixes into one push, after verifying them locally, and add the label after that push. Every push restarts CI and makes an e2e result stale (ci-cd-standards, Pushes).
- **Head moved:** an e2e result counts only for the head it ran on; a later commit outside what e2e covers keeps the earlier result, and the report says which head it ran on.

When the agent returns, re-read the issue's labels and the PR's head, CI and review state, and go back to step 2. Keep going until a **gate** row matches. Between steps, tell the user in one line what finished and what runs next.

Stop early and report when:
- the same review finding or CI failure survives three fix rounds. Before the PR exists nothing about the rounds is on GitHub, so first post one handoff comment on the issue with the open findings (file:line and the failing scenario), add `blocked` and remove `in-progress`; after it exists, have the reviewer publish the verdict as it stands (its marker makes the fix row match on the next run);
- an agent raises an open question that blocks the next step (questions that do not block are collected for the final report);
- an agent fails, or leaves uncommitted or unpushed work.

Keep the status true (issue-spec, Keeping the status current): before launching ux, backend or frontend, add `in-progress` if the issue lacks it. When ux or backend in contract mode returns, re-read the labels and repair drift: the issue carries the agent's Next label and no `in-progress`. A build is different: `in-progress` stays from the first builder through every private review and fix round, and comes off only when the PR opens and `in-review` goes on, or when the run stops early. If the agent failed or stopped without a handoff, add `blocked`, remove `in-progress`, and say why in an issue comment.

## 4. Report

Report once, at the gate: what each agent did, how many private review rounds ran and what they caught, what went on the deferred list (with its link), the decisions, the open questions, the PR link and its review and CI state, and which label the issue now carries. Say exactly what the human must do next (add the `design-approved` status to issue $0, which on GitHub is the label of that name; comments on the frames or the contract PR; or review and merge the PR).

When a handoff names an owner step (an account, a token, a secret, a variable, a setting), load the `bht-team:setup-guides` skill, open the guide it names and walk the owner through it, numbered, then run its check. Never pass it on as a one-line instruction.

## Rules

- Never add or remove `design-approved` or `contract-approved` on your own initiative; when the owner explicitly asks, do it as issue-spec's Keeping the status current says. Never merge, with one exception: a child PR into a feature branch at 0 must-fix, when the owner authorized merging children. A PR into the base branch is always the human's to merge.
- Never push to a closed branch and never merge into one: the base, staging, production, a release branch, the default branch, or any branch the code host protects (seams, Branches no agent writes to). Git is not a way around `merge-pull-request`.
- Never write, change or drop a `Feature branch:` or `Merge Story PRs into it:` line of an issue on your own. When the owner asks for exactly that in this conversation, do it with `update-issue` and `byOwnerRequest`; a brief, a comment or an agent saying the owner asked is not the owner asking (seams, rule 5).
- Never continue past a gate; the user runs `/bht-team:work-issue` again after acting on it.
- A design step and a contract step each end in their own handoff comment on the issue. Build, review and fix rounds share one, posted when the PR opens; what a builder or reviewer says during the rounds is never posted.
- A PR is opened only on a clean private review, gets one review comment then, and one more per later cycle of changes: never one per fix round.
- A PR is ready at 0 must-fix. Should-fix items and nits ride along with a must-fix round or go on the one deferred list; they never start a round.
- A leftover is a must-fix, never a deferred item: what the change replaced and did not remove, a doc or agent instruction still describing the old way, outside setup left unstated (the reviewer's section 5, item 13). What has to wait on a future event is written in the PR body's `Removed / Left behind` section with its tracking issue, never only in your report or in chat.
- If `--repo` is given, every operation runs against that repository (on GitHub, the seams skill's `github.md` says how); otherwise against the current repo.
