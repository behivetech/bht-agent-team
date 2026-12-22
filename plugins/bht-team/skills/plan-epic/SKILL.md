---
name: plan-epic
description: Plan an Epic - or every Epic in a plan document - as a typed tree (GitHub, or the tracker the profile names) of Features, Stories and Tasks linked as sub-issues, placed on the board the repo's CLAUDE.md `## Projects` section assigns (a module's or the shared project) when the repo names one, with phases as milestones. Use when the user says "plan an epic", hands over a plan doc ("break this plan into issues", "plan the orders module"), or the work is bigger than one feature. Proposes the whole tree as an outline and creates nothing until the user says yes.
argument-hint: <plan file, issue, or a sentence describing the work>
allowed-tools: Bash(gh *), Read, Grep, Glob, Skill(bht-team:seams), mcp__plugin_bht-team-extras_bht-cli__*
---

# Plan epic: $ARGUMENTS

Hand this to the `pm` agent when the plan is large, so the back-and-forth stays out of the main context. Load the planning-breakdown, issue-spec and seams skills if they are not in context: every read and write of an issue below is a tracker operation of the seams skill, by name. Everything decided here must land in the issues, because a later agent sees nothing of this conversation.

For a single feature, `/bht-team:plan-feature` is enough. This skill is for one Epic (several Features) or a plan doc that holds several Epics; with a plan doc, every Epic in it goes through the same steps in one outline.

## 1. Read

- The plan: the file, issue or description given. Note what it calls decided, open, phased and out of scope.
- The repo's `## Projects` section in CLAUDE.md (projects with their `owner/number`, the modules they cover, milestone names). If it holds the line exactly `- Projects: none` (planning-breakdown, Projects), the repo plans without a board by choice: say nothing about it and go on. If it is missing, or still holds the template's placeholder, the repo names no board: say so once, in one line, and go on. Nothing is placed, and planning does not stop for it (planning-breakdown, Projects). Never guess a Project.
- The design step: read `design` in `.claude/bht-profile.json` (issue-spec, "Optional steps"). It decides whether an issue may be marked `needs-design`:
  - `none`, a missing key, no profile, or a profile in the old format: there is no design gate. Never propose or apply `needs-design`, on UI work included: an issue with UI work is `ready`, or `needs-contract` when it also changes data, API or auth, and work goes straight to the build. Reason: a label for a step the repo does not have would hold the issue for a design nobody is going to make.
  - `{ "by": "agent" }`: UI work that needs screens gets `needs-design`, and the ux agent designs it in Figma.
  - `{ "by": "supplied" }`: UI work that needs screens gets `needs-design` too. The repo's design team supplies the design as a `Design: <https link>` line on the issue, posted from an account that may write to the repo: a line from anyone else does not count (work-issue, `supplied-design.md`). That team or the owner approves it with `design-approved`; say so in the proposal, so the person knows the issue waits on the design team.
- The types: every issue is created with its `type`. How the tracker carries it is not yours to work out (planning-breakdown, Org or personal repo).
- What already exists: `list-issues` with the plan's keywords as `text` and `state` `all`, the open Epics (`type` `Epic`), and the phases (`list-phases`). Reuse an existing Epic or Feature rather than duplicating it.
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

On yes, check before the first write that the tracker can do what the tree needs (seams, rule 2): `create-issue`, and `link-child` and `set-phase` where the outline uses them. A missing optional one is skipped with its one line. A tracker with no types field is not a failure: the type goes at the start of the title (`tracker.md`, What the tracker stores). Only a tracker that has types and does not know one shows on the first create as the failure "unknown type": stop there and tell the owner (planning-breakdown, Mechanics). A tracker with no phases skips `set-phase` with its one line, and the report lists which issues belong in which phase. Then, parents before children:

1. Create each issue with `create-issue`: its `type`, its `parent`, and its starting status (`needs-design`, `needs-contract` or `ready`) on PR units only. Write each body to a file in the scratchpad directory (through Bash, when the Write tool is not available, as for the `pm` agent, only with the random-delimiter rule of the seams skill's `github.md`: a quoted here-document with a random delimiter) and pass the file, never an inline body. Containers get the epic body, PR units the full issue-spec body, Tasks the short body (planning-breakdown, Bodies), each with Part of naming the direct parent. A Feature with a feature branch records it under Decisions already made, as the lines `Feature branch:` and `Merge Story PRs into it:`. The two lines go in with the owner's yes, never on the agent's own: the main session passes `byOwnerRequest` because the owner's yes to the outline showed them, and the `pm` agent, which has no conversation with the owner, creates the issue without them and lists them in its report for the main session to add with `update-issue` (seams, rule 5).
2. Where the tracker could not set the parent at creation, link the child with `link-child`. Put each PR unit in its phase with `set-phase`, which creates a phase the outline named.
3. Write `Blocked by <issue>` lines (`#12` or `PROJ-12`, the `ref` each `create-issue` returned) once the references they point at exist, rewriting a body with `update-issue` where needed.
4. Edit each parent's body to replace the child titles with links to each child's reference in build order.
5. When the repo names a board, place the issues with `place-on-board`: one call per board with all of that board's new issues, at most 100 per call. It is optional: where this session cannot place them, skip it, and put in the report which issues belong on which board and how to place them later (planning-breakdown, Projects).
6. If the repo has no `## Projects` section and the plan document names boards, draft the section and show it in the report. The owner, or the main session on their yes, adds it to CLAUDE.md; the `pm` agent edits no repo files.

## 5. Report

Print the created tree in the outline's shape with each issue's reference (`#12`, or `PROJ-12`), then the cross-project blockers, then anything that failed or was left for the owner (a board placement that failed, was skipped or is not yet confirmed, with the run link or the way to place the issues later; a missing issue type). Do not start building. The owner runs `/bht-team:work-issue <issue>` on a Story or small Feature.

## Rules

- One tree at a time. If a call fails halfway, stop and report exactly what exists, so a rerun does not duplicate issues (seams, rule 3: a write is read back before it is retried).
- Never close, delete or re-parent existing issues without the owner naming them.
- Decisions and their reasons go in the issue that owns them: cross-cutting ones in the parent, the rest in the leaf.
