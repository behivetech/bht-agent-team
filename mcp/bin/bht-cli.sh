#!/usr/bin/env bash
# Start the bht-cli MCP server. Finds a node even when the session's PATH is bare (the failure
# that kept other MCP servers from starting), prefers the node on PATH and else the newest
# usable one, and passes proxy settings
# through to node's fetch so the server works behind the cloud sessions' proxy.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$PATH:/usr/local/bin:/opt/homebrew/bin:/usr/local/opt/gh/bin:/usr/bin:/bin"
# The bundle targets Node 18. Behind a proxy (HTTPS_PROXY/HTTP_PROXY set) node's fetch honours it
# only through NODE_USE_ENV_PROXY, which exists in 22.21+ and 24.0+ but in no 23.x release; an
# older node would launch and then fail on every GitHub call, so it is refused instead.
MIN_NODE="18.0.0"
PROXY_SET=""
[ -n "${HTTPS_PROXY:-}${HTTP_PROXY:-}${https_proxy:-}${http_proxy:-}" ] && PROXY_SET=1
newest() { printf '%s\n' "$@" | sort -V | tail -n1; }
at_least() { [ "$(newest "$2" "$1")" = "$1" ]; }
usable() {
  at_least "$1" "$MIN_NODE" || return 1
  [ -z "$PROXY_SET" ] && return 0
  case "$1" in
    23.*) return 1 ;;
    22.*) at_least "$1" "22.21.0" ;;
    *) at_least "$1" "24.0.0" ;;
  esac
}

NODE=""
SEEN=""
# 1. The node on PATH, when it qualifies: one process, no scan.
ON_PATH="$(command -v node || true)"
if [ -n "$ON_PATH" ]; then
  V="$("$ON_PATH" -p 'process.versions.node' 2>/dev/null || true)"
  SEEN="$V"
  [ -n "$V" ] && usable "$V" && NODE="$ON_PATH"
fi
# 2. nvm, newest first: the version is in the directory name, so no node runs while choosing.
if [ -z "$NODE" ] && [ -d "$HOME/.nvm/versions/node" ]; then
  for V in $(cd "$HOME/.nvm/versions/node" && ls -d v*/ 2>/dev/null | tr -d '/' | sed 's/^v//' | sort -rV); do
    SEEN="${SEEN:-$V}"
    if usable "$V" && [ -x "$HOME/.nvm/versions/node/v$V/bin/node" ]; then
      NODE="$HOME/.nvm/versions/node/v$V/bin/node"
      break
    fi
  done
fi
# 3. Volta.
if [ -z "$NODE" ] && [ -x "$HOME/.volta/bin/node" ]; then
  V="$("$HOME/.volta/bin/node" -p 'process.versions.node' 2>/dev/null || true)"
  SEEN="${SEEN:-$V}"
  [ -n "$V" ] && usable "$V" && NODE="$HOME/.volta/bin/node"
fi
# 4. pnpm's global runtime (`pnpm runtime set node <v> -g`): $PNPM_HOME, else its Linux and macOS defaults.
if [ -z "$NODE" ]; then
  for P in "${PNPM_HOME:-}" "$HOME/.local/share/pnpm" "$HOME/Library/pnpm"; do
    [ -n "$P" ] && [ -x "$P/bin/node" ] || continue
    V="$("$P/bin/node" -p 'process.versions.node' 2>/dev/null || true)"
    SEEN="${SEEN:-$V}"
    if [ -n "$V" ] && usable "$V"; then
      NODE="$P/bin/node"
      break
    fi
  done
fi
if [ -z "$NODE" ]; then
  if [ -n "$PROXY_SET" ]; then
    echo "bht-cli: a proxy is set, so node 22.21+ or 24+ is needed (found: ${SEEN:-none}); 23.x cannot honour it" >&2
  else
    echo "bht-cli: no node $MIN_NODE or newer on PATH, in ~/.nvm, ~/.volta or pnpm's runtime" >&2
  fi
  exit 1
fi
export PATH="$(dirname "$NODE"):$PATH"
export NODE_USE_ENV_PROXY="${NODE_USE_ENV_PROXY:-1}"
if [ -z "${NODE_EXTRA_CA_CERTS:-}" ] && [ -n "${SSL_CERT_FILE:-}" ]; then
  export NODE_EXTRA_CA_CERTS="$SSL_CERT_FILE"
fi
# A vendored copy carries the bundle as bundle/index.js, because most repos gitignore dist/.
BUNDLE="$HERE/bundle/index.js"; [ -f "$BUNDLE" ] || BUNDLE="$HERE/dist/index.js"
exec "$NODE" "$BUNDLE"
