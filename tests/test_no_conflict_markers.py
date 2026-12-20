"""No tracked text file holds a merge conflict marker: a merge resolved by hand once left three in the changelog.
Run: python3 -I -m unittest discover -s tests"""
import re, subprocess, unittest

from layout import ROOT

MARKER = re.compile(rb"^(<{7} |={7}$|>{7} )", re.M)
# Bundled output is not ours to read line by line.
SKIPPED = ("plugins/bht-team-extras/mcp/dist/",)


class NoConflictMarkers(unittest.TestCase):
    def test_no_tracked_file_holds_a_conflict_marker(self):
        files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.split(b"\0")
        found = []
        for name in filter(None, files):
            path = ROOT / name.decode()
            if name.decode().startswith(SKIPPED) or not path.is_file() or path.is_symlink():
                continue
            if MARKER.search(path.read_bytes()):
                found.append(name.decode())
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
