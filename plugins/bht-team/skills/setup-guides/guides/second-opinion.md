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

3. Run directly, Codex can read any file the account that runs it can read, not just the exported diff (`~/.ssh`, the `gh` sign-in, other repos, its own sign-in file): its `--sandbox read-only` stops writes, not reads. Its own answer is a channel a hostile diff can try to use to carry what it read out.
4. The container limits that. Codex runs in Docker and can read only two things: the export (the diff, the pull request's files without secrets or data, and a schema file), mounted read-only, and Codex's own sign-in file (`auth.json` in `~/.codex`, or in `CODEX_HOME`), mounted read-only. It has no Docker socket, no added privileges, runs as your user (never root), drops every capability, and has a read-only root file system and a memory-only home.
5. Codex's own sandbox stays on inside it, set as a permission profile: a command the model runs can write nothing, cannot reach the network (TCP or UDP), and is denied the sign-in file, while Codex itself still reaches OpenAI and signs in. Before each review a probe runs under that sandbox in the same container and must be refused a TCP, a UDP and an IPv6 socket, be denied the sign-in file (read directly, and through `/proc`: `/proc/self/root`, the root of each process and any open file of one that points at it), and fail to write the export; what it writes to `/tmp` and to `/codex-home` must not show up in the container's own folders, where Codex itself reads; and the probe's one line of answer must be the expected line exactly, so a missing or extra part fails it. If it is not, nothing is sent and the review says the sandbox does not hold here (rootless Docker, Podman and a Linux host that restricts user namespaces, such as AppArmor, may not allow it). To start the sandbox the container uses Docker's default syscall filter with a few calls let through without the capability that gates them, the file `codex-seccomp.json` next to the script. That lets a process in the container make user and mount namespaces; `keyctl`, `bpf`, `io_uring`, `userfaultfd` and `perf_event_open` stay blocked. Where a call has an argument that can be stated, it is filtered: `clone` refuses `CLONE_NEWUTS` and `CLONE_NEWCGROUP` (the sandbox was seen to make mount, IPC, user, PID and network namespaces); `unshare` may make a user namespace and no other (the one call seen was `unshare(CLONE_NEWUSER)`); `umount2` only with `MNT_DETACH`; `clone3` keeps Docker's own answer, `ENOSYS` (its flags sit in memory, which a filter cannot read, so an open `clone3` would have made the `clone` filter no filter; the C library falls back to `clone`). `mount` (its flags differ from one mount to the next, and its paths and file system type are pointers a filter cannot read), `pivot_root` (paths only), `umount` and `setns` (the sandbox was not seen to call them, so no values could be stated) have no argument filter. The file is Docker's default plus those additions and nothing else: the test suite holds a pinned copy of Docker's default (moby `docker-v29.10.1`, `tests/fixtures/docker-default-seccomp.json`) and fails if the file differs from it plus the listed additions, with no network. To follow a newer Docker default on purpose, run `python3 -I tests/seccomp_pin.py <moby tag>` in a checkout of this repo, then run the probe and the tests; `BHT_CHECK_DOCKER_DEFAULT=1` adds a test that fetches Docker's latest default and fails when the pin is behind. Checked on Docker Desktop for Mac only (the sandbox's calls were seen there by strace, and the probe passes there); not tried on Linux Docker, on an x86-64 computer, or with nested namespaces (Docker inside a container, say). The probe cannot reach Codex's own file tools (read a file, list a folder, apply a patch): they run in the Codex process and only the model calls them, so whether they honour the sign-in file's denial is checked only by a real review, which has not been done.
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
8. Set `"secondOpinion": { "tool": "codex", "container": true }` in the profile. Codex's sign-in must not expire during the run: the container cannot refresh it, and a refresh there would use up the refresh token your computer holds. The script reads the expiry of the sign-in's access token (never printing it) and refuses when it is earlier than now plus the time limit plus ten minutes. An API-key sign-in has no expiry. Only when the expiry cannot be read does it use the sign-in's age (more than 8 days is stale). These rules are from Codex 0.172.0. To get a fresh sign-in run `codex logout` and then `codex login` on your computer (if Codex says you are already signed in, `login` alone does nothing: that is why `logout` comes first). We did not test those two commands against an expiring sign-in, and we did not check whether an ordinary Codex run on your computer refreshes it sooner.
9. Time limits: `CODEX_TIMEOUT` (seconds, default 540) is how long Codex may run, and `SECOND_OPINION_TIMEOUT` is the same for a command. The review tool that runs the script gives it 650 seconds in all, so a larger value is cut off. In the container three checks of up to 60 seconds each come first (Docker, the image, the sandbox probe), so the Codex run is held to 440 seconds there.

**What this does not stop.** The tool's own answer is a channel a hostile diff can try to use: it can ask Codex, or a command, to put what it read into a finding's title. The output check refuses a secret-looking string, long encoded-looking runs, and any 24 characters of the sign-in file's strings, plain, reversed, spaced out, split across lines or inside a base64 or hex run (it catches plain copies and common encodings, not every encoding). Of these, only the sign-in fragment check is robust: the long-encoded-run test can be dodged by spacing a run or cutting it with other characters, and the secret patterns are a list of known shapes, and the reviewer never copies a tool's text into anything it writes or returns. What the sign-in grants: use of your Codex or ChatGPT account (its usage, and what that account can do in Codex); if you think it left, revoke it: run `codex logout` and sign out of all devices in your ChatGPT account's settings. The same holds, more widely, for Codex run on the host.

**C. Copilot**

10. Make sure Copilot code review is on for the repo or account (https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/copilot-code-review). Set `"secondOpinion": { "tool": "copilot" }`. The reviewer requests the review on the pull request through GitHub (GitHub's documented `copilot-code-review` request) and reads it. With the container chosen for Codex there is no Copilot fallback. If GitHub refuses, the review says so and nothing else is tried. The Copilot request follows GitHub's documented call and has not yet been run against a live Copilot review.

**D. A command the repo names**

11. Set `"secondOpinion": { "tool": "command", "command": ["my-reviewer", "--json"], "vendor": "Acme" }`: a list, never one string (`vendor` is needed only with health data). The extras plugin adds one argument, the path of a folder holding `diff.patch`, `prompt.txt` and `tree/`, and reads what the program prints. It runs with a time limit (`SECOND_OPINION_TIMEOUT`), only from the profile on the repo's base branch (never a pull request's branch), as a program found in an absolute folder of your PATH outside the repo, and with a minimal environment: PATH, HOME, language settings and a temporary folder, never your GitHub token (add names with `SECOND_OPINION_COMMAND_ENV`).
12. The command's own arguments may not name a file of the pull request (the export's `tree/` is the PR's head, so `node tree/scripts/review.mjs` would run the PR's own file): an argument that is, or names, an existing file inside the export or the repo is refused. That check is a heuristic: it sees an argument that is a path, or `name=path`, to a file that exists, and misses a path the program builds or looks up itself (a relative name it resolves, an environment variable, a glob, a config file it reads). The control that holds is the next one. It runs only when you allow that exact command for that repo. The first time, the review prints the command and the exact value to set. Set `SECOND_OPINION_COMMAND_ALLOWED` to `<owner>/<repo>=<sha256 of the command list as compact JSON (no spaces)>` (several, comma-separated) in your own environment, where you start Claude Code, never in a repo file (not `.claude/settings.json` `env`, not `.envrc`, not a `.env`: they are files of the repo). Why: a repo file can be changed by anyone who can open a pull request, so a switch there would let a pull request choose what runs on your computer; and the value covers the command, so changing the command asks you again.

## Check it worked

Open a draft pull request that changes a few lines in a risky area (the reviewer's section 6 lists them) and ask for a review. The Second opinion line of the report names the tool and says it ran, or why it did not.

## Common errors

- **`skipped: Docker is needed`:** the container is chosen and Docker is not installed or not running. Start Docker, or set `container` to `false`. Nothing was sent.
- **`skipped: the container image bht-codex-review:0.172.0 is not built`:** do step 7.
- **`skipped: Codex's sign-in expires within N minutes`** (or has no readable expiry and is about 8 days old): run `codex login` on your computer, then ask again.
- **`skipped: Copilot could not be asked`:** Copilot code review is not enabled for the repo or account, or the premium requests are used up. Do step 10.
- **`skipped: ... has not allowed this command for this repo`:** only you can allow a program to run on your computer. Copy the `export SECOND_OPINION_COMMAND_ALLOWED=...` line the review printed into your own environment (step 12).
- **`skipped: secret-like string in the diff`:** a line looks like a secret. Remove it from the diff and rotate it if it was real.
- **`skipped: the output holds a secret-looking string` / `a string of Codex's sign-in file` / `a long encoded-looking run`:** the tool's whole reply was not shown, because part of it looks like a secret or like encoded data (a base64 run of 120 characters or more, a hex run of 129 or more). The review goes on without a second opinion.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
