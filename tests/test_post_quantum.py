"""Holds issue #41: the security standards carry a short post-quantum section written as checks against a diff,
review-lessons carries the hardening lesson, and a report-only script prints the key exchange a host negotiates.
The script's tests replay what `openssl s_client -brief` really printed (tests/fixtures/pq-handshake/*.txt, each
captured from a real run against a local `openssl s_server` limited to one group, or a TLS 1.2-only one, and one
public host), never output written to match the parser. Run: python3 -I -m unittest discover -s tests"""
import os, pathlib, re, stat, subprocess, tempfile, unittest

from layout import CORE, EXTRAS, ROOT, script as find_script

STANDARDS = (CORE / "skills" / "security-standards" / "SKILL.md").read_text()
LESSONS = (CORE / "skills" / "review-lessons" / "SKILL.md").read_text()
CI = (CORE / "skills" / "ci-cd-standards" / "toolchain-pins.md").read_text()  # the pin section sits in its subject file
SETUP = (CORE / "skills" / "setup-project" / "branch-and-pr.md").read_text()  # the post-quantum paragraph of setup's section 8 sits in this subject file
SEC_AGENT = (CORE / "agents" / "security-reviewer.md").read_text()
CHANGELOG = (ROOT / "CHANGELOG.md").read_text()
EXTRAS_SCRIPTS = (EXTRAS / "skills" / "extras-scripts" / "SKILL.md").read_text()
PQ_FILE = (CORE / "skills" / "security-standards" / "post-quantum.md").read_text()  # the post-quantum section sits in its subject file
SECTION = PQ_FILE[PQ_FILE.index("## Post-quantum"):]
SCRIPT = find_script("pq-handshake.sh")
FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures" / "pq-handshake"
EXEMPTION = ("AES-256, SHA-2, HMAC and shared-key tokens need no change for post-quantum reasons; misuse (mode, key strength, "
             "password storage, comparison, token algorithm checks) is still a finding under Cryptographic failures.")


class TheStandardsSection(unittest.TestCase):
    def test_pins_that_drop_the_hybrid_group_are_flagged_with_the_reason(self):
        for word in ("cipher list", "groups list", "`minVersion`", "`maxVersion`", "X25519MLKEM768", "SecP256r1MLKEM768", "`ecdhCurve`", "replaces the library's default"):
            self.assertIn(word, SECTION)

    def test_a_runtime_that_cannot_offer_a_hybrid_group_is_a_question_not_must_fix(self):
        self.assertIn('ask for the reason and the "waits on the vendor" row instead of must-fix', SECTION)

    def test_a_host_with_no_runtime_that_offers_the_hybrid_group_is_a_question_not_must_fix(self):
        self.assertIn('Where the host or the vendor offers no runtime with the hybrid group, ask for the reason and the "waits on the vendor" row in place of a must-fix', SECTION)

    def test_the_data_that_makes_a_runtime_pin_must_fix_is_the_list_of_the_check_it_names(self):
        self.assertIn("**Data that must stay secret for years** (personal data, health and legal records, credentials, keys for stored backups)", SECTION)

    def test_the_section_says_it_is_not_a_cnsa_compliance_check(self):
        self.assertIn("**What this section is not:** a CNSA 2.0 compliance check", SECTION)
        self.assertIn("instead of calling a hybrid handshake compliant", SECTION)
        self.assertIn("on top of this section", SECTION)
        self.assertNotIn("not this section", SECTION)

    def test_a_larger_key_is_not_an_answer_and_the_firmware_reason_is_nsa_s_own_words(self):
        self.assertIn("A larger RSA modulus or a bigger curve is not an answer to the quantum threat", SECTION)
        self.assertIn("the validation algorithm is not easily updated", SECTION)
        self.assertIn("this skill's own extension, not NSA's words", SECTION)

    def test_the_december_advisory_is_read_and_its_stricter_rule_is_named_not_adopted(self):
        self.assertIn('"Immediate Actions to Push Toward Post-Quantum" (PP-26-4956, December 2026), the prompt for this section, read in full', SECTION)
        self.assertIn("leave no default that is not post-quantum", SECTION)
        self.assertIn("for any other repo this section does not ask a service to refuse classical clients, it asks that the hybrid group stays offered", SECTION)
        self.assertIn("A repo that serves those systems follows it", SECTION)
        self.assertNotIn("a public service", SECTION)
        self.assertIn("they bind only a repo that serves those", SECTION)
        self.assertIn("which the advisory's footnote 1 ties to National Security Systems", SECTION)
        self.assertNotIn("Defense Industrial Base", SECTION)
        self.assertIn("were not read: nothing here is taken from them", SECTION)
        self.assertNotIn("their text was not checked when it was written", SECTION)

    def test_hardening_drops_weak_groups_and_keeps_the_hybrid_group(self):
        self.assertIn("Removing deprecated finite-field Diffie-Hellman groups is right", SECTION)
        self.assertIn("the fix is a list that drops those and keeps the hybrid group, never a return to the old list", SECTION)
        self.assertIn("`X25519` and `P-256` stay as the classical fallback and are not a finding here", SECTION)
        self.assertIn("applies only to a repo that serves National Security Systems", SECTION)
        self.assertNotIn("Removing weak curves", SECTION)
        self.assertIn("RFC 10024", SECTION)

    def test_a_new_classical_root_has_a_floor_and_an_inventory_row_has_an_owner(self):
        self.assertIn("For a repo that serves National Security Systems and stands up its own root of trust, PP-26-4956 names RSA 3072 or P-384 as the base size for roots", SECTION)
        self.assertIn("for any other repo this section sets no key size", SECTION)
        self.assertNotIn("root or long-lived key still has a floor", SECTION)
        self.assertIn("Owner (team or role, never a person's name)", SECTION)

    def test_the_advisory_s_other_sentences_say_no_more_than_it_does(self):
        self.assertIn("orders its actions the way this section does: inventory first", SECTION)
        self.assertIn("names updates as a way to enable post-quantum", SECTION)
        self.assertIn("asks to contact the vendor of a product with no update about its post-quantum readiness", SECTION)
        self.assertIn("goes in a mitigation plan (product, affected algorithm, mission criticality, path forward)", SECTION)
        self.assertNotIn("flagged first", SECTION)

    def test_the_sources_say_what_was_read_and_what_was_not(self):
        self.assertIn("Executive Order 14412", SECTION)
        self.assertIn("both read in full", SECTION)
        self.assertIn("nothing here is taken from them", SECTION)

    def test_runtime_pins_are_flagged(self):
        self.assertIn("Runtime pins", SECTION)
        self.assertIn('must-fix when those calls carry data named in the check "Data that must stay secret for years" below', SECTION)
        self.assertIn("a should-fix when the repo carries none of that data", SECTION)
        self.assertIn("when the base branch does not show it, treat it as must-fix and ask", SECTION)
        self.assertNotIn("is a should-fix, must-fix if the diff is the hardening itself", SECTION)
        self.assertIn("outbound TLS", SECTION)
        self.assertIn("OpenSSL 3.5", SECTION)

    def test_new_rsa_or_ec_keys_ask_for_agility(self):
        self.assertIn("is replaced", SECTION)

    def test_the_exemption_is_limited_to_post_quantum_and_points_to_the_misuse_row(self):
        self.assertIn(EXEMPTION, SECTION)
        self.assertIn("Cryptographic failures row in `SKILL.md`", SECTION)
        self.assertNotIn("is wrong", SECTION)
        self.assertIn("| Cryptographic failures |", STANDARDS)

    def test_the_same_exemption_is_worded_the_same_in_every_place(self):
        for text in (SEC_AGENT, CHANGELOG):
            self.assertIn(EXEMPTION.rstrip("."), text)
        self.assertNotIn("never are", SEC_AGENT)

    def test_third_party_endpoints_come_with_a_handshake_test_that_reads_both_outputs(self):
        self.assertIn("openssl s_client -connect 'HOST:443' -servername 'HOST' -tls1_3 -brief -verify_hostname 'HOST' </dev/null", SECTION)
        self.assertIn("Negotiated TLS1.3 group:", SECTION)
        self.assertIn("Peer Temp Key:", SECTION)
        self.assertIn("`MLKEM`", SECTION)

    def test_hosts_come_from_the_base_branch_and_a_diffs_host_is_never_connected_to(self):
        self.assertIn("only from the base branch", SECTION)
        self.assertIn("single-quoted", SECTION)
        self.assertIn("Never connect to a host a diff adds", SECTION)

    def test_harvest_now_decrypt_later_is_named(self):
        self.assertIn("harvest now, decrypt later", SECTION)
        self.assertIn("classical only", SECTION)

    def test_the_inventory_has_both_columns(self):
        table = [line for line in SECTION.splitlines() if line.startswith("|")]
        self.assertIn("Ours to fix", table[0])
        self.assertIn("Owner (team or role, never a person's name)", table[0])
        self.assertTrue(all(line.count("|") == table[0].count("|") for line in table))
        self.assertIn("Waits on the vendor", table[0])
        areas = " ".join(line.split("|")[1] for line in table[2:])
        for area in ("Transport in", "Transport out", "Tokens and signatures", "Data at rest", "Vendors"):
            self.assertIn(area, areas)

    def test_it_cites_nist_with_its_dates_and_the_heading_cites_only_what_was_read(self):
        self.assertIn("NIST IR 8547 (final, October 2026)", SECTION)
        self.assertIn("after 2030", SECTION)
        self.assertIn("after 2035", SECTION)
        self.assertNotIn("PP-26-4956)", SECTION.splitlines()[0])

    def test_the_section_stays_short(self):
        self.assertLess(len(SECTION.splitlines()), 32)

    def test_the_skill_description_names_post_quantum_so_it_loads_for_it(self):
        self.assertIn("post-quantum", STANDARDS.splitlines()[2])


class TheOtherFiles(unittest.TestCase):
    def test_review_lessons_carries_the_lessons(self):
        self.assertIn("must not remove a protection the default gave", LESSONS)
        self.assertIn("never against output written to match the parser", LESSONS)
        self.assertIn("names that threat, not only the algorithm", LESSONS)

    def test_the_ci_pointer_holds_whether_or_not_the_toolchain_group_is_on(self):
        line = next(l for l in CI.splitlines() if "post-quantum key exchange" in l)
        self.assertIn("Holds in every repo, whatever `toolchainPins` says", line)
        # and it sits after the group's rules, outside the list
        self.assertGreater(CI.index(line), CI.index("## One pin for the toolchain"))
        # the section ends the subject file, as it ended before the next section ("Reviewing a CI/CD change", in the main file)
        self.assertEqual(CI.strip().splitlines()[-1], line)
        self.assertFalse(line.startswith("- "))

    def test_setup_reports_but_never_runs_the_script(self):
        self.assertIn("pq-handshake.sh", SETUP)
        self.assertIn("Setup never runs it", SETUP)
        self.assertIn("pq-handshake.sh", EXTRAS_SCRIPTS)

    def test_every_list_of_the_extras_scripts_and_of_what_the_standards_cover_names_the_new_things(self):
        self.assertIn("pq-handshake", (EXTRAS / "README.md").read_text())
        self.assertIn("pq-handshake", (ROOT / "docs" / "repository-layout.md").read_text())
        for path in (ROOT / "docs" / "the-team.md", ROOT / "docs" / "review-and-compliance.md", CORE / "agents" / "reviewer.md"):
            self.assertIn("post-quantum transport", path.read_text(), path.name)


def link_tools(folder, *tools):
    """Make the system programs the script needs reachable in a PATH that holds only `folder`."""
    for tool in tools:
        for where in ("/usr/bin", "/bin", "/opt/homebrew/bin", "/usr/local/bin"):
            if (pathlib.Path(where) / tool).exists():
                (pathlib.Path(folder) / tool).symlink_to(pathlib.Path(where) / tool)
                break


TOOLS = ("timeout", "sed", "awk", "tr", "head", "grep", "cat")


class TheHandshakeScript(unittest.TestCase):
    def fake_openssl(self, folder, version, capture):
        """An `openssl` that answers `version` and replays a captured s_client run on stderr, nothing on stdout."""
        fake = pathlib.Path(folder) / "openssl"
        fake.write_text('#!/bin/sh\nif [ "$1" = version ]; then echo "%s"; exit 0; fi\ncat "%s" >&2\n' % (version, FIXTURES / capture))
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)

    def run_with(self, capture, *args, version="OpenSSL 4.1.0 23 Oct 2026 (Library: OpenSSL 4.1.0 23 Oct 2026)"):
        with tempfile.TemporaryDirectory() as folder:
            self.fake_openssl(folder, version, capture)
            link_tools(folder, *TOOLS)
            return subprocess.run(["/bin/bash", str(SCRIPT), *args], capture_output=True, text=True, env={"PATH": folder})

    def test_it_is_executable_and_writes_nothing(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        self.assertNotRegex(SCRIPT.read_text(), r"\brm\b|\bgit\b|>>|\bcurl\b|\bsed -i\b")

    def test_each_real_outcome_is_read_correctly(self):
        cases = {
            "hybrid.txt": "post-quantum (X25519MLKEM768); certificate NOT verified (self-signed certificate)",
            "other-hybrid.txt": "post-quantum (SecP256r1MLKEM768); certificate NOT verified (self-signed certificate)",
            "classical-x25519.txt": "classical only (X25519); certificate NOT verified (self-signed certificate)",
            "classical-p256.txt": "classical only (prime256v1); certificate NOT verified (self-signed certificate)",
            "public-verified.txt": "post-quantum (X25519MLKEM768); certificate ok",
        }
        for capture, want in cases.items():
            with self.subTest(capture):
                r = self.run_with(capture, "host.example")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stdout.strip(), f"host.example:443: {want}")

    def test_a_tls12_only_server_and_a_refused_connection_are_no_tls13(self):
        for capture in ("tls12-only.txt", "refused.txt"):
            with self.subTest(capture):
                r = self.run_with(capture, "host.example:8443")
                self.assertEqual(r.stdout.strip(), "host.example:8443: no TLS 1.3 handshake (no TLS 1.3 session)")

    def test_no_arguments_is_a_usage_error(self):
        self.assertEqual(self.run_with("hybrid.txt").returncode, 2)

    def test_an_old_openssl_and_libressl_are_refused(self):
        for version in ("OpenSSL 3.4.1 11 Feb 2025 (Library: OpenSSL 3.4.1 11 Feb 2025)", "LibreSSL 3.9.0"):
            with self.subTest(version):
                r = self.run_with("hybrid.txt", "host.example", version=version)
                self.assertEqual(r.returncode, 2)
                self.assertEqual(r.stdout, "")

    def test_without_timeout_it_refuses_to_run(self):
        with tempfile.TemporaryDirectory() as folder:
            self.fake_openssl(folder, "OpenSSL 3.5.0 8 Apr 2025", "hybrid.txt")
            link_tools(folder, *(t for t in TOOLS if t != "timeout"))
            r = subprocess.run(["/bin/bash", str(SCRIPT), "host.example"], capture_output=True, text=True, env={"PATH": folder})
        self.assertEqual(r.returncode, 2)
        self.assertIn("no timeout", r.stderr)

    def test_a_bad_endpoint_is_skipped_quoted_and_never_forges_a_report_line(self):
        r = self.run_with("hybrid.txt", "a\nhost.example:443: post-quantum (X25519MLKEM768)", "-evil", "a.b:443:5432", "ok.example")
        lines = r.stdout.splitlines()
        self.assertEqual(len(lines), 4, r.stdout)
        self.assertTrue(all(line.startswith("skipped") for line in lines[:3]))
        self.assertTrue(lines[3].startswith("ok.example:443: post-quantum"))

    def test_what_the_server_sends_is_never_printed(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = pathlib.Path(folder) / "openssl"
            fake.write_text('#!/bin/sh\nif [ "$1" = version ]; then echo "OpenSSL 3.5.0"; exit 0; fi\nprintf "Protocol version: TLSv1.3\\nPeer Temp Key: X25519, 253 bits\\nVerification: OK\\n" >&2\necho "ATTACKER TEXT"\n')
            fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
            link_tools(folder, *TOOLS)
            r = subprocess.run(["/bin/bash", str(SCRIPT), "host.example"], capture_output=True, text=True, env={"PATH": folder})
        self.assertNotIn("ATTACKER", r.stdout)
        self.assertEqual(r.stdout.strip(), "host.example:443: classical only (X25519); certificate ok")


if __name__ == "__main__":
    unittest.main()
