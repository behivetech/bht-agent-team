---
name: backend-architecture
description: "Backend rules for every BEhive Tech service: business-component folders with three layers and one-way dependencies, a functional core with an imperative shell, validation at the boundary from the approved contract, one error type, safe data access, and operational hygiene. Preloaded into backend and reviewer; load it for any API, data or auth work elsewhere."
user-invocable: false
---

# Backend architecture

Drawn from current Node.js practice (Yoni Goldberg's Node.js Best Practices, 2026 edition) and long-standing principles. Lint enforces the layering; this skill is the reasoning and the parts lint cannot see.

## Structure

- **Split by business component, then by layer.** `src/components/<component>/{entry-points,domain,data-access}/`. A component is a bounded area (orders, users, pages), not a technical one (controllers, models).
- **Three layers, one-way dependencies**, enforced by lint: entry points (HTTP routes, procedures, queue consumers, CLI) → domain (use cases, business rules, entities) → data access (repositories, clients). Nothing imports upward.
- **The domain never imports the web framework or a database client.** It gets what it needs passed in: repositories, clocks, id generators, mailers. This is dependency inversion; it makes the domain testable with plain objects.
- **Functional core, imperative shell.** Domain functions are pure where possible (input in, result out, no I/O); the entry point and data access layers do the I/O around them.
- Shared code across components goes in `src/libraries/`, versioned like a package; a component never reaches into another component's internals.

## Boundaries

- **Validate at the entry point, from the approved contract's types.** Nothing unvalidated crosses into the domain. Use the project's schema library; derive the TypeScript types from the schema, not the other way round.
- **One error type** (`AppError` with a code, a message safe to show, an HTTP status, and a cause) thrown anywhere, handled in one central handler at the entry point that maps it to the response and the log. Unknown errors become a 500 with no internals leaked.
- **Auth is checked at the entry point** against the contract's rules, before any domain call. Authorization decisions that depend on data (ownership) live in the domain and are tested.

## Data

- Parameterized queries only; never build SQL or a query object from string concatenation.
- **Reversible migrations**: every migration has a tested down path and the contract PR records the rollback plan.
- Transactions around every set of writes that must land together.
- **Idempotency keys** on any operation a client or a queue may retry.
- **Cursor pagination** for lists; offset pagination only for small, admin-only tables.
- Timeouts on every outbound call; retries with backoff only on operations that are safe to retry.
- Personal and health data: encrypted at rest where the platform allows, never in logs, never in URLs, never in error messages; a retention rule written in the contract. Follow pii-compliance always, and hipaa-compliance when the repo or issue names health data; the repo's compliance doc (`.claude/bht-compliance.md`) lists its personal fields, vendors and exceptions.

## Operations

- **Structured logs** (JSON) with a correlation id carried from the entry point through every call. Log events, not prose. **No personal data in logs**, ever.
- Configuration comes from the environment through one validated config module; the rest of the code never reads `process.env`.
- Secrets never enter the repo, the logs or a PR description.
- Health and readiness endpoints; graceful shutdown that drains in-flight work.

## Tests

- Domain: unit tests with fakes for the injected dependencies; fast, no I/O.
- Entry points: integration tests that hit the real route with a test database, one per acceptance criterion plus the error cases from the contract.
- Data access: tested against a real database in CI, not mocked.

## The contract

A contract PR is the agreed interface before build: schema migration, model types, API shapes with validation and error cases, auth rules, sensitive-data notes, rollback plan. The build must match it exactly. If the build finds the contract wrong, the issue goes back to `contract-review` with the proposed change; nobody edits an approved contract silently.
