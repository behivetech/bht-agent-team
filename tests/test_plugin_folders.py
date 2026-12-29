"""Issue #29: the core plugin's folder holds only the plugin, and the extras plugin holds the rest.

The core folder meets the directory's limits; nothing in it needs a file of the extras plugin unless the profile
or the session says the extras plugin is there; the two plugins meet where they must (the server's tool names, the
scripts the server runs, the labels it guards); and the npm package ships both folders.
Run: python3 -I -m unittest discover -s tests
"""
import json, os, pathlib, re, shutil, subprocess, unittest

from layout import CORE, EXTRAS, ROOT

KIB = 1024
LOCKFILES = {"package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb", "uv.lock",
             "poetry.lock", "Pipfile.lock", "Gemfile.lock", "Cargo.lock", "composer.lock", "go.sum"}
# Package launchers: each downloads a package and runs it (the directory's own list).
RUNNERS = re.compile(r"(?<![\w-])(?:npx|bunx|uvx|pnpm\s+dlx|yarn\s+dlx|pipx\s+run|uv\s+run|npm\s+exec)(?![\w-])")
# The same, where a shell would run it: at the start of a command, not inside a pattern that recognises one.
RUNNER_CALLS = re.compile(r"(?:^|[;&(`]|\|\s|\$\(|\bexec|\bthen|\bdo|\belse)\s*(?:\w+=\S*\s+)*" + RUNNERS.pattern, re.M)
CREDENTIALS = re.compile(r"ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,}|gho_[A-Za-z0-9]{36}|npm_[A-Za-z0-9]{36}|AKIA[0-9A-Z]{16}"
                         r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|sk-[A-Za-z0-9]{32,}|xox[baprs]-[A-Za-z0-9-]{10,}|_authToken=[^\s$]")
HOOK_EVENTS = {"SessionStart", "SessionEnd", "PreToolUse", "PostToolUse", "PostToolUseFailure", "UserPromptSubmit", "Stop",
               "SubagentStart", "SubagentStop", "PreCompact", "PostCompact", "Notification", "PermissionRequest"}
# Every file that lives only in the extras plugin, as the core would name it by path.
EXTRAS_ONLY = sorted({f"scripts/{path.name}" for path in (EXTRAS / "scripts").iterdir()} | {"cloud/setup.sh", "cloud/README.md", "installer/", "mcp/bin/", "mcp/dist/", "mcp/src/"})


def files(folder):
    """Every file under a folder, as git and the directory see it: nothing ignored, nothing in .git."""
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", str(folder)],
                         capture_output=True, text=True, check=True).stdout
    return sorted(ROOT / rel for rel in out.split("\0") if rel)


def text_files(folder):
    return [path for path in files(folder) if path.suffix != ".png"]


def front_matter(path):
    text = path.read_text()
    if not text.startswith("---\n") or "\n---" not in text[4:]:
        return None
    return text[4:text.index("\n---", 4)]


class TheCoreFolderMeetsTheDirectoryLimits(unittest.TestCase):
    """The limits of the directory's pre-submission checklist, as read again for this issue."""

    def setUp(self):
        self.files = files(CORE)

    def test_it_is_a_folder_of_its_own_with_a_manifest_a_readme_and_a_license(self):
        self.assertTrue((CORE / ".claude-plugin" / "plugin.json").is_file())
        self.assertGreaterEqual(len(re.findall(r"\b\w+\b", re.sub(r"```.*?```", "", (CORE / "README.md").read_text(), flags=re.S))), 40)
        self.assertEqual((CORE / "LICENSE").read_text(), (ROOT / "LICENSE").read_text())
        self.assertEqual(json.loads((CORE / ".claude-plugin" / "plugin.json").read_text())["license"], "MIT")

    def test_fewer_than_512_files_none_over_256_kib(self):
        self.assertLess(len(self.files), 512)
        for path in self.files:
            self.assertLess(path.stat().st_size, 256 * KIB, path)

    def test_no_binary_but_the_icon(self):
        for path in self.files:
            data = path.read_bytes()
            if path.relative_to(CORE).as_posix() == ".claude-plugin/icon.png":
                self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
                continue
            self.assertNotIn(b"\0", data, path)
            data.decode("utf-8")  # raises on a file that is not text

    def test_no_lockfile_no_package_manifest_no_system_file(self):
        for path in self.files:
            self.assertNotIn(path.name, LOCKFILES, path)
            self.assertNotIn(path.name, {"package.json", ".npmrc", "bunfig.toml", "uv.toml", "pyproject.toml", "requirements.txt",
                                         ".DS_Store", "Thumbs.db", "desktop.ini"}, path)
            self.assertNotIn("node_modules", path.parts, path)

    def test_no_symlink_no_submodule(self):
        for path in self.files:
            self.assertFalse(path.is_symlink(), path)
        staged = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-s", "--", str(CORE)], capture_output=True, text=True, check=True).stdout
        modes = {line.split()[0] for line in staged.splitlines()}
        self.assertEqual(modes - {"100644", "100755"}, set(), "a symlink (120000) or a submodule (160000)")

    def test_no_executable_folder_at_the_top(self):
        self.assertFalse((CORE / "bin").exists())

    def test_no_package_runner_in_a_hook_or_a_script(self):
        for hook in [h["command"] for groups in json.loads((CORE / "hooks" / "hooks.json").read_text())["hooks"].values() for g in groups for h in g["hooks"]]:
            self.assertIsNone(RUNNERS.search(hook), hook)
        for path in sorted((CORE / "scripts").iterdir()):
            code = "\n".join(line for line in path.read_text().splitlines() if not line.lstrip().startswith("#"))
            self.assertIsNone(RUNNER_CALLS.search(code), path.name)
        # The check finds a call where one is written.
        self.assertIsNotNone(RUNNER_CALLS.search('x=1; npx --yes playwright install'))
        self.assertIsNotNone(RUNNER_CALLS.search('if true; then\n  pnpm dlx foo\nfi'))

    def test_no_plaintext_credential(self):
        for path in text_files(CORE):
            self.assertIsNone(CREDENTIALS.search(path.read_text()), path)

    def test_hooks_json_is_valid(self):
        config = json.loads((CORE / "hooks" / "hooks.json").read_text())
        self.assertIsInstance(config["hooks"], dict)
        for event, groups in config["hooks"].items():
            self.assertIn(event, HOOK_EVENTS)
            for group in groups:
                for hook in group["hooks"]:
                    self.assertEqual(hook["type"], "command")
                    # Each path is written in full from ${CLAUDE_PLUGIN_ROOT}, and names a file in this folder.
                    paths = re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", hook["command"])
                    self.assertEqual(len(paths), 1, hook["command"])
                    self.assertTrue((CORE / paths[0]).is_file(), paths[0])

    def test_every_agent_and_skill_has_valid_front_matter(self):
        documents = sorted((CORE / "agents").glob("*.md")) + sorted((CORE / "skills").glob("*/SKILL.md"))
        self.assertGreater(len(documents), 30)
        for path in documents:
            block = front_matter(path)
            self.assertIsNotNone(block, path)
            keys = {}
            for line in block.splitlines():
                if line.startswith((" ", "\t", "- ")) or not line.strip():
                    continue
                match = re.fullmatch(r"([A-Za-z][\w-]*):(?: (.*))?", line)
                self.assertIsNotNone(match, f"{path}: {line}")
                self.assertNotIn(match.group(1), keys, f"{path}: {match.group(1)} twice")
                keys[match.group(1)] = match.group(2)
            self.assertTrue(keys.get("name"), path)
            description = keys.get("description") or ""
            self.assertTrue(description and not description.startswith(("[", "-", "|", ">")), f"{path}: description is one line of text")
            # Plain YAML cannot hold ": " in an unquoted value; a strict parser stops there (#29 quoted nextjs and turborepo).
            if not description.startswith(('"', "'")):
                self.assertNotRegex(description, r":\s", f"{path}: a colon and a space would end the YAML scalar")
            else:
                self.assertTrue(description.endswith(description[0]), f"{path}: the quoted description is closed")

    def test_no_config_that_launches_a_local_command(self):
        for name in (".mcp.json", ".lsp.json", "monitors"):
            self.assertFalse((CORE / name).exists(), name)
        manifest = json.loads((CORE / ".claude-plugin" / "plugin.json").read_text())
        for key in ("mcpServers", "lspServers", "monitors", "experimental", "channels", "dependencies"):
            self.assertNotIn(key, manifest, key)


class TheCoreNeedsNothingFromTheExtras(unittest.TestCase):
    """Only the core installed: setup and working an issue meet no missing file."""

    def test_every_plugin_root_path_in_the_core_is_in_the_core(self):
        found = 0
        for path in text_files(CORE):
            for rel in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^`\s\"')]+)", path.read_text()):
                if "<" in rel:
                    rel = rel[:rel.index("<")]  # a placeholder (`skills/<name>/SKILL.md`): its folder is there
                found += 1
                self.assertTrue((CORE / rel.rstrip(".,;:\\")).exists(), f"{path.relative_to(CORE)}: {rel}")
        self.assertGreater(found, 10)

    def test_no_core_file_names_an_extras_path_except_as_the_extras_plugin_s(self):
        # A path the core names in passing (a script, cloud/setup.sh, the installer) is on a line that says the file is the
        # extras plugin's, so no agent looks for it in the core's folder. Names without a folder (`codex-review.sh`) are names.
        for path in text_files(CORE):
            for number, line in enumerate(path.read_text().splitlines(), 1):
                for rel in EXTRAS_ONLY:
                    if re.search(rf"(?<![\w./-]){re.escape(rel)}", line):
                        self.assertIn("extras", line, f"{path.relative_to(CORE)}:{number} names {rel}")

    def test_the_core_never_names_the_installer(self):
        for path in text_files(CORE):
            self.assertNotIn("@behivetech/agent-team", path.read_text(), path.relative_to(CORE))

    def test_every_core_script_hook_and_skill_works_from_a_copy_of_the_core_folder_alone(self):
        # The folder is copied without the extras plugin beside it, as a directory install gets it; each hook still runs.
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            alone = os.path.join(tmp, "bht-team")
            shutil.copytree(CORE, alone)
            config = json.loads((CORE / "hooks" / "hooks.json").read_text())
            for groups in config["hooks"].values():
                for group in groups:
                    for hook in group["hooks"]:
                        command = hook["command"].replace("${CLAUDE_PLUGIN_ROOT}", alone)
                        env = {"PATH": os.environ["PATH"], "HOME": tmp, "CI": "1", "CLAUDE_PROJECT_DIR": tmp}
                        r = subprocess.run(["sh", "-c", command], input="{}", capture_output=True, text=True, env=env, cwd=tmp, timeout=60)
                        self.assertEqual(r.returncode, 0, (command, r.stderr))
                        self.assertNotIn("missing", r.stderr, command)

    def test_what_names_the_extras_says_when_they_are_there(self):
        # The reviewer reaches the Codex script only when the profile names codex; the npm and project-sync steps only
        # when the extras plugin's skill is in the session, with a way that needs no extras plugin otherwise.
        # The Codex steps are in a file of the reviewer's review-cases skill.
        reviewer = (CORE / "skills" / "review-cases" / "second-opinion.md").read_text()
        self.assertIn("the profile names the tool, and the session shows whether that plugin is here", reviewer)
        self.assertIn("`skipped: the extras plugin is not installed in this session`", reviewer)
        self.assertIn("the App path below needs the same guard, so it is not tried", reviewer)
        npm = (CORE / "skills" / "npm-publishing" / "SKILL.md").read_text()
        self.assertIn("without it, use the website", npm)
        self.assertIn("Without that plugin, publish the same way by hand", npm)
        self.assertIn("Only when they plan from cloud sessions with the extras plugin", (CORE / "skills" / "setup-project" / "repo-setup.md").read_text())


class ThePluginsMeet(unittest.TestCase):
    """Both installed: the server's tools, the Codex second opinion and the repo copy work as before."""

    def test_the_marketplace_lists_both_folders(self):
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        self.assertEqual([(p["name"], p["source"]) for p in market["plugins"]],
                         [("bht-team", "./plugins/bht-team"), ("bht-team-extras", "./plugins/bht-team-extras")])
        for entry in market["plugins"]:
            manifest = json.loads((ROOT / entry["source"] / ".claude-plugin" / "plugin.json").read_text())
            self.assertEqual(manifest["name"], entry["name"])
        self.assertFalse((ROOT / ".claude-plugin" / "plugin.json").exists(), "the root is the marketplace, not a plugin")

    def test_one_version_in_both_manifests_and_the_package(self):
        versions = {json.loads((folder / ".claude-plugin" / "plugin.json").read_text())["version"] for folder in (CORE, EXTRAS)}
        versions.add(json.loads((ROOT / "package.json").read_text())["version"])
        self.assertEqual(len(versions), 1, versions)

    def test_the_extras_depend_on_the_core_and_say_what_they_contact(self):
        manifest = json.loads((EXTRAS / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(manifest["dependencies"], ["bht-team"])
        self.assertEqual(manifest["network"]["hosts"], ["api.github.com", "registry.npmjs.org", "chatgpt.com", "auth.openai.com", "api.openai.com",
                                                        "registry-1.docker.io", "auth.docker.io", "production.cloudflare.docker.com", "deb.debian.org"])
        self.assertEqual((EXTRAS / "LICENSE").read_text(), (ROOT / "LICENSE").read_text())

    def test_the_core_lists_the_hosts_its_agents_reach(self):
        # api.github.com: the GitHub seam through gh; registry.npmjs.org: the frontend's catalog search. The hooks reach none.
        hosts = json.loads((CORE / ".claude-plugin" / "plugin.json").read_text())["network"]["hosts"]
        self.assertEqual(hosts, ["api.github.com", "registry.npmjs.org"])
        self.assertIn("registry.npmjs.org/-/v1/search", (CORE / "skills" / "frontend-standards" / "component-source.md").read_text())
        self.assertIn("make no network call", json.loads((CORE / "hooks" / "hooks.json").read_text())["description"])

    def test_every_grant_names_the_server_by_the_extras_plugin(self):
        server = next(iter(json.loads((EXTRAS / ".mcp.json").read_text())["mcpServers"]))
        prefix = f"mcp__plugin_bht-team-extras_{server}__"
        grants = 0
        for path in text_files(CORE) + text_files(ROOT / "README.md"):
            text = path.read_text()
            self.assertNotIn("mcp__plugin_bht-team_bht-cli__", text, path)
            grants += text.count(prefix)
        self.assertGreaterEqual(grants, 10)
        copy = (EXTRAS / "installer" / "lib" / "team.mjs").read_text()
        self.assertNotIn("mcp__plugin_bht-team_bht-cli__", copy)
        self.assertIn('.replaceAll("mcp__plugin_bht-team-extras_bht-cli__", "mcp__bht-cli__")', copy)

    def test_the_skills_that_use_the_seams_grant_them(self):
        for name in ["plan-epic", "plan-feature", "refine-issue", "audit-planning", "status", "qa-release", "work-issue"]:
            grants = re.search(r"^allowed-tools: (.*)$", (CORE / "skills" / name / "SKILL.md").read_text(), re.M).group(1)
            self.assertIn("Skill(bht-team:seams)", grants, name)
            self.assertIn("Bash(gh *)", grants, name)
        self.assertIn("Bash(git *)", re.search(r"^allowed-tools: (.*)$", (CORE / "skills" / "status" / "SKILL.md").read_text(), re.M).group(1))

    def test_the_server_finds_its_scripts_beside_it(self):
        launcher = json.loads((EXTRAS / ".mcp.json").read_text())["mcpServers"]["bht-cli"]
        self.assertEqual(launcher["args"], ["${CLAUDE_PLUGIN_ROOT}/mcp/bin/bht-cli.sh"])
        self.assertTrue((EXTRAS / "mcp" / "bin" / "bht-cli.sh").is_file())
        self.assertTrue((EXTRAS / "mcp" / "dist" / "index.js").is_file())
        bundle = (EXTRAS / "mcp" / "dist" / "index.js").read_text()
        for name in re.findall(r'runScript\("([\w.-]+\.py)"', (EXTRAS / "mcp" / "src" / "tools" / "scripts.ts").read_text()):
            self.assertTrue((EXTRAS / "scripts" / name).is_file(), name)
            self.assertIn(name, bundle)

    def test_the_server_guards_the_same_gate_labels_without_the_core_beside_it(self):
        # In the extras plugin's own folder there is no templates/labels.json: the server's fallback must be the same two labels.
        fallback = re.search(r"FALLBACK_HUMAN_ONLY = \[([^\]]*)\]", (EXTRAS / "mcp" / "src" / "repo.ts").read_text()).group(1)
        labels = json.loads((CORE / "templates" / "labels.json").read_text())
        self.assertEqual(re.findall(r'"([\w-]+)"', fallback), [label["name"] for label in labels if label.get("humanOnly")])

    def test_the_extras_scripts_skill_names_files_that_are_there(self):
        skill = (EXTRAS / "skills" / "extras-scripts" / "SKILL.md").read_text()
        named = re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", skill)
        self.assertEqual(sorted(named), ["scripts/codex-review.sh", "scripts/npm-publish-batches.sh", "scripts/npm-trust-all.sh", "scripts/pq-handshake.sh", "scripts/project-sync.py", "scripts/security-scan.py"])
        for rel in named:
            self.assertTrue((EXTRAS / rel).is_file(), rel)
        for path in text_files(CORE):
            for mention in re.findall(r"bht-team-extras:([\w-]+)", path.read_text()):
                self.assertTrue((EXTRAS / "skills" / mention / "SKILL.md").is_file(), (path, mention))

    def test_the_copy_reads_the_core_beside_it(self):
        run = (EXTRAS / "installer" / "lib" / "run.mjs").read_text()
        self.assertIn('export const CORE_ROOT = join(PACKAGE_ROOT, "plugins", "bht-team");', run)
        team = (EXTRAS / "installer" / "lib" / "team.mjs").read_text()
        for each in ['join(CORE_ROOT, "agents")', 'skillsIn(CORE_ROOT), ...skillsIn(EXTRAS_ROOT)', 'scriptsOf(CORE_ROOT, own), ...scriptsOf(EXTRAS_ROOT, extra)',
                     'own("hooks/hooks.json")', 'extra("mcp/dist/index.js")']:
            self.assertIn(each, team)


class TheRepoDocsNameFilesThatExist(unittest.TestCase):
    """The repo's own docs and both plugin READMEs name paths in the new layout."""

    DOCS = [ROOT / "README.md", ROOT / "SECURITY.md", ROOT / "PRIVACY.md", ROOT / "CHANGELOG.md", ROOT / "CLAUDE.md", CORE / "README.md", EXTRAS / "README.md"]
    # Paths that are meant to be somewhere else: a branch, a target repo's files, a branch name the installer creates.
    ELSEWHERE = {"release/2.x", "bht/logs/", "bht/agent-team", ".github/bht-project-sync.py", ".github/ISSUE_TEMPLATE/feature.yml",
                 ".github/workflows/bht-project-sync.yml", ".github/workflows/deploy.yml",
                 "dist/",  # a target repo's build folder, which most repos gitignore
                 "behivetech/bht-agent-team",  # this repository's name on GitHub, as the privacy statement and the submission form give it
                 "refs/remotes/origin/HEAD", "origin/HEAD", "origin/main", "origin/master", "refs/remotes/origin/main"}  # remote-tracking refs in a target repo's git

    def test_every_backticked_path_resolves(self):
        docs = self.DOCS + sorted((ROOT / "docs").rglob("*.md"))
        checked = 0
        for doc in docs:
            bases = [ROOT] if doc.parent == ROOT or "docs" in doc.relative_to(ROOT).parts else [doc.parent, ROOT]
            for number, line in enumerate(doc.read_text().splitlines(), 1):
                for token in re.findall(r"`([^`\s]+)`", line):
                    path = token.rstrip(".,;:)")
                    if "/" not in path or re.match(r"(https?:|\.claude/|~|\$|@|#|/|-|\.\./)", path) or any(c in path for c in "<*{"):
                        continue
                    if path in self.ELSEWHERE:
                        continue
                    checked += 1
                    self.assertTrue(any((base / path).exists() for base in bases), f"{doc.relative_to(ROOT)}:{number}: {token}")
        self.assertGreater(checked, 25)

    def test_the_installer_s_fallback_link_names_the_guides_where_they_are(self):
        preflight = (EXTRAS / "installer" / "lib" / "preflight.mjs").read_text()
        link = re.search(r"https://github\.com/behivetech/bht-agent-team/blob/main/([\w./-]+)/\$\{failure\.guide\}", preflight).group(1)
        self.assertTrue((ROOT / link).is_dir(), link)


class TheCopyHasBothPlugins(unittest.TestCase):
    """`init`, end to end: the extras plugin's skill and server are in the repo's copy under names of their own."""

    @unittest.skipUnless((EXTRAS / "mcp" / "dist" / "index.js").is_file() and shutil.which("node"), "mcp/dist/index.js not built, or no node")
    def test_a_copy_carries_the_extras_skill_the_server_and_leaves_the_repos_own_skill(self):
        import tempfile
        with tempfile.TemporaryDirectory() as repo:
            git = lambda *args: subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True)
            git("init", "-q", "-b", "main")
            git("config", "user.email", "noreply@example.test")
            git("config", "user.name", "T")
            own = pathlib.Path(repo, ".claude", "skills", "scripts", "SKILL.md")
            own.parent.mkdir(parents=True)
            own.write_text("---\nname: scripts\ndescription: the repo's own\n---\n")
            git("add", "-A")
            git("commit", "-q", "-m", "first")
            env = {**os.environ, "HOME": repo, "CLAUDE_CONFIG_DIR": os.path.join(repo, "config")}
            r = subprocess.run(["node", str(EXTRAS / "installer" / "bin" / "agent-team.mjs"), "init", "--yes"], cwd=repo, capture_output=True, text=True, timeout=120, env=env)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertIn("the repo's own", own.read_text())
            copied = pathlib.Path(repo, ".claude", "skills", "bht-extras-scripts", "SKILL.md").read_text()
            self.assertIn("name: bht-extras-scripts", copied)
            self.assertIn("${CLAUDE_PROJECT_DIR}/.claude/bht/scripts/codex-review.sh", copied)
            # The copy of the reviewer's second-opinion file, in the copy of its review-cases skill.
            reviewer = pathlib.Path(repo, ".claude", "skills", "bht-review-cases", "second-opinion.md").read_text()
            self.assertIn("`bht-extras-scripts` skill gives", reviewer)
            self.assertNotIn("bht-team-extras:", reviewer)
            self.assertTrue(pathlib.Path(repo, ".claude", "bht", "mcp", "bundle", "index.js").is_file())
            self.assertEqual(json.loads(pathlib.Path(repo, ".mcp.json").read_text())["mcpServers"]["bht-cli"]["args"], ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"])


class TheExtrasScriptsHandover(unittest.TestCase):
    """What the handovers from #16 and #17 left for the move."""

    def test_the_cloud_setup_runs_no_package_runner_and_knows_four_managers(self):
        setup = (EXTRAS / "cloud" / "setup.sh").read_text()
        code = "\n".join(line for line in setup.splitlines() if not line.lstrip().startswith("#"))
        self.assertIsNone(RUNNERS.search(code))
        for manager, lockfile in [("pnpm", "pnpm-lock.yaml"), ("npm", "package-lock.json"), ("yarn", "yarn.lock"), ("bun", "bun.lock")]:
            self.assertIn(lockfile, code)
            self.assertRegex(code, rf"(?m)^\s+{manager}\)")
        self.assertIn('"packageManager"', code)

    def test_the_cloud_setup_picks_the_profile_s_manager_first(self):
        import tempfile
        with tempfile.TemporaryDirectory() as repo, tempfile.TemporaryDirectory() as bindir:
            for tool in ("pnpm", "npm", "yarn", "bun", "corepack"):
                with open(os.path.join(bindir, tool), "w") as f:
                    f.write(f"#!/bin/sh\necho {tool} \"$@\" >> '{repo}/calls'\n")
                os.chmod(os.path.join(bindir, tool), 0o755)
            os.makedirs(os.path.join(repo, ".claude"))
            open(os.path.join(repo, "pnpm-lock.yaml"), "w").close()
            with open(os.path.join(repo, ".claude", "bht-profile.json"), "w") as f:
                json.dump({"version": 2, "packageManager": "yarn"}, f)
            env = {"PATH": bindir + os.pathsep + "/usr/bin:/bin", "HOME": repo}
            r = subprocess.run(["bash", str(EXTRAS / "cloud" / "setup.sh")], cwd=repo, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            calls = pathlib.Path(repo, "calls").read_text()
            self.assertIn("yarn install", calls)
            self.assertNotIn("pnpm install", calls)
            os.remove(os.path.join(repo, ".claude", "bht-profile.json"))
            os.remove(os.path.join(repo, "calls"))
            subprocess.run(["bash", str(EXTRAS / "cloud" / "setup.sh")], cwd=repo, env=env, capture_output=True, text=True, timeout=60, check=True)
            self.assertIn("pnpm install --frozen-lockfile", pathlib.Path(repo, "calls").read_text())


class TheInstallerPackage(unittest.TestCase):
    """The npm package ships both plugins' folders, from the repo's root, and nothing else."""

    @unittest.skipUnless(shutil.which("npm"), "npm is not installed")
    def test_the_pack_holds_both_plugins_and_no_source_tests_or_lockfiles(self):
        r = subprocess.run(["npm", "pack", "--dry-run", "--json", "--ignore-scripts"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        report = json.loads(r.stdout)
        # npm 11 and older print a list of packages; npm 12 prints an object keyed by package name.
        package = report[0] if isinstance(report, list) else next(iter(report.values()))
        packed = {entry["path"] for entry in package["files"]}
        want = {"package.json", "README.md", "LICENSE", "CHANGELOG.md", ".claude-plugin/marketplace.json"}
        for folder, parts in [(CORE, ["agents", "skills", "hooks", "templates", ".claude-plugin"]), (EXTRAS, ["skills", "installer/lib", "installer/bin", "mcp/bin", "mcp/dist", ".claude-plugin"])]:
            for part in parts:
                want |= {path.relative_to(ROOT).as_posix() for path in files(folder / part)}
        for folder, kinds in [(CORE, ("*.sh",)), (EXTRAS, ("*.sh", "*.py"))]:
            want |= {path.relative_to(ROOT).as_posix() for kind in kinds for path in (folder / "scripts").glob(kind)}
        want.add("plugins/bht-team-extras/.mcp.json")
        want.add("plugins/bht-team-extras/scripts/codex-seccomp.json")  # the container's syscall filter, read by codex-review.py
        self.assertEqual(packed, want)
        for path in packed:
            self.assertNotIn("/test/", path)
            self.assertNotIn("/src/", path)
            self.assertNotIn(path.rsplit("/", 1)[-1], LOCKFILES)


if __name__ == "__main__":
    unittest.main()
