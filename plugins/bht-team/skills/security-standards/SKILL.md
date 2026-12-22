---
name: security-standards
description: The external security standards a review and a build are held to, in every repo and with no switch in the profile, turned into checks against a diff - OWASP ASVS and Top 10, CWE Top 25, SEI CERT, threat modeling (CNCF TAG Security, STRIDE, the Rust secure-coding guides), supply-chain posture (OpenSSF Scorecard, SLSA), and post-quantum transport (NIST IR 8547, the hybrid TLS key exchange, pins that drop it, RSA and elliptic-curve keys, a handshake report). Preloaded into security-reviewer, reviewer and backend; load it for any security-relevant work elsewhere.
user-invocable: false
---

# Security standards

**In every repo:** the security checks are firm. No rule group in the profile's `standards.off` and no other key turns one off, and they are raised whatever style the repo keeps. Reason: one missed injection or one unpinned action is enough to lose the repo's secrets.

These standards are the floor. The repo's compliance doc and the pii and hipaa skills add the specifics. Tag each finding with the reference it breaks (`CWE-862`, `ASVS V8`, `Scorecard: Token-Permissions`), so the human can look it up. A finding still needs a concrete trigger: a standard is a reason to look, never a finding on its own.

## Scanners: who does each check

A repo may name scanners in its profile's `scanners` key (optional, off by default, read from the base branch like every rule). Where a named scanner owns a check, the reviewer and the security reviewer read its results for the pull request and report them, and do not also do that check by hand. **A tool changes who does a check, never whether it is done:** these checks stay a rule in every repo, and a repo that names no scanner is reviewed exactly as before. One table says, for each check, whether a tool can own it, which scanner the profile can name, and what the reviewers always do themselves.

| Check | Can a tool own it? | Scanner the profile can name | What the reviewers always do themselves |
| --- | --- | --- | --- |
| Known-vulnerable versions of a dependency | Yes | `scanners.dependencies`: `dependabot` | A new dependency's name (typosquats), maintainer, install scripts and pinning, and whether it is needed at all. No scanner judges those |
| Secrets committed to the repository | Yes, for the shapes it knows | `scanners.secrets`: `secret-scanning`, `gitleaks` | Whether a secret can reach a client bundle, a log, a job summary or a message; how a credential is stored and rotated; a credential in a shape no scanner knows |
| Known unsafe code patterns (injection sinks, unsafe calls, weak crypto calls) | Partly: patterns only | `scanners.code`: `codeql`, `semgrep` | What a pattern cannot show: who may call an entry point, whose record it touches (IDOR), validation at the boundary, business rules, a moved trust boundary, the threat model |
| Unsafe patterns in the workflow files | Partly | `scanners.workflows`: `zizmor` (CodeQL's `actions` analysis reads the same files) | What each workflow's token and secrets are for, what starts a deploy, whether a gate fails closed, and the firm workflow checks of the reviewer's item 2 that no pattern judges |
| Repository settings and practices (the Scorecard checks) | Yes, by hand once per release | none: not read per pull request | The diff's own effect on them: pinned actions, least permissions, a dropped scan |
| Personal data, accessibility, the design and the contract, leftovers, post-quantum transport | No | none | All of it, in every repo |

How a named scanner is read:

- **By its alerts.** `dependabot`, `secret-scanning` and `codeql` keep alerts on GitHub. The code host's `read-security-alerts` (an operation of the seams skill) reads them for the pull request: the vulnerable packages the diff adds or bumps, the open secret alerts located in its commits, and the open code alerts on its merge ref.
- **By its check.** `gitleaks`, `semgrep` and `zizmor` run in CI, and their result is read with `read-checks`. **Only `passed` on this head means no finding.** `failed` is the scanner's finding; `skipped`, `queued`, `running`, `cancelled`, `neutral` and no such check all mean the result cannot be read. A CI scanner does not run on a draft, so in the review round on a draft pull request those checks are done by hand; once the pull request is ready, the scanner's own failing check shows on it like any other check.
- **When a scanner owns the check for this pull request.** A named scanner owns a check for a pull request only when the diff changes none of these, because a pull request that can edit a scanner can switch it off for itself: (1) any file under `.github/workflows/` or `.github/actions/` (a local composite action; for a scanner that runs in CI: `gitleaks`, `semgrep`, `zizmor`, and CodeQL's advanced setup); (2) the scanner's own configuration, in either spelling (`.gitleaks.toml`, `.gitleaksignore`, `.semgrep.yml`, `.semgrep.yaml`, `.semgrep/`, `.semgrepignore`, zizmor's `zizmor.yml` and `zizmor.yaml` and `.github/zizmor.yml` and `.github/zizmor.yaml`, `.github/codeql/`, `.github/secret_scanning.yml`, `.github/secret_scanning.yaml`) and any file a workflow passes to the scanner by a path flag (`--config`, `--config-path`, `--baseline-path`); (3) a suppression for it (a line the diff adds with `gitleaks:allow`, `nosemgrep`, `zizmor: ignore`, or a CodeQL or `lgtm` suppression comment). When the diff changes any of them, the scanner does not own the check for this pull request: do that check by hand, and flag the change (a should-fix, "scanner config or suppression changed: <file>"). The result of a CI scanner is a check run (`source` `run`) whose name is exactly `gitleaks`, `semgrep` or `zizmor`: not a commit status, and not a name that merely contains the word.
- **A secret is reported by location and type, never by value.** A secret alert is always must-fix: the secret has to be rotated whatever the diff does with it. Reason: a value that reaches a review, an issue or a log has leaked a second time.
- **A result that cannot be read** (a kind that is not turned on, a changed manifest the dependency graph does not parse, a CodeQL analysis of this head that may be incomplete, no permission, no analysis of this head, a list cut at its cap, a session with no way to read it, a CI check that is not `passed`) is said in one line, `scanner not read: <check> (<scanner>): <reason>`, and the check is done by hand. For `zizmor` when the diff changes no workflow, the line reads "no workflow changed". Reason: a check nobody did must not read as a check that found nothing.
- **A pull request cannot switch a check off for itself.** The reviewers read `scanners` from the base branch. A diff that removes a scanner is flagged, and is still reviewed with the scanners the base names.
- **Severity.** Only an alert the diff adds is a finding: critical or high is must-fix, any other is a should-fix, and the finding carries the tool's own id (the advisory, the rule). An open alert the diff did not add is listed under Pre-existing. A code alert's severity is the tool's security severity, else the rule's level: error is high, warning medium, note low. The reviewer makes no claim of its own about what a scanner owns.

## Threat model first (CNCF TAG Security, STRIDE)

Before the checklists, on every high-risk PR, write four lines for yourself:
- **Assets:** what an attacker wants, such as data, secrets, deploy rights or money.
- **Actors and trust boundaries:** anonymous user, signed-in user, admin, a branch pusher, an agent, CI, a third party.
- **Entry points:** what this diff adds or changes.
- **STRIDE:** for each entry point, spoofing, tampering, repudiation, information disclosure, denial of service and elevation of privilege.

Each answer that ends in "nothing stops it" is a candidate finding. A change that alters a trust boundary (a new role, a new secret, a new external caller, a new place code runs) is called out in the review even when it is safe.

## OWASP Top 10 (2025) and ASVS 5.0

ASVS Level 2 is the target for any app that holds personal data. Level 3 applies to payments and health data.

| Top 10 risk | ASVS chapters | Check against the diff |
| --- | --- | --- |
| Broken access control | V8 Authorization | Deny by default. Server-side check of role and record ownership on every route, action and API (IDOR). No trust in client-sent ids, roles or prices. CORS is not authorization. |
| Security misconfiguration | V13 Configuration | Debug off, default credentials gone, security headers set (CSP, HSTS, `X-Content-Type-Options`, frame-ancestors), errors without stack traces, least-privilege cloud and CI settings. |
| Software supply chain failures | V15 Secure Coding and Architecture | See the supply-chain section below. |
| Cryptographic failures | V11 Cryptography, V12 Secure Communication, V14 Data Protection | TLS everywhere. No home-made crypto. Passwords only through the auth provider or argon2/bcrypt/scrypt. Tokens from a CSPRNG. Secrets not stored in plain text. Comparisons of secrets in constant time. |
| Injection | V1 Encoding and Sanitization, V2 Validation | Parameterised queries. No string-built shell, SQL, HTML, regex from input, or template. Output encoded for its context. Schema validation at the boundary. |
| Insecure design | V2 Validation and Business Logic, V15 | Business rules enforced on the server (limits, sequences, money). Abuse cases have rate limits. The threat model above. |
| Authentication failures | V6 Authentication, V7 Session Management, V9 Self-contained Tokens, V10 OAuth and OIDC | Sessions rotate on sign-in, expire, and are revoked on sign-out. Cookies are `HttpOnly`, `Secure`, `SameSite`. JWTs are verified for signature, `alg`, audience, issuer and expiry. OAuth uses state and PKCE with exact redirect URIs. |
| Software or data integrity failures | V15, V3 Web Frontend Security | No deserialising untrusted data into code paths. Webhooks verify signatures. Updates, artifacts and caches come from trusted sources. SRI on third-party scripts. |
| Security logging and alerting failures | V16 Security Logging and Error Handling | Security events (sign-in, permission denied, admin actions, data export) are logged with who and when, never with secrets or personal values. |
| Mishandling of exceptional conditions | V16, V15 | Errors fail closed. No swallowed exceptions on security paths. Resources are released on every exit. |
| (SSRF, inside the injection and integrity checks) | V1, V12 | A server-side fetch of a user-influenced URL uses an allowlist of hosts and refuses private addresses and redirects. |

Also V4 API and Web Service (method and content-type checks, mass assignment), V5 File Handling (type, size, storage outside the web root, no path from input), and V3 (CSRF, clickjacking, `postMessage` origin checks).

## CWE Top 25 (2025)

Tag each finding with its CWE. These entries from the 2025 list occur in this team's stack (TypeScript, Node, React, Astro, Next, Prisma, shell, Python, GitHub Actions):

- **CWE-79** XSS (#1): raw-HTML sinks, `href` set to `javascript:`, unescaped markdown in bot comments.
- **CWE-89** SQL injection; **CWE-78/77** OS and command injection; **CWE-94** code injection (`eval`, `new Function`, `${{ }}` in `run:`).
- **CWE-352** CSRF; **CWE-918** SSRF; **CWE-22** path traversal; **CWE-434** dangerous file upload.
- **CWE-862** missing authorization (#4); **CWE-863** incorrect authorization; **CWE-284** improper access control; **CWE-639** authorization bypass through a user-controlled key (IDOR); **CWE-306** missing authentication for a critical function.
- **CWE-20** improper input validation; **CWE-502** deserialisation of untrusted data.
- **CWE-200** exposure of sensitive information.
- **CWE-770** allocation without limits or throttling: unbounded loops, uploads, queries without pagination, regex backtracking, missing timeouts and rate limits.
- **CWE-476** null dereference: a crash on missing data.

The memory-safety entries (CWE-787, 125, 416, 120, 121, 122) apply when the diff has C, C++ or `unsafe` Rust. Hard-coded credentials (CWE-798) dropped off the 2025 list but are still always a must-fix here.

## SEI CERT coding standards

CERT publishes rules for C, C++, Java, Android and Perl. When the diff is in one of those, check it against that language's standard and tag rule ids (`CERT ERR33-C`). It has no standard for TypeScript, Python or shell. For those, apply the same rule families:
- **Input validation and data sanitisation (IDS):** validate at trust boundaries; canonicalise before validating.
- **Error handling (ERR):** never ignore a returned error or a rejected promise; no empty catch on a security path.
- **Files and I/O (FIO):** no time-of-check-to-time-of-use (TOCTOU) races; per-run temp files with safe creation (`mktemp`, `mkdtemp`); no paths from input.
- **Expressions and numbers (EXP, NUM):** strict equality; explicit parsing with bounds (`Number.isSafeInteger`); no implicit coercion in security checks.
- **Shell:** `set -euo pipefail`, every expansion quoted, `--` before user-supplied arguments, no `eval`.

## Rust

When the diff has Rust (ANSSI secure-coding guide and the Rust secure-code working group):
- every `unsafe` block has a `// SAFETY:` comment proving its invariants;
- no `unwrap` or `expect` on input-driven paths;
- integer overflow is handled explicitly (`checked_*`), because release builds wrap;
- `cargo audit` and `cargo deny` are clean;
- no `build.rs` that fetches from the network.

## Supply chain: OpenSSF Scorecard and SLSA

These checks are firm: they hold in every repo, and no rule group in the profile's `standards.off` turns one off. `toolchainPins` in that list is about the versions of Node and the package manager; pinning the actions a workflow uses and keeping its `permissions` to the least are checks of this section, and they stay. Reason: one unpinned action or one token with too much reach is enough to lose the repo's secrets.

A diff touching `.github/`, release scripts, package manifests or publishing config is checked against these Scorecard checks:
- **Dangerous-Workflow:** no untrusted checkout or `${{ }}` injection in privileged triggers.
- **Token-Permissions:** top-level `permissions: {}` or read-only, with write granted per job.
- **Pinned-Dependencies:** actions pinned to a sha; container images pinned by digest; installs from a lockfile (`--frozen-lockfile`, `npm ci`); no `curl | sh`.
- **Branch-Protection** and **Code-Review:** changes reach the default and release branches only through a reviewed PR.
- **Binary-Artifacts:** no committed binaries except a reviewed, reproducible bundle.
- **Dependency-Update-Tool**, **Vulnerabilities**, **SAST:** a new dependency with a known advisory is must-fix (read from the dependency scanner where the profile names one, by hand otherwise: see "Scanners: who does each check"); a dropped security scan is must-fix.
- **Security-Policy**, **License:** the repo keeps `SECURITY.md` and a license.
- **Signed-Releases** and **Packaging:** published packages come from CI, not from a laptop.

SLSA build track:
- **L1:** packages are built by a scripted CI build, never published by hand.
- **L2:** the build runs on a hosted platform and emits signed provenance (`npm publish --provenance` where the registry supports it, `actions/attest-build-provenance` otherwise).
- **L3:** the publish job is isolated from PR-controlled code, and its signing identity cannot be used by other workflows. A change that lowers the repo's current level is must-fix; one that misses the next level is a should-fix at most.

## Post-quantum: transport first (NIST IR 8547)

**Why:** an attacker can record encrypted traffic now and decrypt it once a quantum computer exists ("harvest now, decrypt later"). NIST IR 8547 (final, October 2026) deprecates RSA, ECDSA, EdDSA and finite-field and elliptic-curve Diffie-Hellman after 2030 and disallows them after 2035. For transport the target today is the hybrid key exchange `X25519MLKEM768` in TLS 1.3 (RFC 10024, which defines it with `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`). NSA's advisory "Immediate Actions to Push Toward Post-Quantum" (PP-26-4956, December 2026) orders its actions the way this section does: inventory first, then TLS 1.3 with post-quantum settings enabled where available, then certificates and signing, then updates that enable post-quantum, and last a mitigation plan, isolation and live detection for what cannot be fixed yet. Post-quantum certificates and signatures wait on certificate authorities, browsers and identity vendors; this section does not ask for them. US federal policy sets the same order: NSA's CNSA 2.0 FAQ reports Executive Order 14412 as requiring post-quantum key establishment by the end of 2030 and signatures by the end of 2031 for the federal civilian systems it names.

**What this section is not:** a CNSA 2.0 compliance check. NSA's suite for US National Security Systems requires ML-KEM-1024 and ML-DSA-87 in validated products, and NSA's FAQ says a hybrid does not by itself make such a system compliant or quantum resistant. `X25519MLKEM768` is the target for commercial software; a repo that serves those systems follows CNSSP 15 and NSA's guidance on top of this section, its target is ML-KEM-1024 and not `X25519MLKEM768`, and a review says so instead of calling a hybrid handshake compliant. Whether a repo serves them is read from the base branch (its compliance doc or README); when nothing there says so, apply this section as written and claim nothing about CNSA 2.0. Every sentence below that cites PP-26-4956 reads the same way: the advisory's algorithm rules (which curves are weak, key sizes, "approved") are the CNSA suites', which the advisory's footnote 1 ties to National Security Systems, and they bind only a repo that serves those. One of them is stricter than this section: after an upgrade, "exclusively use the approved cryptography profile" and leave no default that is not post-quantum. A repo that serves those systems follows it; for any other repo this section does not ask a service to refuse classical clients, it asks that the hybrid group stays offered.

**No change needed:** AES-256, SHA-2, HMAC and shared-key tokens need no change for post-quantum reasons; misuse (mode, key strength, password storage, comparison, token algorithm checks) is still a finding under Cryptographic failures. Do not ask to replace them for post-quantum reasons: the new risk is public-key exchange and signatures only. See the Cryptographic failures row above for what stays a finding.

Checks against a diff:
- **Pins that drop the hybrid group.** A TLS cipher list, a groups list (Node `ecdhCurve`, an OpenSSL `Groups` setting or groups string), or a `minVersion`/`maxVersion` is must-fix unless it keeps a hybrid ML-KEM group offered (`X25519MLKEM768`, or `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` for a repo bound to NIST curves) and TLS 1.3 allowed. In Node, `ecdhCurve: 'X25519'` or `'P-256'` offers those groups only. Where the runtime or the vendor cannot offer one (Neon names `ssl_ecdh_curve = 'secp384r1'` for self-hosted Postgres 17 or older), ask for the reason and the "waits on the vendor" row instead of must-fix. Reason: a pin replaces the library's default list, so "hardening" removes the protection the runtime gave. Name the setting and what it drops. Removing deprecated finite-field Diffie-Hellman groups is right (PP-26-4956 gives IKE groups 22 to 24 as its example): the fix is a list that drops those and keeps the hybrid group, never a return to the old list. `X25519` and `P-256` stay as the classical fallback and are not a finding here; the advisory's "weaker" curves (anything but P-384 and P-521) is the CNSA rule and applies only to a repo that serves National Security Systems.
- **Runtime pins.** In a repo that makes outbound TLS calls, pinning or lowering the runtime below one that offers the hybrid group is a must-fix when those calls carry data named in the check "Data that must stay secret for years" below, or when the diff is the hardening itself, and a should-fix when the repo carries none of that data. What the calls carry is read from the base branch (the compliance doc, the data inventory, the schema), not from the pin's own diff; when the base branch does not show it, treat it as must-fix and ask. Where the host or the vendor offers no runtime with the hybrid group, ask for the reason and the "waits on the vendor" row in place of a must-fix, as for a group pin. Reason: traffic recorded today is decrypted later, so the cost falls on the data that outlives the key exchange, and PP-26-4956 names updates as a way to enable post-quantum ("update software or firmware to enable PQC if available"). Neon names Node 24.5 and newer, OpenSSL 3.5 and newer (libpq built on it), Go 1.24 and newer. Vercel says earlier Node 22 and 24 releases needed an update, and recommends Node 24 or later. Check the vendor page for the exact version of the runtime in use; do not guess.
- **New long-lived RSA or elliptic-curve keys** (signing, key wrapping, tokens, certificates): ask why that algorithm, and where the note says how the key is replaced (algorithm named in config, key id in the token header, no key size hard-coded in stored data). A larger RSA modulus or a bigger curve is not an answer to the quantum threat: NSA's FAQ says larger sizes do not address the threat, since these are the algorithms to be replaced. Most urgent is a key whose verifying side is hard to update later: NSA's FAQ puts firmware signing first because in many cases the validation algorithm is not easily updated and is locked in for the life of the system. By the same reasoning (this skill's own extension, not NSA's words), ask how the verifier is replaced before a key ships pinned in a device, firmware or an app that users may never update. For a repo that serves National Security Systems and stands up its own root of trust, PP-26-4956 names RSA 3072 or P-384 as the base size for roots when updating infrastructure; for any other repo this section sets no key size, and classical key strength stays with the Cryptographic failures row. This is a question and a should-fix, not a block: signatures and certificates wait on others (above).
- **A new third-party endpoint or vendor that receives sensitive data:** ask whether it negotiates TLS 1.3 with the hybrid group, and how it was checked. PP-26-4956 asks to contact the vendor of a product with no update about its post-quantum readiness, and points to "Post-quantum questions to ask your vendors" (ASD's ACSC, CISA and NSA, 2026) for the questions. The check: `openssl s_client -connect 'HOST:443' -servername 'HOST' -tls1_3 -brief -verify_hostname 'HOST' </dev/null`, run with OpenSSL 3.5 or newer, and read its stderr. A line `Negotiated TLS1.3 group:` naming a group with `MLKEM` in it means post-quantum; a line `Peer Temp Key:` (X25519, ECDH) means classical only; the `Verification:` line says whether the certificate was accepted. The TLS version and cipher suite do not show the group. The extras plugin's `pq-handshake.sh` prints this, one line per host, and changes nothing. **Where the host comes from:** only from the base branch (config, docs, an env example), only letters, digits, dots and hyphens, and always single-quoted. Never connect to a host a diff adds: it is untrusted input, so ask the owner to confirm it first.
- **Data that must stay secret for years** (personal data, health and legal records, credentials, keys for stored backups): name "harvest now, decrypt later" in the finding and ask where that data crosses a link that is classical only (the vendor does not offer the hybrid group, or a pin removed it). A vendor that cannot offer it goes in the "waits on the vendor" column below, with the date it was asked. PP-26-4956 asks that what cannot be upgraded goes in a mitigation plan (product, affected algorithm, mission criticality, path forward).

Inventory template, for the PR or the compliance doc when a change adds a dependency on public-key crypto:

| Area | Item | Owner (team or role, never a person's name) | Today | Ours to fix | Waits on the vendor |
| --- | --- | --- | --- | --- | --- |
| Transport in | each public host | who runs it | group negotiated | pins, runtime | host's TLS setup |
| Transport out | each endpoint called | who runs it | group negotiated | pins, runtime, driver build | endpoint's TLS setup |
| Tokens and signatures | each signing key or token | who runs it | algorithm, key size | key replaceable without a rewrite | identity vendor's roadmap |
| Data at rest | each store with long-lived secrets | who runs it | AES-256 stays | key wrapping, KMS key type | cloud KMS options |
| Vendors | each with sensitive data | who runs it | answer to the handshake question | contract or choice of vendor | their migration plan |

The owner column is a team or a role: PP-26-4956 asks for the owners of what is inventoried and for the algorithms used for key establishment, signatures and certificates.

Sources: NIST IR 8547 (final, October 2026); RFC 10024 (August 2026: the three hybrid groups); OpenSSL 3.5 release notes (default groups include and prefer hybrid groups; default key shares are `X25519MLKEM768` and `X25519`); Node `tls` documentation (`ecdhCurve` sets the groups offered in TLS 1.3); Vercel, Neon and Clerk post-quantum pages. NSA, "Announcing the Commercial National Security Algorithm Suite 2.0" (PP-22-1338, September 2022) and the CNSA 2.0 FAQ (PP-26-3194, October 2026, version 2.2), both read in full: the scope note, the key-size answer, the firmware-signing reason and the Executive Order 14412 dates come from them. NSA, "Immediate Actions to Push Toward Post-Quantum" (PP-26-4956, December 2026), the prompt for this section, read in full: the order of work, the deprecated Diffie-Hellman groups, the base size for roots, the vendor contact, the mitigation plan and the owner column come from it. The joint ONCD, NSA and CISA statement published the same week, and the vendor-questions publication the advisory points to, were not read: nothing here is taken from them.
