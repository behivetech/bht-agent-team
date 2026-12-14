---
name: ci-cd-standards
description: How every BEhive Tech repo keeps CI/CD fast, cheap and correct - the release train (dev, release/<version> into staging, staging into main; what runs and deploys where), a usage budget (nothing on every push, drafts skip CI, e2e on label or dispatch, timeouts and cancelling concurrency, no automatic deploys, nothing new and automatic without the owner's yes); run each check once, only on what changed, at the right point in the flow; Turborepo scoping (--affected, task inputs, transit nodes, dry runs); when e2e runs; batching pushes; one pin for Node and the package manager. Preloaded into reviewer, frontend and backend; load it for any change to workflows, hooks, turbo.json, vercel.json or the toolchain. How turbo itself works (tasks, inputs and outputs, filters, caching) is in the turborepo skill.
user-invocable: false
---

# CI/CD standards

Waiting on CI is the team's most expensive habit. Every rule here exists so a check runs once, only on what changed, at the point in the flow where it can catch something. The repo's CLAUDE.md and `.claude/bht-profile.json` name its own commands, branches and workflows; where they say more, they win.

## Usage budget

GitHub Actions minutes and hosting build minutes cost money, and running out stops every repo on the account until the next cycle. These are the defaults; a repo's CLAUDE.md can only tighten them.

- **Nothing runs on every push unless it's required.** A `push` trigger is limited to the release and production branches. A `pull_request` workflow skips drafts: `ready_for_review` in its `types`, and `if: github.event.pull_request.draft == false` on its jobs (a required check skipped this way still passes).
- **One CI run per PR.** The team opens every PR as a draft and marks it ready only once its private review is clean (work-issue), so the review rounds and their fixes land before CI runs at all. Drafts get no CI, so a fix round costs none, and a PR is marked ready once. Every push to a ready PR runs CI again.
- **e2e runs only on its label (`run-e2e`) or on `workflow_dispatch`.** Never on a push, never on a draft.
- **Every job has `timeout-minutes`,** set to what it can really need, not left at GitHub's six-hour default.
- **Every workflow has a cancelling `concurrency` group** (`cancel-in-progress: true`), so a newer run replaces an older one. A release or publish job that would leave things half done uses `false`, and a workflow whose queued runs must all finish (the project sync) has no group; either says why in a comment.
- **Local hooks are the gate.** Lint, types and unit tests run in the pre-commit and pre-push hooks first. CI is the backstop on the PR, not the first place a mistake is found.
- **No automatic deploys.** Hosting builds start only when the owner runs a deploy (CLAUDE.md `## Deploy`). On Vercel, `vercel.json` keeps `git.deploymentEnabled` false and Vercel's PR comments stay off (setup-guides `vercel.md`). A deploy workflow is `workflow_dispatch` only (`templates/.github/workflows/deploy.yml`).
- **Nothing new and automatic without the owner's yes.** That covers a workflow, a schedule, a Vercel or other hosting project, and turning automatic deploys back on. Before proposing one, check what the account already spends (GitHub **Settings** → **Billing and licensing** → **Usage**, and the Vercel dashboard's **Usage** page) and say in the issue or PR what the new thing would add. The yes is recorded there.

## The release train

The default flow for every repo set up by the team (CLAUDE.md `## Release and QA` says `Flow: release train`, and `branches.base` in the profile is `dev`). Work is batched, so the heavy checks and the deploys run a few times per release, not on every merge.

- **Branches:** feature branches start from `dev` and are squash-merged into `dev`. When it's time to ship, a release branch `release/<version>` is cut from `dev` and opened as a PR into `staging`. Then `staging` is merged into `main`. `main` is production and only takes releases (and a hotfix cut from it).
- **What runs where:**
  - PRs into `dev`: the local hooks are the gate. CI is optional and runs only on affected packages, on PRs that aren't drafts. e2e runs only from the `run-e2e` label, and only for affected apps.
  - The release PR into `staging`: the full e2e suite, once per release head ("e2e" below).
  - `staging` into `main`: the QA agent, when it's on (`/bht-team:qa-release`). Then the owner merges.
  - `dev`, nightly (optional): only what changed since its last passing run.
- **Versions** are bumped on the release branch, by changesets in a version workflow. Packages publish only when the release reaches `main`, at most 9 packages per batch with 10 minutes 20 seconds between batches, so npm doesn't lock the account (the npm-publishing skill and its `scripts/npm-publish-batches.sh`).
- **Deploys:** nothing deploys on a merge. `dev` deploys only when someone asks, through a dispatch-only workflow. `staging` and production deploy from the release workflows, after that environment's migrations. Every `vercel.json` keeps Git deployments off.
- **Concurrency:** every release workflow (version, staging deploy, production deploy, publish) shares one concurrency group with `cancel-in-progress: false`, so a release step is never cut off halfway. Every job has `timeout-minutes`.
- **Main only** (a small repo, chosen at setup): feature branches start from `main` and PRs go into `main`. There is no `staging` and no release PR, so no full e2e suite and no QA agent. Production deploys only when the owner runs a deploy (`pnpm deploy:production` or the Deploy workflow), and packages publish from a dispatch-only workflow with the same batch limits. Everything else in this skill still holds, with `main` as the base branch.

## Each check runs once, at one point in the flow

- Lint, unit tests, type checks and builds run on PRs into the base branch (`branches.base`), and in the pre-push and pre-commit hooks. Nowhere else.
- A release PR (into `staging`, or `staging` into `main`) carries code that already passed on its own PR. It does not re-run them, unless it holds commits that are not on the base branch: a hotfix cut from production, or a cherry-pick. Those combinations were never tested together, so CI runs, scoped with `--affected` against the base branch. Merge commits and the release bot's version commit do not count. `staging` into `main` carries what `staging` already had, so it never runs CI.
- A push to production runs no checks: only migrate, deploy and publish.
- A required check the flow does not need on that PR is skipped with a job-level `if`, never deleted. A skipped required check passes; a missing one blocks the merge forever.
- Publishing needs built packages, so the release build stays. It should hit the shared cache, not rebuild.
- No two workflows, and no workflow and a hook, do the same job on the same commit. When you add a check, name the one place it runs and remove it from anywhere else.

## Labels never start work they are not for

- A label never starts lint, tests or builds. The CI workflow has no `labeled`/`unlabeled` trigger.
- A workflow that does listen to labels acts only on its own label, through a job-level `if` on `github.event.label.name` (`run-e2e` for PR e2e, the QA labels for a QA status). GitHub cannot filter by label name in `on:`, so any other label leaves a skipped run and starts no runner. That is the floor; nothing more is acceptable.
- A label that marks a state (`run-e2e` removed by the run that read it) must be removed with the workflow's own token, so the removal starts nothing.
- Issue labels trigger nothing: no workflow listens to `issues` events unless that is its whole job.
- A PR under the changeset paths that releases nothing commits an empty changeset (`pnpm changeset --empty`). It does not carry a skip label: a label the CI must read is a label that re-runs the CI.

## Scope every check to what changed (Turborepo)

- Run `turbo run <tasks> --affected` with `TURBO_SCM_BASE` set to the base branch in hooks (`origin/<base>`) and to the PR's base sha in CI.
  - turbo's local default base is `main`, which is wrong in a repo whose base is `dev`.
  - turbo diffs from the merge-base, so hooks and CI select the same tasks for the same commits, and commits merged into the base after the branch was cut do not count.
  - Uncommitted (staged and unstaged) edits count locally.
- A base ref that does not exist makes turbo exit with an SCM error, not select everything. Hooks check it first (`git rev-parse -q --verify "$BASE^{commit}"`) and print the fix (`git fetch origin <base>`). A stale base only selects more.
- CI checkouts need history for `--affected`: `fetch-depth: 0` (a too-shallow checkout marks everything changed).
- A task that reads a file outside its package lists that file in its `inputs`, root-relative as `$TURBO_ROOT$/path`. Otherwise a change there never selects the task and a cached result can hide a regression. Typical cases: a root `vitest.config.*` or `vitest.setup.*`, a generated file another app owns, shared fixtures.
- With `futureFlags.affectedUsingTaskInputs` (select tasks by their `inputs`, not by package), a task reaches dependents only through `dependsOn`. A task with no `dependsOn` of its own (usually `lint`) gets `"dependsOn": ["^transit"]` plus `"transit": { "dependsOn": ["^transit"] }`. No package defines `transit`, so nothing runs and the task stays parallel. Without it, a shared ESLint config change lints only the config package.
- Root config changes (`turbo.json`, the root `package.json`, the lockfile in ways turbo cannot map, `globalDependencies`) select everything. Expect a full run on a PR that touches them, and do not count it as a regression.
- `.prettierignore` lists every format prettier has no parser for (shell scripts, SQL, Dockerfiles, extensionless git hooks, TOML, Prisma, ignore files) and generator templates (`*.hbs`, whose text is the generated code). A hook or a `prettier --check $(git diff --name-only)` then skips them instead of failing.
- Prove every change to selection with dry runs, never by reading docs alone. Commit first, because uncommitted `turbo.json` edits select everything. Then `TURBO_SCM_BASE=HEAD turbo run <tasks> --affected --dry=json`, probing:
  - one app file (that app only);
  - one shared package file (that package plus every dependent);
  - the shared lint and TypeScript configs (every dependent's lint and check-types);
  - each out-of-package input you added.
- Parse `--dry=json` from the turbo binary itself (`node_modules/.bin/turbo`). `pnpm turbo` can print warnings ahead of the JSON.
- Never run two turbo builds that write the same `dist/` at once: a `verify` and a pre-push hook, or two worktrees sharing a cache dir. Wait for one to finish.
- Where the hooks run tests on push, run one builder at a time per repo, not several throttled ones: they share the machine, and every push waits on all of them. Parallel builders only when they touch disjoint packages and no shared file (the lockfile, app demos, guides, catalogs); a shared file is where they collide.

## Gate expensive setup on the same selection

- A slow setup step (a browser install, a service container, a database) runs only when a task that needs it is selected.
- Decide it from the same `turbo run ... --affected --dry=json` the task step uses, so the two cannot disagree. A path filter written by hand drifts.
- The gate fails closed: an unreadable plan, or a renamed or moved package it names, fails the step. It never skips the setup and leaves the test green while guarding nothing.

## e2e

- **PRs into the base branch:** e2e starts only from the `run-e2e` label, added once the review is clean and its fixes are pushed, on the head that will merge.
  - It runs only the suites of the apps turbo reports affected.
  - It never runs on drafts, never on every push, and never beside an open review.
  - It is never the full suite: the full suite is too slow for a PR, and the affected run is what gates a merge into the base branch.
  - After a fix that changes what e2e covers, remove and re-add the label once. After any other push, do not.
- **The release PR into `staging`:** the full suite against the real deployment and the release's own migrations, every release, once per release head.
  - It is the only test that runs the way production does. It is never skipped or narrowed because the PRs ran e2e.
  - Avoiding a duplicate start (a bot's version commit landing on the release PR) is fine; skipping the suite is not.
- **The base branch, on a schedule (optional, per repo):** at most nightly, each affected app's whole suite, affected since the last passing nightly run (`turbo ls --affected` from that run's commit). Nothing runs when no app is affected; every suite runs when there is no earlier passing run, or when it or turbo cannot be read. It catches interactions that two separately tested PRs can miss, so a release brings fewer findings. A failure there is fixed on the base branch before the next release.
- **Production (`main`):** no e2e.
- The e2e harness itself (the e2e workflow, its scripts, the browser install, the shared fixtures) belongs to no app package, so turbo reports nothing for it. A change to it counts as affecting every app with a suite: list those paths and OR a `git diff --name-only` against the merge-base with turbo's answer, or declare them as `$TURBO_ROOT$` inputs of each app's e2e task. Otherwise a broken harness passes its own PR with nothing run.
- Playwright's `--only-changed` follows imports, and e2e specs do not import the app. So per-app suites are the narrowest safe selection. Split a suite by area only when its runtime calls for it.

## Pushes

- Every push to an open PR restarts its CI and makes its e2e result stale.
- Write all the fixes for a round, verify them locally once (the hooks run the affected checks), then push once.
- Do not push while CI or e2e is running on the head unless the push fixes that run.
- Add `run-e2e` after the last push of the round, never before.
- Prefer one PR per piece of work. A change that must land in another repo first (a vendored plugin, a shared package) is the only reason to split. Vendor it from that repo's default branch after it merges, never from a branch.

## One pin for the toolchain

- Node is pinned once, in `package.json#devEngines.runtime` (`pnpm runtime set node <version>`).
  - pnpm downloads that version, runs every script on it and records it in the lockfile.
  - Workflows read it with `actions/setup-node` (v6.3.0 or later) and `node-version-file: package.json`. A hardcoded `node-version` is a must-fix.
  - Vercel takes only a major: each deployed app's `engines.node` names it (for example `26.x`), and it overrides the dashboard setting.
  - There is no `.nvmrc`. `check:versions` (or the repo's equivalent) compares the pin with every `engines.node`.
- The package manager is pinned in `packageManager`, and pnpm switches itself to it.
  - Wherever turbo runs, pnpm 12 or later must be a native install (the install script, `npm i -g`, or `pnpm/action-setup`). A pnpm 12 reached by self-switching or Corepack is a shebang-less placeholder that turbo cannot start (`ENOEXEC`, "Exec format error").
  - pnpm 11's native package has no Intel-Mac (darwin-x64) build. An Intel Mac runs a pnpm-11-pinned repo through the JS package, and moves to native only when the pin moves to 12.
- Upgrade the toolchain in an order where nothing breaks, one moving part per step. Test each against the others (turbo with the package manager, the lockfile format with `turbo prune`) before the next.

## Reviewing a CI/CD change

Read it against this skill as well as the reviewer's workflow checklist:
- Does any check now run in two places, or in a place the flow does not need?
- Does selection still reach dependents? Ask for, or run, the dry runs above.
- Does a gate fail closed?
- Is a version hardcoded?
- Does the e2e trigger match the rules above?
