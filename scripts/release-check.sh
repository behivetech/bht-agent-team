#!/bin/sh
# Run the tests the way the release workflow's runner will, before a release tag is pushed.
# The runner is Linux with CI=true and GITHUB_ACTIONS=true set and the temp folder at /tmp. Two failures
# of the first release (#40, #42) showed only there, so run this once on the commit to be tagged.
# It runs the same `npm run test:all` the workflow does and changes nothing.
#
# Usage: npm run test:release        (or: sh scripts/release-check.sh)
set -eu
cd "$(dirname "$0")/.."
echo "Running the tests as the release runner will: CI=true GITHUB_ACTIONS=true TMPDIR=/tmp"
CI=true GITHUB_ACTIONS=true TMPDIR=/tmp npm run test:all
echo "Release check passed on $(git rev-parse --short HEAD 2>/dev/null || echo "this folder")."
