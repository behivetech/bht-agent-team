---
name: pii-compliance
description: "The personal-data rules, written as checks against a diff: inventory, minimum necessary, where personal data must never go, access, storage, lifecycle, third parties, test data. Applies to every repo and every PR, whatever the repo's compliance profile says. Preloaded into reviewer, backend and frontend; load it for any work that touches user data. HIPAA repos add hipaa-compliance on top."
user-invocable: false
---

# Personal data (PII)

Every repo handles personal data sooner or later: a sign-up form, a contact email, a log line with an IP. These rules apply everywhere, with no opt-out. **In every repo:** they are firm: no rule group in the profile's `standards.off` and no other key turns one off. `compliance.data: none` states a fact, not a switch: it means the repo holds no personal data. That narrows what there is to check (no stored personal field to walk the rules against), and every rule still applies to a change that adds personal data, which then also changes `compliance.data` and the compliance doc in the same PR. Reason: almost every repo ends up holding personal data, and a leak cannot be taken back. They are written so a builder can follow them and the reviewer can check them against a diff. Each repo's own specifics (its inventory of personal fields, its vendors, its rules and accepted exceptions) live in its compliance doc, `.claude/bht-compliance.md` unless `compliance.doc` in `.claude/bht-profile.json` says otherwise. These rules set the floor; the doc wins on specifics and may be stricter, never looser. They line up with GDPR and CCPA principles, but they are engineering rules, not legal advice: anything they do not settle goes to the human as an open question.

## What counts

Anything that identifies a person, alone or combined: name, email, phone, postal address, date of birth, government IDs, payment details, account IDs joined to any of those, IP address, device IDs, precise location, photos, and free text a user types (it holds all of the above). Health data is personal data and more: see hipaa-compliance.

## The rules

1. **Inventory.** Every personal field the change reads, stores or returns is listed in the repo's compliance doc, the issue's "Data involved" field and the contract's sensitive-data notes. A new field adds its row to the compliance doc in the same PR. A personal field in the diff that the compliance doc does not list is must-fix; one missing from the contract too sends the contract back to review.
2. **Minimum necessary.** Collect, store and return only what the feature needs.
   - Queries select named columns, not whole rows, when a table holds personal fields.
   - API responses and server-to-client props (Next and Astro pass these to the browser) carry no field the client does not render.
   - An optional field stays optional.
3. **Where it must never go.**
   - logs (including debug logs and console calls)
   - error messages and error reporting (Sentry and the like)
   - URLs, paths and query strings
   - analytics events and session replay
   - client storage (`localStorage`, `sessionStorage`, cookies beyond the session)
   - cache keys
   - prompts to an AI or LLM service and other third-party tools
   - PR titles and bodies, issue comments, commit messages, test names
4. **Access.**
   - Every read or write of personal data passes an authentication check and an ownership check (this user, this tenant) at the entry point, and a test proves the ownership check refuses another user.
   - Admin access is role-gated.
   - Bulk export is admin-only and its contract says so.
5. **Storage and transit.**
   - TLS everywhere.
   - Encryption at rest where the platform offers it.
   - Government IDs and full payment details are not stored unless the feature cannot work without them. If it can't, the provider tokenizes them or they are encrypted field by field.
   - Keys and connection strings come only from the environment.
6. **Lifecycle.**
   - The contract states how long each personal field is kept and what deleting an account does: rows deleted or anonymized, files removed, third parties told.
   - Where GDPR or CCPA applies (`compliance.regimes` in the repo profile says so), a user can get a copy of their data and have it deleted.
7. **Third parties.**
   - A new vendor or SDK that receives personal data (email, SMS, analytics, error reporting, AI) is named in the PR body and gets a row in the compliance doc, with the fields it receives.
   - The human approves it and confirms a data processing agreement. Until then it is an open question, not a merge.
8. **Test and preview data.**
   - Seeds, fixtures, snapshots, screenshots and e2e data are fake (obviously fake names, `example.com` emails, `555` phone numbers).
   - No production dump reaches a preview, e2e or local database without being anonymized first.
9. **Display.**
   - Mask what the screen does not need in full (the last four digits of an ID).
   - Never put personal data in a page title, an Open Graph tag, or anything a crawler indexes.

## In review

The reviewer walks the nine rules against the diff, in order. Each finding names the field, the rule number and the file:line, and **never quotes the value**. Rules 1, 3, 4 and 8 are must-fix when broken. Rules 2, 5, 6, 7 and 9 are must-fix when the contract is explicit, otherwise should-fix with the question for the human.
