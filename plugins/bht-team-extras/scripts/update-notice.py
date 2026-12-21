"""SessionStart hook: at most once a day, say in one line when a newer release of the agent team exists.

It never updates anything. It prints nothing when the installed version is current or unknown, when the
check already ran today, when GitHub can't be reached (offline, a proxy, a rate limit), when
BHT_TEAM_NO_UPDATE_NOTICE is set, in cloud sessions and CI runs, whose home folder is fresh each time, and
in a copy installed from another marketplace (a plugin directory), which that marketplace keeps up to date:
the update command would add a second copy beside it, and every hook would then run twice.
The one line goes to the person as `systemMessage`; nothing is added to Claude's context.
"""
import json, os, pathlib, re, sys, time, urllib.request

TAGS_URL = "https://api.github.com/repos/behivetech/bht-agent-team/tags?per_page=100"
# {version} is the newest release the notice found: the command names that exact version, never @latest.
UPDATE_COMMAND = "npx @behivetech/agent-team@{version} update"
# A repo that carries its own copy (`agent-team init`) updates it with init --update, through a pull request.
REPO_COPY_COMMAND = "npx @behivetech/agent-team@{version} init --update"
# A new major release changes how a repo is set up, so its notice says so and points at what to do afterwards.
CHANGELOG_URL = "https://github.com/behivetech/bht-agent-team/blob/main/CHANGELOG.md"
VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
OFF = ("", "0", "false", "no")
OWN_MARKETPLACE = "bht-agent-team"


def parse(text):
    """(major, minor, patch) from "1.2.3" or "v1.2.3"; None for anything else, pre-releases included."""
    m = VERSION.fullmatch(str(text).strip())
    return tuple(int(part) for part in m.groups()) if m else None


def installed(root):
    """The version of this copy of the team: the plugin manifest's, the one `agent-team init` records in
    .claude/bht/manifest.json, or the one a vendored copy records."""
    found = None
    manifest = root / ".claude-plugin" / "plugin.json"
    repo_copy = root / "manifest.json"
    marker = root / "VENDORED"
    try:
        if manifest.is_file():
            found = parse(json.loads(manifest.read_text()).get("version", ""))
        elif repo_copy.is_file():
            found = parse(json.loads(repo_copy.read_text()).get("version", ""))
        elif marker.is_file():
            m = re.search(r"from version (\S+) on ", marker.read_text())
            found = parse(m.group(1)) if m else None
    except (OSError, ValueError):
        found = None
    return found


def from_another_marketplace(root):
    """True when this copy sits in Claude Code's plugin cache (plugins/cache/<marketplace>/...) under a
    marketplace other than the team's own. A vendored copy and a checkout are in no cache: False."""
    parts = root.parts
    spots = [i for i in range(len(parts) - 2) if parts[i:i + 2] == ("plugins", "cache")]
    return bool(spots) and parts[spots[-1] + 2] != OWN_MARKETPLACE


def latest(url, timeout=3):
    """The highest release tag on the plugin's repository, or None when it can't be read."""
    newest = None
    try:
        request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "bht-team-update-notice"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            tags = json.loads(response.read().decode("utf-8", "replace"))
        versions = [parse(tag.get("name", "")) for tag in tags if isinstance(tag, dict)]
        newest = max((v for v in versions if v), default=None)
    except Exception:  # offline, a proxy, a rate limit, a body that isn't JSON: all mean "say nothing"
        newest = None
    return newest


def checked_today(stamp, today):
    """True when the check already ran today. Otherwise records today and returns False; if the stamp
    can't be written, True, because a check on every session would be worse than none."""
    done = True
    try:
        if not (stamp.is_file() and stamp.read_text().strip() == today):
            stamp.parent.mkdir(parents=True, exist_ok=True)
            stamp.write_text(today + "\n")
            done = False
    except OSError:
        done = True
    return done


def notice(current, newest, command):
    """The one line for a newer release. A new major says it is one and sends the person to the changelog first,
    because a major release changes how the team is set up and its entry says what to do after updating."""
    have, new = (".".join(str(part) for part in v) for v in (current, newest))
    line = f"BEhive Tech agent team {new} is available (you have {have}). "
    if newest[0] > current[0]:
        line += (f"It is a new major version, which changes how the team works and is set up: read its changelog entry "
                 f"before you update ({CHANGELOG_URL}), and after updating run the team's setup once in every repo that uses it. ")
    return line + f"To see what's new and update (after the provenance check in docs/updating.md): {command.format(version=new)}"


def main(env=os.environ):
    quiet = (env.get("BHT_TEAM_NO_UPDATE_NOTICE", "").strip().lower() not in OFF
             or env.get("CLAUDE_CODE_REMOTE") == "true"
             or env.get("CI", "").strip().lower() not in OFF)
    root = pathlib.Path(__file__).resolve().parent.parent
    current = None if quiet or from_another_marketplace(root) else installed(root)
    command = REPO_COPY_COMMAND if (root / "manifest.json").is_file() else UPDATE_COMMAND
    config = pathlib.Path(env.get("CLAUDE_CONFIG_DIR") or pathlib.Path(env.get("HOME", "~")).expanduser() / ".claude")
    if current and not checked_today(config / "bht-team" / "update-checked", time.strftime("%Y-%m-%d")):
        newest = latest(env.get("BHT_TEAM_TAGS_URL") or TAGS_URL)
        if newest and newest > current:
            print(json.dumps({"systemMessage": notice(current, newest, command)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
