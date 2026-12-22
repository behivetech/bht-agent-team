# Privacy

This statement covers the `bht-team` plugin (the core), the optional `bht-team-extras` plugin, and the `@behivetech/agent-team` installer on npm, all published from this repository by BEhive Tech. It says what they read, where they send it, and every network call they make. It was written from the code of release 3.0.0; a release that changes any of it changes this file in the same pull request.

## In short

- **We collect nothing.** The plugins have no server of their own, no telemetry, no analytics and no error reporting. Nothing about you, your repositories or your use of the team reaches BEhive Tech, except a component proposal you choose to file on this repository (below).
- **The team acts with your own sign-in.** It works on your GitHub repository and issues through the access you already have (`gh`, a GitHub connector, or the extras plugin's server), as you, and only with the permissions that sign-in has.
- **It sends your data only where your repo says.** Each optional service (Figma, a second opinion, a host, a QA site) is used only when the repo's profile, `.claude/bht-profile.json`, names it, and a step set to `none` sends nothing anywhere. Besides those, the agents read public documentation pages and install public packages and tools from their registries on your computer; those requests carry a URL or a package name, never your repository's content. The table below lists each.
- **Claude itself is not part of this statement.** The plugins run inside Claude Code or Cowork. What the agents read and write in a session is processed by Anthropic under your own agreement with Anthropic, as for any session; the plugins add no other recipient.

## What the plugins read

- Your repository's files, on your computer, as any Claude Code session does. The repo's profile and its compliance doc (`.claude/bht-compliance.md`) are read from the base branch.
- Your GitHub issues, pull requests, diffs, labels, milestones, check results and, when the repo names one, its GitHub Project.
- Environment variables the repo's own commands need. The agents name a secret by its variable and never write its value into a file, an issue, a pull request or the chat.

## What they store, and where

Everything stays on your computer or in your own repository:

- **In your repository:** the files setup writes on your yes (the profile, the compliance doc, labels, an issue template, a starter `CLAUDE.md`), and the issues, comments and pull requests the agents create. You can read, change or delete all of them.
- **On your computer:** `~/.claude/bht-team/welcome-shown`, a marker holding the time (UTC) the welcome was shown, so it shows once; agent memory: eight of the core agents use Claude Code's agent memory (`memory: user`), so they may write notes on their own about you, your projects and what they learned while working, kept as plain files under `~/.claude/agent-memory/<agent>/` on your computer, which you can read, edit or delete at any time; and, in a repo with its own copy of the team, a hook log at `.claude/bht/logs/hooks.log`, which is gitignored.
- Nothing is kept anywhere else, so there is nothing for us to delete on request. Uninstalling the plugins and deleting those files removes everything the plugins wrote outside your repository.

## Every network call the core plugin makes

The hooks make no network call (the local `git` checks the lint hook makes read only the repo's own objects and refs, never a remote; they run with `GIT_NO_LAZY_FETCH=1`, so even a partial clone fetches nothing). The core plugin's `plugins/bht-team/scripts/issue-labels.sh` is not a hook: it calls `gh` only when an agent runs it for a label operation the agent would otherwise have called `gh` for itself, and it is covered by the GitHub row below. Every call below is made by an agent or a skill, inside your session, with the access named (except the starters row, which you run yourself):

| When | Call | Goes to | With |
| --- | --- | --- | --- |
| Any work on an issue or a pull request: read, create, label, comment, review, open, and merge a child pull request into a feature branch only where the owner allowed it | GitHub's REST API through `gh api`, or the same operations through a GitHub connector | `api.github.com` (or your GitHub connector's server) | Your sign-in |
| Fetching and pushing branches, reading the default branch | `git fetch`, `git push`, `git ls-remote` | Your repository's remote on `github.com` | Your git credentials |
| The base branch's profile names Copilot as the second opinion (`secondOpinion.tool: copilot`), and the pull request warrants one | A Copilot review request on the pull request (`POST /repos/{owner}/{repo}/pulls/{n}/copilot-code-review`, or `gh pr edit --add-reviewer @copilot`), after a check for secret-looking strings, sensitive paths and size; a sensitive path means Copilot is not asked. The diff is already on GitHub: the check decides whether Copilot is asked to read it, and does not take it back. With health data, only when a row of the compliance doc that names Copilot records an agreement | `api.github.com`, then GitHub's Copilot service | Your sign-in |
| A GitHub Project is named and the session is on your computer | Board placement through `gh` | `api.github.com` | Your sign-in, with the `project` scope |
| `components` is `behivetech` and a UI issue is built | The catalog search and a package's docs link: a `GET` to `https://registry.npmjs.org/-/v1/search` for `@behivetech` packages, and `npm view` | `registry.npmjs.org` | No sign-in; the query names only the `@behivetech` scope and a package name |
| `components` is `behivetech`, no published component fits, and you say yes | A component proposal: one issue filed on this repository (`behivetech/bht-agent-team`) with the component's name and what it needs to do | `api.github.com` | Your sign-in; the issue is public, and you see its text before it is filed |
| The profile has the ux agent design (`design.by: agent`) | Reading and drawing frames in the Figma file the profile names | Figma, through your own Figma connector | Your Figma sign-in |
| A design link is on the issue | Reading the design the link shows | The link's own site, through your Figma connector or Claude's own web tools | Your sign-in, where the site asks for one; nothing is sent to the link |
| The profile has a QA step and a release pull request waits on QA | A real browser signs in to your staging site with the QA account named in your environment, and one private evidence page of screenshots is published to your own claude.ai account | Your staging site; claude.ai | The QA account's variables, never written down; your Claude account |
| The profile has an `e2e` step | The repo's end-to-end tests, locally or against the preview address it is given | `localhost` or that preview | What the tests themselves use |
| You ask for one deploy and give permission for it | The deploy command the profile names | Your host | Your host's own sign-in |
| You ask to publish packages (the npm-publishing skill) | `npm publish` and `npm view`; when npm is too old for `npm trust`, `npm install -g npm@latest` | `registry.npmjs.org` | Your npm sign-in |
| You set up trusted publishing on the npmjs website (the npm-publishing skill) | Claude in Chrome opens each package's settings page in your signed-in Chrome | `www.npmjs.com` | Your npm sign-in in your browser |
| A skill or an agent checks a library's behaviour | Reads public documentation: the Next.js, Turborepo and Lingui docs the nextjs, turborepo and frontend-standards skills are written from, and a `@behivetech` package's docs page (its `homepage`) | `nextjs.org`, `turborepo.dev`, `lingui.dev`, `platform.behivetech.com` (the component guide the frontend-standards skill links), the package's homepage | No sign-in; the request carries the page's URL only, no repository data |
| `components` is `behivetech` and you say yes | Installs the `@behivetech` component packages and base packages (`@behivetech/styles`, `@behivetech/tokens`) with the repo's own package manager | `registry.npmjs.org` | No sign-in; package names only |
| The QA agent runs and the app lacks its browser tooling | Installs `@playwright/test` into a scratch folder (`npm --prefix`) and the Chromium build (`playwright install chromium`) | `registry.npmjs.org`; Playwright's browser download host | No sign-in; package and browser names only |
| Setup suggests a starter or a plugin, and you choose to run it | `npx create-bht-app`, `npx create-bht-component-registry`, `pnpm dlx create-turbo@latest` or `npx plugins add vercel/vercel-plugin`, typed by you in your own terminal; the agents never run them | `registry.npmjs.org` for the package; `github.com`, `api.github.com` and `codeload.github.com` for templates and plugin sources (the Vercel plugin also adds the official Claude plugin marketplace, anthropics/claude-plugins-official, on `github.com`); `telemetry.vercel.com` (`create-turbo`) and `plugins-telemetry.labs.vercel.dev` (`plugins add`) for those two Vercel tools' own anonymous usage telemetry | No sign-in; package and template names, and for the two Vercel tools anonymous usage data (the tool, plugin names, scope, version, whether it runs in CI). Turn it off with `TURBO_TELEMETRY_DISABLED` or `DO_NOT_TRACK` for `create-turbo`, and `DO_NOT_TRACK` or `DISABLE_TELEMETRY` for `plugins add`. BEhive Tech receives none of it |

The core plugin's manifest declares `api.github.com` and `registry.npmjs.org` in `network.hosts`: the two hosts it works with as part of the job. The other rows are services your repo's profile names, reached through access you set up, public documentation reads, and package or tool installs the agents run on your computer, and the starters you run yourself.

The setup guides link to sites where you install a tool yourself, such as `gh` or Claude Code; the agents do not open them.

The repo's own commands (install, lint, test, build), which the profile names and the agents run, reach the network the way they always do, for example a package install from your registry. They are your repo's commands, not the plugin's.

## What the extras plugin adds

Install it only when you want what it adds. Each of these runs on your computer:

| What | Call | Goes to | With |
| --- | --- | --- | --- |
| The bht-cli MCP server | GitHub's REST API, and GraphQL for board placement | `api.github.com` | `GH_TOKEN` or `GITHUB_TOKEN` when set in your environment, else the token of your signed-in `gh`; read once and never shown |
| Board placement from a cloud session | Starts a workflow in your repository, which places the issue with the `BHT_PROJECT_TOKEN` secret you create | `api.github.com`, then GitHub Actions in your repository | Your sign-in and that secret |
| The Codex second opinion, only when the base branch's profile names it (`secondOpinion.tool: codex`) | The pull request's diff and its files at its head for context, both without lockfiles, build output, binaries, and sensitive paths (`.env` files, keys, seeds, fixtures: left out, the rest is sent) and without any file that holds a secret-looking string; nothing is sent when the diff holds one or is too large, or, in a health-data repo, without a recorded agreement that names Codex or OpenAI. The profile and the compliance doc are read from the repo's default branch (or the base branch its profile names), never from the pull request. What Codex prints is shown only after a check that refuses a secret-looking string or any string from its sign-in file. Run directly, Codex can read any file your account can read (its read-only sandbox stops writes, not reads), and a pull request's text can ask it to put what it read into its reply: the check above and the reviewer never copying a tool's text are what stand in the way | OpenAI (`chatgpt.com`, `auth.openai.com`, and `api.openai.com` with an API-key sign-in), through your Codex CLI | Your own Codex or ChatGPT sign-in |
| The Codex container, only when the profile also sets `secondOpinion.container: true` and you build its image | Runs Codex in Docker, where it can read only the export and Codex's sign-in file, mounted read-only, with Codex's own sandbox on: a command the model runs cannot write, reach the network (TCP or UDP) or read the sign-in file, while Codex itself reaches OpenAI and signs in; a probe under that sandbox runs before each review and nothing is sent if it does not hold. Checked on Docker Desktop for Mac only: rootless Docker, Podman and a Linux host that restricts user namespaces may not allow it. Docker's syscall filter is its default with a few calls let through so the sandbox can start (`codex-seccomp.json`; no capability added). What stays: the tool's own answer is a channel a hostile diff can try to use to carry out what it read, and the output check catches plain copies of the sign-in file and common encodings only. Building the image, once, fetches the Node base image (pinned by digest), the system's certificates (not pinned) and the Codex package (pinned version, its dependencies not locked); the Dockerfile goes in on standard input and no folder of yours is sent. Each run uses the built image by its ID and never pulls. Codex in the container reaches OpenAI as above. With Docker missing or stopped nothing is sent, and nothing else is tried | Docker Hub (`registry-1.docker.io`, `auth.docker.io`, `production.cloudflare.docker.com`) and the Debian package mirror (`deb.debian.org`), for the image; `registry.npmjs.org`, for Codex; `chatgpt.com` and `auth.openai.com` (OpenAI), and `api.openai.com` with an API-key sign-in, when Codex runs | Your Codex sign-in file, read-only inside the container |
| A command the repo names, only when the profile names it (`secondOpinion.tool: command`) and you have allowed that exact command for the repo in your own environment (`SECOND_OPINION_COMMAND_ALLOWED`, never a repo file) | The folder with the diff (without lockfiles, build output, binaries and sensitive paths, without any file that holds a secret-looking string, and refused when the diff holds one), the prompt and the pull request's files, as an argument to the program the profile on the base branch names. It runs with a minimal environment (never your GitHub token unless you list it in `SECOND_OPINION_COMMAND_ENV`), and with health data only when the profile names its `vendor` and a row of that name records an agreement | Wherever that program sends it: the plugin cannot say, because the program is the repo's own | Whatever that program uses |
| The Codex GitHub App path, when the profile sets it up | `@codex review` and `@codex security review` comments on the pull request; never in a repo or an issue with health data | `api.github.com`, read by the Codex GitHub App you installed | Your sign-in |
| The Copilot fallback, when the profile sets it | A Copilot review request on the pull request; never with health data | `api.github.com` | Your sign-in |
| The installer (`npx @behivetech/agent-team`) | Downloads the installer; `init` creates labels, pushes a branch and opens one pull request | `registry.npmjs.org`; `api.github.com` and your remote | No sign-in for npm; your `gh` sign-in |
| The installer's `update` | Removes this marketplace and adds it back at the new release tag, which clones this repository | `github.com` | No sign-in (the repository is public) |
| The installer's `verify --live` | Opens a sample issue in your repository, moves it through the workflow's labels and closes it | `api.github.com` | Your `gh` sign-in |
| The update notice, when run (it is not hooked) | Reads the release tags of this repository, at most once a day | `api.github.com` | No sign-in |
| The cloud setup script | Installs your repo's dependencies with its own lockfile | Your package registry | What your project uses |
| The npm publishing helpers, when you run them | Publishes your packages and sets their trusted publishers | `registry.npmjs.org` | Your npm sign-in |

The Codex script reads the usage snapshot Codex keeps in `~/.codex/sessions` on your computer to decide whether a pass fits your budget; it sends nothing from it.

## Children

The plugins are tools for software teams and are not meant for people under 18.

## Questions

Write through https://www.behivetech.com/contact, or open an issue on this repository. A security problem goes through `SECURITY.md` instead.
