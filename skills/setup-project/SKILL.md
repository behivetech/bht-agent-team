---
name: setup-project
description: "Prepare a repo for the agent team, or refresh it: create the workflow labels on GitHub, add the feature issue template, write the repo profile (.claude/bht-profile.json) with its guide, start the repo's compliance doc (.claude/bht-compliance.md), create CLAUDE.md from the template when none exists, record which GitHub Projects the repo plans in (CLAUDE.md `## Projects`), ask whether the repo should design in Figma (CLAUDE.md `## Design`), offer the `@behivetech` base packages to its React apps, ask whether it wants its own component registry (CLAUDE.md `## Component registry`), and ask whether it wants the QA agent (CLAUDE.md `## Release and QA`). Use once per repo, and with --refresh when the repo's scripts, branches or data change."
argument-hint: <owner/repo> [<local path>] [--refresh]
disable-model-invocation: true
---

# Set up $ARGUMENTS for the agent team

## First, a new repo's stack

When the repo has no app yet (no `package.json`, or one with no framework in it), suggest a stack before anything else, in plain words: Next.js for the app and Turborepo for the monorepo, with pnpm, because the agents already carry skills for both (`nextjs` and `turborepo`) and build, review and scope CI with them from the first issue. Say that Astro or another React framework still works, and that the agents then lean on the official docs instead. Ask which they want. Only on their yes to Next.js and Turborepo, scaffold from a starter, never by hand and never from a copy of another repo. Offer the public app starter first, explained in plain words: `npx create-bht-app <folder>` builds a Next.js and Turborepo repo set up for this team, with a generator for app components, so the agents' first issue starts from the skeleton they review against. Check that it's published before you offer it (`npm view create-bht-app version` prints a version); while it isn't, say so and use the official Turborepo starter instead, `pnpm dlx create-turbo@latest` (pick pnpm when it asks; its default template has Next.js apps). For a repo that is going to be a component registry, not an app, the starter is `npx create-bht-component-registry <folder>` (the component registry step below explains what a registry is). Commit nothing until they've seen it. Then run the setup script below. Record the choice in CLAUDE.md under Stack either way. A repo that already has an app keeps its stack: say nothing about switching.

Run the setup script (first argument owner/repo, optional second the local checkout path, default the current directory). It is idempotent, so `--refresh` runs the same script:

```
"${CLAUDE_PLUGIN_ROOT}/scripts/setup-project.sh" $ARGUMENTS
```

If the script stops, it says why, and names the setup guide that fixes it when one does (for example `Guide: setup-guides: github.md (part A)`). Load the `bht-team:setup-guides` skill, walk the owner through that guide, run its check, then run the script again. The same goes for any owner step below (a token, a secret, an account): open its guide instead of giving a one-line instruction, and never ask for a value in chat.

It creates or updates the workflow labels (an existing label with the same name gets the team's color and description), adds `.github/ISSUE_TEMPLATE/feature.yml` (an owner's own template there is left as it is, and the script says so: pass that line on), writes `.claude/bht-profile.md` (the guide), writes `.claude/bht-profile.json` (detected keys only, and it never overwrites a key already set), creates `.claude/bht-compliance.md` from the template if missing, adds the project sync workflow (`.github/workflows/bht-project-sync.yml` and `.github/bht-project-sync.py`), and creates `CLAUDE.md` from the template if missing. The detection report path is printed; read it.

## Then the GitHub Projects

Every planning flow puts its issues in a GitHub Project and stops when CLAUDE.md lists none. Set that up now:

1. The script printed who owns the repo. An organization gets GitHub issue types; a personal account gets the `epic` label and `Epic:`, `Feature:`, `Story:`, `Task:` title prefixes (planning-breakdown). Say which applies.
2. List the owner's Projects: `gh project list --owner <owner> --format json --jq '.projects[] | "\(.number)\t\(.title)"'`. It needs the `project` scope (below) and GraphQL, so it fails in a cloud session: there, ask the owner for the Project's address instead.
3. Ask which Project or Projects this repo plans in, what each covers (everything, or which modules or paths) and the milestone names in use. When none fits, offer to create one. Only on their yes: locally `gh project create --owner <owner> --title "<title>" --format json --jq .number`, then `gh project link <number> --owner <owner> --repo <repo name>`; in a cloud session, walk them through setup-guides `github.md`, part F.
4. Write the `## Projects` section of CLAUDE.md from the template, one row per Project with its `owner/number`. Never fill it with a Project the owner didn't name.

## Then GitHub Project access

Planning places every issue in a GitHub Project through the bht-cli tools `project_add_item` and `project_set_field`. Locally they use the owner's `gh` sign-in, which needs the `project` scope; in a cloud session they dispatch the project sync workflow, which needs the `BHT_PROJECT_TOKEN` repo secret.

- Check the scope with `gh auth status`. Without `project`, walk the owner through setup-guides `github.md`, part B.
- Ask whether planning will ever run from cloud sessions. If yes, walk them through `github.md`, part E, for the secret, and tell them to commit the two workflow files. If no, the workflow costs nothing while unused; it runs only when a tool dispatches it.
- Suggest the free baseline either way: in the Project, **Workflows** → **Auto-add to project**, filter `is:issue label:epic`. It places epics with no token and no Actions minutes.

## Then the design step

The design step is optional, and the question is about the future: should this repo design in Figma from now on? Assume the repo may be brand new. Read `## Design` in CLAUDE.md first: when it already says `Figma: on` with a file link, or `Figma: off`, leave it alone (on `--refresh`, mention an off in your summary and that they can turn it on by saying so). Otherwise (add the section from the template if it's missing), explain before you ask, in a short message of its own:

- What Figma is: a design tool in the browser for drawing an app's screens before they're built. The `ux` agent draws each feature's screens there through the Figma connector, and the owner approves them before any code is written. They can start with a free account; Figma caps how often the connector may read files on the free plan, so steady use needs a paid seat (setup-guides `figma.md`, step 2).
- Why it pays off: layout, flow and wording problems are caught while they cost minutes, not a build and a review round; the owner sees and approves what will be built before any agent writes code; screens stay consistent because they're built from shared components and tokens; the approved frames become the spec the builder and the reviewer both check.
- The trade-off: one design step per feature, plus the owner's time to approve it.

Then ask: should this repo design in Figma from now on?

- **No:** replace the list under `## Design` with the one line `- Figma: off`. Issues labeled `needs-design` then never wait on a designer: `/bht-team:work-issue` asks the owner to drop the label or attach a design.
- **Yes:** load the `bht-team:setup-guides` skill and walk them through `figma.md`: the account, the connector, and the design file (from the BEhive Tech UI kit once it's published, blank until then). When they give you the file's link, write `- Figma: on` and `- Design file: <the link>`. Until there is a link, keep the placeholder; work-issue treats it as not chosen.

## Then the base packages

Components come from the published `@behivetech` packages first (frontend-standards, "Published components first"), and they need three base packages in each app that renders them: `@behivetech/styles` (one stylesheet with every component's CSS), `@behivetech/tokens` (the token sheet the components read) and `@behivetech/get-class-name` (the BEM class helper every component uses). Find the repo's React apps on Next.js, Astro or Vite: an app whose `package.json` has a `next`, `astro` or `vite` dependency and also `react` (an Astro app also needs `@astrojs/react`). A Vue or Svelte app on Vite, an Astro site without React, or a package that lists `vite` only for its tests is not one. Skip an app that already depends on all three (`@behivetech/cms.base-styles`, the older package with the same token sheet, counts for `@behivetech/tokens` until it's deprecated: leave it in place), and skip this step when there is no such app.

Otherwise say in one or two plain sentences what the packages are for, name the apps, and ask whether to install them. Only on their yes, for each app:

1. Install with the repo's own package manager: the root `package.json` `packageManager` field, else the lockfile (`pnpm-lock.yaml`, `package-lock.json`, `yarn.lock`, `bun.lock`), else the profile's `commands`. Never add a second lockfile. With pnpm: `pnpm --filter <app package name> add @behivetech/styles @behivetech/tokens @behivetech/get-class-name` (in a single-app repo, `pnpm add ...` at the root); with npm, `npm install ... -w <app>`; with yarn, `yarn workspace <app> add ...`; with bun, `bun add ...` in the app's folder. Add `sass` as a dev dependency the same way when the app has none: the token sheet is SCSS.
2. The token sheet: put `@use "@behivetech/tokens/tokens.scss";` at the top (an app that keeps `@behivetech/cms.base-styles` uses `@behivetech/cms.base-styles/tokens.scss`) of the app's global SCSS file, creating one beside the root layout when it has none (`globals.scss` for Next.js, `src/styles/global.scss` for Astro, `src/index.scss` for Vite).
3. The styles import, once, in the file every page loads, after the import of the global stylesheet from step 2 (its relative path from that file):
   - **Next.js** (App Router): `app/layout.tsx` or `src/app/layout.tsx`. Pages Router: `pages/_app.tsx`.
   - **Astro**: the frontmatter of the base layout every page uses (`src/layouts/...`).
   - **Vite**: the entry the `index.html` loads (`src/main.tsx`).

   ```ts
   import "./globals.scss";
   import "@behivetech/styles/index.css";
   ```
4. Run the app's type check and build (CLAUDE.md, Commands) and fix what the wiring broke.

On a no, leave the apps alone; the frontend agent still checks the catalog and installs a component's package when it reuses one.

## Then the component registry

Read `## Component registry` in CLAUDE.md first: when it already names a registry repo, or says `Component registry: off`, leave it alone (on `--refresh` this is the one place an `off` may be asked about again: mention it in your summary and that they can turn it on by saying so). Otherwise add the section from the template if it's missing. When the repo has no React app, write the one line `- Component registry: off` under it without asking and say so in your summary (it can be turned on later by re-running this skill). When it has one, explain before you ask, in a short message of its own:

- What it is: a separate repo that turns your own components into installable npm packages, each with a docs page. Packages are hard to make by hand, and the template does it for you.
- When it matters: the agents build from the published `@behivetech` components first. When none fits, they propose one to BEhive Tech and build a temporary version so nobody waits. With a registry, that temporary version is a real package any of your apps can install; without one, it lives inside the one app that needed it.
- "No" is a fine answer, and it can change later.

Then ask whether they want their own component registry.

- **No:** replace the list under `## Component registry` with the one line `- Component registry: off`. The agents then build temporary components in the app and don't ask again until this skill is re-run.
- **Yes, and they have one:** write its `owner/repo` and its npm scope.
- **Yes, and they need one:** walk them through `npx create-bht-component-registry <folder> --scope <their npm scope, without the @>` in a folder beside this repo (it asks for anything not passed, installs and builds once), have them create the GitHub repo for it and push, then write its `owner/repo` and scope. The npm organization for the scope is theirs to create on npmjs before the first publish; open a guide for it instead of a one-line instruction.

## Then hosting

Read `## Deploy` in CLAUDE.md first (add it from the template if it's missing). An older `## Deploy and previews` section counts as not chosen: it was written before automatic deploys were turned off. Keep its project, address and preview-protection values, rename it `## Deploy`, and go through this step. When it already names a host, leave it alone; on `--refresh`, only check that a Vercel repo still has automatic deploys off (`vercel.json` beside each Vercel app's `package.json`, with `git.deploymentEnabled` false) and say so in your summary if not. Otherwise, before you ask, explain in a short message of its own:

- What Vercel is: a hosting service that builds the app and puts it on the web, made by the team behind Next.js. It runs Next.js and Astro with no server to manage, and every deploy gets its own preview address.
- Why it's the recommendation: the agents know it best, and its free Hobby plan covers personal, non-commercial projects (a business app needs the paid Pro plan).
- How it will be set up, and why: no automatic builds and no checks or comments on pull requests. Deploys happen only when the owner runs one (`pnpm deploy:preview`, `pnpm deploy:production`, or an optional Deploy workflow they start by hand). Otherwise every push builds every branch and spends build minutes, and the CI it starts spends GitHub Actions credits.

Then ask: host this app on Vercel, set up that way?

- **Yes:** load the `bht-team:setup-guides` skill and walk them through `vercel.md`, part by part. Steps 3, 7 and 9 are yours to do in the repo once they agree: the `vercel` dev dependency, `vercel.json` (copy `${CLAUDE_PLUGIN_ROOT}/templates/vercel.json.template` into each Vercel app's folder) and the two deploy scripts. They do the sign-ins, the link, the dashboard switches and every value. Copy `${CLAUDE_PLUGIN_ROOT}/templates/.github/workflows/deploy.yml` to `.github/workflows/deploy.yml` only if they want the Deploy workflow, and remind them it needs the three secrets by name. Then offer the Vercel plugin for Claude Code, which gives the agents Vercel's deploy, environment-variable, CLI and CI/CD skills; on their yes they run it on their own computer:
  ```
  npx plugins add vercel/vercel-plugin
  ```
  When the guide is done, fill `## Deploy`: `Host: Vercel`, the project and production address, `Automatic deploys: off`, the deploy commands and whether the Deploy workflow is there.
- **No, another host:** write that host's name on the `Host:` line, and the commands they deploy with if they give them; leave the Vercel lines out. The usage budget still applies: nothing deploys on a push without their yes.
- **Not yet:** write `- Host: none yet` and move on.

## Then the branch and release flow

Read the `Flow:` line in CLAUDE.md `## Release and QA` and `branches.flow` in the profile. When either already names a flow, leave it alone (on `--refresh`, check the two agree and the branches exist, and say so in your summary if not). Otherwise, before you ask, explain in a short message of its own:

- How the release train works: everyday work goes into `dev`, one squashed commit per pull request. To ship, a release branch `release/<version>` is cut from `dev` and opened as a pull request into `staging`; the full end-to-end suite runs there once, and staging deploys. Then `staging` is merged into `main`, the live site, after the QA agent's check when it's on. Versions are bumped on the release branch and packages publish when the release reaches `main`.
- Why it's the default: heavy checks and deploys run a few times per release instead of on every merge, so build minutes and GitHub Actions credits last, and the live site changes only when the owner merges a release.
- The simpler choice: for a small repo, everything can go straight into `main`. There's no staging step, no full e2e run and no QA agent, and production deploys when the owner runs a deploy.

Then ask: use the release train (recommended), or main only?

- **Release train:** on their yes, create the branches that don't exist yet from the remote tip of the production branch, never a local ref that may be behind or missing: `git fetch origin <production>`, then `git push origin refs/remotes/origin/<production>:refs/heads/dev`, and the same for `staging`. Load the `bht-team:setup-guides` skill and walk them through `release-train.md` for the rest (the default branch, the merge styles, the rulesets): those are repo settings, so they make them. Record it:
  - in the profile, `branches.flow` `release-train`, `branches.base` `dev`, `branches.staging` `staging`, `branches.production` `main` (or the names they use);
  - in CLAUDE.md `## Release and QA`, `Flow: release train`, `Release branches: release/<version> from dev, into staging`, `Release head branch: staging` and `Release target branch: main`;
  - in `## Deploy`, the `Release deploys:` line for the train.
- **Main only:** `branches.flow` `main-only`, and `branches.base` and `branches.production` both `main`. In CLAUDE.md, `Flow: main only` and `Release branches: none`; remove the release head and target lines. Walk them through the "Main only instead" part of `release-train.md` to protect `main`.

Agents open every pull request against `branches.base`, so from here on feature work targets `dev` on the train. Only the release flow opens a pull request into `staging` or `main`.

## Then the QA agent

The QA agent is opt-in. Read `## Release and QA` in CLAUDE.md first: when it already says `QA agent: on` with every line filled, or `QA agent: off`, leave it alone (on `--refresh`, mention in your summary that QA is off and that they can turn it on by saying so). A section written before these lines existed (it names the app and the three variables but has no `QA agent:` line) is already in use: don't ask again, only ask for its missing lines (the release branches, the notes path) and add `QA agent: on`. With `Flow: main only` there is no release pull request for QA to check: say that in one sentence and offer it only if they keep release branches of their own (then the guide's part A asks which). Otherwise, including when CLAUDE.md has no such section yet (add it from the template), before you ask, explain it in plain words, in a short message of its own:

- Before a release, it opens your staging site in a real browser and signs in with a test account.
- It checks each shipped issue's acceptance criteria and a short smoke checklist, with a screenshot for each check.
- It posts a QA report on the release pull request and adds `qa-passed` or `qa-failed`.
- It never merges: you read the report and decide.
- It needs a staging site, a test account just for QA, and a short notes file about your app, set up once.

Then ask yes or no.

- **No:** replace the section's lines from `QA agent:` down with the one line `- QA agent: off` (the flow lines above it stay), and delete the template's "QA notes" line under "Agent team". Tell them they can turn it on later by saying so during `/bht-team:setup-project --refresh`.
- **Yes:** load the `bht-team:setup-guides` skill and walk them through `qa-agent.md`, part by part. Its part D is yours: copy `${CLAUDE_PLUGIN_ROOT}/templates/qa.md.template` to the notes path they chose (default `apps/<app>/docs/qa.md`, or `docs/qa.md` in a single-app repo) unless a notes file is already there, and fill in what you can read from the code (routes, the sign-in route) with them. When they say the guide is done, write the section: `QA agent: on`, the app under test, the release head and target branches (on the train they're already there from the release flow step, and QA checks the pull request from `staging` into `main`), the notes path, and the three variable names (staging site URL, QA account email, QA account password). Names only: never ask for a value, and never write one anywhere. A line they can't answer yet keeps its `<placeholder>`, and QA stays off until it's filled.

## Then complete the profile

From the report:

- **drift**: a stored value that differs from detection. Show each to the user and change only the ones they confirm.
- **needsOwner**: keys only the user can answer. Ask in one message:
  - The branch keys under `branches.*` come from the release flow step; ask only for what it left out.
  - Data handled: personal, health, payment, children, none?
  - Regimes: GDPR, CCPA, HIPAA, PCI, COPPA, none? Who the users are and where.
  - Vendors that receive personal data. Offer `suggestions.vendors` as a starting list; the user confirms.
  - May Codex see diffs? Say "no" is forced for health data unless a BAA covers OpenAI.
  - Is the Codex GitHub App installed on this repo with automatic reviews off, and does the repo have a Codex cloud environment (chatgpt.com/codex)? Only then may the reviewer ask the App for its code and security reviews where the CLI is missing (`compliance.codexApp`). If so, how many App requests a week the whole ChatGPT account may spend (`compliance.codexAppWeekly`, default 5), and which GitHub users and organisations share that account (`compliance.codexAccounts`, default this repo's owner).
  - Should a Copilot review stand in when Codex is skipped for budget, on either path (`compliance.copilotFallback`)? It spends the owner's Copilot premium requests, and Copilot code review must be enabled for the repo. If yes, add GitHub Copilot to the vendors in the compliance doc (it reads the whole PR).
  - Accessibility target (default WCAG 2.2 AA).
  - PR rules: changeset paths and skip label, QA-notes docs, required labels, the e2e label, and where e2e finds a preview to test against (a preview the owner deployed (`pnpm deploy:preview`), if any).
- Never assume health data is absent: if the user is unsure, ask again rather than default.

Write the answers into `.claude/bht-profile.json`. In a repo with its own copy of the team, add `"$schema"` (relative to `.claude/`) so editors validate it: `"./bht/templates/bht-profile.schema.json"` for a copy from `init` (it has `.claude/bht/manifest.json`), `"./bht-team/templates/bht-profile.schema.json"` for a vendored one (it has `.claude/bht-team/VENDORED`); the schema is in `templates/bht-profile.schema.json` here.

## Then fill the compliance doc

In `.claude/bht-compliance.md`, replace the placeholders:

- Scope from the answers above.
- Data inventory: start from `suggestions.personalFields`. Those are name matches, not facts: list them for the user, keep what they confirm, and ask what is stored where, who reads it, the retention, and what account deletion does.
- Vendors: one row per confirmed vendor, with the fields it receives and its DPA (and BAA) status.
- Leave Repo-specific rules and Accepted exceptions empty unless the user gives some. Never write a real personal value into the doc.

On `--refresh`, keep everything already in the doc; add rows for new fields or vendors the user confirms, and list rows that no longer match the code as questions.

## Then CLAUDE.md

Replace every `<placeholder>` outside `## Deploy`, `## Design`, `## Component registry` and `## Release and QA` (their steps own those sections, except the `Publishes to npm:` line, which is yours: `no` when every workspace package is `"private": true`, otherwise ask the owner and write `yes` with the scope) with the repo's real stack, commands and layout, reading package.json and the existing config to do it. Keep it under 200 lines. If CLAUDE.md already existed, add the "Agent team" and "Repo facts for the agents" sections from the template and leave the rest alone, with one exception: when Commands has no `Lint config:` line, add it from the template and fill it in, on a first run and on `--refresh`, because coding-standards sends the agents there.

Tell the user what was created, what they should check (any command you could not confirm, the compliance answers), and that the profile and compliance doc take effect for the reviewer once merged to the base branch.
