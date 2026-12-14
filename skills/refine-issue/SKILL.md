---
name: refine-issue
description: "Rewrite a thin or informal GitHub issue (one typed on a phone, a one-liner) into the full issue-spec format. Use when the user says \"refine #N\", \"flesh out #N\", or work-issue finds an issue without acceptance criteria. Asks only what the code cannot answer, then updates the issue body in place."
argument-hint: <issue number>
allowed-tools: Bash(gh *), Read, Grep, Glob, mcp__plugin_bht-team_bht-cli__*
---

# Refine issue $ARGUMENTS

Turn issue $0 into the full issue-spec format without losing a word the author wrote. Load the issue-spec skill if it is not in context.

## 1. Read

```
gh issue view $0 --json title,body,labels,comments
```

Read the epic if a Part of line exists, and the repo areas the title names (CLAUDE.md, the packages or components mentioned, the schema when data is involved). Search existing issues for duplicates or related work: `gh issue list --search "<keywords>" --state all --limit 10`.

## 2. Draft

Map what the author wrote into the sections. Fill from the repo what the repo can tell you: Context and files, Data involved, the likely gates. Read `design` in `.claude/bht-profile.json` before you name a design gate (issue-spec, "Optional steps"): with `none`, a missing key, no profile or a profile in the old format there is no design gate, so Gates never says `needs-design` and the label is never added, on UI work included. Reason: the label would hold the issue for a design nobody is going to make. Keep the author's phrasing inside the sections; add, do not replace.

## 3. Ask

What remains unanswerable from the code goes into one AskUserQuestion call with concrete options: the users, the definition of done, decisions already made, out of scope, and whether the sensitive-data flags are right. Skip the call if nothing is missing.

## 4. Write

Show the full body in chat, then on the user's yes:

```
gh api -X PATCH repos/{owner}/{repo}/issues/$0 -F body=@<scratchpad file>
"${CLAUDE_PLUGIN_ROOT}/scripts/issue-labels.sh" $0 --add <needs-design|needs-contract|ready>
```

`needs-design` only in a repo whose profile has a design step (`design` is an object); with `design: none` the choice is `needs-contract` or `ready`.

Both go over REST, so they work in cloud sessions, where `gh issue edit` is rejected.

Add `epic` if the issue turned out to be more than one PR, and tell the user it should be split with `/bht-team:plan-feature`.

## Rules

- Never delete the author's text; restructure it.
- Acceptance criteria must be testable statements, one per line, each with a checkbox.
- Do not start building.
