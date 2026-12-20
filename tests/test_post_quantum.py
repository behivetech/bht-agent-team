"""Holds issue #41: the security standards carry a short post-quantum section written as checks against a diff,
review-lessons carries the hardening lesson, and a report-only script prints the negotiated TLS group of a host.
Run: python3 -I -m unittest discover -s tests"""
import os, pathlib, re, stat, subprocess, tempfile, unittest

from layout import CORE, EXTRAS, script as find_script

STANDARDS = (CORE / "skills" / "security-standards" / "SKILL.md").read_text()
LESSONS = (CORE / "skills" / "review-lessons" / "SKILL.md").read_text()
CI = (CORE / "skills" / "ci-cd-standards" / "SKILL.md").read_text()
SETUP = (CORE / "skills" / "setup-project" / "SKILL.md").read_text()
EXTRAS_SCRIPTS = (EXTRAS / "skills" / "extras-scripts" / "SKILL.md").read_text()
SECTION = STANDARDS[STANDARDS.index("## Post-quantum"):]
SCRIPT = find_script("pq-handshake.sh")


class TheStandardsSection(unittest.TestCase):
    def test_pins_that_drop_the_hybrid_group_are_flagged_with_the_reason(self):
        for word in ("cipher list", "groups list", "`minVersion`", "`maxVersion`", "X25519MLKEM768", "`ecdhCurve`", "replaces the library's default"):
            self.assertIn(word, SECTION)

    def test_runtime_pins_are_flagged(self):
        self.assertIn("Runtime pins", SECTION)
        self.assertIn("outbound TLS", SECTION)
        self.assertIn("OpenSSL 3.5", SECTION)

    def test_new_rsa_or_ec_keys_ask_for_agility_and_symmetric_crypto_is_left_alone(self):
        self.assertIn("crypto", SECTION.lower())
        self.assertIn("is replaced", SECTION)
        self.assertRegex(SECTION, r"AES-256, SHA-384 and SHA-512, HMAC and shared-key tokens")
        self.assertIn("is wrong", SECTION)

    def test_third_party_endpoints_come_with_a_handshake_test(self):
        self.assertIn("openssl s_client -connect HOST:443 -servername HOST -tls1_3 -brief", SECTION)
        self.assertIn("Negotiated TLS1.3 group: X25519MLKEM768", SECTION)

    def test_harvest_now_decrypt_later_is_named(self):
        self.assertIn("harvest now, decrypt later", SECTION)
        self.assertIn("classical only", SECTION)

    def test_the_inventory_has_both_columns(self):
        table = [line for line in SECTION.splitlines() if line.startswith("|")]
        self.assertIn("Ours to fix", table[0])
        self.assertIn("Waits on the vendor", table[0])
        areas = " ".join(line.split("|")[1] for line in table[2:])
        for area in ("Transport in", "Transport out", "Tokens and signatures", "Data at rest", "Vendors"):
            self.assertIn(area, areas)

    def test_it_cites_primary_sources_and_the_nist_dates(self):
        self.assertIn("NIST IR 8547 (final, October 2026)", SECTION)
        self.assertIn("deprecates RSA", SECTION)
        self.assertIn("after 2030", SECTION)
        self.assertIn("after 2035", SECTION)

    def test_the_section_stays_short(self):
        self.assertLess(len(SECTION.splitlines()), 30)


class TheOtherFiles(unittest.TestCase):
    def test_review_lessons_carries_the_hardening_lesson(self):
        self.assertIn("must not remove a protection the default gave", LESSONS)
        self.assertIn("negotiates", LESSONS)

    def test_ci_standards_names_the_runtime_pin_effect(self):
        self.assertIn("post-quantum key exchange", CI)

    def test_setup_reports_but_never_runs_the_script(self):
        self.assertIn("pq-handshake.sh", SETUP)
        self.assertIn("Setup never runs it", SETUP)
        self.assertIn("pq-handshake.sh", EXTRAS_SCRIPTS)


class TheHandshakeScript(unittest.TestCase):
    def run_script(self, *args, path=None):
        env = dict(os.environ)
        if path is not None:
            env["PATH"] = path
        return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env)

    def fake_openssl(self, folder, version, output):
        fake = pathlib.Path(folder) / "openssl"
        fake.write_text(f'#!/bin/sh\nif [ "$1" = version ]; then echo "OpenSSL {version} 1 Jan 2026"; exit 0; fi\ncat <<\'X\'\n{output}\nX\n')
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)

    def with_fake(self, version, output, *args):
        with tempfile.TemporaryDirectory() as folder:
            self.fake_openssl(folder, version, output)
            return self.run_script(*args, path=f"{folder}:/usr/bin:/bin")

    def test_it_is_executable_and_changes_nothing(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        text = SCRIPT.read_text()
        self.assertNotRegex(text, r"\brm\b|\bgit\b|>>|\bcurl\b|\bsed -i\b")

    def test_no_arguments_is_a_usage_error(self):
        self.assertEqual(self.run_script().returncode, 2)

    def test_an_old_openssl_is_refused_because_its_result_means_nothing(self):
        r = self.with_fake("3.4.1", "x", "example.com")
        self.assertEqual(r.returncode, 2)
        self.assertIn("3.5 or newer", r.stderr)

    def test_hybrid_is_reported(self):
        r = self.with_fake("3.5.0", "Protocol version: TLSv1.3\nNegotiated TLS1.3 group: X25519MLKEM768", "example.com")
        self.assertEqual(r.stdout.strip(), "example.com: hybrid (X25519MLKEM768)")

    def test_classical_is_reported(self):
        r = self.with_fake("4.1.0", "Protocol version: TLSv1.3\nNegotiated TLS1.3 group: X25519", "api.example.com:8443")
        self.assertEqual(r.stdout.strip(), "api.example.com:8443: classical only (X25519)")

    def test_no_tls13_is_reported(self):
        r = self.with_fake("3.5.0", "connect:errno=111", "example.com")
        self.assertIn("no TLS 1.3 handshake", r.stdout)

    def test_a_bad_endpoint_is_skipped_not_passed_to_openssl(self):
        r = self.with_fake("3.5.0", "Negotiated TLS1.3 group: X25519MLKEM768", "bad host;x", "-evil", "ok.example.com")
        lines = r.stdout.strip().splitlines()
        self.assertIn("skipped", lines[0])
        self.assertIn("skipped", lines[1])
        self.assertEqual(lines[2], "ok.example.com: hybrid (X25519MLKEM768)")


if __name__ == "__main__":
    unittest.main()
