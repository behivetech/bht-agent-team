# Running checks on what changed

Read this when you add or change a hook or a CI step that selects what to check, change `turbo.json` inputs or tasks, or review a change that scopes checks (`--affected`, task `inputs`, transit nodes, dry runs, a gate on slow setup such as a browser install).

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
