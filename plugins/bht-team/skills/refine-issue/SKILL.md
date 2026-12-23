---
name: refine-issue
description: "Rewrite a thin or informal issue (one typed on a phone, a one-liner) into the full issue-spec format. Use when the user says \"refine #N\" (or the issue's key), \"flesh out #N\", or work-issue finds an issue without acceptance criteria. Asks only what the code cannot answer, then updates the issue body in place."
argument-hint: <issue number or key>
allowed-tools: Bash(gh *), Read, Grep, Glob, Skill(bht-team:seams), mcp__plugin_bht-team-extras_bht-cli__*
---

# Refine issue $ARGUMENTS

Turn issue $0 into the full issue-spec format without losing a word the author wrote. Load the issue-spec skill if it is not in context.

## 1. Read

`read-issue` on issue $0 (the `bht-team:seams` skill): its title, body, statuses and comments.

Read the epic if a Part of line exists, and the repo areas the title names (CLAUDE.md, the packages or components mentioned, the schema when data is involved). Search existing issues for duplicates or related work: `list-issues` with the keywords as `text` and `state` `all`.

## 2. Draft

Map what the author wrote into the sections. Fill from the repo what the repo can tell you: Context and files, Data involved, the likely gates. Read `design` in `.claude/bht-profile.json` before you name a design gate (issue-spec, "Optional steps"): with `none`, a missing key, no profile or a profile in the old format there is no design gate, so Gates never says `needs-design` and the label is never added, on UI work included. Reason: the label would hold the issue for a design nobody is going to make. Keep the author's phrasing inside the sections; add, do not replace.

## 3. Ask

What remains unanswerable from the code goes into one AskUserQuestion call with concrete options: the users, the definition of done, decisions already made, out of scope, and whether the sensitive-data flags are right. Skip the call if nothing is missing.

## 4. Write

Show the full body in chat, then on the user's yes:

1. `update-issue` with the new body.
2. `set-status`: add `needs-design`, `needs-contract` or `ready`.

`needs-design` only in a repo whose profile has a design step (`design` is an object); with `design: none` the choice is `needs-contract` or `ready`.

A line of the author's body that holds `Feature branch:` or `Merge Story PRs into it:` goes into the new body exactly as it was. `update-issue` refuses a body that adds, rewords or drops one, because those two lines decide where pull requests go and whether an agent may merge them (seams, rule 5).

When the issue turned out to be more than one PR, set its type to `Epic` with `update-issue`, and tell the user it should be split with `/bht-team:plan-feature`.

## Rules

- Never delete the author's text; restructure it.
- Never add, change or remove a `Feature branch:` or `Merge Story PRs into it:` line. Only the owner's own request in the conversation does that.
- Acceptance criteria must be testable statements, one per line, each with a checkbox.
- Do not start building.
