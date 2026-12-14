# bht-team

The BEhive Tech agent-team plugin for Claude Code. `README.md` is the map.

## Projects

Planning puts every issue in this GitHub Project. Phases are milestones named `<Module>: <Phase>`.

| Project | owner/number | Covers | Milestones |
| --- | --- | --- | --- |
| Agent Team | behivetech/11 | Everything in this repo | `Plugin: Directory launch` |

## Maintaining the agents

Each agent keeps its own memory at `~/.claude/agent-memory/<agent>/MEMORY.md`. Once a week, skim each file: delete stale lines, promote the lessons that held into the agent's prompt or a skill in this repo, and commit.
