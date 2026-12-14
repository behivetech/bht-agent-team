---
name: status
description: "Show where the agent team's work stands in this repo: what is waiting on the human, what is ready for an agent, what is blocked or stale, and epic progress. Use when the user asks \"status\", \"what's waiting on me\", \"what can run\", or at the start of a session."
argument-hint: "[--repo owner/name]"
allowed-tools: Bash(gh *), Read, mcp__plugin_bht-team_bht-cli__*
---

# Status $ARGUMENTS

Report the state of the issue flow in five short lists plus the epics. Use `gh` only; this is read-only.

## Gather

```
gh issue list --state open --limit 200 --json number,title,labels,updatedAt,comments,assignees --jq '.'
gh pr list --state open --limit 100 --json number,title,headRefName,isDraft,reviewDecision,statusCheckRollup,labels,updatedAt
```

For each PR labelled `qa-review`, `qa-passed` or `qa-failed`, also read `gh api repos/{owner}/{repo}/pulls/<n> --jq .head.sha` and `gh api --paginate repos/{owner}/{repo}/issues/<n>/comments --jq '.[].body'`: a complete report is a comment with `<!-- qa-report -->` and the first seven characters of that sha in its heading, and the PR carrying exactly one of `qa-passed` and `qa-failed` that matches its verdict and no `qa-review` (a PR still labelled `qa-review` next to such a report is not complete: either the terminal label is missing or the trigger label was left behind, and `/qa-release <pr>` repairs both). Reduce the labels to names. Today's date is in the environment; compute staleness from `updatedAt`.

## Classify

- **Waiting on you**: `design-review` or `contract-review` without the matching `-approved` label; `in-review` whose PR carries a clean reviewer verdict on its current head, with CI green and e2e clean or not needed (ready to merge); a PR labelled `qa-passed` or `qa-failed` whose complete report names the current head sha (the QA report is in, the release decision is yours). A terminal label whose report names an older sha is stale: a push landed after QA, so list that PR under Waiting on QA with the next action `/qa-release <pr>`, not here.
- **Waiting on QA**: open PRs labelled `qa-review`, shown with the days since update. Next action: `/qa-release <pr>` if no complete report carries the head sha (an incomplete one, `<!-- qa-report-incomplete -->`, does not count), if a complete report exists the PR belongs under Waiting on you instead; a report with the marker and the sha but no terminal label means the agent stopped before setting it, so the next action is `/qa-release <pr>` again (it repairs the label).
- **Ready to run**: every gate approved (or `ready`) and not `in-progress`/`in-review`; `in-progress` with a pushed branch and no open PR and no update for an hour (built, waiting for its review rounds: `/work-issue <n>` reviews the branch and opens the PR when it is clean); also `needs-design`/`needs-contract` issues with no handoff yet (an agent can start the gate). For each, name the next step in the words of work-issue. The design gate follows `design` in `.claude/bht-profile.json` (work-issue, "The design step"): with `by: supplied`, a `needs-design` issue waits on the repo's design team, so list it under Waiting on you with the next action "post the design link" or "add `design-approved`"; with `design: none` the label is no gate, and the issue is ready for the build.
- **Blocked**: label `blocked`, or any open `Blocked by #n`. Name the blocker.
- **Stale**: `in-progress` with no update for 1 day (an agent stopped without releasing it), `in-review` with no update for 7 days, or a review label waiting more than 7 days (`qa-review` more than 1 day).
- **Epics**: each `epic` label issue with children closed / total (children are issues whose body has `Part of #<epic>`; `gh issue list --search "Part of #<n> in:body"`).

## Print

One table per list: `#n | title | labels | days since update | next action` (PRs in the QA list show `PR #n`). Omit an empty list with one line saying so. Finish with one line: the single most useful thing the human can do right now.

With the bht-cli MCP server, `issue_list` and `github_get` (`repos/<o>/<r>/pulls?state=open`) give the lists over REST, which also works in cloud sessions; they carry only number, title, labels and dates, so for every issue you classify read `issue_read` (for `Blocked by`, `Part of` and the latest handoff) and for every open PR `pr_context` (checks and reviewer markers) before deciding its row. Pass `--repo` through to every `gh issue` and `gh pr` call when given; `gh api` takes no `--repo`, so set `GH_REPO=owner/name` for those.
