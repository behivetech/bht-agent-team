# Security scanners (so the reviewers read a tool's results)

## What it is

A scanner is a tool that checks one kind of thing better than a reader can: known-vulnerable dependency versions, secrets committed by mistake, unsafe code patterns, unsafe patterns in workflow files. This guide is for choosing the free ones, turning them on, and telling the team about them in the profile's `scanners` key (`.claude/bht-profile.json`). It is optional, and it is off until you choose.

## Why you need it

Without a scanner the reviewers look for these things by reading the diff. They are good at it and not perfect, and a scanner reads every line the same way every time. With a scanner named, the reviewers read its results and report them, and spend their effort on what no tool judges. A tool changes who does a check, never whether it is done: the security checks stay on in every repo, and a result that cannot be read means the reviewers do that check by hand and say so in one line. The profile is read from your base branch, so a pull request cannot switch a scanner off for itself.

## Steps

**A. Find your row.** Setup asks whether the repo is public or private, then offers the row that fits. Nothing is turned on for you: each turn-on below is your step, and a session that does one for you through the API names the setting and waits for your yes first.

| Check | Public repo on GitHub (free) | Private repo on GitHub (free stand-ins) | Profile value |
| --- | --- | --- | --- |
| Known-vulnerable dependencies | Dependabot alerts | Dependabot alerts (the dependency read may need a paid plan on a private repo; see below) | `scanners.dependencies`: `dependabot` |
| Secrets in new commits | Secret scanning and push protection | gitleaks, run in CI. GitHub's own secret scanning is a paid add-on (GitHub Secret Protection) on a private repo | `scanners.secrets`: `secret-scanning` or `gitleaks` |
| Unsafe code patterns | CodeQL | Semgrep, run in CI. CodeQL code scanning is a paid add-on (GitHub Code Security) on a private repo | `scanners.code`: `codeql` or `semgrep` |
| Unsafe patterns in workflow files | zizmor, or CodeQL's `actions` analysis | zizmor | `scanners.workflows`: `zizmor` |

GitHub's plans change: every "free" and "paid" label here is what GitHub's pricing page listed when this was written, and you confirm it at https://github.com/pricing. On a private repo the reviewers read Dependabot's findings through the dependency-graph comparison, which may answer only on a paid plan even where the alerts are free; where it does not answer, the review says so in one line and does that check by hand. The same happens when a changed manifest is of an ecosystem the graph does not parse (for example `bun.lockb`, `build.gradle` or `mix.exs`). On a host other than GitHub, only the scanners that run as a CI check (gitleaks, Semgrep, zizmor) can be read, and only when the host's checks are read by the team's code-host adapter.

**B. Turn on the GitHub ones (public repo).**

1. Open your repository on https://github.com and click **Settings**, then **Advanced Security** (named **Code security** on some accounts).
2. Next to **Dependency graph** and **Dependabot alerts**, click **Enable**.
3. Next to **Secret scanning**, click **Enable**, then do the same for **Push protection**.
4. Next to **Code scanning**, click **Set up**, then **Default**, and **Enable CodeQL**. Keep the languages it proposes.

**C. Add the CI ones (private repo, or workflow files).** Each runs as one workflow that the reviewers read as a CI check, found by the tool's name in the check's name, so name the job `gitleaks`, `semgrep` or `zizmor`. Ask the team to add each one the way the repo's other workflows are written: the action pinned to a full commit id, a read-only token, a time limit, a newer push replacing a run in progress, and no run on a draft. A CI scanner therefore does not run while the pull request is a draft, so in the review round on a draft those checks are done by hand; once the pull request is ready, the scanner's own failing check shows on it like any other check. Name the jobs exactly `gitleaks`, `semgrep` and `zizmor`: the reviewers read a GitHub Actions check run with that exact name, never a status or a name that only contains the word. A pull request that changes a workflow file or a local action (`.github/workflows/`, `.github/actions/`), a scanner's config (`.yml` or `.yaml`, or a file the workflow passes by a path flag) or a suppression (`gitleaks:allow`, `.gitleaksignore`, `nosemgrep`, `.semgrepignore`, zizmor's ignore comments) makes the reviewers do that check by hand and flag the change. gitleaks and Semgrep run as their free command-line tools, not as a hosted service with a seat or contributor limit. Run gitleaks with `--redact`, and keep its JSON or SARIF report, which holds the value, out of logs and uploaded artifacts: Actions logs on a public repo are readable by anyone. zizmor runs only on a pull request that changes a workflow.

5. **A scanner with a free limit** (a hosted scan with a quota, a contributor cap, a licence for an organization) is not run on every pull request. Run it by hand on each release instead, and write what it found in the release notes. The same goes for OpenSSF Scorecard.
6. **Two tools on one check** are offered only with a reason. The one reason given here: a repo that publishes through a workflow can run zizmor and CodeQL's `actions` analysis together, because the publish workflow is where its risk sits. A repo with no publish workflow uses one of them.

**D. Tell the team.** Add the scanners you turned on to the profile, for example:

```json
"scanners": { "dependencies": "dependabot", "secrets": "secret-scanning", "code": "codeql" }
```

Name only a scanner that is on: a named scanner that cannot be read makes the reviewers say so on every review and do its check by hand.

**E. Scan the code already on the base branch (optional).** Steps A to D are about a pull request. Two things they do not cover: a new advisory for a package the base branch already uses, which no pull request touches, and a private repo where GitHub keeps no alerts for you. For those the bht-team-extras plugin has a script, `security-scan.py` (its extras-scripts skill says where it is). Ask a session to run it on one or more repo folders:

```
python3 security-scan.py <repo folder>...
```

- **What it does.** It is report only: it fixes nothing, opens nothing and posts nowhere. It reads the base branch's files into a scratch folder, through a scratch repo of its own that borrows your checkout's objects. So your checkout is not changed, no file, hook or filter of the branch is installed or run, and your checkout's own git settings take no part in what is read. Only the `git fetch` at the start runs with those settings, as it does when you type it (they can name programs git runs for a fetch, such as an ssh command or a credential helper), and `--no-fetch` skips it. A partial clone is not scanned: it lacks part of the history, and the script fetches no single file. A shallow clone is scanned as far as its history goes, and the report's first line says so. Then it runs one free tool for each kind of check and prints the critical and high findings: osv-scanner for known-vulnerable packages (it reads every lockfile type), gitleaks for secrets in the branch's commits, Semgrep for unsafe code patterns, zizmor for workflow files.
- **What you install.** The four tools, each from its own project (on a Mac, `brew install osv-scanner gitleaks semgrep zizmor`). A tool that is missing, fails or runs out of time is printed as `not run`, never as clean, and the script then exits with status 1.
- **One owner for each check.** A kind for which the profile on the base branch names a scanner GitHub runs on the whole repository (`dependabot`, `secret-scanning`, `codeql`) is not run: that scanner already watches the branch, and one line says so. That profile is always the base branch's, also when you give another branch with `--ref`.
- **Where it runs and how often.** It runs on your computer or in a cloud session, never as a billed job. Once a week is enough for most repos. Each repo's report ends with a fingerprint, so whoever runs it compares that with the last run's and looks further only when it changed.
- **What leaves the computer.** osv-scanner asks its advisory database (`api.osv.dev`) about the package names and versions in your lockfiles, and resolves nothing else. Semgrep downloads its rules from `semgrep.dev`, with its usage metrics and version check turned off. gitleaks and zizmor send nothing. Each tool gets an empty home folder and no token, so it finds no sign-in of yours. A secret is printed by its rule, file, line and commit, never by its value.
- **What the branch itself can quiet.** A tool still obeys its own ignore files and comments in the scanned commit (`.gitleaksignore`, `nosemgrep`, `# zizmor: ignore` and the like), Semgrep skips a file over 1 MB, and symbolic links and submodules are not read. That is right for a base branch, where every such line was reviewed; `--ref` on a branch nobody reviewed is not a review of that branch. A commit with two paths that differ only in case is not scanned at all, and the report says so.
- **What it is not.** It does not make the reviewers read anything: the `scanners` key of step D is still what does that. What to do with a finding (fix it, file it, or mark it known in the tool's own ignore file on the base branch) is yours or your session's to decide.

## Check it worked

Open a pull request. The review has one line for each scanner you named, either `<check> (<scanner>): read, N alerts` or `scanner not read: <check> (<scanner>): <reason>; done by hand`. A secret alert is reported by its type and where it is, never by its value. If you named none, the review has no such line and is the same as before.

## Common errors

**`scanner not read: dependencies (dependabot): not turned on for this repository, or no access`**: the dependency graph or Dependabot alerts is off, or the token the session uses may not read alerts. Turn it on in step B, or sign in with an account that can read security alerts.

**`scanner not read: code (codeql): ...`** on a private repo: CodeQL code scanning is a paid add-on there. Use Semgrep, or leave `code` out.

**`scanner not read: secrets (gitleaks): no check named gitleaks on this commit`**: the job is named something else, or the workflow did not run (it skips drafts). Rename the job `gitleaks`, or mark the pull request ready.

**A secret alert on a pull request**: rotate the secret first, then remove it from the code. Removing it from the code does not make it safe again.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
