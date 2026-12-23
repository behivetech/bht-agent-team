---
name: setup-guides
description: Hand-held guides for every step only the repo owner can do - GitHub sign-in, scopes, secrets and the project token; environment variables and where each copy goes; the Claude Code cloud environment; installing Claude Code locally; Claude in Chrome; Clerk; Neon; Figma; the release train's branches and rulesets; Vercel hosting; npm publishing; updating to a newer release; the QA agent; the second-opinion tool and its Docker container; the free security scanners; a separate account for the closing review. Each guide is written for a reader who may not be technical. Load it whenever an agent, setup-project or the installer needs the owner to create an account, a token, a secret, a variable or a setting, and open only the guide that step needs.
---

# Setup guides

Some steps only the owner can do: sign in, create a token, paste a secret, change a setting. A one-line instruction ("set `CLERK_SECRET_KEY`") leaves a non-technical owner stuck. When a step needs the owner, open the matching guide below and walk them through it instead.

## How to use a guide

1. Find the guide for the step in the table. Read only that file; the others stay closed.
2. Tell the owner in one line what the step is for, then give them the guide's steps. Quote the steps as written, numbered, so they can follow along; leave out the parts that don't apply to their setup (say which and why).
3. Wait for them to say it's done, then run the guide's "Check it worked" yourself where you can (a command, an API call), or ask them to.
4. When the check fails, look in "Common errors" first. If nothing there fits, say what you saw and end with the guide's closing line.

Rules that hold in every guide:

- **Secrets by name only.** Name the secret or variable; never ask the owner to paste its value into the chat, and never write a value into a file, an issue, a PR, a comment or a log. When a value has to go somewhere, the guide says where the owner pastes it themselves (a GitHub settings page, `gh secret set`, a `.env.*.local` file, a dashboard).
- **Sign-ins and two-factor are always the owner's.** An agent never types a password or a code.
- **No personal names.** Help comes from BEhive Tech, through the closing line.

## The guides

To see which of these a repo still needs, run `/bht-team:welcome`: its setup screen reads the repo's profile and says which steps are on and which are skipped.

| Step the owner has to do | Guide |
| --- | --- |
| Sign `gh` in to GitHub; add the `repo` or `project` scope; create a repo secret or an environment; create `BHT_PROJECT_TOKEN`; create a GitHub Project | [guides/github.md](guides/github.md) |
| Use pm, BEhive Tech's project-management app, as the tracker: pick the brand, make a project and a personal access token, keep the token locally and in a cloud environment, check it works | [guides/pm.md](guides/pm.md) |
| Add, change or copy an environment variable or a secret, locally or anywhere else it has to live | [guides/environment-variables.md](guides/environment-variables.md) |
| Set up a Claude Code cloud environment: setup script, network allowlist, variables | [guides/cloud-environment.md](guides/cloud-environment.md) |
| Install Claude Code on their own computer (desktop app, VS Code extension or CLI) and add the team | [guides/local-claude.md](guides/local-claude.md) |
| Install git, Node and the repo's package manager, which the agents need to branch, install, test and build | [guides/dev-tools.md](guides/dev-tools.md) |
| Install and connect Claude in Chrome, for steps that only exist on a website | [guides/claude-in-chrome.md](guides/claude-in-chrome.md) |
| Create a Clerk application and its keys | [guides/clerk.md](guides/clerk.md) |
| Create a Neon database and its connection strings | [guides/neon.md](guides/neon.md) |
| Connect Figma for the design step and create the design file | [guides/figma.md](guides/figma.md) |
| Publish packages to npm: the account and two-factor, a scope, the first publish, trusted publishers on every package (a script or Claude in Chrome), provenance, changesets, the 9-per-batch rule, locking the release workflow to a GitHub environment | [the npm-publishing skill](../npm-publishing/SKILL.md) |
| Set up the release train: create `dev` and `staging`, make `dev` the default branch, allow squash and merge commits, protect `main`, `staging` and `dev` with rulesets (or `main` only) | [guides/release-train.md](guides/release-train.md) |
| Host the app on Vercel with no automatic builds or pull request checks: the account, `vercel link`, `vercel.json`, PR comments off, deploy scripts and the optional dispatch-only Deploy workflow, `vercel env` | [guides/vercel.md](guides/vercel.md) |
| Set up the QA agent: release branches, the staging address, a dedicated QA account, the QA notes, the QA labels, cloud variables and allowed hosts | [guides/qa-agent.md](guides/qa-agent.md) |
| Choose the second-opinion tool (none, Codex, Copilot or a command), run Codex in a Docker container that sees only the export, build its image | [guides/second-opinion.md](guides/second-opinion.md) |
| Post the closing review from a separate GitHub App or bot account, and what keeps it from being forged | [guides/review-identity.md](guides/review-identity.md) |
| Choose and turn on the free security scanners the reviewers read (Dependabot alerts, secret scanning, CodeQL on a public repo; gitleaks and Semgrep on a private one; zizmor for workflow files), and name them in the profile | [guides/scanners.md](guides/scanners.md) |
| Update the agent team to a newer release, including a repo's own copy and its setup | [guides/updating.md](guides/updating.md) |

A new guide goes in `guides/` in the same format; add it to this table.

## Writing a new guide

Every guide is one file in `guides/`, written for someone who may never have opened a terminal. Its sections come in this order, each as a `##` heading with exactly these words:

1. `## What it is`: one or two sentences, no jargon left unexplained.
2. `## Why you need it`: what breaks or stays impossible without it, in this team's terms.
3. `## Steps`: numbered and exact. Which page (its full https address), which button (its label in bold), what to type or paste where. One action per step. Commands go in a code block of their own.
4. `## Check it worked`: one thing to run or look at, and what they should see.
5. `## Common errors`: the message they will actually see, in bold, then what it means and the fix.

The file's last line is this, verbatim, on a line of its own:

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*

Keep each guide to what one sitting needs. A guide that runs past about 120 lines is two guides. The repo's `tests/test_scripts.py` checks the headings, their order and the closing line.
