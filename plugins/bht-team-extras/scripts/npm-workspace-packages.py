#!/usr/bin/env python3
"""What the npm publishing scripts ask about a repo: its package manager and its public packages.

Usage: npm-workspace-packages.py <manager | list | production-branch | registry> [repo folder]

  manager            the package manager: `packageManager` in .claude/bht-profile.json, else the lockfile
  list               one line per public package: name, version, folder, registry it overrides or "-" (tab-separated)
  production-branch  `branches.production` from the profile, or nothing
  registry           the registry the manager publishes to, from its own configuration

The packages come from the manager's own listing (pnpm, npm and yarn each have a command); bun has none,
so its `workspaces` globs in package.json are read. The root package is listed when it is public, as pnpm does.
Python 3 standard library only.
"""
import glob
import json
import os
import subprocess
import sys

MANAGERS = ("npm", "pnpm", "yarn", "bun")
LOCKFILES = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun"), ("bun.lockb", "bun"),
             ("package-lock.json", "npm"), ("npm-shrinkwrap.json", "npm"))


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def profile(root):
    data = read_json(os.path.join(root, ".claude", "bht-profile.json"))
    return data if isinstance(data, dict) else {}


def manager(root):
    named = profile(root).get("packageManager")
    if named in MANAGERS:
        return named
    for lockfile, name in LOCKFILES:
        if os.path.exists(os.path.join(root, lockfile)):
            return name
    fail("Cannot tell the package manager: the profile (.claude/bht-profile.json) has no `packageManager` of npm, pnpm, yarn or bun, and there is no lockfile. Set it in the profile.")


def run(root, *command):
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True)
    except OSError:
        fail("%s is not installed, and the profile names it as the package manager." % command[0])
    if done.returncode != 0:
        fail("`%s` failed, so the packages could not be listed:\n%s" % (" ".join(command), done.stderr.strip()))
    return done.stdout


def json_in(text):
    """The JSON a command printed, even with a banner line before it or a trailer after it."""
    start, end = text.find("{"), text.rfind("}")
    first_list = text.find("[")
    if first_list != -1 and (start == -1 or first_list < start):
        start, end = first_list, text.rfind("]")
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        fail("The package manager's listing was not JSON:\n%s" % text.strip()[:400])


def globs(root, patterns):
    """Workspace folders from `workspaces` globs, as bun reads them: * is one folder, ** is any depth, ! removes."""
    found, removed = [], set()
    for pattern in patterns:
        negate = pattern.startswith("!")
        for path in glob.glob(os.path.join(root, pattern.lstrip("!"), ""), recursive=True):
            folder = os.path.normpath(path)
            if "node_modules" in folder.split(os.sep) or not os.path.isfile(os.path.join(folder, "package.json")):
                continue
            (removed.add if negate else found.append)(folder)
    return [folder for folder in found if folder not in removed]


def workspace_patterns(root):
    declared = (read_json(os.path.join(root, "package.json")) or {}).get("workspaces") or []
    return declared.get("packages", []) if isinstance(declared, dict) else declared


def folders(root, name):
    if name == "pnpm":
        return [entry["path"] for entry in json_in(run(root, "pnpm", "-r", "ls", "--depth", "-1", "--json"))]
    if name == "npm":
        found = [entry["path"] for entry in json_in(run(root, "npm", "query", ".workspace"))]
        if not found and workspace_patterns(root):
            fail("npm lists no workspaces: it reads them from node_modules, so run `npm install` first.")
        return found
    if name == "yarn":
        version = run(root, "yarn", "--version").strip()
        if version.startswith("1."):
            info = json_in(run(root, "yarn", "--silent", "workspaces", "info"))
            return [os.path.join(root, entry["location"]) for entry in info.values()]
        lines = [line for line in run(root, "yarn", "workspaces", "list", "--json").splitlines() if line.strip()]
        return [os.path.join(root, json.loads(line)["location"]) for line in lines]
    return globs(root, workspace_patterns(root))


def public_packages(root, name):
    seen, out = set(), []
    for folder in [root] + folders(root, name):
        folder = os.path.realpath(folder)
        data = read_json(os.path.join(folder, "package.json")) or {}
        if folder in seen or data.get("private") or not data.get("name") or not data.get("version"):
            continue
        seen.add(folder)
        override = (data.get("publishConfig") or {}).get("registry") or "-"
        out.append((data["name"], data["version"], folder, override))
    return out


def registry(root, name):
    if name == "yarn":
        berry = not run(root, "yarn", "--version").strip().startswith("1.")
        return run(root, "yarn", "config", "get", "npmRegistryServer" if berry else "registry").strip()
    return run(root, "npm", "config", "get", "registry").strip()


def main(argv):
    if not argv or argv[0] not in ("manager", "list", "production-branch", "registry"):
        fail(__doc__.strip())
    root = os.path.realpath(argv[1] if len(argv) > 1 else ".")
    if argv[0] == "production-branch":
        branch = (profile(root).get("branches") or {}).get("production")
        print(branch if isinstance(branch, str) else "")
    elif argv[0] == "manager":
        print(manager(root))
    elif argv[0] == "registry":
        print(registry(root, manager(root)))
    else:
        for entry in public_packages(root, manager(root)):
            print("\t".join(entry))


if __name__ == "__main__":
    main(sys.argv[1:])
