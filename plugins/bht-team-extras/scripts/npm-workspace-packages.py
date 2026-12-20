#!/usr/bin/env python3
"""What the npm publishing scripts ask about a repo: its package manager, its public packages and where each goes.

Usage: npm-workspace-packages.py <manager | list | production-branch | is-npmjs | allowed> [repo folder | registry URL [host ...]]

  manager            the package manager: `packageManager` in .claude/bht-profile.json, else `packageManager` in
                     package.json, else the lockfile
  list               one line per public package, tab-separated: name, version, folder, the registry it would be
                     published to, where that registry was set, and `npmjs` or `other`
  production-branch  `branches.production` from a profile read on standard input, or nothing
  is-npmjs           exit 0 when the URL is the npm registry over https (registry.npmjs.org), else 1
  allowed            exit 0 when the URL is that registry, or its host name (and port, when one is given) is one of the hosts

The packages come from the manager's own listing (pnpm, npm and yarn each have a command); bun has none, so its
`workspaces` globs in package.json are read. The root package is listed when it is public, as pnpm does. Only
folders inside the repo are read, and a package whose name or version is not a valid npm one is refused, since both
end up on a command line. The registry of each package is resolved the way its manager resolves it: `publishConfig`
in the package, then the registry set for its scope, then the manager's publish registry. When two places disagree
and one is not npmjs, the one that is not is the answer, so a registry set anywhere is never missed.
Python 3 standard library only.
"""
import glob
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlsplit

MANAGERS = ("npm", "pnpm", "yarn", "bun")
LOCKFILES = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun"), ("bun.lockb", "bun"),
             ("package-lock.json", "npm"), ("npm-shrinkwrap.json", "npm"))
NPMJS = "https://registry.npmjs.org/"
# registry.yarnpkg.com is yarn's own name for the npm registry.
NPMJS_HOSTS = ("registry.npmjs.org", "registry.yarnpkg.com")
NAME = re.compile(r"^(?:@[a-z0-9~][a-z0-9._~-]*/)?[a-z0-9~][a-z0-9._~-]*\Z")
VERSION = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?\Z")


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
    """The package manager, in the order the installer reads it: the profile, package.json, then the lockfile."""
    named = profile(root).get("packageManager")
    if named in MANAGERS:
        return named
    declared = (read_json(os.path.join(root, "package.json")) or {}).get("packageManager")
    if isinstance(declared, str) and declared.split("@")[0] in MANAGERS:
        return declared.split("@")[0]
    for lockfile, name in LOCKFILES:
        if os.path.exists(os.path.join(root, lockfile)):
            return name
    fail("Cannot tell the package manager: the profile (.claude/bht-profile.json) has no `packageManager` of npm, pnpm, yarn or bun, "
         "package.json has no `packageManager`, and there is no lockfile. Set it in the profile.")


_answers = {}


def ask(root, *command):
    """`run`, once per command: a manager's configuration is the repo root's, whichever package is asked about."""
    if (root, command) not in _answers:
        _answers[(root, command)] = run(root, *command)
    return _answers[(root, command)]


def run(root, *command):
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True)
    except OSError:
        fail("`%s` is not installed on this computer, and this repo needs it: its package manager, or what the publish scripts ask about the registry." % command[0])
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


def is_npmjs(url):
    """The npm registry over https: the scheme and the host name compared exactly, never as text in the URL."""
    url = (url or "").strip()
    if not url or any(ch.isspace() or ord(ch) < 32 for ch in url):
        return False
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    return parts.scheme == "https" and parts.hostname in NPMJS_HOSTS and port in (None, 443) and parts.username is None and parts.password is None


def allowed(url, hosts):
    """npmjs over https, or a registry whose host name (and port, when the owner named one) the owner listed."""
    if is_npmjs(url):
        return True
    try:
        parts = urlsplit((url or "").strip())
        port = parts.port
    except ValueError:
        return False
    if not parts.hostname or parts.scheme not in ("http", "https") or parts.username is not None or parts.password is not None:
        return False
    return any(host.lower() == parts.hostname or (":" in host and host.lower() == "%s:%s" % (parts.hostname, port)) for host in hosts)


def config_value(text):
    value = (text or "").strip()
    return None if value in ("", "undefined", "null") else value


def quoted(text):
    match = re.search(r'"([^"]*)"|\'([^\']*)\'', text)
    return (match.group(1) if match and match.group(1) is not None else match.group(2)) if match else None


def bunfig(scope):
    """The registry bun's own config names: [install] registry, or the scope's entry under [install.scopes]. bunfig.toml is read
    from the project, the home folder and $XDG_CONFIG_HOME, with the few lines it needs matched by hand (no TOML parser is in
    older Pythons)."""
    found = []
    places = [os.path.join(os.getcwd(), "bunfig.toml"), os.path.join(os.path.expanduser("~"), ".bunfig.toml")]
    if os.environ.get("XDG_CONFIG_HOME"):
        places.append(os.path.join(os.environ["XDG_CONFIG_HOME"], ".bunfig.toml"))
    for path in places:
        try:
            lines = open(path, encoding="utf-8").read().splitlines()
        except OSError:
            continue
        section = ""
        for line in lines:
            line = line.split("#")[0].strip()
            header = re.match(r"^\[([^\]]+)\]$", line)
            if header:
                section = header.group(1).strip()
                continue
            key = re.match(r'^("[^"]+"|\'[^\']+\'|[\w@./-]+)\s*=\s*(.*)$', line)
            if not key:
                continue
            name, value = key.group(1).strip("\"'"), key.group(2)
            url = quoted(value) if value.startswith(('"', "'")) else (quoted(value[value.find("url"):]) if "url" in value else None)
            if url and section == "install" and name == "registry":
                found.append((url, "`registry` under [install] in %s" % path))
            elif url and section == "install.scopes" and scope and name.lstrip("@") == scope.lstrip("@"):
                found.insert(0, (url, "the `%s` scope under [install.scopes] in %s" % (scope, path)))
    return found


def registry_for(root, name, folder, data):
    """(registry, where it was set) for one package: publishConfig, then its scope's registry, then the manager's."""
    scope = name.split("/")[0] if name.startswith("@") else None
    found = []
    publish = (data.get("publishConfig") or {}).get("registry")
    if isinstance(publish, str) and publish:
        found.append((publish, "`publishConfig.registry` in %s" % os.path.join(folder, "package.json")))
    berry = False
    if name_of(root) == "yarn":
        berry = not ask(root, "yarn", "--version").strip().startswith("1.")
    if berry:
        mine = {}
        if scope:
            text = ask(root, "yarn", "config", "get", "npmScopes", "--json").strip()
            scopes = json_in(text) if text.startswith("{") else {}
            mine = scopes.get(scope[1:]) or {} if isinstance(scopes, dict) else {}
        for key in ("npmPublishRegistry", "npmRegistryServer"):
            if config_value(mine.get(key)):
                found.append((mine[key], "`npmScopes.%s.%s` in yarn's configuration" % (scope[1:], key)))
        for key in ("npmPublishRegistry", "npmRegistryServer"):
            value = config_value(ask(root, "yarn", "config", "get", key))
            if value:
                found.append((value, "`%s` in yarn's configuration" % key))
    else:
        tools = [("npm", "npm config get")]
        if name_of(root) == "pnpm":
            tools.append(("pnpm", "pnpm config get"))
        if name_of(root) == "yarn":
            tools.append(("yarn", "yarn config get"))
        for tool, label in tools:
            for key in (["%s:registry" % scope] if scope else []) + ["registry"]:
                value = config_value(ask(root, *label.split(), key))
                if value:
                    found.append((value, "`%s` (%s)" % (key, label)))
        if name_of(root) == "bun":
            found.extend(bunfig(scope))
    chosen = next((entry for entry in found if not is_npmjs(entry[0])), None) or (found[0] if found else (NPMJS, "the default"))
    return (NPMJS if is_npmjs(chosen[0]) else chosen[0].strip()), chosen[1]


_manager = []


def name_of(root):
    if not _manager:
        _manager.append(manager(root))
    return _manager[0]


def inside(root, folder):
    return os.path.commonpath([os.path.realpath(root), folder]) == os.path.realpath(root)


def public_packages(root, name):
    real_root = os.path.realpath(root)
    seen, out = set(), []
    for listed in [root] + folders(root, name):
        folder = os.path.realpath(listed)
        if not inside(real_root, folder):
            fail("The workspace folder %s is outside this repo (it resolves to %s), so it was not read and nothing was published: "
                 "a workspace is a folder inside the repo." % (listed, folder))
        if "\t" in folder or "\n" in folder:
            fail("The workspace folder %r has a tab or a line break in its name, which the publish scripts cannot pass on safely." % folder)
        data = read_json(os.path.join(folder, "package.json")) or {}
        if folder in seen or data.get("private") or not data.get("name") or not data.get("version"):
            continue
        seen.add(folder)
        if not isinstance(data["name"], str) or len(data["name"]) > 214 or not NAME.match(data["name"]):
            fail("%s names a package %r, which is not a valid npm package name (lowercase letters, digits and - . _ ~, with an optional "
                 "@scope/). Nothing was published." % (os.path.join(folder, "package.json"), data["name"]))
        if not isinstance(data["version"], str) or not VERSION.match(data["version"]):
            fail("%s has the version %r, which is not a valid version (like 1.2.3). Nothing was published." % (os.path.join(folder, "package.json"), data["version"]))
        url, where = registry_for(real_root, data["name"], folder, data)
        if "\t" in url or "\n" in url or "\t" in where:
            fail("The registry %r has a tab or a line break in it. Nothing was published." % url)
        out.append((data["name"], data["version"], folder, url, where, "npmjs" if is_npmjs(url) else "other"))
    return out


def main(argv):
    if not argv or argv[0] not in ("manager", "list", "production-branch", "is-npmjs", "allowed"):
        fail(__doc__.strip())
    if argv[0] == "is-npmjs":
        sys.exit(0 if len(argv) > 1 and is_npmjs(argv[1]) else 1)
    if argv[0] == "allowed":
        sys.exit(0 if len(argv) > 1 and allowed(argv[1], argv[2:]) else 1)
    if argv[0] == "production-branch":
        try:
            data = json.load(sys.stdin)
        except ValueError:
            data = {}
        branch = (data.get("branches") or {}).get("production") if isinstance(data, dict) else None
        print(branch if isinstance(branch, str) else "")
        return
    root = os.path.realpath(argv[1] if len(argv) > 1 else ".")
    os.chdir(root)
    if argv[0] == "manager":
        print(manager(root))
    else:
        for entry in public_packages(root, name_of(root)):
            print("\t".join(entry))


if __name__ == "__main__":
    main(sys.argv[1:])
