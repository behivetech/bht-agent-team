# Opening the draft pull request

Read this when a build is pushed and no pull request covers its branch yet, or only the contract's draft does: before round 1 starts.

## The draft pull request

Open it as a draft as soon as the build is pushed, before round 1, so the review's last report posts straight to it as the verdict. It is not a handoff: nobody is asked to look at it, and no review, comment or label goes on it during the rounds.

1. `open-pull-request` with `draft` true, against the base branch, with the builder's title and `PR_BODY.md` as the body, after `list-pull-requests` for the branch shows none is open. It carries the issue's closing line (seams, rule 12), the QA-notes checkbox where the repo has one, and the `Removed / Left behind` section where the builder wrote one. When the branch already has the contract's draft PR, that is the PR: replace its body with `update-pull-request`, never open a second one. Then remove the file (`git -C <worktree> clean -f PR_BODY.md`).
2. Leave it a draft until the closing review. Drafts get no CI (ci-cd-standards, "Usage budget": a `pull_request` job that runs on drafts is a finding), so fix rounds cost no CI runs, and the second opinion can read the PR on GitHub from round 1. The tradeoff: CI first reports when the closing review marks it ready, and a red check then costs one more cycle; accepted, since the local hooks already run lint, tests and type checks before each push, and the reviewer's CI prediction check runs the format and lint checks on the changed files at the head; what is left for CI is what only CI runs. The labels do not move: `in-progress` stays until the PR is marked ready.
