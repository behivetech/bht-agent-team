#!/usr/bin/env bash
# PostToolUse on Bash. When the command was a test run and its output is long,
# replace what the model sees with the failure lines plus the summary. A green
# run collapses to its summary. Long passing logs are the single biggest waste
# of plan usage in an agent loop.
set -u
exec python3 -I "$(dirname "$0")/filter-test-output.py"
