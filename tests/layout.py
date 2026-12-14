"""Where each file of the repo lives: the marketplace root, the core plugin and the extras plugin.

The tests were written when the repo root was the one plugin, and name files by their path in it
(`skills/seams/SKILL.md`, `scripts/codex-review.py`). `locate` maps such a path to the file's folder now.
"""
import pathlib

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
