# Second opinion (an outside reviewer)

## What it is

On pull requests that warrant it, the reviewer can ask one outside tool for a second opinion and judge what it finds. The repo's profile (`.claude/bht-profile.json`) names the tool in `secondOpinion`: `none` (the default), `codex`, `copilot`, or a command the repo names. You pick it. Nobody picks it for you, and naming a tool in the profile on the base branch is the permission to send it the diff.

## Why you need it

A second reader catches what the first misses, and a different model misses different things. It also sends your diff to another company, so it stays off until you choose a tool, and each choice has a price you should see first.

## Steps

**A. Pick one, knowing what it sends where**

1. Before any tool is asked, three checks run: a scan for secret-looking strings, a refusal of sensitive paths (`.env*`, keys, SQL dumps, seeds, fixtures) and a size limit. If one fails, nothing is sent and the review says why.
   - **`none`:** nothing leaves.
   - **`codex`:** the diff (without lockfiles, build output, binaries and sensitive paths) and the pull request's files at its head, to OpenAI. Needs the extras plugin and the Codex CLI, signed in.
   - **`copilot`:** nothing new. The reviewer asks GitHub to review the pull request with Copilot, and the diff is already on GitHub. The checks above decide only whether Copilot is asked, and cannot take the diff back off GitHub. Needs Copilot code review enabled for your repo or account.
   - **A command:** whatever that program does with the diff. Needs the extras plugin.
2. With health data, naming the tool is not enough: first record an agreement (a BAA) that covers it in its row of the vendor table in `.claude/bht-compliance.md`.

**B. Codex: what it can read, and the container**

3. Codex's `--sandbox read-only` stops writes, not reads. Run directly, Codex can read any file the account that runs it can read, not just the exported diff.
4. The container fixes that. Codex runs in Docker and can read only two things: the export (the diff, the pull request's files without secrets or data, and a schema file), mounted read-only, and Codex's own sign-in file (`auth.json` in `~/.codex`, or in `CODEX_HOME`), mounted read-only. Nothing else of your computer or the repo is in it. It also has no Docker socket, no extra privileges, runs as your user (never root), drops every capability, has a read-only root file system and a memory-only home, and has network access, because Codex has to reach OpenAI. Codex's own sandbox is off inside it, because it cannot start without the capabilities the container drops; the container is the sandbox. Be aware that a hostile pull request could try to make Codex send the sign-in file out over that network: that is the one thing the container cannot prevent, so the container is a limit on what Codex reads, not a guarantee.
5. It needs Docker installed and running. Install Docker Desktop from https://www.docker.com/products/docker-desktop/ and open it. With the container chosen and Docker missing or stopped, nothing is sent and the review says Docker is needed: Codex is never run outside the container instead. Without the container, Codex runs with the read access above.
6. Build the image once. It starts from a Node image pinned by its digest and installs Codex at a pinned version; this fetches from Docker Hub (`registry-1.docker.io`), the Debian package mirror (`deb.debian.org`, for the system's certificates) and npm (`registry.npmjs.org`). The Dockerfile goes in on standard input, so none of your folders is sent to the build. This is the exact text, and the exact command:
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
   The extras plugin's `codex-review.sh --build-image` runs exactly that command and prints it first. Run it only when you agree.
7. Set `"secondOpinion": { "tool": "codex", "container": true }` in the profile. Codex's sign-in must be less than 6 days old: the container cannot refresh it, so run Codex once on your computer when it has gone stale.

**C. Copilot**

8. Make sure Copilot code review is on for the repo or account (https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/copilot-code-review). Set `"secondOpinion": { "tool": "copilot" }`. The reviewer requests the review on the pull request through GitHub and reads it. If GitHub refuses, the review says so and nothing else is tried.

**D. A command the repo names**

9. Set `"secondOpinion": { "tool": "command", "command": ["my-reviewer", "--json"] }`: a list, never one string. The extras plugin adds one argument, the path of a folder holding `diff.patch`, `prompt.txt` and `tree/`, and reads what the program prints. It runs only on a computer where you set `SECOND_OPINION_COMMAND_ALLOWED=1`, with a time limit (`SECOND_OPINION_TIMEOUT`, default 540 seconds), and only from the profile on the base branch, never from a pull request's branch.

## Check it worked

Open a draft pull request that changes a few lines in a risky area (the reviewer's section 6 lists them) and ask for a review. The Second opinion line of the report names the tool and says it ran, or why it did not.

## Common errors

- **`skipped: Docker is needed`:** the container is chosen and Docker is not installed or not running. Start Docker, or set `container` to `false`. Nothing was sent.
- **`skipped: the container image bht-codex-review:0.172.0 is not built`:** do step 6.
- **`skipped: Codex's sign-in is more than 6 days old`:** run `codex` once on your computer, then ask again.
- **`skipped: Copilot could not be asked`:** Copilot code review is not enabled for the repo or account, or the premium requests are used up. Do step 8.
- **`skipped: ... SECOND_OPINION_COMMAND_ALLOWED=1 is not set`:** only you can allow a program to run on your computer. Set the variable where you start Claude Code.
- **`skipped: secret-like string in the diff`:** a line looks like a secret. Remove it from the diff and rotate it if it was real.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
