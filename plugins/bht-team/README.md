# bht-team

The BEhive Tech agent team for Claude Code: ten agents (planning, design, frontend, backend, review, security review, fix re-check, tests, end-to-end tests and QA) and the skills that drive them, which build features through GitHub issues with a human approval at each gate. A pull request opens as a draft, is reviewed privately and is marked ready only after a clean review, and only a person merges it. Its hooks block edits to lint configuration, lint each file as it is written and trim long test logs; they act only in a repo set up for the team.

This folder is the core plugin. It needs nothing beyond Claude Code and a GitHub sign-in. The optional `bht-team-extras` plugin, in the same marketplace, adds the tools that need programs on your computer.

Install it with `/plugin marketplace add behivetech/bht-agent-team`, then `/plugin install bht-team@bht-agent-team`. The full guide is the repository's README: https://github.com/behivetech/bht-agent-team#readme

License: MIT (`LICENSE`).
