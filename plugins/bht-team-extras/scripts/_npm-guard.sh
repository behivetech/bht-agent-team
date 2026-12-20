# Sourced by npm-publish-batches.sh and npm-trust-all.sh: the checks before anything is published or trusted.
# It needs ROOT (the repo's folder) and HELPER (npm-workspace-packages.py) set. Not run on its own.
#
# guard_first: the branch the release goes from is `branches.production` in the profile on the REMOTE's
# default branch (the working tree's copy is a file anyone can edit), the checkout's HEAD must be that
# branch's tip as the remote has it, and the tree must be clean, untracked files included. It records the
# commit. guard_again, run before each publish, finds the same commit, the same clean tree and the same tip.
# Each sets GUARD_REASON and returns 1 when the answer is no.
export GIT_TERMINAL_PROMPT=0
# A GIT_DIR or GIT_WORK_TREE in the environment would point these checks at some other repository.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_NAMESPACE

# A clean tree: nothing changed or untracked (Claude Code's own worktrees folder aside).
guard_clean() {
  local dirty status
  # The exit code is checked first: a failed git status prints nothing, which would read as a clean tree.
  status=$(git -C "$ROOT" status --porcelain --untracked-files=all 2>/dev/null) || {
    GUARD_REASON="git status failed, so the working tree could not be checked"
    return 1
  }
  dirty=$(printf '%s\n' "$status" | grep -v '^?? \.claude/worktrees/' | grep -v '^$' || true)
  if [ -n "$dirty" ]; then
    GUARD_REASON="the working tree has uncommitted changes (git status lists them), and a release is published from a clean tree:
$(printf '%s\n' "$dirty" | head -5)"
    case "$dirty" in
      *"?? package-lock.json"*|*"?? yarn.lock"*|*"?? pnpm-lock.yaml"*|*"?? bun.lock"*|*"?? bun.lockb"*)
        GUARD_REASON="$GUARD_REASON
(An untracked lockfile is listed: this repo does not commit one, so add it to .gitignore, or commit it, before a release.)" ;;
    esac
    return 1
  fi
  return 0
}

# Fetch the production branch's tip from the remote into origin/<branch>.
guard_fetch_tip() {
  git -C "$ROOT" fetch --quiet origin "+refs/heads/$GUARD_PROD:refs/remotes/origin/$GUARD_PROD" 2>/dev/null || {
    GUARD_REASON="could not fetch $GUARD_PROD from origin, so its tip could not be checked"
    return 1
  }
  GUARD_TIP=$(git -C "$ROOT" rev-parse "refs/remotes/origin/$GUARD_PROD")
}

guard_first() {
  GUARD_REASON=""
  git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1 || { GUARD_REASON="this folder is not a git checkout, so its branch and tree cannot be checked"; return 1; }
  git -C "$ROOT" remote get-url origin >/dev/null 2>&1 || { GUARD_REASON="this checkout has no origin remote, so the production branch cannot be checked against it"; return 1; }
  local symref default profile
  symref=$(git -C "$ROOT" ls-remote --symref origin HEAD 2>/dev/null | sed -n 's#^ref: refs/heads/\(.*\)[[:space:]]HEAD$#\1#p' | head -1 || true)
  [ -n "$symref" ] || { GUARD_REASON="could not read the default branch of origin (git ls-remote failed), so the profile there could not be read"; return 1; }
  default="$symref"
  git -C "$ROOT" check-ref-format "refs/heads/$default" 2>/dev/null || { GUARD_REASON="origin's default branch has a name git does not accept"; return 1; }
  git -C "$ROOT" fetch --quiet origin "+refs/heads/$default:refs/remotes/origin/$default" 2>/dev/null || { GUARD_REASON="could not fetch $default from origin"; return 1; }
  profile=$(git -C "$ROOT" show "refs/remotes/origin/$default:.claude/bht-profile.json" 2>/dev/null || true)
  GUARD_PROD=$(printf '%s' "$profile" | python3 -I "$HELPER" production-branch)
  if [ -z "$GUARD_PROD" ]; then
    GUARD_REASON="the production branch is not known: set \`branches.production\` in .claude/bht-profile.json on origin/$default (the remote's default branch; the copy in your working tree is not trusted), and merge it"
    return 1
  fi
  case "$GUARD_PROD" in -*) GUARD_REASON="the production branch name '$GUARD_PROD' in the profile is not a branch name"; return 1 ;; esac
  git -C "$ROOT" check-ref-format "refs/heads/$GUARD_PROD" 2>/dev/null || { GUARD_REASON="the production branch name '$GUARD_PROD' in the profile is not a branch name"; return 1; }
  guard_fetch_tip || return 1
  GUARD_SHA=$(git -C "$ROOT" rev-parse HEAD)
  if [ "$GUARD_SHA" != "$GUARD_TIP" ]; then
    local branch
    branch=$(git -C "$ROOT" symbolic-ref --short -q HEAD || true)
    GUARD_REASON="this is ${branch:-a detached HEAD} at ${GUARD_SHA:0:9}, and a release is published from the tip of the production branch, $GUARD_PROD (\`branches.production\` in the profile on origin/$default), which is ${GUARD_TIP:0:9} on the remote: switch to it and pull"
    return 1
  fi
  guard_clean || return 1
  return 0
}

guard_again() {
  GUARD_REASON=""
  local now
  now=$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || true)
  if [ "$now" != "$GUARD_SHA" ]; then
    GUARD_REASON="HEAD moved from ${GUARD_SHA:0:9} to ${now:0:9} while the run was going"
    return 1
  fi
  guard_clean || return 1
  guard_fetch_tip || return 1
  if [ "$GUARD_TIP" != "$GUARD_SHA" ]; then
    GUARD_REASON="$GUARD_PROD on the remote moved from ${GUARD_SHA:0:9} to ${GUARD_TIP:0:9} while the run was going"
    return 1
  fi
  return 0
}

# What a script does with the answer of guard_first, once for both scripts: $1 is the past tense of what a real run
# does ("published"), $2 its verb ("publish"). A real run stops with the reason. A dry run says what a real run would
# refuse and stops with 0, before anything lists the packages: listing runs the package manager in this checkout,
# and that executes the checkout's own code (.pnpmfile.cjs, yarnPath, lifecycle scripts), which a checkout that
# fails these checks has not earned. Both scripts must call it before any package manager runs.
guard_or_stop() {
  guard_first && return 0
  if [ "$DRY" -eq 0 ]; then
    echo "Nothing was $1: $GUARD_REASON" >&2
    exit 1
  fi
  echo "Note: a real run would $2 nothing: $GUARD_REASON"
  echo "The package listing was skipped, because the package manager would run this checkout's own hooks (.pnpmfile.cjs, yarnPath, lifecycle scripts) and it failed the checks above."
  exit 0
}
