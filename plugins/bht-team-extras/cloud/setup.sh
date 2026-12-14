#!/usr/bin/env bash
# Setup script for the Claude Code cloud environment (claude.ai/code -> Environments -> Setup script).
# Runs once per environment build and is cached when it finishes in about five minutes.
#
# The agents, skills and hooks come from the repo's own .claude/ folder (put there by the bht-team-extras
# plugin's installer or plugins/bht-team-extras/scripts/vendor-into-repo.sh), so nothing is cloned here.
# This script only installs the project's dependencies and the Playwright browser so the first turn is fast.
#
# Network secret (added after the environment exists): the Vercel protection bypass for *.vercel.app
#   as header x-vercel-protection-bypass.
# Network access: Custom, allowing registry.npmjs.org, *.githubusercontent.com,
#   *.vercel.app, api.vercel.com, *.neon.tech, *.clerk.accounts.dev, api.figma.com, www.figma.com,
#   playwright.azureedge.net, cdn.playwright.dev, fonts.googleapis.com, fonts.gstatic.com
#   (the last two: Next apps fetch Google Fonts through next/font at build time; without them
#   `next build` fails on "Failed to fetch <font> from Google Fonts")
set -u

# The package manager: the one the repo profile names (`packageManager`), else the one whose lockfile the
# repo commits. `none`, or no lockfile, installs nothing.
PM=""
if [ -f .claude/bht-profile.json ]; then
  PM=$(sed -n 's/.*"packageManager"[[:space:]]*:[[:space:]]*"\([a-z]*\)".*/\1/p' .claude/bht-profile.json | head -n 1)
fi
if [ -z "$PM" ]; then
  if [ -f pnpm-lock.yaml ]; then PM=pnpm
  elif [ -f package-lock.json ]; then PM=npm
  elif [ -f yarn.lock ]; then PM=yarn
  elif [ -f bun.lock ] || [ -f bun.lockb ]; then PM=bun
  fi
fi

# Project dependencies, from the committed lockfile. The repo is already cloned into the working directory.
case "$PM" in
  pnpm)
    corepack enable >/dev/null 2>&1 || npm install -g pnpm >/dev/null 2>&1 || true
    pnpm install --frozen-lockfile || echo "warning: pnpm install failed; the session still starts" >&2 ;;
  npm) npm ci || echo "warning: npm ci failed; the session still starts" >&2 ;;
  yarn)
    corepack enable >/dev/null 2>&1 || true
    yarn install --immutable 2>/dev/null || yarn install --frozen-lockfile || echo "warning: yarn install failed; the session still starts" >&2 ;;
  bun) bun install --frozen-lockfile || echo "warning: bun install failed; the session still starts" >&2 ;;
esac

# Playwright browser, cached with the environment. It runs the repo's own Playwright, the one the install
# above put in node_modules, never one a package runner would download (the e2e-runner's rule).
PLAYWRIGHT=""
for bin in node_modules/.bin/playwright apps/*/node_modules/.bin/playwright; do
  [ -x "$bin" ] && { PLAYWRIGHT=$bin; break; }
done
if [ -n "$PLAYWRIGHT" ]; then
  "$PLAYWRIGHT" install --with-deps chromium || echo "warning: playwright install failed" >&2
elif ls playwright.config.* apps/*/playwright.config.* >/dev/null 2>&1; then
  echo "warning: a Playwright config is here but no Playwright in node_modules/.bin or apps/*/node_modules/.bin; the browser was not installed" >&2
fi
exit 0
