"""Holds ATEAM-100: `security-scan.py` scans a repo's base branch with four free tools and prints the critical and
high findings, report only.

The reports the parsers read are recorded, not written to match them: tests/fixtures/security-scan/*.json is what
osv-scanner 2.8.1, gitleaks 8.30.1, Semgrep 1.190.0 and zizmor 1.33.1 really printed for one small sample repo
(an old lockfile, a web handler that runs its input, a workflow that checks out a fork's code, a made-up key).
Two edits were made to the recordings and no other: the folder the sample sat in is written @TREE@, and the
commit author's name and email in gitleaks' report are blank. The runs of the whole script put small stand-ins
for the four tools on PATH, each of which hands back its recording, so no test needs a tool installed or the
network. Run: python3 -I -m unittest discover -s tests"""
import contextlib, importlib.util, io, json, os, pathlib, shutil, signal, stat, subprocess, sys, tempfile, time, unittest
from unittest import mock

from layout import CORE, EXTRAS, ROOT, script as find_script

SCRIPT = find_script("security-scan.py")
FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures" / "security-scan"
spec = importlib.util.spec_from_file_location("security_scan", SCRIPT)
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

DEPENDENCIES = [
    "critical | GHSA-jf85-cpcp-j695 | npm lodash 4.17.4 | package-lock.json",
    "critical | GHSA-xvch-5gv4-984h | npm minimist 0.0.8 | package-lock.json",
    "high | GHSA-35jh-r3h4-6jhm | npm lodash 4.17.4 | package-lock.json",
    "high | GHSA-4xc9-xhrj-v574 | npm lodash 4.17.4 | package-lock.json",
    "high | GHSA-p6mc-m468-83gw | npm lodash 4.17.4 | package-lock.json",
    "high | GHSA-r5fr-rjxr-66jc | npm lodash 4.17.4 | package-lock.json",
]
SECRETS = ["secret | generic-api-key | src/config.py | 1 match, one at line 1 in commit 34a099359f2e"]
CODE = [
    "high | javascript.lang.security.audit.code-string-concat.code-string-concat | src/server.js:8",
    "high | javascript.lang.security.detect-child-process.detect-child-process | src/server.js:5",
    "high | python.django.security.injection.command.command-injection-os-system.command-injection-os-system | src/app.py:11",
    "high | python.django.security.injection.tainted-sql-string.tainted-sql-string | src/app.py:19",
    "high | python.flask.security.injection.os-system-injection.os-system-injection | src/app.py:11",
    "high | python.flask.security.injection.tainted-sql-string.tainted-sql-string | src/app.py:19",
    "high | python.lang.security.dangerous-system-call.dangerous-system-call | src/app.py:11",
    "high | python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query | src/app.py:19",
]
WORKFLOWS = [
    "high | dangerous-triggers | .github/workflows/ci.yml:2",
    "high | template-injection | .github/workflows/ci.yml:10",
    "high | unpinned-uses | .github/workflows/ci.yml:7",
]


def recorded(name):
    return json.loads((FIXTURES / name).read_text())


class ReadingEachToolsReport(unittest.TestCase):
    def test_osv_scanner_gives_one_line_per_critical_or_high_advisory_of_a_package(self):
        self.assertEqual(scan.parse_dependencies(recorded("osv.json"), "@TREE@"), DEPENDENCIES)

    def test_the_recording_also_holds_lower_advisories_that_are_left_out(self):
        report = recorded("osv.json")
        groups = [g for r in report["results"] for p in r["packages"] for g in p["groups"]]
        self.assertGreater(len(groups), len(DEPENDENCIES))
        self.assertTrue(any(float(g["max_severity"]) < 7 for g in groups))

    def test_gitleaks_gives_one_line_per_rule_and_file(self):
        self.assertEqual(scan.parse_secrets(recorded("gitleaks.json")), SECRETS)

    def test_semgrep_gives_one_line_per_error_and_leaves_workflow_and_secret_rules_to_their_tools(self):
        report = recorded("semgrep.json")
        self.assertEqual(scan.parse_code(report, "@TREE@"), CODE)
        left_out = [r["check_id"] for r in report["results"] if r["check_id"].startswith(("yaml.github-actions.", "generic.secrets."))]
        self.assertEqual(len(left_out), 3)

    def test_zizmor_gives_one_line_per_high_finding_at_its_primary_place(self):
        self.assertEqual(scan.parse_workflows(recorded("zizmor.json"), "@TREE@"), WORKFLOWS)

    def test_an_ignored_or_lower_zizmor_finding_is_left_out(self):
        report = recorded("zizmor.json")
        report[0]["ignored"] = True
        report[1]["determinations"]["severity"] = "Medium"
        self.assertEqual(len(scan.parse_workflows(report, "@TREE@")), 1)


class HowSevereAnAdvisoryIs(unittest.TestCase):
    def test_the_score_decides(self):
        for score, level in (("9.8", "critical"), ("9", "critical"), ("8.9", "high"), ("7.0", "high"), ("6.9", "medium"), ("3.9", "low")):
            self.assertEqual(scan.level_of({"max_severity": score}, []), level)

    def test_without_a_score_the_advisory_s_own_label_decides(self):
        group = {"ids": ["A-1"], "max_severity": ""}
        self.assertEqual(scan.level_of(group, [{"id": "A-1", "database_specific": {"severity": "HIGH"}}]), "high")
        self.assertEqual(scan.level_of(group, [{"id": "B-2", "database_specific": {"severity": "CRITICAL"}}]), "unrated")

    def test_an_advisory_nobody_rated_is_listed_not_dropped(self):
        report = {"results": [{"source": {"path": "@TREE@/go.sum"}, "packages": [
            {"package": {"name": "x", "version": "1", "ecosystem": "Go"}, "groups": [{"ids": ["GO-1"], "max_severity": ""}], "vulnerabilities": [{"id": "GO-1"}]}]}]}
        self.assertEqual(scan.parse_dependencies(report, "@TREE@"), ["unrated | GO-1 | Go x 1 | go.sum"])


class WhatIsPrinted(unittest.TestCase):
    def test_a_secret_s_value_is_never_read_into_a_line(self):
        marker = "VALUE-THAT-MUST-NOT-APPEAR"
        finding = {"RuleID": "generic-api-key", "File": "a.py", "StartLine": 3, "Commit": "c" * 40, "Secret": marker,
                   "Match": "key = " + marker, "Message": marker, "Description": marker, "Fingerprint": marker}
        lines = scan.parse_secrets([finding, dict(finding, StartLine=9)])
        self.assertEqual(lines, ["secret | generic-api-key | a.py | 2 matches, one at line 3 in commit cccccccccccc"])

    def test_text_from_a_repo_cannot_start_a_line_of_its_own(self):
        self.assertEqual(scan.clean("a.py\n== evil at origin/main\x1b[2J\tb"), "a.py== evil at origin/main[2Jb")
        self.assertEqual(len(scan.clean("x" * 500)), 203)

    def test_a_path_outside_the_scanned_tree_is_printed_as_given(self):
        self.assertEqual(scan.inside("@TREE@/a/b.py", "@TREE@"), "a/b.py")
        self.assertEqual(scan.inside("/elsewhere/b.py", "@TREE@"), "/elsewhere/b.py")


GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "noreply@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "noreply@example.com"}
STAND_IN = """#!/bin/sh
# A stand-in for one scanner: it notes how it was called and hands back the recording.
name=$(basename "$0")
echo "$name $*" >> "{notes}/calls.log"
env > "{notes}/env-$name.txt"
out=""; prev=""; tree=""
for arg in "$@"; do
  case $prev in --output-file|--report-path|--json-output) out=$arg ;; --gitleaks-ignore-path) tree=$arg ;; esac
  prev=$arg
done
[ "$name" = gitleaks ] || tree=$prev
(cd "$tree" && find . | sort) > "{notes}/tree-$name.lst"
if [ "$name" = gitleaks ]; then  # what gitleaks does first: read the history of its source
  for arg in "$@"; do case $arg in --log-opts=*) opts=${{arg#--log-opts=}} ;; esac; done
  git -C "$prev" log --format=%H $opts > "{notes}/log-gitleaks.txt" 2> /dev/null
  echo $? > "{notes}/log-gitleaks.status"
fi
if [ -f "{notes}/fail-$name" ]; then cat "{notes}/fail-$name" >&2; exit "$(cat "{notes}/status-$name")"; fi
case $name in
  osv-scanner) sed "s|@TREE@|$tree|g" "{fixtures}/osv.json" > "$out" ;;
  gitleaks) cp "{fixtures}/gitleaks.json" "$out" ;;
  semgrep) sed "s|@TREE@|$tree|g" "{fixtures}/semgrep.json" > "$out" ;;
  zizmor) sed "s|@TREE@|$tree|g" "{fixtures}/zizmor.json" ;;
esac
"""
SLOW = '#!/bin/sh\n# A scanner that starts a child and never ends.\nsleep 300 &\necho $! > "{notes}/child.pid"\nwait\n'
WRITES_A_MARKER = '#!/bin/sh\necho ran >> "{marker}"\ncat\n'
TOOLS = ("osv-scanner", "gitleaks", "semgrep", "zizmor")


class Sandbox:
    """A repo cloned from an upstream, so it has `origin/HEAD`, and a PATH that holds only the four stand-ins and
    the plain programs they and the script need, so a scanner really installed on this computer is never run."""

    def __init__(self, case, profile=None, branches=("main",), files=None, workflow=True):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="security-scan-test-"))
        case.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.notes = self.root / "notes"
        self.stand_ins = self.root / "stand-ins"
        self.plain = self.root / "plain"
        for folder in (self.notes, self.stand_ins, self.plain):
            folder.mkdir()
        for program in ("git", "sh", "sed", "find", "sort", "cat", "cp", "basename", "env", "sleep"):
            self.executable(self.plain / program, '#!/bin/sh\nexec "%s" "$@"\n' % shutil.which(program))
        for tool in TOOLS:
            self.executable(self.stand_ins / tool, STAND_IN.format(notes=self.notes, fixtures=FIXTURES))
        self.upstream = self.root / "upstream"
        self.git(None, "init", "-q", "-b", "main", str(self.upstream))
        (self.upstream / "marker.txt").write_text("committed\n")
        if workflow:
            (self.upstream / ".github" / "workflows").mkdir(parents=True)
            (self.upstream / ".github" / "workflows" / "ci.yml").write_text("on: push\n")
        os.symlink("/etc/hosts", self.upstream / "link-out")
        if profile is not None:
            self.write(self.upstream, scan.PROFILE, profile if isinstance(profile, bytes) else json.dumps(profile).encode())
        for name, content in (files or {}).items():
            self.write(self.upstream, name, content)
        self.git(self.upstream, "add", "-A")
        self.git(self.upstream, "commit", "-q", "-m", "first")
        for branch in branches[1:]:
            self.git(self.upstream, "branch", branch)
        self.repo = self.root / "work"
        self.git(None, "clone", "-q", str(self.upstream), str(self.repo))

    @staticmethod
    def write(folder, name, content):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    @staticmethod
    def executable(path, text):
        path.write_text(text)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def git(self, folder, *args):
        argv = ["git"] + (["-C", str(folder)] if folder else []) + list(args)
        return subprocess.run(argv, check=True, capture_output=True, text=True, env={**os.environ, **GIT_ENV}).stdout

    def commit_upstream(self, files, branch=None):
        if branch:
            self.git(self.upstream, "checkout", "-q", "-B", branch)
        for name, content in files.items():
            self.write(self.upstream, name, content)
        self.git(self.upstream, "add", "-A")
        self.git(self.upstream, "commit", "-q", "-m", "more")
        return self.git(self.upstream, "rev-parse", "HEAD").strip()

    def env(self, path=None):
        return {**GIT_ENV, "PATH": path or "%s:%s" % (self.stand_ins, self.plain), "HOME": str(self.root / "real-home"), "TMPDIR": str(self.root),
                "GH_TOKEN": "a-token-no-scanner-needs", "PM_TOKEN": "another"}

    def run(self, *args, path=None):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, env=self.env(path))

    def calls(self):
        log = self.notes / "calls.log"
        return log.read_text().splitlines() if log.exists() else []

    def call(self, tool):
        return next(c for c in self.calls() if c.startswith(tool + " ")).split()

    def scratch_left(self):
        return [p.name for p in self.root.iterdir() if p.name.startswith("security-scan-")]


def gone(pid):
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    return False


class RunningTheWholeScript(unittest.TestCase):
    def test_it_prints_each_kind_s_findings_and_a_fingerprint_and_exits_0(self):
        box = Sandbox(self)
        done = box.run(str(box.repo))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        lines = done.stdout.splitlines()
        sha = box.git(box.repo, "rev-parse", "origin/main").strip()
        self.assertTrue(lines[0].startswith("== work at origin/HEAD, commit %s of " % sha[:12]), lines[0])
        expected = (["dependencies (osv-scanner): 6 findings"] + ["  " + l for l in DEPENDENCIES] + ["secrets (gitleaks): 1 finding"] + ["  " + l for l in SECRETS]
                    + ["code (semgrep): 8 findings"] + ["  " + l for l in CODE] + ["workflows (zizmor): 3 findings"] + ["  " + l for l in WORKFLOWS])
        self.assertEqual(lines[1:1 + len(expected)], expected)
        self.assertRegex(lines[1 + len(expected)], r"^fingerprint: [0-9a-f]{16}$")
        self.assertEqual(lines[-1], "checks not run: 0")
        self.assertEqual(box.scratch_left(), [], "the scratch folder is removed when the run ends")

    def test_two_runs_with_the_same_findings_print_the_same_fingerprint_and_a_change_prints_another(self):
        box = Sandbox(self)
        first = box.run(str(box.repo)).stdout
        self.assertEqual(first, box.run(str(box.repo)).stdout)
        (box.stand_ins / "zizmor").unlink()
        self.assertNotEqual(first.splitlines()[-3], box.run(str(box.repo)).stdout.splitlines()[-3])

    def test_the_commit_is_read_from_git_and_the_checkout_is_left_as_it_was(self):
        box = Sandbox(self)
        (box.repo / "marker.txt").write_text("edited and not committed\n")
        (box.repo / "new-file.txt").write_text("untracked\n")
        before = box.git(box.repo, "status", "--porcelain"), box.git(box.repo, "rev-parse", "HEAD"), box.git(box.repo, "branch", "--show-current")
        box.run(str(box.repo))
        self.assertEqual(before, (box.git(box.repo, "status", "--porcelain"), box.git(box.repo, "rev-parse", "HEAD"), box.git(box.repo, "branch", "--show-current")))
        for tool in ("osv-scanner", "semgrep", "zizmor"):
            seen = (box.notes / ("tree-%s.lst" % tool)).read_text().splitlines()
            self.assertIn("./marker.txt", seen)
            self.assertNotIn("./new-file.txt", seen)
            self.assertNotIn("./link-out", seen, "a symbolic link is not written to the scanned tree")
            self.assertNotIn("./.git", seen)

    def test_no_hook_of_the_checkout_runs_when_the_script_fetches(self):
        box = Sandbox(self)
        marker = box.root / "hook-ran"
        (box.repo / "hooks-in-the-tree").mkdir()
        Sandbox.executable(box.repo / "hooks-in-the-tree" / "reference-transaction", WRITES_A_MARKER.format(marker=marker))
        box.git(box.repo, "config", "core.hooksPath", "hooks-in-the-tree")
        sha = box.commit_upstream({"marker.txt": b"second\n"})
        done = box.run(str(box.repo))
        self.assertIn("commit %s of " % sha[:12], done.stdout.splitlines()[0])
        self.assertFalse(marker.exists(), "a hook of the checkout ran during the fetch")
        box.git(box.repo, "fetch", "-q", "origin")  # the same hook does run for a plain fetch, so the test can fail
        box.commit_upstream({"marker.txt": b"third\n"})
        box.git(box.repo, "fetch", "-q", "origin")
        self.assertTrue(marker.exists())

    def test_no_filter_or_attribute_of_the_commit_takes_part_in_reading_its_files(self):
        box = Sandbox(self, files={".gitattributes": b"* filter=probe\nmarker.txt export-ignore\n"})
        marker = box.root / "filter-ran"
        Sandbox.executable(box.root / "filter.sh", WRITES_A_MARKER.format(marker=marker))
        box.git(box.repo, "config", "filter.probe.smudge", str(box.root / "filter.sh"))
        box.run(str(box.repo))
        self.assertFalse(marker.exists(), "a filter the commit's attributes name ran")
        self.assertIn("./marker.txt", (box.notes / "tree-semgrep.lst").read_text().splitlines(), "export-ignore hid a file from the scan")

    def test_two_paths_that_differ_only_in_case_stop_the_scan_of_that_repo(self):
        for twins in ({".github/workflows/CI.yml": b"on: push\n"}, {"MARKER.txt/inner.txt": b"x\n"}):
            box = Sandbox(self)
            index = box.root / "index"
            for name, content in twins.items():  # written through git's own store, so a disk without case can hold the test
                blob = subprocess.run(["git", "-C", str(box.upstream), "hash-object", "-w", "--stdin"], input=content, capture_output=True, check=True).stdout.decode().strip()
                env = {**os.environ, **GIT_ENV, "GIT_INDEX_FILE": str(index)}
                subprocess.run(["git", "-C", str(box.upstream), "read-tree", "HEAD"], check=True, env=env)
                subprocess.run(["git", "-C", str(box.upstream), "update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, name)], check=True, env=env)
                tree = subprocess.run(["git", "-C", str(box.upstream), "write-tree"], check=True, env=env, capture_output=True, text=True).stdout.strip()
                commit = subprocess.run(["git", "-C", str(box.upstream), "commit-tree", tree, "-p", "HEAD", "-m", "twins"], check=True, capture_output=True, text=True,
                                        env={**os.environ, **GIT_ENV}).stdout.strip()
                box.git(box.upstream, "update-ref", "refs/heads/main", commit)
            done = box.run(str(box.repo))
            self.assertEqual(done.returncode, 1, done.stdout)
            self.assertIn("== work: not scanned: two paths of the commit differ only in case or form (", done.stdout.splitlines()[0])
            self.assertEqual(box.calls(), [], "no tool is run on a tree that cannot hold every file")
            self.assertEqual(done.stdout.splitlines()[-1], "checks not run: 1")

    def test_each_tool_is_given_the_flags_that_keep_the_commit_from_hiding_or_fetching_anything(self):
        box = Sandbox(self)
        box.run(str(box.repo))
        self.assertEqual([c.split()[0] for c in box.calls()], list(TOOLS))
        for flag in ("--no-resolve", "--no-ignore", "--no-call-analysis=all"):
            self.assertIn(flag, box.call("osv-scanner"))
        for flag in ("--collect=all", "--strict-collection", "--offline"):
            self.assertIn(flag, box.call("zizmor"))
        for flag in ("--no-git-ignore", "--metrics", "--disable-version-check"):
            self.assertIn(flag, box.call("semgrep"))
        for tool in ("osv-scanner", "semgrep", "zizmor"):
            self.assertFalse(box.call(tool)[-1].startswith(str(box.repo)), tool)

    def test_gitleaks_hides_values_and_reads_the_scratch_repo_never_the_checkout(self):
        box = Sandbox(self)
        (box.repo / ".gitleaks.toml").write_text("[allowlist]\npaths = ['''.*''']\n")  # not committed: must not be used
        (box.repo / ".gitleaksignore").write_text("anything\n")
        box.run(str(box.repo))
        call = box.call("gitleaks")
        self.assertIn("--redact", call)
        self.assertFalse(call[call.index("--config") + 1].startswith(str(box.repo)))
        self.assertFalse(call[call.index("--gitleaks-ignore-path") + 1].startswith(str(box.repo)))
        self.assertTrue(call[-1].endswith("/store.git") and "/security-scan-" in call[-1], call[-1])
        self.assertFalse(call[-1].startswith(str(box.repo)))
        self.assertEqual(call[-4:-2], ["--log-opts=--no-textconv", "--no-ext-diff"])
        self.assertEqual(call[-2], box.git(box.repo, "rev-parse", "origin/main").strip())
        self.assertEqual((box.notes / "log-gitleaks.txt").read_text().split(), [call[-2]], "the scratch repo holds the commit's history")

    def test_a_shallow_clone_is_scanned_and_its_history_read_as_far_as_it_goes(self):
        box = Sandbox(self)
        new = box.commit_upstream({"marker.txt": b"second\n"})
        shallow = box.root / "shallow"
        box.git(None, "clone", "-q", "--depth", "1", "file://%s" % box.upstream, str(shallow))
        done = box.run("--no-fetch", str(shallow))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertTrue(done.stdout.splitlines()[0].endswith(" (a shallow clone: commits before its boundary are not scanned)"), done.stdout)
        self.assertEqual((box.notes / "log-gitleaks.status").read_text().strip(), "0")
        self.assertEqual((box.notes / "log-gitleaks.txt").read_text().split(), [new])
        self.assertNotIn("shallow clone", box.run("--no-fetch", str(box.repo)).stdout)

    def test_a_partial_clone_is_not_scanned_and_no_file_is_fetched_for_it(self):
        # Checked out, it holds the newest files and lacks the older ones: a scanner would read that history as clean.
        for how in ((), ("--no-checkout",)):
            box = Sandbox(self)
            box.commit_upstream({"marker.txt": b"second\n"})
            box.git(box.upstream, "config", "uploadpack.allowFilter", "true")
            partial = box.root / "partial"
            box.git(None, "clone", "-q", "--filter=blob:none", *how, "file://%s" % box.upstream, str(partial))
            packs = sorted(os.listdir(partial / ".git" / "objects" / "pack"))
            for args in (("--no-fetch",), ()):
                done = box.run(*args, str(partial))
                self.assertEqual(done.returncode, 1, done.stdout)
                self.assertEqual(done.stdout.splitlines()[0], "== partial: not scanned: this clone does not hold the whole history of the commit "
                                 "(a partial clone has to fetch it, and this script fetches no single file)")
                self.assertEqual(sorted(os.listdir(partial / ".git" / "objects" / "pack")), packs, "a missing file was fetched")
            self.assertEqual(box.calls(), [], how)

    def test_a_replace_ref_of_the_checkout_does_not_change_what_is_read(self):
        box = Sandbox(self)
        sha = box.git(box.repo, "rev-parse", "origin/main").strip()
        box.git(box.repo, "checkout", "-q", "--orphan", "other")
        (box.repo / "swapped-in.txt").write_text("x\n")
        box.git(box.repo, "add", "-A")
        box.git(box.repo, "commit", "-q", "-m", "other")
        box.git(box.repo, "replace", sha, "HEAD")
        self.assertIn("swapped-in.txt", box.git(box.repo, "ls-tree", "-r", "--name-only", sha), "plain git does follow the replace ref")
        box.run("--no-fetch", str(box.repo))
        seen = (box.notes / "tree-semgrep.lst").read_text().splitlines()
        self.assertIn("./marker.txt", seen)
        self.assertNotIn("./swapped-in.txt", seen)

    def test_a_program_the_checkout_s_git_settings_name_is_not_run_to_read_the_commit(self):
        box = Sandbox(self)
        head, _, message = box.git(box.upstream, "cat-file", "commit", "HEAD").partition("\n\n")
        signed = head + "\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n not a signature\n -----END PGP SIGNATURE-----\n\n" + message
        sha = subprocess.run(["git", "-C", str(box.upstream), "hash-object", "-t", "commit", "-w", "--stdin"], input=signed.encode(), capture_output=True,
                             check=True).stdout.decode().strip()
        box.git(box.upstream, "update-ref", "refs/heads/main", sha)
        marker = box.root / "program-ran"
        Sandbox.executable(box.root / "verify.sh", '#!/bin/sh\necho ran >> "%s"\nexit 1\n' % marker)
        box.git(box.repo, "config", "log.showSignature", "true")
        box.git(box.repo, "config", "gpg.program", str(box.root / "verify.sh"))
        box.git(box.repo, "config", "color.ui", "always")
        done = box.run(str(box.repo))
        self.assertTrue(done.stdout.startswith("== work at origin/HEAD, commit %s of 2" % sha[:12]), done.stdout.splitlines()[0])
        self.assertFalse(marker.exists(), "a program named in the checkout's git settings ran")
        box.git(box.repo, "log", "-1", "origin/main")  # plain git does run it, so the test can fail
        self.assertTrue(marker.exists())

    def test_reading_the_commit_s_files_has_a_deadline_that_holds_inside_one_read(self):
        box = Sandbox(self)
        Sandbox.executable(box.plain / "git", '#!/bin/sh\ncase " $* " in *" cat-file --batch "*) sleep 300 & echo $! > "%s/child.pid"; wait ;; esac\nexec "%s" "$@"\n'
                           % (box.notes, shutil.which("git")))
        done = box.run("--timeout", "1", "--no-fetch", str(box.repo))
        self.assertEqual(done.stdout.splitlines()[0], "== work: not scanned: reading the commit's files ran out of time (1 seconds)")
        self.assertTrue(gone(int((box.notes / "child.pid").read_text())))
        self.assertEqual(box.scratch_left(), [])

    def test_a_scanner_is_given_no_token_a_home_of_its_own_and_no_path_into_the_repo(self):
        box = Sandbox(self)
        inside = box.repo / "node_modules" / ".bin"
        inside.mkdir(parents=True)
        box.run(str(box.repo), path="%s:%s:%s" % (inside, box.stand_ins, box.plain))
        for tool in TOOLS:
            env = dict(line.split("=", 1) for line in (box.notes / ("env-%s.txt" % tool)).read_text().splitlines() if "=" in line)
            self.assertFalse([name for name in env if "TOKEN" in name], tool)
            self.assertNotEqual(env["HOME"], str(box.root / "real-home"))
            self.assertTrue(env["HOME"].endswith("/home") and "security-scan-" in env["HOME"], env["HOME"])
            self.assertEqual(env["PATH"], "%s:%s" % (box.stand_ins, box.plain))
            self.assertEqual((env["GIT_CONFIG_KEY_0"], env["GIT_CONFIG_VALUE_0"]), ("core.hooksPath", "/dev/null"))
            self.assertEqual([env[name] for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_NO_REPLACE_OBJECTS", "GIT_NO_LAZY_FETCH")],
                             ["/dev/null", "1", "1", "1"])

    def test_a_tool_that_is_not_installed_is_not_run_and_never_clean(self):
        box = Sandbox(self)
        (box.stand_ins / "semgrep").unlink()
        done = box.run(str(box.repo))
        self.assertEqual(done.returncode, 1)
        self.assertIn("code (semgrep): not run: semgrep is not installed", done.stdout.splitlines())
        self.assertNotIn("code (semgrep): 0 findings", done.stdout)
        self.assertIn("workflows (zizmor): 3 findings", done.stdout)
        self.assertEqual(done.stdout.splitlines()[-1], "checks not run: 1")

    def test_a_tool_that_fails_is_not_run_and_what_it_printed_is_not_repeated(self):
        box = Sandbox(self)
        (box.notes / "fail-osv-scanner").write_text("error near: key = VALUE-FROM-A-FILE\n")
        (box.notes / "status-osv-scanner").write_text("127")
        done = box.run(str(box.repo))
        self.assertEqual(done.returncode, 1)
        self.assertIn("dependencies (osv-scanner): not run: exit status 127", done.stdout.splitlines())
        self.assertNotIn("VALUE-FROM-A-FILE", done.stdout + done.stderr)
        self.assertIn("secrets (gitleaks): 1 finding", done.stdout)

    def test_a_report_that_is_not_json_or_not_the_expected_shape_is_not_run(self):
        box = Sandbox(self)
        Sandbox.executable(box.stand_ins / "zizmor", "#!/bin/sh\necho not json\n")
        Sandbox.executable(box.stand_ins / "semgrep", '#!/bin/sh\nfor a in "$@"; do case $p in --json-output) echo \'{"results": [7]}\' > "$a";; esac; p=$a; done\n')
        done = box.run(str(box.repo))
        self.assertIn("workflows (zizmor): not run: its report could not be read", done.stdout.splitlines())
        self.assertIn("code (semgrep): not run: its report could not be used (AttributeError)", done.stdout.splitlines())
        self.assertEqual(done.stdout.splitlines()[-1], "checks not run: 2")

    def test_zizmor_is_not_asked_when_the_commit_has_no_workflow_file_and_any_failure_of_it_is_not_run(self):
        box = Sandbox(self, workflow=False)
        done = box.run(str(box.repo))
        self.assertIn("workflows (zizmor): 0 findings", done.stdout.splitlines())
        self.assertNotIn("zizmor", [c.split()[0] for c in box.calls()])
        for name in ("sub/action.yaml", ".github/dependabot.yml", ".pre-commit-config.yaml"):
            box = Sandbox(self, workflow=False, files={name: b"x: 1\n"})
            (box.notes / "status-zizmor").write_text("3")
            (box.notes / "fail-zizmor").write_text("error: no inputs collected\n")
            done = box.run(str(box.repo))
            self.assertIn("workflows (zizmor): not run: exit status 3", done.stdout.splitlines(), name)
            self.assertEqual(done.returncode, 1)

    def test_a_tool_found_only_inside_the_scanned_repo_is_not_run(self):
        box = Sandbox(self)
        planted = box.repo / "bin"
        planted.mkdir()
        shutil.copy(box.stand_ins / "zizmor", planted / "zizmor")
        (box.stand_ins / "zizmor").unlink()
        done = box.run(str(box.repo), path="%s:%s:%s" % (box.stand_ins, planted, box.plain))
        self.assertIn("workflows (zizmor): not run: zizmor was found only inside a folder being scanned", done.stdout.splitlines())
        self.assertNotIn("zizmor", " ".join(c.split()[0] for c in box.calls()))

    def test_git_found_only_inside_the_scanned_repo_scans_nothing(self):
        box = Sandbox(self)
        planted = box.repo / "bin"
        planted.mkdir()
        shutil.copy(box.plain / "git", planted / "git")
        (box.plain / "git").unlink()
        done = box.run(str(box.repo), path="%s:%s:%s" % (box.stand_ins, planted, box.plain))
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout.splitlines(), ["== nothing scanned: git was found only inside a folder being scanned", "checks not run: 1"])

    def test_a_tool_out_of_time_is_not_run_and_what_it_started_is_stopped(self):
        box = Sandbox(self)
        Sandbox.executable(box.stand_ins / "semgrep", SLOW.format(notes=box.notes))
        done = box.run("--timeout", "1", str(box.repo))
        self.assertIn("code (semgrep): not run: ran out of time (1 seconds)", done.stdout.splitlines())
        self.assertIn("workflows (zizmor): 3 findings", done.stdout)
        self.assertTrue(gone(int((box.notes / "child.pid").read_text())), "the tool's child outlived the script")

    def test_a_run_that_is_stopped_or_loses_its_terminal_stops_its_tool_and_removes_its_scratch_folder(self):
        for sent, status in ((signal.SIGTERM, 143), (signal.SIGHUP, 129), (signal.SIGQUIT, 131), (signal.SIGINT, 130)):
            box = Sandbox(self)
            Sandbox.executable(box.stand_ins / "osv-scanner", SLOW.format(notes=box.notes))
            running = subprocess.Popen([sys.executable, "-I", str(SCRIPT), str(box.repo)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=box.env())
            for _ in range(100):
                if (box.notes / "child.pid").exists() and (box.notes / "child.pid").read_text().strip():
                    break
                time.sleep(0.1)
            self.assertEqual(len(box.scratch_left()), 1)
            running.send_signal(sent)
            running.send_signal(sent)  # a closing terminal can send it twice: the second must not cut the clean-up
            running.communicate(timeout=20)
            self.assertEqual(running.returncode, status)
            self.assertEqual(box.scratch_left(), [])
            self.assertTrue(gone(int((box.notes / "child.pid").read_text())))

    def test_it_refuses_to_run_where_it_cannot_stop_what_it_starts(self):
        said = io.StringIO()
        with mock.patch.object(scan.os, "name", "nt"), contextlib.redirect_stderr(said):
            self.assertEqual(scan.main(["/somewhere"]), 2)
        self.assertIn("it runs on macOS and Linux only", said.getvalue())

    def test_a_kind_a_github_scanner_owns_is_not_run_here(self):
        box = Sandbox(self, profile={"scanners": {"dependencies": "dependabot", "secrets": "secret-scanning", "code": "codeql", "workflows": "zizmor"}})
        done = box.run(str(box.repo))
        self.assertEqual(done.returncode, 0)
        lines = done.stdout.splitlines()
        self.assertIn("dependencies: not run here: dependabot owns this check on GitHub (the profile's scanners.dependencies)", lines)
        self.assertIn("secrets: not run here: secret-scanning owns this check on GitHub (the profile's scanners.secrets)", lines)
        self.assertIn("code: not run here: codeql owns this check on GitHub (the profile's scanners.code)", lines)
        self.assertIn("workflows (zizmor): 3 findings", lines)
        self.assertEqual([c.split()[0] for c in box.calls()], ["zizmor"])

    def test_a_scanner_that_runs_in_ci_does_not_stop_the_scan_of_the_branch(self):
        box = Sandbox(self, profile={"scanners": {"secrets": "gitleaks", "code": "semgrep"}})
        box.run(str(box.repo))
        self.assertEqual([c.split()[0] for c in box.calls()], list(TOOLS))

    def test_a_branch_given_as_the_ref_cannot_switch_off_its_own_scan(self):
        box = Sandbox(self)
        box.commit_upstream({scan.PROFILE: json.dumps({"scanners": {"secrets": "secret-scanning", "code": "codeql"}}).encode()}, branch="feature")
        done = box.run("--ref", "origin/feature", str(box.repo))
        self.assertIn("== work at origin/feature, commit ", done.stdout)
        self.assertEqual([c.split()[0] for c in box.calls()], list(TOOLS))
        self.assertNotIn("not run here", done.stdout)

    def test_the_base_branch_s_profile_still_decides_when_another_ref_is_scanned(self):
        box = Sandbox(self, profile={"scanners": {"code": "codeql"}})
        box.commit_upstream({scan.PROFILE: b"{}"}, branch="feature")
        done = box.run("--ref", "origin/feature", str(box.repo))
        self.assertIn("code: not run here: codeql owns this check on GitHub (the profile's scanners.code)", done.stdout.splitlines())

    def test_the_base_branch_the_profile_names_is_the_one_scanned(self):
        box = Sandbox(self, profile={"branches": {"base": "dev"}}, branches=("main", "dev"))
        self.assertIn("== work at origin/dev, commit ", box.run(str(box.repo)).stdout)

    def test_a_base_branch_name_that_is_not_a_branch_name_falls_back_to_the_default_branch(self):
        for base in ("--upload-pack=x", "gone", 7):
            box = Sandbox(self, profile={"branches": {"base": base}})
            self.assertIn("== work at origin/HEAD, commit ", box.run(str(box.repo)).stdout, base)

    def test_a_profile_that_is_not_text_is_no_profile_and_the_next_repo_is_still_scanned(self):
        box, other = Sandbox(self, profile=b"\xff\xfe{ not json"), Sandbox(self)
        done = box.run(str(box.repo), str(other.repo))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(done.stdout.count("== work at origin/HEAD, commit "), 2)
        self.assertEqual(done.stderr, "")

    def test_a_ref_can_be_given_and_one_that_is_no_commit_is_not_scanned(self):
        box = Sandbox(self)
        self.assertIn("== work at main, commit ", box.run("--ref", "main", "--no-fetch", str(box.repo)).stdout)
        done = box.run("--ref", "nowhere", str(box.repo))
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout.splitlines()[0], "== work: not scanned: nowhere is not a commit in this repo")
        self.assertEqual(box.calls()[len(TOOLS):], [])

    def test_a_fetch_that_fails_is_said_and_the_scan_goes_on(self):
        box = Sandbox(self)
        box.git(box.repo, "remote", "set-url", "origin", str(box.root / "gone"))
        done = box.run(str(box.repo))
        self.assertIn("(git fetch failed: this may not be the newest commit)", done.stdout.splitlines()[0])
        self.assertIn("workflows (zizmor): 3 findings", done.stdout)

    def test_new_commits_on_the_remote_are_fetched_before_the_scan_unless_told_not_to(self):
        box = Sandbox(self)
        old = box.git(box.upstream, "rev-parse", "HEAD").strip()
        new = box.commit_upstream({"marker.txt": b"second\n"})
        self.assertIn("commit %s of " % old[:12], box.run("--no-fetch", str(box.repo)).stdout.splitlines()[0])
        self.assertIn("commit %s of " % new[:12], box.run(str(box.repo)).stdout.splitlines()[0])

    def test_several_folders_are_scanned_one_after_the_other_and_a_folder_that_is_no_repo_is_said(self):
        box = Sandbox(self)
        plain = box.root / "not-a-repo"
        plain.mkdir()
        done = box.run(str(box.repo), str(plain), str(box.repo))
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout.count("== work at origin/HEAD"), 2)
        self.assertIn("== not-a-repo: not scanned: not a git repo", done.stdout.splitlines())
        self.assertEqual(done.stdout.splitlines()[-1], "checks not run: 1")

    def test_misuse_exits_2_and_scans_nothing(self):
        box = Sandbox(self)
        for args in ((), ("--ref",), ("--ref", "-x", str(box.repo)), ("--timeout", "0", str(box.repo)), ("--fix", str(box.repo))):
            done = box.run(*args)
            self.assertEqual(done.returncode, 2, args)
            self.assertIn("usage: security-scan.py", done.stderr)
        self.assertEqual(box.calls(), [])


class WhereItIsNamed(unittest.TestCase):
    def test_the_extras_plugin_and_the_docs_name_the_script(self):
        for path in (EXTRAS / "README.md", EXTRAS / "skills" / "extras-scripts" / "SKILL.md", ROOT / "docs" / "repository-layout.md",
                     ROOT / "docs" / "security-checks.md", ROOT / "PRIVACY.md", CORE / "skills" / "setup-guides" / "guides" / "scanners.md"):
            self.assertTrue("security-scan" in path.read_text(), path)

    def test_the_guide_says_what_it_is_for_and_what_it_is_not(self):
        guide = (CORE / "skills" / "setup-guides" / "guides" / "scanners.md").read_text()
        for phrase in ("**E. Scan the code already on the base branch (optional).**", "`security-scan.py`", "report only",
                       "It runs on your computer or in a cloud session, never as a billed job", "osv-scanner", "is printed as `not run`, never as clean",
                       "`dependabot`, `secret-scanning`, `codeql`", "never by its value", "does not make the reviewers read anything",
                       "an empty home folder and no token", "is not a review of that branch", "A partial clone is not scanned", "A shallow clone is scanned as far as its history goes",
                       "`--no-fetch` skips it"):
            self.assertTrue(phrase in guide, phrase)

    def test_the_privacy_statement_says_where_each_tool_calls(self):
        row = next(line for line in (ROOT / "PRIVACY.md").read_text().splitlines() if "security-scan.py" in line)
        for phrase in ("`api.osv.dev`", "`semgrep.dev`", "gitleaks and zizmor", "send nothing", "an empty home folder", "no token"):
            self.assertTrue(phrase in row, phrase)
        self.assertNotIn("api.deps.dev", row)

    def test_the_script_says_how_it_is_run_and_that_it_only_reports(self):
        text = " ".join(SCRIPT.read_text().split())  # the header is wrapped, so a phrase may sit on two lines
        for phrase in ("Usage: security-scan.py [--ref <ref>] [--no-fetch] [--timeout <seconds>] <repo folder>...", "Report only",
                       "never the value", "is never reported as clean", "never follow it", "a branch cannot switch off its own scan",
                       "What the scanned commit can still do", "No single file is fetched", "replace refs take no part in what is read",
                       "A shallow clone is scanned as far as its history goes", "The checkout's own git folder is trusted",
                       "which can name programs git runs for a fetch"):
            self.assertTrue(phrase in text, phrase)
        self.assertTrue(os.access(SCRIPT, os.X_OK), "the extras-scripts skill runs it by its path")


if __name__ == "__main__":
    unittest.main()
