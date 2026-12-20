"""Holds issue #56: each agent's model and effort are stated once in the team guide with a reason, and the
agent's own file matches.
Run: python3 -I -m unittest discover -s tests"""
import re, unittest

from layout import CORE, ROOT

GUIDE = ROOT / "docs" / "the-team.md"


def stated():
    """The rows of the guide's "Model and effort" table: agent -> (model, effort, why)."""
    section = GUIDE.read_text().split("### Model and effort", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| `([a-z0-9-]+)` \| (\w+) \| (\w+) \| (.+) \|$", section, re.M)
    return {name: (model.lower(), effort, why) for name, model, effort, why in rows}


def front_matter(path):
    head = path.read_text().split("---", 2)[1]
    return {key: re.search(rf"^{key}: (\S+)$", head, re.M).group(1) for key in ("model", "effort")}


class TheGuideMatchesTheAgents(unittest.TestCase):
    def test_every_agent_has_a_row_and_no_row_names_an_agent_that_is_gone(self):
        agents = {path.stem for path in (CORE / "agents").glob("*.md")}
        self.assertEqual(set(stated()), agents)

    def test_each_row_states_the_model_and_effort_the_agent_file_has(self):
        for name, (model, effort, _) in stated().items():
            with self.subTest(agent=name):
                self.assertEqual({"model": model, "effort": effort}, front_matter(CORE / "agents" / f"{name}.md"))

    def test_each_row_gives_a_reason_and_says_whether_it_was_measured(self):
        for name, (_, _, why) in stated().items():
            with self.subTest(agent=name):
                self.assertRegex(why, r"^(Measured: |Not measured\. )\S")

    def test_the_first_table_names_the_same_model(self):
        first = dict(re.findall(r"^\| `bht-team:([a-z0-9-]+)` \| (\w+) \|", GUIDE.read_text(), re.M))
        self.assertEqual(first, {name: model.capitalize() for name, (model, _, _) in stated().items()})


if __name__ == "__main__":
    unittest.main()
