#!/usr/bin/env python3
"""What the npm publishing scripts ask about a repo: its package manager, its public packages and where each goes.

Usage: npm-workspace-packages.py <manager | list | production-branch | is-npmjs | allowed | verify | yarn-path> [repo folder | registry URL [host ...]]

  manager            the package manager: `packageManager` in .claude/bht-profile.json, else `packageManager` in
                     package.json, else the lockfile
  list               one line per public package, tab-separated: name, version, folder, the registry it would be
                     published to, where that registry was set, and `npmjs` or `other`
  production-branch  `branches.production` from a profile read on standard input, or nothing
  is-npmjs           exit 0 when the URL is the npm registry over https (registry.npmjs.org), else 1
  allowed            exit 0 when the URL is that registry, or it matches one of the hosts (`host[:port]` means https only; write
                     `http://host[:port]` to allow plain http)
  verify             <repo> <package folder> <registry>: for yarn 4, which has no dry run, resolve the package's registry again,
                     with the publish environment set, and exit 1 when it is not the registry that was checked
  yarn-path          the `yarnPath` release file a yarn repo commits, or nothing

The packages come from the manager's own listing (pnpm, npm and yarn each have a command); bun has none, so its
`workspaces` globs in package.json are read. The root package is listed when it is public, as pnpm does. Only
folders inside the repo are read, and a package whose name or version is not a valid npm one is refused, since both
end up on a command line. The registry of each package is resolved the way its manager resolves it, with the manager's
own configuration read from the package's folder, as the publish will run there: `publishConfig.registry` in the package,
then the registry set for its scope, then the manager's publish registry. Any other `publishConfig` key is refused (a
`@scope:registry` key there sends a publish elsewhere), and so is a config file (.npmrc, .yarnrc, .yarnrc.yml,
bunfig.toml) in a package's folder, or in a folder between it and the repo root, that names a registry or scopes. Where
two places name different registries and one is not npmjs, that is refused as a conflict (yarn 4 excepted: it has one
documented order, which is followed). Escapes in a key (such as `regi\\u0073try`) are decoded before the check, and a bunfig.toml
is refused on a Python older than 3.11, which has no TOML reader. Python 3 standard library only.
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


def ask(folder, *command):
    """`run`, once per folder and command. The folder is the package's: the publish runs there, so its configuration is read there."""
    if (folder, command) not in _answers:
        _answers[(folder, command)] = run(folder, *command)
    return _answers[(folder, command)]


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
    """npmjs over https, or a registry the owner listed. `host[:port]` allows https only; `http://host[:port]` or
    `https://host[:port]` allows that scheme. The host name (and the port, when one is given) is compared exactly."""
    if is_npmjs(url):
        return True
    try:
        parts = urlsplit((url or "").strip())
        port = parts.port
    except ValueError:
        return False
    if not parts.hostname or parts.scheme not in ("http", "https") or parts.username is not None or parts.password is not None:
        return False
    for entry in hosts:
        scheme, _, rest = entry.lower().rpartition("://")
        scheme = scheme or "https"
        if scheme != parts.scheme:
            continue
        if rest == parts.hostname or (":" in rest and rest == "%s:%s" % (parts.hostname, port)):
            return True
    return False


def config_value(text):
    value = (text or "").strip()
    return None if value in ("", "undefined", "null") else value


def quoted(text):
    match = re.search(r'"([^"]*)"|\'([^\']*)\'', text)
    return (match.group(1) if match and match.group(1) is not None else match.group(2)) if match else None


def url_of(value):
    if isinstance(value, str):
        return value
    return value.get("url") if isinstance(value, dict) and isinstance(value.get("url"), str) else None


def read_bunfig(path):
    """bunfig.toml as a dict, read with Python's own TOML parser (3.11 and later). A bunfig.toml that exists is refused on an
    older Python: a parser of this script's own would read only the forms it knows, and could read a registry as if there were none."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return {}
    try:
        import tomllib
    except ImportError:
        fail("%s exists, and this computer's Python is older than 3.11, which cannot read it safely. Nothing was published: use Python 3.11 or newer." % path)
    try:
        data = tomllib.loads(text)
    except ValueError:
        fail("%s is not valid TOML, so the registry bun would use could not be read. Nothing was published." % path)
    refuse_dollar_keys(data, path)
    return data


def refuse_dollar_keys(node, path):
    """bun replaces `$NAME` with an environment variable in a key or a table name as well as a value, so a `$` in any key of any
    bunfig.toml this script reads (a table name is a key too) means it cannot know which setting the key names. A `$` in a value
    (`token = "$NPM_TOKEN"`) is ordinary and passes."""
    if isinstance(node, dict):
        for key, value in node.items():
            if "$" in key:
                fail("%s has `$` in a key or a table name. bun replaces `$NAME` with an environment variable there, so the script "
                     "cannot be sure which settings the file names, and nothing was published: write the key without `$`, or publish "
                     "by hand." % path)
            refuse_dollar_keys(value, path)
    elif isinstance(node, list):
        for item in node:
            refuse_dollar_keys(item, path)


def bunfig(root, scope):
    """The registries bun's own config names, in bun's order: the scope's entry under install.scopes, then install.registry."""
    found = []
    places = [os.path.join(root, "bunfig.toml"), os.path.join(os.path.expanduser("~"), ".bunfig.toml")]
    if os.environ.get("XDG_CONFIG_HOME"):
        places.append(os.path.join(os.environ["XDG_CONFIG_HOME"], ".bunfig.toml"))
    for path in places:
        install = (read_bunfig(path) or {}).get("install")
        if not isinstance(install, dict):
            continue
        scopes = install.get("scopes") if isinstance(install.get("scopes"), dict) else {}
        for key, value in scopes.items():
            if scope and key.lstrip("@") == scope.lstrip("@") and url_of(value):
                found.append((url_of(value), "the `%s` scope under install.scopes in %s" % (scope, path)))
        if url_of(install.get("registry")):
            found.append((url_of(install["registry"]), "`registry` under [install] in %s" % path))
    return found


CONFIG_FILES = (".npmrc", ".yarnrc", ".yarnrc.yml", "bunfig.toml")
# `directory` is not accepted: pnpm publishes the package.json inside that folder, whose name and version nothing here checks.
PUBLISH_KEYS = ("access", "tag", "provenance", "registry")


def check_publish_config(folder, data):
    config = data.get("publishConfig")
    if config is None:
        return
    if not isinstance(config, dict):
        fail("%s has a `publishConfig` that is not an object. Nothing was published." % os.path.join(folder, "package.json"))
    for key in config:
        if key not in PUBLISH_KEYS:
            fail("%s has `publishConfig.%s`, which this script does not read: a key such as `@scope:registry` sends a publish to another "
                 "registry than the one it checked. Only %s are accepted. Remove it, or publish this package by hand. Nothing was published."
                 % (os.path.join(folder, "package.json"), key, ", ".join(PUBLISH_KEYS)))


ESCAPE = re.compile(r"\\(?:u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8})|x([0-9A-Fa-f]{2}))")


def unescaped(text):
    """The text with \\uXXXX, \\UXXXXXXXX and \\xNN escapes decoded, as YAML, TOML and .npmrc readers do in a key (`regi\\u0073try` is
    `registry`). Both forms are searched, so a file that hides a word this way is refused like one that spells it out."""
    def one(match):
        try:
            return chr(int(match.group(1) or match.group(2) or match.group(3), 16))
        except (ValueError, OverflowError):
            return match.group(0)
    return text + "\n" + ESCAPE.sub(one, text)


def check_folder_config(root, folder):
    """A config file in the package's folder, or between it and the repo root, that names a registry: refused, since which
    manager reads it, and whether it beats the root's, differs by manager and version."""
    here = folder
    while here != root and os.path.commonpath([root, here]) == root:
        for name in CONFIG_FILES:
            path = os.path.join(here, name)
            try:
                with open(path, encoding="utf-8", errors="replace") as handle:
                    text = handle.read()
            except OSError:
                continue
            # YAML decodes many escapes inside double quotes (a backslash before a line break joins two lines into one key), and where
            # a key may start is the whole YAML grammar; which escapes bun's own TOML reader decodes is not something this script can
            # ask. So no scanner guesses: a backslash anywhere in a YAML or TOML file is refused. The .npmrc and .yarnrc forms have only
            # the escapes `unescaped` decodes that can spell a letter.
            if name.endswith((".yml", ".toml")) and "\\" in text:
                fail("%s has a backslash in it. YAML and TOML decode a backslash inside quotes, so the script cannot be sure which "
                     "settings the file names, and nothing was published: write the file without a backslash, move the setting to the "
                     "repo root, or publish this package by hand." % path)
            # npm, pnpm and yarn 1 put an environment variable's value where a key says ${NAME}, so a key can be spelled by one.
            # bun expands $NAME and ${NAME} in bunfig.toml, in a key or a table name as well as a value, so there a bare `$` is refused.
            if name == "bunfig.toml" and "$" in text:
                fail("%s has `$` in it. bun replaces `$NAME` with an environment variable, in a key or a table name as well as a value, so "
                     "the script cannot be sure which settings the file names, and nothing was published: move the setting to the repo "
                     "root, or publish this package by hand." % path)
            if "${" in text:
                fail("%s has `${` in it. A package manager replaces that with an environment variable, in a key as well as a value, so "
                     "the script cannot be sure which settings the file names, and nothing was published: move the setting to the repo "
                     "root, or publish this package by hand." % path)
            if re.search(r"registry|scopes", unescaped(text), re.I):
                fail("%s names a registry (or scopes). A package's own config file is not read by this script's check the way the "
                     "publish may read it, so nothing was published: move the setting to the repo root, or publish this package by hand." % path)
        here = os.path.dirname(here)


def registry_for(root, name, folder, data):
    """(registry, where it was set) for one package: publishConfig, then its scope's registry, then the manager's."""
    scope = name.split("/")[0] if name.startswith("@") else None
    check_publish_config(folder, data)
    check_folder_config(root, folder)
    found = []
    publish = (data.get("publishConfig") or {}).get("registry")
    if isinstance(publish, str) and publish:
        found.append((publish, "`publishConfig.registry` in %s" % os.path.join(folder, "package.json")))
    kind = name_of(root)
    berry = kind == "yarn" and not ask(folder, "yarn", "--version").strip().startswith("1.")
    if berry:
        # yarn 4's one documented order: publishConfig, the scope's publish registry, the scope's registry, the publish registry, the registry.
        mine = {}
        if scope:
            text = ask(folder, "yarn", "config", "get", "npmScopes", "--json")
            # The JSON is read wherever it starts (a line printed before it must not read as "no scope registries"), and
            # anything that is not an object stops the run.
            scopes = json_in(text)
            if not isinstance(scopes, dict):
                fail("yarn's answer to `yarn config get npmScopes --json` was not a JSON object, so the registries set per scope could not "
                     "be read. Nothing was published:\n%s" % text.strip()[:400])
            mine = scopes.get(scope[1:]) or {}
            if not isinstance(mine, dict):
                fail("yarn's `npmScopes.%s` is not an object, so its registry could not be read. Nothing was published." % scope[1:])
        for key in ("npmPublishRegistry", "npmRegistryServer"):
            if config_value(mine.get(key)):
                found.append((mine[key], "`npmScopes.%s.%s` in yarn's configuration" % (scope[1:], key)))
        for key in ("npmPublishRegistry", "npmRegistryServer"):
            value = config_value(ask(folder, "yarn", "config", "get", key))
            if value:
                found.append((value, "`%s` in yarn's configuration" % key))
        chosen = found[0] if found else (NPMJS, "the default")
    else:
        # npm's `config` refuses to run inside a workspace folder, and from it the repo's .npmrc is not read, while a publish
        # from that folder does read it: so npm is asked at the repo root. A config file in the package's own folder was refused above.
        tools = [("npm", ["npm", "config", "get"], [], root)]
        if kind == "pnpm":
            tools.append(("pnpm", ["pnpm", "config", "get"], [], folder))
        if kind == "yarn":
            tools.append(("yarn", ["yarn", "config", "get"], [], folder))
        by_scope, by_default = [], []
        for tool, command, tail, where in tools:
            for key in (["%s:registry" % scope] if scope else []) + ["registry"]:
                value = config_value(ask(where, *(command + [key] + tail)))
                if value:
                    (by_scope if key != "registry" else by_default).append((value, "`%s` (%s)" % (key, " ".join(command))))
        if kind == "bun":
            for entry in bunfig(root, scope):
                (by_scope if "scope" in entry[1] else by_default).append(entry)
        # A scope's own registry beats the default one in all four managers. Where the tools that were asked do not agree
        # about the one that applies, or a publishConfig registry says something else, nothing is guessed.
        applies = by_scope or by_default
        norm = lambda url: url.strip().rstrip("/").lower()
        asked = {norm(entry[0]) for entry in applies}
        if len(asked) > 1:
            fail("%s: its registry is set to places that disagree (%s). Nothing was published: leave one."
                 % (name, "; ".join("%s -> %s" % (entry[1], entry[0]) for entry in applies)))
        if found and any(norm(entry[0]) != norm(found[0][0]) and not is_npmjs(entry[0]) for entry in by_scope + by_default):
            fail("%s: `publishConfig.registry` says %s, but the configuration says %s. Which one a publish uses depends on the manager, so "
                 "nothing was published: leave one." % (name, found[0][0], "; ".join("%s -> %s" % (entry[1], entry[0]) for entry in by_scope + by_default)))
        chosen = found[0] if found else (applies[0] if applies else (NPMJS, "the default"))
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
        manifest = os.path.join(folder, "package.json")
        if os.path.islink(manifest) and not inside(real_root, os.path.realpath(manifest)):
            fail("%s is a symbolic link to %s, outside this repo, so it was not read and nothing was published." % (manifest, os.path.realpath(manifest)))
        data = read_json(manifest) or {}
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


def yarn_path(root):
    """The `yarnPath` of .yarnrc.yml: a yarn release committed in the repo, which is what runs when yarn is run here."""
    try:
        with open(os.path.join(root, ".yarnrc.yml"), encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return ""
    found = re.search(r"^yarnPath:\s*(.+?)\s*$", text, re.M)
    return (quoted(found.group(1)) or found.group(1)) if found else ""


def verify(root, folder, registry):
    """yarn 4 has no dry run, so: resolve the package's registry again, with the environment the publish will have."""
    os.environ["YARN_NPM_PUBLISH_REGISTRY"] = registry
    data = read_json(os.path.join(folder, "package.json")) or {}
    got, where = registry_for(root, data.get("name", ""), os.path.realpath(folder), data)
    if got.rstrip("/").lower() != registry.rstrip("/").lower():
        fail("%s would be published to %s (%s), not to %s, the registry that was checked. Nothing more was published." % (data.get("name"), got, where, registry))


def main(argv):
    if not argv or argv[0] not in ("manager", "list", "production-branch", "is-npmjs", "allowed", "verify", "yarn-path"):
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
    elif argv[0] == "yarn-path":
        print(yarn_path(root))
    elif argv[0] == "verify":
        if len(argv) < 4:
            fail(__doc__.strip())
        verify(root, argv[2], argv[3])
    else:
        for entry in public_packages(root, name_of(root)):
            print("\t".join(entry))


if __name__ == "__main__":
    main(sys.argv[1:])
