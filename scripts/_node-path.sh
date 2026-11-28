#!/usr/bin/env bash
# Sourced by the other scripts. Hooks run in a non-login shell, so node and the
# package managers may be missing from PATH. Put the newest nvm node first when
# nothing else provides one (sorted by version, not by name: v8 sorts after v24
# lexically).
if ! command -v node >/dev/null 2>&1 && [ -d "$HOME/.nvm/versions/node" ]; then
  NVM_LATEST=$(ls -1 "$HOME/.nvm/versions/node" 2>/dev/null | sort -V | tail -n 1)
  if [ -n "$NVM_LATEST" ] && [ -x "$HOME/.nvm/versions/node/$NVM_LATEST/bin/node" ]; then
    export PATH="$HOME/.nvm/versions/node/$NVM_LATEST/bin:$PATH"
  fi
fi
for extra in /opt/homebrew/bin /usr/local/bin "$HOME/Library/pnpm" "$HOME/.local/bin"; do
  case ":$PATH:" in *":$extra:"*) ;; *) export PATH="$PATH:$extra" ;; esac
done
