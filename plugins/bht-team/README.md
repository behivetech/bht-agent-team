# bht-team

The BEhive Tech agent team for Claude Code: nine agents (planning, design, frontend, backend, review, security review, tests, end-to-end tests and QA) and the skills that drive them, which build features through GitHub issues with a human approval at each gate. A pull request is reviewed privately before it opens, and only a person merges it. Its hooks block edits to lint configuration, lint each file as it is written and trim long test logs; they act only in a repo set up for the team.

This folder is the core plugin. It needs nothing beyond Claude Code and a GitHub sign-in. The optional `bht-team-extras` plugin, in the same marketplace, adds the tools that need programs on your computer.

Install it with `/plugin marketplace add behivetech/bht-agent-team`, then `/plugin install bht-team@bht-agent-team`. The full guide is the repository's README: https://github.com/behivetech/bht-agent-team#readme

License: MIT (`LICENSE`).
