---
name: backend-architecture
description: "Backend rules for an API or a service: business-component folders with three layers and one-way dependencies, a functional core with an imperative shell, validation at the boundary from the approved contract, one error type, safe data access, and operational hygiene. Each rule gives its reason and says what it belongs to: the layout rules are the house style group backendLayout, which a repo can turn off in its profile (standards.off), and the rules that keep data safe hold in every repo and are marked. Preloaded into backend; reviewer loads it for a diff with server code; load it for any API, data or auth work elsewhere."
user-invocable: false
---

# Backend architecture

Drawn from current Node.js practice (Yoni Goldberg's Node.js Best Practices, 2026 edition) and long-standing principles. Lint enforces the layering; this skill is the reasoning and the parts lint cannot see.

The layout is a house style, and an opinionated one on purpose: a service split by business component, in three layers that depend one way, is the layout in which a rule change touches one folder and the business rules run in a test with no framework and no database. It is on by default. Every rule below gives its reason and says what it belongs to. `**Group:**` names the rule group a repo can turn off in `standards.off` in its profile, `.claude/bht-profile.json`; here that is `backendLayout`. `**In every repo:**` marks a rule that is not a matter of layout: it keeps data correct or safe, belongs to no group and has no switch. How a group is read is in issue-spec, "Rule groups": with `backendLayout` in the list its rules are not applied and not raised, in any form, and every other rule here stands.

## Structure

**Group:** `backendLayout`. **Reason:** a rule change then touches one component, and the business rules can be tested without a web framework or a database.

- **Split by business component, then by layer.** `src/components/<component>/{entry-points,domain,data-access}/`. A component is a bounded area (orders, users, pages), not a technical one (controllers, models). Reason: a change to how orders work then lands in one folder; split by technical kind, the same change is scattered over controllers, models and services that each hold every other feature too.
- **Three layers, one-way dependencies**, enforced by lint: entry points (HTTP routes, procedures, queue consumers, CLI) → domain (use cases, business rules, entities) → data access (repositories, clients). Nothing imports upward. Reason: with one direction, a change to a route or to a query cannot break a business rule, and a reader knows where each kind of code lives.
- **The domain never imports the web framework or a database client.** It gets what it needs passed in: repositories, clocks, id generators, mailers. This is dependency inversion; it makes the domain testable with plain objects. Reason: the business rules then run in a unit test with plain objects, and they outlive a change of framework or database.
- **Functional core, imperative shell.** Domain functions are pure where possible (input in, result out, no I/O); the entry point and data access layers do the I/O around them. Reason: a pure function is tested by calling it, and I/O kept at the edges is the only part that needs a fake or a real service.
- Shared code across components goes in `src/libraries/`, versioned like a package; a component never reaches into another component's internals. Reason: a component that reaches into another's internals breaks when that one is reorganized, and nothing at the boundary says the two are tied.

## Boundaries

**In every repo:** what is checked where input and callers enter the service is safety, not layout. **Reason:** one field that was never validated or one route with no auth check is enough to leak or corrupt data. The two rules that name `backendLayout` are about where the code lives.

- **Validate at the entry point, from the approved contract's types.** Nothing unvalidated crosses into the domain. Use the project's schema library; derive the TypeScript types from the schema, not the other way round. Reason: input nobody checked is where most injection and corruption bugs start, and types derived from the schema cannot disagree with what is checked.
- **One error type** (`AppError` with a code, a message safe to show, an HTTP status, and a cause) thrown anywhere, handled in one central handler at the entry point that maps it to the response and the log. **Group:** `backendLayout`. Reason: with one type and one handler every error reaches the client in the same shape and is logged once; handled where it happens, each route invents its own. **In every repo:** unknown errors become a 500 with no internals leaked, because a stack trace or a query in a response tells an attacker how the service is built.
- **Auth is checked at the entry point** against the contract's rules, before any domain call, and an authorization decision that depends on data (ownership) is tested. Reason: a check made after the data was read has already leaked it, and an ownership rule with no test is removed by the next refactor.
- Authorization decisions that depend on data (ownership) live in the domain. **Group:** `backendLayout`. Reason: an ownership rule is a business rule, and in the domain it is tested without a route.

## Data

**In every repo:** these rules keep data correct and safe, and none of them is style. **Reason:** an order half written, a charge taken twice or a query built from what a user typed cannot be put right by a code change afterwards.

- Parameterized queries only; never build SQL or a query object from string concatenation. Reason: a query built from strings runs whatever a user typed into it (CWE-89).
- **Reversible migrations**: every migration has a tested down path and the contract PR records the rollback plan. Reason: a release that has to be pulled can be pulled only if its migration can be undone, and a down path nobody ran fails on the night it is needed.
- Transactions around every set of writes that must land together. Reason: without one, a failure between two writes leaves half of them in the database.
- **Idempotency keys** on any operation a client or a queue may retry. Reason: a retry without one runs the operation again: a second charge, a second email.
- **Cursor pagination** for lists; offset pagination only for small, admin-only tables. Reason: an offset page skips or repeats rows when the table changes between two requests, and the database reads every row it skips.
- Timeouts on every outbound call; retries with backoff only on operations that are safe to retry. Reason: a call with no timeout holds its request until the other side answers, and one slow dependency then takes the whole service down with it.
- Personal and health data: encrypted at rest where the platform allows, never in logs, never in URLs, never in error messages; a retention rule written in the contract. Follow pii-compliance always, and hipaa-compliance when the repo or issue names health data; the repo's compliance doc (`.claude/bht-compliance.md`) lists its personal fields, vendors and exceptions. Reason: a leak cannot be taken back.

## Operations

**In every repo:** what the service must never write down, and what keeps it up through a deploy. **Reason:** a secret or a personal field in a log is leaked the moment it is written, and a service the platform cannot ask about its health takes requests it cannot serve. The two rules that name `backendLayout` are how the house builds a service, and go with that group.

- **Structured logs** (JSON) with a correlation id carried from the entry point through every call. Log events, not prose. **Group:** `backendLayout`. Reason: an incident is traced by following one id through every call, and a log of sentences cannot be filtered or counted. **In every repo:** no personal data in logs, ever, because a log is copied to more places and kept longer than the database it came from.
- Configuration comes from the environment through one validated config module; the rest of the code never reads `process.env`. **Group:** `backendLayout`. Reason: a missing variable then stops the service at start, with its name, and not on the first request that needs it.
- Secrets never enter the repo, the logs or a PR description. Reason: all three are read by others and kept for good, so a secret written there is leaked.
- Health and readiness endpoints; graceful shutdown that drains in-flight work. This holds where the host runs a long-lived process: a function the host starts for each request has neither to offer. Reason: without them the platform sends requests to an instance that is not ready, and every deploy cuts off the requests in flight.

## Tests

**Group:** `backendLayout`. **Reason:** each layer is tested the way that fits it: the business rules with no I/O, so they run in milliseconds, and the code that talks to a database against a real one, so a wrong query cannot pass. The parts marked as holding in every repo are not about the layout and belong to no group.

- Domain: unit tests with fakes for the injected dependencies; fast, no I/O. Reason: the business rules are where a bug costs most, and a test with no I/O is run on every save.
- Entry points: integration tests that hit the real route with a test database. Reason: a route's validation, its auth check and its error mapping exist only once the pieces are wired together. **In every repo:** one test per acceptance criterion plus the error cases from the contract, because the criteria and the contract are what the person approved, and one with no test is checked once, by hand, and never again.
- Data access: tested against a real database in CI, not mocked. Reason: a mocked database accepts a query the real one rejects. **In every repo:** a query that fails or returns the wrong rows against the real database is a wrong result however it was tested, and is raised as one whatever this group says (the reviewer's item 1), because the group covers how a service is laid out and tested and never what it does.

## The contract

**In every repo:** the contract is a human gate, and no group covers it. **Reason:** the person approved the contract and not the build, so a build that departs from it ships something nobody agreed to, and a gate an agent can open for itself is not a gate.

A contract PR is the agreed interface before build: schema migration, model types, API shapes with validation and error cases, auth rules, sensitive-data notes, rollback plan. The build must match it exactly. If the build finds the contract wrong, the issue goes back to `contract-review` with the proposed change; nobody edits an approved contract silently.
