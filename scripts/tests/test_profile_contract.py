"""Holds the toolset profile contract: templates/bht-profile.schema.json and its guide,
templates/bht-profile.md.template. Run: python3 -I -m unittest discover -s scripts/tests

The repo carries no JSON Schema library, so `problems` below checks a profile against the schema
itself, for the keywords in ASSERTIONS. `Schema.test_it_uses_only_keywords_these_tests_check` fails
when the schema starts using a keyword this file does not check, so a rule cannot go unheld."""
import copy, json, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCHEMA = json.loads((ROOT / "templates" / "bht-profile.schema.json").read_text())
GUIDE = (ROOT / "templates" / "bht-profile.md.template").read_text()

ANNOTATIONS = {"$schema", "$id", "title", "description", "$defs"}
ASSERTIONS = {"$ref", "type", "const", "enum", "pattern", "minLength", "properties", "required", "additionalProperties",
              "propertyNames", "items", "minItems", "maxItems", "uniqueItems", "oneOf", "anyOf", "not"}
TYPES = {"object": dict, "array": list, "string": str}


def resolve(schema):
    """The schema a `$ref` points at (`#/$defs/<name>` only), or the schema itself."""
    ref = schema.get("$ref")
    return SCHEMA["$defs"][ref.rsplit("/", 1)[-1]] if ref else schema


def same(a, b):
    """JSON equality: `true` is not `1`."""
    return a is b if isinstance(a, bool) or isinstance(b, bool) else a == b


def problems(schema, value, at="profile"):
    """Why `value` does not match `schema`: one message per breach, none when it matches."""
    found = []
    if "$ref" in schema:
        found += problems(resolve(schema), value, at)
    if "type" in schema and not isinstance(value, TYPES[schema["type"]]):
        found.append(f"{at}: not a {schema['type']}")
    if "const" in schema and not same(value, schema["const"]):
        found.append(f"{at}: not {schema['const']!r}")
    if "enum" in schema and not any(same(value, option) for option in schema["enum"]):
        found.append(f"{at}: not one of {schema['enum']}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            found.append(f"{at}: does not match {schema['pattern']}")
        if len(value) < schema.get("minLength", 0):
            found.append(f"{at}: too short")
    if isinstance(value, dict):
        found += [f"{at}: {key} is missing" for key in schema.get("required", []) if key not in value]
        for key, item in value.items():
            if "propertyNames" in schema:
                found += problems(schema["propertyNames"], key, f"{at}.{key} (its name)")
            extra = schema.get("additionalProperties", True)
            if key in schema.get("properties", {}):
                found += problems(schema["properties"][key], item, f"{at}.{key}")
            elif extra is False:
                found.append(f"{at}.{key}: unknown key")
            elif isinstance(extra, dict):
                found += problems(extra, item, f"{at}.{key}")
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", len(value)):
            found.append(f"{at}: wrong number of items")
        if schema.get("uniqueItems") and any(same(a, b) for i, a in enumerate(value) for b in value[:i]):
            found.append(f"{at}: an item is listed twice")
        for i, item in enumerate(value):
            found += problems(schema.get("items", {}), item, f"{at}[{i}]")
    for word in ("oneOf", "anyOf"):
        if word in schema:
            matching = sum(not problems(option, value, at) for option in schema[word])
            if matching == 0 or (word == "oneOf" and matching > 1):
                found.append(f"{at}: matches {matching} of its {word} choices")
    if "not" in schema and not problems(schema["not"], value, at):
        found.append(f"{at}: a value this key refuses")
    return found


def subschemas(schema, pointer="#"):
    """Every schema inside `schema`, itself included, with its JSON pointer."""
    yield pointer, schema
    for word in ("properties", "$defs"):
        for name, child in schema.get(word, {}).items():
            yield from subschemas(child, f"{pointer}/{word}/{name}")
    for word in ("items", "not", "propertyNames", "additionalProperties"):
        if isinstance(schema.get(word), dict):
            yield from subschemas(schema[word], f"{pointer}/{word}")
    for word in ("oneOf", "anyOf"):
        for i, child in enumerate(schema.get(word, [])):
            yield from subschemas(child, f"{pointer}/{word}/{i}")


def keys(schema=SCHEMA, prefix=""):
    """Every key a profile can hold, as the guide writes it, with its schema: `a.b`, and `a[].b` inside a list.
    A step key that is `none` or an object counts itself and the object's keys; a plain container counts only
    what it holds."""
    found = {}
    for option in [schema] + [resolve(o) for o in schema.get("oneOf", [])]:
        for name, child in option.get("properties", {}).items():
            target, path = resolve(child), prefix + name
            inner = keys(target, path + ".")
            listed = resolve(target.get("items", {}))
            if listed.get("properties"):
                found.update(keys(listed, path + "[]."))
            elif inner and "oneOf" not in target:
                found.update(inner)
            else:
                found[path] = target
                found.update(inner)
    return found


def names_none(schema):
    """Whether a key's schema names `none` as a value of its own. `not: none` and an object's keys do not count."""
    schema = resolve(schema)
    inner = schema.get("oneOf", []) + schema.get("anyOf", []) + [schema.get("items", {})]
    return schema.get("const") == "none" or "none" in schema.get("enum", []) or any(names_none(s) for s in inner if s)


def choices(name):
    """The values `$defs.<name>` lists, each with its description."""
    return {option["const"]: option["description"] for option in SCHEMA["$defs"][name]["oneOf"]}


def section(heading):
    """The guide's text under one `## ` heading."""
    start = GUIDE.index(f"\n## {heading}\n")
    end = GUIDE.find("\n## ", start + 1)
    return GUIDE[start:end if end != -1 else len(GUIDE)]


def rows(text):
    """The rows of the tables in `text` whose first cell names a key: a list of cell lists."""
    return [[cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in text.splitlines() if line.startswith("| `")]


def named(cell):
    """The names a table cell writes in backticks."""
    return re.findall(r"`([^`]+)`", cell)


def examples():
    """Every JSON example in the guide, in order. Each is a whole profile."""
    return [json.loads(block) for block in re.findall(r"```json\n(.*?)```", GUIDE, re.S)]


def leaves(value, prefix=""):
    """A profile as {path: value}. A list is one value, so `generators` and `compliance.data` stay whole."""
    found = {}
    for key, item in value.items():
        if isinstance(item, dict) and item:
            found.update(leaves(item, f"{prefix}{key}."))
        else:
            found[prefix + key] = item
    return found


def put(profile, path, value):
    *parents, last = path.split(".")
    for parent in parents:
        profile = profile.setdefault(parent, {})
    profile[last] = value


def valid_profile():
    """The guide's example that uses every step: the one to change a single thing in."""
    return copy.deepcopy(next(e for e in examples() if e.get("version") == 2 and isinstance(e.get("qa"), dict)))


def changed(path, value):
    profile = valid_profile()
    put(profile, path, value)
    return profile


class Schema(unittest.TestCase):
    def test_it_uses_only_keywords_these_tests_check(self):
        for pointer, schema in subschemas(SCHEMA):
            self.assertFalse(set(schema) - ANNOTATIONS - ASSERTIONS, pointer)
            self.assertIn(schema.get("type", "object"), TYPES, pointer)
            self.assertTrue(schema.get("$ref", "#/$defs/command").startswith("#/$defs/"), pointer)

    def test_every_object_rejects_an_unknown_key_except_extras(self):
        loose = [pointer for pointer, schema in subschemas(SCHEMA)
                 if (schema.get("type") == "object" or "properties" in schema) and schema.get("additionalProperties") is not False]
        self.assertEqual(loose, ["#/properties/extras", "#/properties/extras/additionalProperties"])

    def test_every_key_and_every_choice_is_described(self):
        for pointer, schema in subschemas(SCHEMA):
            parent = pointer.rsplit("/", 2)[-2] if pointer.count("/") > 1 else ""
            if parent in ("properties", "$defs") or (parent in ("oneOf", "anyOf") and "$ref" not in schema):
                self.assertTrue(schema.get("description", "").strip().endswith("."), pointer)

    def test_the_version_is_required_and_is_2(self):
        self.assertEqual(problems(SCHEMA, {"version": 2}), [])
        for profile in [{}, {"version": 1}, {"version": "2"}, {"version": True}]:
            self.assertTrue(problems(SCHEMA, profile), profile)

    def test_the_examples_in_the_guide_validate(self):
        found = examples()
        self.assertEqual([e.get("version") for e in found].count(1), 1)
        current = [e for e in found if e.get("version") == 2]
        self.assertGreaterEqual(len(current), 4)
        for profile in current:
            self.assertEqual(problems(SCHEMA, profile), [])

    def test_an_unknown_key_is_rejected_wherever_it_is_put(self):
        self.assertTrue(problems(SCHEMA, {"version": 2, "comands": {"test": "npm test"}}))

        def objects(value, path=()):
            yield path
            for key, item in value.items():
                if isinstance(item, dict) and path + (key,) != ("extras",):
                    yield from objects(item, path + (key,))

        for profile in [e for e in examples() if e.get("version") == 2]:
            for path in objects(profile):
                broken = copy.deepcopy(profile)
                target = broken
                for key in path:
                    target = target[key]
                target["notAKey"] = True
                self.assertTrue(problems(SCHEMA, broken), ".".join(path) or "the top level")
        generator = changed("generators", [{"creates": "component", "command": "pnpm gen", "notAKey": True}])
        self.assertTrue(problems(SCHEMA, generator))

    def test_text_meant_for_the_public_keeps_the_rules(self):
        for text in [json.dumps(SCHEMA, ensure_ascii=False), GUIDE]:
            self.assertIsNone(re.search(r"#\d", text), "an issue named by its number")
            self.assertIsNone(re.search(r"[$€£]\s?\d", text), "a price")
            self.assertNotIn("Internet Explorer", text)
            for brand in re.findall(r"(?i)behive\w*", text):
                self.assertTrue(brand == "behivetech" or brand.startswith("BEhive"), brand)


class Values(unittest.TestCase):
    def accepts(self, path, *values):
        for value in values:
            self.assertEqual(problems(SCHEMA, changed(path, value)), [], (path, value))

    def refuses(self, path, *values):
        for value in values:
            self.assertTrue(problems(SCHEMA, changed(path, value)), (path, value))

    def test_none_for_every_optional_step_validates(self):
        profile = {"version": 2, "design": "none", "secondOpinion": "none", "e2e": "none", "qa": "none", "hosting": "none"}
        self.assertEqual(problems(SCHEMA, profile), [])
        whole = next(e for e in examples() if e.get("version") == 2 and e.get("design") == "none")
        self.assertEqual([whole[step] for step in ("secondOpinion", "e2e", "qa", "hosting", "components")], ["none"] * 5)

    def test_a_step_is_none_or_one_object_and_nothing_else(self):
        for step in ("design", "secondOpinion", "e2e", "qa", "hosting"):
            self.refuses(step, "off", "", False, None, [], "agent", "codex")
        self.accepts("design", {"by": "agent"}, {"by": "supplied"}, {"by": "agent", "file": "https://www.figma.com/design/abc123/app"})
        self.refuses("design", {}, {"by": "team"}, {"by": "supplied", "file": "https://www.figma.com/design/abc123/app"})
        self.refuses("secondOpinion", {}, {"tool": "none"}, {"tool": "another"})
        self.accepts("e2e", {}, {"tool": "cypress"})
        self.refuses("e2e", {"tool": "none"}, {"tool": "Play Wright"})
        self.refuses("hosting", {}, {"provider": "none"})

    def test_qa_needs_every_setting_and_holds_names_not_values(self):
        whole = valid_profile()["qa"]
        for missing in whole:
            self.refuses("qa", {key: value for key, value in whole.items() if key != missing})
        for value in ["hunter2", "p@ss word", "https://staging.example.com", ""]:
            self.refuses("qa.passwordEnv", value)
            self.refuses("e2e.baseUrlEnv", value)

    def test_a_tracker_or_code_host_is_github_or_any_adapter_name(self):
        for seam in ("tracker", "codeHost"):
            self.accepts(seam, "github", "jira", "linear", "gitlab", "azure-devops")
            self.refuses(seam, "none", "", "Jira Cloud", {"adapter": "jira"})
        self.accepts("github", "gh", "connector", "server")
        self.refuses("github", "none", "cli", "api")
        self.refuses("host", "github")  # the code host's key is `codeHost`, so that it is not read as `hosting`

    def test_the_package_manager_and_the_commands(self):
        self.accepts("packageManager", "npm", "pnpm", "yarn", "bun", "none")
        self.refuses("packageManager", "pnmp", "", "pnpm@10")
        self.accepts("commands.typecheck", "none", "npm run check-types")
        self.refuses("commands.typecheck", "", "   ", False)
        self.accepts("commands.testOne", "none", "npm test -w {pkg}")
        self.refuses("commands.testOne", "npm test")

    def test_the_lint_hook_can_read_its_command_without_a_json_tool(self):
        self.accepts("commands.lintFile", "none", "node_modules/.bin/eslint --max-warnings 0 {file}")
        self.refuses("commands.lintFile", "npm run lint", 'eslint "{file}"', "eslint {file} \\")
        holders = [pointer for pointer, schema in subschemas(SCHEMA) if "lintFile" in schema.get("properties", {})]
        self.assertEqual(holders, ["#/properties/commands"])
        self.assertEqual(json.dumps(SCHEMA).count('"lintFile"'), 1)

    def test_the_i18n_library_is_lingui_another_by_name_or_none(self):
        self.accepts("standards.i18n", "lingui", "none", "react-intl", "i18next", "next-intl", "@formatjs/intl")
        self.refuses("standards.i18n", "", "React Intl", True, ["lingui"])

    def test_where_components_come_from(self):
        self.accepts("components", "behivetech", "none", "@acme", "@acme/ui", "antd", "packages/ui", "./components")
        self.refuses("components", "", "my components", ["@acme"], "/abs/path/")

    def test_data_classes_and_regimes(self):
        self.accepts("compliance.data", ["none"], ["personal"], ["personal", "health", "payment", "children"])
        self.refuses("compliance.data", [], ["none", "personal"], ["personal", "personal"], ["secret"], "personal")
        self.accepts("compliance.regimes", ["none"], ["GDPR", "HIPAA"])
        self.refuses("compliance.regimes", [], ["none", "GDPR"], ["SOC2"])

    def test_extras_holds_one_object_per_plugin_and_the_core_checks_no_further(self):
        self.accepts("extras", {}, {"codex": {"appWeekly": 5, "anything": {"it": "likes"}}})
        self.refuses("extras", {"codex": 5}, {"Codex Budget": {}}, [])


class FirmRules(unittest.TestCase):
    FIRM = ["humanGates", "rulesFromBase", "contentAsData", "secretsByName", "personalDataFloor", "hipaa",
            "securityChecks", "accessibilityTarget", "leftovers"]

    def test_the_schema_lists_the_firm_rules_and_no_key_refers_to_them(self):
        self.assertEqual(list(choices("firmRule")), self.FIRM)
        text = json.dumps({key: value for key, value in SCHEMA.items() if key != "$defs"})
        self.assertNotIn("$defs/firmRule\"", text)
        self.assertFalse(set(self.FIRM) & set(keys()))

    def test_no_rule_group_is_a_firm_rule(self):
        groups = set(choices("styleGroup")) | set(choices("defaultGroup"))
        self.assertFalse(groups & set(self.FIRM))
        for group in groups:
            self.assertEqual(problems(SCHEMA, changed("standards.off", [group])), [], group)

    def test_a_firm_rule_cannot_be_switched_off(self):
        for rule in self.FIRM:
            self.assertTrue(problems(SCHEMA, changed("standards.off", [rule])), rule)
            for holder in ("", "standards.", "compliance.", "extras."):
                for switch in (False, "off", "none", {"enabled": False}):
                    if holder == "extras." and isinstance(switch, dict):
                        continue  # an object under extras belongs to an optional plugin; the core never reads it
                    self.assertTrue(problems(SCHEMA, changed(holder + rule, switch)), (holder + rule, switch))

    def test_the_switches_someone_might_try_are_all_rejected(self):
        attempts = {
            "standards.a11y": ["none", "off", "", False, "WCAG 2.2", "AA"],
            "standards.security": [False],
            "standards.off": [["security"], ["a11y"], ["pii"], ["i18n"], "all"],
            "compliance.data": [[], ["none", "health"], False],
            "compliance.pii": [False],
            "compliance.hipaa": [False],
            "gates": [{"designApproved": "agent"}],
            "autoMerge": [True],
            "reviewer": [{"rulesFrom": "head"}],
            "secrets": [{"QA_USER_PASSWORD": "hunter2"}],
            "qa.password": ["hunter2"],
            "hosting.deploy": ["agent"],
        }
        for path, values in attempts.items():
            for value in values:
                self.assertTrue(problems(SCHEMA, changed(path, value)), (path, value))

    def test_no_setting_lets_an_agent_deploy(self):
        permission = "an agent deploys only when a person gives it permission for that one deploy"
        gates = choices("firmRule")["humanGates"]
        self.assertIn(permission, gates)
        self.assertIn("No setting grants any of these.", gates)
        off = choices("defaultGroup")["manualDeploys"]
        self.assertIn("Off: the reviewer stops flagging the host's own automatic deploys, and that is all it does.", off)
        self.assertIn(permission, off)
        self.assertIn(permission, SCHEMA["properties"]["hosting"]["description"])
        self.assertIn(permission, section("The house style"))
        for path, value in [("hosting.agentDeploys", True), ("standards.agentsDeploy", True), ("deploy", "agent")]:
            self.assertTrue(problems(SCHEMA, changed(path, value)), path)

    def test_the_accessibility_level_is_a_setting(self):
        for level in ["WCAG 2.0 A", "WCAG 2.1 AA", "WCAG 2.2 AA", "WCAG 2.2 AAA"]:
            self.assertEqual(problems(SCHEMA, changed("standards.a11y", level)), [], level)

    def test_the_guide_says_what_setup_refuses_and_why(self):
        refused = rows(section("Setup: what it refuses to turn off"))
        self.assertEqual([named(row[0])[0] for row in refused], self.FIRM)
        for rule, what, why in refused:
            self.assertTrue(what and why, rule)


class Guide(unittest.TestCase):
    def test_every_key_has_its_values_its_readers_and_its_default(self):
        table = rows(section("Keys"))
        documented = [key for row in table for key in named(row[0])]
        self.assertEqual(sorted(documented), sorted(keys()))
        for row in table:
            self.assertEqual(len(row), 4, row[0])
            self.assertTrue(all(row), row[0])

    def test_every_key_that_takes_none_says_what_none_does(self):
        table = rows(section("What `none` does"))
        documented = [key for row in table for key in named(row[0])]
        self.assertEqual(sorted(documented), sorted(key for key, schema in keys().items() if names_none(schema)))
        for row in table:
            self.assertTrue(len(row) == 2 and row[1], row[0])

    def test_the_rule_groups_match_the_schema_with_their_reasons(self):
        table = rows(section("The house style"))
        kinds = {"style": choices("styleGroup"), "default": choices("defaultGroup")}
        self.assertEqual({named(row[0])[0]: row[1] for row in table},
                         {group: kind for kind, groups in kinds.items() for group in groups})
        for group, kind, rule, why in table:
            self.assertTrue(rule and why, group)

    def test_keeping_the_repo_s_own_conventions_turns_the_style_groups_off(self):
        style = list(choices("styleGroup"))
        self.assertTrue(any(e.get("standards", {}).get("off") == style for e in examples()))
        question = section("Setup: the house style question")
        for group in style:
            self.assertIn(f"(`{group}`)", question)
        for phrase in ["**Adopt:**", "**Keep:**", "adopt the house style, or keep the repo's own conventions?"]:
            self.assertIn(phrase, question)

    def test_each_setup_question_has_its_key_its_options_and_its_default(self):
        asked = re.findall(r"^\d+\. \*\*(.+?)\*\* \((.+?)\)\. (.+)$", section("Setup: what it asks, in order"), re.M)
        self.assertEqual([name for name, _, _ in asked],
                         ["Branch flow", "Data", "Design", "Second opinion", "QA", "Hosting", "House style", "Components"])
        for name, filled, rest in asked:
            self.assertTrue(set(named(filled)) <= set(keys()), name)
            self.assertLess(rest.index("Options:"), rest.index("Default:"), name)
            self.assertIn("because", rest[rest.index("Default:"):], name)

    def test_setup_reads_before_it_asks_and_writes_only_on_a_yes(self):
        read = section("Setup: what it reads before it asks")
        for phrase in ["`package-lock.json` is npm", "The `scripts` of the root `package.json`", "The git remote",
                       "no script, no Python and no Node", "It installs nothing"]:
            self.assertIn(phrase, read)
        order = [GUIDE.index(f"\n## Setup: {part}\n") for part in
                 ["what it reads before it asks", "what it asks, in order", "the house style question",
                  "what it refuses to turn off", "the proposal and the yes"]]
        self.assertEqual(order, sorted(order))
        self.assertIn("On a no, or on an answer that is not a yes, nothing is written", section("Setup: the proposal and the yes"))

    def test_a_hook_knows_a_set_up_repo_by_the_profile_file(self):
        hooks = section("Hooks")
        for phrase in ["`.claude/bht-profile.json` exists", "a profile of either version counts", "`commands.lintFile`",
                       "does nothing and prints nothing"]:
            self.assertIn(phrase, hooks)


class Upgrade(unittest.TestCase):
    """A profile written by plugin 2.x (version 1) becomes a valid version 2 profile by the guide's own table."""
    V1_KEYS = ["$schema", "version",
               "branches.base", "branches.production", "branches.flow", "branches.staging", "branches.releasePrefix",
               "commands.install", "commands.dev", "commands.build", "commands.test", "commands.testOne", "commands.lint",
               "commands.format", "commands.typecheck", "commands.e2e", "commands.verify",
               "e2e.baseUrlEnv", "e2e.previewUrl", "e2e.label", "generators[].creates", "generators[].command",
               "prRules.changeset.paths", "prRules.changeset.skipLabel", "prRules.qaNotes", "prRules.requiredLabels",
               "compliance.data", "compliance.regimes", "compliance.vendors", "compliance.codexAllowed", "compliance.codexApp",
               "compliance.codexAccounts", "compliance.codexAppWeekly", "compliance.codexPausedUntil",
               "compliance.copilotFallback", "compliance.a11y", "compliance.doc"]
    V1_FULL = {
        "$schema": "./bht-team/templates/bht-profile.schema.json",
        "version": 1,
        "branches": {"base": "dev", "production": "main", "flow": "release-train", "staging": "staging", "releasePrefix": "release/"},
        "commands": {"install": "pnpm install", "dev": "pnpm dev", "build": "pnpm build", "test": "pnpm test",
                     "testOne": "pnpm --filter {pkg} test", "lint": "pnpm lint", "format": "pnpm format:check",
                     "typecheck": "pnpm check-types", "e2e": "pnpm test:e2e", "verify": "pnpm verify"},
        "e2e": {"baseUrlEnv": "PLAYWRIGHT_BASE_URL", "previewUrl": "https://app-git-{branch}.example.com", "label": "run-e2e"},
        "generators": [{"creates": "component", "command": "pnpm gen component"}],
        "prRules": {"changeset": {"paths": ["packages/"], "skipLabel": "no-changeset"}, "qaNotes": ["docs/qa.md"],
                    "requiredLabels": ["reviewed"]},
        "compliance": {"data": ["personal", "health"], "regimes": ["GDPR", "HIPAA"], "vendors": ["Clerk"],
                       "codexAllowed": False, "codexApp": True, "codexAccounts": ["acme"], "codexAppWeekly": 5,
                       "codexPausedUntil": "2026-12-31", "copilotFallback": False, "a11y": "WCAG 2.2 AA",
                       "doc": ".claude/bht-compliance.md"},
    }

    def table(self):
        """The upgrade table: (version 1 key, outcome, version 2 key, note) per row."""
        return [row for row in rows(section("Upgrading a profile from version 1")) if len(row) == 4]

    def rule(self, path):
        """The table's row for one version 1 key. A row ending in `.*` covers every key under it, and a
        `generators[]` row covers the whole list."""
        matching = []
        for old, outcome, new, note in self.table():
            old, new = named(old)[0], (named(new) or ["-"])[0]
            if old.endswith(".*") and path.startswith(old.split("[]")[0].rstrip(".*") + "."):
                matching.append((outcome, path))
            elif old == path:
                matching.append((outcome, new))
        self.assertEqual(len(matching), 1, path)
        return matching[0]

    def upgrade(self, old):
        new = {}
        for path, value in leaves(old).items():
            outcome, target = self.rule(path if path != "generators" else "generators.creates")
            if outcome != "dropped":
                put(new, "generators" if path == "generators" else target, value)
        new["version"] = 2
        return new

    def test_the_fixture_holds_every_version_1_key(self):
        held = set(leaves(self.V1_FULL)) - {"generators"} | {"generators[].creates", "generators[].command"}
        self.assertEqual(held, set(self.V1_KEYS))

    def test_every_version_1_key_is_kept_renamed_or_dropped_exactly_once(self):
        outcomes = {key: self.rule(key.replace("[]", "")) for key in self.V1_KEYS}
        self.assertEqual({outcome for outcome, _ in outcomes.values()}, {"kept", "renamed", "dropped"})
        for old, outcome, new, note in self.table():
            old, new = named(old)[0], (named(new) or ["-"])[0]
            self.assertEqual({"kept": new == old, "renamed": new not in (old, "-"), "dropped": new == "-"}[outcome], True, old)
            self.assertTrue(note or outcome == "kept", old)
            covered = [key for key in self.V1_KEYS if key == old or (old.endswith(".*") and key.startswith(old[:-1]))]
            self.assertTrue(covered, f"{old} is not a version 1 key")
        renamed = {key: target for key, (outcome, target) in outcomes.items() if outcome == "renamed"}
        self.assertEqual(renamed["compliance.a11y"], "standards.a11y")
        self.assertEqual(outcomes["compliance.codexAllowed"][0], "dropped")
        for key, target in renamed.items():
            self.assertTrue(target in keys() or target.startswith("extras."), (key, target))

    def test_a_profile_from_the_current_major_upgrades_to_a_valid_one(self):
        new = self.upgrade(self.V1_FULL)
        self.assertEqual(problems(SCHEMA, new), [])
        self.assertEqual(new["branches"], self.V1_FULL["branches"])
        self.assertEqual(new["commands"], self.V1_FULL["commands"])
        self.assertEqual(new["standards"], {"a11y": "WCAG 2.2 AA"})
        self.assertEqual(new["extras"], {"codex": {"app": True, "accounts": ["acme"], "appWeekly": 5,
                                                   "pausedUntil": "2026-12-31", "copilotFallback": False}})
        self.assertEqual(set(new["compliance"]), {"data", "regimes", "vendors", "doc"})

    def test_what_detection_alone_wrote_and_an_empty_profile_upgrade_too(self):
        detected = {"version": 1, "branches": {"base": "main", "production": "main"},
                    "commands": {"install": "npm install", "test": "npm run test"}}
        for old in [detected, {}, {"compliance": {"codexAllowed": True}}]:
            self.assertEqual(problems(SCHEMA, self.upgrade(old)), [], old)

    def test_the_guide_s_own_before_and_after_agree_with_the_table(self):
        found = examples()
        before = next(i for i, e in enumerate(found) if e.get("version") == 1)
        after = found[before + 1]
        self.assertEqual(problems(SCHEMA, after), [])
        self.assertTrue(problems(SCHEMA, found[before]), "a version 1 profile is not a version 2 one")
        produced, written = leaves(self.upgrade(found[before])), leaves(after)
        self.assertEqual({key: written.get(key) for key in produced}, produced)

    def test_a_value_version_2_no_longer_accepts_is_asked_about_not_carried(self):
        upgrading = section("Upgrading a profile from version 1")
        self.assertIn("A kept value that version 2 no longer accepts is shown with the reason, and setup asks for a new one.", upgrading)
        notes = {named(key)[0]: note for key, _, _, note in self.table()}
        for path, value in [("compliance.a11y", "AA"), ("compliance.data", ["none", "personal"]),
                            ("compliance.regimes", ["none", "GDPR"]), ("e2e.baseUrlEnv", "baseUrl"),
                            ("commands.testOne", "pnpm test")]:
            old = copy.deepcopy(self.V1_FULL)
            put(old, path, value)
            self.assertTrue(problems(SCHEMA, self.upgrade(old)), path)
            # A key with a row of its own says so there; the others are covered by the sentence above.
            self.assertIn("asks", notes.get(path, "asks"), path)

    def test_every_new_key_says_where_its_value_comes_from(self):
        upgrading = section("Upgrading a profile from version 1")
        new_rows = [row for row in rows(upgrading) if len(row) == 2]
        listed = [key for row in new_rows for key in named(row[0])]
        carried = set(leaves(self.upgrade(self.V1_FULL))) - {"generators"} | {"generators[].creates", "generators[].command"}
        for key in listed:
            self.assertIn(key, keys())
            self.assertNotIn(key, carried)
        for key in set(keys()) - carried - {"extras"}:
            holds_a_carried_key = any(old.startswith(key + ".") for old in carried)
            self.assertTrue(key in listed or key.split(".")[0] in listed or holds_a_carried_key,
                            f"{key} is new and the guide does not say where its value comes from")
        for row in new_rows:
            self.assertTrue(row[1], row[0])

    def test_nothing_changes_before_the_yes_and_an_old_profile_is_read_meanwhile(self):
        upgrading = section("Upgrading a profile from version 1")
        for phrase in ["never rewritten without a yes", "Nothing has been changed yet.", "Renamed (", "Dropped (", "Added (",
                       "Write this?", "On a no, the version 1 profile stays as it is.", "**Until the upgrade.**"]:
            self.assertIn(phrase, upgrading)


if __name__ == "__main__":
    unittest.main()
