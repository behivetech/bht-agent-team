---
name: planning-breakdown
description: How work is broken down and organised on GitHub - the four issue types (Epic, Feature, Story, Task) with SAFe-derived sizing, how an org or a personal repo shows them, parent and sub-issue links, the GitHub Projects the repo's CLAUDE.md `## Projects` section maps work into (required), and phases as milestones. Load when planning, creating, re-parenting or auditing issues.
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
- **Tasks chunk a large PR.** A normal Story needs no Tasks. When a Story (or small Feature) is large, Tasks break its one PR into smaller chunks: each Task is one commit, or a short run of commits, in that PR, so the work can be built, reviewed and resumed piece by piece. A Task carries no gate labels and is never run on its own. The builder works the Tasks in order, commits each with its number (`feat(#123): ...`), and the parent's PR closes them all with one `Closes #n` line per Task. A step too small to track at all is a checklist line in the parent's body instead.
- **Containers.** An Epic, and a Feature with Stories, are never built directly; they are done when their children are closed.
- **Bugs** are their own type. A bug sits under the Feature or Story it breaks when there is one, or stands alone.
- **Slice by what the user gets, not by layer.** No "backend Story" and "frontend Story" for the same capability. A Task may be one layer when it is a genuine step, such as a migration or a shared package.

### Org or personal repo

The four types work on either kind of repo; only the way an issue carries its type differs. Read the owner type once per planning run: `gh api repos/{owner}/{repo} --jq .owner.type`.

- **`Organization`:** set the GitHub issue type (`type=Epic`, `Feature`, `Story`, `Task`, plus `Bug`). Issue types are an organization setting.
- **`User`** (a personal account): personal repos have no issue types. Start the title with the type and a colon, such as `Feature: Scan-to-count sessions` or `Story: A member can start a count session at a place`, and send no `type`. Sub-issues work the same, so the tree is the same.
- Either way, Epics also carry the `epic` label.

### Wording

- Epic: a body of scope as a noun phrase. "Catalog and selling styles", not "Phase 1" and not "Build the catalog".
- Feature: the capability. "Scan-to-count sessions".
- Story: what a user can do. "A member can start a count session at a place and scan items into it".
- Task: the concrete step. "Add count_session and count_line to the catalog schema".

### Bodies

- **Containers** (an Epic, a Feature with Stories) use the issue-spec epic body: the brief, the users, cross-cutting decisions with reasons, the children in build order, and the definition of done. They carry no gate labels.
- **PR units** (a Story, a small Feature) use the full issue-spec body, with the Tasks in build order under What. Its Part of line names the direct parent, not the Epic.
- **Tasks** use a short body: Part of, What, Context and files, and the acceptance criteria this step must meet. The parent holds everything else.
- Keep the `epic` label on Epics as well as the type or title prefix, so `/status` still counts their progress.

## Feature branches

The default is that each Story branch starts from the base branch and its PR merges straight into it. A feature branch is the exception, chosen per Feature or Epic.

A Feature (or an Epic) can build on its own long-lived branch. Each Story branch starts from it, and each Story's PR merges into it. The branch's one PR into the base branch lands everything at once. `/work-issue` already handles this as "child pull requests into a feature branch": a Story PR gets one reviewer pass, while CI, e2e, the security reviewer and the second opinion run once, on the final PR into the base.

Use one for either of two reasons:

- **Isolation.** The change is wide enough that landing it on the base Story by Story would disturb the rest of the repo before it is whole: a rewrite of shared packages, a new build pipeline, a cross-cutting refactor. Isolation is decided on the size of the change, not on the number of Stories, and is usually an Epic-level branch.
- **CI cost.** A Feature with three or more Stories runs the full checks once instead of once per Story.

Skip it when neither applies: for one or two contained Stories, an extra branch only adds merging.

- The owner decides at planning time. Record it under Decisions already made on the Feature or Epic that owns the branch, as two lines: `Feature branch: feat/<issue number>-<slug>` and `Merge Story PRs into it: yes` or `no` (whether `/work-issue` may merge a clean Story PR into the branch or must stop for the owner). Stories under it inherit the branch; do not repeat it on each one.
- The choice can change as the work goes, for example when CI starts costing too much or a change turns out wider than planned, or the reverse. To switch, update the two Decision lines and say so in a comment on the Feature or Epic.
  - **Into a branch:** Stories not yet started use it, and open Story PRs are retargeted to it.
  - **Out of a branch:** merge the branch into the base once it is green, and the remaining Stories go straight to the base.
  - A single Story can also go straight to the base while its siblings use the branch, when it stands alone (a fix the base needs now). Note it in that Story's Decisions.
- Cut the branch from the base when the first Story starts. Keep it current by merging the base into it, not by rebasing, since open Story branches start from it.
- A long-lived branch drifts. When it is more than a couple of weeks behind the base, or the base has touched the same packages, merge the base in before the next Story starts.
- The final PR into the base closes the owning Feature or Epic. The Story PRs closed their own Stories and Tasks as they merged.

## Projects

A GitHub Project is a board over issues and can draw on any repo, so a monorepo's issues can be spread across several projects.

Every issue planning creates goes in a GitHub Project, whether the repo belongs to an organization or a person.

The repo's CLAUDE.md holds the map under `## Projects`: each project's name, its `owner/number` (from its address), which modules or paths it covers, and the milestone names in use. Read it first and place work only where it says.

- **No Project listed, no planning.** If the section is missing, or still holds the template's placeholder, stop before creating anything and ask the owner which Project to use. Never guess one from the owner's list of Projects. You may offer to draft the section (setup-project writes it).
- **Placement goes only through the bht-cli tools** `project_add_item` (add issues, optionally setting fields) and `project_set_field`, never `gh project`, so the same step works locally and in cloud sessions. One call per Project per batch.

- A common shape is one project per module, a shared project for the platform work no single module owns (auth, roles and permissions, the app shell, shared data several modules use), and a repo project for the rest (tooling, docs, CI). If two modules need something, it is shared work and the modules depend on it. Follow the shape the section describes, not this one.
- Every issue in the tree goes in the same project as its Epic. A shared issue that a module waits on is linked from the module's issue with a `Blocked by` line; it is not moved.
- When work fits no listed project (a new module, for instance), say so and ask the owner; a new project is created by the owner.

## Phases

A phase is a block of time ("what ships in the pilot"); an Epic is a body of scope. Never make a phase an Epic. If you do, every reschedule regroups the tree, and one Epic's work ends up split across two phase Epics.

- A phase is a **milestone** named `<Module>: <Phase>`, such as `Orders: Pilot` or `Orders: Post-pilot`. Use a milestone rather than a project field because milestones work over REST, which cloud sessions can reach.
- Put the milestone on PR units (Stories and small Features). A container's phase is the latest phase among its children; do not set it by hand.
- Moving work between phases changes the milestone and nothing else. The Epic and parent links stay put.
- A first phase should stay small: the fewest Features that prove the idea to the person it is for. When a Feature's children are split across phases, the ones in the first phase should still leave something a user can use.

## Mechanics

Everything goes over REST except Project placement, which goes through the bht-cli project tools; both work locally and in cloud sessions. Look up `{owner}/{repo}` from the current repo.

| Need | Command |
| --- | --- |
| Who owns the repo | `gh api repos/{owner}/{repo} --jq .owner.type`: `Organization` or `User` |
| The org's issue types (organization repos, local only) | `gh api orgs/{owner}/issue-types --jq '.[].name'`. Cloud sessions are bound to their repo and refuse org paths: there, create the first parent with its `type` and treat a 422 naming the type as "missing" |
| Create with a type and milestone | `gh api -X POST repos/{owner}/{repo}/issues -f title='...' -F body=@body.md -f type=Story -F milestone=<milestone number> -f 'labels[]=ready'` (Tasks get no labels and no milestone). On a personal repo, drop `type` and start the title with `Story: ` (or `Epic: `, `Feature: `, `Task: `, `Bug: `) |
| Set or change a type | Organization: `gh api -X PATCH repos/{owner}/{repo}/issues/N -f type=Feature`. Personal: change the title's prefix with `-f title='Feature: ...'` |
| An issue's id (not its number) | `gh api repos/{owner}/{repo}/issues/N --jq .id` |
| Make N a sub-issue of P | `gh api -X POST repos/{owner}/{repo}/issues/P/sub_issues -F sub_issue_id=<id of N>` |
| List children / find the parent | `gh api repos/{owner}/{repo}/issues/P/sub_issues`; `gh api repos/{owner}/{repo}/issues/N/parent` |
| Milestones | `gh api 'repos/{owner}/{repo}/milestones?state=all&per_page=100'`; create with `gh api -X POST repos/{owner}/{repo}/milestones -f title='Orders: Pilot'` |
| Add to a Project | bht-cli `project_add_item` with `project` set to the `owner/number` from `## Projects` and `issues` set to the batch's numbers; add `fields` (such as `{"Status": "Todo"}`) to set them on every issue |
| Set a Project field | bht-cli `project_set_field` with `project`, `issues`, `field` and `value` (adds any issue not in the Project yet) |

- `sub_issue_id` takes the issue's numeric **id**, not its number. Passing the number links the wrong issue or fails.
- Rapid add and remove calls on sub-issues hit GitHub's secondary rate limit. Link children one at a time, and if a call is refused for rate, wait and retry it once rather than looping. A parent with dozens of children is too big anyway: split it.
- `replace_parent=true` on the `sub_issues` call moves an issue that already has a parent. Use it only when re-parenting an issue the owner named.
- Projects (v2) work only over GraphQL, which the cloud proxy rejects. The bht-cli tools handle that: locally they use the owner's `gh` sign-in (it needs the `project` scope), and in a cloud session they dispatch the repo's `bht-project-sync.yml` workflow and wait for it. When a tool reports a failure or a run that is not yet confirmed, put that in the report with the run link and the issues it covered; never skip placement quietly or fall back to `gh project`. A Project's built-in auto-add workflow (`is:issue label:epic`) is a free extra, not a replacement.
- If an organization has no Epic, Feature or Story type yet, stop and tell the owner. Creating issue types is an org-admin setting; do not fall back to labels or title prefixes without asking. Prefixes are for personal repos.
