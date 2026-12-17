---
name: turborepo
description: 'How to work in a Turborepo monorepo correctly, written with pnpm - workspace layout and internal packages, turbo.json tasks (dependsOn, persistent, package configurations, env and strict mode), inputs and outputs, --affected and --filter, local and remote caching, transit nodes, prune, generators and watch. Complements ci-cd-standards, which says when and where checks run. Applies only to a repo that uses Turborepo (a turbo.json at its root): frontend, backend and reviewer load it there, for any change to turbo.json, a package''s package.json or the workspace layout.'
user-invocable: false
---

# Turborepo

Written from the official docs (https://turborepo.dev/docs) for turbo 2.11 with pnpm (checked November 2026). Read the repo's `turbo` version first; on another major version, read the docs before relying on a rule here. ci-cd-standards decides when each check runs and how hooks and CI scope it; this skill is how turbo itself works.

**This skill applies only to a repo that uses Turborepo** (a `turbo.json` at its root). No agent preloads it: frontend, backend and reviewer load it when the repo has that file, because it is long, and wrong for a repo without turbo.

**pnpm is the package manager this skill is written with. It is suggested for a new monorepo and never required.** Reason: every command, the workspace file and the toolchain notes below were checked with pnpm, so in a pnpm repo they can be followed as written. In a repo on another package manager (`packageManager` in the profile), the turbo rules hold as they are, and each pnpm line is read as that manager's own: its workspace list, its lockfile, its command for adding a dependency. Never change a repo's package manager to follow this skill.

## Workspaces

- `pnpm-workspace.yaml` lists `apps/*` and `packages/*`: apps and services in `apps/`, libraries and tooling in `packages/`. A folder is a package only with a `package.json`. No nested globs like `apps/**`; group as `packages/group/*` with no `package.json` at the group level.
- The root `package.json` is `"private": true`, declares the package manager, has `turbo` as a dev dependency (`pnpm add turbo --save-dev --workspace-root`), and its scripts call turbo (`"build": "turbo run build"`). Commit `pnpm-lock.yaml`: turbo reads it to map internal dependencies. Ignore `.turbo` in git.
- Each package has a unique, namespaced `name`, entry points in `exports`, and imports other packages by name with `"workspace:*"`, never with `../` into another package's folder. A dependency is installed in the package that uses it; only repo tooling sits at the root.
- One purpose per package. Shared code doesn't live in an app, and an app is never a dependency of another package.
- Internal packages come in three kinds: **just-in-time** (`exports` points at `src/`, no build, the consumer's bundler compiles it, nothing to cache), **compiled** (a `tsc` or bundler build into `dist/`, `exports` with `types` and `default`, `dist/**` in `outputs`), and **publishable** (released with changesets).

## Tasks in turbo.json

- `"$schema": "https://turborepo.dev/schema.json"`. Each key under `tasks` matches a `package.json` script name; a task must be defined here to run.
- `dependsOn`: `"^build"` runs `build` in the package's dependencies first; `"build"` runs it in the same package first; `"utils#build"` waits on one package's task. A task key `"web#lint"` applies to one package only, `"//#lint:root"` to a root script.
- An empty `"build": {}` runs everything in parallel and caches no files: a build almost always needs `"dependsOn": ["^build"]` and `outputs`.
- `persistent: true` for long-running tasks (dev servers); nothing may depend on one. `cache: false` for dev and deploy. `interactive` needs `persistent`. `with: ["api#dev"]` starts another task beside this one. `interruptible: true` lets `turbo watch` restart it.
- **Package configurations:** a `turbo.json` in a package starts with `"extends": ["//"]` and may only set `tasks`. Its arrays replace the root's unless `"$TURBO_EXTENDS$"` comes first. Check the merged result with `--dry=json` (`resolvedTaskDefinition`).
- **Environment:** strict mode is the default, so a task sees only the variables it declares (plus `PATH`, `SHELL`, `SYSTEMROOT`). `env` (per task, hashed, `*` and `!` allowed), `globalEnv` (hashed into every task), `passThroughEnv` and `globalPassThroughEnv` (available, not hashed). `NEXT_PUBLIC_*`, `VITE_*`, `PUBLIC_*` and `EXPO_PUBLIC_*` count as declared. A variable that changes the output but isn't declared gives stale cache hits, so declare it.
- turbo doesn't load `.env` files. Put `.env*` in the task's `inputs` (or `globalDependencies`) so a change is hashed, keep one per app rather than one at the root, and never `export X=` inside a script.

## Inputs and outputs

- `outputs` are globs relative to the package. With none, only logs are cached and a cache hit restores no files. Next.js: `[".next/**", "!.next/cache/**", "!.next/dev/**"]`; most others: `["dist/**"]`.
- `inputs` default to every git-tracked file in the package. Setting `inputs` replaces that default and stops respecting `.gitignore`, so extend it instead: `["$TURBO_DEFAULT$", "!README.md"]`. `package.json`, `turbo.json` and the lockfile are always inputs. `$TURBO_ROOT$` starts a path at the repo root.
- A build that passes on a cache miss and fails on a cache hit has wrong `outputs`.

## Choosing packages: --affected and --filter

- `--affected` is `--filter=...[main...HEAD]`: a package with any changed file runs all its tasks, and its dependents too. Set `TURBO_SCM_BASE` and `TURBO_SCM_HEAD` for another range (ci-cd-standards says which base hooks and CI use). A clone too shallow to find the base counts every package as changed: in GitHub Actions, `actions/checkout` with `fetch-depth: 0` and `filter: blob:none`.
- `turbo query affected --exit-code` exits 1 when something is affected, 0 when nothing is, 2 on an error.
- `--filter` (`-F`): `ui` by name, `./apps/*` by folder (`{./apps/*}` when combined), `[HEAD^1]` or `[a...b]` by changes, `...pkg` adds its dependents, `pkg...` its dependencies, `^` with `...` leaves the package itself out, `!` excludes. Several filters are a union. `pkg#task` runs one task in one package; `--only` skips its dependencies. With `--affected` and `--filter` together you get the intersection.

## Caching

- A cache hit restores the outputs and replays the logs. The local cache is `.turbo/cache`. Tasks must be deterministic for this to be safe.
- What misses for every task: a change to the root `turbo.json`, a lockfile change to the root package's own dependencies, a change to `globalDependencies` or `globalEnv`, to `--env-mode`, `--framework-inference` or `--cache-dir`, or passthrough args after `--`. What misses for one package (and the packages that depend on it): its `turbo.json`, its `package.json`, the lockfile entries of its dependencies, its source files. So a dependency bump in one package does not invalidate the whole cache.
- `--force` skips reading the cache and still writes it. `--cache=local:rw,remote:r` sets each cache's access. `--dry=json` shows hashes, inputs and env without running; `--summarize` writes a run summary to `.turbo/runs`, and diffing two summaries shows why a hash changed.
- Remote cache: `turbo login` and `turbo link` locally; in CI the `TURBO_TOKEN` and `TURBO_TEAM` secrets (by name, never the value). `remoteCache.signature: true` with `TURBO_REMOTE_CACHE_SIGNATURE_KEY` signs artifacts. Logs travel through the cache, so a task never prints a secret.

## Transit nodes

Checks that need no build of their dependencies (type checks, lint) should run in parallel and still be invalidated when a dependency changes:

```json
{
  "tasks": {
    "transit": { "dependsOn": ["^transit"] },
    "check-types": { "dependsOn": ["transit"] }
  }
}
```

`transit` matches no script, so it runs nothing; it only ties the dependency graph into the hash. `"^check-types"` would be correct but serial; `{}` is parallel but gives stale hits after a breaking change in a dependency. The name is free as long as no script uses it.

## Toolchain

ci-cd-standards ("One pin for the toolchain") says where Node and the package manager are pinned. These notes are what pnpm does with those pins, and where it trips turbo.

- `pnpm runtime set node <version>` writes the Node pin (`package.json#devEngines.runtime`). The team sets repos up for Node 26, the current LTS, so the example is `pnpm runtime set node 26`. pnpm downloads that version, runs every script on it and records it in the lockfile.
- pnpm switches itself to the version `packageManager` pins.
- Wherever turbo runs, pnpm 12 or later must be a native install (the install script, `npm i -g`, or `pnpm/action-setup`). A pnpm 12 reached by self-switching or Corepack is a shebang-less placeholder that turbo cannot start (`ENOEXEC`, "Exec format error").
- pnpm 11's native package has no Intel-Mac (darwin-x64) build. An Intel Mac runs a pnpm-11-pinned repo through the JS package, and moves to native only when the pin moves to 12.
- `pnpm turbo` can print warnings ahead of turbo's JSON. That is why ci-cd-standards has `--dry=json` parsed from the turbo binary itself.

## Other commands

- Use `turbo run <task>` in scripts and CI (`turbo <task>` is the same, but may clash with a future subcommand). `--continue=dependencies-successful` keeps going past failures that don't block; `--concurrency` defaults to 10.
- `turbo prune <app> --docker` writes `out/json/` (manifests), `out/full/` (source) and a pruned lockfile: copy the manifests and lockfile, install, then copy the source and build. It doesn't copy `globalDependencies` files.
- `turbo gen workspace` creates or copies a package; custom generators live in `turbo/generators/config.ts` (Plop, with `@turbo/gen`). Where the repo has its own generators (CLAUDE.md lists them), use those.
- `turbo watch <tasks>` reruns tasks in dependency order as files change; a task that writes git-tracked files can loop.
- `turbo boundaries` (experimental) flags imports from outside a package's folder and of undeclared dependencies, with optional tag rules.
- When a turbo.json change is meant to change what runs, prove it with `--dry=json` (ci-cd-standards has the probes), never by reading the config alone.
