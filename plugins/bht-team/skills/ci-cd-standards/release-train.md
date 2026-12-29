# Release flow rules

Read this when you change or review how a release moves: the branches, the release pull request, versions and publishing, what deploys where, or a repo with `branches.flow` set to `release-train` or `main-only`.

## The release train

**Belongs to:** the flow, which is `branches.flow` in the profile and no group of `standards.off`. **Reason:** cost. Work is batched, so the heavy checks and the deploys run a few times per release, not on every merge.

The flow is the repo's choice, and the profile is the one place that records it. With `release-train` this section applies, and with `main-only` its last rule does. With no flow recorded (no `branches.flow`, or no profile) neither is assumed: keep `branches.base` as it is, raise nothing from this section, and leave the question to setup, which recommends the release train and gives this reason. The branch names below are the train's defaults; the repo's own are `branches.base`, `branches.staging`, `branches.production` and `branches.releasePrefix`.

- **Branches:** feature branches start from `dev` and are squash-merged into `dev`. When it's time to ship, a release branch `release/<version>` is cut from `dev` and opened as a PR into `staging`. Then `staging` is merged into `main`. `main` is production and only takes releases (and a hotfix cut from it).
- **What runs where:**
  - PRs into `dev`: the local hooks are the gate. CI is optional and runs only on affected packages, on PRs that aren't drafts. e2e runs locally or by hand (`workflow_dispatch`), and only for affected apps.
  - The release PR into `staging`: the full e2e suite, once per release head ("e2e" in `e2e.md`).
  - `staging` into `main`: the QA agent, when it's on (`/bht-team:qa-release`). Then the owner merges.
  - `dev`, nightly (optional): only what changed since its last passing run.
- **Versions** are bumped on the release branch, by changesets in a version workflow. Packages publish only when the release reaches `main`, at most 9 packages per batch with 10 minutes 20 seconds between batches, a safe pace learned from experience, not a limit npm documents: npm locked an account that published many packages fast, and the pace is kept because it costs minutes where a lock costs days (the npm-publishing skill, and the extras plugin's `npm-publish-batches.sh`).
- **Deploys:** nothing deploys on a merge. `dev` deploys only when someone asks, through a dispatch-only workflow. `staging` and production deploy from the release workflows, after that environment's migrations. Every `vercel.json` keeps Git deployments off. **Group:** `manualDeploys`: with it off, a deploy on a merge into the base branch and the host's own Git deployments are not raised.
- **Concurrency:** every release workflow (version, staging deploy, production deploy, publish) shares one concurrency group with `cancel-in-progress: false`, so a release step is never cut off halfway. Every job has `timeout-minutes`.
- **Main only** (`branches.flow` is `main-only`; a small repo, chosen at setup): feature branches start from `main` and PRs go into `main`. There is no `staging` and no release PR, so no full e2e suite and no QA agent. Production deploys only when the owner runs a deploy (`hosting.productionCommand` in the profile, or the Deploy workflow), and packages publish from a dispatch-only workflow with the same batch limits. Everything else in this skill still holds, with `main` as the base branch.
