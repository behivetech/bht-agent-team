#!/usr/bin/env bash
# Setup script for the Claude Code cloud environment (claude.ai/code -> Environments -> Setup script).
# Runs once per environment build and is cached when it finishes in about five minutes.
#
# The agents, skills and hooks come from the repo's own .claude/ folder (put there by
# bht-agent-team/scripts/vendor-into-repo.sh), so nothing is cloned here. This script only
# installs the project's dependencies and the Playwright browser so the first turn is fast.
#
# Network secret (added after the environment exists): the Vercel protection bypass for *.vercel.app
#   as header x-vercel-protection-bypass.
# Network access: Custom, allowing registry.npmjs.org, *.githubusercontent.com,
#   *.vercel.app, api.vercel.com, *.neon.tech, *.clerk.accounts.dev, api.figma.com, www.figma.com,
#   playwright.azureedge.net, cdn.playwright.dev, fonts.googleapis.com, fonts.gstatic.com
#   (the last two: Next apps fetch Google Fonts through next/font at build time; without them
#   `next build` fails on "Failed to fetch <font> from Google Fonts")
set -u

# Project dependencies. The repo is already cloned into the working directory.
if [ -f pnpm-lock.yaml ]; then
  corepack enable >/dev/null 2>&1 || npm install -g pnpm >/dev/null 2>&1 || true
  pnpm install --frozen-lockfile || echo "warning: pnpm install failed; the session still starts" >&2
elif [ -f package-lock.json ]; then
  npm ci || true
fi

# Playwright browser, cached with the environment.
if ls apps/*/playwright.config.* >/dev/null 2>&1 || grep -q '"@playwright/test"' package.json 2>/dev/null; then
  npx --yes playwright install --with-deps chromium || echo "warning: playwright install failed" >&2
fi
exit 0
