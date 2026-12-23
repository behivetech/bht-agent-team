---
name: plan-feature
description: Turn a feature idea into a Feature and its child issues the agent team can build, typed and linked as sub-issues. Use when the user describes new work ("I want to add...", "let's build...", "plan X"). Interviews the user, explores the repo, proposes the parent and issues with gates and dependencies, and creates them only after the user says yes.
argument-hint: <idea in a sentence>
allowed-tools: Bash(gh *), Read, Grep, Glob, Skill(bht-team:seams), mcp__plugin_bht-team-extras_bht-cli__*
---

# Plan feature: $ARGUMENTS

Produce a parent issue plus child issues in the issue-spec format, sized one PR each. Load the issue-spec, planning-breakdown and seams skills if they are not in context: every read and write of an issue below is a tracker operation of the seams skill, by name. The parent is a Feature (under an existing Epic when one fits) and the children are Stories, one PR each. A small Feature is itself one PR with Tasks under it (planning-breakdown). For a Feature with three or more Stories, propose whether it gets a feature branch. When the idea holds several Features, it is an Epic: stop and use `/bht-team:plan-epic` instead. Everything you and the user decide here must land in the issues; a later agent sees nothing of this conversation.

## 1. Understand the repo first

Before asking the user anything the code can answer, look: the stack and layout (CLAUDE.md, package.json, the top-level directories), the components or packages the feature would touch, existing issues and epics on the same area (`list-issues` with the keywords as `text` and `state` `all`), and the data model (schema files, migrations).

Then three planning facts (planning-breakdown):

- **The board.** Read CLAUDE.md `## Projects`. If it holds the line exactly `- Projects: none` (planning-breakdown, Projects), the repo plans without a board by choice: say nothing about it and go on. If it is missing, or still holds the template's placeholder, the repo names no board: say so once, in one line, and go on to the interview. Nothing is placed, and planning does not stop for it (planning-breakdown, Projects). Do not guess one.
- **The types.** Every issue is created with its `type` (`Feature`, `Story`, `Task`). How the tracker carries it is not yours to work out (planning-breakdown, Org or personal repo).
- **The design step.** Read `design` in `.claude/bht-profile.json` (issue-spec, "Optional steps"). It decides whether an issue may be marked `needs-design`:
  - `none`, a missing key, no profile, or a profile in the old format: there is no design gate. Never propose or apply `needs-design`, on UI work included: an issue with UI work is `ready`, or `needs-contract` when it also changes data, API or auth, and work goes straight to the build. Reason: a label for a step the repo does not have would hold the issue for a design nobody is going to make.
  - `{ "by": "agent" }`: UI work that needs screens gets `needs-design`, and the ux agent designs it in Figma.
  - `{ "by": "supplied" }`: UI work that needs screens gets `needs-design` too. The repo's design team supplies the design as a `Design: <https link>` line on the issue, posted from an account that may write to the repo: a line from anyone else does not count (work-issue, `supplied-design.md`). That team or the owner approves it with `design-approved`; say so in the proposal, so the person knows the issue waits on the design team.

Delegate a broad sweep to an Explore agent when the area is large; keep the conclusions, not the file dumps.

## 2. Interview the user

Ask only what the code cannot answer, in one AskUserQuestion call when possible (up to four questions): the users and their roles, the outcome that defines done, decisions they have already made, what is out of scope, and anything about data sensitivity. Offer concrete options drawn from the repo rather than open questions.

## 3. Propose

Show the plan in chat before creating anything:

- The Feature: title, the Epic it belongs to (if any), the board it goes on (from `## Projects`, when the repo names one), brief (Why, Users, definition of done), the cross-cutting decisions with reasons.
- The child issues in build order, each with: title, one line of What, gates (`needs-design` only when the profile has a design step, `needs-contract`, or `ready`), `Blocked by` dependencies, and a size check (one PR).
- A diagram, only when the profile's `design` is not `none` (a missing key, no profile and the old format count as `none`: propose none): for a child that carries `needs-design` with `design.by: agent` and has a flow of several steps or screens, offer a `Diagram: flow` line, and for one that carries `needs-contract` and adds or changes stored data, a `Diagram: data model` line; offer neither on any other child, because no agent would draw it (issue-spec, "Diagrams"). Offer it as optional, say who draws it, and put the line in the issue only on the owner's yes. Reason: a diagram nobody asked for is work the owner then has to read.
- Slice as thin working features (a user can do one thing end to end), not by layer. Flag any issue that would exceed one PR and split it.
- For UI work, the components each issue will reuse, from the one source `components` in `.claude/bht-profile.json` names (frontend-standards, "The repo's component source first"). Reason: the builder and the reviewer hold the work to that source, so a plan that names components from another one sends the build to a library the repo did not choose.
  - `behivetech`, the house default: the published `@behivetech` components each issue will reuse (frontend-standards, "Published components first"). When no published component fits and composing them isn't enough, draft a component proposal with every field frontend-standards lists ("When no published component fits"), show it with the plan, and ask separately whether to file it. File it only on their yes. Either way the issue that needs the component says so: the proposal's number when there is one, and that a temporary version is built meanwhile, in their registry or app-local as CLAUDE.md `## Component registry` says.
  - A package scope or name, or a path with a slash: the components of that library each issue will reuse, by the names the library gives them. A component it lacks is named in the issue as new work. Draft no component proposal and name no `@behivetech` package.
  - `none` (also a missing key, no profile, and a profile in the old format): the repo names no component source. Name no component to reuse and no package to install; the issue says what the screen needs, and the builder builds it from what the app has.

Ask for a yes, edits, or no. Do not create issues before the yes.

## 4. Create

On yes:

1. Create the parent with `create-issue`: the title, the type `Feature`, and its Epic as `parent` when it has one. Body: brief, users, decisions, the child list (titles for now), definition of done. A feature branch the user agreed to is recorded there as the lines `Feature branch:` and `Merge Story PRs into it:`, with `byOwnerRequest`, because the user's yes to the outline showed them; they are never added on your own (seams, rule 5).
2. Create each child with `create-issue`: the title `feat: <title>` (on a personal GitHub repo the type takes the place of the conventional type and scope before the first colon, `Story: <title>`; seams, `github-tracker.md`), the type `Story`, the parent, its starting status (`needs-design`, `needs-contract` or `ready`), and the phase when the repo uses phases; the body in the full issue-spec format, Part of the parent's reference (`#<n>`, or `PROJ-<n>`), Blocked by lines pointing at the earlier children's references. Where the tracker could not set the parent at creation, link it with `link-child` (planning-breakdown, Mechanics).
3. Edit the parent body with `update-issue` to replace the child titles with links to each child's reference in build order.
4. When the repo names a board, put the parent and every child on it with one `place-on-board` call (the board from `## Projects`, the new issues). It is optional: where this session cannot place them, skip it.
5. Print the list: `<issue> title [labels] blocked by <issue>`, then the board placement: placed; or skipped, with the issues, the board and how to place them later; or what failed or is not yet confirmed, with the run link. With no board named, the one line saying so.

Write issue bodies to a file in the scratchpad directory and pass the file; never inline a multi-line body in the shell.

## Rules

- Do not start building. The user runs `/bht-team:work-issue <issue>` when ready.
- Keep decisions and their reasons in the parent issue, not in your head.
