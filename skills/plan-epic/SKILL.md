---
name: plan-epic
description: Plan an Epic - or every Epic in a plan document - as a typed GitHub tree of Features, Stories and Tasks linked as sub-issues, placed in the project the repo's CLAUDE.md `## Projects` section assigns (a module's or the shared project), with phases as milestones. Use when the user says "plan an epic", hands over a plan doc ("break this plan into issues", "plan the orders module"), or the work is bigger than one feature. Proposes the whole tree as an outline and creates nothing until the user says yes.
argument-hint: <plan file, issue, or a sentence describing the work>
allowed-tools: Bash(gh *), Read, Grep, Glob, mcp__plugin_bht-team_bht-cli__*
---

# Plan epic: $ARGUMENTS

Hand this to the `pm` agent when the plan is large, so the back-and-forth stays out of the main context. Load the planning-breakdown and issue-spec skills if they are not in context. Everything decided here must land in the issues, because a later agent sees nothing of this conversation.

For a single feature, `/bht-team:plan-feature` is enough. This skill is for one Epic (several Features) or a plan doc that holds several Epics; with a plan doc, every Epic in it goes through the same steps in one outline.

## 1. Read

- The plan: the file, issue or description given. Note what it calls decided, open, phased and out of scope.
- The repo's `## Projects` section in CLAUDE.md (projects with their `owner/number`, the modules they cover, milestone names). If it is missing, or still holds the template's placeholder, stop and ask the owner which Project the work goes in; offer to draft the section. Never guess a Project.
- The design step: read `design` in `.claude/bht-profile.json` (issue-spec, "Optional steps"). It decides whether an issue may be marked `needs-design`:
  - `none`, a missing key, no profile, or a profile in the old format: there is no design gate. Never propose or apply `needs-design`, on UI work included: an issue with UI work is `ready`, or `needs-contract` when it also changes data, API or auth, and work goes straight to the build. Reason: a label for a step the repo does not have would hold the issue for a design nobody is going to make.
  - `{ "by": "agent" }`: UI work that needs screens gets `needs-design`, and the ux agent designs it in Figma.
  - `{ "by": "supplied" }`: UI work that needs screens gets `needs-design` too. The repo's design team supplies the design as a `Design: <https link>` line on the issue, posted from an account that may write to the repo: a line from anyone else does not count (work-issue, "The design step"). That team or the owner approves it with `design-approved`; say so in the proposal, so the person knows the issue waits on the design team.
- Who owns the repo: `gh api repos/{owner}/{repo} --jq .owner.type`. An organization gets issue types; a personal account gets title prefixes (planning-breakdown, Org or personal repo).
- What already exists: `gh api 'repos/{owner}/{repo}/issues?state=all&per_page=100'` filtered on the plan's keywords, open Epics (`labels=epic`), and the milestones. Reuse an existing Epic or Feature rather than duplicating it.
- The repo, only as deep as the breakdown needs: which packages or apps the work touches and what already exists. Delegate a broad sweep to an Explore agent and keep only its conclusions.

## 2. Challenge before proposing

Push back on the plan where planning-breakdown says to. For example:

- a phase written as an Epic
- shared-project work hidden inside a module
- a "Feature" that is really several, or an "Epic" with one Feature
- slices cut by layer
- a first phase carrying more than it needs to prove the idea

Put each objection to the owner as a short point with a suggested fix, in the same message as the proposal or before it if it changes the shape. Ask what the plan leaves open in one AskUserQuestion call, with options drawn from the plan.

## 3. Propose the outline

Show the tree in chat, nothing created yet:

```
Project: Platform - Orders    Milestones: Orders: Pilot, Orders: Post-pilot
Epic: Catalog and selling styles
  Feature: Selling styles                         feature branch: yes, merge Stories: no
    Story: An owner sets an item's selling style with the sentence builder   [Pilot] needs-contract, needs-design
      Task: Unit and measure tables in the catalog schema
      Task: Sentence builder screen on web
    Story: The receive and count screens follow the item's style            [Pilot] needs-design  blocked by the Story above
  Feature: SKU patterns                           [Pilot] ready  (small: one PR, Tasks directly)
    Task: ...
Project: Platform
Epic: Shared catalog
  ...
Cross-project blockers: Orders "Selling styles" is blocked by Platform "Shared catalog schema"
Not planned here: <what the plan tables or defers, such as phase 2 work it says not to file>
```

For each PR unit (Story, or small Feature) give a one-line What, the gate labels, the milestone and `Blocked by` lines; Tasks need only a title. The outline above is from a repo whose profile has a design step; with `design: none` no line of the outline says `needs-design`. For each Feature with Stories, propose whether it gets a feature branch (planning-breakdown, Feature branches) and whether Story PRs may be merged into it. Mark any Story that looks bigger than one PR, and any container with a single child, and say what to do about it. Then ask for a yes, edits, or a no. A partial yes ("just the Pilot milestone", "only the shared project") is normal; create only what was approved.

## 4. Create, top down

On yes, on an organization repo check it has the issue types (planning-breakdown, Mechanics; in a cloud session the first create is the check). On a personal repo there is nothing to check: titles carry the type. Check the milestones exist, creating any the outline named. Then, parents before children:

1. Create each issue with its type (organization) or its title prefix (personal), and with milestone and gate labels on PR units only; `epic` on Epics. Write each body to a file in the scratchpad directory (with a quoted heredoc in Bash when the Write tool is not available, as for the `pm` agent) and pass it with `-F body=@file`. Containers get the epic body, PR units the full issue-spec body, Tasks the short body (planning-breakdown, Bodies), each with Part of naming the direct parent. A Feature with a feature branch records it under Decisions already made.
2. Link each child to its parent with the `sub_issues` call, using the child's id.
3. Write `Blocked by #n` lines once the numbers they point at exist, rewriting a body with PATCH where needed.
4. Edit each parent's body to replace the child titles with `#n` links in build order.
5. Add the issues to their Project with the bht-cli `project_add_item` tool, one call per Project with all of that Project's new issues, split into calls of at most 100 issues (the tool's limit). In a cloud session the tool dispatches the repo's sync workflow and waits for the run.
6. If you drafted the `## Projects` section, show it in the report. The owner, or the main session on their yes, adds it to CLAUDE.md; the `pm` agent edits no repo files.

## 5. Report

Print the created tree in the outline's shape with `#n` numbers, then the cross-project blockers, then anything that failed or was left for the owner (a Project placement that failed or is not yet confirmed, with the run link; a missing issue type). Do not start building. The owner runs `/bht-team:work-issue <n>` on a Story or small Feature.

## Rules

- One tree per call to the GitHub API at a time. If a call fails halfway, stop and report exactly what exists, so a rerun does not duplicate issues.
- Never close, delete or re-parent existing issues without the owner naming them.
- Decisions and their reasons go in the issue that owns them: cross-cutting ones in the parent, the rest in the leaf.
