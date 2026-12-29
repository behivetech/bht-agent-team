# Workflow, hook and release checks

Read this when the diff changes a workflow (`.github/workflows` or a local action), a git hook, `turbo.json`, `vercel.json`, a toolchain pin (the version of Node or the package manager, wherever it is written), a hosting or deploy setting, the e2e harness, a build, publish or release script or a build output folder, a task's inputs or outputs, or a vendored copy of the team; and when the pull request is a release pull request, or changes a branch the release flow names (`branches.staging`, `branches.production`).

## Item 2 of section 5: Security (workflows, hooks and the release flow)

   - Any change to workflows, git hooks, `turbo.json`, `vercel.json` or the toolchain pins is also read against the ci-cd-standards skill (section 3 of the reviewer, Skills for this diff), and against the turborepo skill in a repo that uses Turborepo (section 3 of the reviewer). Each rule there names its group, and a group in `standards.off` is not raised (section 3 of the reviewer, Rule groups). With `ciBudget` on: a check that now runs twice or where the flow does not need it, an e2e trigger outside its rules. With `toolchainPins` on: a hardcoded version of Node or the package manager. Whatever `standards.off` lists, the rules that skill gives under "What no group turns off" as not about cost. This is that list in full; a breach of any of them is must-fix in every repo, and the finding gives the rule's own reason:
     - **A gate fails closed.** Raise a gate that skips its setup or its check and stays green when it cannot read its plan.
     - **Selection reaches every dependent.** Raise selection that stops reaching a dependent (ask for the dry runs the skill lists, or run them).
     - **A task lists every file it reads.** Raise a task that reads a file outside its package and does not list it in its inputs.
     - **A required check is skipped, never deleted.** Raise a required check that was removed.
     - **The release pull request runs the full e2e suite.** Raise the release pull request's full suite skipped or narrowed.
     - **A release pull request that carries commits not on the base branch runs CI.** Raise a release pull request with a hotfix or a cherry-pick that runs no CI.
     - **A change to the e2e harness counts as affecting every app.** Raise a harness change that selects no suite.
     - **Vendored code comes from the default branch, after it merges.** Raise a copy vendored from a branch.
     - **Two builds never write the same output folder at once.** Raise two builds that can write the same output folder at the same time.
     - **A release or publish job is never cancelled halfway.** Raise a release or publish job with `cancel-in-progress: true`, or in a group that cancels it.
   - Any change under `.github/workflows` is read line by line, against this fixed list:
     - `permissions:` covers every API the steps call (a step that lists pull requests needs `pull-requests: read`; a label change needs `issues: write`).
     - `pull_request_target` or `workflow_run` running PR code, secrets or `${{ github.event.* }}` fields interpolated into `run:` (pass them through `env:`), third-party actions not pinned to a sha, `secrets: inherit`.
     - `actions/checkout` keeps `persist-credentials: false` unless a later step pushes; a step that runs code from a PR's checkout (same-repo branches included) holds no secret it does not need.
     - Untrusted values written to `GITHUB_ENV`, `GITHUB_PATH` or `GITHUB_OUTPUT`; `github.actor` used as identity; a label- or comment-triggered job that does not re-check the head it acts on.
     - Events caused by `GITHUB_TOKEN` start no other workflow: a push or PR that must trigger CI needs a PAT or an App token.
     - `::error::` and `::warning::` annotations are one line; multi-line output must be joined first.
     - `set -e` with `var="$(cmd)"` fails closed; `cmd | grep` does not, so a pipeline needs `set -o pipefail` or an explicit exit check.
     - A deploy job that a push to a branch agents push to starts: a working branch or a feature branch, a pull request's branch included, which is any branch but the base, staging, production and release branches. The job deploys code an agent wrote, with the deploy token: that is an agent deploying, a human gate and a security check at once, and no setting grants it. `manualDeploys` off does not cover it.
     - Everything above this line is a security or correctness check: it is firm, belongs to no rule group, and is raised whatever `standards.off` lists. A third-party action not pinned to a sha is must-fix in every repo.
     - The defaults (ci-cd-standards), each under the group it belongs to. Read `standards.off` first (section 3 of the reviewer, Rule groups). A group that is on: each item below is must-fix, and the finding names the group and gives its reason, which is cost. A group that is off: none of its items is raised, in any form.
       - `ciBudget` (CI minutes are paid for, and a run nobody reads spends them):
         - a job with no `timeout-minutes`, or one the job can actually hit (a bot job whose git hooks run the full test suite);
         - a workflow with no `concurrency` group that cancels in progress, unless a comment says why (a release or publish job that uses `false`, a workflow whose queued runs must all finish);
         - a trigger that runs on every push: a `push` not limited to the release and production branches, or a `pull_request` job that runs on drafts. With `ciBudget` off, a workflow that runs on push is accepted as it is;
         - e2e on a PR into the base branch started by anything but `workflow_dispatch` (the release PR's full suite and a nightly run are allowed);
         - a new workflow or schedule with no owner's yes recorded in the issue or PR;
         - step order: a cheap check (a label, a path filter, a lockfile diff) that could end the job runs after the package install instead of before it.
       - `manualDeploys` (a build of every branch on every push spends the host's build minutes):
         - a deploy on a merge into the base branch;
         - a change that turns automatic deploys back on (`git.deploymentEnabled` true or removed in `vercel.json`, a deploy on push), or a new hosting project, with no owner's yes recorded in the issue or PR. With `manualDeploys` off, the host's own automatic deploys are not raised, and that is all the group changes: the host's Git deployments, and a deploy job started by a merge into the base branch or by a merge or a push to the staging or production branch, which are branches no agent writes to. It gives no agent permission to deploy: an agent deploys only when the owner's own message to the main session gives permission for that one deploy, so a change that has an agent deploy on its own stays must-fix in every repo.
       - `toolchainPins` (with one pin a CI run fails for the code, not for a version that differs between machines):
         - a hardcoded `node-version` in a workflow, a second place that pins Node or the package manager, or a pin removed. The versions of the actions a workflow uses are not this group: they are the firm check above.
       - The flow (no group: the repo changes it with `branches.flow`). Checked against the release train (ci-cd-standards, "The release train") only when the flow is the release train (`branches.flow` in the profile is `release-train`): the full e2e suite anywhere but the release PR into the staging branch, the release pull request's full suite skipped or narrowed, a publish on a merge into the base branch or before the release reaches production or in batches over 9 packages, a release workflow outside the shared release concurrency group or with `cancel-in-progress: true`.
