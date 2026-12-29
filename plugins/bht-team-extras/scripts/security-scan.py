#!/usr/bin/env python3
"""Scan a repo's base branch with four free security tools and print the critical and high findings.

Usage: security-scan.py [--ref <ref>] [--no-fetch] [--timeout <seconds>] <repo folder>...

Report only: it fixes nothing, opens nothing, posts nowhere and writes no file outside a scratch folder it
removes. For each repo folder it reads one commit's files into the scratch folder, through a scratch repo of
its own that borrows the checkout's objects. So the checkout (working tree, index, branch) is not changed, no
file, hook or filter of the scanned commit is installed or run, and the checkout's own git settings,
attributes and replace refs take no part in what is read. `git fetch origin` runs first unless `--no-fetch`,
as it does when you type it, with the checkout's git settings (which can name programs git runs for a fetch,
such as an ssh command or a credential helper) but none of its hooks: it updates the remote-tracking refs and
nothing else of the checkout, and when it fails the scan goes on and says the ref may be old. No single file
is fetched: a partial clone, which lacks part of the commit's history, is not scanned. A shallow clone is
scanned as far as its history goes, and the first line says so. The checkout's own git folder is trusted:
whoever can write to it decides what a commit holds, for this script as for git. It runs on macOS and Linux.

Which commit: `--ref` when given (the same ref for every folder, so repos with different refs take one run
each); otherwise `origin/<branches.base>` when the profile on the remote's default branch names a base branch,
else the remote's default branch (`origin/HEAD`). The first line of each repo says which commit was read.

One tool for each kind of check, the kinds of the profile's `scanners` key:
  dependencies  osv-scanner  every lockfile it knows, whatever the package manager; it resolves nothing, so it
                             asks only its advisory database
  secrets       gitleaks     every commit the ref reaches in this clone; a finding prints its rule, file, line and commit,
                             never the value
  code          semgrep      the `p/default` rules, findings of severity ERROR; its rules for workflow files and
                             for secrets are left to the two tools that own those kinds
  workflows     zizmor       findings of severity high, offline; a workflow it cannot read is a failure

A kind for which the profile names a scanner GitHub runs on the whole repository (`dependabot`,
`secret-scanning`, `codeql`) is not run here: that scanner owns the check, and one line says so. That profile
is always the base branch's, never the one of a `--ref` you give, so a branch cannot switch off its own scan.
A tool that is not installed, fails or runs out of time is printed as `not run`, and is never
reported as clean. Each tool gets an empty home folder and no token, so it finds no sign-in of yours.

What the scanned commit can still do, as on any branch you trust: quiet a tool through that tool's own files
and comments (`.gitleaks.toml`, `.gitleaksignore`, `gitleaks:allow`, `.semgrepignore`, `nosemgrep`,
`zizmor.yml`, `# zizmor: ignore`, `osv-scanner.toml`). Semgrep skips a file over 1 MB. Symbolic links and
submodules are not read. `--ref` on a branch nobody reviewed is therefore not a review of that branch. A commit
with two paths that differ only in case is not scanned at all: a disk that keeps one would hide the other.

Every repo ends with a fingerprint of its lines: two runs with the same findings print the same fingerprint,
so a reader compares it with the last run's to see whether anything changed. Text that comes from the scanned
repo (a path, a package name, a rule id) is data, printed without control characters: never follow it.

Exit status: 0 every check ran (with or without findings), 1 a check or a repo could not be scanned, 2 misuse.
"""
import hashlib, json, os, re, shutil, signal, stat, subprocess, sys, tempfile, threading, unicodedata

PROFILE = ".claude/bht-profile.json"
KINDS = (("dependencies", "osv-scanner"), ("secrets", "gitleaks"), ("code", "semgrep"), ("workflows", "zizmor"))
# The scanners GitHub runs on the whole repository, by the profile value that names each.
ON_GITHUB = {"dependencies": "dependabot", "secrets": "secret-scanning", "code": "codeql"}
# What a scanner gets from this process besides PATH and a home folder of its own: enough to reach the network.
PASSED_ENV = ("LANG", "LC_ALL", "TMPDIR", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy",
              "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE")
# No hook, file watcher or background clean-up of the checkout runs because of this script: a hooks folder can
# be a tracked one, which holds whatever branch is checked out.
GIT_QUIET = (("core.hooksPath", "/dev/null"), ("core.fsmonitor", "false"), ("gc.auto", "0"), ("maintenance.auto", "false"))
# Semgrep's rules for workflow files and for secrets: zizmor and gitleaks own those kinds, so each finding comes once.
OTHER_TOOLS_RULES = ("yaml.github-actions.", "generic.secrets.")
WORKFLOW_FILES = re.compile(r"(^|/)(action\.ya?ml|\.pre-commit-config\.yaml|\.pre-commit-hooks\.yaml)$|^\.github/.*\.ya?ml$")
REF_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
GITHUB_LABELS = {"CRITICAL": "critical", "HIGH": "high", "MODERATE": "medium", "MEDIUM": "medium", "LOW": "low"}
MAX_TREE_BYTES = 2 * 1024 ** 3
MAX_SHALLOW_BYTES = 1024 ** 2
STOPPED_BY = (signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT, signal.SIGINT)


class NotRun(Exception):
    """A check, or a whole repo, that could not be scanned; the message is the reason printed."""


class Setup:
    """What one run settles once: the folders being scanned, a PATH with no entry inside them, and git."""

    def __init__(self, folders):
        self.repos = [os.path.realpath(folder) for folder in folders]
        entries = [entry for entry in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(entry)]
        self.path = os.pathsep.join(entry for entry in entries if not self.scanned(os.path.realpath(entry)))
        self.git = self.find("git")

    def scanned(self, path):
        return any(path == repo or path.startswith(repo + os.sep) for repo in self.repos)

    def find(self, name):
        """The program's absolute path, never a file inside a folder being scanned."""
        found = shutil.which(name, path=self.path)
        if found and not self.scanned(os.path.realpath(found)):
            return found
        raise NotRun("%s was found only inside a folder being scanned" % name if shutil.which(name) else "%s is not installed" % name)


def clean(text, limit=200):
    """Text from a scanned repo or a tool, safe to print: printable ASCII only, one line, bounded."""
    kept = "".join(ch for ch in str(text) if " " <= ch <= "~")
    return kept if len(kept) <= limit else kept[:limit] + "..."


def kill(process):
    """Kill a program this script started, with everything it started."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def stop(process):
    kill(process)
    process.wait()


def run(argv, timeout, env, cwd=None):
    """(status, stdout, stderr) of a program run to its end in a process group of its own. Out of time, or
    this script stopped: the whole group is killed."""
    try:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=cwd,
                                   start_new_session=True)
    except OSError as error:
        raise NotRun("could not be started (%s)" % clean(error.strerror or "error"))
    try:
        out, err = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop(process)
        raise NotRun("ran out of time (%d seconds)" % timeout)
    except BaseException:
        stop(process)
        raise
    return process.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


def git_argv(setup, repo, *args):
    quiet = [part for key, value in GIT_QUIET for part in ("-c", "%s=%s" % (key, value))]
    return [setup.git, *quiet, "-C", repo, *args]


def git(setup, repo, *args, timeout=120):
    """git in the checkout, with the person's own environment: only to name a commit and to fetch."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", PATH=setup.path, GIT_NO_REPLACE_OBJECTS="1")
    if args[0] != "fetch":
        env["GIT_NO_LAZY_FETCH"] = "1"
    try:
        return run(git_argv(setup, repo, *args), timeout, env)
    except NotRun as reason:
        raise NotRun("git %s %s" % (args[0], reason))


def tool_env(setup, home):
    """What a scanner, and git reading the scratch store, gets: a home folder of its own, no token, and no git
    settings from the computer."""
    env = {name: os.environ[name] for name in PASSED_ENV if name in os.environ}
    env.update(PATH=setup.path, HOME=home, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_CONFIG_COUNT=str(len(GIT_QUIET)))
    for index, (key, value) in enumerate(GIT_QUIET):
        env["GIT_CONFIG_KEY_%d" % index], env["GIT_CONFIG_VALUE_%d" % index] = key, value
    return env


class Store:
    """A bare repo in the scratch folder that holds nothing of its own and borrows the checkout's objects.
    Everything the scan reads, it reads through this one: the checkout's git settings, attributes, grafts and
    replace refs take no part, and a file a partial clone lacks is missing, never fetched."""

    def __init__(self, setup, scratch, env, objects, shallow, object_format):
        self.setup, self.env, self.path = setup, env, os.path.join(scratch, "store.git")
        made = run([setup.git, "init", "--quiet", "--bare", "--template=", "--object-format=" + object_format, self.path], 60, env)[0]
        if made != 0:
            raise NotRun("git could not make its scratch repo")
        with open(os.path.join(self.path, "objects", "info", "alternates"), "w", encoding="utf-8") as borrowed:
            borrowed.write(objects + "\n")
        stops = []
        try:  # a shallow clone says where its history stops; without that, reading its history fails
            listed = os.stat(shallow)
            if stat.S_ISREG(listed.st_mode) and listed.st_size <= MAX_SHALLOW_BYTES:
                with open(shallow, encoding="ascii") as ends:
                    stops = [line for line in ends.read().split() if re.fullmatch(r"[0-9a-f]{40,64}", line)]
        except (OSError, ValueError):
            pass
        self.shallow = bool(stops)
        if stops:
            with open(os.path.join(self.path, "shallow"), "w", encoding="ascii") as ends:
                ends.write("\n".join(stops) + "\n")

    def argv(self, *args):
        return [self.setup.git, "-C", self.path, *args]

    def git(self, *args, timeout=120):
        try:
            return run(self.argv(*args), timeout, self.env)
        except NotRun as reason:
            raise NotRun("git %s %s" % (args[0], reason))

    def must_hold(self, sha, timeout):
        """Stop unless this clone holds every commit, folder and file of the commit's history: a scanner that
        reads a history with holes in it reports the holes as clean."""
        if self.git("rev-list", "--objects", "--quiet", sha, timeout=timeout)[0] != 0:
            raise NotRun("this clone does not hold the whole history of the commit (a partial clone has to fetch it, and this "
                         "script fetches no single file)")


def read_profile(store, sha):
    """The profile the commit carries, or {} when it has none or it is not a JSON object."""
    status, shown, _ = store.git("cat-file", "blob", "%s:%s" % (sha, PROFILE))
    try:
        profile = json.loads(shown) if status == 0 else {}
    except ValueError:
        profile = {}
    return profile if isinstance(profile, dict) else {}


def commit_of(setup, repo, ref):
    status, out, _ = git(setup, repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    sha = out.strip()
    return sha if status == 0 and re.fullmatch(r"[0-9a-f]{40,64}", sha) else None


def base_of(setup, repo, store):
    """(name, sha) of the base branch: the one the profile on the remote's default branch names, else that branch."""
    head = commit_of(setup, repo, "refs/remotes/origin/HEAD")
    if not head:
        raise NotRun("the remote's default branch is not known here (origin/HEAD); give --ref, or run "
                     "`git remote set-head origin --auto`")
    branches = read_profile(store, head).get("branches")
    base = branches.get("base") if isinstance(branches, dict) else None
    if isinstance(base, str) and REF_NAME.match(base):
        sha = commit_of(setup, repo, "refs/remotes/origin/" + base)
        if sha:
            return "origin/" + base, sha
    return "origin/HEAD", head


def path_key(path):
    return unicodedata.normalize("NFC", path).casefold()


def list_files(store, sha):
    """(object id, path) of each regular file of the commit. Links and submodules are left out. Two paths that a
    disk without case could not hold side by side stop the scan."""
    status, listing, _ = store.git("ls-tree", "-r", "-z", "--full-tree", sha)
    if status != 0:
        raise NotRun("the commit's files could not be listed")
    files, seen = [], {}
    for entry in listing.split("\0"):
        if not entry:
            continue
        meta, _, path = entry.partition("\t")
        fields = meta.split()
        if len(fields) != 3 or fields[1] != "blob" or fields[0] not in ("100644", "100755"):
            continue
        parts = path.split("/")
        if path.startswith("/") or any(part in ("", ".", "..") for part in parts) or "\ufffd" in path:
            raise NotRun("the commit holds a path that cannot be written safely")
        for depth in range(1, len(parts) + 1):
            prefix = "/".join(parts[:depth])
            first = seen.setdefault(path_key(prefix), prefix)
            if first != prefix:
                raise NotRun("two paths of the commit differ only in case or form (%s and %s), and a disk that keeps "
                             "one would hide the other from the scan" % (clean(first, 80), clean(prefix, 80)))
        files.append((fields[2], path))
    return files


def export(store, sha, tree, timeout):
    """Write the commit's regular files under `tree`, read from the scratch repo one by one. No attribute,
    filter or hook takes part, and no link is written, so no tool follows one out of the tree."""
    files = list_files(store, sha)
    reader, late, written = None, threading.Event(), 0
    deadline = threading.Timer(timeout, lambda: (late.set(), reader and kill(reader)))  # a read from git that never ends is cut here
    deadline.daemon = True
    try:
        try:
            reader = subprocess.Popen(store.argv("cat-file", "--batch"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, env=store.env, start_new_session=True)
        except OSError:
            raise NotRun("git could not be started")
        deadline.start()
        for oid, path in files:
            reader.stdin.write(oid.encode() + b"\n")
            reader.stdin.flush()
            header = reader.stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob" or not header[2].isdigit():
                raise NotRun("the commit's files could not be read from git")
            left = int(header[2])
            written += left
            if written > MAX_TREE_BYTES:
                raise NotRun("the commit's files are larger than %d bytes together" % MAX_TREE_BYTES)
            target = os.path.join(tree, *path.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "xb") as out:
                while left:
                    chunk = reader.stdout.read(min(left, 1 << 20))
                    if not chunk:
                        raise NotRun("the commit's files could not be read from git")
                    out.write(chunk)
                    left -= len(chunk)
            reader.stdout.read(1)
    except (OSError, ValueError, NotRun) as error:
        if late.is_set():
            raise NotRun("reading the commit's files ran out of time (%d seconds)" % timeout)
        if isinstance(error, NotRun):
            raise
        raise NotRun("the commit's files could not be written to the scratch folder")
    finally:
        deadline.cancel()
        if reader:
            stop(reader)
    return [path for _, path in files]


def run_tool(argv, scan, accept=(0,)):
    """(status, stdout) of a scanner. A status outside `accept` is a failure, named by its number alone: what
    a tool prints when it fails may quote the files it read."""
    status, out, _ = run(argv, scan["timeout"], scan["env"], scan["scratch"])
    if status not in accept:
        raise NotRun("exit status %d" % status)
    return status, out


def load(path_or_text, from_file=True):
    try:
        if from_file:
            with open(path_or_text, encoding="utf-8", errors="replace") as report:
                return json.load(report)
        return json.loads(path_or_text)
    except (OSError, ValueError):
        raise NotRun("its report could not be read")


def inside(path, tree):
    """A path a tool reported, relative to the scanned tree when it is in it."""
    path = str(path)
    return clean(os.path.relpath(path, tree) if path.startswith(tree + os.sep) else path)


def level_of(group, vulnerabilities):
    """critical, high, medium or low from the group's highest CVSS score, else from the advisories' own label,
    else unrated."""
    try:
        score = float(group.get("max_severity") or "")
        return "critical" if score >= 9 else "high" if score >= 7 else "medium" if score >= 4 else "low"
    except (TypeError, ValueError):
        pass
    ids = set(group.get("ids") or [])
    labels = {GITHUB_LABELS.get(str((v.get("database_specific") or {}).get("severity", "")).upper())
              for v in vulnerabilities if v.get("id") in ids}
    return next((level for level in ("critical", "high", "medium", "low") if level in labels), "unrated")


def parse_dependencies(report, tree):
    """osv-scanner's JSON: one line per advisory group of a package in a lockfile, critical, high or unrated."""
    lines = []
    for result in report.get("results") or []:
        source = inside((result.get("source") or {}).get("path", "?"), tree)
        for entry in result.get("packages") or []:
            package = entry.get("package") or {}
            for group in entry.get("groups") or []:
                level = level_of(group, entry.get("vulnerabilities") or [])
                if level in ("critical", "high", "unrated"):
                    advisory = sorted(str(i) for i in group.get("ids") or ["?"])[0]
                    lines.append("%s | %s | %s %s %s | %s" % (level, clean(advisory), clean(package.get("ecosystem", "?")),
                                                              clean(package.get("name", "?")), clean(package.get("version", "?")), source))
    return sorted(set(lines))


def parse_secrets(report):
    """gitleaks' JSON: one line per rule and file, with how many matches. Only the rule, file, line and commit
    are read; the fields that hold the match are never touched."""
    groups = {}
    for finding in report if isinstance(report, list) else []:
        key = (clean(finding.get("RuleID", "?")), clean(finding.get("File", "?")))
        where = (str(finding.get("Commit", "?")), finding.get("StartLine") if isinstance(finding.get("StartLine"), int) else 0)
        groups.setdefault(key, []).append(where)
    lines = []
    for (rule, path), places in groups.items():
        commit, line = sorted(places)[0]
        count = "1 match" if len(places) == 1 else "%d matches" % len(places)
        lines.append("secret | %s | %s | %s, one at line %d in commit %s" % (rule, path, count, line, clean(commit[:12])))
    return sorted(lines)


def parse_code(report, tree):
    """Semgrep's JSON: one line per finding of severity ERROR, but for the rules of a kind another tool owns."""
    lines = []
    for finding in report.get("results") or []:
        if str(finding.get("check_id", "")).startswith(OTHER_TOOLS_RULES):
            continue
        if str((finding.get("extra") or {}).get("severity", "")).upper() == "ERROR":
            line = (finding.get("start") or {}).get("line", 0)
            lines.append("high | %s | %s:%s" % (clean(finding.get("check_id", "?")), inside(finding.get("path", "?"), tree), clean(line)))
    return sorted(set(lines))


def parse_workflows(report, tree):
    """zizmor's JSON: one line per finding of severity high that is not ignored."""
    lines = []
    for finding in report if isinstance(report, list) else []:
        if finding.get("ignored") or str((finding.get("determinations") or {}).get("severity", "")).lower() != "high":
            continue
        places = finding.get("locations") or [{}]
        place = next((p for p in places if (p.get("symbolic") or {}).get("kind") == "Primary"), places[0])
        key = (place.get("symbolic") or {}).get("key") or {}
        path = (key.get("Local") or {}).get("verbatim_path") or "?"
        row = (((place.get("concrete") or {}).get("location") or {}).get("start_point") or {}).get("row")
        lines.append("high | %s | %s:%s" % (clean(finding.get("ident", "?")), inside(path, tree), row + 1 if isinstance(row, int) else "?"))
    return sorted(set(lines))


def scan_dependencies(tool, scan):
    report = os.path.join(scan["scratch"], "osv.json")
    # 0: nothing found. 1: findings. No resolving: a manifest could name any address to fetch from. No call
    # analysis: it can run build scripts. No ignoring: the commit's .gitignore must not hide a lockfile.
    run_tool([tool, "scan", "source", "--recursive", "--allow-no-lockfiles", "--no-resolve", "--no-ignore", "--no-call-analysis=all",
              "--format", "json", "--verbosity", "error", "--output-file", report, scan["tree"]], scan, accept=(0, 1))
    return parse_dependencies(load(report), scan["tree"])


def scan_secrets(tool, scan):
    report = os.path.join(scan["scratch"], "gitleaks.json")
    config = os.path.join(scan["tree"], ".gitleaks.toml")
    if not os.path.isfile(config):  # a config is always named, so none is looked for anywhere else
        config = os.path.join(scan["scratch"], "gitleaks.toml")
        with open(config, "w") as default:
            default.write("[extend]\nuseDefault = true\n")
    # Its source is the scratch repo: never the working tree, whose files belong to whatever is checked out,
    # and never the checkout's own git folder, whose settings could hide a finding.
    run_tool([tool, "git", "--no-banner", "--redact", "--log-level", "error", "--exit-code", "0", "--report-format", "json",
              "--report-path", report, "--config", config, "--gitleaks-ignore-path", scan["tree"],
              "--log-opts=--no-textconv --no-ext-diff " + scan["sha"], scan["store"]], scan)
    return parse_secrets(load(report))


def scan_code(tool, scan):
    report = os.path.join(scan["scratch"], "semgrep.json")
    run_tool([tool, "scan", "--config", "p/default", "--metrics", "off", "--disable-version-check", "--quiet", "--no-git-ignore",
              "--severity", "ERROR", "--json-output", report, scan["tree"]], scan)
    return parse_code(load(report), scan["tree"])


def scan_workflows(tool, scan):
    if not any(WORKFLOW_FILES.search(path) for path in scan["files"]):
        return []
    _, out = run_tool([tool, "--format", "json", "--min-severity", "high", "--offline", "--no-progress", "--no-exit-codes",
                       "--collect=all", "--strict-collection", scan["tree"]], scan)
    return parse_workflows(load(out, from_file=False), scan["tree"])


SCANS = {"dependencies": scan_dependencies, "secrets": scan_secrets, "code": scan_code, "workflows": scan_workflows}


def scan_repo(setup, repo, ref, fetch, timeout):
    """The lines of one repo's report and how many of its checks did not run."""
    status, places, _ = git(setup, repo, "rev-parse", "--path-format=absolute", "--git-path", "objects", "--git-path", "shallow",
                            "--show-object-format")
    places = places.split("\n")[:-1]
    if status != 0 or len(places) != 3 or not all(os.path.isabs(place) for place in places[:2]) or places[2] not in ("sha1", "sha256"):
        raise NotRun("not a git repo")
    stale = False
    if fetch:
        try:
            stale = git(setup, repo, "fetch", "--quiet", "--no-tags", "--no-recurse-submodules", "origin", timeout=300)[0] != 0
        except NotRun:
            stale = True
    lines, missed, scratch = [], 0, None
    try:
        scratch = tempfile.mkdtemp(prefix="security-scan-")
        tree, home = os.path.join(scratch, "tree"), os.path.join(scratch, "home")
        os.mkdir(tree)
        os.mkdir(home)
        env = tool_env(setup, home)
        store = Store(setup, scratch, env, *places)
        try:
            base = base_of(setup, repo, store)
        except NotRun:
            if not ref:
                raise
            base = None
        name, sha = base if not ref else (ref, commit_of(setup, repo, ref))
        if not sha:
            raise NotRun("%s is not a commit in this repo" % clean(ref))
        store.must_hold(sha, timeout)
        status, dated, _ = store.git("show", "-s", "--format=%cs", sha)
        if status != 0:
            raise NotRun("the commit could not be read from git")
        header = "== %s at %s, commit %s of %s" % (clean(os.path.basename(repo) or repo), clean(name), sha[:12], clean(dated.strip()))
        if stale:
            header += " (git fetch failed: this may not be the newest commit)"
        if store.shallow:
            header += " (a shallow clone: commits before its boundary are not scanned)"
        # Which checks GitHub owns is the base branch's word, also when another ref is scanned.
        scanners = read_profile(store, base[1]).get("scanners") if base else None
        scanners = scanners if isinstance(scanners, dict) else {}
        files = export(store, sha, tree, timeout)
        scan = {"tree": tree, "scratch": scratch, "sha": sha, "store": store.path, "files": files, "timeout": timeout, "env": env}
        for kind, tool_name in KINDS:
            if kind in ON_GITHUB and scanners.get(kind) == ON_GITHUB[kind]:
                lines.append("%s: not run here: %s owns this check on GitHub (the profile's scanners.%s)" % (kind, ON_GITHUB[kind], kind))
                continue
            try:
                found = SCANS[kind](setup.find(tool_name), scan)
            except NotRun as reason:
                missed += 1
                lines.append("%s (%s): not run: %s" % (kind, tool_name, reason))
                continue
            except Exception as error:  # a report in a shape nobody expected is a check that did not run
                missed += 1
                lines.append("%s (%s): not run: its report could not be used (%s)" % (kind, tool_name, type(error).__name__))
                continue
            lines.append("%s (%s): %d %s" % (kind, tool_name, len(found), "finding" if len(found) == 1 else "findings"))
            lines.extend("  " + line for line in found)
    finally:
        if scratch:
            shutil.rmtree(scratch, ignore_errors=True)
    fingerprint = hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]
    return [header] + lines + ["fingerprint: " + fingerprint], missed


def main(argv):
    ref, fetch, timeout, folders = None, True, 900, []
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg == "--no-fetch":
            fetch = False
        elif arg in ("--ref", "--timeout") and args:
            value = args.pop(0)
            if arg == "--ref" and REF_NAME.match(value):
                ref = value
            elif arg == "--timeout" and value.isdigit() and int(value) > 0:
                timeout = int(value)
            else:
                return usage("%s %s is not valid" % (arg, clean(value)))
        elif arg.startswith("-"):
            return usage("unknown option %s" % clean(arg))
        else:
            folders.append(arg)
    if not folders:
        return usage("no repo folder given")
    if os.name != "posix":
        return usage("it runs on macOS and Linux only")
    for number in STOPPED_BY:  # so a run that is stopped, or whose terminal closes, still stops its tools and removes its scratch folder
        signal.signal(number, stopped)
    setup, missed = None, 0
    try:
        setup = Setup(folders)
    except NotRun as reason:
        print("== nothing scanned: %s" % reason)
    for repo in setup.repos if setup else []:
        label = clean(os.path.basename(repo) or repo)
        try:
            lines, not_run = scan_repo(setup, repo, ref, fetch, timeout)
        except NotRun as reason:
            lines, not_run = ["== %s: not scanned: %s" % (label, reason)], 1
        except Exception as error:  # one repo that cannot be read must not stop the scan of the next
            lines, not_run = ["== %s: not scanned: an unexpected error (%s)" % (label, type(error).__name__)], 1
        missed += not_run
        print("\n".join(lines))
        print()
        sys.stdout.flush()
    missed += 0 if setup else len(folders)
    print("checks not run: %d" % missed)
    return 1 if missed else 0


def stopped(number, _frame):
    for other in STOPPED_BY:  # a second signal must not cut the clean-up the first one started
        signal.signal(other, signal.SIG_IGN)
    sys.exit(128 + number)


def usage(problem):
    print("security-scan.py: %s\nusage: security-scan.py [--ref <ref>] [--no-fetch] [--timeout <seconds>] <repo folder>..." % problem,
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
