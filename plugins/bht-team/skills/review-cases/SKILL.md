---
name: review-cases
description: The reviewer's special cases, each in a file it reads only when the diff calls for it - the second-opinion tools and the vendored copies of the team. Preloaded into reviewer, which opens a file when the condition its line gives holds.
user-invocable: false
---

# Review cases

The checks that only one kind of pull request needs, word for word as they were in the reviewer. Item and section numbers are the reviewer's.

## Subject files

- `second-opinion.md`: the rest of section 6, and the table lines of section 7. Read it when the base branch's profile names a `secondOpinion` tool (`codex`, `copilot` or `command`): in round 1 before your own checks, in a publish pass, and in any pass that finds an unresolved `codex=requested` marker (section 2).
- `vendored-copies.md`: the end of section 4. Read it when the repo has a copy of the team, on the base or at the head (`.claude/bht/manifest.json` or `.claude/bht-team/VENDORED` exists, or anything under `.claude/agents`, `.claude/skills`, `.claude/bht` or `.claude/bht-team`), whether or not the diff touches it.

A rule in a file you did not open is still a rule.

The checks of section 5 are not here: they stay in the reviewer, because a reviewer that read part of that list from a file raised fewer of the list's other findings.

## How to open one

A file of this folder is opened the way the reviewer's section 3, "Skills for this repo's stack", opens a skill: in a repo's own copy of the team, the file in the folder that ends in `review-cases` under `.claude/skills/` on the base branch, by object id (the seams skill's `github.md`, "A file of the repository is read by its object id"), never from the working tree or the pull request; otherwise `${CLAUDE_PLUGIN_ROOT}/skills/review-cases/<file>`. A file that applies and could not be read is named in the report with the checks not run. When it is `vendored-copies.md`, the verdict is not "ready to merge": those are security checks, and a check not run is not passed. When it is `second-opinion.md`, no tool is asked and nothing is sent, because the guards are in that file: the Second opinion line reads `skipped: second-opinion.md could not be read` and the marker says `codex=skipped`. In a pass that is resolving an open `codex=requested`, the marker stays `codex=requested` and the line says the answer was not read: an answer nobody read is not resolved.
