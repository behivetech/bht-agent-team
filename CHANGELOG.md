# Changelog

What changed in each release of the BEhive Tech agent team, in plain words, and whether you need to do anything afterwards. Newest first.

To update: `npx @behivetech/agent-team@latest update`. It shows the entries below that are new to you before it changes anything.

## 1.1.0

- **Nothing left behind:** a change now counts as done only when what it replaced is removed, everything that describes it is updated, and the setup it needs outside the repo is accounted for. The reviewer searches for leftovers on every pull request (old code, scripts, workflows, settings and variables still in place; docs and agent instructions that still describe the old way; a "later" with no reason and no tracking issue; tests of what was removed) and none of them can pass review. The builders clear them before review, and each pull request says what was removed and what is left under **Removed / Left behind**.

**After updating:** nothing to do. Expect pull requests to carry a short "Removed / Left behind" section, and reviews to hold a pull request until its leftovers are gone.

## 1.0.0

The first public release.

- **The team:** nine agents (planning, design, frontend, backend, review, security review, tests, end-to-end tests and QA) that work through GitHub issues, with you approving at the gates.
- **One-command install:** `npx @behivetech/agent-team init` checks your computer, explains each setup question before asking it, installs the plugin and sets up your repo.
- **A first-session welcome** that explains the team, the standards behind it and what to try first. `/bht-team:welcome` shows it again.
- **Setup guides** written for people who aren't technical, for every step only you can do: GitHub, environment variables, Claude Code on your computer and in the cloud, Vercel, the release train, Figma, the QA agent, npm publishing and updating.
- **Budget-safe by default:** nothing builds, deploys or runs checks on every push. Deploys happen when you ask, and the release train keeps the heavy checks to once per release.
- **Updates on your terms:** releases are versioned. Once a day, a session tells you in one line when a newer one exists; nothing updates on its own.

**After updating:** nothing to do. This is the first versioned release; installs from before it move to 1.0.0 the first time they update.
