"""Where each file of the repo lives: the marketplace root, the core plugin and the extras plugin.

The tests were written when the repo root was the one plugin, and name files by their path in it
(`skills/seams/SKILL.md`, `scripts/codex-review.py`). `locate` maps such a path to the file's folder now.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
CORE = ROOT / "plugins" / "bht-team"
EXTRAS = ROOT / "plugins" / "bht-team-extras"

CORE_FOLDERS = ("agents", "skills", "hooks", "templates")
EXTRAS_FOLDERS = ("mcp", "installer", "cloud")


def script(name):
    """A script by its file name: a hook script of the core plugin, else one of the extras plugin."""
    core = CORE / "scripts" / name
    return core if core.exists() else EXTRAS / "scripts" / name


def locate(rel):
    """The file a path written against the old one-plugin layout names now."""
    rel = str(rel)
    first = rel.split("/", 1)[0]
    if first in CORE_FOLDERS or rel.startswith(".claude-plugin/plugin.json") or rel == ".claude-plugin/icon.png":
        return CORE / rel
    if first in EXTRAS_FOLDERS or rel == ".mcp.json":
        return EXTRAS / rel
    if rel.startswith("scripts/tests/"):
        return ROOT / "tests" / rel[len("scripts/tests/"):]
    if first == "scripts" and rel.count("/") == 1:
        return script(rel.split("/", 1)[1])
    return ROOT / rel


def skill_files(rel):
    """The files of a skill, from its `skills/<name>/SKILL.md` path: the main file, then each subject file it lists
    (a `name.md` in backticks that sits beside it), in the order the main file lists them."""
    main = locate(rel)
    named = []
    for each in re.findall(r"`([a-z0-9-]+\.md)`", main.read_text()):
        if each != "SKILL.md" and each not in named and (main.parent / each).is_file():
            named.append(each)
    return [main] + [main.parent / each for each in named]


def skill_text(rel):
    """A skill's whole text: the main file, then its subject files in the order the main file lists them."""
    return "\n\n".join(each.read_text() for each in skill_files(rel))


BUILDER_AGENTS = ("agents/frontend.md", "agents/backend.md")
BUILDER_RULES = "skills/builder-rules/SKILL.md"


def builder_text(rel):
    """What a builder reads: its agent file, then the builder-rules skill it preloads, where the rules both builders share are written once.
    A test that slices the agent file by its headings or items reads the agent file alone."""
    return locate(rel).read_text() + "\n\n" + locate(BUILDER_RULES).read_text()


def reviewer_text():
    """The reviewer's whole text: the agent file, then the review-cases skill it reads (its main file and the case files it lists).
    A test that slices the agent file by its headings or items reads `agents/reviewer.md` alone, or the one case file that holds the part."""
    return locate("agents/reviewer.md").read_text() + "\n\n" + skill_text("skills/review-cases/SKILL.md")
