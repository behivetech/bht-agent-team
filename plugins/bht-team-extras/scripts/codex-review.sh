#!/usr/bin/env bash
# The reviewer's once-per-PR second opinion. Runs only when the profile on the repo's base branch
# (read from its default branch, never from the pull request) names a tool in `secondOpinion`: `codex`
# (OpenAI Codex, on the computer or in a Docker container), `command` (a program the repo names) or,
# with --scan, the guards for `copilot`. Naming the tool is the permission to send it the diff, so `none`,
# no key, no profile and a profile in the old format all skip. With health data it also needs the
# agreement (BAA) recorded in the tool's row of the compliance doc on the base branch. Then it strips
# lockfiles, build output and sensitive paths from the diff, refuses to send a diff that holds a
# secret-looking string, runs the tool, and prints a status line and the findings as JSON (Codex also a
# budget line). Codex runs without the user's config, so it never sees their MCP servers, plugins or hooks.
#
# Usage: codex-review.sh <pr> [--repo owner/name] [--risk high|normal] [--phi] [--scan]
#        codex-review.sh --budget          (the usage budget and tier as JSON, nothing sent)
#        codex-review.sh --build-image     (builds the Codex container image; prints the command first)
#        codex-review.sh --print-dockerfile
#   --scan runs only the guards, for the tools that read the pull request on GitHub (Copilot, the Codex App).
#   The profile also names a Docker container for Codex (`secondOpinion.container`) or a command to run
#   (`secondOpinion.command`); the first line is then CODEX:, COMMAND: or, with --scan, COPILOT:.
# Limits worth knowing: the check that a named command's own arguments name no file of the repo or the export
#   is a heuristic (it misses a path the program builds or looks up itself); the owner's allowing of the exact
#   command is the control that holds. In the output check only the sign-in fragment test is robust: the
#   long-encoded-run test can be dodged by spacing a run.
#   Codex without the container: On macOS a command can still ask the system for the environment that other
#   programs of your account were started with, your session's included, and no setting here stops that. If your
#   session holds tokens, use the container.
# Exit: 0 ran, 3 skipped (the first line says why), 2 bad arguments.
# Tuning (environment): CODEX_BIN, CODEX_TIMEOUT (s, default 540; at most 440 in the container),
#   SECOND_OPINION_TIMEOUT (s, a command's limit, default 540), CODEX_MAX_DIFF_BYTES,
#   CODEX_MAX_TREE_BYTES (default 20000000), CODEX_LEAN_5H / CODEX_SKIP_5H (default 70 / 90),
#   CODEX_LEAN_WEEKLY / CODEX_SKIP_WEEKLY (default 60 / 85), CODEX_STALE_HOURS (default 24: an older
#   snapshot caps the tier at lean), CODEX_PHI_ALLOWED=1 on a computer whose Codex account the BAA
#   covers (health data only; the compliance doc's row is needed as well).
# Your own environment only, never a repo file: SECOND_OPINION_COMMAND_ALLOWED (`<owner>/<repo>=<sha256 of
#   the command list as compact JSON (no spaces)>`, comma-separated for several; the first skip prints the value),
#   SECOND_OPINION_COMMAND_ENV (names of extra variables the command may see), SECOND_OPINION_CODEX_ENV (the same for
#   Codex on this computer; never GH_TOKEN or GITHUB_TOKEN), BHT_CLI_ALLOWED_REPOS
#   (repos other than this checkout's own that --repo may name).
set -u
exec python3 -I "$(dirname "$0")/codex-review.py" "$@"
