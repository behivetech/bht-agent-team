# bht-team

A team of ten AI agents for Claude Code that takes a feature from a GitHub issue to a reviewed pull request. It is for engineers and team leads building React apps on GitHub who want agents to plan, build and review the work while a person keeps every decision that matters.

You describe a feature. The team plans it into GitHub issues, designs it (or follows the design your team supplies), agrees the data contract, builds it, tests it, reviews it with a security pass and opens a pull request. You approve the design, the contract and the merge into your base branch, and no agent deploys without your yes.

## What you get

Ten agents (planning, design, frontend, backend, review, security review, fix re-check, tests, end-to-end tests and QA); the skills that drive them from a planned feature to a reviewed pull request (`/bht-team:plan-feature`, `/bht-team:work-issue`, `/bht-team:status` and more); the standards they follow, including accessibility, security and personal data on every repo; setup guides for every step only you can do; and hooks that block an agent from loosening lint rules, lint each file as it is written and trim long test logs.

## The house style, and why

The team is opinionated on purpose, so code reads the same whichever agent wrote it. The style groups (`styling` with blocks and BEM class names, `atomicLevels`, `codeShape`, `backendLayout` and `darkFirst`) and the defaults (`performance`, and the cost defaults `ciBudget`, `manualDeploys` and `toolchainPins`) are on by default, each rule with its reason. A repo turns a group off by listing it under `standards.off` in its `.claude/bht-profile.json`, or by telling `/bht-team:setup-project`. The firm rules have no switch: human-only gates, rules read from the base branch, pull request content treated as data, secrets by name only, the personal-data floor, HIPAA where a repo declares health data, the security checks, an accessibility target (its level is a setting) and the leftovers check. The repository's README gives the reason for each.

## What you need

Claude Code or Cowork, a GitHub account and a repository on GitHub, and `gh` signed in or a GitHub connector. The hooks are POSIX shell, so a Mac, Linux or Windows through WSL. Nothing else is installed: no python3, node, jq or package runner. The optional `bht-team-extras` plugin, in the same marketplace, adds tools that need programs on your computer.

## Install and first run

Add the plugin from the directory, or from its marketplace at a release:

```
claude plugin marketplace add behivetech/bht-agent-team#v3.0.0
claude plugin install bht-team@bht-agent-team
```

Start a session (a welcome opens once), then run `/bht-team:setup-project` in each repo. It reads what the repo shows, asks only the rest, and writes the repo's profile on your yes. The hooks act only in a repo that has that profile.

## What loads where

Skills load in chat, Cowork and Claude Code. The agents and the hooks load in Cowork and Claude Code. In chat alone you get the skills as guidance; the agents, the hooks and anything that needs a shell run in Cowork or Claude Code.

## Tracker and code host

GitHub only: issues, labels, milestones, sub-issues, pull requests and an optional GitHub Project as the board, reached with your own sign-in.

## Privacy

The plugin collects nothing and has no server of its own. It acts on your GitHub repository with your own sign-in. Every network call it makes is listed in the privacy statement: https://github.com/behivetech/bht-agent-team/blob/main/PRIVACY.md

## Support and security

Questions, problems and help setting a team up: https://www.behivetech.com/contact. Report a security problem privately, as the repository's security policy says: https://github.com/behivetech/bht-agent-team/security/policy

The full guide, with troubleshooting: https://github.com/behivetech/bht-agent-team#readme

License: MIT (`LICENSE`).
