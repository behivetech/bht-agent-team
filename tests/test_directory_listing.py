"""Holds issue #31: what the directory's listing reads, and what a stranger and the owner need at submission.
Run: python3 -I -m unittest discover -s tests

One class per acceptance criterion a text check can hold. The directory builds the listing from the core plugin's
`plugin.json` and the README in the plugin's folder, so the checks on the README hold for the repository's README
(what someone landing on the repo reads) and for the core plugin's README (what the listing shows)."""
import importlib.util, json, re, subprocess, unittest

from layout import CORE, EXTRAS, ROOT, script as find_script

MANIFEST = CORE / ".claude-plugin" / "plugin.json"
REPO_URL = "https://github.com/behivetech/bht-agent-team"
CONTACT = "https://www.behivetech.com/contact"


def manifest():
    return json.loads(MANIFEST.read_text())


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), find_script(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TheManifestHasEveryListingField(unittest.TestCase):
    """Criterion 5: plugin.json passes, has every listing field the issue names, and its version is the new major."""

    def test_every_listing_field_is_set(self):
        plugin = manifest()
        for field in ["name", "displayName", "description", "icon", "documentationUrl", "supportUrl", "privacyPolicyUrl",
                      "homepage", "repository", "license", "keywords", "version", "author"]:
            self.assertTrue(plugin.get(field), field)
        self.assertEqual(plugin["name"], "bht-team")  # a published plugin is never renamed
        self.assertEqual(plugin["license"], "MIT")
        self.assertGreaterEqual(len(plugin["keywords"]), 3)

    def test_the_version_is_the_new_major_everywhere(self):
        self.assertEqual(manifest()["version"], "3.0.0")
        self.assertEqual(json.loads((EXTRAS / ".claude-plugin" / "plugin.json").read_text())["version"], "3.0.0")
        self.assertEqual(json.loads((ROOT / "package.json").read_text())["version"], "3.0.0")

    def test_the_links_are_https_and_point_where_they_should(self):
        plugin = manifest()
        for field in ["documentationUrl", "supportUrl", "privacyPolicyUrl", "homepage", "repository"]:
            self.assertTrue(plugin[field].startswith("https://"), field)
        self.assertEqual(plugin["privacyPolicyUrl"], f"{REPO_URL}/blob/main/PRIVACY.md")
        self.assertEqual(plugin["documentationUrl"], f"{REPO_URL}#readme")
        self.assertEqual(plugin["supportUrl"], CONTACT)

    def test_the_icon_is_the_square_png_in_the_plugin(self):
        icon = manifest()["icon"]
        self.assertTrue(icon.startswith("./"), icon)
        data = (CORE / icon).read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        self.assertEqual(width, height)
        self.assertTrue(512 <= width <= 2048, width)
        self.assertLess(len(data), 2 * 1024 * 1024)

    def test_the_description_is_for_a_stranger_and_claims_github_only(self):
        description = manifest()["description"]
        for phrase in ["GitHub", "React", "pull request", "approves"]:
            self.assertIn(phrase, description, phrase)
        # The listing claims GitHub only until another tracker or host has been run for real.
        for other in ["GitLab", "Bitbucket", "Jira", "Linear", "Azure"]:
            self.assertNotIn(other, description, other)
        self.assertNotIn("BEhive Tech's", description)

    def test_the_marketplace_entries_carry_no_listing_field(self):
        # The directory reads the listing fields from plugin.json only; in a marketplace entry the validator flags them.
        for entry in json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())["plugins"]:
            for field in ["icon", "documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl"]:
                self.assertNotIn(field, entry, (entry["name"], field))


class TheUpdateNoticeNamesAMajor(unittest.TestCase):
    """The unhooked notice of the extras plugin says a new major is one and points at the changelog."""

    def setUp(self):
        self.un = load("update-notice")

    def test_a_new_major_says_so_and_points_at_the_changelog(self):
        line = self.un.notice((2, 1, 0), (3, 0, 0), "npx @behivetech/agent-team@latest update")
        self.assertIn("3.0.0 is available (you have 2.1.0)", line)
        self.assertIn("new major version", line)
        self.assertIn(f"{REPO_URL}/blob/main/CHANGELOG.md", line)
        self.assertNotIn("\n", line)

    def test_a_minor_or_a_patch_does_not(self):
        for newest in [(2, 2, 0), (2, 1, 1)]:
            line = self.un.notice((2, 1, 0), newest, "x")
            self.assertNotIn("major", line)
            self.assertNotIn("CHANGELOG", line)


if __name__ == "__main__":
    unittest.main()
