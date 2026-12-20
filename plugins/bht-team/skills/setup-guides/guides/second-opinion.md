# Second opinion (an outside reviewer)

## What it is

On pull requests that warrant it, the reviewer can ask one outside tool for a second opinion and judge what it finds. The repo's profile (`.claude/bht-profile.json`) names the tool in `secondOpinion`: `none` (the default), `codex`, `copilot`, or a command the repo names. You pick it. Nobody picks it for you, and naming a tool in the profile on the base branch is the permission to send it the diff.

## Why you need it

A second reader catches what the first misses, and a different model misses different things. It also sends your diff to another company, so it stays off until you choose a tool, and each choice has a price you should see first.

## Steps

**A. Pick one, knowing what it sends where**

1. Before any tool is asked, three checks run: a scan for secret-looking strings, a check for sensitive paths (`.env*`, keys, SQL dumps, seeds, fixtures) and a size limit. A secret-looking string or a diff too large stops everything. A sensitive path is left out and the rest is sent by Codex (host or container) and by a command; Copilot, which reads the whole pull request on GitHub, is not asked at all. The review says why.
   - **`none`:** nothing leaves.
   - **`codex`:** the diff (without lockfiles, build output, binaries and sensitive paths) and the pull request's files at its head, to OpenAI. Needs the extras plugin and the Codex CLI, signed in.
   - **`copilot`:** nothing new. The reviewer asks GitHub to review the pull request with Copilot, and the diff is already on GitHub. The checks above decide only whether Copilot is asked, and cannot take the diff back off GitHub. Needs Copilot code review enabled for your repo or account.
   - **A command:** whatever that program does with the diff. Needs the extras plugin.
2. With health data, naming the tool is not enough: first record an agreement (a BAA) that covers it in a row of the vendor table in `.claude/bht-compliance.md` that names the tool: `Copilot` for Copilot, `OpenAI` or `Codex` for Codex. A command needs `"vendor"` in `secondOpinion` (the vendor's exact name, as written in that row); without it the command is refused with health data.

**B. Codex: what it can read, and the container**

3. Run directly, Codex can read any file the account that runs it can read, not just the exported diff: its `--sandbox read-only` stops writes, not reads.
4. The container limits that. Codex runs in Docker and can read only two things: the export (the diff, the pull request's files without secrets or data, and a schema file), mounted read-only, and Codex's own sign-in file (`auth.json` in `~/.codex`, or in `CODEX_HOME`), mounted read-only. It has no Docker socket, no added privileges, runs as your user (never root), drops every capability, and has a read-only root file system and a memory-only home.
5. Codex's own sandbox stays on inside it (`--sandbox read-only`), so a command the model runs can write nothing and cannot reach the network, while Codex itself still reaches OpenAI. To start that sandbox the container runs with Docker's syscall filter off (`seccomp=unconfined`); no capability is added. Two things remain true: the sign-in file is readable inside (the output check refuses to print any string from it, and a model-run command cannot send it out), and on a Linux host that restricts user namespaces (AppArmor) the sandbox may not start, in which case model commands fail and nothing runs unsandboxed. Checked on Docker Desktop for Mac only.
6. It needs Docker installed and running. Install Docker Desktop from https://www.docker.com/products/docker-desktop/ and open it. With the container chosen and Docker missing or stopped, nothing is sent and the review says Docker is needed: Codex is never run outside the container instead, and the Codex GitHub App is not used as a fallback either. Without the container, Codex runs with the read access above.
7. Build the image once. This fetches from Docker Hub (`registry-1.docker.io`, `auth.docker.io`, `production.cloudflare.docker.com`), the Debian package mirror (`deb.debian.org`, for the system's certificates) and npm (`registry.npmjs.org`). The Dockerfile goes in on standard input, so none of your folders is sent to the build. This is the exact text, and the exact command:
   ```
   docker build --tag bht-codex-review:0.172.0 -
   ```
   The Dockerfile:
   ```
   FROM node:22-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e
   RUN apt-get update \
       && apt-get install -y --no-install-recommends ca-certificates \
       && rm -rf /var/lib/apt/lists/* \
       && npm install --global --ignore-scripts --no-audit --no-fund @openai/codex@0.172.0 \
       && npm cache clean --force
   ENV CODEX_HOME=/codex-home HOME=/codex-home
   ENTRYPOINT ["codex"]
   ```
   What is pinned: the base image by its digest, and the Codex version. What is not: the Debian packages (the newest `ca-certificates` at build time) and the packages Codex depends on (npm picks the newest that fit, with no lockfile). Each run uses the built image by its ID and never pulls. The extras plugin's `codex-review.sh --build-image` runs exactly that command and prints it first. Run it only when you agree.
8. Set `"secondOpinion": { "tool": "codex", "container": true }` in the profile. Codex's sign-in must not expire during the run: the container cannot refresh it, and a refresh there would use up the refresh token your computer holds. The script reads the expiry of the sign-in's access token (never printing it) and refuses when it is earlier than now plus the time limit plus ten minutes. An API-key sign-in has no expiry. Only when the expiry cannot be read does it use the sign-in's age (more than 8 days is stale). These rules are from Codex 0.172.0. To get a fresh sign-in run `codex login` on your computer; that is the one command we can say gives a new token, and we did not check whether an ordinary Codex run on your computer refreshes it sooner.
9. Time limits: `CODEX_TIMEOUT` (seconds, default 540) is how long Codex may run, and `SECOND_OPINION_TIMEOUT` is the same for a command. The review tool that runs the script gives it 650 seconds in all, so a larger value is cut off. In the container two Docker checks of up to 60 seconds each come first, so the Codex run is held to 500 seconds there.

**C. Copilot**

10. Make sure Copilot code review is on for the repo or account (https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/copilot-code-review). Set `"secondOpinion": { "tool": "copilot" }`. The reviewer requests the review on the pull request through GitHub (GitHub's documented `copilot-code-review` request) and reads it. With the container chosen for Codex there is no Copilot fallback. If GitHub refuses, the review says so and nothing else is tried.

**D. A command the repo names**

11. Set `"secondOpinion": { "tool": "command", "command": ["my-reviewer", "--json"], "vendor": "Acme" }`: a list, never one string (`vendor` is needed only with health data). The extras plugin adds one argument, the path of a folder holding `diff.patch`, `prompt.txt` and `tree/`, and reads what the program prints. It runs with a time limit (`SECOND_OPINION_TIMEOUT`), only from the profile on the repo's base branch (never a pull request's branch), as a program found in an absolute folder of your PATH outside the repo, and with a minimal environment: PATH, HOME, language settings and a temporary folder, never your GitHub token (add names with `SECOND_OPINION_COMMAND_ENV`).
12. It runs only when you allow that exact command for that repo. The first time, the review prints the command and the exact value to set. Set `SECOND_OPINION_COMMAND_ALLOWED` to `<owner>/<repo>=<sha256 of the command list as JSON>` (several, comma-separated) in your own environment, where you start Claude Code, never in a repo file. Why: a repo file can be changed by anyone who can open a pull request, so a switch there would let a pull request choose what runs on your computer; and the value covers the command, so changing the command asks you again.

## Check it worked

Open a draft pull request that changes a few lines in a risky area (the reviewer's section 6 lists them) and ask for a review. The Second opinion line of the report names the tool and says it ran, or why it did not.

## Common errors

- **`skipped: Docker is needed`:** the container is chosen and Docker is not installed or not running. Start Docker, or set `container` to `false`. Nothing was sent.
- **`skipped: the container image bht-codex-review:0.172.0 is not built`:** do step 7.
- **`skipped: Codex's sign-in expires within N minutes`** (or has no readable expiry and is about 8 days old): run `codex login` on your computer, then ask again.
- **`skipped: Copilot could not be asked`:** Copilot code review is not enabled for the repo or account, or the premium requests are used up. Do step 10.
- **`skipped: ... has not allowed this command for this repo`:** only you can allow a program to run on your computer. Copy the `export SECOND_OPINION_COMMAND_ALLOWED=...` line the review printed into your own environment (step 12).
- **`skipped: secret-like string in the diff`:** a line looks like a secret. Remove it from the diff and rotate it if it was real.
- **`skipped: the output holds a secret-looking string` / `a string of Codex's sign-in file`:** the tool's reply was not shown, because it held something that looks like a secret.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
