---
name: ci-cd-standards
description: The CI, release and cost rules, as defaults a repo can change - a usage budget (nothing on every push, drafts skip CI, e2e on dispatch or locally, timeouts and cancelling concurrency), deploys started by hand and one pin for Node and the package manager, each a rule group the profile can turn off in standards.off, and the release flow it names in branches.flow (the release train or main only; what runs and deploys where). Each rule names its group and gives its reason, which is cost. Also run each check once and only on what changed, Turborepo scoping (--affected, task inputs, transit nodes, dry runs), when e2e runs, batching pushes. Reviewer, frontend and backend load it, as anyone should, for any change to workflows, hooks, turbo.json, vercel.json or the toolchain. How turbo itself works is in the turborepo skill.
user-invocable: false
---

# CI/CD standards

Waiting on CI is the team's most expensive habit. Every rule here exists so a check runs once, only on what changed, at the point in the flow where it can catch something. The repo's profile, `.claude/bht-profile.json`, names its own commands, branches and flow, and says which of these rules the repo keeps. A repo's `CLAUDE.md` can add rules of its own on top; it is not where a default is changed.

## Subject files

The defaults, the usage budget and the review checklist are in this file. The rest sit in the files below, with their group marks and reasons. Other files cite a section by its name: find the name here. A rule in a file you did not open is still a rule.

- `release-train.md` holds "The release train". Read it for how a release moves: branches, the release pull request, versions and publishing, what deploys where, or `branches.flow` set to `release-train` or `main-only`.
- `run-once.md` holds "Each check runs once, at one point in the flow", "Labels never start work they are not for" and "Pushes". Read it when you add, move or remove a workflow, a hook, a scanner step or a label trigger, and before you push to an open pull request.
- `turbo-scoping.md` holds "Scope every check to what changed (Turborepo)" and "Gate expensive setup on the same selection". Read it when a hook or a CI step selects what to check, when `turbo.json` or a task's `inputs` change, and when a slow setup step is added.
- `e2e.md` holds "e2e". Read it for an end-to-end trigger, workflow or suite selection, whether e2e runs on a pull request, a release pull request or a schedule, and the e2e harness.
- `toolchain-pins.md` holds "One pin for the toolchain". Read it when Node or the package manager is pinned or upgraded, or a version is hardcoded.

Reviewing a change to workflows, hooks, `turbo.json`, `vercel.json` or the toolchain: read every file whose subject the diff touches, then walk "Reviewing a CI/CD change" below.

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
- **e2e on a PR into the base branch runs only on `workflow_dispatch` or locally.** Never on a push, never on a draft. The release PR and the nightly run follow "e2e" in `e2e.md`.
- **Every job has `timeout-minutes`,** set to what it can really need, not left at GitHub's six-hour default.
- **Every workflow has a cancelling `concurrency` group** (`cancel-in-progress: true`), so a newer run replaces an older one. A release or publish job that would leave things half done uses `false`, and a workflow whose queued runs must all finish (the project sync) has no group; either says why in a comment. **In every repo:** a release or publish job uses `cancel-in-progress: false`, because a cancelled publish leaves some packages released and others not.
- **Local hooks are the gate.** Lint, types and unit tests run in the pre-commit and pre-push hooks first. CI is the backstop on the PR, not the first place a mistake is found.
- **No automatic deploys.** **Group:** `manualDeploys`. **Reason:** cost. A host that builds every branch on every push spends its build minutes on deploys nobody asked for. Nothing deploys on a push or a merge: a hosting build starts only when a person starts a deploy, with the commands the profile names (`hosting.previewCommand`, `hosting.productionCommand`). On Vercel, `vercel.json` keeps `git.deploymentEnabled` false and Vercel's PR comments stay off (setup-guides `vercel.md`). A deploy workflow is `workflow_dispatch` only (`templates/.github/workflows/deploy.yml`). With `manualDeploys` off, the host's own automatic deploys are not raised: the host's Git deployments (`git.deploymentEnabled` set to true or left out), and a deploy job started by a merge into the base branch or by a merge or a push to the staging or production branch. Those are branches no agent writes to. That is all it changes: an agent still deploys only on the owner's permission for that one deploy, and a deploy job that a push to a branch agents push to starts stays raised in every repo ("What no group turns off").
- **Nothing new and automatic without the owner's yes.** A new workflow or schedule belongs to `ciBudget`. A new hosting project, and turning automatic deploys back on, belong to `manualDeploys`. Before proposing one, check what the account already spends (GitHub **Settings** → **Billing and licensing** → **Usage**, and the host's usage page, on Vercel the dashboard's **Usage** page) and say in the issue or PR what the new thing would add. The yes is recorded there. With its group off, the yes is not asked for; the issue still has to ask for the thing, like anything a builder adds.

## Reviewing a CI/CD change

Read the profile's `standards.off` and `branches.flow` first (the reviewer: from the base branch), then read the change against this skill as well as the reviewer's workflow checklist. Ask a question only when its group is on, and say the group and the reason in the finding:

- `ciBudget`: does any check now run in two places, or in a place the flow does not need? Does a workflow run on every push, on drafts, without a time limit or without giving way to a newer run? Does the e2e trigger match the rules in `e2e.md`?
- `manualDeploys`: does anything now deploy on a push or a merge? Off, only the host's own Git deployments and a deploy job on the base, staging or production branch are let through.
- `toolchainPins`: is a version hardcoded?
- Scanners: does a new scanner step run on a push or a draft, run a second tool on a check another tool already owns, or have a pull request switch its own scanner off (the profile's `scanners` is read from the base branch)? A scanner action is pinned to a commit like any other.
- In every repo: walk "What no group turns off", above, item by item: the workflow security checks, a deploy job that an agent's push would start, and each of the ten rules that are not about cost. For selection, ask for, or run, the dry runs in `turbo-scoping.md`.
