# The team and the flow

The agents, how an issue moves from a plan to a merged pull request, and the skills behind them. The repository's README (`README.md`) is the short version.

## The agents

| Agent | Model | Job |
| --- | --- | --- |
| `bht-team:pm` | Opus | Breaks plans into Epics, Features, Stories and Tasks (issue types plus sub-issues), places them in the project the repo's CLAUDE.md `## Projects` section assigns and the phase milestone, pushes back on a plan's shape, and audits the planning. Proposes before it creates; no file edits. |
| `bht-team:ux` | Opus | Opt-in: runs only when the profile says the agent designs (`design.by: agent`; setup-project asks). Designs each feature in Figma from the issue, in the file `design.file` names, or the one entry of `design.files` that covers the issue (variables, modes, instances only; the `figma-design-system` skill); posts frames for approval. It builds from the `@behivetech` Figma library when `design.library` records one, and has a setup mode, run without an issue, that seeds the file: variables (from a committed theme export, `design.theme`), styles, the app's base kit and an audit. With `design.by: supplied` the repo's design team supplies each design as a link on the issue, and with `design: none` there is no design gate. No file edits. |
| `bht-team:frontend` | Sonnet | Builds the approved design (the ux agent's frames, or the design the design team supplied) on the approved contract; pushes the branch and returns the PR body. |
| `bht-team:backend` | Sonnet | Contract mode: schema, API, auth as a draft PR. Build mode: implements it, pushes the branch and returns the PR body. |
| `bht-team:reviewer` | Opus | Reviews the first pushed head against the spec, frames, contract and standards, asks for the second opinion at the start of that round so every finding arrives together, verifies what the other reviewers found, groups it by root cause, and posts the one review when the verdict is clean. Also reviews the plan before a build that touches auth, secrets or CI. Read-only. |
| `bht-team:security-reviewer` | Opus | Security-only pass on high-risk changes with this team's threat model, in round 1 and again on a fix round that touches what it reported, each finding marked real or theoretical; returns findings to the reviewer. Read-only. |
| `bht-team:re-reviewer` | Sonnet | Re-checks one fix round from the fix commits and the earlier report: whether each root cause is closed everywhere and whether the fix itself is sound. Read-only. |
| `bht-team:test-runner` | Haiku | Unit tests, lint, types, with the commands the repo's profile names; returns only failures. |
| `bht-team:e2e-runner` | Haiku | Opt-in: runs only when the profile has an `e2e` step. Playwright (or the tool `e2e.tool` names) locally (preferred) or against a preview it is given (it never deploys); returns only failures. |
| `bht-team:qa` | Sonnet | Opt-in: runs only when the profile has a `qa` step (setup-project asks). Checks the release PR (`branches.staging` into `branches.production` in the profile) in a real browser against the shipped issues' acceptance criteria and the app's QA notes, running only the smoke steps the release needs when the notes say which ("Which steps a release needs"); posts the QA report and sets `qa-passed` or `qa-failed`. Never merges. |

### Model and effort

Each agent's file names the model and the effort it runs at. These are the defaults, with the reason for each. The reviewing agents were measured in a run of four pull requests (two low-risk, two high-risk), recorded on issue #55 of this repository; each run used between about 80,000 and 350,000 tokens. The other agents were not part of that run, and their line says so.

| Agent | Model | Effort | Why |
| --- | --- | --- | --- |
| `pm` | Opus | high | Not measured. It runs a few times per plan, and a wrong breakdown costs every issue under it. |
| `ux` | Opus | high | Not measured. It runs once per feature, and the build and the review both follow its frames. |
| `frontend` | Sonnet | medium | Not measured. It writes the most output of any agent, and the review catches what it misses. |
| `backend` | Sonnet | medium | Not measured. The same reason as `frontend`; its contract is approved by a person first. |
| `reviewer` | Opus | medium | Measured: one run per pull request, and its verdict gates the merge. Its findings held through every later check in the run. |
| `security-reviewer` | Opus | high | Measured: on the two high-risk pull requests it found real gaps on heads the re-check had passed, seven in all. Nothing cheaper is tried where a miss is a merged hole. |
| `re-reviewer` | Sonnet | medium | Measured: it ran more often than any other reviewer (8 of 18 review runs) and closed every low-risk fix round correctly, so the cheaper model pays here. It missed security gaps on high-risk fix rounds, which is a matter of who checks those rounds, not of its model: the security-reviewer now re-checks those rounds (issue #90). |
| `test-runner` | Haiku | low | Not measured. It runs commands and returns the failures; nothing in it is a judgement. |
| `e2e-runner` | Haiku | low | Not measured. The same reason as `test-runner`. |
| `qa` | Sonnet | medium | Not measured. It follows written criteria in a browser, once per release. |

Which model your own session runs on, and how many sessions run at once, are yours to set: they depend on your plan and are not part of the plugin.

Each agent keeps its own memory at `~/.claude/agent-memory/<agent>/MEMORY.md`, shared across repos. Tell an agent "save that to your memory" after a correction. Once in a while, skim each file and delete the lines that no longer hold; a lesson your whole team should follow belongs in your repo's `CLAUDE.md`, where every agent reads it.

## The flow

GitHub issues are the handoff. Each agent reads the issue and does one step; a design or contract step ends with a comment (Done, Decisions, Open questions, Next label) and a label move. A build is reviewed before anyone is asked to look at it: the builders push the branch and return to `/work-issue`, which opens the pull request as a draft and then runs one review round on that head with every opinion in it at once (the reviewer, the security-reviewer on high-risk changes, and Codex's second opinion, asked first so it runs alongside). Findings come back grouped by root cause, a fix round fixes the cause rather than the cases listed, a fresh `re-reviewer` checks the fix (and, on a high-risk change, the security-reviewer re-checks a fix round that touches what it reported), and two fix rounds is the cap: after that the should-fix items go to one follow-up issue and an open must-fix stops the run and asks you. Nothing is posted during the rounds; the clean report is posted to the draft PR as its one review, the PR is marked ready, and one handoff comment goes on the issue. After that the posted verdict stands. The design does not change once a review round has started: a suggestion that would change it becomes a follow-up issue, and work that touches auth, secrets or CI gets a short plan review before any code exists instead. A second review on the PR happens only when it is worth it (CI fails and the fix is more than trivial, you ask for changes, or the PR is high-risk), and then follows the same pattern: private rounds, one updated verdict. CI runs only on PRs, so its first result comes after the review; the local hooks have already run lint, tests and type checks before each push. Branches start from the repo's base branch (`branches.base` in `.claude/bht-profile.json`, else the repository's default branch) and PRs target it. When QA is on, a release PR (for example `staging` into `main`) goes `qa-review` ──qa──▶ `qa-passed` or `qa-failed`, and you decide and merge.

Five steps are optional, and each runs only when the profile names a tool for it: the design step (`design`: the ux agent, a design your own team supplies as a link on the issue, or `none`), the second opinion (`secondOpinion`), end-to-end tests (`e2e`), QA (`qa`) and hosting (`hosting`). A step set to `none` is skipped with one line that says so, and nothing waits for it: with `design: none` no issue gets `needs-design` and work goes straight to the build, with `e2e: none` the pull request opens without an end-to-end run, and with `qa` or `hosting` set to `none` `/bht-team:qa-release` reports that step as skipped.

```
needs-design ──ux──▶ design-review ──you: design-approved──┐
                                                          ├─▶ backend build ─▶ frontend build ─▶ draft PR ─▶ review round 1 + up to 2 fix rounds ─▶ PR ready: in-review ─▶ CI + e2e ─▶ you merge
needs-contract ──backend──▶ contract-review ──you: contract-approved──┘
```

Skills you run:

- `/bht-team:plan-epic <epic idea or plan doc>`: plan one Epic, or every Epic in a plan doc, as a typed tree (Epic, Feature, Story, Task) across the projects the repo's CLAUDE.md `## Projects` section maps, with phases as milestones; outline first, create on your yes. Large plans go to the `pm` agent.
- `/bht-team:audit-planning <epic|milestone|project>`: audit the planning's types, sizes, parents, phases and placement; fix on your yes.
- `/bht-team:plan-feature <idea>`: interview, explore, propose a Feature and its Stories, create on your yes.
- `/bht-team:refine-issue <n>`: turn a thin issue into the full format.
- `/bht-team:work-issue <n>`: drive an issue through design or contract, build, review and fixes until it reaches one of your gates (approval, or a reviewed PR to merge); `--step` does one step only.
- `/bht-team:qa-release <pr>`: run the `qa` agent on the release PR; one report per PR head. It reads `qa` and `hosting` from the profile: with either set to `none` it reports that step as skipped in one line (`QA skipped: the profile names no QA step`, `deploy skipped: the profile names no host`) and says how to turn it on.
- `/bht-team:status`: what is waiting on you, waiting on QA, ready, blocked, stale; epic progress.
- `/bht-team:welcome`: the welcome walkthrough again, including what this repo has set up and what it skips, read from its profile.

For every step only the owner can do (signing `gh` in, a token, a secret, an environment variable, the cloud environment, installing Claude Code, Claude in Chrome, Clerk, Neon), the agents open a guide from `setup-guides` (`/bht-team:setup-guides`) instead of a one-line instruction. Each guide says what the thing is, why it's needed, the exact steps, how to check it worked and what the common errors mean, written for someone who isn't technical.

Skills the agents carry: `issue-spec` (the format and the status flow, and how every agent reads the profile: the optional steps, and the rule groups of the house style a repo can turn off), `seams` (the tracker and code-host operations every agent names instead of a command, with GitHub built in through `gh`, a connector or the extras plugin's server), `planning-breakdown` (the four issue types and SAFe-derived sizing, sub-issue links, GitHub Projects mapped in the repo's CLAUDE.md `## Projects`, phases as milestones), `coding-standards` (including generators first: scaffold through the repo's generators, never by hand or from a copy), `frontend-standards` and `backend-architecture` (these three are the house style, on by default: every rule gives its reason and names its rule group, `styling`, `atomicLevels`, `codeShape`, `backendLayout` or `darkFirst`, which a repo can turn off in its profile; accessibility, security, personal data and the other rules that are not style hold in every repo and are marked so), `pii-compliance` (every repo, every PR), `hipaa-compliance` (only where the repo or issue names health data), `ci-cd-standards` (defaults a repo can turn off in its profile, each with cost as its reason: a usage budget with nothing on every push, drafts skip CI, timeouts and cancelling concurrency, no automatic deploys; each check once, only on what changed: turbo `--affected`, task inputs, transit nodes, e2e timing, batched pushes, one toolchain pin) and `security-standards` (OWASP ASVS and Top 10, CWE Top 25, CERT, threat modeling, Scorecard and SLSA, post-quantum transport) and `performance-standards` (a page loads only what it renders, every iframe counts as a whole app, mobile WebKit is the bar, budgets in CI; a default a repo can turn off on request, each rule with its reason) and `review-lessons` (the defects second opinions caught after us), plus `nextjs` (the App Router, server and client components, caching, proxy, metadata, fonts and images, env vars and deploys, for Next.js 16) and `turborepo` (workspaces, tasks, inputs and outputs, `--affected` and filters, caching, transit nodes), each loaded only in a repo that uses it, and `npm-publishing` (scopes, two-factor, trusted publishing and its 2-day first-publish window, provenance, changesets, at most 9 packages per batch 10m20s apart, with `plugins/bht-team-extras/scripts/npm-publish-batches.sh` and `plugins/bht-team-extras/scripts/npm-trust-all.sh`).
