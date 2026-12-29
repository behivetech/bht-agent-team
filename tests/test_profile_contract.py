"""Holds the toolset profile contract and the setup conversation that fills it: the schema
(templates/bht-profile.schema.json), the guide to its keys (templates/bht-profile.md.template) and the
setup-project skill with the ten files beside it. Run: python3 -I -m unittest discover -s tests

The repo carries no JSON Schema library, so `problems` below checks a profile against the schema
itself, for the keywords in ASSERTIONS. `Schema.test_it_uses_only_keywords_these_tests_check` fails
when the schema starts using a keyword this file does not check, so a rule cannot go unheld."""
import copy, json, pathlib, re, unittest

from layout import CORE, EXTRAS, ROOT as REPO, locate, script as find_script  # noqa: E402

# Most of what these tests read is the core plugin's; `locate` finds the rest.
ROOT = CORE
SCHEMA = json.loads((ROOT / "templates" / "bht-profile.schema.json").read_text())
GUIDE = (ROOT / "templates" / "bht-profile.md.template").read_text()
SKILL = ROOT / "skills" / "setup-project"
SETUP, QUESTIONS, REPO_SETUP, UPGRADE = [(SKILL / name).read_text() for name in ("SKILL.md", "questions.md", "repo-setup.md", "upgrade.md")]
# The setup skill is a short main file and subject files. A section that stayed in SKILL.md with the rest of its text
# in a subject file (PART), and a section that moved whole (WHOLE), are read through `setup_section` below.
SUBJECTS = {name: (SKILL / name).read_text() for name in ("read-repo.md", "first-message.md", "ask-list.md", "house-style.md",
                                                           "write-profile.md", "branch-and-pr.md", "rerun.md")}
SETUP_ALL = SETUP + "\n".join(SUBJECTS.values())
PART = {"1. Read the repo": "read-repo.md", "2. Show what you read": "first-message.md", "3. Ask what you could not read": "ask-list.md",
        "4. The house style": "house-style.md", "6. Show the profile, and write on a yes": "write-profile.md",
        "8. Put the files on a branch, with a pull request": "branch-and-pr.md"}
WHOLE = {"Running it again": "rerun.md"}

ANNOTATIONS = {"$schema", "$id", "title", "description", "$defs"}
ASSERTIONS = {"$ref", "type", "const", "enum", "pattern", "minLength", "maxLength", "properties", "required", "additionalProperties",
              "propertyNames", "items", "minItems", "maxItems", "uniqueItems", "oneOf", "anyOf", "not"}
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool}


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
        if len(value) > schema.get("maxLength", len(value)):
            found.append(f"{at}: too long")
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


def section(heading, text=GUIDE):
    """The text under one `## ` heading, of the guide unless another file's text is given."""
    start = text.index(f"\n## {heading}\n")
    end = text.find("\n## ", start + 1)
    return text[start:end if end != -1 else len(text)]


def setup_section(heading):
    """A section of the setup skill with all its text: its part in SKILL.md and the part in the subject file that holds the rest."""
    if heading in WHOLE:
        return section(heading, SUBJECTS[WHOLE[heading]])
    return section(heading, SETUP) + "\n" + SUBJECTS[PART[heading]] if heading in PART else section(heading, SETUP)


def rows(text):
    """The rows of the tables in `text` whose first cell names a key: a list of cell lists."""
    return [[cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in text.splitlines() if line.startswith("| `")]


def named(cell):
    """The names a table cell writes in backticks."""
    return re.findall(r"`([^`]+)`", cell)


def examples(text=GUIDE):
    """Every JSON example in the guide, or in another file's text, in order. Each is a whole profile."""
    return [json.loads(block) for block in re.findall(r"```json\n(.*?)```", text, re.S)]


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

    def test_the_examples_in_the_guide_and_in_the_setup_skill_validate(self):
        self.assertEqual([e.get("version") for e in examples()], [2, 2, 2])
        self.assertEqual([e.get("version") for e in examples(UPGRADE)], [1, 2])
        for profile in examples() + examples(UPGRADE)[1:]:
            self.assertEqual(problems(SCHEMA, profile), [])
        for text in (SETUP_ALL, QUESTIONS, REPO_SETUP):
            self.assertEqual(examples(text), [])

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
        for text in [json.dumps(SCHEMA, ensure_ascii=False), GUIDE, SETUP_ALL, QUESTIONS, REPO_SETUP, UPGRADE]:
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
        quoted = "one quoted argument"
        self.assertIn("The path is passed as " + quoted + " and never spliced into the command unquoted",
                      SCHEMA["properties"]["commands"]["properties"]["lintFile"]["description"])
        self.assertIn("It passes the path as " + quoted + " in place of `{file}` and never splices it into the command unquoted", section("Hooks"))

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
        self.assertIn(permission, setup_section("4. The house style"))
        self.assertIn("`manualDeploys` off only stops the reviewer flagging the host's own automatic deploys", SUBJECTS["house-style.md"])
        self.assertIn(permission, section("Hosting", QUESTIONS))
        for path, value in [("hosting.agentDeploys", True), ("standards.agentsDeploy", True), ("deploy", "agent")]:
            self.assertTrue(problems(SCHEMA, changed(path, value)), path)

    def test_the_accessibility_level_is_a_setting(self):
        for level in ["WCAG 2.0 A", "WCAG 2.1 AA", "WCAG 2.2 AA", "WCAG 2.2 AAA"]:
            self.assertEqual(problems(SCHEMA, changed("standards.a11y", level)), [], level)

    def test_setup_refuses_each_firm_rule_and_says_why_in_the_schema_s_words(self):
        refusing = section("5. What you refuse to turn off", SETUP)
        refused = rows(refusing)
        self.assertEqual([named(row[0])[0] for row in refused], self.FIRM)
        for rule, what, why in refused:
            said = choices("firmRule")[named(rule)[0]]
            self.assertTrue(said.startswith(what.split(" `compliance.data: none`")[0]), rule)
            self.assertTrue(said.endswith("Reason: " + why[0].lower() + why[1:]), rule)
        for phrase in ["refuse, name the rule and give the reason", "what can be changed instead", "The schema has no key for any of them"]:
            self.assertIn(phrase, refusing)
        self.assertIn("Nine rules have no switch", section("The house style"))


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
        question = setup_section("4. The house style")
        for group in style:
            self.assertIn(f"(`{group}`)", question)
        for phrase in ["**Adopt:**", "**Keep:**", "adopt the house style, or keep the repo's own conventions?",
                       "A new repo gets the house style and is told so.", "Reason: nobody's first review should be a surprise.",
                       '"keep" does not turn them off']:
            self.assertIn(phrase, question)
        for default in choices("defaultGroup"):
            self.assertIn(f"`{default}`", question)
        # The registry is recommended to a repo that adopts the style: "keeps" is the other answer's word.
        self.assertIn("When the repo adopts the house style, or is new, recommend `behivetech`", SUBJECTS["ask-list.md"])
        self.assertIn("a repo that adopts the house style, or is new, and has no UI library", QUESTIONS)
        for text in (SETUP_ALL, QUESTIONS):
            self.assertNotIn("keeps the house style", text)

    def test_each_setup_question_has_its_key_its_options_and_its_default(self):
        # A question's sentences after its default may be sub-bullets under it: read the question as one line.
        asked = re.findall(r"^\d+\. \*\*(.+?)\*\* \((.+?)\)\. (.+)$", setup_section("3. Ask what you could not read").replace("\n   - ", " "), re.M)
        self.assertEqual([name for name, _, _ in asked],
                         ["Branch flow", "Data", "Design", "Second opinion", "QA", "Hosting", "House style", "Components", "Scanners"])
        for name, filled, rest in asked:
            self.assertTrue(set(named(filled)) <= set(keys()), name)
            self.assertLess(rest.index("Options:"), rest.index("Default:"), name)
            self.assertIn("because", rest[rest.index("Default:"):], name)
        # Each question that needs explaining has its text, under the same name, in the file beside the skill.
        explained = re.findall(r"^## (.+)$", QUESTIONS, re.M)
        self.assertEqual(explained, ["A new repo's stack", "Branch flow", "Data", "Design", "Second opinion", "QA", "Hosting", "Components", "Scanners"])

    def test_the_guide_keeps_the_keys_and_the_setup_skill_holds_the_conversation(self):
        headings = re.findall(r"^## (.+)$", GUIDE, re.M)
        self.assertEqual(headings, ["Four rules for every key", "Keys", "What `none` does", "The house style",
                                    "A profile in the old format", "Hooks", "Examples", "Keeping it true"])
        for moved in ["Renamed (", "Is this right?", "Write this?", "| Version 1 key |"]:
            self.assertNotIn(moved, GUIDE)
        # Each section has its heading in SKILL.md or in the subject file that holds it whole (the other `## ` headings of
        # the subject files are parts of a section and are not in this list).
        expected = ["1. Read the repo", "2. Show what you read", "3. Ask what you could not read", "4. The house style",
                    "5. What you refuse to turn off", "6. Show the profile, and write on a yes",
                    "7. Then the rest of the setup", "8. Put the files on a branch, with a pull request", "Running it again"]
        main = [heading for heading in re.findall(r"^## (.+)$", SETUP, re.M) if heading != "Subject files"]
        moved = [heading for heading in WHOLE if f"\n## {heading}\n" in SUBJECTS[WHOLE[heading]]]
        self.assertEqual(sorted(main + moved, key=expected.index), expected)
        self.assertEqual(main, [heading for heading in expected if heading not in WHOLE])

    def test_an_old_format_profile_is_read_at_safe_defaults_with_one_line(self):
        old = section("A profile in the old format")
        for phrase in ["It never blocks work.", "takes every other key at its default", "design, QA and hosting are skipped",
                       "no diff leaves for a second opinion", "the house style is on", "says once, in one line",
                       # The one optional step an old profile can name, so "kept" and "skipped" cannot disagree.
                       "with an `e2e` object they stay on, with Playwright; without one they are skipped like the others",
                       "reads `compliance.a11y` as the accessibility level, which is `standards.a11y` now"]:
            self.assertIn(phrase, old)
        # The two agents that read the accessibility level read the new key, and the old one in an old profile.
        for agent in ("reviewer", "frontend"):
            line = next(l for l in (ROOT / "agents" / f"{agent}.md").read_text().splitlines() if "`standards.a11y`" in l)
            self.assertIn("`compliance.a11y` in a profile in the old format", line, agent)
        kept = [named(key)[0] for key, outcome, _, _ in Upgrade().table() if outcome == "kept"]
        self.assertEqual(sorted(named(old.split("\n- reads")[1].split(";")[0])), sorted(set(kept) - {"$schema", "version"}))
        for text in (SUBJECTS["rerun.md"], UPGRADE):
            self.assertIn('("A profile in the old format")', text)
        # Every key new in version 2 has a default that skips or keeps the stricter side, so reading it absent is safe.
        for step in ("design", "secondOpinion", "e2e", "qa", "hosting"):
            self.assertIn("Default: `none`", SCHEMA["properties"][step]["description"], step)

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
        return [row for row in rows(section("Every version 1 key", UPGRADE)) if len(row) == 4]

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

    def test_the_old_permission_is_carried_only_from_an_explicit_yes_in_a_repo_with_no_health_data(self):
        note = next(note for key, _, _, note in self.table() if named(key)[0] == "compliance.codexAllowed")
        for phrase in ["Without the extras plugin, and with `false`, it is `none`.",
                       "`true` gives `codex` only when `compliance.data` does not list `health`.",
                       "In every other case nothing is carried and setup asks the second-opinion question",
                       "when the key is absent, because a permission nobody gave is not a permission",
                       "when the repo declares health data, whatever the key says, with the question's health warning"]:
            self.assertIn(phrase, note, phrase)
        health = ("When `compliance.data` lists `health`, naming the tool is not enough: the HIPAA rules still require an agreement "
                  "that covers the tool, recorded in its row of the compliance doc, before any diff leaves.")
        self.assertIn(health, SCHEMA["properties"]["secondOpinion"]["description"])
        self.assertIn(health, section("Keys"))
        asked = section("Second opinion", QUESTIONS)
        for phrase in ["naming the tool is then not enough", "an agreement covering the tool, recorded in its row of the compliance doc",
                       "before any diff leaves", "Propose `none`."]:
            self.assertIn(phrase, asked, phrase)
        # The example carries `true` in a repo that declares no health data, which is the one case that may be carried.
        before, after = examples(UPGRADE)
        self.assertEqual((before["compliance"]["codexAllowed"], "health" in before["compliance"]["data"]), (True, False))
        self.assertEqual(after["secondOpinion"], {"tool": "codex"})

    def test_a_profile_from_the_current_major_upgrades_to_a_valid_one(self):
        new = self.upgrade(self.V1_FULL)
        self.assertEqual(problems(SCHEMA, new), [])
        self.assertEqual(new["branches"], self.V1_FULL["branches"])
        self.assertEqual(new["commands"], self.V1_FULL["commands"])
        self.assertEqual(new["standards"], {"a11y": "WCAG 2.2 AA"})
        self.assertEqual(new["extras"], {"codex": {"app": True, "accounts": ["acme"], "appWeekly": 5,
                                                   "pausedUntil": "2026-12-31", "copilotFallback": False}})
        self.assertEqual(set(new["compliance"]), {"data", "regimes", "vendors", "doc"})

    def test_the_old_e2e_label_is_dropped_and_no_longer_accepted(self):
        self.assertEqual(self.rule("e2e.label"), ("dropped", "-"))
        self.assertNotIn("label", SCHEMA["properties"]["e2e"]["oneOf"][1]["properties"])
        self.assertNotIn("e2e.label", keys())
        new = self.upgrade(self.V1_FULL)
        self.assertNotIn("label", new["e2e"])
        self.assertEqual(problems(SCHEMA, new), [])
        old = copy.deepcopy(new)
        old["e2e"]["label"] = "run-e2e"
        self.assertTrue(problems(SCHEMA, old), "a profile that still names the label is refused")
        self.assertIn("e2e.label", UPGRADE)
        # A version 2 profile never reaches upgrade.md: "Running it again" drops the key itself.
        again = setup_section("Running it again")
        self.assertIn("A key the schema no longer accepts:** `e2e.label`", again)
        self.assertIn("say so in one line", again)

    def test_what_detection_alone_wrote_and_an_empty_profile_upgrade_too(self):
        detected = {"version": 1, "branches": {"base": "main", "production": "main"},
                    "commands": {"install": "npm install", "test": "npm run test"}}
        for old in [detected, {}, {"compliance": {"codexAllowed": True}}]:
            self.assertEqual(problems(SCHEMA, self.upgrade(old)), [], old)

    def test_the_example_s_own_before_and_after_agree_with_the_table(self):
        before, after = examples(UPGRADE)
        self.assertEqual(problems(SCHEMA, after), [])
        self.assertTrue(problems(SCHEMA, before), "a version 1 profile is not a version 2 one")
        produced, written = leaves(self.upgrade(before)), leaves(after)
        self.assertEqual({key: written.get(key) for key in produced}, produced)

    def test_a_value_version_2_no_longer_accepts_is_asked_about_not_carried(self):
        self.assertIn("A kept value that version 2 no longer accepts is shown with the reason, and setup asks for a new one.", UPGRADE)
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
        new_rows = rows(section("Every new key, and where its value comes from", UPGRADE))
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

    def test_nothing_changes_before_the_yes(self):
        for phrase in ["never rewritten without a yes", "Nothing has been changed yet.", "Renamed (", "Dropped (", "Added (",
                       "Write this?", "**No, or anything that is not a yes:** write nothing.",
                       "The version 1 profile and `CLAUDE.md` stay as they are."]:
            self.assertIn(phrase, UPGRADE)

    def test_the_claude_md_lines_the_profile_supersedes_are_shown_and_removed_on_the_same_yes(self):
        superseded = section("The lines in `CLAUDE.md` that the profile supersedes", UPGRADE)
        template = (ROOT / "templates" / "CLAUDE.md.template").read_text()
        settings = template[:template.index("## Agent team")]  # the sections setup fills in; the rules for the session follow
        gone = ["Figma:", "Design file:", "Host:", "Deploy:", "Flow:", "Release branches:", "Release head branch:",
                "Release target branch:", "QA agent:", "App under test:", "QA notes:"]
        for line in gone:
            self.assertIn(f"`{line}`", superseded, line)
            self.assertNotIn(f"\n- {line}", settings, f"the starter CLAUDE.md still holds {line}")
        self.assertNotIn("## Design", template)
        for kept in ["`## Projects`", "`## Component registry`", "`Publishes to npm:`"]:
            self.assertIn(kept, superseded)
        for key in ["`design`", "`hosting.provider`", "`branches.flow`", "`qa`"]:
            self.assertIn(key, superseded)
        self.assertIn("removed from `CLAUDE.md` on the same yes that writes the profile", superseded)
        self.assertIn("Show the exact lines before removing them, and remove only those.", superseded)
        showing = section("Show it, then ask for one yes", UPGRADE)
        self.assertIn("Removed from CLAUDE.md, because the profile now holds them:", showing)
        self.assertIn("remove the listed lines from `CLAUDE.md`", showing)


class ExtrasReadOnlyOnTheExtrasPath(unittest.TestCase):
    """Closing review of #13: the schema and the guide used to say no core agent reads inside `extras`, while the
    reviewer's section 6 reads `extras.codex.app` and `extras.codex.copilotFallback`. The claim now says where the
    core reads it, and this holds the code to the claim: no other core agent or skill reads an `extras.` key."""
    KEY = re.compile(r"extras\.[a-z][A-Za-z0-9-]*")
    # setup's upgrade moves old keys into `extras` and its questions say where the budget lives; neither decides by it.
    MOVES_ONLY = {"skills/setup-project/upgrade.md", "skills/setup-project/questions.md"}
    # Section 6's Codex App steps live in a side file the reviewer opens on that path (#89): still the reviewer's section 6.
    # The tool steps themselves moved to a file of the reviewer's review-cases skill, which section 6 names and the reviewer opens when a tool is named.
    SECTION_6_FILES = {"skills/seams/codex-app.md", "skills/review-cases/second-opinion.md"}

    def test_the_claim_names_the_extras_path_and_its_conditions(self):
        schema = SCHEMA["properties"]["extras"]["description"]
        extras = GUIDE[GUIDE.index("### Extras"):GUIDE.index("## What `none` does")]
        for text in [schema, extras]:
            for phrase in ["section 6", "`secondOpinion.tool` is `codex`", "the extras plugin is installed", "`extras.codex`"]:
                self.assertIn(phrase, text, phrase)
            self.assertRegex(text, r"nothing (here|there) changes a core rule")
        for text in [schema, GUIDE]:
            self.assertNotIn("No agent, skill or hook of the core plugin reads inside it", text)
            self.assertNotIn("The core never reads inside it", text)
            self.assertNotIn("that plugin only; nothing in the core plugin", text)

    def test_only_the_reviewers_section_6_reads_extras(self):
        reviewer = (ROOT / "agents" / "reviewer.md").read_text()
        second = (ROOT / "skills" / "review-cases" / "second-opinion.md").read_text()
        start, end = reviewer.index("## 6. Second opinion"), reviewer.index("## 7. Output")
        found = [m.start() for m in self.KEY.finditer(second)]
        self.assertTrue(found, "the reviewer's Codex path reads extras.codex")
        self.assertTrue(all(start < at < end for at in [m.start() for m in self.KEY.finditer(reviewer)]), "an extras key is read outside the reviewer's section 6")
        self.assertIn("`extras.codex.app: true`", second)
        self.assertIn("`extras.codex.copilotFallback`", second)
        for rel in sorted(self.SECTION_6_FILES):
            self.assertIn(f"`{rel.rsplit('/', 1)[1]}`", reviewer[start:end] + second, f"section 6 must open {rel}")
        readers = []
        for path in sorted(list((ROOT / "agents").glob("*.md")) + list((ROOT / "skills").rglob("*.md")) + list((ROOT / "hooks").rglob("*"))):
            rel = str(path.relative_to(ROOT))
            if path.is_file() and rel != "agents/reviewer.md" and rel not in self.MOVES_ONLY | self.SECTION_6_FILES and self.KEY.search(path.read_text()):
                readers.append(rel)
        self.assertEqual(readers, [])


class Setup(unittest.TestCase):
    """The setup-project skill is the conversation the contract describes. One test per acceptance criterion
    of the Story, then what the skill creates once the profile is written."""
    FILES = {"SKILL.md": SETUP, "questions.md": QUESTIONS, "repo-setup.md": REPO_SETUP, "upgrade.md": UPGRADE, **SUBJECTS}

    def test_a_repo_with_a_lockfile_and_no_profile_is_read_before_anything_is_asked(self):
        reading = setup_section("1. Read the repo")
        self.assertIn("- **No file:** a first run.", reading)
        self.assertIn("- **A file that cannot be read:** it is not valid JSON, or its `version` is neither 1 nor 2. "
                      "Show the error and where it is, change nothing, and stop. Never treat it as a first run", reading)
        self.assertIn("When none of the three answers, leave `github` out of the list and ask in section 2", reading)
        self.assertIn("do not assume a connector that is not there", reading)
        self.assertIn("I found no access to GitHub in this session", setup_section("2. Show what you read"))
        for phrase in ["`package-lock.json` is npm", "The `scripts` of the root `package.json`", "the repo's own script names",
                       "(`npm run lint`, `npm test`)", "The `origin` remote", "`codeHost`, and `tracker` with it",
                       "Do not guess a command"]:
            self.assertIn(phrase, reading, phrase)
        self.assertEqual(set(key for row in rows(reading) for key in named(row[1]) if key in keys()) - set(keys()), set())
        self.assertIn("Is this right?", setup_section("2. Show what you read"))
        self.assertIn("only the questions whose answer was not read", setup_section("3. Ask what you could not read"))
        self.assertIn("**Read before you ask.**", SETUP)

    def test_none_for_every_optional_step_is_an_answer_the_schema_accepts(self):
        self.assertIn("**`none` is an answer.**", SETUP)
        asked = setup_section("3. Ask what you could not read")
        for step in ("design", "secondOpinion", "qa", "hosting"):
            self.assertRegex(asked, rf"\(`{step}`\)\.[^\n]*Options:[^\n]*`none`", step)
        self.assertIn("`e2e` is what the repo shows, or `none`", asked)
        answers = {"version": 2, "design": "none", "secondOpinion": "none", "e2e": "none", "qa": "none", "hosting": "none"}
        self.assertEqual(problems(SCHEMA, answers), [])

    def test_an_existing_repo_is_told_the_style_and_asked_to_adopt_it_or_keep_its_own(self):
        style = setup_section("4. The house style")
        self.assertLess(style.index("State the style in these lines, each with its reason"), style.index("Then ask: **adopt the house style"))
        self.assertIn('say so first ("this repo styles with Tailwind and has no i18n library")', style)
        self.assertIn("**Keep:** `standards.off` lists the five style groups.", style)
        self.assertEqual(len(choices("styleGroup")), 5)

    def test_a_profile_from_the_current_major_is_shown_key_by_key_and_changed_only_on_a_yes(self):
        self.assertIn("- **`version` 1, or no `version`:** written by plugin 2.x. Read the repo as below, then follow `upgrade.md`.", SETUP)
        self.assertIn("Before anything is written, list what would change, then show the whole new profile, then ask once", UPGRADE)
        self.assertIn("This message stands in for sections 2 and 6 of `SKILL.md`.", UPGRADE)

    def test_a_request_to_turn_off_a_firm_rule_is_refused_with_the_reason(self):
        self.assertIn("Asked to turn one off, refuse, name the rule and give the reason below.", section("5. What you refuse to turn off", SETUP))

    def test_setup_needs_no_script_no_python_and_no_node(self):
        self.assertIn("**No script, no Python, no Node.** Read and write with the session's own file tools", SETUP)
        self.assertIn("**Install no tool.** Setup needs nothing beyond Claude Code. Where a tool would help, say so with the reason, "
                      "and let the person add it themselves.", SETUP)
        self.assertNotIn("puts nothing on the computer", SETUP)
        vercel = REPO_SETUP[REPO_SETUP.index("**Hosting on Vercel**"):REPO_SETUP.index("**Components from the BEhive registry**")]
        self.assertIn("Step 3, the Vercel command line tool, is a suggestion: say what it is for and let them add it themselves", vercel)
        self.assertNotIn("dev dependency", vercel)
        self.assertIn("the reviewer flags an automatic deploy unless `manualDeploys` is off", vercel)
        for name, text in self.FILES.items():
            for tool in ["setup-project.sh", "setup-status", "repo-profile", "python3", "node -e"]:
                self.assertNotIn(tool, text, (name, tool))
        self.assertFalse((ROOT / "scripts" / "setup-status.sh").exists())
        front = SETUP.split("---")[1]
        self.assertIn("disable-model-invocation: true", front)
        self.assertIn('argument-hint: "[<owner/repo>] [--refresh]"', front)

    def test_setup_checks_the_tools_the_work_needs_and_offers_the_walkthrough(self):
        read = setup_section("1. Read the repo")
        for check in ["`git --version`", "`git config user.email`", "`node --version`", "`pnpm --version`"]:
            self.assertIn(check, read, check)
        shown = setup_section("2. Show what you read")
        self.assertIn("When git, Node or the package manager did not answer", shown)
        self.assertIn("`guides/dev-tools.md`", shown)
        self.assertIn("Setup itself never waits on them.", shown)
        self.assertIn("**A missing tool:**", setup_section("Running it again"))
        self.assertIn("Either starter needs Node", QUESTIONS)
        self.assertIn("walk them through `guides/dev-tools.md`", QUESTIONS)
        guide = (ROOT / "skills" / "setup-guides" / "guides" / "dev-tools.md").read_text()
        for step in ["git --version", "node --version", "npm install -g pnpm", "https://nodejs.org/en/download"]:
            self.assertIn(step, guide, step)

    def test_setup_ends_by_opening_a_branch_and_a_pull_request_for_every_file_it_wrote(self):
        ending = setup_section("8. Put the files on a branch, with a pull request")
        for phrase in ["Every file setup wrote or changed", "this step asks nothing more", "no branch, no pull request", "`open-pull-request`", "`list-pull-requests`",
                       "`read-default-branch`", "Never merge it", "never `git add -A`", "Switch back to the branch the person started on",
                       "merging it is their step", "how to push the branch and open the pull request"]:
            self.assertIn(phrase, ending)
        self.assertNotIn("that is the person's step", SETUP_ALL)

    def test_setup_sets_repos_up_for_node_26(self):
        read = setup_section("1. Read the repo")
        for pin in ["`devEngines.runtime`", "`engines.node`", "`.nvmrc`", "`.node-version`"]:
            self.assertIn(pin, read, pin)
        # Detection order, and the rule for comparing a range or an alias with the team's Node.
        self.assertIn("then `engines.node` of the root `package.json`, then `.nvmrc`, then `.node-version`", read)
        for phrase in ["`>=26`, `^26`, `26.x` and `27` pass", "`lts/*` and `node` count as current", "a `bun` or `deno` entry is not a Node pin",
                       "A published package's `engines.node` minimum (such as `>=18`)", "leave it alone"]:
            self.assertIn(phrase, read, phrase)
        self.assertIn("only when the repo has a `package.json`", read)
        shown = setup_section("2. Show what you read")
        self.assertIn("the Node named in `ci-cd-standards`", shown)
        proposal = setup_section("6. Show the profile, and write on a yes")
        self.assertIn("Never show it for a repo without a `package.json`", proposal)
        for phrase in ['"devEngines": { "runtime": { "name": "node", "version": "26" } }', "updated in place", "`26.x`", "remove `.nvmrc`",
                       "run the repo's own install", "setup runs no install itself", "never when the person declines it"]:
            self.assertIn(phrase, proposal, phrase)
        self.assertIn("`package.json` (and remove `.nvmrc` or `.node-version`)", proposal)
        # Repos that are already set up see the pin too.
        self.assertIn("**The Node pin:**", setup_section("Running it again"))
        self.assertIn("only when the Node pin is also in order", setup_section("Running it again"))
        self.assertIn("Node pin line", (ROOT / "skills" / "setup-project" / "upgrade.md").read_text())
        # The version is named once, in ci-cd-standards.
        ci = (ROOT / "skills" / "ci-cd-standards" / "toolchain-pins.md").read_text()  # the pin section sits in its subject file
        self.assertIn("**The team's Node is 26, the current LTS**", ci)
        guide = (ROOT / "skills" / "setup-guides" / "guides" / "dev-tools.md").read_text()
        for phrase in ["**Node 26**", "nvm install 26", "older than what the team sets repos up for"]:
            self.assertIn(phrase, guide, phrase)
        self.assertNotIn("nvm install --lts", guide)
        turbo = (ROOT / "skills" / "turborepo" / "SKILL.md").read_text()
        self.assertIn("so the example is `pnpm runtime set node 26`", turbo)
        preflight = (ROOT.parent / "bht-team-extras" / "installer" / "lib" / "preflight.mjs").read_text()
        self.assertIn("Install Node 26 (the current LTS)", preflight)
        self.assertIn("const MIN_NODE = [18, 0];", preflight)

    def test_a_no_to_the_proposed_profile_writes_nothing(self):
        proposal = setup_section("6. Show the profile, and write on a yes")
        self.assertIn("Show the whole profile you would write", proposal)
        self.assertIn("one line for each step that is `none`", proposal)
        self.assertIn("**No, or anything that is not a yes:** write nothing. Nothing in the repo or on the code host has changed", proposal)
        self.assertIn("two-space indent and one key per line", proposal)
        self.assertIn("do not commit yet", proposal)
        # A free-text value that looks like it holds a secret is not written: setup asks for a variable's name.
        for phrase in ["Look at every free-text value too", "`hosting.previewCommand`", "`e2e.previewUrl`",
                       "do not write it", "without repeating the value", "ask for the name of an environment variable"]:
            self.assertIn(phrase, proposal, phrase)
        # The examples are written the way setup writes a profile, so the rule and the examples cannot disagree.
        for text in (GUIDE, UPGRADE):
            for block in re.findall(r"```json\n(.*?)```", text, re.S):
                keys_per_line = [len(re.findall(r'"[A-Za-z$][A-Za-z0-9]*":', line)) for line in block.splitlines()]
                self.assertLessEqual(max(keys_per_line), 1)
        self.assertIn("**Write only on a yes.**", SETUP)
        # The labels and the files come after the profile, so a no leaves the code host untouched too.
        self.assertLess(SETUP.index("## 6. Show the profile"), SETUP.index("follow `repo-setup.md`"))

    def test_the_labels_the_issue_template_the_compliance_doc_and_claude_md_are_each_shown_first(self):
        self.assertIn("**Show it before you write it.**", REPO_SETUP)
        self.assertIn("write only what the person says yes to", REPO_SETUP)
        for created in ["**The workflow labels.**", "**The feature issue template.**", "**The profile's guide.**",
                        "**The compliance doc.**", "**A starter `CLAUDE.md`.**"]:
            self.assertIn(created, REPO_SETUP, created)
        for path in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^`\s]+)", "".join(self.FILES.values())):
            self.assertTrue((ROOT / path.rstrip(".")).exists(), path)
        self.assertIn("Any other file: it is the person's own. Leave it as it is", REPO_SETUP)
        self.assertIn("Do not write the design choice, the QA settings, the host or the branch flow into `CLAUDE.md`", REPO_SETUP)

    def test_github_is_reached_in_one_marked_place(self):
        direct = section("GitHub, directly", REPO_SETUP)
        self.assertIn("This section is the only place where setup talks to GitHub itself", direct)
        # The seams skill (issue #18) leaves the labels and the board to setup, on purpose, and says so; setup says it back.
        self.assertIn("the tracker seam leaves them out on purpose (the seams skill, What is outside the seams)", direct)
        outside_the_seams = (ROOT / "skills" / "seams" / "outside.md").read_text()  # the section moved to its subject file
        self.assertIn("- **Setup.** Creating the labels and listing or creating a board happen once, in the setup conversation, and its commands stay there.", outside_the_seams)
        self.assertIn("with an adapter, skip it with one line", direct)
        for command in ["gh label list", "gh label create", "gh project list"]:
            self.assertIn(command, direct, command)
        self.assertIn("with `connector`, the connector's own tools", direct)
        self.assertIn("skip that step with one line", direct)
        outside = "".join(self.FILES.values()).replace(direct, "")
        self.assertEqual(re.findall(r"gh (?:label|project|api|issue|pr|repo) ", outside), [])
        # The one command outside it only asks which access the session has; it reads and changes nothing on GitHub.
        self.assertEqual(set(re.findall(r"`(gh [a-z]+ [a-z]+)`", outside)), {"gh auth status"})

    def test_running_it_again_fills_what_is_missing_and_never_overwrites_an_answer(self):
        again = setup_section("Running it again")
        for phrase in ["**Missing keys:**", "**Drift:**", "change only the ones the person confirms", "The person's answers win."]:
            self.assertIn(phrase, again)
        self.assertIn("`--refresh` means the same as running this again", SETUP)


if __name__ == "__main__":
    unittest.main()
