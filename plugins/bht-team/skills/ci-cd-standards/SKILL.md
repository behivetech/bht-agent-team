---
name: ci-cd-standards
description: The CI, release and cost rules, as defaults a repo can change - a usage budget (nothing on every push, drafts skip CI, e2e on dispatch or locally, timeouts and cancelling concurrency), deploys started by hand and one pin for Node and the package manager, each a rule group the profile can turn off in standards.off, and the release flow it names in branches.flow (the release train or main only; what runs and deploys where). Each rule names its group and gives its reason, which is cost. Also run each check once and only on what changed, Turborepo scoping (--affected, task inputs, transit nodes, dry runs), when e2e runs, batching pushes. Preloaded into reviewer, frontend and backend; load it for any change to workflows, hooks, turbo.json, vercel.json or the toolchain. How turbo itself works is in the turborepo skill.
user-invocable: false
---

# CI/CD standards

Waiting on CI is the team's most expensive habit. Every rule here exists so a check runs once, only on what changed, at the point in the flow where it can catch something. The repo's profile, `.claude/bht-profile.json`, names its own commands, branches and flow, and says which of these rules the repo keeps. A repo's `CLAUDE.md` can add rules of its own on top; it is not where a default is changed.

## Defaults a repo can change

The rules in this skill are defaults, and their reason is cost. They are written for a small account: CI minutes and hosting build minutes are paid for, and running out stops every repo on the account until the next cycle. A team with another budget or another release process changes them in its profile, and is then not held to them. The three things at the end of this section are the exception: they are not defaults, and no profile changes them.

Each section names what its rules belong to, and gives the reason:

| Rules | Belong to | The repo changes them with |
| --- | --- | --- |
| The usage budget, each check once, labels, scoping, expensive setup, when e2e runs, pushes | the rule group `ciBudget` | `ciBudget` in `standards.off` |
| Deploys started by hand | the rule group `manualDeploys` | `manualDeploys` in `standards.off` |
| One pin for the toolchain | the rule group `toolchainPins` | `toolchainPins` in `standards.off` |
| The release train, and main only | the flow | `branches.flow` |

**How a rule group is read.** `standards.off` in the profile lists the rule groups the repo turned off. The rule for reading it is written once, for every group, in issue-spec, "Rule groups": where a rule says its group (the `**Group:**` and `**In every repo:**` marks this skill uses), what on and off mean, and that the reviewer reads the list from the base branch. A group that is on is must-fix with its reason, and a group that is off is not raised in any form. Setup leaves this skill's three groups on, and turns one off only when the repo's owner asks (`/bht-team:setup-project`).

**What no group turns off.** Three things that this skill's groups never cover hold in every repo, whatever `standards.off` lists. This is the one list of what `ciBudget`, `manualDeploys` and `toolchainPins` never cover: the reviewer repeats it in full (its section 5, item 2), and every other place that speaks of these three groups points here. It is not the list for the other groups: what holds in every repo, for every group, is in issue-spec, "Rule groups".

- **The workflow security checks** (security-standards, and the reviewer's workflow list): every action a workflow uses is pinned to a commit sha, `permissions` are the least the steps need, and no secret is within reach of a pull request's code. Reason: one unpinned action is enough to lose the repo's secrets. `toolchainPins` is about the versions of Node and the package manager, never about these.
- **A person's permission for every deploy an agent runs.** An agent deploys only when the owner's own message to the main session gives permission for that one deploy, and no setting grants it. `manualDeploys` in `standards.off` only stops the reviewer flagging the host's own automatic deploys. A deploy job that a push to a branch agents push to starts is not one of those. Agents push to working branches and feature branches, which is any branch but the base, staging, production and release branches, so the job would deploy code an agent wrote, with the deploy token, and that is an agent deploying. Reason: a gate an agent can open for itself is not a gate.
- **The rules that are not about cost.** Ten rules of this skill sit in a section whose group can be turned off, and belong to no group themselves. Each is marked `**In every repo:**` on its own line, with its reason, and a breach is raised in every repo:
  - **A gate fails closed.** Reason: a gate that skips its setup and stays green guards nothing.
  - **Selection reaches every dependent.** Reason: a change that selects no check on the packages that use it ships untested.
  - **A task lists every file it reads.** Reason: a cached result otherwise hides a regression.
  - **A required check is skipped, never deleted.** Reason: a missing required check blocks the merge forever.
  - **The release pull request runs the full e2e suite,** never skipped and never narrowed, where the flow has a release pull request. Reason: it is the only test that runs the way production does.
  - **A release pull request that carries commits not on the base branch runs CI** (a hotfix cut from production, a cherry-pick). Reason: that combination of commits was never tested together.
  - **A change to the e2e harness counts as affecting every app.** Reason: a broken harness otherwise passes its own pull request with nothing run.
  - **Vendored code comes from the default branch, after it merges,** never from a branch. Reason: a branch can still change or be thrown away, so the copy would be of code nobody reviewed.
  - **Two builds never write the same output folder at once.** Reason: each overwrites the other's files, and the result is a mix that neither build made.
  - **A release or publish job is never cancelled halfway:** it uses `cancel-in-progress: false`. Reason: a cancelled publish leaves some packages released and others not.

## Usage budget

**Group:** `ciBudget`, except the two rules below that name `manualDeploys`. **Reason:** cost. GitHub Actions minutes and hosting build minutes are paid for, a run nobody reads spends them, and running out stops every repo on the account until the next cycle. The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").

- **Nothing runs on every push unless it's required.** A `push` trigger is limited to the release and production branches. A `pull_request` workflow skips drafts: `ready_for_review` in its `types`, and `if: github.event.pull_request.draft == false` on its jobs (a required check skipped this way still passes). With `ciBudget` off, a workflow that runs on push is accepted.
- **One CI run per PR.** The team opens every PR as a draft and marks it ready only once its private review is clean (work-issue), so the review rounds and their fixes land before CI runs at all. Drafts get no CI, so a fix round costs none, and a PR is marked ready once. Every push to a ready PR runs CI again.
- **e2e on a PR into the base branch runs only on `workflow_dispatch` or locally.** Never on a push, never on a draft. The release PR and the nightly run follow "e2e" below.
- **Every job has `timeout-minutes`,** set to what it can really need, not left at GitHub's six-hour default.
- **Every workflow has a cancelling `concurrency` group** (`cancel-in-progress: true`), so a newer run replaces an older one. A release or publish job that would leave things half done uses `false`, and a workflow whose queued runs must all finish (the project sync) has no group; either says why in a comment. **In every repo:** a release or publish job uses `cancel-in-progress: false`, because a cancelled publish leaves some packages released and others not.
- **Local hooks are the gate.** Lint, types and unit tests run in the pre-commit and pre-push hooks first. CI is the backstop on the PR, not the first place a mistake is found.
- **No automatic deploys.** **Group:** `manualDeploys`. **Reason:** cost. A host that builds every branch on every push spends its build minutes on deploys nobody asked for. Nothing deploys on a push or a merge: a hosting build starts only when a person starts a deploy, with the commands the profile names (`hosting.previewCommand`, `hosting.productionCommand`). On Vercel, `vercel.json` keeps `git.deploymentEnabled` false and Vercel's PR comments stay off (setup-guides `vercel.md`). A deploy workflow is `workflow_dispatch` only (`templates/.github/workflows/deploy.yml`). With `manualDeploys` off, the host's own automatic deploys are not raised: the host's Git deployments (`git.deploymentEnabled` set to true or left out), and a deploy job started by a merge into the base branch or by a merge or a push to the staging or production branch. Those are branches no agent writes to. That is all it changes: an agent still deploys only on the owner's permission for that one deploy, and a deploy job that a push to a branch agents push to starts stays raised in every repo ("What no group turns off").
- **Nothing new and automatic without the owner's yes.** A new workflow or schedule belongs to `ciBudget`. A new hosting project, and turning automatic deploys back on, belong to `manualDeploys`. Before proposing one, check what the account already spends (GitHub **Settings** → **Billing and licensing** → **Usage**, and the host's usage page, on Vercel the dashboard's **Usage** page) and say in the issue or PR what the new thing would add. The yes is recorded there. With its group off, the yes is not asked for; the issue still has to ask for the thing, like anything a builder adds.

## The release train

**Belongs to:** the flow, which is `branches.flow` in the profile and no group of `standards.off`. **Reason:** cost. Work is batched, so the heavy checks and the deploys run a few times per release, not on every merge.

The flow is the repo's choice, and the profile is the one place that records it. With `release-train` this section applies, and with `main-only` its last rule does. With no flow recorded (no `branches.flow`, or no profile) neither is assumed: keep `branches.base` as it is, raise nothing from this section, and leave the question to setup, which recommends the release train and gives this reason. The branch names below are the train's defaults; the repo's own are `branches.base`, `branches.staging`, `branches.production` and `branches.releasePrefix`.

- **Branches:** feature branches start from `dev` and are squash-merged into `dev`. When it's time to ship, a release branch `release/<version>` is cut from `dev` and opened as a PR into `staging`. Then `staging` is merged into `main`. `main` is production and only takes releases (and a hotfix cut from it).
- **What runs where:**
  - PRs into `dev`: the local hooks are the gate. CI is optional and runs only on affected packages, on PRs that aren't drafts. e2e runs locally or by hand (`workflow_dispatch`), and only for affected apps.
  - The release PR into `staging`: the full e2e suite, once per release head ("e2e" below).
  - `staging` into `main`: the QA agent, when it's on (`/bht-team:qa-release`). Then the owner merges.
  - `dev`, nightly (optional): only what changed since its last passing run.
- **Versions** are bumped on the release branch, by changesets in a version workflow. Packages publish only when the release reaches `main`, at most 9 packages per batch with 10 minutes 20 seconds between batches, a safe pace learned from experience, not a limit npm documents: npm locked an account that published many packages fast, and the pace is kept because it costs minutes where a lock costs days (the npm-publishing skill, and the extras plugin's `npm-publish-batches.sh`).
- **Deploys:** nothing deploys on a merge. `dev` deploys only when someone asks, through a dispatch-only workflow. `staging` and production deploy from the release workflows, after that environment's migrations. Every `vercel.json` keeps Git deployments off. **Group:** `manualDeploys`: with it off, a deploy on a merge into the base branch and the host's own Git deployments are not raised.
- **Concurrency:** every release workflow (version, staging deploy, production deploy, publish) shares one concurrency group with `cancel-in-progress: false`, so a release step is never cut off halfway. Every job has `timeout-minutes`.
- **Main only** (`branches.flow` is `main-only`; a small repo, chosen at setup): feature branches start from `main` and PRs go into `main`. There is no `staging` and no release PR, so no full e2e suite and no QA agent. Production deploys only when the owner runs a deploy (`hosting.productionCommand` in the profile, or the Deploy workflow), and packages publish from a dispatch-only workflow with the same batch limits. Everything else in this skill still holds, with `main` as the base branch.

## Each check runs once, at one point in the flow

**Group:** `ciBudget`. **Reason:** cost. A check that runs twice on the same commit spends its minutes twice and tells nothing new. The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").

- Lint, unit tests, type checks and builds run on PRs into the base branch (`branches.base`), and in the pre-push and pre-commit hooks. Nowhere else.
- A release PR (into `staging`, or `staging` into `main`) carries code that already passed on its own PR. It does not re-run them, unless it holds commits that are not on the base branch: a hotfix cut from production, or a cherry-pick. Those combinations were never tested together, so CI runs, scoped with `--affected` against the base branch. Merge commits and the release bot's version commit do not count. `staging` into `main` carries what `staging` already had, so it never runs CI. **In every repo:** a release PR that carries commits not on the base branch runs CI, because that combination of commits was never tested together.
- A push to production runs no checks: only migrate, deploy and publish.
- A required check the flow does not need on that PR is skipped with a job-level `if`, never deleted. A skipped required check passes. **In every repo:** a required check is never deleted, because a missing one blocks the merge forever.
- Publishing needs built packages, so the release build stays. It should hit the shared cache, not rebuild.
- No two workflows, and no workflow and a hook, do the same job on the same commit. When you add a check, name the one place it runs and remove it from anywhere else.
- A scanner the profile names (`scanners`) is a check like any other: one tool for each kind of check, run once, on a pull request it concerns (a workflow scanner only when a workflow changes), never on a draft. A scanner with a free limit runs on each release by hand, not on each pull request. Two tools on one kind of check are kept only where the setup guide `scanners` gives the reason (workflow files: zizmor and CodeQL). The reviewers read the scanner's result and do not repeat its check (security-standards, "Scanners: who does each check"); that is a saving in review, and it changes nothing about what runs here.

## Labels never start work they are not for

**Group:** `ciBudget`. **Reason:** cost. Labels change many times on one pull request in this workflow, so a label that starts CI re-runs it each time.

- A label never starts lint, tests or builds. The CI workflow has no `labeled`/`unlabeled` trigger.
- A workflow that does listen to labels acts only on its own label, through a job-level `if` on `github.event.label.name` (the QA labels for a QA status). GitHub cannot filter by label name in `on:`, so any other label leaves a skipped run and starts no runner. That is the floor; nothing more is acceptable.
- A label that marks a state and is removed by the run that read it must be removed with the workflow's own token, so the removal starts nothing.
- Issue labels trigger nothing: no workflow listens to `issues` events unless that is its whole job.
- A PR under the changeset paths that releases nothing commits an empty changeset (`changeset --empty`, run through the repo's package manager). It does not carry a skip label: a label the CI must read is a label that re-runs the CI.

## Scope every check to what changed (Turborepo)

**Group:** `ciBudget`. **Reason:** cost, and the wait. A check on a package nothing touched spends minutes and tells nothing. With the group off, a repo may run every check on every change. Where a repo does scope its checks, the rules below are how to scope them correctly. The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").

These rules are for a repo that uses Turborepo; the turborepo skill, loaded there, says how turbo itself works. A repo with another task runner, or none, scopes its checks with its own tools to the same end: a check runs only on what changed.

- Run `turbo run <tasks> --affected` with `TURBO_SCM_BASE` set to the base branch in hooks (`origin/<base>`) and to the PR's base sha in CI.
  - turbo's local default base is `main`, which is wrong in a repo whose base is `dev`.
  - turbo diffs from the merge-base, so hooks and CI select the same tasks for the same commits, and commits merged into the base after the branch was cut do not count.
  - Uncommitted (staged and unstaged) edits count locally.
- A base ref that does not exist makes turbo exit with an SCM error, not select everything. Hooks check it first (`git rev-parse -q --verify "$BASE^{commit}"`) and print the fix (`git fetch origin <base>`). A stale base only selects more.
- CI checkouts need history for `--affected`: `fetch-depth: 0` (a too-shallow checkout marks everything changed).
- A task that reads a file outside its package lists that file in its `inputs`, root-relative as `$TURBO_ROOT$/path`. Otherwise a change there never selects the task and a cached result can hide a regression. Typical cases: a root `vitest.config.*` or `vitest.setup.*`, a generated file another app owns, shared fixtures. **In every repo:** a task lists every file it reads, because a cached result otherwise hides a regression.
- With `futureFlags.affectedUsingTaskInputs` (select tasks by their `inputs`, not by package), a task reaches dependents only through `dependsOn`. A task with no `dependsOn` of its own (usually `lint`) gets `"dependsOn": ["^transit"]` plus `"transit": { "dependsOn": ["^transit"] }`. No package defines `transit`, so nothing runs and the task stays parallel. Without it, a shared ESLint config change lints only the config package. **In every repo:** where a repo scopes its checks, selection reaches every dependent, because a change that selects no check on the packages that use it ships untested.
- Root config changes (`turbo.json`, the root `package.json`, the lockfile in ways turbo cannot map, `globalDependencies`) select everything. Expect a full run on a PR that touches them, and do not count it as a regression.
- `.prettierignore` lists every format prettier has no parser for (shell scripts, SQL, Dockerfiles, extensionless git hooks, TOML, Prisma, ignore files) and generator templates (`*.hbs`, whose text is the generated code). A hook or a `prettier --check $(git diff --name-only)` then skips them instead of failing.
- Prove every change to selection with dry runs, never by reading docs alone. Commit first, because uncommitted `turbo.json` edits select everything. Then `TURBO_SCM_BASE=HEAD turbo run <tasks> --affected --dry=json`, probing:
  - one app file (that app only);
  - one shared package file (that package plus every dependent);
  - the shared lint and TypeScript configs (every dependent's lint and check-types);
  - each out-of-package input you added.
- Parse `--dry=json` from the turbo binary itself (`node_modules/.bin/turbo`). Started through the package manager, its output can have the manager's warnings ahead of the JSON.
- Never run two turbo builds that write the same `dist/` at once: a `verify` and a pre-push hook, or two worktrees sharing a cache dir. Wait for one to finish. **In every repo:** two builds never write the same output folder at once, because each overwrites the other's files and the result is a mix that neither build made.
- Where the hooks run tests on push, run one builder at a time per repo, not several throttled ones: they share the machine, and every push waits on all of them. Parallel builders only when they touch disjoint packages and no shared file (the lockfile, app demos, guides, catalogs); a shared file is where they collide.

## Gate expensive setup on the same selection

**Group:** `ciBudget`. **Reason:** cost. A browser install or a database started for a job that then runs nothing is minutes spent on nothing. The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").

- A slow setup step (a browser install, a service container, a database) runs only when a task that needs it is selected.
- Decide it from the same `turbo run ... --affected --dry=json` the task step uses, so the two cannot disagree. A path filter written by hand drifts.
- The gate fails closed: an unreadable plan, or a renamed or moved package it names, fails the step. It never skips the setup and leaves the test green while guarding nothing. **In every repo:** a gate fails closed, because a gate that skips its setup and stays green guards nothing.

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

## Pushes

**Group:** `ciBudget`. **Reason:** cost. Each push to an open PR starts its CI again, so three pushes for one round of fixes pay for three runs and read one. The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").

- Every push to an open PR restarts its CI and makes its e2e result stale.
- Write all the fixes for a round, verify them locally once (the hooks run the affected checks), then push once.
- Do not push while CI or e2e is running on the head unless the push fixes that run.
- Run e2e after the last push of the round, never before.
- Prefer one PR per piece of work. A change that must land in another repo first (a vendored plugin, a shared package) is the only reason to split. Vendor it from that repo's default branch after it merges, never from a branch. **In every repo:** vendored code comes from the default branch after it merges, never from a branch, because a branch can still change or be thrown away, so the copy would be of code nobody reviewed.

## One pin for the toolchain

**Group:** `toolchainPins`. **Reason:** cost. With one pin a CI run fails for the code and not for a version that differs between machines, so no run is spent finding that out. With the group off, the pins are not asked for and a hardcoded version is not raised. Pinning the actions a workflow uses is a security check and stays.

- Node is pinned once, in `package.json#devEngines.runtime`. **The team's Node is 26, the current LTS**: this is the one place that names the version, and setup, the tools guide and the installer's advice follow it.
  - Workflows read it with `actions/setup-node` (v6.3.0 or later) and `node-version-file: package.json`. A hardcoded `node-version` is a must-fix while the group is on.
  - Vercel takes only a major: each deployed app's `engines.node` names it (for example `26.x`), and it overrides the dashboard setting.
  - There is no `.nvmrc`. `check:versions` (or the repo's equivalent) compares the pin with the `engines.node` of every deployed app. A published package's `engines.node` minimum (such as `>=18`) is left alone. Setup tells them apart this way: `private: true`, or a host config such as `vercel.json`, means a deployed app; a package with a `publishConfig`, or without `private`, is published.
- The package manager is pinned once too, in `packageManager` in `package.json`: the one the profile's `packageManager` names.
  - What a package manager does with these pins, and where it trips turbo, is in the turborepo skill ("Toolchain"), for the manager that skill is written with.
- Upgrade the toolchain in an order where nothing breaks, one moving part per step. Test each against the others (turbo with the package manager, the lockfile format with `turbo prune`) before the next.

**Holds in every repo, whatever `toolchainPins` says:** a pin that lowers Node can lose the hybrid post-quantum key exchange on outbound TLS (Neon names Node 24.5 and newer as able to offer it); the security-standards skill, "Post-quantum", says how that is raised.

## Reviewing a CI/CD change

Read the profile's `standards.off` and `branches.flow` first (the reviewer: from the base branch), then read the change against this skill as well as the reviewer's workflow checklist. Ask a question only when its group is on, and say the group and the reason in the finding:

- `ciBudget`: does any check now run in two places, or in a place the flow does not need? Does a workflow run on every push, on drafts, without a time limit or without giving way to a newer run? Does the e2e trigger match the rules above?
- `manualDeploys`: does anything now deploy on a push or a merge? Off, only the host's own Git deployments and a deploy job on the base, staging or production branch are let through.
- `toolchainPins`: is a version hardcoded?
- Scanners: does a new scanner step run on a push or a draft, run a second tool on a check another tool already owns, or have a pull request switch its own scanner off (the profile's `scanners` is read from the base branch)? A scanner action is pinned to a commit like any other.
- In every repo: walk "What no group turns off", above, item by item: the workflow security checks, a deploy job that an agent's push would start, and each of the ten rules that are not about cost. For selection, ask for, or run, the dry runs above.
