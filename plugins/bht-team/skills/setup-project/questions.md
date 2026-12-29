# What to say before each question

Read this when you are about to ask one of the questions of section 3 of `SKILL.md`, or to suggest a stack for a new repo.

The setup conversation (`SKILL.md`, section 3) asks at most eight questions. Each is one message: explain the choice first, in plain words for someone who may not be technical, then end with the question and its default. This file has the explanation for each question and what each answer records in the profile. Nothing is written until the person has seen the whole profile and said yes; what an answer sets in motion afterwards is in `repo-setup.md`.

### Tracker

Records `tracker`. Asked once, on a first run, and never when the profile already records one: a repo whose profile says `"tracker": "github"` keeps working as it is. Pull requests stay on GitHub whatever is chosen (`codeHost` is read from the remote).

Say what it is: the tracker is where the team's issues live, and every agent reads them as work to do. Then offer, in this order:

- **`pm` (recommended).** BEhive Tech's own project-management app, on either brand: https://pm.owlvana.com or https://pm.eventronaut.com (the one the organization signed up on). Issues are private to the organization's members, so a stranger cannot put text in front of an agent. Pm access is per organization and, as of now, open to invited organizations only: do not promise sign-up. On a yes, ask for the brand, the project key and the name of the token variable (`PM_TOKEN` unless they want another); copy `${CLAUDE_PLUGIN_ROOT}/templates/adapter-tracker-pm.md.template` to `.claude/bht-adapters/tracker-pm.md` and fill its three placeholders (the done status is `Done`; where the project names it otherwise, change it in the `Closing line` and the Closing paragraph), `<host>` (the brand's address without `https://`), `<KEY>` and `<TOKEN_VARIABLE>`, plus `Tested` and the Writers paragraph (write `none` unless the owner names the pm user ids whose comments the team may act on); add the file to the list for section 8 of `SKILL.md`; then walk them through setup-guides `pm.md` (the project, the token, where it lives, the check). The file takes effect when it is on the base branch (seams, rule 7). Then, once the token works (the check in the guide) and they say yes, make the label call yourself, from the file you just wrote: read the project, and create only the status labels it lacks, as the Statuses paragraph of the adapter's `Setup` says. Nothing else is written to pm by setup. This is the only step that makes the call, so say what it did in one line.
- **`github`.** GitHub Issues, fully supported. Show this warning with it, in these words: "On a public repository anyone on the internet can open an issue or comment, and the team's commands read issues as work to do, so a stranger's text can end up steering an agent or starting work. That is why BEhive Tech moved its own work off GitHub Issues. Safer options are pm or another private tracker, or keeping GitHub but tracking the issues in a separate private repository; the check that only a trusted author's comments count stays as the last guard, not the only one." A private repository carries less of this risk, and the warning says so when the repo is private.
- **Another tracker through an adapter** (Jira, Linear, anything with an API). Offer the seams skill's `adapter-guide.md` to write the file now, and say that the team keeps working on GitHub until it is merged.

Ask: pm, GitHub Issues or another tracker? Default: GitHub Issues in an existing repo, because its issues are already there, and pm in a new repo.

## A new repo's stack

Not one of the eight: a suggestion, made only when the repo has no app yet (no `package.json`, or one with no dependencies). A repo that already has an app keeps its stack: say nothing about switching.

Suggest a stack, in plain words: Next.js for the app and Turborepo for the monorepo, with pnpm, because the agents already carry skills for both (`nextjs` and `turborepo`) and build, review and scope CI with them from the first issue, and the `turborepo` skill is written with pnpm. pnpm is a suggestion, never a requirement, because the agents run the commands the profile names, whatever the package manager. Say that Astro or another React framework still works, and that the agents then lean on the official docs instead. Ask which they want.

On a yes to Next.js and Turborepo, the repo starts from a starter, never by hand and never from a copy of another repo. Setup installs nothing, so give them the command and let them run it:

- The public app starter, which the person runs in their own terminal (you never run a starter), explained in plain words: `npx create-bht-app <folder>` builds a Next.js and Turborepo repo set up for this team, with a generator for app components, so the agents' first issue starts from the skeleton they review against. It runs with `npx` because `npx` comes with Node, and a repo that does not exist yet has no package manager of its own. Have them check it is published first (`npm view create-bht-app version` prints a version). While it is not, say so and give the official Turborepo starter instead, `pnpm dlx create-turbo@latest` (pick pnpm when it asks, because the `turborepo` skill is written with it; its default template has Next.js apps). Either starter needs Node: when `node --version` did not answer in section 1 of `SKILL.md`, walk them through `guides/dev-tools.md` in the setup-guides skill first.
- For a repo that is going to be a component registry, not an app: `npx create-bht-component-registry <folder>`, with `npx` again because no repo exists yet ("Components", below, says what a registry is).

Both starters go with the BEhive registry: each builds a repo on its conventions. So before you give one, ask the Components question ("Components", below) now instead of later, and give the BEhive starter only on a yes to `behivetech`. With any other answer give the official Turborepo starter, `pnpm dlx create-turbo@latest`, and record the answer they gave. Reason: a team that chose another component source would start by taking the registry's conventions out of a new repo.

When the starter has run, read the repo again from section 1 of `SKILL.md`. Record the stack in `CLAUDE.md` under Stack either way.

## Branch flow

Records `branches.flow`, and with it `branches.base`, `branches.production` and `branches.staging`.

- **How the release train works:** everyday work goes into `dev`, one squashed commit per pull request. To ship, a release branch `release/<version>` is cut from `dev` and opened as a pull request into `staging`; the full end-to-end suite runs there once, and staging deploys. Then `staging` is merged into `main`, the live site, after the QA check when QA is on. Versions are bumped on the release branch and packages publish when the release reaches `main`.
- **Why it's the default for a new repo:** heavy checks and deploys run a few times per release instead of on every merge, so build minutes and GitHub Actions credits last, and the live site changes only when the owner merges a release.
- **The simpler choice:** for a small repo, everything can go straight into `main`. There is no staging step, no full end-to-end run and no QA step, and production deploys when the owner starts a deploy.

Then ask: the release train, or main only?

- **Release train:** `branches.flow` is `release-train`, `branches.base` is `dev`, `branches.staging` is `staging` and `branches.production` is `main`, or the names they use.
- **Main only:** `branches.flow` is `main-only`, and `branches.base` and `branches.production` are both `main`.

Agents open every pull request against `branches.base`, so on the train feature work targets `dev`. Only the release flow opens a pull request into the staging or production branch.

## Data

Records `compliance.data`, `compliance.regimes` and `compliance.vendors`.

Say why it is asked: the reviewer checks every change against the personal-data rules, and what the repo holds decides which rules apply. Then ask, in one message:

- Data handled: personal, health, payment, children, or none? `none` means the repo holds no personal data at all, and it stands alone.
- Regimes: GDPR, CCPA, HIPAA, PCI, COPPA, or none? Who the users are and where.
- Vendors that receive personal data. Offer the ones you found in the dependencies as a starting list; the person confirms each.

Write what was said: "no regime" is `compliance.regimes: ["none"]`, and with no vendors the `compliance.vendors` key is left out.

Never assume health data is absent: when the person is unsure, ask again instead of taking the default. `health` turns the HIPAA rules on, and no setting turns them off.

## Design

Records `design`: `none`, `{ "by": "agent", "file": "<link>" }` or `{ "by": "supplied" }`, and, for the last two, the `@behivetech` Figma library as `design.library` ("The Figma library", below).

The step is optional, and the question is about the future: who designs a feature before it is built?

- **What Figma is:** a design tool in the browser for drawing an app's screens before they are built. With `agent`, the `ux` agent draws each feature's screens there through the Figma connector, and the owner approves them before any code is written. They can start with a free account; Figma limits how often the connector may read files on some plans (setup-guides `figma.md`, step 2).
- **Why it pays off:** layout, flow and wording problems are caught while they cost minutes, not a build and a review round; the owner sees and approves what will be built before any agent writes code; screens stay consistent because they are built from shared components and tokens; the approved frames become the spec the builder and the reviewer both check.
- **The trade-off:** one design step per feature, plus the owner's time to approve it.
- **A team with its own designers:** with `supplied`, the design team supplies each design as a link on the issue and that team or the owner approves it. The `ux` agent does not run.

Then ask: `agent`, `supplied` or `none`?

- **`none`:** there is no design gate. Planning never marks an issue as needing design.
- **`agent`:** ask for the Figma file's link and record it as `design.file`. When the repo has more than one product, each with its own Figma file, ask for each file's link and what it covers (issue labels, folders as globs relative to the repo root, or both; labels are matched first), and record the list as `design.files` instead of `design.file`; never both. Warn, and ask again, when two entries share a label (case aside) or an identical glob: no issue could then pick one of them. Without a link yet, record `by: agent` alone: the `ux` agent asks for the file before it designs. The account, the connector and the file are in setup-guides `figma.md`; offer to walk them through it once the profile is written.
- **`supplied`:** nothing more to ask about the design file; then offer the library ("The Figma library", below).

### The Figma library

Records `design.library`: `{ "mode": "linked", "file": "<link>" }`, `{ "mode": "duplicated", "file": "<link>" }` or `{ "mode": "none" }`. Still part of the Design question, not a ninth one: asked in a message of its own right after the answer is `agent` or `supplied`, on a first run, and on a re-run only when `design` is one of those two and `design.library` is absent. A profile that records `design.library`, whatever its mode, has answered: it is not asked again unless the person brings it up.

Say what the library is: one Figma file of the published `@behivetech` components and tokens, so a design is made of instances of components that already match the code. Say why it pays off: without it the `ux` agent rebuilds those components inside every new design file before it can draw a screen (in one test that was most of the design step's time), and each rebuilt kit is a copy that can drift from the packages. With it the agent places instances and binds variables, and builds only what the library lacks. Say it is an option and what it costs: a person enables it in the design file, and a team that duplicates the Community kit publishes the copy on a paid Figma plan (on the free plan the copy lives in the design file).

Say too that the library's components are the `@behivetech` ones, so the `ux` agent places them only while `components` is `behivetech`; with another component source it builds the kit from that source, as before.

Then ask: `linked`, `duplicated` or `none`?

- **`linked`:** for the BEhive team's own Figma team, which enables the published library in its files. Ask for the library's link (and, when the repo has committed the library's key list, its path as `keys`).
- **`duplicated`:** for everyone else: the person duplicates the Community kit and, on a paid plan, publishes the copy as their own library. Ask for the link of the copy. The Community listing does not exist yet, so give no link: setup-guides `figma.md`, part D, says where it will be written.
- **`none`:** the person declines. Record `{ "mode": "none" }`. A no is a full answer: the `ux` agent builds the kit in the design file, as before, and it is not asked again.

With `linked` or `duplicated` and a link, ask one thing more: does your team maintain that library file itself, so that it can add a component to it and publish it? Say what a yes changes: a component of the component source that the library lacks is then never built in a design file; the `ux` agent stops, names it and asks who adds it to the library, so the library stays the one place those components are drawn. Default: no, because a team that only uses a library cannot add to it, and then the agent builds a missing component in the design file as before. A yes adds `"owned": true` to the object; a no writes nothing. Say that the answer counts only while `components` is `behivetech`, as the library's components do.

Never write `linked` or `duplicated` without a link, because the agent cannot find a library it was not told about. A yes with no link yet records nothing now: walk them through `figma.md`, part D (`repo-setup.md`, "Design by the agent"), and add the key when they give the link, shown first like any change. Until then the key is absent, and setup asks again on its next run, which is right: the question has not been answered.

## Second opinion

Records `secondOpinion`: `none`, or an object that names the tool (`codex`, `copilot` or `command`). Always asked. The owner picks from the list; never choose for them, and never write a tool they did not name.

Say what it is: on the changes that warrant it, the reviewer asks a second tool for an outside review, which means the diff goes to another company. Naming the tool is the permission to send it. Before any tool is asked, a secret scan, a check for sensitive paths (`.env*`, keys, SQL dumps, seeds, fixtures) and a size limit run: a secret-looking string or a diff too large stops everything; Codex (host and container) and a command leave a sensitive file out and send the rest; Copilot and the Codex App read the whole pull request, so they are not asked. Then list every choice, with what it sends where:

- **`none`** (the default): nothing leaves. The reviewer gives its verdict alone.
- **`codex`** (needs the extras plugin and the Codex CLI): the diff, without lockfiles, build output, binaries and sensitive paths, goes to OpenAI, with the PR's files at its head (also without those) for context. Setup says, in these words: run directly, Codex is a program of your account. A command it runs can read the contents of the pull request's files and of the system's own folders, and the contents of no other file of your account (not your home folder, so not other repos or the agents' memory; file names and dates stay visible); a probe checks that before each review, and nothing is sent when it fails. Codex's own file tools are not covered by the probe. On macOS a command can still ask the system for the environment that other programs of your account were started with, your session's included, and no setting here stops that. If your session holds tokens, use the container. (Checked with Codex 0.172.0 on macOS only; setup-guides `second-opinion.md`, step 3.) Then offer the container: Codex runs in Docker and sees only the export and its own sign-in file, with its own sandbox on so a command the model runs has no network and cannot read the sign-in file (checked on Docker Desktop for Mac only; a probe runs before each review and skips if the sandbox does not hold; setup-guides `second-opinion.md` says what remains, including that the tool's own answer is a channel a hostile diff can try to use). It needs Docker installed and running; without Docker, with the container chosen, nothing is sent, the Second opinion line says Docker is needed and nothing else is tried; without the container, Codex runs as said above. Record the answer as `secondOpinion.container` (`true` or `false`). Before the image is built, show the exact command and what it fetches (setup-guides `second-opinion.md`, step 7), and run it only on a yes.
- **`copilot`** (GitHub only, no program): the reviewer asks GitHub to review the pull request with Copilot. The diff is already on GitHub, so nothing new leaves your repo's host; the checks decide only whether Copilot is asked. It needs Copilot code review enabled for the repo or account.
- **a command the repo names** (needs the extras plugin): a program on the owner's computer, run with the exported diff folder, with a time limit; what it prints is the review. What it sends where is whatever that program does: ask for the command (the program and its arguments, as a list), say that it is written into the profile and runs only on a computer where the person has allowed that exact command for the repo, with `SECOND_OPINION_COMMAND_ALLOWED` set to `<owner>/<repo>=<sha256 of the command list as compact JSON (no spaces)>` in their own environment (never in a repo file, because a pull request could change a repo file; the first run prints the exact value), and that the diff goes to wherever the program sends it. Record it as `secondOpinion.command`, and with health data also `secondOpinion.vendor`: the vendor's name as written in the compliance doc's vendor table.

When the repo declares health data, say that a diff can hold it, that naming the tool is then not enough, and that the HIPAA rules still require an agreement covering the tool, recorded in its row of the compliance doc, before any diff leaves (the row names Copilot, or OpenAI or Codex, or the command's `vendor`); and that the Codex GitHub App is never used. Propose `none`. If the owner names a tool, record it.

The Codex budget settings (how many requests a week, a pause date) are the extras plugin's own and live under `extras.codex`. Setup does not ask for them. The walkthrough for each choice is setup-guides `second-opinion.md`.

## QA

Records `qa`: `none`, or an object with `app`, `notes`, `baseUrlEnv`, `emailEnv` and `passwordEnv`. Asked only on the release train: with main only there is no release pull request for QA to check.

- Before a release, the QA agent opens the staging site in a real browser and signs in with a test account.
- It checks each shipped issue's acceptance criteria and a short smoke checklist, with a screenshot for each check.
- It returns a QA report and a verdict, which the main session posts on the release pull request with `qa-passed` or `qa-failed`.
- It never merges: the owner reads the report and decides.
- It needs a staging site, a test account just for QA, and a short notes file about the app, set up once.

Then ask yes or no. On main only, where the question is not asked, `qa` is `none` and the proposal says why.

- **No:** `qa` is `none`. Release preparation reports QA as skipped.
- **Yes:** ask for the app under test, the path of the notes file (default `apps/<app>/docs/qa.md`, or `docs/qa.md` in a single-app repo) and the names of three environment variables: the staging site's address, the QA account's email and its password. Names only: never ask for a value, and never write one anywhere. When one of the five is not known yet, record `none` and say that setup-guides `qa-agent.md` walks through the staging site, the account and the variables, and that running setup again then turns QA on.

## Hosting

Records `hosting`: `none`, or an object with `provider` and, when given, `previewCommand` and `productionCommand`.

Say what the setting does: release preparation names the deploy step for this provider, and an end-to-end run can use a preview there. Then ask where the app is hosted. When they have no host and ask for a suggestion, Vercel is the one to give, with the reason:

- **What Vercel is:** a hosting service that builds the app and puts it on the web, made by the team behind Next.js. It runs Next.js and Astro with no server to manage, and every deploy gets its own preview address.
- **Why it's the suggestion:** the agents know it best, and its Hobby plan covers personal, non-commercial projects (a business app needs the Pro plan).
- **How it would be set up, and why:** no automatic builds and no checks or comments on pull requests. Deploys happen only when the owner starts one. Otherwise every push builds every branch and spends build minutes, and the CI it starts spends GitHub Actions credits.

Then record the answer:

- **A provider:** `hosting.provider` is its name in lower case (`vercel`, `netlify`). Ask for the command that deploys a preview and the one that deploys production; either may be left out. Say that an agent names these commands, and that an agent deploys only when a person gives it permission for that one deploy: no setting grants it.
- **None, or not yet:** `hosting` is `none`. Release preparation reports the deploy step as skipped.

## Components

Records `components`: `behivetech`, a package scope or name, a path with a slash, or `none`. Asked on a first run whenever the repo has a UI, also when a component source was found: the one found is the proposal, and `behivetech` is offered beside it as one more choice, with its reason. A profile that already records `components`, whatever its value, has answered: it is not asked again unless the person brings it up.

Say what the setting does: design, build and review reuse from this one source before anything new is built, because a rebuilt component is a second copy to keep in step.

- **`behivetech`:** the published `@behivetech` packages. Always offer it. Recommend it for a repo that adopts the house style, or is new, and has no UI library, and say why: its components already follow the house style, so the agents reuse them and build less. For a repo that has a library of its own, give the same reason without recommending it, and say that `components` holds one source, so taking it means the agents no longer reuse from the repo's own library. It is a recommendation; never write it without a yes.
- **The repo's own:** its package scope or name (`@acme`, `@acme/ui`), or the path of a library inside the repo (`packages/ui`). Never record the scope `@behivetech` or a package under it: that source is written `behivetech`, so there is one way to say it. The agents reuse from that library and the reviewer raises a component rebuilt beside it. Nothing of the BEhive registry is searched, installed or asked for.
- **`none`:** no catalog is searched, no reuse finding is raised, and no agent installs an `@behivetech` component package or base package.

Record the answer they give, whichever it is, and say that it can change later by running setup again. A no to `behivetech` is a full answer: no agent installs one of its components afterwards. The two blocks packages (`@behivetech/blocks.core`, `@behivetech/blocks.builder`) are the styling tool of the house style, not components, so this answer does not decide them; the house style question does.

## Scanners

Records `scanners`: `none`, or an object with one scanner for each check the person names: `dependencies` (`dependabot`), `secrets` (`secret-scanning` or `gitleaks`), `code` (`codeql` or `semgrep`), `workflows` (`zizmor`). Optional: ask it last, offer, never push.

Say what it is: a scanner checks one kind of thing better than a reader can, and where the profile names one the reviewers read its results for each pull request in place of doing that check by hand. They report a secret by place and type and never by value. Where a result cannot be read, they say so in one line and do the check by hand: a tool changes who does a check, never whether it is done. Nothing is turned on by naming it.

Ask whether the repo is public or private on GitHub (a repo on another host is neither: only the CI scanners apply), then offer the row that fits, from setup-guides `scanners.md`:

- **Public:** Dependabot alerts, secret scanning with push protection, CodeQL. Free on a public repo, as GitHub's pricing page lists it; the owner confirms there.
- **Private:** secret scanning and CodeQL code scanning are paid add-ons there. Dependabot alerts are free as GitHub lists it, but the reviewers read the dependency comparison through an endpoint that may need a paid plan on a private repo; where it does not answer, they say so in one line and do the check by hand. gitleaks and Semgrep are the free stand-ins, run in CI.
- **Workflow files:** zizmor. With CodeQL beside it, only for a repo that publishes through a workflow, because the publish workflow is where its risk sits; otherwise one of the two.
- **A scanner with a free limit** runs on each release by hand, not on each pull request.

Walk the owner through turning each one on with the guide, after the profile is written. Record the scanners that are on, or that they say they will turn on now. `none` is a full answer, and the owner can name one later by running setup again.
