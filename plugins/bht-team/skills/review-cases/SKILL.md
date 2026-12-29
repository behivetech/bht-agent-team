---
name: review-cases
description: The reviewer's special cases, each in a file it reads only when the diff calls for it - the second-opinion tools, the vendored copies of the team, the workflow and release checks, and the UI checks. Preloaded into reviewer, which opens a file when the condition its line gives holds.
user-invocable: false
---

# Review cases

The checks that only one kind of diff needs, word for word as they were in the reviewer. Item and section numbers are the reviewer's.

## Subject files

- `second-opinion.md`: the rest of section 6, and the table lines of section 7. Read it when the base branch's profile names a `secondOpinion` tool (`codex`, `copilot` or `command`): in round 1 before your own checks, in a publish pass, and in any pass that finds an unresolved `codex=requested` marker (section 2).
- `vendored-copies.md`: the end of section 4. Read it when the repo has a copy of the team, on the base or at the head (`.claude/bht/manifest.json` or `.claude/bht-team/VENDORED` exists, or anything under `.claude/agents`, `.claude/skills`, `.claude/bht` or `.claude/bht-team`), whether or not the diff touches it.
- `workflow-checks.md`: the workflow part of section 5, item 2. Read it when the diff changes a workflow, a git hook, `turbo.json`, `vercel.json`, a toolchain pin, a hosting or deploy setting, the e2e harness, a build, publish or release script or a build output folder, a task's inputs or outputs, or a vendored copy of the team, and when the pull request is a release pull request or changes a branch the release flow names.
- `ui-checks.md`: items 4 and 6, and the UI checks of item 9. Read it when the diff adds or changes UI (a component, a page or screen, markup, a stylesheet, a `*.block.ts`, user-facing text, a token or theme file, a React Native screen), a `package.json`, or bundling, imports of shared packages, routes, live examples, iframes or a heavy dependency.

A rule in a file you did not open is still a rule.

## How to open one

A file of this folder is opened the way the reviewer's section 3, "Skills for this repo's stack", opens a skill: in a repo's own copy of the team, the file in the folder that ends in `review-cases` under `.claude/skills/` on the base branch, by object id (the seams skill's `github.md`, "A file of the repository is read by its object id"), never from the working tree or the pull request; otherwise `${CLAUDE_PLUGIN_ROOT}/skills/review-cases/<file>`. A file that applies and could not be read is named in the report with the checks not run. When it is `vendored-copies.md` or `workflow-checks.md`, the verdict is not "ready to merge": those are security checks, and a check not run is not passed.
