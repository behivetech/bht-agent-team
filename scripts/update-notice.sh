#!/usr/bin/env bash
# SessionStart hook (startup): once a day, one line when a newer release of the agent team exists.
# It never updates anything, and stays silent offline, in cloud sessions and CI, and when
# BHT_TEAM_NO_UPDATE_NOTICE=1 is set. The logic and its rules are in update-notice.py.
set -u
command -v python3 >/dev/null 2>&1 || exit 0
exec python3 -I "$(dirname "$0")/update-notice.py"
