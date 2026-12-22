---
name: audit-planning
description: "Audit planned work against planning-breakdown and say what to fix - wrong types or sizes, orphan issues, phases used as Epics, shared-project work sitting in a module, leaves too big for one PR, first-phase scope creep. Use when the user asks \"audit the planning\", \"is the orders planning in shape\", \"check epic #N\", or before a phase starts. Read-only; proposes changes and makes them only on the user's yes."
argument-hint: <epic reference, phase name, or project name>
allowed-tools: Bash(gh *), Read, Grep, Glob, Skill(bht-team:seams), mcp__plugin_bht-team-extras_bht-cli__*
---

# Audit planning: $ARGUMENTS

Load the planning-breakdown skill if it is not in context. Review the scope given: one Epic and its tree, one milestone, or a whole project. With no argument, review every open Epic.

## Gather

- The tree: walk down from each Epic with `read-issue` (the `bht-team:seams` skill), recursively: its `children`, and each issue's type, phase, statuses and body.
- Issues in scope with no parent: `list-issues` (with the `phase` when the scope is one), then each one's `parent` from `read-issue`.
- The repo's `## Projects` section in CLAUDE.md for the project map and milestone names.

## Check

- **Types and sizes.** Is it an Epic with one Feature? A Feature holding both Stories and loose Tasks? A Story that is really a Feature (several user outcomes, more than about two weeks, or too big for one PR)? An issue with no type (on a personal repo: no `Epic:`, `Feature:`, `Story:`, `Task:` or `Bug:` title prefix; planning-breakdown, Org or personal repo)?
- **Shape.** Is anything under the wrong kind of parent, such as a Task directly under an Epic? Is anything orphaned? A review's follow-up Story (titled `chore: deferred review items from <issue>`, or `Story: deferred review items from <issue>` in a personal repo) is allowed under an Epic or with no parent (planning-breakdown, "The follow-up of a review"), so it is neither. Is a container or a Task carrying gate labels, or a Story or small Feature missing them? Does an issue's Part of line disagree with its actual parent?
- **Phases.** Is a phase used as an Epic? Is a milestone set on a container or a Task? Does a child sit in an earlier phase than something it is blocked by? Does the first phase hold more than it needs to prove the idea?
- **Placement.** Is shared work (auth, roles, the shell, shared data, shared components) sitting in a module project instead of the shared project? Is a module issue missing a `Blocked by` on the shared issue it needs? Is an issue in a project the `## Projects` map does not assign it to, or in none? Skip the board checks when the repo names no board.
- **Slicing.** Are there layer-split Stories ("API for X", "UI for X")? Is there a Feature with no user-visible outcome?
- **Feature branches.** Does a Feature with three or more Stories, or an Epic making a wide cross-cutting change, have no branch decision recorded? Does a Feature record a branch while its Story PRs target the base?
- **Hygiene.** Is a Story or small Feature missing acceptance criteria? Is a parent's child list out of step with its actual sub-issues? Is a closed parent left with open children, or an open parent with every child closed?

## Report

One table: `<issue> | type | title | problem | suggested fix`, ordered so the fixes that change the tree's shape come first. Then a short list of what is in good shape, so the owner knows what was checked. Finish with the single most useful fix.

Offer to apply the fixes. On the owner's yes (all, or the ones they name), apply them with the operations planning-breakdown names (Mechanics): `update-issue` for a type or a body, `link-child` with `move` to re-parent, `set-phase` to move a phase. A rewritten body keeps every `Feature branch:` and `Merge Story PRs into it:` line as it was (seams, rule 5). Then print what changed. Never close or delete an issue unless the owner names it.
