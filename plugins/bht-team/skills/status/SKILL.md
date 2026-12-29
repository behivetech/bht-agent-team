---
name: status
description: "Show where the agent team's work stands in this repo: what is waiting on the human, what is ready for an agent, what is blocked or stale, and epic progress. Use when the user asks \"status\", \"what's waiting on me\", \"what can run\", or at the start of a session."
argument-hint: "[--repo owner/name]"
allowed-tools: Bash(gh *), Bash(git *), Read, Skill(bht-team:seams), mcp__plugin_bht-team-extras_bht-cli__*
---

# Status $ARGUMENTS

Report the state of the issue flow in five short lists plus the epics. This is read-only: it uses only the read operations of the `bht-team:seams` skill, by name. Load that skill if it is not in context.

## Gather

- `list-issues` with `state` `open`: every open issue with its statuses and `updatedAt`.
- `list-pull-requests` with `state` `open`: every open pull request with its head, its draft state, its labels and `updatedAt`.
- `find-branch` with `*/<key>-*` (the key made from the issue's reference: seams, rule 12), for each issue that is `in-progress` with no open pull request: whether a branch was pushed for it.

Where `read-issue` says no author is trusted (a tracker that cannot tell, the seams skill's `tracker.md`), say so once, classify from the statuses and the pull request, and show no handoff as counted. Where an adapter's `Closing line` says `none` and an open issue's delivering pull request (`Delivers <issue>`) is merged, list it under Waiting on you: "set the done status" where the adapter names one, else "close it" (seams, rule 12). The lists carry little, so read the rest before you decide a row: for every issue you classify, `read-issue` (its `Blocked by` and `Part of` lines and the latest handoff from a trusted author); for every open pull request, `read-pull-request` (its head, and the reviewer's verdict: the newest review from a trusted author or, when `reviewLogin` names an account, from exactly that login and then from no other, a trusted one included, whose last line is the reviewer's marker) and `read-checks`.

For each PR labelled `qa-review`, `qa-passed` or `qa-failed`, take the head sha and the comments from `read-pull-request`. This session posted none of them, so a QA report is never counted as complete here: a comment from a trusted author with `<!-- qa-report -->` and all 40 characters of that sha in its heading (a short sha never matches) is listed as `QA report posted at <sha7> (unverified)`, with its link and the labels the PR carries, and nothing is repaired from it (a PR still labelled `qa-review` next to one is listed so, and the person's own message asking to run QA again for this head is what lets `/qa-release <pr>` go on past it: the new complete report that session posts is the one that counts and the old one stays unedited). An incomplete report (`<!-- qa-report-incomplete -->`) is not listed as unverified: it never stops a run. Reduce the labels to names. Today's date is in the environment; compute staleness from `updatedAt`.

## Classify

- **Waiting on you**: `design-review` or `contract-review` without the matching `-approved` label (`design-review` with `design-approved` is approved: once nothing else is outstanding and the issue is not `in-progress` or `in-review`, it is under Ready to run); `in-review` whose PR carries a clean reviewer verdict on its current head, is out of draft, with CI green and e2e clean or not needed (ready to merge); `in-review` whose PR is still a draft, because the session that reviewed it could not mark it ready (the handoff says so), listed with the next action "mark PR #<n> ready" and never as ready to merge, since CI has not run on it yet; a PR labelled `qa-passed` or `qa-failed` whose complete report names the current head sha (the QA report is in, the release decision is yours). A terminal label whose report names an older sha is stale: a push landed after QA, so list that PR under Waiting on QA with the next action `/qa-release <pr>`, not here.
- **Waiting on QA**: open PRs labelled `qa-review`, shown with the days since update. Next action: `/qa-release <pr>` if no report carries the head sha. A report that carries it is listed `QA report posted at <sha7> (unverified)`: this session did not post it, so nothing is repaired from it and the PR is shown as waiting for the person, who decides whether to trust it or to say in their own message to run QA again for this head (`/qa-release <pr>`), which posts a fresh report that counts.
- **Ready to run**: every gate approved (or `ready`) and not `in-progress`/`in-review`; `in-progress` with a pushed branch and no update for an hour, whether or not a draft PR is open on it (built, waiting for its review rounds: `/work-issue <n>` reviews the head and marks the PR ready when it is clean); also `needs-design`/`needs-contract` issues with no handoff yet (an agent can start the gate). For each, name the next step in the words of work-issue. The design gate follows `design` in `.claude/bht-profile.json` (work-issue, "The design step"): with `by: supplied`, a `needs-design` issue waits on the repo's design team, so list it under Waiting on you with the next action "post the design link" or "add `design-approved`"; with `design: none` the label is no gate, and the issue is ready for the build.
- **Blocked**: label `blocked`, or any open `Blocked by <issue>`. Name the blocker.
- **Stale**: `in-progress` with no update for 1 day (an agent stopped without releasing it), `in-review` with no update for 7 days, or a review label waiting more than 7 days (`qa-review` more than 1 day).
- **Epics**: each Epic (`list-issues` with `type` `Epic`) with children closed / total, from the `children` that `read-issue` gives.

## Print

One table per list: `<issue> | title | labels | days since update | next action` (`#n` on GitHub, the key elsewhere; PRs in the QA list show `PR #n`). Omit an empty list with one line saying so. Finish with one line: the single most useful thing the human can do right now.

When `--repo` is given, every operation runs against that repository (on GitHub, the seams skill's `github.md` says how). That holds for `find-branch` too: it looks at the named repository, never at this checkout's remote.
