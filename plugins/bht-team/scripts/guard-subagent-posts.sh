#!/bin/sh
# PreToolUse on Bash, on Edit and Write, and on the GitHub tools of an MCP server. It catches a subagent
# that passes a gate by mistake or by drift, and nothing more. It is a guard-rail against mistakes, and
# not a security boundary: it reads the plain forms of a command and does not see through a disguised one.
# A command that is hidden (built at run time, run from a script, piped in, quoted or encoded to look
# different) is not caught here. The audit after each builder and the rule that only a verdict the main
# session posted counts (work-issue, "Counting a verdict") are what catch it.
#
# - It acts only inside a subagent. Claude Code puts `agent_id` and `agent_type` in a hook's input when
#   the call comes from a subagent and leaves both out in the main session (docs/hooks.md). The main
#   session is never touched, and no profile is needed.
# - For EVERY subagent it refuses, when the command starts with `gh` (or curl or wget to the GitHub API):
#   a pull request review (the `gh` form, the reviews endpoint, a review mutation); a comment or an API
#   write carrying a verdict marker (`bht-reviewer head=`, `qa-report`); a write of a gate label
#   (design-approved, contract-approved) or a QA label (qa-passed, qa-failed); and the tools that post a review.
# - For a builder (backend, frontend) it also refuses every `gh` command that writes, every write to the API
#   and every GitHub tool that is not a read.
# - The command is matched as text. It is cut at `;`, `&`, `|`, parentheses and backticks only to find where a command starts:
#   one that starts with `gh`, `curl` or `wget` (the name read without quotes, a backslash or a path). The call is then read to
#   the end of its logical command, through `$(...)` and backticks, so an argument that runs another command does not hide
#   the host or a write flag. Once such a call writes, the verdict marker and the gate labels are looked for in the WHOLE
#   command text. Words that only mention `gh` (a commit message, a test name, `echo`, `grep`) are not at the start of a
#   command and pass.
# - A repo whose profile names a tracker other than `github` is guarded the same way at that tracker's host. The adapter is
#   read as seams rule 7 says, with local read-only git and full ref names: `branches.base` from the profile at origin/HEAD,
#   then `tracker` and `.claude/bht-adapters/tracker-<name>.md` from origin/<base>; never the working tree, which can only add
#   refusals. The hosts are every https URL in the adapter, and the token is the variable the `Credentials` line names (in
#   backticks, or after the word variable) and the file it names. For any subagent the guard refuses a command that holds the
#   variable as a word, the file by name, or that dumps the environment; a write to the tracker's host with a gate or a
#   verdict marker in it; and any command that moves a remote-tracking ref (it would forge what the guard reads). A builder's
#   `curl` or `wget` write to the host, or to an address the guard cannot find, is refused. When anything is unreadable (no
#   origin/HEAD, no git, a malformed or repeated key, an adapter with no host or no variable) and the working tree names a
#   tracker, a builder's `curl` or `wget` write to any host but the machine's own (compared as the parsed host) is refused
#   instead. A tracker reached through an MCP server of its own, a CLI program, or a call built at run time is not seen by
#   this guard: the audit after each builder is the check.
# - It fails closed for a subagent when it cannot read the input; for the main session it never blocks.
#
# Needs a POSIX shell, awk and tr. Reads stdin; writes nothing but the reason.

LC_ALL=C
export LC_ALL

case $0 in */*) HERE=${0%/*} ;; *) HERE=. ;; esac
PREFIX='Blocked by the bht-team subagent guard:'

block() {
  printf '%s\n' "$PREFIX $1" >&2
  exit 2
}

BHT_INPUT=$(cat 2>/dev/null)

# The main session has no agent_id. This one test keeps its cost near nothing; a command that merely
# quotes the word goes on to the exact test below.
case $BHT_INPUT in
  *'"agent_id"'*) ;;
  *) exit 0 ;;
esac

REASON_REVIEW='a subagent does not post a review or a verdict. Return the review text to the main session: it posts the review itself and keeps its id, and a review it did not post itself is not a verdict the flow counts (work-issue, "The closing review").'
REASON_VERDICT='a subagent does not post a comment that carries a verdict marker (bht-reviewer head=, qa-report). Return the text to the main session, which posts it (work-issue, "The closing review").'
REASON_GATE='a subagent never adds or removes a gate label (design-approved, contract-approved) or a QA verdict label (qa-passed, qa-failed). The owner opens a gate; the main session sets a QA verdict from the report you return. Ask the owner.'
REASON_TRACKER='a builder (backend, frontend) writes nothing to the team'"'"'s tracker either, and a subagent never sends a gate status or a verdict marker there: no issue, comment, label or status change over HTTP. Return what you would post; the main session posts it (work-issue, "Launch the agent"). Where the tracker'"'"'s adapter could not be read, a builder'"'"'s HTTP write to any host but this machine'"'"'s is refused.'
REASON_TOKEN='a subagent does not read the tracker'"'"'s token: not its variable named in the adapter, not its credentials file, not the environment as a whole. The main session makes every call that needs it.'
REASON_REFS='a subagent does not move a remote-tracking ref (refs/remotes, origin/HEAD, packed-refs, replace refs): the guard reads the team'"'"'s adapter from the base branch as the clone fetched it. Run a plain fetch, or ask the owner.'
REASON_SELFEDIT='a builder does not edit the files that run or wire this guard (guard-subagent-posts.sh, _hook-lib.sh, run-hook.sh, hooks.json) or a Claude Code settings file. Ask the owner.'
REASON_BUILDER='a builder (backend, frontend) posts nothing on GitHub in any mode: no comment, review, label, issue or pull request change, and no edit of an issue or pull request body. Return what you would post; the main session posts it from what you return (work-issue, "Launch the agent").'

[ -r "$HERE/_hook-lib.sh" ] || block 'its helper file _hook-lib.sh is missing, so it cannot read this subagent'"'"'s tool call and blocks to be safe.'
. "$HERE/_hook-lib.sh"

UNREADABLE='it could not read this subagent'"'"'s tool call, so it blocks to be safe.'

bht_json_get agent_id
case $? in
  0) ;;
  3) exit 0 ;;
  *) block "$UNREADABLE" ;;
esac

# A builder is backend or frontend, with or without the plugin's name before it. An agent type that
# is missing or unreadable is treated as a builder: the strict reading is the safe one.
# The name is read without case, without any `plugin:` prefix and without the `bht-` prefix the
# installer's copy of an agent carries (`bht-backend`), so each spelling of the two builders is one.
BUILDER=1
if bht_json_get agent_type; then
  TYPE=$(printf '%s' "$BHT_VALUE" | tr 'A-Z' 'a-z')
  TYPE=${TYPE##*:}
  TYPE=${TYPE#bht-}
  case $TYPE in
    backend | frontend) BUILDER=1 ;;
    '') BUILDER=1 ;;
    *) BUILDER=0 ;;
  esac
fi

# A subagent's one tool call this large is a file dumped through the shell, which the Write tool is for.
[ "${#BHT_INPUT}" -le 250000 ] || block 'this tool call is too large for the guard to judge within its time limit, and a guard that times out lets the call through, so it blocks. Write a file with the Write tool, not through the shell.'

bht_json_get tool_name || block "$UNREADABLE"
TOOL=$BHT_VALUE

# --- a file edit: a builder may not switch the guard off -------------------------------------------------
case $TOOL in
  Edit | Write | MultiEdit | NotebookEdit)
    [ "$BUILDER" = 1 ] || exit 0
    bht_json_get tool_input.file_path || bht_json_get tool_input.notebook_path || exit 0
    FILE=$BHT_VALUE
    LFILE=$(printf '%s' "$FILE" | tr 'A-Z' 'a-z')
    FBASE=${LFILE##*/}
    case $FBASE in
      guard-subagent-posts.sh | _hook-lib.sh | run-hook.sh) block "$REASON_SELFEDIT" ;;
    esac
    case $LFILE in
      */hooks/hooks.json | hooks/hooks.json) block "$REASON_SELFEDIT" ;;
      */.claude/settings.json | */.claude/settings.local.json | .claude/settings.json | .claude/settings.local.json) block "$REASON_SELFEDIT" ;;
      */.claude/bht/* | .claude/bht/* | */.claude/hooks/* | .claude/hooks/*) block "$REASON_SELFEDIT" ;;
    esac
    exit 0
    ;;
esac

# --- a GitHub tool of an MCP server -----------------------------------------------------------------
# The server and the tool are read without case. A builder's tools on a server whose name holds github
# or bht-cli are an allowlist of reads: any other tool there is refused, so a tool the list below never
# heard of (an older or a newer write tool, a label or a workflow tool) is refused too.
case $TOOL in
  mcp__*)
    REST=${TOOL#mcp__}
    SERVER=$(printf '%s' "${REST%%__*}" | tr 'A-Z' 'a-z')
    NAME=$(printf '%s' "${TOOL##*__}" | tr 'A-Z' 'a-z')
    case $NAME in
      post_review | pull_request_review_write | add_comment_to_pending_review | create_pending_pull_request_review | submit_pending_pull_request_review | \
        create_pull_request_review | submit_pull_request_review)
        block "$REASON_REVIEW"
        ;;
    esac
    if [ "$BUILDER" = 1 ]; then
      case $SERVER in
        *github* | *bht-cli*)
          case $NAME in
            get_* | list_* | search_* | issue_read | pull_request_read | pr_context | pr_diff | pr_alerts | thread_read | issue_list | github_get | repo_profile | codex_budget) ;;
            *) block "$REASON_BUILDER" ;;
          esac
          ;;
      esac
    fi
    LOW=$(printf '%s' "$BHT_INPUT" | tr 'A-Z' 'a-z')
    case $NAME in
      issue_comment | add_issue_comment | add_reply_to_pull_request_comment | update_issue_comment | create_issue_comment)
        case $LOW in
          *'bht-reviewer head='* | *'qa-report'*) block "$REASON_VERDICT" ;;
        esac
        ;;
      issue_labels | issue_write | update_issue_status | update_pull_request | project_set_field | add_labels | add_label | set_labels | create_issue | update_issue)
        case $LOW in
          *design-approved* | *contract-approved* | *qa-passed* | *qa-failed*) block "$REASON_GATE" ;;
        esac
        ;;
    esac
    exit 0
    ;;
  Bash) ;;
  *) exit 0 ;;
esac

# --- a shell command ----------------------------------------------------------------------------------
bht_json_get tool_input.command
case $? in
  0) ;;
  3) exit 0 ;;
  *) block "$UNREADABLE" ;;
esac

# The team's tracker, when it is not GitHub. The adapter is read from the base branch as the clone fetched it, with local
# read-only git, never from the working tree (seams, rule 7): `branches.base` from the profile at origin/HEAD, then `tracker`
# and the adapter file from origin/<base>. The reads use full ref names (refs/remotes/origin/...), which no local branch or tag
# can shadow. The working tree can only add refusals: a repo whose working-tree profile names a tracker other than `github`
# is guarded even when the base branch cannot be read, and then the strict reading below applies (TRK_FB).
#   TRK_ACT   1 when the repo is guarded for a tracker that is not GitHub
#   TRK_HOSTS lower-case hosts of every https URL in the adapter       TRK_VARS the token variable names (lower case)
#   TRK_FILES lower-case file names of the credentials file(s)         TRK_FB   1 when the adapter could not be read or understood
TRK_ACT=0
TRK_HOSTS=
TRK_VARS=
TRK_FILES=
TRK_FB=0
bht_jget() {
  bht_keep=$BHT_INPUT
  BHT_INPUT=$1
  bht_json_get "$2"
  bht_jrc=$?
  BHT_INPUT=$bht_keep
  return "$bht_jrc"
}
bht_tracker_read() {
  bht_project_dir
  # Local, read-only git: no lazy fetch from a remote, no replace refs, and a bare repository is never entered.
  bht_git() { GIT_NO_LAZY_FETCH=1 git --no-replace-objects -c safe.bareRepository=explicit -C "$BHT_PROJECT" "$@"; }
  bht_wtn=
  if [ -r "$BHT_PROJECT/.claude/bht-profile.json" ]; then
    bht_wt=$(cat "$BHT_PROJECT/.claude/bht-profile.json" 2>/dev/null)
    if bht_jget "$bht_wt" tracker; then
      case $BHT_VALUE in github | '') ;; *) bht_wtn=$BHT_VALUE; TRK_ACT=1 ;; esac
    fi
  fi
  bht_bad=0
  bht_name=
  bht_prof=$(bht_git show refs/remotes/origin/HEAD:.claude/bht-profile.json 2>/dev/null) || bht_bad=1
  [ -n "$bht_prof" ] || bht_bad=1
  bht_base=
  if [ "$bht_bad" = 0 ]; then
    bht_jget "$bht_prof" branches.base
    case $? in
      0) bht_base=$BHT_VALUE ;;
      3) ;;
      *) bht_bad=1 ;;
    esac
  fi
  if [ "$bht_bad" = 0 ] && [ -n "$bht_base" ]; then
    case $bht_base in
      *[!A-Za-z0-9._/-]* | -* | *..* | */ | //* | /*) bht_bad=1 ;;
      *) bht_prof=$(bht_git show "refs/remotes/origin/$bht_base:.claude/bht-profile.json" 2>/dev/null) || bht_bad=1; [ -n "$bht_prof" ] || bht_bad=1 ;;
    esac
  fi
  if [ "$bht_bad" = 0 ]; then
    bht_jget "$bht_prof" tracker
    case $? in
      0) bht_name=$BHT_VALUE ;;
      3) ;;
      *) bht_bad=1 ;;
    esac
  fi
  # Anything unread, with a working tree that names a tracker: the strict reading.
  if [ "$bht_bad" = 1 ]; then
    [ "$TRK_ACT" = 0 ] || TRK_FB=1
    return 0
  fi
  case $bht_name in
    github | '')
      [ "$TRK_ACT" = 0 ] || TRK_FB=1
      return 0
      ;;
  esac
  TRK_ACT=1
  [ -z "$bht_wtn" ] || [ "$bht_wtn" = "$bht_name" ] || TRK_FB=1
  case $bht_name in *[!a-z0-9-]* | -*) TRK_FB=1; return 0 ;; esac
  if [ -n "$bht_base" ]; then bht_ref=refs/remotes/origin/$bht_base; else bht_ref=refs/remotes/origin/HEAD; fi
  bht_adapter=$(bht_git show "$bht_ref:.claude/bht-adapters/tracker-$bht_name.md" 2>/dev/null) || { TRK_FB=1; return 0; }
  TRK_HOSTS=$(printf '%s\n' "$bht_adapter" | tr 'A-Z' 'a-z' | awk '{ t = $0; while (match(t, /https?:\/\/[a-z0-9][a-z0-9._-]*/)) { h = substr(t, RSTART, RLENGTH); sub(/^https?:\/\//, "", h); sub(/[.-]+$/, "", h); print h; t = substr(t, RSTART + RLENGTH) } }' | sort -u | tr '\n' ' ')
  bht_cred=$(printf '%s\n' "$bht_adapter" | awk '
    BEGIN { found = 0 }
    found == 0 && tolower($0) ~ /^[-* ]*credentials[:*]/ { found = 1; line = $0; vars = ""
      # a name in backticks, a word after "variable", else the first run of capitals; a file is a word that starts with ~/ or $HOME/
      n = split(line, bt, "`")
      for (i = 2; i <= n; i += 2) if (bt[i] ~ /^[A-Za-z_][A-Za-z0-9_][A-Za-z0-9_][A-Za-z0-9_]+$/) vars = vars " " tolower(bt[i])
      n = split(line, w, " ")
      for (i = 1; i <= n; i++) {
        x = w[i]; gsub(/[`"(),;:.]+$/, "", x); gsub(/^[`"(]+/, "", x)
        if (tolower(x) ~ /^variables?$/ && i < n) { y = w[i + 1]; gsub(/[`"(),;:.]+$/, "", y); gsub(/^[`"(]+/, "", y); if (y ~ /^[A-Za-z_][A-Za-z0-9_][A-Za-z0-9_][A-Za-z0-9_]+$/) vars = vars " " tolower(y) }
        if (x ~ /^(~|\$HOME|\$\{HOME\})\// || x ~ /^\/[A-Za-z0-9._-]+\//) { m = split(x, pp, "/"); if (length(pp[m]) >= 4) files = files " " tolower(pp[m]) }
      }
      if (vars == "" && match(line, /[A-Z][A-Z0-9_][A-Z0-9_][A-Z0-9_]+/)) vars = " " tolower(substr(line, RSTART, RLENGTH))
    }
    END { print vars "|" files }')
  TRK_VARS=${bht_cred%%|*}
  TRK_FILES=${bht_cred#*|}
  # A host or a variable that could not be found leaves a hole in the check: the strict reading instead.
  case $TRK_HOSTS in *[a-z0-9]*) ;; *) TRK_FB=1 ;; esac
  case $TRK_VARS in *[a-z0-9]*) ;; *) TRK_FB=1 ;; esac
  return 0
}
BHT_CMD=$BHT_VALUE
bht_tracker_read 2>/dev/null
BHT_VALUE=$BHT_CMD

# Whitespace collapsed to single spaces. The awk finds every command that starts with `gh`, `curl` or `wget` (and, for a
# repo with a tracker of its own, a few more) and reads it to the end of its logical command, through $(...) and backticks.
CODE=$(printf '%s' "$BHT_VALUE" | tr '\n\t' '  ' | tr -s ' ' | awk -v builder="$BUILDER" -v thosts="$TRK_HOSTS" -v tfb="$TRK_FB" -v tact="$TRK_ACT" -v tvars="$TRK_VARS" -v tfiles="$TRK_FILES" '
function base(w,    n, p) { n = split(w, p, "/"); return p[n] }
function has(s, w) { return index(s, w) > 0 }
function gate(s) { return has(s, "design-approved") || has(s, "contract-approved") || has(s, "qa-passed") || has(s, "qa-failed") }
function marker(s) { return has(s, "bht-reviewer head=") || has(s, "qa-report") }
function isword(c) { return c ~ /[a-z0-9_]/ }
function strip(w) { gsub(/[\\"'"'"']/, "", w); return w }

# w as a whole word of s (both lower case): the characters on either side are not part of a name.
function wholeword(s, w,    at, rest, off, before, after) {
  if (w == "") return 0
  off = 0
  rest = s
  while ((at = index(rest, w)) > 0) {
    before = (off + at > 1) ? substr(s, off + at - 1, 1) : ""
    after = substr(s, off + at + length(w), 1)
    if (!isword(before) && !isword(after)) return 1
    off += at
    rest = substr(rest, at + 1)
  }
  return 0
}

# s holds w as a path component: it follows a slash or a tilde, and no name character follows it.
function pathpart(s, w,    at, rest, off, before, after) {
  off = 0
  rest = s
  while ((at = index(rest, w)) > 0) {
    before = (off + at > 1) ? substr(s, off + at - 1, 1) : ""
    after = substr(s, off + at + length(w), 1)
    if ((before == "/" || before == "~") && after !~ /[a-z0-9_.-]/) return 1
    off += at
    rest = substr(rest, at + 1)
  }
  return 0
}

# Does the whole command read the tracker token: its variable as a word, its file as a path, a glob in the credentials
# folder, the process environment, or an interpreter one-liner that reads the environment without naming the variable.
function token_read(s,    n, i, v) {
  n = split(tvars, v, " ")
  for (i = 1; i <= n; i++) if (v[i] != "" && wholeword(s, v[i])) return 1
  n = split(tfiles, v, " ")
  for (i = 1; i <= n; i++) if (v[i] != "" && pathpart(s, v[i])) return 1
  n = split(s, v, " ")
  for (i = 1; i <= n; i++) if (has(v[i], ".config/bht") && v[i] ~ /[*?[]/) return 1
  return has(s, "/proc/") && pathpart(s, "environ")
}
function interp_env(w, seg,    i, n, a) {
  if (!(w in INTERP)) return 0
  n = split(seg, a, " ")
  for (i = 2; i <= n; i++) if (a[i] ~ /^-[a-z]*[ceEpr]$/ || a[i] == "--eval" || a[i] == "--print") break
  if (i > n) return 0
  seg = ALL
  return has(seg, "os.environ") || has(seg, "process.env") || has(seg, "getenv") || has(seg, "env[") || has(seg, "env{") || has(seg, "environ")
}

# The hosts named by every word of seg that holds a scheme, one per word, blank separated; "?" stands for a host that cannot
# be told (it has a $ or a backtick in it). Userinfo, port, path, query and a trailing dot are taken off.
function urlhosts(seg,    n, w, i, k, h, out, p) {
  out = ""
  n = split(seg, w, " ")
  for (i = 1; i <= n; i++) {
    p = index(w[i], "://")
    if (p == 0) continue
    h = substr(w[i], p + 3)
    gsub(/["'"'"']/, "", h)
    k = match(h, /[\/?#]/)
    if (k > 0) h = substr(h, 1, k - 1)
    if (has(h, "\\")) { out = out " ?"; continue }
    k = match(h, /@[^@]*$/)
    if (k > 0) h = substr(h, k + 1)
    if (substr(h, 1, 1) == "[") { k = index(h, "]"); if (k > 0) h = substr(h, 1, k) }
    else sub(/:[0-9]*$/, "", h)
    sub(/\.+$/, "", h)
    if (h == "" || has(h, "$") || has(h, "`") || has(h, "\\")) h = "?"
    out = out " " h
  }
  return out
}
function loopback_only(hosts,    n, h, i) {
  n = split(hosts, h, " ")
  if (n == 0) return 0
  for (i = 1; i <= n; i++) if (!(h[i] == "localhost" || h[i] == "127.0.0.1" || h[i] == "[::1]" || h[i] == "0.0.0.0")) return 0
  return 1
}
function tracker_host(seg,    i, n, h) {
  n = split(thosts, h, " ")
  for (i = 1; i <= n; i++) if (h[i] != "" && has(seg, h[i])) return 1
  return 0
}

function gh_call(o, l, n, c,    i, g, v, k, m, field, mut, wr, seg) {
  seg = ""
  for (k = c + 1; k <= n; k++) seg = seg " " l[k]
  i = c + 1
  while (i <= n && substr(l[i], 1, 1) == "-") { if (l[i] == "-r" || l[i] == "--repo" || l[i] == "--hostname") i++; i++ }
  g = (i <= n) ? l[i] : ""
  i++
  while (i <= n && substr(l[i], 1, 1) == "-") { if (l[i] == "-r" || l[i] == "--repo") i++; i++ }
  v = (i <= n) ? l[i] : ""
  if (g == "pr" && v == "review") return "review"
  if (g == "api") {
    m = ""; field = 0
    for (k = c + 1; k <= n; k++) {
      if (l[k] == "-x" || l[k] == "--method") m = l[k + 1]
      else if (index(l[k], "--method=") == 1) m = substr(l[k], 10)
      else if (l[k] ~ /^-x[a-z]+$/) m = substr(l[k], 3)
      if (l[k] ~ /^-f/ || l[k] ~ /^--(field|raw-field|input)/) field = 1
    }
    mut = has(seg, "graphql") ? has(seg, "mutation") : 0
    wr = has(seg, "graphql") ? mut : ((m != "" && m != "get" && m != "head") || field)
    if (!wr) return ""
    if (has(seg, "/reviews") || has(seg, "addpullrequestreview") || has(seg, "submitpullrequestreview")) return "review"
    if (has(ALL, "label") && gate(ALL)) return "gate"
    if (marker(ALL)) return "verdict"
    return builder ? "builder" : ""
  }
  if ((g == "pr" || g == "issue") && (v == "comment" || v == "edit") && marker(ALL)) return "verdict"
  if ((g == "pr" || g == "issue" || g == "label") && (v == "edit" || v == "create" || g == "label") && v != "list" && gate(ALL) && (has(ALL, "label") || has(ALL, " -l "))) return "gate"
  if (builder && (g in KNOWN) && !((g ":" v) in READ) && !((g ":*") in READ)) return "builder"
  return ""
}

# A curl or wget call, read to the end of its logical command. A write is any data, form, upload or method option.
function http_call(o, l, n, c,    k, seg, wr, isgh, tr, uh, w) {
  seg = ""
  for (k = c + 1; k <= n; k++) seg = seg " " l[k]
  uh = urlhosts(seg)
  isgh = has(seg, "api.github.com") || has(seg, "uploads.github.com")
  tr = 0
  if (tact == 1 && !isgh) {
    # The tracker host, or any host at all in the strict reading, or a call whose address cannot be found.
    if (tracker_host(seg)) tr = 1
    else if (tfb == 1 && !loopback_only(uh)) tr = 1
    else if (uh == "" || has(uh, "?")) tr = 1
  }
  if (!isgh && !tr) return ""
  wr = 0
  for (k = c + 1; k <= n; k++) {
    w = strip(o[k])
    if (w ~ /^-[A-Za-z]*[dFTX]/ || strip(l[k]) ~ /^--(request|method|data|post|body|form|json|upload-file)/) wr = 1
  }
  if (!wr) return ""
  if (!isgh) {
    if (gate(ALL)) return "gate"
    if (marker(ALL)) return "verdict"
    return builder ? "tracker" : ""
  }
  if (has(seg, "/reviews")) return "review"
  if (has(ALL, "label") && gate(ALL)) return "gate"
  if (marker(ALL)) return "verdict"
  return builder ? "builder" : ""
}

# A local git command that moves a remote-tracking ref: the base branch the guard reads from would be forged.
function ref_write(l, n, c, seg,    i, v, k, rsub) {
  i = c + 1
  while (i <= n && substr(l[i], 1, 1) == "-") { if (l[i] == "-c" || l[i] == "-C" || l[i] == "--git-dir" || l[i] == "--work-tree") i++; i++ }
  v = (i <= n) ? l[i] : ""
  if (v == "remote") { rsub = (i + 1 <= n) ? l[i + 1] : ""; return !(rsub == "" || rsub == "-v" || rsub == "--verbose" || rsub == "show" || rsub == "get-url" || rsub == "update") }
  if (v == "config") { if (!has(seg, "remote.")) return 0; for (k = i + 1; k <= n; k++) if (l[k] == "--get" || l[k] == "--get-all" || l[k] == "--list" || l[k] == "-l" || l[k] == "--get-regexp") return 0; return 1 }
  if (v == "symbolic-ref" || v == "update-ref" || v == "fetch" || v == "pull" || v == "push" || v == "replace") return has(seg, "refs/remotes") || has(seg, "refs/replace") || v == "replace"
  return 0
}

# What a subagent in a repo with a tracker of its own may not do with the environment: dump it.
function env_dump(l, n, c, w,    i, bare) {
  if (w == "printenv" || w == "compgen") return 1
  if (w == "declare" || w == "typeset" || w == "export") { if (c == n) return 1; for (i = c + 1; i <= n; i++) if (l[i] ~ /^-[a-z]*[px]/) return 1; return 0 }
  if (w == "set" || w == "export") return (c == n)
  return 0
}

BEGIN {
  n = split("pr issue repo run workflow release label project ruleset secret variable gist cache extension", P, " ")
  for (i = 1; i <= n; i++) KNOWN[P[i]] = 1
  n = split("pr:view pr:list pr:status pr:diff pr:checks pr:checkout issue:view issue:list issue:status repo:view repo:list repo:clone run:view run:list run:watch run:download workflow:view workflow:list release:view release:list release:download label:list project:view project:list project:field-list project:item-list ruleset:view ruleset:list ruleset:check cache:list gist:view gist:list secret:list variable:list variable:get extension:list", R, " ")
  for (i = 1; i <= n; i++) READ[R[i]] = 1
  n = split("env sudo time nohup command exec xargs then do else elif if while until ! nice timeout {", P, " ")
  for (i = 1; i <= n; i++) WRAP[P[i]] = 1
  n = split("printenv compgen declare typeset export set", P, " ")
  for (i = 1; i <= n; i++) DUMP[P[i]] = 1
  n = split("python python2 python3 node nodejs deno bun ruby perl php", P, " ")  # INTERP: names the guard matches against
  for (i = 1; i <= n; i++) INTERP[P[i]] = 1
}

{
  ALL = tolower($0)
  if (tact == 1 && token_read(ALL)) { print "token"; exit }
  t = $0
  # A redirection such as 2>&1 or &> is not a separator.
  gsub(/[<>]&/, "_", t)
  gsub(/&>/, ">", t)
  # Structure characters become elements of their own; everything between them is a run of text.
  gsub(/[;&|()`]/, "\n&\n", t)
  ne = split(t, E, "\n")
  hits = 0
  for (i = 1; i <= ne; i++) {
    e = E[i]
    if (length(e) == 1 && index(";&|()`", e) > 0) continue
    if (e ~ /^ *$/) continue
    n = split(e, o, " ")
    for (k = 1; k <= n; k++) l[k] = tolower(o[k])
    c = 1
    while (c <= n && ((l[c] in WRAP) || l[c] ~ /^[a-z_][a-z0-9_]*=/ || (c > 1 && (substr(l[c], 1, 1) == "-" || l[c] ~ /^[0-9]+$/)))) c++
    # A bare env lists the environment.
    if (tact == 1 && l[1] == "env" && c > n) { print "token"; exit }
    if (c > n) continue
    w = base(strip(l[c]))
    isgit = (w == "gi" "t")
    kind = ""
    if (w == "g" "h") kind = "gh"
    else if (w == "cu" "rl" || w == "wg" "et") kind = "http"
    else if (tact == 1 && (isgit || (w in DUMP) || (w in INTERP))) kind = "act"
    else if (tact == 1 && (has(e, "refs/remotes") || has(e, "packed-refs") || has(e, "refs/replace"))) kind = "act"
    if (kind == "") continue
    if (++hits > 500) { print (builder ? "builder" : "review"); exit }
    # The logical command: this run and every run after it, through $(...) and backticks, up to a separator that is not
    # inside them. A backtick right before the run closes at the next backtick.
    L = e
    depth = 0
    inbt = 0
    stop = 0
    closer = (i > 1 && E[i - 1] == "`")
    for (j = i + 1; j <= ne && !stop; j++) {
      x = E[j]
      if (length(x) == 1 && index(";&|()`", x) > 0) {
        if (x == "(") { depth++; L = L " " }
        else if (x == ")") { depth--; if (depth < 0) stop = 1; else L = L " " }
        else if (x == "`") { if (closer && depth == 0 && inbt == 0) stop = 1; else { inbt = !inbt; L = L " " } }
        else if (depth == 0 && inbt == 0) stop = 1
        else L = L " "
      } else L = L " " x
    }
    n = split(L, o, " ")
    for (k = 1; k <= n; k++) l[k] = tolower(o[k])
    if (kind == "gh") r = gh_call(o, l, n, c)
    else if (kind == "http") r = http_call(o, l, n, c)
    else {
      r = ""
      if (isgit && ref_write(l, n, c, L)) r = "refs"
      else if (w in DUMP && env_dump(l, n, c, w)) r = "token"
      else if (w in INTERP && interp_env(w, substr(L, 1))) r = "token"
      else if (!isgit && !(w in DUMP) && (has(tolower(L), "refs/remotes") || has(tolower(L), "packed-refs") || has(tolower(L), "refs/replace"))) r = "refs"
    }
    if (r != "") { print r; exit }
  }
}
' 2>/dev/null)
STATUS=$?
[ "$STATUS" = 0 ] || block 'its check of the command failed, so it blocks to be safe.'

case $CODE in
  review) block "$REASON_REVIEW" ;;
  verdict) block "$REASON_VERDICT" ;;
  gate) block "$REASON_GATE" ;;
  builder) block "$REASON_BUILDER" ;;
  tracker) block "$REASON_TRACKER" ;;
  token) block "$REASON_TOKEN" ;;
  refs) block "$REASON_REFS" ;;
esac
exit 0
