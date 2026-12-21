# Running the team in the cloud

Claude Code cloud sessions (`claude --cloud`, the web app, and routines) run on Anthropic's VMs: 4 vCPU, 16 GB, Ubuntu 24.04, isolated, no permission prompts, usage drawn from the Claude plan. They clone the target repo through the Claude GitHub app, but they do not load plugins from your machine. `setup.sh` closes that gap.

## How the team reaches the cloud

Cloud sessions load a repo's own `.claude/agents/`, `.claude/skills/` and `.claude/settings.json` hooks from the clone, and nothing from your machine. So each repo that runs in the cloud carries a generated copy of the team:

```
npx @behivetech/agent-team@<version> init
```

`<version>` is an exact version, checked first as `docs/updating.md` says; never `@latest`.

Run in the repo's folder, it writes `.claude/agents/bht/`, `.claude/skills/bht-*/` and `.claude/bht/` (the hook scripts, the bht-cli server and the record of the release), adds the hook entries to `.claude/settings.json` and the bht-cli entry to `.mcp.json`, and opens a pull request; merge it. In that copy the names carry a `bht-` prefix: agents `bht-ux`, `bht-frontend`, `bht-backend`, `bht-reviewer`, `bht-security-reviewer`, `bht-re-reviewer`, `bht-test-runner`, `bht-e2e-runner`, `bht-qa`; skills `/bht-work-issue`, `/bht-plan-epic`, `/bht-audit-planning`, `/bht-plan-feature`, `/bht-refine-issue`, `/bht-status`, `/bht-qa-release`, `/bht-welcome`. After a new release run `npx @behivetech/agent-team@<newest version> init --update`; `.claude/bht/manifest.json` records which release a repo carries.

## One-time setup, per environment (claude.ai/code → Environments)

For an owner who hasn't done this before, the `setup-guides` skill's `cloud-environment.md` walks through these steps in plain words, and `environment-variables.md` covers where each variable goes.

1. **Setup script**: paste `setup.sh`. It installs dependencies and the Playwright browser; it never fails the session.
2. **Network secret** (after the environment exists): the Vercel bypass for `*.vercel.app`, header `x-vercel-protection-bypass`, no prefix.
3. **Network**: Custom, with the domains listed at the top of `setup.sh`.
4. **Connectors**: Figma on for environments that run the ux agent; off everywhere else to keep the tool list small.
5. **QA environment** (only where `/qa-release` runs): the three variables the repo's profile names under `qa` (`qa.baseUrlEnv`, `qa.emailEnv` and `qa.passwordEnv`: the staging site URL, the QA account email and its password; setup-guides `qa-agent.md` walks through them), kept in the environment and never in the repo; network access to the staging host, the auth provider's front-end host for the instance staging uses (for Clerk, its Frontend API URL; sign-in loads from it) and the app's own subresource origins such as its image CDN, beyond the GitHub API and the Playwright browser download; no other site. The `qa` agent publishes its screenshots as a private Artifact page, so the artifact tool must be on.

The environment cache refreshes about weekly; edit the setup script (any change) to force a rebuild sooner.

## Limits to design around

- **GitHub goes through a proxy that rejects GraphQL.** `gh issue` and `gh pr` subcommands 403 in the cloud; the seams skill's GitHub tables use REST for that reason, and every agent names an operation of that skill instead of a command. The proxy also serves only the repositories attached to the session.
- **GitHub Projects need the `bht-project-sync.yml` relay in the cloud.** With GraphQL blocked, a cloud session places issues in a Project by dispatching that workflow once per batch, which uses `BHT_PROJECT_TOKEN` and an Actions run. Owners who don't want that cost can run planning from Claude Code on their own computer, where the Project tools use GraphQL directly with the owner's `gh`. A cloud session can't hand those steps to a local session automatically.

- A foreground command may run 10 minutes, then up to 30 more in the background. Shard e2e suites that run longer.
- Routines fire on a schedule (minimum one hour), on pull requests and on releases, not on issue events. Issue steps run from an hourly routine that lists labeled issues and calls `work-issue`, or when you run it yourself.
- Usage is spent while the agent reads output. Filter test output to failures (the hook does this) and keep the full e2e run to once a night.

## Routines to create (phase 3)

| Routine | Trigger | Prompt in one line |
| --- | --- | --- |
| Issue pickup | hourly | List open issues labeled needs-design, needs-contract, ready, design-approved, contract-approved, in-review that have no agent handoff since their last label change, and in-progress ones with a pushed branch, no open PR and no push for an hour (built, not yet reviewed); run `/bht-team:work-issue <n>` on each, at most three per run. |
| PR review | pull_request.opened and pull_request.ready_for_review, for PRs the team did not open (a PR `/bht-team:work-issue` opens was reviewed as a draft first and already carries its verdict: skip a head whose reviewer marker is current) | Run the review step of `/bht-team:work-issue` on the PR (round 1: `bht-team:security-reviewer` on high-risk PRs beside `bht-team:reviewer`, report only, with the second opinion asked first; then at most two fix rounds, each re-checked by `bht-team:re-reviewer` (and, first, by `bht-team:security-reviewer` on a high-risk PR when the fix touches what its report named, its report given to the re-reviewer), then publish: one review holding both); then, once that review is clean and only when the PR touches what e2e covers (`/work-issue`, `e2e.md`), `bht-team:e2e-runner` runs it against a preview the owner deployed, when the repo has one and the address is given. |
| Nightly e2e | daily 03:00 | Full Playwright suite against a non-production target (the `dev` deployment or the repo's e2e environment; `main` is production and is never a target, the suite seeds and wipes data); report failures only. |
| Backlog triage | daily 06:00 | `/bht-team:status`; post the "waiting on you" list as a comment on the tracking issue. |
