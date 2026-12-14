#!/usr/bin/env bash
# The reviewer's once-per-PR second opinion from OpenAI Codex. Runs only when the profile on the
# pull request's base branch names it (`"secondOpinion": { "tool": "codex" }`): naming the tool is
# the permission to send it the diff, so `none`, no key, no profile and a profile in the old format
# all skip. With health data it also needs the agreement (BAA) recorded in the tool's row of the
# compliance doc on the base branch. Then it checks the Codex usage budget, strips lockfiles, build
# output and sensitive paths from the diff, refuses to send a diff that holds a secret-looking
# string, runs `codex exec` read-only, and prints a status line, a budget line and the findings as
# JSON. Codex runs without the user's config, so it never sees their MCP servers, plugins or hooks.
#
# Usage: codex-review.sh <pr> [--repo owner/name] [--risk high|normal] [--phi]
#        codex-review.sh --budget   (the usage budget and tier as JSON, nothing sent)
# Exit: 0 ran, 3 skipped (the first line says why), 2 bad arguments.
# Tuning (environment): CODEX_BIN, CODEX_TIMEOUT (s, default 540), CODEX_MAX_DIFF_BYTES,
#   CODEX_LEAN_5H / CODEX_SKIP_5H (default 70 / 90), CODEX_LEAN_WEEKLY / CODEX_SKIP_WEEKLY
#   (default 60 / 85), CODEX_STALE_HOURS (default 24: an older snapshot caps the tier at lean),
#   CODEX_PHI_ALLOWED=1 on a computer whose Codex account the BAA covers (health data only; the
#   compliance doc's row is needed as well).
set -u
exec python3 -I "$(dirname "$0")/codex-review.py" "$@"
