---
name: hipaa-compliance
description: "HIPAA rules for a repo that handles health data (PHI), layered on top of pii-compliance: PHI scope, BAA-covered vendors only, audit logging, access control, encryption, stricter minimum necessary, retention, breach path. Applies only when `compliance.data` in the repo's `.claude/bht-profile.json` or the issue's \"Data involved\" field names health data; otherwise skip it entirely. No agent preloads it: reviewer, security-reviewer, backend and frontend load it when it applies."
user-invocable: false
---

# Health data (HIPAA)

**First, decide if this applies.** It does only when `compliance.data` in the repo's `.claude/bht-profile.json` (read from the base branch) or the issue's "Data involved" field names health data. If neither does, stop reading here: pii-compliance alone applies.

When it applies, every rule in pii-compliance still holds; these add to it and win where stricter. **In every repo:** wherever health data is declared, these rules are firm: no rule group in the profile's `standards.off` and no other key turns one off. Reason: the law gives no way to opt out. The repo's compliance doc (`.claude/bht-compliance.md` unless `compliance.doc` says otherwise) holds its specifics: the PHI inventory, the BAA status of each vendor, and accepted exceptions. These rules set the floor; the doc may be stricter, never looser. This is an engineering checklist, not legal advice: anything it does not settle goes to the human as an open question, and a builder records each item it walked under Decisions in the handoff.

## What counts as PHI

Health information (conditions, treatment, appointments, notes, prescriptions, insurance, payment for care) linked to any identifier from pii-compliance, including an IP or device ID tied to a care interaction. If you are unsure whether a field is PHI, treat it as PHI.

## The rules

1. **Vendors under a BAA only.**
   - PHI goes only to services with a signed business associate agreement: hosting, database, file storage, email, SMS, error reporting, analytics, AI.
   - The repo's compliance doc lists each vendor's BAA status. A vendor not on that list never receives PHI, including through logs or error reports.
   - Outside code reviewers count. Naming a second-opinion tool in the profile (`secondOpinion`) is not enough for a PHI repo: no diff leaves for the tool until a BAA covers it and the compliance doc records that in the tool's row, on the base branch. The reviewer checks the row before it asks, and the tool's script refuses without it. A reviewer that reads the whole pull request on its own (the Codex GitHub App, the Copilot fallback) is never asked about a PHI repo: it cannot be told to leave a file out, and the agreement covers one tool.
2. **Audit log.**
   - Every create, read, update, delete and export of PHI writes an append-only audit event: who, what record, which action, when, from where.
   - The event holds identifiers, not the PHI itself, and the application cannot edit or delete it.
3. **Access.**
   - Least privilege, by role.
   - Staff and admin accounts use MFA.
   - Sessions time out automatically after inactivity.
   - Emergency (break-glass) access is possible, logged, and reviewed.
   - Every PHI query is scoped to the patient or organization the caller may see, and a test proves it.
4. **Encryption, without exceptions.** TLS in transit, encryption at rest for databases, files and backups. "Where the platform allows" is not enough: if a platform cannot encrypt, PHI does not go there.
5. **Minimum necessary, stricter.**
   - List views, search results and dashboards show only what the task needs.
   - Notifications (email, SMS, push) carry no PHI: they say there is something new and link to sign in.
   - Exports are scoped and logged.
6. **No PHI in the usual leak paths**, restated because the stakes are higher: logs, errors, URLs, analytics, session replay, client storage, cache keys, AI prompts, PR and issue text, test data. Test and preview environments use synthetic PHI only.
7. **Retention and disposal.**
   - The contract states retention for each PHI field, at least the regulated minimum the human gives.
   - Disposal is verifiable: deleted from the database, the files and the backups by their rotation.
8. **Integrity and availability.** PHI writes are transactional, backups exist and a restore has been tested, and a migration that touches PHI has a rollback plan.
9. **Breach path.**
   - Errors that could expose PHI (an authorization failure on a PHI route, an unexpected bulk read) raise an alert, not just a log line.
   - The contract names who is told.

## In review

The reviewer walks the nine rules after pii-compliance. Each finding names the field, the rule number and the file:line, never the value. Rules 1, 2, 3, 4 and 6 are always must-fix when broken. The others are must-fix when the contract is explicit, otherwise should-fix with the question for the human.
