# bht-team

The BEhive Tech agent-team plugin for Claude Code. `README.md` is the map; `docs/` holds the detail.

## Setup for the agents

- `.claude/bht-profile.json`: this repo's toolset profile (base and production branch `main`, tests with `npm run test:all`, no design, e2e, QA or hosting step). Its keys are explained in `plugins/bht-team/templates/bht-profile.md.template`.
- `.claude/bht-adapters/tracker-pm.md`: how the agents reach the tracker.

## Projects

Planning puts every issue in pm (https://pm.owlvana.com), project `ATEAM`, as Epics, Features, Stories and Tasks. This repo has no phases or milestones, because pm has none.

A pull request that delivers an ATEAM item says `Delivers ATEAM-<n>` in its body. When it merges into `main`, the item moves to Ready to release: a workflow does it once the owner has turned it on, and until then the session does it by hand after the owner's merge (the Closing paragraph of the adapter says how).

## Maintaining the agents

Each agent keeps its own memory at `~/.claude/agent-memory/<agent>/MEMORY.md`. Once a week, skim each file: delete stale lines, promote the lessons that held into the agent's prompt or a skill in this repo, and commit.
