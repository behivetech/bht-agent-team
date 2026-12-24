---
name: planning-breakdown
description: How work is broken down and organized in the tracker - the four issue types (Epic, Feature, Story, Task) with SAFe-derived sizing, how a tracker shows them (on GitHub, an org or a personal repo), parent and child links, the board (on GitHub, a Project) the repo's CLAUDE.md `## Projects` section maps work onto when it names one, and phases as milestones. Load when planning, creating, re-parenting or auditing issues.
user-invocable: false
---

# Planning breakdown

The issue-spec skill says what goes inside one issue. This skill says how issues relate: what type each one is, which one is its parent, which project it sits in and which phase it ships in. It is written for a small team working with agents. Take SAFe's sizing and hierarchy, and leave out its ceremony (Agile Release Trains, PI planning events, WSJF scoring, business-case templates). That ceremony exists to keep many teams in step, and would only slow a small one down.

## The four types

The hierarchy comes from sub-issues: a child is a sub-issue of its parent. How an issue shows its type depends on who owns the repo (see Org or personal repo below).

| Type | Size (SAFe rule of thumb) | Parent | Children |
| --- | --- | --- | --- |
| **Epic** | Bigger than one planning window (about 8–12 weeks); spans several | none | Features |
| **Feature** | Fits one planning window; a capability a user can see | an Epic | Stories, or Tasks directly |
| **Story** | Fits 1–2 weeks; one thing a user can do end to end; **one PR** | a Feature | Tasks, or none |
| **Task** | One sitting to a day or two; a step inside its parent's PR | a Story, or a small Feature | none |

Rules:

- **When it becomes an Epic.** Work that holds several Features is an Epic. One Feature does not need an Epic above it unless it belongs to an existing one.
- **Small Feature, big Feature.** A small Feature takes Tasks directly. A Feature too big for that is split into Stories, and each Story gets Tasks if it needs them. Never put both Stories and loose Tasks under one Feature: if some Tasks fit no Story, either make a Story for them or the Feature was small after all.
- **The Story is the PR.** An agent builds one Story as one PR: the Story carries the full issue-spec body and the gate labels (`needs-design`, `needs-contract`, `ready`), and `/work-issue` runs on the Story.
- **A small Feature is the PR.** A Feature with Tasks directly under it and no Stories is built the same way: it is one PR, with the full body and the gate labels.
- **Tasks chunk a large PR.** A normal Story needs no Tasks. When a Story (or small Feature) is large, Tasks break its one PR into smaller chunks: each Task is one commit, or a short run of commits, in that PR, so the work can be built, reviewed and resumed piece by piece. A Task carries no gate labels and is never run on its own. The builder works the Tasks in order, commits each with its number (`feat(<issue>): ...`, such as `feat(#123): ...` on GitHub or `feat(PROJ-123): ...`), and the parent's PR closes them all with one closing line per Task (seams, rule 12). A step too small to track at all is a checklist line in the parent's body instead.
- **Containers.** An Epic, and a Feature with Stories, are never built directly; they are done when their children are closed.
- **The follow-up of a review** (work-issue, `follow-up-issue.md`) is a Story: it is one PR and carries `ready`. It sits under the Feature of the issue it came from, or, when that issue is a Feature or has no parent, under the Epic or under nothing. That is the one Story allowed directly under an Epic or with no parent, because it holds what one review deferred and belongs to no single Feature's plan.
- **Bugs** are their own type. A bug sits under the Feature or Story it breaks when there is one, or stands alone.
- **Slice by what the user gets, not by layer.** No "backend Story" and "frontend Story" for the same capability. A Task may be one layer when it is a genuine step, such as a migration or a shared package.

### Org or personal repo

The four types work in any tracker; only the way an issue carries its type differs, and that is the tracker's business, not the planner's. You always pass the type (`Epic`, `Feature`, `Story`, `Task`, or `Bug`) to `create-issue` or `update-issue`. On GitHub the seams skill reads who owns the repo at the start of each planning run and does the rest:

- **An organization repo** carries the type as a GitHub issue type. Issue types are an organization setting.
- **A personal repo** has no issue types, so the title starts with the type and a colon (`Epic: `, `Feature: `, `Story: `, `Task: ` or `Bug: `), such as `Feature: Scan-to-count sessions` or `Story: A member can start a count session at a place`. Sub-issues work the same, so the tree is the same. A tracker with no types at all does the same.
- Either way, Epics also carry the `epic` label, where the tracker has that name. A tracker without it (`set-status` would fail on an unknown name) is not given one: the type, or the title's prefix, says it is an Epic, and the caller says once that the `epic` label is skipped.

### Wording

- Epic: a body of scope as a noun phrase. "Catalog and selling styles", not "Phase 1" and not "Build the catalog".
- Feature: the capability. "Scan-to-count sessions".
- Story: what a user can do. "A member can start a count session at a place and scan items into it".
- Task: the concrete step. "Add count_session and count_line to the catalog schema".

### Bodies

- **Containers** (an Epic, a Feature with Stories) use the issue-spec epic body: the brief, the users, cross-cutting decisions with reasons, the children in build order, and the definition of done. They carry no gate labels.
- **PR units** (a Story, a small Feature) use the full issue-spec body, with the Tasks in build order under What. Its Part of line names the direct parent, not the Epic.
- **Tasks** use a short body: Part of, What, Context and files, and the acceptance criteria this step must meet. The parent holds everything else.
- Keep the `epic` label on Epics as well as the type or title prefix, so `/status` still counts their progress; where the tracker has no such name, `/status` counts by the type or the prefix.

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

## Projects

A board is a view over issues, for people. On GitHub it is a Project, which can draw on any repo, so a monorepo's issues can be spread across several. A board is optional: no agent reads one, so planning never waits on one.

The repo's CLAUDE.md holds the map under `## Projects`: each project's name, its `owner/number` (from its address), which modules or paths it covers, and the milestone names in use. Read it first and place work only where it says.

- **`Projects: none` is a choice.** This is the one definition of the marker: a line under `## Projects` that is exactly `- Projects: none`, with nothing before or after it on the line; any other text (`- Projects: none-yet`) is not the choice. The repo then plans without a board: place nothing, say nothing about it, and never point to a guide as if something were missing. It is read like `Component registry: off`, as an answer.
- **No board named, plan anyway.** When the section is missing, or still holds the template's placeholder, the repo names no board. Say so once, in one line ("This repo names no board, so nothing is placed on one"), and go on: do not stop and do not ask. Never guess a board from the owner's list of Projects. The owner names one in `## Projects` whenever they want one (setup-project writes it), and planning places new issues from then on.
- **Placement is `place-on-board`**, an optional operation of the seams skill: one call per board per batch, at most 100 issues, with the board fields to set on every issue (such as `Status: Todo`). With the extras server it works in every session; without it, it runs through `gh` on a computer. Anywhere else it cannot be done, so it is skipped, and your report lists the issues, the board they belong on and how to place them later: from a session on a computer where `gh` is signed in with the `project` scope, with the extras plugin, or by hand on the board. It is never skipped silently, and a skipped placement never stops planning.

- A common shape is one project per module, a shared project for the platform work no single module owns (auth, roles and permissions, the app shell, shared data several modules use), and a repo project for the rest (tooling, docs, CI). If two modules need something, it is shared work and the modules depend on it. Follow the shape the section describes, not this one.
- Every issue in the tree goes in the same project as its Epic. A shared issue that a module waits on is linked from the module's issue with a `Blocked by` line; it is not moved.
- When the repo names boards and the work fits none of them (a new module, for instance), say so and ask the owner; a new project is created by the owner.

## Phases

A phase is a block of time ("what ships in the pilot"); an Epic is a body of scope. Never make a phase an Epic. If you do, every reschedule regroups the tree, and one Epic's work ends up split across two phase Epics.

- A phase is a **milestone** named `<Module>: <Phase>`, such as `Orders: Pilot` or `Orders: Post-pilot`. On GitHub a phase is a milestone and not a field of a board, because every kind of access can set a milestone. It is set with `set-phase`. A tracker with no phases (`list-phases` and `set-phase` not supported) is not a reason to stop: planning goes on, keeps the phase names in the outline and the bodies, and the report lists which issues belong in which phase (tracker.md).
- Put the milestone on PR units (Stories and small Features). A container's phase is the latest phase among its children; do not set it by hand.
- Moving work between phases changes the milestone and nothing else. The Epic and parent links stay put.
- A first phase should stay small: the fewest Features that prove the idea to the person it is for. When a Feature's children are split across phases, the ones in the first phase should still leave something a user can use.

## Mechanics

Every step below is a tracker operation of the `bht-team:seams` skill, named and never spelled out as a command: that skill says how each one is done on GitHub, through whichever access the session has, or through the team's own adapter.

| Need | Operation |
| --- | --- |
| What exists already | `list-issues` (by words, type, phase or status) and `list-phases` |
| Create with a type, a parent, statuses and a phase | `create-issue`. Tasks get no statuses and no phase |
| Set or change a type, a title or a body | `update-issue` |
| Make N a child of P | `link-child` |
| List children, find the parent | `read-issue`: its `children` and its `parent` |
| Phases | `list-phases`; `set-phase` puts an issue in a phase and creates the phase when it is new |
| Put issues on a board and set its fields | `place-on-board` (optional; only when `## Projects` names a board) |

- Link children one at a time. When a link is refused for rate, wait, read the child's parent back, and retry once only if the link is not there (seams, rule 3). A parent with dozens of children is too big anyway: split it.
- `link-child` with `move` moves an issue that already has a parent. Use it only when re-parenting an issue the owner named.
- A body that holds a `Feature branch:` or `Merge Story PRs into it:` line is written only with the owner's own yes (Feature branches, above, and seams, rule 5). Every other rewrite of a body keeps those lines exactly as they were.
- `place-on-board` reports, for each issue, whether it is on the board. A failure, or a placement that runs elsewhere and is not yet confirmed, goes in your report with the run link and the issues it covered. A board's own auto-add workflow (on GitHub, `is:issue label:epic`) is a free extra, not a replacement.
- When `create-issue` fails with "unknown type", the tracker has no Epic, Feature or Story type yet: stop and tell the owner. On GitHub, creating issue types is an organization setting; do not fall back to labels or title prefixes without asking. Prefixes are for personal repos, and for a tracker that has no type field at all, which carries the type as a prefix without asking (`tracker.md`, What the tracker stores).
