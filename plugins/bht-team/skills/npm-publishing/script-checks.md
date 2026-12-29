# What the publish scripts check before and during a publish

Read this when you run `npm-publish-batches.sh` or `npm-trust-all.sh` (part C or part D of the skill), when a run stops and says it refused a checkout, a registry or a `publishConfig` key, or when you change either script.

## The checks, in the order they run

- The checkout is checked before any package manager runs, and a dry run of a checkout that fails the check lists nothing and says so in one line (listing runs the manager in that checkout, which executes the checkout's own hooks).
- It then shows each package's registry first (the one its `publishConfig.registry`, scope or manager config names, read as the manager reads it from the package's folder) and refuses any that is not https://registry.npmjs.org unless you pass `--registry-ok <host>` (a bare host means https; put `http://` in front of the host and port to allow plain http).
- It refuses a `publishConfig` key other than `access`, `tag`, `provenance` and `registry` (a `@scope:registry` key there sends a publish elsewhere, and `directory` publishes another folder's name and version, which nothing checked; publish such a package by hand), and a config file in a package's folder that names a registry.
- Each publish passes the registry both as the default and as the package's scope registry, and before it the manager's own dry run says where the package would go: a different answer stops the run, and so does a dry run that names another package or version than the one listed (bun's dry run prints no package line, so nothing is compared there; yarn 4 has no dry run, so its configuration is read again; yarn 1 takes the scope registry from the environment).
- An escaped key in a config file (such as `regi\u0073try`) is decoded before the check, and a `bunfig.toml` is refused on a Python older than 3.11.
- A workspace folder outside the repo is refused, and so is a `package.json` that is a link out of it.
- A dry run asks npm which versions are published, so it needs the registry to be reachable; offline, it says so in one line.
- `npm-trust-all.sh` has the same checks.
- Tried against a local throwaway registry with each manager the scripts support (a config that sends a package to another registry was refused, or sent to the checked one, every time); never against npmjs.
