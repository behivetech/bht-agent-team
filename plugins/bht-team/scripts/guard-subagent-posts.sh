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
# - The command is matched as text, split at `;`, `&`, `|`, parentheses and backticks, only to find a piece
#   that starts with `gh`, `curl` or `wget` and its verb. Once such a call writes, the verdict marker and the
#   gate labels are looked for in the WHOLE command text. Words that only mention `gh` (a commit message,
#   a test name, `echo`, `grep`) are not at the start of a command and pass.
# - A repo whose profile names a tracker other than `github` is guarded the same way at that tracker's host. The profile
#   and the adapter file are read from the default branch (and its `branches.base`) with `git show`, never from the working
#   tree: the hosts are every `https://<host>` in `.claude/bht-adapters/tracker-<name>.md`, and the token variable is the
#   capitalised name on its `Credentials` line. A builder's `curl` or `wget` write to one of those hosts is refused, so is any
#   subagent's with a gate or a verdict marker in it, and so is any read of the token variable in a subagent's command. When
#   the adapter cannot be read, a builder's `curl` or `wget` write to any host but the machine's own is refused instead. A
#   tracker reached through an MCP server of its own is not seen by this guard: the audit after each builder is the check.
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
REASON_TOKEN='a subagent does not read the tracker'"'"'s token variable named in its adapter. The main session makes every call that needs it.'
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

# The team's tracker, when it is not GitHub: the hosts and the token variable its adapter names, read from the default
# branch with git. TRK_HOSTS is a list of lower-case hosts, TRK_VAR the token variable (or empty), TRK_FB 1 when the adapter
# was named and could not be read. A repo on GitHub, or with no profile, leaves all three empty and the guard as it was.
TRK_HOSTS=
TRK_VAR=
TRK_FB=0
bht_tracker_read() {
  bht_project_dir
  # Local, read-only git: no lazy fetch from a remote, no replace refs, and a bare repository is never entered.
  bht_git() { GIT_NO_LAZY_FETCH=1 git --no-replace-objects -c safe.bareRepository=explicit -C "$BHT_PROJECT" "$@"; }
  [ -d "$BHT_PROJECT" ] || return 0
  bht_saved=$BHT_INPUT
  bht_prof=$(bht_git show "origin/HEAD:.claude/bht-profile.json" 2>/dev/null) || { BHT_INPUT=$bht_saved; return 0; }
  BHT_INPUT=$bht_prof
  bht_json_get tracker
  bht_rc=$?
  bht_name=$BHT_VALUE
  bht_json_get branches.base
  if [ $? -eq 0 ]; then bht_base=$BHT_VALUE; else bht_base=; fi
  BHT_INPUT=$bht_saved
  [ "$bht_rc" = 0 ] || return 0
  case $bht_name in github | '') return 0 ;; esac
  case $bht_name in *[!a-z0-9-]* | -*) TRK_FB=1; return 0 ;; esac
  case $bht_base in '' | *[!A-Za-z0-9._/-]* | -* | *..* | */ | //*) bht_ref=origin/HEAD ;; *) bht_ref=origin/$bht_base ;; esac
  bht_adapter=$(bht_git show "$bht_ref:.claude/bht-adapters/tracker-$bht_name.md" 2>/dev/null) || { TRK_FB=1; return 0; }
  TRK_HOSTS=$(printf '%s\n' "$bht_adapter" | tr 'A-Z' 'a-z' | awk '{ t = $0; while (match(t, /https:\/\/[a-z0-9][a-z0-9._-]*/)) { print substr(t, RSTART + 8, RLENGTH - 8); t = substr(t, RSTART + RLENGTH) } }' | sort -u | tr '\n' ' ')
  TRK_VAR=$(printf '%s\n' "$bht_adapter" | awk '/^- Credentials:/ { t = $0; if (match(t, /[A-Z][A-Z0-9_][A-Z0-9_]+/)) print substr(t, RSTART, RLENGTH); exit }')
  return 0
}
BHT_CMD=$BHT_VALUE
bht_tracker_read 2>/dev/null
BHT_VALUE=$BHT_CMD
if [ -n "$TRK_VAR" ]; then
  bht_low=$(printf '%s' "$BHT_VALUE" | tr 'A-Z' 'a-z')
  bht_var=$(printf '%s' "$TRK_VAR" | tr 'A-Z' 'a-z')
  case $bht_low in
    *'$'"$bht_var"* | *'${'"$bht_var"*) block "$REASON_TOKEN" ;;
  esac
fi

# Whitespace collapsed to single spaces; awk splits the text into commands and looks at the ones that start
# with `gh`, `curl` or `wget`. One pass over the text, so a very long command costs time in proportion.
CODE=$(printf '%s' "$BHT_VALUE" | tr '\n\t' '  ' | tr -s ' ' | awk -v builder="$BUILDER" -v thosts="$TRK_HOSTS" -v tfb="$TRK_FB" '
function base(w,    n, p) { n = split(w, p, "/"); return p[n] }
function has(s, w) { return index(s, w) > 0 }
function gate(s) { return has(s, "design-approved") || has(s, "contract-approved") || has(s, "qa-passed") || has(s, "qa-failed") }
function marker(s) { return has(s, "bht-reviewer head=") || has(s, "qa-report") }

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

function tracker_host(seg,    i, n, h) {
  n = split(thosts, h, " ")
  for (i = 1; i <= n; i++) if (h[i] != "" && has(seg, h[i])) return 1
  return 0
}
function loopback(seg) { return has(seg, "localhost") || has(seg, "127.0.0.1") || has(seg, "[::1]") || has(seg, "0.0.0.0") }

function http_call(o, l, n, c,    k, seg, wr, isgh, tr) {
  seg = ""
  for (k = c + 1; k <= n; k++) seg = seg " " l[k]
  isgh = has(seg, "api.github.com") || has(seg, "uploads.github.com")
  tr = tracker_host(seg) || (tfb == 1 && builder && !isgh && !loopback(seg))
  if (!isgh && !tr) return ""
  wr = 0
  for (k = c + 1; k <= n; k++) {
    if (o[k] ~ /^-[A-Za-z]*[dFTX]/ || l[k] ~ /^--(request|method|data|post|body|form|json|upload-file)/) wr = 1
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

BEGIN {
  n = split("pr issue repo run workflow release label project ruleset secret variable gist cache extension", P, " ")
  for (i = 1; i <= n; i++) KNOWN[P[i]] = 1
  n = split("pr:view pr:list pr:status pr:diff pr:checks pr:checkout issue:view issue:list issue:status repo:view repo:list repo:clone run:view run:list run:watch run:download workflow:view workflow:list release:view release:list release:download label:list project:view project:list project:field-list project:item-list ruleset:view ruleset:list ruleset:check cache:list gist:view gist:list secret:list variable:list variable:get extension:list", R, " ")
  for (i = 1; i <= n; i++) READ[R[i]] = 1
  n = split("env sudo time nohup command exec xargs then do else elif if while until ! nice timeout", P, " ")
  for (i = 1; i <= n; i++) WRAP[P[i]] = 1
}

{
  ALL = tolower($0)
  t = $0
  gsub(/[;&|()`]/, "\n", t)
  ns = split(t, S, "\n")
  for (si = 1; si <= ns; si++) {
    n = split(S[si], o, " ")
    for (k = 1; k <= n; k++) l[k] = tolower(o[k])
    c = 1
    while (c <= n && ((l[c] in WRAP) || l[c] ~ /^[a-z_][a-z0-9_]*=/ || (c > 1 && (substr(l[c], 1, 1) == "-" || l[c] ~ /^[0-9]+$/)))) c++
    if (c > n) continue
    w = base(l[c])
    r = ""
    if (w == "g" "h") r = gh_call(o, l, n, c)
    else if (w == "cu" "rl" || w == "wg" "et") r = http_call(o, l, n, c)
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
esac
exit 0
