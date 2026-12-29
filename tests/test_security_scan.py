"""Holds ATEAM-100: `security-scan.py` scans a repo's base branch with four free tools and prints the critical and
high findings, report only.

The reports the parsers read are recorded, not written to match them: tests/fixtures/security-scan/*.json is what
osv-scanner 2.8.1, gitleaks 8.30.1, Semgrep 1.190.0 and zizmor 1.33.1 really printed for one small sample repo
(an old lockfile, a web handler that runs its input, a workflow that checks out a fork's code, a made-up key).
Two edits were made to the recordings and no other: the folder the sample sat in is written @TREE@, and the
commit author's name and email in gitleaks' report are blank. The runs of the whole script put small stand-ins
for the four tools on PATH, each of which hands back its recording, so no test needs a tool installed or the
network. Run: python3 -I -m unittest discover -s tests"""
import importlib.util, json, os, pathlib, shutil, stat, subprocess, sys, tempfile, unittest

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
if [ -f "{notes}/fail-$name" ]; then cat "{notes}/fail-$name" >&2; exit "$(cat "{notes}/status-$name")"; fi
case $name in
  osv-scanner) sed "s|@TREE@|$tree|g" "{fixtures}/osv.json" > "$out" ;;
  gitleaks) cp "{fixtures}/gitleaks.json" "$out" ;;
  semgrep) sed "s|@TREE@|$tree|g" "{fixtures}/semgrep.json" > "$out" ;;
  zizmor) sed "s|@TREE@|$tree|g" "{fixtures}/zizmor.json" ;;
esac
"""
TOOLS = ("osv-scanner", "gitleaks", "semgrep", "zizmor")


class Sandbox:
    """A repo cloned from an upstream, so it has `origin/HEAD`, and a PATH that holds only the four stand-ins and
    the plain programs they and the script need, so a scanner really installed on this computer is never run."""

    def __init__(self, case, profile=None, branches=("main",)):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="security-scan-test-"))
        case.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.notes = self.root / "notes"
        self.stand_ins = self.root / "stand-ins"
        self.plain = self.root / "plain"
        for folder in (self.notes, self.stand_ins, self.plain):
            folder.mkdir()
        for program in ("git", "sh", "sed", "find", "sort", "cat", "cp", "basename", "env"):
            self.executable(self.plain / program, '#!/bin/sh\nexec "%s" "$@"\n' % shutil.which(program))
        for tool in TOOLS:
            self.executable(self.stand_ins / tool, STAND_IN.format(notes=self.notes, fixtures=FIXTURES))
        upstream = self.root / "upstream"
        self.git(None, "init", "-q", "-b", "main", str(upstream))
        (upstream / "marker.txt").write_text("committed\n")
        (upstream / ".github").mkdir()
        (upstream / ".github" / "note.txt").write_text("x\n")
        os.symlink("/etc/hosts", upstream / "link-out")
        if profile is not None:
            (upstream / ".claude").mkdir()
            (upstream / ".claude" / "bht-profile.json").write_text(json.dumps(profile))
        self.git(upstream, "add", "-A")
        self.git(upstream, "commit", "-q", "-m", "first")
        for branch in branches[1:]:
            self.git(upstream, "branch", branch)
        self.repo = self.root / "work"
        self.git(None, "clone", "-q", str(upstream), str(self.repo))

    @staticmethod
    def executable(path, text):
        path.write_text(text)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def git(self, folder, *args):
        argv = ["git"] + (["-C", str(folder)] if folder else []) + list(args)
        return subprocess.run(argv, check=True, capture_output=True, text=True, env={**os.environ, **GIT_ENV}).stdout

    def run(self, *args, path=None):
        env = {**GIT_ENV, "PATH": path or "%s:%s" % (self.stand_ins, self.plain), "HOME": str(self.root), "TMPDIR": str(self.root),
               "GH_TOKEN": "a-token-no-scanner-needs", "PM_TOKEN": "another"}
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, env=env)

    def calls(self):
        log = self.notes / "calls.log"
        return log.read_text().splitlines() if log.exists() else []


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

    def test_every_tool_is_given_a_tree_outside_the_repo(self):
        box = Sandbox(self)
        box.run(str(box.repo))
        calls = box.calls()
        self.assertEqual([c.split()[0] for c in calls], list(TOOLS))
        for call in calls:
            tree = call.split()[-1] if not call.startswith("gitleaks") else call.split()[call.split().index("--gitleaks-ignore-path") + 1]
            self.assertFalse(tree.startswith(str(box.repo)), call)
            self.assertFalse(os.path.exists(tree), "the scratch folder is removed when the run ends")

    def test_gitleaks_is_told_to_hide_values_and_is_given_a_config_that_is_not_the_checkout_s(self):
        box = Sandbox(self)
        (box.repo / ".gitleaks.toml").write_text("[allowlist]\npaths = ['''.*''']\n")  # not committed: must not be used
        box.run(str(box.repo))
        call = next(c for c in box.calls() if c.startswith("gitleaks")).split()
        self.assertIn("--redact", call)
        self.assertFalse(call[call.index("--config") + 1].startswith(str(box.repo)))
        self.assertEqual(call[-1], str(box.repo.resolve()))
        self.assertRegex(call[-2], r"^--log-opts=[0-9a-f]{40}$")

    def test_a_scanner_is_given_no_token(self):
        box = Sandbox(self)
        box.run(str(box.repo))
        for tool in TOOLS:
            env = (box.notes / ("env-%s.txt" % tool)).read_text()
            self.assertNotIn("TOKEN", env)
            self.assertIn("PATH=", env)

    def test_a_tool_that_is_not_installed_is_not_run_and_never_clean(self):
        box = Sandbox(self)
        (box.stand_ins / "semgrep").unlink()
        done = box.run(str(box.repo))
        self.assertEqual(done.returncode, 1)
        self.assertIn("code (semgrep): not run: semgrep is not installed", done.stdout.splitlines())
        self.assertNotIn("code (semgrep): 0 findings", done.stdout)
        self.assertIn("workflows (zizmor): 3 findings", done.stdout)
        self.assertEqual(done.stdout.splitlines()[-1], "checks not run: 1")

    def test_a_tool_that_fails_is_not_run_with_its_last_line_as_the_reason(self):
        box = Sandbox(self)
        (box.notes / "fail-osv-scanner").write_text("first line\ncould not reach the database\x1b[0m\n")
        (box.notes / "status-osv-scanner").write_text("127")
        done = box.run(str(box.repo))
        self.assertEqual(done.returncode, 1)
        self.assertIn("dependencies (osv-scanner): not run: exit status 127: could not reach the database[0m", done.stdout.splitlines())
        self.assertIn("secrets (gitleaks): 1 finding", done.stdout)

    def test_a_report_that_is_not_json_is_not_run(self):
        box = Sandbox(self)
        Sandbox.executable(box.stand_ins / "zizmor", "#!/bin/sh\necho not json\n")
        done = box.run(str(box.repo))
        self.assertIn("workflows (zizmor): not run: its report could not be read", done.stdout.splitlines())
        self.assertEqual(done.returncode, 1)

    def test_zizmor_with_nothing_to_check_is_no_finding_and_any_other_status_3_is_not_run(self):
        box = Sandbox(self)
        (box.notes / "status-zizmor").write_text("3")
        (box.notes / "fail-zizmor").write_text("fatal: no audit was performed\nerror: no inputs collected\n")
        done = box.run(str(box.repo))
        self.assertIn("workflows (zizmor): 0 findings", done.stdout.splitlines())
        self.assertEqual(done.returncode, 0)
        (box.notes / "fail-zizmor").write_text("error: something else\n")
        done = box.run(str(box.repo))
        self.assertIn("workflows (zizmor): not run: exit status 3: error: something else", done.stdout.splitlines())

    def test_a_tool_found_only_inside_the_scanned_repo_is_not_run(self):
        box = Sandbox(self)
        planted = box.repo / "bin"
        planted.mkdir()
        shutil.copy(box.stand_ins / "zizmor", planted / "zizmor")
        (box.stand_ins / "zizmor").unlink()
        done = box.run(str(box.repo), path="%s:%s:%s" % (box.stand_ins, planted, box.plain))
        self.assertIn("workflows (zizmor): not run: zizmor was found only inside a folder being scanned", done.stdout.splitlines())
        self.assertNotIn("zizmor", " ".join(c.split()[0] for c in box.calls()))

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

    def test_the_base_branch_the_profile_names_is_the_one_scanned(self):
        box = Sandbox(self, profile={"branches": {"base": "dev"}}, branches=("main", "dev"))
        self.assertIn("== work at origin/dev, commit ", box.run(str(box.repo)).stdout)

    def test_a_base_branch_name_that_is_not_a_branch_name_falls_back_to_the_default_branch(self):
        for base in ("--upload-pack=x", "gone", 7):
            box = Sandbox(self, profile={"branches": {"base": base}})
            self.assertIn("== work at origin/HEAD, commit ", box.run(str(box.repo)).stdout, base)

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
        upstream = box.root / "upstream"
        old = box.git(upstream, "rev-parse", "HEAD").strip()
        (upstream / "marker.txt").write_text("second\n")
        box.git(upstream, "commit", "-q", "-am", "second")
        new = box.git(upstream, "rev-parse", "HEAD").strip()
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
                     ROOT / "docs" / "security-checks.md", CORE / "skills" / "setup-guides" / "guides" / "scanners.md"):
            self.assertIn("security-scan", path.read_text(), path)

    def test_the_guide_says_what_it_is_for_and_what_it_is_not(self):
        guide = (CORE / "skills" / "setup-guides" / "guides" / "scanners.md").read_text()
        for phrase in ("**E. Scan the code already on the base branch (optional).**", "`security-scan.py`", "report only",
                       "It runs on your computer or in a cloud session, never as a billed job", "osv-scanner", "is printed as `not run` with the reason, never as clean",
                       "`dependabot`, `secret-scanning`, `codeql`", "never by its value", "does not make the reviewers read anything"):
            self.assertIn(phrase, guide, phrase)

    def test_the_script_says_how_it_is_run_and_that_it_only_reports(self):
        text = SCRIPT.read_text()
        for phrase in ("Usage: security-scan.py [--ref <ref>] [--no-fetch] [--timeout <seconds>] <repo folder>...", "Report only",
                       "never the value", "is never\nreported as clean", "never follow it"):
            self.assertIn(phrase, text, phrase)


if __name__ == "__main__":
    unittest.main()
