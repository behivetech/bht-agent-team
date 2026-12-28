# Upgrading a profile written by plugin 2.x

Read this when the profile has `"version": 1` or no `version`.

Plugin 2.x wrote profile version 1. A profile with `"version": 1`, or with no `version`, is upgraded here, in the setup conversation. It is never rejected and never rewritten without a yes. Until then no agent is blocked: an old profile is read at safe defaults with a one-line notice, as the guide says ("A profile in the old format").

Read the repo first, as section 1 of `SKILL.md` says. Then, in this order:

1. Carry every version 1 key as the first table says.
2. Find a value for every new key as the second table says, and read the settings plugin 2.x kept in `CLAUDE.md` as the third table says.
3. Propose from the repo, as section 1 of `SKILL.md` does, any other key the old profile lacks and the repo shows: a command with a script of its own, `branches.releasePrefix`, a generator.
4. Ask what is still open: a question of section 3 only for a new key that neither the old profile, the repo nor `CLAUDE.md` answers (this rule replaces each question's own "asked when"), and the house style question of section 4.
5. Show the upgrade and ask for one yes, as "Show it, then ask for one yes" says. This message stands in for sections 2 and 6 of `SKILL.md`. It also carries section 6's Node pin line when the repo has a `package.json` and no pin, or one below the team's Node, and the pin is written on the same yes.
6. Add the profile, and every file the upgrade changes in `CLAUDE.md` or elsewhere, to the list of files setup wrote, and end with section 8 of `SKILL.md`: a branch, a commit of only those files and a pull request.

## Every version 1 key

Each key is kept, renamed or dropped. A kept value that version 2 no longer accepts is shown with the reason, and setup asks for a new one. It is never changed silently.

| Version 1 key | Outcome | Version 2 key | Note |
| --- | --- | --- | --- |
| `$schema` | kept | `$schema` | |
| `version` | kept | `version` | Its value becomes `2`. |
| `branches.*` | kept | `branches.*` | All five keys. |
| `commands.*` | kept | `commands.*` | All ten keys. `commands.lintFile` is new. |
| `e2e.baseUrlEnv` | kept | `e2e.baseUrlEnv` | A value that is not an environment variable name is shown, and setup asks for one. `e2e.tool` is new. |
| `e2e.previewUrl` | kept | `e2e.previewUrl` | |
| `e2e.label` | dropped | - | No label starts e2e any more. A profile of version 2 that still has the key loses it the same way. |
| `generators[].*` | kept | `generators[].*` | Both keys. |
| `prRules.*` | kept | `prRules.*` | All four keys. |
| `compliance.data` | kept | `compliance.data` | `none` beside another class is no longer accepted: setup asks which is true. |
| `compliance.regimes` | kept | `compliance.regimes` | The same: `none` stands alone, and setup asks which is true. |
| `compliance.vendors` | kept | `compliance.vendors` | |
| `compliance.doc` | kept | `compliance.doc` | |
| `compliance.a11y` | renamed | `standards.a11y` | The accessibility level is a house style setting. A value that is not a WCAG version and level is shown, and setup asks for one. |
| `compliance.codexAllowed` | dropped | - | `secondOpinion` does its job. Without the extras plugin, and with `false`, it is `none`. `true` gives `codex` only when `compliance.data` does not list `health`. In every other case nothing is carried and setup asks the second-opinion question: when the key is absent, because a permission nobody gave is not a permission; and when the repo declares health data, whatever the key says, with the question's health warning. |
| `compliance.codexApp` | renamed | `extras.codex.app` | The Codex budget belongs to the extras plugin. |
| `compliance.codexAccounts` | renamed | `extras.codex.accounts` | The same. |
| `compliance.codexAppWeekly` | renamed | `extras.codex.appWeekly` | The same. |
| `compliance.codexPausedUntil` | renamed | `extras.codex.pausedUntil` | The same. |
| `compliance.copilotFallback` | renamed | `extras.codex.copilotFallback` | The same. |

## Every new key, and where its value comes from

| New key | Value proposed |
| --- | --- |
| `packageManager` | From the lockfile. |
| `commands.lintFile` | From the lint config and the installed linter, as section 1 of `SKILL.md` says. With no lint config, or no linter installed, the key is left out and the upgrade message says so. |
| `tracker`, `codeHost` | `github`: plugin 2.x ran on GitHub only. The `origin` remote is shown beside it when it says otherwise. |
| `github` | The access the session has. |
| `design` | From `## Design` in `CLAUDE.md`: `Figma: on` with a file link gives `by: agent` and `file`. Anything else gives `none`. |
| `reviewLogin` | Not proposed: it names a separate account that posts the closing review, and only the owner can say whether there is one (`skills/setup-guides/guides/review-identity.md`). The key is left out. |
| `secondOpinion` | From `compliance.codexAllowed`, as the table above says: carried only from an explicit answer in a repo with no health data, and asked otherwise. |
| `e2e.tool` | `playwright` when the profile has an `e2e` object or `commands.e2e`. With neither, `e2e` is `none`. |
| `qa` | From `## Release and QA` in `CLAUDE.md`: `QA agent: on` with every line filled gives the object. Anything else gives `none`. |
| `hosting` | From the `Host:` and `Deploy:` lines of `## Deploy` in `CLAUDE.md`: the host's name in lower case is `provider`, and of the two commands on the `Deploy:` line the first deploys a preview and the second production. A command with no script of that name in `package.json` is shown as not found and left out unless the person confirms it. `none yet`, or no line, gives `none`. |
| `scanners` | Nothing carried: plugin 2.x had no scanners, so the key is left out (the same as `none`). Setup offers it last, as the scanners question, and the owner turns on what they name. |
| `components` | `behivetech` when an app depends on an `@behivetech` component or base package, not `@behivetech/blocks.core` or `@behivetech/blocks.builder` (those are the styling tool, and a repo can style with them on any component source): the repo already chose it, and the yes to the upgrade confirms it. Otherwise the components question. |
| `standards.off` | `[]`, because plugin 2.x held every repo to the whole style. Setup then asks the house style question, with `adopt` as its default. |
| `standards.i18n` | The library the app depends on. With none, the house style question decides: `lingui` on adopt, `none` on keep. |

## The lines in `CLAUDE.md` that the profile supersedes

Plugin 2.x kept some settings in `CLAUDE.md`. The profile holds them now, so each is read once, shown, and removed from `CLAUDE.md` on the same yes that writes the profile. Reason: a setting written in two places is wrong in one of them sooner or later.

| In `CLAUDE.md` | Becomes | What is removed |
| --- | --- | --- |
| `## Commands`: the `Install:`, `Dev:`, `Unit tests:`, `Lint:`, `E2E:` and `Full gate before a PR:` lines | `commands.install`, `commands.dev`, `commands.test` and `commands.testOne` (the one-package form on the `Unit tests:` line), `commands.lint` and `commands.typecheck` (the `types:` part of the `Lint:` line), `commands.e2e` and `e2e.baseUrlEnv` (the `base URL env var:` part), and `commands.verify`, each only where the profile has no value: a value in the profile wins, and both are shown when they differ | those lines, shown first in the list of removals. The `Lint config:` line stays, and the template's line saying the commands are in the profile takes their place |
| `## Design`: the `Figma:` and `Design file:` lines | `design`: `Figma: on` with a link gives `by: agent` and `file`; anything else gives `none` | those two lines, and the heading with them when nothing of the person's own is left under it |
| `## Deploy`: the `Host:` and `Deploy:` lines | `hosting.provider`, `hosting.previewCommand` and `hosting.productionCommand`; `none yet`, or no line, gives `none` | those two lines |
| `## Release and QA`: the `Flow:`, `Release branches:`, `Release head branch:` and `Release target branch:` lines | `branches.flow` (`release train` is `release-train`, `main only` is `main-only`), `branches.staging` (the head branch), `branches.production` (the target branch), and from the `Release branches:` line `branches.releasePrefix` and `branches.base`, each only where the profile has no value: a value in the profile wins, and both are shown when they differ. A prefix of `release/` is the default and is not written | those four lines |
| `## Release and QA`: the `QA agent:`, `App under test:`, `QA notes:` lines and the three variable lines | `qa`: `QA agent: on` with every line filled gives the object (`app`, `notes`, `baseUrlEnv`, `emailEnv`, `passwordEnv`); anything else gives `none` | those six lines |

Everything else in `CLAUDE.md` stays as it is: the `Lint config:` line, `## Projects`, `## Component registry`, the `Publishes to npm:` line, the rest of `## Deploy`, and whatever the person wrote. Show the exact lines before removing them, and remove only those.

## Show it, then ask for one yes

Before anything is written, list what would change, then show the whole new profile, then ask once. The counts are of the lines listed under each heading; "kept" counts the keys.

```text
Upgrade of .claude/bht-profile.json from version 1 to version 2. Nothing has been changed yet.

Renamed (2)
  compliance.a11y            ->  standards.a11y             "WCAG 2.2 AA"
  compliance.codexAppWeekly  ->  extras.codex.appWeekly     5
Dropped (2)
  compliance.codexAllowed    true    secondOpinion takes its place (added below)
  e2e.label                  run-e2e no label starts e2e any more
Added (13)
  packageManager     pnpm                 pnpm-lock.yaml
  tracker, codeHost  github               the origin remote
  design             by: agent            CLAUDE.md, ## Design
  ...
Kept as they are (14), and version becomes 2: branches, commands, e2e, compliance.data, compliance.regimes, compliance.vendors
Removed from CLAUDE.md, because the profile now holds them:
  ## Commands          - Install: `pnpm install`
                       - Unit tests: `pnpm test`
                       - Lint: `pnpm lint`; types: `pnpm check-types`
  ## Design            - Figma: on
                       - Design file: https://www.figma.com/design/abc123/app
  ## Deploy            - Host: Vercel
                       - Deploy: `pnpm deploy:preview` and `pnpm deploy:production`
Not set: commands.lintFile (a lint config, but no linter installed yet: run setup again after installing)

<the whole new profile, as JSON>
<one line for each step that is none, as in section 6 of SKILL.md>

Write this?
```

- **Yes:** write the profile, in the form section 6 of `SKILL.md` gives, and remove the listed lines from `CLAUDE.md`. Then go on to section 7.
  An upgrade always writes over an existing profile. Say before you write it that the lint-config guard will block the write (the profile is lint config to the guard, because the lint hook runs its command), and give the two ways through: the person sets `BHT_ALLOW_LINT_CONFIG=1` in the environment Claude Code starts from and restarts it, or they save the profile you showed themselves. Either way the new or changed profile must be merged on the base branch and fetched before the lint hook uses it: the hook now uses the profile as merged on the base branch and fetched locally (the remote's default branch, `refs/remotes/origin/HEAD`, or the base branch that profile names), so a new or changed `lintFile` takes effect only after the pull request is merged and `git fetch` has run, and until then it runs nothing and logs one line. A repo with no `origin/HEAD` needs `git remote set-head origin --auto` once. On a disk whose file names are not compared byte for byte (macOS and Windows defaults, APFS normalisation) with git's default ref files, someone who can push a branch named like the base branch but for case can replace the local `origin/main` once it is fetched and so choose the command's text; the hook catches the two names only while git still lists both. Migrating with `git refs migrate --ref-format=reftable` (git 2.46 or later; not with linked worktrees; tools on a library without reftable cannot open the repo) closes it and is optional. It also needs git 2.38 or later and does nothing in a submodule. The hook ties only the command's text to the base branch: the linter, its configuration and any program the command names inside the repo are the checked-out branch's, and in a repo's own copy of the team the hook scripts and `.claude/settings.json` are branch content too. It cannot stop someone who can write to the base branch, or to the local remote-tracking ref or tags (`git update-ref refs/remotes/origin/main ...` from a shell).
- **No, or anything that is not a yes:** write nothing. The version 1 profile and `CLAUDE.md` stay as they are.

The house style question (section 4 of `SKILL.md`) is asked during an upgrade too, before the upgrade is shown, with `adopt` as its default: plugin 2.x held every repo to the whole style, so adopting changes nothing, and the question is the person's first chance to keep their own conventions. A renamed value is carried as it is: `standards.a11y` keeps the level the old profile named and does not go back to the default.

## An example

A version 1 profile:

```json
{
  "version": 1,
  "branches": {
    "base": "dev",
    "production": "main",
    "flow": "release-train",
    "staging": "staging"
  },
  "commands": {
    "install": "pnpm install",
    "test": "pnpm test",
    "lint": "pnpm lint",
    "typecheck": "pnpm check-types",
    "e2e": "pnpm test:e2e",
    "verify": "pnpm verify"
  },
  "e2e": {
    "baseUrlEnv": "PLAYWRIGHT_BASE_URL",
    "label": "run-e2e"
  },
  "compliance": {
    "data": ["personal"],
    "regimes": ["GDPR"],
    "vendors": ["Clerk", "Neon"],
    "codexAllowed": true,
    "codexAppWeekly": 5,
    "a11y": "WCAG 2.2 AA"
  }
}
```

The same profile after the upgrade:

```json
{
  "version": 2,
  "packageManager": "pnpm",
  "commands": {
    "install": "pnpm install",
    "test": "pnpm test",
    "lint": "pnpm lint",
    "lintFile": "node_modules/.bin/eslint --no-warn-ignored --max-warnings 0 {file}",
    "typecheck": "pnpm check-types",
    "e2e": "pnpm test:e2e",
    "verify": "pnpm verify"
  },
  "branches": {
    "base": "dev",
    "production": "main",
    "flow": "release-train",
    "staging": "staging"
  },
  "tracker": "github",
  "codeHost": "github",
  "github": "gh",
  "design": {
    "by": "agent",
    "file": "https://www.figma.com/design/abc123/app"
  },
  "secondOpinion": {
    "tool": "codex"
  },
  "e2e": {
    "tool": "playwright",
    "baseUrlEnv": "PLAYWRIGHT_BASE_URL"
  },
  "qa": "none",
  "hosting": {
    "provider": "vercel",
    "previewCommand": "pnpm deploy:preview",
    "productionCommand": "pnpm deploy:production"
  },
  "components": "behivetech",
  "standards": {
    "off": [],
    "a11y": "WCAG 2.2 AA",
    "i18n": "react-intl"
  },
  "compliance": {
    "data": ["personal"],
    "regimes": ["GDPR"],
    "vendors": ["Clerk", "Neon"]
  },
  "extras": {
    "codex": {
      "appWeekly": 5
    }
  }
}
```
