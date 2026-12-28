# Pinning Node and the package manager

Read this when you change or review where Node or the package manager is pinned, a workflow's `setup-node` step, a deployed app's `engines.node`, `check:versions`, or an upgrade of the toolchain.

## One pin for the toolchain

**Group:** `toolchainPins`. **Reason:** cost. With one pin a CI run fails for the code and not for a version that differs between machines, so no run is spent finding that out. With the group off, the pins are not asked for and a hardcoded version is not raised. Pinning the actions a workflow uses is a security check and stays.

- Node is pinned once, in `package.json#devEngines.runtime`. **The team's Node is 26, the current LTS**: this is the one place that names the version, and setup, the tools guide and the installer's advice follow it.
  - Workflows read it with `actions/setup-node` (v6.3.0 or later) and `node-version-file: package.json`. A hardcoded `node-version` is a must-fix while the group is on.
  - Vercel takes only a major: each deployed app's `engines.node` names it (for example `26.x`), and it overrides the dashboard setting.
  - There is no `.nvmrc`. `check:versions` (or the repo's equivalent) compares the pin with the `engines.node` of every deployed app. A published package's `engines.node` minimum (such as `>=18`) is left alone. Setup tells them apart this way: `private: true`, or a host config such as `vercel.json`, means a deployed app; a package with a `publishConfig`, or without `private`, is published.
- The package manager is pinned once too, in `packageManager` in `package.json`: the one the profile's `packageManager` names.
  - What a package manager does with these pins, and where it trips turbo, is in the turborepo skill ("Toolchain"), for the manager that skill is written with.
- Upgrade the toolchain in an order where nothing breaks, one moving part per step. Test each against the others (turbo with the package manager, the lockfile format with `turbo prune`) before the next.

**Holds in every repo, whatever `toolchainPins` says:** a pin that lowers Node can lose the hybrid post-quantum key exchange on outbound TLS (Neon names Node 24.5 and newer as able to offer it); the security-standards skill, "Post-quantum", says how that is raised.
