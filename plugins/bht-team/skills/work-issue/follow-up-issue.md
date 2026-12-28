# The follow-up issue

Read this when a review defers anything (a should-fix, a nit, a theoretical finding, a turned-away design suggestion), when a report carries Lessons lines, and when a follow-up issue already exists for the issue.

Read from `skills/work-issue/SKILL.md` (section 2) when a review defers anything or a report carries Lessons lines.

**The follow-up issue** holds everything deferred: should-fix items and nits left at a clean verdict or after round 2, the theoretical findings the security-reviewer marked as such, and the design suggestions "No new scope" turned away. One per issue (per epic where it has one), created the first time there is something to put in it (`create-issue`) and appended to after that (`update-issue`), never a second one; a later issue under another Feature of the same epic appends to that same Story:

- Title `chore: deferred review items from <issue>`, the type `Story`, label `ready` (in a personal repo, which has no issue types, the type replaces the conventional prefix as for every other title: `Story: deferred review items from <issue>`; planning-breakdown, "Org or personal repo"): it is built as one PR, like any Story (planning-breakdown, "The follow-up of a review"). Its parent is the parent of the issue whose review first filled it: that issue's Feature when it is a Story under one; when that issue is itself a Feature, or has no parent, its Epic when it has one, else no parent. `Part of` names that parent.
- Acceptance criteria: one `- [ ]` per deferred item, each naming the issue it came from, the file:line and the fix, so the issue is workable as it stands.
- Link it from the handoff comment, and fix the whole list in one run later.

Keep the Lessons lines of every report; they go into the one handoff and your final report. In the plugin's own repository they are then added to its `review-lessons` skill in its next PR; in any other repo they stay in the handoff, for the owner to pass on to the plugin's maintainers if they choose.
