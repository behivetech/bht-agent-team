---
name: security-standards
description: The external security standards a review and a build are held to, in every repo and with no switch in the profile, turned into checks against a diff - OWASP ASVS and Top 10, CWE Top 25, SEI CERT, threat modeling (CNCF TAG Security, STRIDE, the Rust secure-coding guides), supply-chain posture (OpenSSF Scorecard, SLSA), and post-quantum transport (NIST IR 8547, the hybrid TLS key exchange, pins that drop it, RSA and elliptic-curve keys, a handshake report). Preloaded into security-reviewer, reviewer and backend; load it for any security-relevant work elsewhere.
user-invocable: false
---

# Security standards

**In every repo:** the security checks are firm. No rule group in the profile's `standards.off` and no other key turns one off, and they are raised whatever style the repo keeps. Reason: one missed injection or one unpinned action is enough to lose the repo's secrets.

These standards are the floor. The repo's compliance doc and the pii and hipaa skills add the specifics. Tag each finding with the reference it breaks (`CWE-862`, `ASVS V8`, `Scorecard: Token-Permissions`), so the human can look it up. A finding still needs a concrete trigger: a standard is a reason to look, never a finding on its own.

## Subject files

Every check a review or a build needs on any diff is in this file. One file beside it holds the checks for one kind of change. Other files cite a section by its name: find the name here. A rule in a file you did not open is still a rule.

- `post-quantum.md` holds "Post-quantum: transport first (NIST IR 8547)": the hybrid key exchange target, the checks for pins that drop it, runtime pins, new RSA and elliptic-curve keys, a new vendor or endpoint that receives sensitive data and data that must stay secret for years, the inventory template and the handshake report. Read it when the diff touches TLS or transport settings (a cipher list, a groups list, `ecdhCurve`, `minVersion`, `maxVersion`), the runtime or driver version behind outbound TLS calls, a signing or token algorithm or a long-lived RSA or elliptic-curve key, or adds a third-party endpoint or vendor that receives sensitive data, and when the owner asks where the repo stands on post-quantum transport. A review that reads such a diff without it has skipped a firm check.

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
