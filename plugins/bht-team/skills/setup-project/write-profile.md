# The Node pin, and writing over a profile that exists

Read this when you show the profile in section 6 of `SKILL.md`: how the profile is written, the Node pin line for a repo with a `package.json`, and the lint-config guard before you write `.claude/bht-profile.json` in a repo that already has one.

## How the profile is written

- Write JSON with a two-space indent and one key per line, a list of plain values on one line, in the order of the schema, so a change to the profile is one line in a diff.
- Write the keys that were read or answered, and leave out a key that has no value.
- Every value must be one the schema accepts: check each against the guide's tables before you show it.

## The Node pin line

- When the repo has a `package.json` (or is new and its stack will be JavaScript) and section 1 of `SKILL.md` found no Node pin, or one below the team's Node, show under it one line for the pin, naming each file it would change.
- Never show it for a repo without a `package.json` that is not a JavaScript starter: it has no Node to pin.
- One pin, in one place, as `ci-cd-standards` says: what is written is what the repo already has, updated in place, so that two pins never disagree.
  - `devEngines.runtime` in the root `package.json`: the entry whose `name` is `node` gets the team's major as its `version`. With none, add `"devEngines": { "runtime": { "name": "node", "version": "26" } }`, or add an entry to the array when `runtime` is one (a `bun` entry stays as it is).
  - `engines.node` of a deployed app: the team's major with `.x` (`26.x`), because the host reads it. Of a published package: left alone.
  - `.nvmrc` and `.node-version`: always removed, since the proposal always writes `devEngines.runtime` and there is one pin.
  - Name the files in the line, for example: "Node is not on the team's Node: I would set `devEngines.runtime` in `package.json` to Node 26 and remove `.nvmrc`."
- The pin goes with the yes below, and never when the person declines it.
- Tell them in the summary to run the repo's own install (`npm install`, `pnpm install`, `yarn install` or `bun install`) after the pin is written, or to leave it to the next build agent, so that the lockfile matches, since pnpm records the runtime in it; setup runs no install itself.

## A profile that exists: the lint-config guard

- When the repo already has `.claude/bht-profile.json`, say before you write it that the lint-config guard will block the write (the profile is lint config to the guard, because the lint hook runs its command), and give the two ways through: the person sets `BHT_ALLOW_LINT_CONFIG=1` in the environment Claude Code starts from and restarts it, or they save the profile you showed themselves.
- Either way the new or changed profile must be merged on the base branch and fetched before the lint hook uses it: the hook now uses the profile as merged on the base branch and fetched locally (the remote's default branch, `refs/remotes/origin/HEAD`, or the base branch that profile names), so a new or changed `lintFile` takes effect only after the pull request is merged and `git fetch` has run, and until then it runs nothing and logs one line.
- A repo with no `origin/HEAD` needs `git remote set-head origin --auto` once.
- On a disk whose file names are not compared byte for byte (macOS and Windows defaults, APFS normalisation) with git's default ref files, someone who can push a branch named like the base branch but for case can replace the local `origin/main` once it is fetched and so choose the command's text; the hook catches the two names only while git still lists both.
- Migrating with `git refs migrate --ref-format=reftable` (git 2.46 or later; not with linked worktrees; tools on a library without reftable cannot open the repo) closes it and is optional.
- It also needs git 2.38 or later and does nothing in a submodule.
- The hook ties only the command's text to the base branch: the linter, its configuration and any program the command names inside the repo are the checked-out branch's, and in a repo's own copy of the team the hook scripts and `.claude/settings.json` are branch content too.
- It cannot stop someone who can write to the base branch, or to the local remote-tracking ref or tags (`git update-ref refs/remotes/origin/main ...` from a shell).
- A first profile in a repo that has none is not blocked, and is committed with the rest in section 8 of `SKILL.md`.
- Its `lintFile` runs only after that pull request is merged on the base branch and fetched, so the lint hook does nothing in the meantime.
