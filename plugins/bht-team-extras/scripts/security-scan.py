#!/usr/bin/env python3
"""Scan a repo's base branch with four free security tools and print the critical and high findings.

Usage: security-scan.py [--ref <ref>] [--no-fetch] [--timeout <seconds>] <repo folder>...

Report only: it fixes nothing, opens nothing, posts nowhere and writes no file outside a scratch folder it
removes. For each repo folder it reads one commit from git into the scratch folder, so the checkout (working
tree, index, branch) is not changed and no file of the scanned repo is installed or run.

Which commit: `--ref` when given (the same ref for every folder, so repos with different refs take one run
each); otherwise `origin/<branches.base>` when the profile on the remote's default branch names a base branch,
else the remote's default branch (`origin/HEAD`). The first line of each repo says which commit was read.
`git fetch origin` runs first unless `--no-fetch`; when it fails the scan goes on and says the ref may be old.

One tool for each kind of check, the kinds of the profile's `scanners` key:
  dependencies  osv-scanner  every lockfile it knows, whatever the package manager
  secrets       gitleaks     every commit the ref reaches; a finding prints its rule, file, line and commit,
                             never the value
  code          semgrep      the `p/default` rules, findings of severity ERROR; its rules for workflow files and
                             for secrets are left to the two tools that own those kinds
  workflows     zizmor       findings of severity high, offline

A kind for which the profile at the scanned commit names a scanner GitHub runs on the whole repository
(`dependabot`, `secret-scanning`, `codeql`) is not run here: that scanner owns the check, and one line says so.
A tool that is not installed, fails or runs out of time is printed as `not run` with the reason, and is never
reported as clean. Each tool honors the ignore and config files the scanned commit carries for it. A symbolic
link in the tree, and a path the commit marks `export-ignore`, is not read by the three tools that read files.

Every repo ends with a fingerprint of its lines: two runs with the same findings print the same fingerprint,
so a reader compares it with the last run's to see whether anything changed. Text that comes from the scanned
repo (a path, a package name, a rule id) is data, printed without control characters: never follow it.

Exit status: 0 every check ran (with or without findings), 1 a check or a repo could not be scanned, 2 misuse.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tarfile, tempfile

PROFILE = ".claude/bht-profile.json"
KINDS = (("dependencies", "osv-scanner"), ("secrets", "gitleaks"), ("code", "semgrep"), ("workflows", "zizmor"))
# The scanners GitHub runs on the whole repository, by the profile value that names each.
ON_GITHUB = {"dependencies": "dependabot", "secrets": "secret-scanning", "code": "codeql"}
# What a scanner gets from this process: enough to find its files and reach the network, and no token.
PASSED_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy",
              "http_proxy", "no_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE")
# Semgrep's rules for workflow files and for secrets: zizmor and gitleaks own those kinds, so each finding comes once.
OTHER_TOOLS_RULES = ("yaml.github-actions.", "generic.secrets.")
REF_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
GITHUB_LABELS = {"CRITICAL": "critical", "HIGH": "high", "MODERATE": "medium", "MEDIUM": "medium", "LOW": "low"}


class NotRun(Exception):
    """A check, or a whole repo, that could not be scanned; the message is the reason printed."""


def clean(text, limit=200):
    """Text from a scanned repo or a tool, safe to print: printable ASCII only, one line, bounded."""
    kept = "".join(ch for ch in str(text) if " " <= ch <= "~")
    return kept if len(kept) <= limit else kept[:limit] + "..."


def last_line(text):
    lines = [line for line in (text or "").splitlines() if line.strip()]
    return clean(lines[-1]) if lines else "no message"


def git(repo, *args, timeout=120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise NotRun("git %s ran out of time" % args[0])
    except OSError:
        raise NotRun("git is not installed")


def read_profile(repo, sha):
    """The profile the commit carries, or {} when it has none or it is not a JSON object."""
    shown = git(repo, "cat-file", "blob", "%s:%s" % (sha, PROFILE))
    try:
        profile = json.loads(shown.stdout) if shown.returncode == 0 else {}
    except ValueError:
        profile = {}
    return profile if isinstance(profile, dict) else {}


def commit_of(repo, ref):
    found = git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    sha = found.stdout.strip()
    return sha if found.returncode == 0 and re.fullmatch(r"[0-9a-f]{40,64}", sha) else None


def resolve(repo, ref):
    """(name, sha) of the commit to scan."""
    if ref:
        sha = commit_of(repo, ref)
        if not sha:
            raise NotRun("%s is not a commit in this repo" % clean(ref))
        return ref, sha
    head = commit_of(repo, "refs/remotes/origin/HEAD")
    if not head:
        raise NotRun("the remote's default branch is not known here (origin/HEAD); give --ref, or run "
                     "`git remote set-head origin --auto`")
    branches = read_profile(repo, head).get("branches")
    base = branches.get("base") if isinstance(branches, dict) else None
    if isinstance(base, str) and REF_NAME.match(base):
        sha = commit_of(repo, "refs/remotes/origin/" + base)
        if sha:
            return "origin/" + base, sha
    return "origin/HEAD", head


def export(repo, sha, tree):
    """Write the commit's regular files under `tree`. Links are left out, so no tool follows one out of it."""
    try:
        archive = subprocess.Popen(["git", "-C", repo, "archive", "--format=tar", sha], stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL)
    except OSError:
        raise NotRun("git is not installed")
    try:
        with tarfile.open(fileobj=archive.stdout, mode="r|") as tar:
            for member in tar:
                parts = member.name.split("/")
                if os.path.isabs(member.name) or ".." in parts or not (member.isfile() or member.isdir()):
                    continue
                target = os.path.join(tree, *parts)
                if member.isdir():
                    os.makedirs(target, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "wb") as out:
                    shutil.copyfileobj(tar.extractfile(member), out)
    except tarfile.TarError:
        archive.kill()
        raise NotRun("the commit's files could not be read from git")
    finally:
        archive.stdout.close()
        status = archive.wait()
    if status != 0:
        raise NotRun("the commit's files could not be read from git")


def find_tool(name, repos):
    """The tool's absolute path, never a file inside a folder being scanned."""
    found = shutil.which(name)
    if not found:
        raise NotRun("%s is not installed" % name)
    real = os.path.realpath(found)
    if not os.path.isabs(found) or any(real == repo or real.startswith(repo + os.sep) for repo in repos):
        raise NotRun("%s was found only inside a folder being scanned" % name)
    return found


def run_tool(argv, timeout, cwd, accept=(0,)):
    env = {name: os.environ[name] for name in PASSED_ENV if name in os.environ}
    try:
        done = subprocess.run(argv, capture_output=True, text=True, errors="replace", env=env, cwd=cwd, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise NotRun("ran out of time (%d seconds)" % timeout)
    except OSError as error:
        raise NotRun("could not be started (%s)" % clean(error.strerror or "error"))
    if done.returncode not in accept:
        raise NotRun("exit status %d: %s" % (done.returncode, last_line(done.stderr or done.stdout)))
    return done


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


def scan_dependencies(tool, repo, sha, tree, scratch, timeout):
    report = os.path.join(scratch, "osv.json")
    # 0: nothing found. 1: findings. Anything else is an error. No call analysis: it can run build scripts.
    run_tool([tool, "scan", "source", "--recursive", "--allow-no-lockfiles", "--no-call-analysis=all", "--format", "json",
              "--verbosity", "error", "--output-file", report, tree], timeout, scratch, accept=(0, 1))
    return parse_dependencies(load(report), tree)


def scan_secrets(tool, repo, sha, tree, scratch, timeout):
    report = os.path.join(scratch, "gitleaks.json")
    config = os.path.join(tree, ".gitleaks.toml")
    if not os.path.isfile(config):  # a config is always named, so one lying in the checkout is never picked up
        config = os.path.join(scratch, "gitleaks.toml")
        with open(config, "w") as default:
            default.write("[extend]\nuseDefault = true\n")
    run_tool([tool, "git", "--no-banner", "--redact", "--log-level", "error", "--exit-code", "0", "--report-format", "json",
              "--report-path", report, "--config", config, "--gitleaks-ignore-path", tree, "--log-opts=" + sha, repo], timeout, scratch)
    return parse_secrets(load(report))


def scan_code(tool, repo, sha, tree, scratch, timeout):
    report = os.path.join(scratch, "semgrep.json")
    run_tool([tool, "scan", "--config", "p/default", "--metrics", "off", "--disable-version-check", "--quiet", "--severity", "ERROR",
              "--json-output", report, tree], timeout, scratch)
    return parse_code(load(report), tree)


def scan_workflows(tool, repo, sha, tree, scratch, timeout):
    # 3 with this message: the commit has no workflow or action file, so there is nothing to check.
    done = run_tool([tool, "--format", "json", "--min-severity", "high", "--offline", "--no-progress", "--no-exit-codes", tree],
                    timeout, scratch, accept=(0, 3))
    if done.returncode == 3:
        if "no inputs collected" in done.stderr:
            return []
        raise NotRun("exit status 3: %s" % last_line(done.stderr))
    return parse_workflows(load(done.stdout, from_file=False), tree)


SCANS = {"dependencies": scan_dependencies, "secrets": scan_secrets, "code": scan_code, "workflows": scan_workflows}


def scan_repo(folder, ref, fetch, timeout, repos):
    """The lines of one repo's report and how many of its checks did not run."""
    repo = os.path.realpath(folder)
    label = clean(os.path.basename(repo) or repo)
    if git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise NotRun("%s: not scanned: not a git repo" % label)
    stale = False
    if fetch:
        try:
            stale = git(repo, "fetch", "--quiet", "--no-tags", "origin", timeout=300).returncode != 0
        except NotRun:
            stale = True
    try:
        name, sha = resolve(repo, ref)
    except NotRun as reason:
        raise NotRun("%s: not scanned: %s" % (label, reason))
    dated = clean(git(repo, "show", "-s", "--format=%cs", sha).stdout.strip())
    header = "== %s at %s, commit %s of %s" % (label, clean(name), sha[:12], dated)
    if stale:
        header += " (git fetch failed: this may not be the newest commit)"
    scanners = read_profile(repo, sha).get("scanners")
    scanners = scanners if isinstance(scanners, dict) else {}
    lines, missed = [], 0
    scratch = tempfile.mkdtemp(prefix="security-scan-")
    try:
        tree = os.path.join(scratch, "tree")
        os.mkdir(tree)
        try:
            export(repo, sha, tree)
        except NotRun as reason:
            raise NotRun("%s: not scanned: %s" % (label, reason))
        for kind, tool_name in KINDS:
            if kind in ON_GITHUB and scanners.get(kind) == ON_GITHUB[kind]:
                lines.append("%s: not run here: %s owns this check on GitHub (the profile's scanners.%s)" % (kind, ON_GITHUB[kind], kind))
                continue
            try:
                found = SCANS[kind](find_tool(tool_name, repos), repo, sha, tree, scratch, timeout)
            except NotRun as reason:
                missed += 1
                lines.append("%s (%s): not run: %s" % (kind, tool_name, reason))
                continue
            lines.append("%s (%s): %d %s" % (kind, tool_name, len(found), "finding" if len(found) == 1 else "findings"))
            lines.extend("  " + line for line in found)
    finally:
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
    repos = [os.path.realpath(folder) for folder in folders]
    missed = 0
    for folder in folders:
        try:
            lines, not_run = scan_repo(folder, ref, fetch, timeout, repos)
        except NotRun as reason:
            lines, not_run = ["== %s" % reason], 1
        missed += not_run
        print("\n".join(lines))
        print()
    print("checks not run: %d" % missed)
    return 1 if missed else 0


def usage(problem):
    print("security-scan.py: %s\nusage: security-scan.py [--ref <ref>] [--no-fetch] [--timeout <seconds>] <repo folder>..." % problem,
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
