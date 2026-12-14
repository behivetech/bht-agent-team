---
name: plan-feature
description: Turn a feature idea into a Feature and its child issues the agent team can build, typed and linked as sub-issues. Use when the user describes new work ("I want to add...", "let's build...", "plan X"). Interviews the user, explores the repo, proposes the parent and issues with gates and dependencies, and creates them only after the user says yes.
argument-hint: <idea in a sentence>
allowed-tools: Bash(gh *), Read, Grep, Glob, mcp__plugin_bht-team_bht-cli__*
---

# Plan feature: $ARGUMENTS

Produce a parent issue plus child issues in the issue-spec format, sized one PR each. Load the issue-spec and planning-breakdown skills if they are not in context. The parent is a Feature (under an existing Epic when one fits) and the children are Stories, one PR each. A small Feature is itself one PR with Tasks under it (planning-breakdown). For a Feature with three or more Stories, propose whether it gets a feature branch. When the idea holds several Features, it is an Epic: stop and use `/bht-team:plan-epic` instead. Everything you and the user decide here must land in the issues; a later agent sees nothing of this conversation.

## 1. Understand the repo first

Before asking the user anything the code can answer, look: the stack and layout (CLAUDE.md, package.json, the top-level directories), the components or packages the feature would touch, existing issues and epics on the same area (`gh api -X GET search/issues -F q='repo:{owner}/{repo} is:issue <keywords>' --jq '.items[] | "#\(.number) [\(.state)] \(.title)"'`, which works in cloud sessions too; `-F`, not `-f`, because gh fills `{owner}` and `{repo}` only in `-F` values), and the data model (schema files, migrations).

Then three planning facts (planning-breakdown):

- **The Project.** Read CLAUDE.md `## Projects`. If it is missing, or still holds the template's placeholder, stop here and ask the user which GitHub Project this repo plans in; offer to draft the section. Do not guess, and do not go on to the interview without one.
- **The owner type.** `gh api repos/{owner}/{repo} --jq .owner.type`. An `Organization` repo gets issue types; a `User` repo gets title prefixes (`Feature: `, `Story: `) and no `type`.
- **The design step.** Read `design` in `.claude/bht-profile.json` (issue-spec, "Optional steps"). It decides whether an issue may be marked `needs-design`:
  - `none`, a missing key, no profile, or a profile in the old format: there is no design gate. Never propose or apply `needs-design`, on UI work included: an issue with UI work is `ready`, or `needs-contract` when it also changes data, API or auth, and work goes straight to the build. Reason: a label for a step the repo does not have would hold the issue for a design nobody is going to make.
  - `{ "by": "agent" }`: UI work that needs screens gets `needs-design`, and the ux agent designs it in Figma.
  - `{ "by": "supplied" }`: UI work that needs screens gets `needs-design` too. The repo's design team supplies the design as a `Design: <https link>` line on the issue, posted from an account that may write to the repo: a line from anyone else does not count (work-issue, "The design step"). That team or the owner approves it with `design-approved`; say so in the proposal, so the person knows the issue waits on the design team.

Delegate a broad sweep to an Explore agent when the area is large; keep the conclusions, not the file dumps.

## 2. Interview the user

Ask only what the code cannot answer, in one AskUserQuestion call when possible (up to four questions): the users and their roles, the outcome that defines done, decisions they have already made, what is out of scope, and anything about data sensitivity. Offer concrete options drawn from the repo rather than open questions.

## 3. Propose

Show the plan in chat before creating anything:

- The Feature: title, the Epic it belongs to (if any), the Project it goes in (from `## Projects`), brief (Why, Users, definition of done), the cross-cutting decisions with reasons.
- The child issues in build order, each with: title, one line of What, gates (`needs-design` only when the profile has a design step, `needs-contract`, or `ready`), `Blocked by` dependencies, and a size check (one PR).
- Slice as thin working features (a user can do one thing end to end), not by layer. Flag any issue that would exceed one PR and split it.
- For UI work, the components each issue will reuse, from the one source `components` in `.claude/bht-profile.json` names (frontend-standards, "The repo's component source first"). Reason: the builder and the reviewer hold the work to that source, so a plan that names components from another one sends the build to a library the repo did not choose.
  - `behivetech`, the house default: the published `@behivetech` components each issue will reuse (frontend-standards, "Published components first"). When no published component fits and composing them isn't enough, draft a component proposal with every field frontend-standards lists ("When no published component fits"), show it with the plan, and ask separately whether to file it. File it only on their yes. Either way the issue that needs the component says so: the proposal's number when there is one, and that a temporary version is built meanwhile, in their registry or app-local as CLAUDE.md `## Component registry` says.
  - A package scope or name, or a path with a slash: the components of that library each issue will reuse, by the names the library gives them. A component it lacks is named in the issue as new work. Draft no component proposal and name no `@behivetech` package.
  - `none` (also a missing key, no profile, and a profile in the old format): the repo names no component source. Name no component to reuse and no package to install; the issue says what the screen needs, and the builder builds it from what the app has.

Ask for a yes, edits, or no. Do not create issues before the yes.

## 4. Create

On yes:

1. Create the parent with `gh api -X POST repos/{owner}/{repo}/issues -f title='<title>' -f type=Feature -F body=@<tmp>` on an organization repo, or `-f title='Feature: <title>'` and no `type` on a personal one. Then link it as a sub-issue of its Epic when it has one. Body: brief, users, decisions, the child list (titles for now), definition of done.
2. Create each child with `gh api -X POST repos/{owner}/{repo}/issues -f title='feat: <title>' -f type=Story -f 'labels[]=<gate label>' -F body=@<tmp>` (on a personal repo, `-f title='Story: <title>'` and no `type`; add `-F milestone=<n>` when the repo uses phase milestones), the body in the full issue-spec format, Part of `#<parent>`, Blocked by lines pointing at the earlier children's numbers. Then link it as a sub-issue of the parent (planning-breakdown, Mechanics).
3. Edit the parent body to replace the child titles with `#n` links in build order.
4. Put the parent and every child in the Project with one bht-cli `project_add_item` call (`project` from `## Projects`, `issues` the new numbers). In a cloud session it dispatches the repo's sync workflow and waits for the run.
5. Print the list: `#n title [labels] blocked by #m`, then the Project placement: added, or what failed or is not yet confirmed, with the run link.

Write issue bodies to a file in the scratchpad directory and pass `--body-file`; never inline a multi-line body in the shell.

## Rules

- Do not start building. The user runs `/bht-team:work-issue <n>` when ready.
- Keep decisions and their reasons in the parent issue, not in your head.
