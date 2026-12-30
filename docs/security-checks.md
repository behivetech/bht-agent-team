# Security checks: one tool for each

This repository publishes an npm package and a Claude Code plugin, so it runs free security tools. Each kind of check has one tool that owns it, so no check runs twice and no finding comes in two copies. A tool with a free limit runs on each release, not on each pull request. The agents' own review (`docs/review-and-compliance.md`) reads the code as well, but a purpose-built scanner comes first: the agents are good and not perfect.

## Who owns which check

| Kind of check | Tool that owns it | When it runs | Left out as redundant |
| --- | --- | --- | --- |
| Known-vulnerable dependencies | Dependabot alerts | Always on, GitHub's own | `osv-scanner`, `npm audit` as a step |
| Static analysis of the code (JavaScript and TypeScript, Python, workflow files) | CodeQL default setup | On pushes to the default branch, on pull requests into it, and weekly; GitHub runs it | Semgrep |
| Workflow files | zizmor (`.github/workflows/zizmor.yml`) | On a pull request that changes `.github/workflows/**`, never on a draft | Nothing: this is the one deliberate overlap, with CodeQL's `actions` analysis, because the release workflow is where this repo's risk sits |
| Secrets in new commits | GitHub secret scanning and push protection | Always on, GitHub's own | A gitleaks step in CI |
| Secrets in old history | gitleaks | Once, by hand, over the full history (done; see below) | A recurring gitleaks run |
| Repository settings and practices (branch rules, pinned actions, token permissions) | OpenSSF Scorecard | On each release, by hand | Running it on each pull request |
| Whether an endpoint's TLS handshake offers post-quantum key exchange (the hosts the repo's base branch names) | `plugins/bht-team-extras/scripts/pq-handshake.sh` | When a check of it is asked for | testssl.sh |
| Quantum-vulnerable cryptography in the code | `@quantakrypto/qscan` | Once, by hand (done; see below); not a per-release step | A routine run |

Which of these tools the reviewers read, in place of doing the check by hand, is the profile's `scanners` key: a repository's profile can name `dependabot`, `secret-scanning`, `codeql` and `zizmor` (the tools this page records), and the setup guide `scanners.md` gives the free path for a public and for a private repository. What the reviewers always do themselves, whatever tool runs, is the table in the security-standards skill ("Scanners: who does each check").

Secret scanning, push protection and Dependabot alerts were turned on through the GitHub API on 2026-12-20. They are free for a public repository and each can be turned off again.

Every tool here is unproven on this repository until it has run once. A tool that finds nothing useful, or cannot run inside its free limit, is dropped, and this page says so.

## CodeQL

Default setup is on, read back through `GET /repos/behivetech/bht-agent-team/code-scanning/default-setup` on 2026-12-21: state `configured`, languages `actions`, `javascript-typescript` and `python`, query suite `default`, schedule `weekly`, runner `standard`. (The API lists `javascript` and `typescript` under the one `javascript-typescript` analysis.) The first run analysed all three languages: `actions` 0 results, `javascript-typescript` 1, `python` 1.

The two alerts it opened are left for the owner to read and dismiss with a reason or fix; neither was touched here:

- the rule "py/clear-text-logging-sensitive-data" in `plugins/bht-team-extras/scripts/codex-review.py`, line 169 (the skip report). Every line that function prints goes through `output_problem` first, which replaces anything that looks like a secret, so this is likely a false positive.
- the rule "js/bad-code-sanitization" in `plugins/bht-team-extras/mcp/dist/index.js`, line 13479. That is the bundled schema library's code generator (`new Function`), built from the library's own schema, not from input. Likely a false positive.

## zizmor

`zizmor.yml` runs zizmor 1.33.1 (an exact version) through its official action, pinned to a commit id, with a read-only token and a 5-minute limit. It runs when a pull request changes a workflow, skips drafts (it runs when the pull request is marked ready), and a newer push replaces a run in progress. It uploads nothing: findings show as annotations on the pull request's files.

zizmor 1.33.1 was run on the release workflow (`release-installer.yml`) before this check was added. It reported two `cache-poisoning` errors (high), one `adhoc-packages` note (low), and, with the auditor persona, one `undocumented-permissions` note and two `anonymous-definition` notes (informational). Handled:

- **`cache-poisoning`, both `setup-node` steps: fixed.** `package-manager-cache: false` turns the dependency cache off, so a run that publishes never restores a cache an earlier run could have written.
- **`undocumented-permissions`: fixed.** A comment on the `id-token: write` line says why the publish job has it. The auditor persona now reports only the three `anonymous-definition` notes (two in the release workflow, one in `zizmor.yml`).
- **`adhoc-packages` (`npm install -g npm@11.20.0`): stays.** Trusted publishing needs a newer npm than the runner has, a global tool has no lockfile, and the exact version is the pin. The line carries `# zizmor: ignore[adhoc-packages]` and a comment with this reason.
- **`anonymous-definition`: stays.** The jobs have no `name:`; the job id is the name everywhere it is used. Informational, and shown only to the auditor persona, which the pull request check does not use.

The `npm-release` environment gate is untouched. After the changes zizmor reports no findings (one ignored, with the reason above).

## Dependabot alerts

Five alerts were open on 2026-12-21, all in `plugins/bht-team-extras/mcp/pnpm-lock.yaml`. Four are closed by updating the lockfile (`pnpm update --depth Infinity vite cross-spawn`, no override): `vite` 8.4.4 (critical, GHSA-p4f5-76q4-ffq7) and `cross-spawn` 7.1.2 (one critical and two high, GHSA-ghv9-86vm-4v8m, GHSA-m6qr-m48x-3xhh, GHSA-w3gc-668g-rf8f). The bundled server (`plugins/bht-team-extras/mcp/dist/index.js`) was rebuilt from the new lockfile.

**One stays open: `esbuild` (low, GHSA-g7r4-m6w7-qqqr).** The lockfile holds esbuild 0.27.7 because `tsup` 8.5.1 declares `esbuild ^0.27.0`, and forcing it onto 0.28 with an override would run `tsup` on a version it does not claim to support. The flaw is a path traversal in `esbuild serve` on Windows; nothing here runs `esbuild serve` (it is a build-time tool for a bundle, never a server). It closes when `tsup` accepts esbuild 0.28.1 or later.

## gitleaks

gitleaks 8.30.1 ran once over every commit of every branch and tag (176 commits scanned, 5.73 MB). It reported six findings, all in the test file `test_scripts.py` (in a different folder then; it is in `tests/` now), in three commits (`5ceb773`, `07614ba`, `c137e88`): one `generic-api-key`, three `jwt`, one `private-key` and one `stripe-access-token`. **All six are false positives.** That file tests the code that hides secrets from output, and its strings are made-up values in the shape of each secret kind, built in pieces (the test says "none was ever issued"): a JWT-shaped string, the header line of a private key with no key after it, and `sk_test_`/`whsec_`-shaped strings. No real secret was found, so nothing needs rotating. No recurring gitleaks step was added; GitHub's secret scanning and push protection own new commits.

## OpenSSF Scorecard

Scorecard's public API has no result for this repository yet, so Scorecard 5.7.0 is run against it (`scorecard --repo=github.com/behivetech/bht-agent-team`). First run, 2026-12-21: 4.9 of 10. Read for release 3.1.0 on 2026-12-22: 5.6 of 10. Read for release 3.1.1 on 2026-12-23: 5.7 of 10. Read for release 3.2.0 on 2026-12-24: **Score: 5.8 of 10.**

| Check | Score | What was left |
| --- | --- | --- |
| Binary-Artifacts, CI-Tests, Dangerous-Workflow, License, Packaging, SAST, Security-Policy, Token-Permissions | 10 | Nothing (at 3.1.0, CI-Tests and SAST were 8; at 3.1.1, SAST was 9) |
| Vulnerabilities | 8 | Two low advisories in the tool server's dependency tree: `esbuild` (GHSA-g7r4-m6w7-qqqr, build time only) and Hono's AWS Lambda adapter (GHSA-fchq-xxfc-3c5m, which the server does not use) |
| Pinned-Dependencies | 5 | Two `npm install` lines pinned by version, not by hash: `npm install -g npm@11.20.0` in the release workflow (kept, see zizmor above) and the pnpm fallback in `plugins/bht-team-extras/cloud/setup.sh` |
| Branch-Protection | 3 | Not maximal on the default branch (an owner's setting) |
| Contributors | 3 | One contributing organization; not changeable |
| Code-Review, Dependency-Update-Tool, CII-Best-Practices, Fuzzing, Maintained | 0 | Pull requests merge without an approving review (the owner reviews and merges); Dependabot's fix pull requests are out of scope; no badge; no fuzzing; the repository is under 90 days old |
| Signed-Releases | -1 | No GitHub releases yet |

**Each release:** run `scorecard --repo=github.com/behivetech/bht-agent-team` (or read `https://api.securityscorecards.dev/projects/github.com/behivetech/bht-agent-team` once it has a result) before the merge, and put the score and what was left in the version's entry in `CHANGELOG.md` (step 3 of "Releasing" in `docs/updating.md`). The command needs a GitHub token in `GITHUB_AUTH_TOKEN`; Scorecard only reads.

## `@quantakrypto/qscan`

`@quantakrypto/qscan` is a young package (first published June 2026, one small publisher, Apache-2.0), so it was run with care, once. Version 0.12.0, pinned exactly. Before running it, its three packages (`qscan`, `core` and `agent`, all 0.12.0, with signed npm provenance) were downloaded with `npm pack` and read: no install scripts (only `build` and `test`), and the code reaches the network only behind opt-in flags (`--audit` for a repository check, and an LLM key for `--triage`; no key was present). It runs `git`, `gh` and the ecosystem audit tools only on those opt-in paths.

It ran on a copy of the repository in a throwaway folder, installed with `--ignore-scripts`, in an environment with no tokens (`env -i` with an empty home folder), and with outbound network blocked by the operating system, with no flags beyond the output size. It scanned 194 files (66 analysed) and reported one finding: a high `dep-vulnerable` note that `jose`, which the MCP server's lockfile pulls in through the MCP SDK, uses classical RSA and elliptic-curve signatures. That is a dependency this repository does not choose and cannot replace, and the code itself has no cryptography of its own. Readiness score 84/100.

**It does not become a per-release step.** Its one finding is already known and not ours to act on, and the TLS check that matters here belongs to `plugins/bht-team-extras/scripts/pq-handshake.sh`. Run it again if the repository gains cryptographic code.

## `security-scan.py`

The extras plugin ships `plugins/bht-team-extras/scripts/security-scan.py`: a report-only scan of a repo's base branch with osv-scanner, gitleaks, Semgrep and zizmor, for a repo where GitHub keeps no alerts (the setup guide `scanners.md`, step E). **It is not a step on this repository.** Each kind it checks has an owner in the table above: Dependabot alerts, secret scanning and CodeQL watch the default branch, CodeQL's `actions` analysis among them for the workflow files, and zizmor reads every pull request that changes a workflow. A second tool on the same check would only report the same finding twice.
