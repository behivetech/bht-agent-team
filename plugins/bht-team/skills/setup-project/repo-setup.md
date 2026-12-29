# Once the profile is written

Read this when the profile is written and you reach section 7 of `SKILL.md`: the labels, the board, the templates and docs, and what each answer sets in motion.

The profile says which tools the repo uses. The workflow also needs a few things in the repo and on the code host: the workflow labels, the feature issue template, the profile's guide, the compliance doc and a starter `CLAUDE.md`. Setup creates them here, in the conversation.

Three rules for everything below:

- **Show it before you write it.** For a file: its path and what goes in it, or the lines that would change in a file that exists. For the labels: the list. Then ask, and write only what the person says yes to. Reason: these land in the person's repo and on their code host.
- **Never replace what the person wrote.** A file of their own with the same name is left as it is, and you say so.
- **Keep the list.** Each file written or changed here goes on the list setup keeps (`SKILL.md`, section 8), and nothing here is committed on its own: section 8 puts them all on one branch with one pull request at the end. Reason: one pull request is easier for the person to review than a scatter of files.
- **Nothing here blocks.** A step you cannot do in this session (no access to the code host, a missing sign-in) is skipped with one line that says how to do it later.

The team's templates are in `${CLAUDE_PLUGIN_ROOT}/templates`.

## GitHub, directly

This section is the only place where setup talks to GitHub itself. Creating the workflow labels and listing or creating a board are setup's own steps: the tracker seam leaves them out on purpose (the seams skill, What is outside the seams), because they happen once per repo, here, and no agent repeats them. Everything else the team needs from GitHub is an operation of that skill. Nothing outside this section runs a GitHub command. It applies when the profile's `tracker` is `github`; with an adapter, skip it with one line that points to the `Setup` part of the adapter file, which says what must exist before the first call. Use the access the profile's `github` key names: with `gh`, the commands below; with `connector`, the connector's own tools for the same thing. When the session has neither, or the connector has no tool for a step, skip that step with one line saying what to do by hand. With an adapter no GitHub label is created and no project sync workflow or its secret is installed. The adapter's own labels are made by the Tracker question in `questions.md`, once the owner says yes.

**The workflow labels.** The agents keep an issue's status in labels, so the labels must exist before the first issue is planned.

1. Read `${CLAUDE_PLUGIN_ROOT}/templates/labels.json`: each label has a name, a color and a description (`humanOnly` marks the two gate labels only a person sets; it changes nothing here). Create all of them, whatever the profile says: a step that is `none` today then needs no second visit when it is turned on.
2. Read the labels the repo has: `gh label list --repo <owner/repo> --limit 200 --json name,color,description`.
3. Show three lists: labels to create, labels that exist under the same name and would get the team's color and description, and labels already right. Ask whether to go on.
4. On a yes, one command per label: `gh label create "<name>" --repo <owner/repo> --color <color> --description "<description>" --force`.

A label that fails is reported with its name and the reason (the signed-in account needs write access to the repo: setup-guides `github.md`, part A), and the others go on. Without access, list the label names and say they can be added under Issues, then Labels, or by running setup again.

**The board.** A board is optional, and it is not a profile key: the repo's `CLAUDE.md` names it under `## Projects`. Ask whether the repo plans in a GitHub Project.

- To list the owner's Projects: `gh project list --owner <owner> --format json --jq '.projects[] | "\(.number)\t\(.title)"'`. It needs the `project` scope and cannot run in a cloud session: there, ask for the Project's address instead.
- Ask which Project or Projects the repo plans in, what each covers (everything, or which modules or paths) and the milestone names in use. Never record a Project the person did not name.
- When none fits and they want one, only on their yes: `gh project create --owner "<owner>" --title "$(cat title.txt)" --format json --jq .number` (the title is written to `title.txt` as the seams skill's `github.md` says), then `gh project link <number> --owner "<owner>" --repo "<repo name>"`. In a cloud session, walk them through setup-guides `github.md`, part F.
- Placing issues on the board from a cloud session works only through the extras plugin's server, which starts the project sync workflow and needs the `BHT_PROJECT_TOKEN` repo secret (setup-guides `github.md`, part E). Without that server a cloud session skips placement with a note that says how to place the issues later. Only when they plan from cloud sessions with the extras plugin, and on their yes, copy `${CLAUDE_PLUGIN_ROOT}/templates/.github/workflows/bht-project-sync.yml` to `.github/workflows/bht-project-sync.yml` and the extras plugin's `project-sync.py` (its `bht-team-extras:extras-scripts` skill gives the path) to `.github/bht-project-sync.py`. The workflow runs only when it is started.
- When they say no board: that is a full answer. Record it as the one line `- Projects: none`, written exactly so (planning-breakdown, Projects, defines it), under `## Projects` in the starter `CLAUDE.md` below (or, when `CLAUDE.md` exists and its section holds the placeholder, show that change first like any other), and say that running setup again names a board. On a re-run, a section that says `Projects: none` is answered: do not ask again unless the person brings it up.
- Otherwise suggest the free baseline: in the Project, **Workflows**, then **Auto-add to project**, with the filter `is:issue label:epic`.

## The files

**The feature issue template.** Copy `${CLAUDE_PLUGIN_ROOT}/templates/.github/ISSUE_TEMPLATE/feature.yml` to `.github/ISSUE_TEMPLATE/feature.yml`.

- No file there: add it.
- A file whose first line is the team's marker, `# bht-team issue template`: it is the team's own copy, so replace it with the current one and say so.
- Any other file: it is the person's own. Leave it as it is, say so, and name the team's template so they can copy over what they want.

**The profile's guide.** Copy `${CLAUDE_PLUGIN_ROOT}/templates/bht-profile.md.template` to `.claude/bht-profile.md`. It is the team's file: replace an older copy.

**The compliance doc.** When `.claude/bht-compliance.md` is missing, create it from `${CLAUDE_PLUGIN_ROOT}/templates/bht-compliance.md.template` and fill it in with the person:

- Scope from the data answers in the profile.
- Data inventory: search the repo's data models for fields whose names suggest personal data (an email, a name, a phone, an address, a birth date, an IP). Those are name matches, not facts: list them, keep what the person confirms, and ask what is stored where, who reads it, the retention, and what account deletion does.
- Vendors: one row per confirmed vendor, with the fields it receives and its DPA (and BAA) status.
- Leave Repo-specific rules and Accepted exceptions empty unless the person gives some. Never write a real personal value into the doc.

When the doc exists, keep everything in it; add rows for new fields or vendors the person confirms, and list rows that no longer match the code as questions.

**A starter `CLAUDE.md`.** When the repo has none, create it from `${CLAUDE_PLUGIN_ROOT}/templates/CLAUDE.md.template` and replace every `<placeholder>` with the repo's real stack and layout, read from `package.json` and the existing config. Do not write the repo's commands into `CLAUDE.md`: the profile holds them under `commands`, no agent reads them from anywhere else, and a second record can disagree with it. Keep it under 200 lines.

- `Publishes to npm:` is `no` when the package, or every workspace package, is `"private": true`; otherwise ask, and write `yes` with the scope.
- A placeholder the repo has no value for is not filled with a guess: delete its line, and say in your summary which lines you left out.
- `## Component registry` is kept only when `components` is `behivetech`; with any other value leave the section out.
- `## Projects` gets one row per Project the person named above. When the person says the repo plans without a board, replace the placeholder table with the one line `- Projects: none` (like `Component registry: off`, it records a choice, so welcome and planning do not report a missing board), and say that naming a Project here later is all it takes. When the question was not answered, leave the placeholder as it is and say that planning goes on without one: it means "not set up yet".
- When `CLAUDE.md` already exists, add the "Agent team" and "Repo facts for the agents" sections from the template and leave the rest alone, with one exception: when Commands has no `Lint config:` line, add it from the template and fill it in, because coding-standards sends the agents there.
- The template holds no setting the profile holds. Do not write the design choice, the QA settings, the host or the branch flow into `CLAUDE.md`: each lives in the profile, in one place.

## What the answers set in motion

Each of these follows from an answer in the profile. Offer it, and do it only on a yes. A step whose key is `none` has nothing here.

**The branch flow** (`branches.flow`). With `release-train`: create the branches that do not exist yet, from the remote tip of the production branch, never from a local ref that may be behind or missing: `git fetch origin <production>`, then `git push origin refs/remotes/origin/<production>:refs/heads/dev`, and the same for `staging`. The default branch, the merge styles and the rulesets are repo settings, so the person makes them: load the `bht-team:setup-guides` skill and walk them through `release-train.md`. With `main-only`, walk them through the "Main only instead" part of that guide to protect `main`.

**Design by the agent** (`design.by` is `agent`). Load the `bht-team:setup-guides` skill and walk them through `figma.md`: the account, the connector and the design file. When they give you the file's link, add it to the profile as `design.file`, shown first like any change. For more than one file, each with what it covers, add the list as `design.files` instead. When they chose the `@behivetech` Figma library (`design.library` is `linked` or `duplicated`, or they said yes and have no link yet), walk them through `figma.md`, part D: duplicating the Community kit, publishing the copy and enabling the library in the file are their steps, and there is no link for the Community listing yet (the guide says where it will be written, never invent one). Add `design.library` to the profile when they give the link, shown first like any change. When the repo has a theme export (a JSON file a person downloaded from the theme builder, or made in their own tool), ask for its path and add it as `design.theme`; part E of the guide says what it is. Setup writes neither the file nor a link of its own. Then offer the ux agent's setup mode, which seeds the file with no issue (the variables from the theme, the styles, the components the app already uses from `components`, and an audit, taking from the library what it has), only when the profile on the base branch already has `design.by: agent`. When it does not yet (a first run: the profile is in this setup's pull request), say: merge the setup pull request, then run setup again to seed the design file. When it does, on a yes hand over to the `ux` agent in setup mode, one design file at a time with `design.files`. Never run it without a yes.

**QA** (`qa` is an object). Copy `${CLAUDE_PLUGIN_ROOT}/templates/qa.md.template` to the path `qa.notes` names, unless a notes file is already there, and fill in what you can read from the code (the routes, the sign-in route) with the person. The staging site, the QA account, the labels and the variables are in setup-guides `qa-agent.md`; walk them through it part by part. Names only: never ask for a variable's value.

**Hosting on Vercel** (`hosting.provider` is `vercel`). Load the `bht-team:setup-guides` skill and walk them through `vercel.md`, part by part. Step 3, the Vercel command line tool, is a suggestion: say what it is for and let them add it themselves; setup installs no tool. Steps 7 and 9 are yours once they agree: `vercel.json` (copy `${CLAUDE_PLUGIN_ROOT}/templates/vercel.json.template` into each Vercel app's folder) and the two deploy scripts. They do the sign-ins, the link, the dashboard switches and every value. Copy `${CLAUDE_PLUGIN_ROOT}/templates/.github/workflows/deploy.yml` to `.github/workflows/deploy.yml` only if they want the Deploy workflow, and remind them it needs the three secrets by name. The template is the pnpm version, and its header marks the four places that name pnpm: with `packageManager: pnpm` in the profile copy it as it is, and with npm, yarn or bun change those four places to that manager's own, as the header says, then show the file before you write it like any other. The `vercel` tool is run in the form that fails when it is not installed and never downloads it, because that step holds the deploy token. With `packageManager: none` do not copy it, and say in one line that the workflow needs a package manager to install the Vercel tool. Then you may suggest the Vercel plugin for Claude Code, with the reason: it gives the agents Vercel's deploy, environment-variable, CLI and CI/CD skills. They install it themselves, on their own computer, if they want it; you never run it:

```
npx plugins add vercel/vercel-plugin
```

In `CLAUDE.md` under `## Deploy`, record the project, the production address and that automatic deploys are off. With another provider there is nothing to set up here: the usage budget still applies, and the reviewer flags an automatic deploy unless `manualDeploys` is off.

A repo whose owner wants the host to deploy on its own (a build on every push or merge) says so in the profile: `manualDeploys` in `standards.off`, written only when they ask for it. Say what it costs first: every push then spends the host's build minutes. Then skip step 7 of `vercel.md`, record automatic deploys as on under `## Deploy`, and say what the setting does not do: an agent still deploys only when a person gives it permission for that one deploy, and no setting grants that.

**Components from the BEhive registry** (`components` is `behivetech`). Two things follow, and only for this value.

*The base packages.* The published `@behivetech` components need two base packages in each app that renders them: `@behivetech/styles` (one stylesheet with every component's CSS) and `@behivetech/tokens` (the token sheet the components read). Find the repo's React apps on Next.js, Astro or Vite: an app whose `package.json` has a `next`, `astro` or `vite` dependency and also `react` (an Astro app also needs `@astrojs/react`). A Vue or Svelte app on Vite, an Astro site without React, or a package that lists `vite` only for its tests is not one. Neither is an Expo or React Native app (`expo` or `react-native` among its dependencies, no `next`, `astro` or `vite`): the two packages are the web's stylesheet and token sheet, and the blocks builder writes each token's value into the native styles itself, so the app needs neither. Say so in one line ("This React Native app needs no base package: the block builder writes the token values into its native styles") and add nothing. Setup does not wire a web build of an Expo app; when it has one (`react-native-web` among its dependencies), say that in the same line and leave it to the person. Skip an app that already depends on both (`@behivetech/cms.base-styles`, the older package with the same token sheet, counts for `@behivetech/tokens` until it's deprecated: leave it in place), and skip this when there is no such app.

Otherwise say in one or two plain sentences what the packages are for, name the apps, and ask whether to add them. They are the app's own dependencies, chosen with `components: behivetech`, not a tool for setup. Only on their yes, for each app:

1. Add them with the repo's own package manager, the profile's `packageManager`. Never add a second lockfile. With pnpm: `pnpm --filter <app package name> add @behivetech/styles @behivetech/tokens` (in a single-app repo, `pnpm add ...` at the root); with npm, `npm install ... -w <app>`; with yarn, `yarn workspace <app> add ...`; with bun, `bun add ...` in the app's folder. Add `sass` as a dev dependency the same way when the app has none: the token sheet is SCSS.
2. The token sheet: put `@use "@behivetech/tokens/tokens.scss";` at the top (an app that keeps `@behivetech/cms.base-styles` uses `@behivetech/cms.base-styles/tokens.scss`) of the app's global SCSS file, creating one beside the root layout when it has none (`globals.scss` for Next.js, `src/styles/global.scss` for Astro, `src/index.scss` for Vite).
3. The styles import, once, in the file every page loads, after the import of the global stylesheet from step 2 (its relative path from that file):
   - **Next.js** (App Router): `app/layout.tsx` or `src/app/layout.tsx`. Pages Router: `pages/_app.tsx`.
   - **Astro**: the frontmatter of the base layout every page uses (`src/layouts/...`).
   - **Vite**: the entry the `index.html` loads (`src/main.tsx`).

   ```ts
   import "./globals.scss";
   import "@behivetech/styles/index.css";
   ```
4. Run the profile's `commands.typecheck` and `commands.build` and fix what the wiring broke. A command the profile does not name is skipped with one line.

On a no, leave the apps alone. `components` is still `behivetech`, because that was their answer to another question, so the frontend agent still checks the catalog and adds a component's package, with the base packages it needs, in the change that first reuses one. When the no means they do not want the `@behivetech` components at all, that is the Components answer: offer to change `components` to their own library or to `none`, shown first like any change to the profile, and then no agent searches the catalog or installs one of its packages.

*A component registry of their own.* Read `## Component registry` in `CLAUDE.md` first: when it already names a registry repo, or says `Component registry: off`, leave it alone (on a later run this is the one place an `off` may be mentioned again: say in your summary that they can turn it on by saying so). Otherwise add the section from the template if it is missing. When the repo has no React app, write the one line `- Component registry: off` under it without asking and say so in your summary. When it has one, explain before you ask, in a short message of its own:

- What it is: a separate repo that turns your own components into installable npm packages, each with a docs page. Packages are hard to make by hand, and the template does it for you.
- When it matters: the agents build from the published `@behivetech` components first. When none fits, they propose one to BEhive Tech and build a temporary version so nobody waits. With a registry, that temporary version is a real package any of your apps can install; without one, it lives inside the one app that needed it.
- "No" is a fine answer, and it can change later.

Then ask whether they want their own component registry.

- **No:** replace the list under `## Component registry` with the one line `- Component registry: off`. The agents then build temporary components in the app and don't ask again until this skill is re-run.
- **Yes, and they have one:** write its `owner/repo` and its npm scope.
- **Yes, and they need one:** give them `npx create-bht-component-registry <folder> --scope <their npm scope, without the @>` to run in a folder beside this repo (`npx` because it comes with Node, and the new repo has no package manager of its own yet; it asks for anything not passed, installs and builds once). They run it, you do not. Have them create the repo for it on the code host and push, then write its `owner/repo` and scope. The npm organization for the scope is theirs to create on npmjs before the first publish; open a guide for it instead of a one-line instruction.

With any other value of `components` there is nothing to ask and nothing to write: the registry flow belongs to the BEhive registry.

## A step only the person can do

A sign-in, a token, a secret, an account or a setting on the code host goes through the `bht-team:setup-guides` skill: open the matching guide and walk them through it, then run its check. Never a one-line instruction, and never ask for a secret's value in chat.
