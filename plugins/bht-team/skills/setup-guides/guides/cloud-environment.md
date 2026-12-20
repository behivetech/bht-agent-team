# The Claude Code cloud environment

## What it is

Claude Code can run in the cloud instead of on your computer: on claude.ai/code, in the Claude app, or on a schedule (routines). Each cloud session starts a fresh machine, copies your repo onto it and works there. An **environment** is the recipe for that machine: a setup script that installs your project, which websites it may reach, and the variables it gets.

## Why you need it

Cloud sessions let the agents keep working while your computer is off, and let you start work from your phone. Without a set-up environment, every session spends its first minutes installing, can't reach the sites your tests need, and has none of the variables your app reads.

## Steps

1. **Put the team in the repo.** Cloud sessions don't load plugins from your computer, so the repo carries its own copy. The optional extras plugin (`bht-team-extras`) makes that copy; its README, in the agent team's repository (https://github.com/behivetech/bht-agent-team, folder `plugins/bht-team-extras`), says how under "A copy of the team in the repo, for cloud sessions", including which way carries the tool server that placing issues in a GitHub Project from the cloud needs. Commit and push the new `.claude/` files, and make the copy again after each update.
2. **Connect GitHub.** Open https://claude.ai/code and sign in. When it asks, install the Claude GitHub app on your account or organization and give it access to this repo.
3. **Open the environment settings.** Next to the repository picker, open the environment menu and choose to add an environment (or open the settings of the one you have). The labels can move as the app changes; look for **Environment** near where you pick the repo.
4. **Name it** after what it's for, for example `web app` or `qa`.
5. **Setup script:** paste the contents of the extras plugin's `plugins/bht-team-extras/cloud/setup.sh` from the agent team's repository (https://github.com/behivetech/bht-agent-team). It installs your dependencies from the lockfile, with the package manager your repo profile names (pnpm, npm, yarn or bun), and the Playwright browser, and never fails the session.
6. **Network access:** choose **Custom** and add the domains listed at the top of the extras plugin's `cloud/setup.sh`, one per line. Add only sites your sessions really need; each one is a place a session can send data.
7. **Environment variables:** add the names the agent listed, one per line as `NAME=value`. Use test or preview values, not production ones, unless the step says otherwise. Values here are visible to anyone who can edit the environment.
8. **Save.** The first session builds the machine and caches it; later sessions start fast. The cache refreshes about weekly; any edit to the setup script forces a rebuild.
9. Only where the step asks: turn on the **Figma** connector for environments that run the design agent, and turn connectors off elsewhere to keep sessions lean.

## Check it worked

Start a cloud session on the repo with this environment and ask: "run my package manager with `--version`, list `.claude/agents`, and tell me which of these variables are set: <names>". You should see a version number, the agent files, and every name reported as set (Claude should report names only, never values).

## Common errors

- **`GitHub GraphQL is not available` (a 403):** normal in the cloud. The agents switch to GitHub's REST API by themselves. If one stops at this error instead, point it at the seams skill's `github.md`: its tables already use REST.
- **`Failed to fetch ... from Google Fonts`** or another download error during a build: that site isn't in the network allowlist. Add it (step 6).
- **The agents or `/work-issue` don't exist in the session:** the repo has no copy of the team, or it isn't pushed to the branch the session opened. Do step 1.
- **The setup script seems to be ignored:** the cached machine predates your edit. Change anything in the script and save to force a rebuild.
- **The repo isn't in the picker:** the Claude GitHub app doesn't have access to it. Add the repo in the app's settings on GitHub (**Settings** → **Applications** → **Claude** → **Configure**).

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
