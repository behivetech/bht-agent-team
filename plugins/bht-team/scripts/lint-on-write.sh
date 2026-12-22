#!/bin/sh
# PostToolUse on Edit|Write|MultiEdit. Runs the repo's own lint command on the file an agent just
# wrote and hands what it found back to Claude as a block reason, so the agent fixes it before it
# moves on.
#
# - It acts only on a file inside the session's own project, and only when that project is set up
#   for the team: $CLAUDE_PROJECT_DIR (set by Claude Code, never taken from the hook input) holds
#   .claude/bht-profile.json. With CLAUDE_PROJECT_DIR unset, or a file outside that folder (a name
#   that merely starts like it, /proj-evil for /proj, is outside), it does nothing and prints nothing.
#   The profile is read from that folder only, never from wherever the edited file happens to sit.
# - A file inside a nested checkout is skipped, not linted with the project's command. A folder
#   between the file and the project root (the root itself excluded) is a nested checkout when it
#   holds its own .claude/bht-profile.json OR its own .git (a folder or a file, so a clone, a
#   vendored repo and a linked worktree all count, profile or not). The nested profile was not
#   vouched for by this session, a linter would load the nested repo's own config, and the project's
#   command was written for the project's own files. Nothing in a nested profile is ever read.
# - The command is the profile's commands.lintFile, a command with {file} in it, read from the profile as it
#   stands on the BASE BRANCH as this repo has it fetched (no network call): the remote's default branch
#   (refs/remotes/origin/HEAD, else origin/main, else origin/master), or the branch that profile names in
#   branches.base. It runs only when the profile on disk (carriage returns aside) is that same text; a
#   branch that commits another command gets nothing run. With no remote, no fetched base branch or no
#   profile there, nothing runs, one line says why, and the edit goes through. What is left: whoever can
#   write the base branch, or the local origin/* refs (git update-ref), can still choose the command.
#   With no such key, or with "none", it does nothing.
# - The file path is untrusted. It reaches the command as one argument ("$1" in place of {file}),
#   so a space, a quote, a newline, $( ) or a leading dash in a name is part of the name and never
#   part of the command. The command itself is the project's own setting, as its other commands
#   are; that is the trust boundary. Claude Code's prompt before a write under .claude/ does not
#   cover a shell write or a folder outside the project, so the hook does not rely on it: a profile
#   anywhere but the project's own .claude/ is never read. Paths are compared as text (symlinks are
#   not followed), so a project folder spelled differently from the file path means no linting.
# - It fails open: when its own machinery breaks (no awk, input or a profile it cannot read, a
#   command that cannot start) it logs one line and lets the action through. A hook that can only
#   break must not stop the work.
#
# Needs a POSIX shell and awk. Reads stdin and the profile; changes no file itself.

case $0 in */*) HERE=${0%/*} ;; *) HERE=. ;; esac
HOOK=lint-on-write
BHT_ROOT=

BHT_INPUT=$(cat 2>/dev/null)

# One line, and only where the team is set up: in any other repo the hook stays silent.
give_up() {
  [ -f "${BHT_ROOT:-${CLAUDE_PROJECT_DIR:-$PWD}}/.claude/bht-profile.json" ] || exit 0
  printf '%s\n' "bht-team hook $HOOK: $1; the file was not linted" >&2
  exit 0
}

# The JSON reader and path helpers every hook shares live in _hook-lib.sh, which ships beside this
# script in the team's scripts folder. HERE is that folder, taken from the path this script was started
# with ($0) and never from the hook input, so the input cannot point the hook at another file.
[ -r "$HERE/_hook-lib.sh" ] || give_up "the helper file _hook-lib.sh is missing"
. "$HERE/_hook-lib.sh"

bht_json_get tool_input.file_path
case $? in
  0) FILE=$BHT_VALUE ;;
  3) exit 0 ;;
  *) give_up "could not read the file path from the hook input" ;;
esac
case $FILE in
  '') exit 0 ;;
  /*) ;;
  *)
    if bht_json_get cwd; then BASE=$BHT_VALUE; else BASE=$PWD; fi
    FILE=$BASE/$FILE
    ;;
esac
bht_normalize "$FILE" || exit 0
FILE=$BHT_PATH
[ "${#FILE}" -le "$BHT_PATH_MAX" ] || exit 0
[ -f "$FILE" ] || exit 0
# The trusted root: the session's project, from the environment Claude Code started the hook with.
[ -n "${CLAUDE_PROJECT_DIR:-}" ] || exit 0
bht_normalize "$CLAUDE_PROJECT_DIR" || exit 0
BHT_ROOT=$BHT_PATH
[ "$BHT_ROOT" != / ] || exit 0
[ -f "$BHT_ROOT/.claude/bht-profile.json" ] || exit 0
# Inside the project, and the match ends at a separator ("$BHT_ROOT"/ quoted, so no glob in the name).
case $FILE in
  "$BHT_ROOT"/*) ;;
  *) exit 0 ;;
esac
# A nested checkout (its own profile or its own .git, file or folder) is skipped. Only existence is asked.
bht_dir=${FILE%/*}
while [ "$bht_dir" != "$BHT_ROOT" ]; do
  [ -f "$bht_dir/.claude/bht-profile.json" ] && exit 0
  [ -e "$bht_dir/.git" ] && exit 0
  bht_dir=${bht_dir%/*}
done
# Installed and generated files are not the agent's to fix, and linting them only costs time. Only
# the part of the path below the repo is looked at, so a repo that itself sits in a folder named
# build is still linted.
case /${FILE#"$BHT_ROOT"/} in
  */node_modules/* | */dist/* | */build/* | */.next/* | */coverage/*) exit 0 ;;
esac

# The profile is lint config that runs outside the permission check, so it is trusted only as it stands on the
# base branch (merged there, and fetched here). Each refusal below logs its one line and runs nothing.
# A symlinked .claude folder or profile can point anywhere.
if [ -L "$BHT_ROOT/.claude" ] || [ -L "$BHT_ROOT/.claude/bht-profile.json" ]; then
  give_up ".claude or .claude/bht-profile.json is a symlink"
fi
# Without git there is no way to tell the base branch's profile from a rewritten one: fail closed for the
# command (the edit itself has already gone through).
command -v git >/dev/null 2>&1 || give_up "git is not available to check that .claude/bht-profile.json is the one on the base branch"
# Git's own redirecting variables are not the hook's to honour: where the repo is, which objects it reads,
# which replace refs apply, and config handed in through the environment.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR GIT_NAMESPACE GIT_CEILING_DIRECTORIES
unset GIT_REPLACE_REF_BASE GIT_NO_REPLACE_OBJECTS GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT
# Every git call here ignores refs/replace/*: `git replace` can make a profile's blob or the base branch's commit read as
# something else while the working tree looks clean.
bht_git() { git --no-replace-objects -C "$BHT_ROOT" "$@"; }
# The base branch, from what git has recorded locally (no network call, no fetch). The remote's default branch comes
# first (refs/remotes/origin/HEAD); with that ref absent or dangling, origin/main, then origin/master. A repo with no
# remote, or one that never fetched, has none of these: the command is not run (the edit has already gone through).
BASE_REF=
SYM=$(bht_git symbolic-ref --quiet refs/remotes/origin/HEAD 2>/dev/null)
case $SYM in refs/remotes/origin/?*) ;; *) SYM= ;; esac
for bht_ref in "$SYM" refs/remotes/origin/main refs/remotes/origin/master; do
  [ -n "$bht_ref" ] || continue
  if bht_git rev-parse --verify --quiet "$bht_ref" >/dev/null 2>&1; then BASE_REF=$bht_ref; break; fi
done
[ -n "$BASE_REF" ] || give_up "there is no fetched base branch (no origin/HEAD, origin/main or origin/master in this repo), so the lint command was not run"
# The profile on that branch, as the blob git holds. Carriage returns are dropped from both sides of the compare, so a
# checkout that turned the profile's line endings into CRLF (core.autocrlf on Windows) still matches. The path is from the
# project folder ("./" so a project below the repo's top works).
bht_base_profile() {
  BASE_BLOB=$(bht_git rev-parse --verify --quiet "$1:./.claude/bht-profile.json" 2>/dev/null) ||
    give_up ".claude/bht-profile.json is not on the base branch ${1#refs/remotes/}, so its command was not run"
  BASE_RAW=$(bht_git cat-file blob "$BASE_BLOB" 2>/dev/null) ||
    give_up "git could not read .claude/bht-profile.json on the base branch ${1#refs/remotes/}, so its command was not run"
}
bht_base_profile "$BASE_REF"
# A profile that names a different base branch (branches.base, the key the schema has for it) is read again from there.
BHT_INPUT=$BASE_RAW
bht_json_get branches.base
case $? in
  0) NAMED=$BHT_VALUE ;;
  3) NAMED= ;;
  *) give_up "could not read branches.base from the profile on the base branch" ;;
esac
if [ -n "$NAMED" ] && [ "refs/remotes/origin/$NAMED" != "$BASE_REF" ]; then
  case $NAMED in
    *[!A-Za-z0-9._/-]* | -* | */ | *..* | *//*) give_up "branches.base on the base branch is not a plain branch name" ;;
  esac
  bht_git rev-parse --verify --quiet "refs/remotes/origin/$NAMED" >/dev/null 2>&1 ||
    give_up "the base branch origin/$NAMED named in the profile is not fetched here"
  BASE_REF=refs/remotes/origin/$NAMED
  bht_base_profile "$BASE_REF"
fi
# The command runs only when the profile on disk is the one on the base branch.
BASE_TEXT=$(printf '%s' "$BASE_RAW" | tr -d '\r')
DISK_TEXT=$(tr -d '\r' <"$BHT_ROOT/.claude/bht-profile.json" 2>/dev/null) ||
  give_up "could not read .claude/bht-profile.json, so its command was not run"
[ "$BASE_TEXT" = "$DISK_TEXT" ] ||
  give_up ".claude/bht-profile.json differs from the base branch ${BASE_REF#refs/remotes/} (a new or changed lint command takes effect once it is merged there and fetched), so its command was not run"

# The lint command, read from the base branch's profile (the very blob just compared) with the same reader as the hook input.
BHT_INPUT=$BASE_RAW
bht_json_get commands.lintFile
case $? in
  0) COMMAND=$BHT_VALUE ;;
  3) exit 0 ;;
  *) give_up "could not read commands.lintFile from .claude/bht-profile.json" ;;
esac
[ "$COMMAND" = none ] && exit 0
# What the schema asks of the value: {file} in it, and no double quote, backslash or control
# character. A value outside that is not run.
TOKEN='{file}'
case $COMMAND in
  *'"'* | *\\* | *[[:cntrl:]]*) give_up "commands.lintFile holds a double quote, a backslash or a control character" ;;
  *"$TOKEN"*) ;;
  *) give_up "commands.lintFile has no {file} in it" ;;
esac

# {file} becomes "$1". Where the profile wrote it inside single quotes, the quotes are closed around
# it first, so that it is still the argument and not the five characters.
SCRIPT=
REST=$COMMAND
while :; do
  case $REST in
    *"$TOKEN"*)
      SCRIPT=$SCRIPT${REST%%"$TOKEN"*}
      REST=${REST#*"$TOKEN"}
      QUOTES=$SCRIPT
      INSIDE=0
      while :; do
        case $QUOTES in
          *\'*) QUOTES=${QUOTES#*\'}; INSIDE=$((1 - INSIDE)) ;;
          *) break ;;
        esac
      done
      if [ "$INSIDE" = 1 ]; then SCRIPT=$SCRIPT\'\"\$1\"\'; else SCRIPT=$SCRIPT\"\$1\"; fi
      ;;
    *)
      SCRIPT=$SCRIPT$REST
      break
      ;;
  esac
done

# Run from the repo's root folder, where its commands are typed. A session started from a desktop
# app can have a short PATH, so the usual places are added first, for the command alone. 125 is this
# hook's own "could not get there"; 126 and 127 are the shell's "cannot run" and "not found"; above
# 128 a signal ended it. What the command prints on either stream is its report. What a shell adds
# when a command is killed (dash prints "Killed") is dropped, so a broken run stays one line: the
# closing exit keeps this subshell, whose stderr is closed, the one that waits for the command.
OUTPUT=$(
  exec 2>/dev/null
  [ -r "$HERE/_node-path.sh" ] && . "$HERE/_node-path.sh"
  CDPATH='' cd -- "$BHT_ROOT" 2>/dev/null || exit 125
  sh -c "$SCRIPT" bht-lint "$FILE" 2>&1 </dev/null
  exit "$?"
)
STATUS=$?
[ "$STATUS" -eq 0 ] && exit 0
if [ "$STATUS" -ge 125 ]; then
  give_up "the lint command could not run (exit $STATUS)"
fi

REASON=$(printf '%s' "$OUTPUT" | LC_ALL=C awk -v max=6000 "$BHT_AWK_LIB$BHT_AWK_ESCAPE" 2>/dev/null) || give_up "could not pass on what the lint command printed"
[ -n "$REASON" ] || REASON="(the lint command printed nothing and ended with exit $STATUS)"
printf '%s\n' "{\"decision\":\"block\",\"reason\":\"Lint failed on the file you just wrote. Fix these before moving on. Do not add a disable comment without a written reason, and never edit the lint configuration. If what follows shows that the linter itself could not run (a configuration or install problem, not a problem in this file), say so to the person and carry on.\\n$REASON\"}"
exit 0
