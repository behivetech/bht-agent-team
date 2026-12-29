# A long-lived branch for a Feature or Epic

Read this when you plan or review a Feature or an Epic that has, or may need, its own branch for its Stories, when a body holds a `Feature branch:` or `Merge Story PRs into it:` line, when the owner asks to switch a Feature into or out of a branch, and before you write or change either line.

## Feature branches

The default is that each Story branch starts from the base branch and its PR merges straight into it. A feature branch is the exception, chosen per Feature or Epic.

A Feature (or an Epic) can build on its own long-lived branch. Each Story branch starts from it, and each Story's PR merges into it. The branch's one PR into the base branch lands everything at once. `/work-issue` already handles this (work-issue, `child-prs.md`, "Child pull requests into a feature branch"): a Story PR gets one reviewer pass, while CI, e2e, the security reviewer and the second opinion run only on the final PR into the base.

Use one for either of two reasons:

- **Isolation.** The change is wide enough that landing it on the base Story by Story would disturb the rest of the repo before it is whole: a rewrite of shared packages, a new build pipeline, a cross-cutting refactor. Isolation is decided on the size of the change, not on the number of Stories, and is usually an Epic-level branch.
- **CI cost.** A Feature with three or more Stories runs the full checks once instead of once per Story.

Skip it when neither applies: for one or two contained Stories, an extra branch only adds merging.

- The owner decides at planning time. Record it under Decisions already made on the Feature or Epic that owns the branch, as two lines: `Feature branch: feat/<key>-<slug>` (the key made from the issue's reference: seams, rule 12) and `Merge Story PRs into it: yes` or `no` (whether `/work-issue` may merge a clean Story PR into the branch or must stop for the owner). Stories under it inherit the branch; do not repeat it on each one. Write each line plain, at the start of its own list item: only that spelling is read, and the second line lets an agent merge. Both lines are the owner's: they are written, changed or dropped only when the owner asked for exactly that in the conversation, and every tracker operation refuses any other attempt (seams, rule 5).
- The choice can change as the work goes, for example when CI starts costing too much or a change turns out wider than planned, or the reverse. To switch, on the owner's request, update the two Decision lines and say so in a comment on the Feature or Epic.
  - **Into a branch:** Stories not yet started use it, and open Story PRs are retargeted to it.
  - **Out of a branch:** the owner merges the branch into the base once it is green (no agent merges or pushes into the base: seams, Branches no agent writes to), and the remaining Stories go straight to the base.
  - A single Story can also go straight to the base while its siblings use the branch, when it stands alone (a fix the base needs now). Note it in that Story's Decisions.
- Cut the branch from the base when the first Story starts. Keep it current by merging the base into it, not by rebasing, since open Story branches start from it.
- A long-lived branch drifts. When it is more than a couple of weeks behind the base, or the base has touched the same packages, merge the base in before the next Story starts.
- The final PR into the base closes the owning Feature or Epic. The Story PRs closed their own Stories and Tasks as they merged.
