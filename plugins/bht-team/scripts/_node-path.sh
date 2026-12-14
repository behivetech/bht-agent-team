#!/bin/sh
# Sourced by lint-on-write.sh before it runs the repo's lint command. The hook itself needs none of
# this: it is for the command, which in many repos is a Node program. A session started from a
# desktop app can have a short PATH, so the newest nvm node goes first when nothing else provides
# one (sorted by version, not by name: v8 sorts after v24 by name), and the usual install folders
# go last, where they win over nothing that is already on PATH.
if ! command -v node >/dev/null 2>&1 && [ -d "${HOME:-}/.nvm/versions/node" ]; then
  NVM_LATEST=$(ls -1 "$HOME/.nvm/versions/node" 2>/dev/null | sort -V 2>/dev/null | tail -n 1)
  if [ -n "$NVM_LATEST" ] && [ -x "$HOME/.nvm/versions/node/$NVM_LATEST/bin/node" ]; then
    PATH="$HOME/.nvm/versions/node/$NVM_LATEST/bin:$PATH"
  fi
fi
for extra in /opt/homebrew/bin /usr/local/bin "${HOME:-}/Library/pnpm" "${HOME:-}/.local/bin"; do
  case ":$PATH:" in *":$extra:"*) ;; *) PATH="$PATH:$extra" ;; esac
done
export PATH
