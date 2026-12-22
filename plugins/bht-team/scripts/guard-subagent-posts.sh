#!/bin/sh
# PreToolUse on Bash and on the GitHub tools of an MCP server. A subagent never posts a review or a
# verdict, and never writes a gate label: the main session posts for it, from what it returns, and the
# owner opens a gate. A builder (backend, frontend) posts nothing at all, in any mode, and edits no
# issue or pull request body: a builder that edits a Feature's `Merge Story PRs into it:` line could
# grant a merge. Exit 2 blocks the call and stderr is the reason Claude is given.
#
# - It acts only inside a subagent. Claude Code puts `agent_id` and `agent_type` in a hook's input when
#   the call comes from a subagent and leaves both out in the main session (confirmed by a logging hook
#   run in a scratch project; docs/hooks.md). The main session is never touched.
# - It needs no profile: the GitHub sign-in is the same in a repo that has never been set up.
# - What it refuses, for EVERY subagent: `gh pr review`; a `gh api` (or any call to api.github.com) that
#   writes to a pull request's reviews; a comment, by `gh`, an API call or a GitHub tool, whose text
#   carries a verdict marker (`bht-reviewer head=`, `qa-report`), the body read from the command or from
#   a body file the command names; any write of a gate label (design-approved, contract-approved) or a QA
#   verdict label (qa-passed, qa-failed), by `gh`, an API call, the issue-labels script or a GitHub tool;
#   and the tools that post a review.
# - What it also refuses for a builder: every `gh` call that is not a read, every API call that writes,
#   and every GitHub tool that writes.
# - It reads the command as text. It sees a command that is written out: through `sh -c`, `env`, `xargs`,
#   a quote or a backslash in a word, and a heredoc. It does not see a command built at run time from
#   pieces, a body piped in from another program, or a program that calls GitHub by itself. A builder
#   runs Bash as the person who holds the GitHub sign-in, so this is a guardrail, not a wall.
# - It fails closed for a subagent: when it cannot read the input it names a subagent in, it blocks.
#   It cannot do that for the main session, and does not try: unreadable input without `agent_id` in it
#   passes, so a broken hook never stops the person's own work.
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
REASON_ALIAS='a subagent does not define, import or change a `gh` alias: an alias can hide a command this guard refuses.'
REASON_AGENTCLI='a builder does not start another agent (claude, codex, gemini, aider and the like) from the shell: it would act with the same GitHub sign-in outside this guard.'
REASON_TOOLARGE='this command is too large or too tangled for the guard to judge within its time limit, and a guard that times out lets the call through, so it blocks. Split it, or write a file with the Write tool.'
REASON_SELFEDIT='a builder does not edit the files that run or wire this guard (guard-subagent-posts.sh, _hook-lib.sh, run-hook.sh, hooks.json) or a Claude Code settings file, by an edit or by a command that writes it: that would switch the guard off. Ask the owner.'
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
CMD=$BHT_VALUE
CWD=
bht_json_get cwd && CWD=$BHT_VALUE

# One awk pass over the command, a line at a time (the awk that macOS ships splits a long string at
# newlines, so no string here holds one). It prints one word, review, verdict, gate or builder, for the
# first thing it refuses, and nothing when the command passes.
BHT_AWK_COMMAND='
function gate_in(s,    g) {
  s = tolower(s)
  for (g = 1; g <= NG; g++) if (index(s, GATE[g])) return 1
  return 0
}

# The last piece of a path, taken without a regular expression that runs over the whole word (the awk of
# macOS takes a long time to match one against a long word with no slash).
function base(w,    n, p) { n = split(w, p, "/"); return p[n] }

# The program a word names for gh: its last piece after = ! , [ ], then the last piece of that as a path.
function ghname(w,    n, p) { n = split(w, p, /[=!,]|\[|\]/); return base(p[n]) }

function scan(low) {
  if (index(low, "bht-reviewer head=") || index(low, "qa-report")) MARKER = 1
  if (index(low, "mutation")) MUTATION = 1
  if (index(low, "addpullrequestreview") || index(low, "submitpullrequestreview")) REVMUT = 1
  if (index(low, "label") && gate_in(low)) LABELLINE = 1
  if (index(low, "api.github.com") || index(low, "uploads.github.com")) APIHOST = 1
}

# A body file the command names. awk never opens it (a named pipe or a device would hang it): it only
# records the path, and the shell reads the file after awk is done, when it is a regular file.
function note_file(path) {
  if (path == "" || path == "-" || index(path, "/dev/") == 1 || index(path, "/proc/") == 1) return
  if (substr(path, 1, 1) != "/" && cwd != "") path = cwd "/" path
  if (!(path in FILES)) {
    if (NFILES >= 20) deny("toolarge")
    FILES[path] = 1
    NFILES++
  }
}

function body_files(a, b,    k, w, cand, p) {
  for (k = a; k <= b; k++) {
    w = AW[k]
    cand = ""
    if (w == "--body-file" || w == "-F" || w == "--input") cand = AW[k + 1]
    else if (index(w, "--body-file=") == 1) cand = substr(w, 13)
    else if (index(w, "--input=") == 1) cand = substr(w, 9)
    else if (index(w, "-F") == 1 && length(w) > 2) { cand = substr(w, 3); if (substr(cand, 1, 1) == "=") cand = substr(cand, 2) }
    p = index(cand, "=@")
    if (p > 0) cand = substr(cand, p + 2)
    else if (index(w, "=@") > 1) cand = substr(w, index(w, "=@") + 2)
    else if (substr(cand, 1, 1) == "@") cand = substr(cand, 2)
    if (cand != "") note_file(cand)
  }
}

# A gate label named where a label is written: the word that follows a label flag, a word that names
# labels (labels[]=x, .../labels/x), or a word that holds the name beside the word label.
function label_hit(a, b,    k, w, p) {
  for (k = a; k <= b; k++) {
    w = tolower(AW[k])
    if (!gate_in(w)) continue
    p = (k > a) ? tolower(AW[k - 1]) : ""
    if (index(w, "label") || index(p, "label") || p == "-l") return 1
  }
  return 0
}

function deny(code) { print code; DONE = 1; exit }

# The method of a gh api call, read from every spelling: -X POST, -XPOST, -X=POST, --method POST,
# --method=POST, and a short cluster that holds X (-iX POST, -iXPUT).
function method_of(a, b,    k, w, m, c, ch, cl, p, rest) {
  m = ""
  for (k = a; k <= b; k++) {
    w = AW[k]
    if (w == "--method") m = toupper(AW[k + 1])
    else if (index(w, "--method=") == 1) m = toupper(substr(w, 10))
    else if (substr(w, 1, 1) == "-" && substr(w, 2, 1) != "-") {
      for (c = 2; c <= length(w); c++) { ch = substr(w, c, 1); if (ch !~ /[A-Za-z]/) break }
      cl = substr(w, 2, c - 2)
      p = index(cl, "X")
      if (p > 0) {
        rest = substr(w, p + 2)
        if (substr(rest, 1, 1) == "=") rest = substr(rest, 2)
        m = (rest == "") ? toupper(AW[k + 1]) : toupper(rest)
      }
    }
  }
  return m
}

# One gh call, its words AW[a..b] (the words after gh). callpos is 1 when gh is the command that runs
# (alone, or after a wrapper or in a shell), and 0 when it is a word that another program was given.
function analyze_gh(a, b, callpos,    j, v, group, verb, k, w, m, field, rev, gql, writes, fileinput, dyn) {
  j = a
  while (j <= b && substr(AW[j], 1, 1) == "-") { if (AW[j] == "-R" || AW[j] == "--repo" || AW[j] == "--hostname") j++; j++ }
  group = (j <= b) ? AW[j] : ""
  if (!callpos && !(group in KNOWN) && substr(AW[a], 1, 1) != "-") return
  GHN++
  if (GHN > 50) deny("toolarge")
  if (group == "alias") deny("alias")
  v = j + 1
  while (v <= b && substr(AW[v], 1, 1) == "-") { if (AW[v] == "-R" || AW[v] == "--repo") v++; v++ }
  verb = (v <= b) ? AW[v] : ""
  if (group == "pr" && verb == "review") deny("review")
  if (group == "api") {
    field = 0; rev = 0; gql = 0; fileinput = 0; dyn = 0
    m = method_of(a, b)
    for (k = a; k <= b; k++) {
      w = AW[k]
      if (w ~ /^-[fF]/ || w ~ /^--(field|raw-field|input)/) field = 1
      if (index(tolower(w), "/reviews")) rev = 1
      if (w == "graphql" || w ~ /\/graphql$/) gql = 1
      if (w ~ /^--input/ || w == "@-" || index(w, "=@") > 0) fileinput = 1
      if (k > a && AW[k - 1] ~ /^(-[fF]|--field|--raw-field)$/ && substr(w, 1, 1) == "@") fileinput = 1
      if (index(w, "$") > 0) dyn = 1
    }
    # A call is a read only when its method is plainly GET or HEAD, or it names no method and no field.
    writes = !(m == "GET" || m == "HEAD" || (m == "" && !field))
    if (gql) writes = MUTATION || fileinput
    if (writes) {
      if (rev || (gql && REVMUT)) deny("review")
      if (label_hit(a, b) || LABELLINE) deny("gate")
      body_files(a, b)
      if (MARKER) deny("verdict")
      if (BUILDER) deny("builder")
    }
    # A builder reads through gh api: no body or query from a file or from standard input, and a GraphQL
    # call only when its text is written out in the command and is no mutation.
    if (BUILDER && (fileinput || (gql && dyn))) deny("builder")
    return
  }
  if (verb == "comment" && (group == "pr" || group == "issue")) {
    body_files(a, b)
    if (MARKER) deny("verdict")
  }
  if ((verb == "edit" || verb == "create" || group == "label") && label_hit(a, b)) deny("gate")
  if (group == "label" && verb != "list" && verb != "clone") {
    for (k = a; k <= b; k++) if (gate_in(AW[k])) deny("gate")
  }
  if (BUILDER && group == "repo" && verb == "clone") for (k = a; k <= b; k++) if (AW[k] == "--") deny("builder")
  if (BUILDER && group != "" && substr(group, 1, 1) != "-" && !((group ":" verb) in READ) && !((group ":*") in READ)) deny("builder")
}

# Where the command word of a segment is, past assignments and wrappers (and their flags); the flag WRAPPED
# says a wrapper or an assignment came first.
function command_word(a, b,    i, w, inpre) {
  WRAPPED = 0
  i = a
  inpre = 0
  while (i <= b) {
    w = AW[i]
    if (w ~ /^[A-Za-z_][A-Za-z0-9_]*=/) { i++; continue }
    if (w in PRE) { inpre = 1; WRAPPED = 1; i++; continue }
    if (inpre && (substr(w, 1, 1) == "-" || w ~ /^[0-9]+$/)) { i++; continue }
    break
  }
  return i
}

function is_msgflag(w) {
  if (w == "-m" || w == "--message" || w == "-F" || w == "--file") return 1
  if (w ~ /^-[A-Za-z]*m$/) return 1
  return 0
}

function guarded_path(w) {
  w = tolower(w)
  return index(w, "guard-subagent-posts.sh") || index(w, "_hook-lib.sh") || index(w, "run-hook.sh") || index(w, "hooks/hooks.json") || index(w, ".claude/settings") || index(w, ".claude/bht/") || index(w, ".claude/hooks/")
}

function analyze_segment(s,    a, b, i, k, j, base_w, safe, host, nb, isgit, shell, callpos, mflag, w, writer, gp, redirect) {
  a = SA[s]; b = SB[s]
  i = command_word(a, b)
  if (i > b) return
  base_w = base(AW[i])
  shell = (base_w in SHELLS)
  safe = (!NOEXEMPT && (base_w in SAFE))
  isgit = (base_w == "git")
  host = 0
  for (k = a; k <= b; k++) if (index(tolower(AW[k]), "api.github.com") || index(tolower(AW[k]), "uploads.github.com")) host = 1
  if (host && !safe && base_w != "gh") { BADHOST = 1; if (BUILDER) deny("builder") }
  mflag = 0
  for (k = a; k <= b; k++) {
    w = AW[k]
    if (isgit && k > i) {
      if (is_msgflag(w)) { mflag = 1; continue }
      if (index(w, "--message=") == 1 || (index(w, "-m") == 1 && substr(w, 2, 1) != "-" && length(w) > 2)) { mflag = 1; continue }
      if (mflag) { if (substr(w, 1, 1) == "-") mflag = 0; else continue }
    }
    nb = ghname(w)
    if (!safe && nb == "gh") {
      callpos = (k == i || WRAPPED || shell || nb == base_w)
      analyze_gh(k + 1, b, callpos)
    }
    nb = base(w)
    if (!safe && BUILDER && (nb in AGENTCLI)) deny("agentcli")
    # The label script of the team, started by name or by a shell: it writes labels, a gate among them.
    if (nb == "issue-labels.sh" || nb == "issue-labels") {
      for (j = k + 1; j <= b; j++) if (gate_in(AW[j])) deny("gate")
      if (BUILDER) deny("builder")
    }
  }
  # A builder does not write the files that run the guard: a command that names one and writes.
  if (BUILDER) {
    gp = 0; redirect = 0
    for (k = a; k <= b; k++) { if (guarded_path(AW[k])) gp = 1; if (index(AW[k], ">") > 0) redirect = 1 }
    writer = (base_w in WRITERS) || redirect
    if (gp && writer) deny("selfedit")
  }
}

BEGIN {
  NG = split("design-approved contract-approved qa-passed qa-failed", GATE, " ")
  n = split("env command exec sudo time nohup xargs then do else elif if while until ! builtin nice timeout stdbuf " "ev" "al", P, " ")
  for (i = 1; i <= n; i++) PRE[P[i]] = 1
  n = split("grep egrep fgrep rg ag ack cat echo printf head tail wc ls which type diff sort uniq cut tr test [", P, " ")
  for (i = 1; i <= n; i++) SAFE[P[i]] = 1
  n = split("sh zsh dash ksh fish ash", P, " ")
  for (i = 1; i <= n; i++) SHELLS[P[i]] = 1
  SHELLS["ba" "sh"] = 1
  n = split("sed tee cp mv rm ln chmod chown truncate dd install perl python3 ruby awk patch rsync touch", P, " ")
  for (i = 1; i <= n; i++) WRITERS[P[i]] = 1
  WRITERS["pyth" "on"] = 1; WRITERS["no" "de"] = 1
  n = split("cat echo printf tee grep rg head tail wc sort uniq cut tr diff", P, " ")
  for (i = 1; i <= n; i++) HEREDOC_TEXT[P[i]] = 1
  HEREDOC_TEXT["gi" "t"] = 1; HEREDOC_TEXT["g" "h"] = 1
  n = split("claude codex gemini aider opencode goose cursor-agent amp", P, " ")
  for (i = 1; i <= n; i++) AGENTCLI[P[i]] = 1
  n = split("pr issue api repo run workflow release label project ruleset auth config extension cache gist secret variable search browse status alias codespace ssh-key gpg-key org completion help version attestation copilot agent-task preview licenses", P, " ")
  for (i = 1; i <= n; i++) KNOWN[P[i]] = 1
  MAXW = 20000
  n = split("pr:view pr:list pr:status pr:diff pr:checks pr:checkout issue:view issue:list issue:status repo:view repo:list repo:clone run:view run:list run:watch run:download workflow:view workflow:list release:view release:list release:download label:list project:view project:list project:field-list project:item-list ruleset:view ruleset:list ruleset:check auth:status config:get config:list extension:list cache:list gist:view gist:list secret:list variable:list variable:get search:* browse:* status:* help:* version:* completion:*", R, " ")
  for (i = 1; i <= n; i++) READ[R[i]] = 1
  Q = sprintf("%c", 39); DQ = sprintf("%c", 34); BT = sprintf("%c", 96)
  BUILDER = (builder == 1)
}

# A backslash at the end of a line joins it to the next, as the shell does.
{
  if (pend != "") { $0 = pend $0; pend = "" }
  if ($0 ~ /\\$/) { pend = substr($0, 1, length($0) - 1); next }
  LINE[++NL] = $0
}

# What a line says once the shell has taken quotes and backslashes out of its words.
function stripped(t) {
  gsub(Q, "", t); gsub(DQ, "", t); gsub(/\\/, "", t)
  return t
}

# The command that a here-document feeds: the first word of the last segment before the "<<".
function feeder(before,    n, Bw, k, s, i, w) {
  before = stripped(before)
  gsub(BT, " ; ", before)
  gsub(/[;&|(){}]/, " ; ", before)
  n = split(before, Bw, " ")
  s = 1
  for (k = 1; k <= n; k++) if (Bw[k] == ";") s = k + 1
  for (i = s; i <= n; i++) {
    w = Bw[i]
    if (w ~ /^[A-Za-z_][A-Za-z0-9_]*=/) continue
    if (w in PRE) continue
    return base(w)
  }
  return ""
}

END {
  if (pend != "") LINE[++NL] = pend
  # What the whole command holds, read both as written and as the shell reads it: a marker, a mutation,
  # a label beside a gate name, the host of the API. A here-document body is part of the command.
  for (i = 1; i <= NL; i++) { scan(tolower(LINE[i])); scan(tolower(stripped(LINE[i]))) }

  # The lines that are commands: a here-document body fed to a command that only prints or stores text
  # (git, cat, echo, printf, tee) is text, and every other body stays a command (sh, bash, python).
  for (i = 1; i <= NL; i++) {
    TEXTLINE[i] = 0
  }
  for (i = 1; i <= NL; i++) {
    line = LINE[i]
    p = index(line, "<<")
    if (p == 0 || substr(line, p, 3) == "<<<") continue
    rest = substr(line, p + 2)
    if (substr(rest, 1, 1) == "-") rest = substr(rest, 2)
    sub(/^[ \t]*/, "", rest)
    if (substr(rest, 1, 1) == Q || substr(rest, 1, 1) == DQ) rest = substr(rest, 2)
    delim = ""
    for (c = 1; c <= 64 && c <= length(rest); c++) {
      ch = substr(rest, c, 1)
      if (ch == Q || ch == DQ || ch == " " || ch == ";" || ch == "|" || ch == "&" || ch == ")" || ch == "<" || ch == ">") break
      delim = delim ch
    }
    if (delim == "") continue
    fb = feeder(substr(line, 1, p - 1))
    end = 0
    for (j = i + 1; j <= NL; j++) { t = LINE[j]; sub(/^[ \t]+/, "", t); sub(/[ \t]+$/, "", t); if (t == delim) { end = j; break } }
    if (end == 0 || !(fb in HEREDOC_TEXT)) continue
    for (j = i + 1; j < end; j++) TEXTLINE[j] = 1
  }

  # The words of every command line, in one list; a segment is a run of words between ; & | ( ) { }.
  NA = 0; NS = 0
  for (i = 1; i <= NL; i++) {
    if (TEXTLINE[i]) continue
    t = stripped(LINE[i])
    gsub(BT, " ; ", t)
    gsub(/[;&|(){}]/, " ; ", t)
    n = split(t, W, " ")
    start = NA + 1
    for (k = 1; k <= n; k++) {
      if (length(W[k]) > 4096) deny("toolarge")
      NA++
      if (NA > MAXW) deny("toolarge")
      AW[NA] = W[k]
      if (W[k] == ";") { if (NA > start) { NS++; SA[NS] = start; SB[NS] = NA - 1 }; start = NA + 1 }
    }
    if (NA >= start) { NS++; SA[NS] = start; SB[NS] = NA }
  }

  # A shell or xargs in the command may read what another command prints and run it: then no command
  # is only text.
  for (s = 1; s <= NS; s++) {
    i = command_word(SA[s], SB[s])
    if (i <= SB[s] && (base(AW[i]) in SHELLS)) NOEXEMPT = 1
    for (k = SA[s]; k <= SB[s]; k++) if (base(AW[k]) == "xargs" || AW[k] == "ev" "al") NOEXEMPT = 1
    for (k = SA[s]; k <= SB[s]; k++) if (index(AW[k], "<<<") == 1) NOEXEMPT = 1
  }
  if (!NOEXEMPT) for (s = 1; s <= NS; s++) {
    i = command_word(SA[s], SB[s])
    if (i <= SB[s] && (base(AW[i]) in SHELLS)) NOEXEMPT = 1
  }
  for (s = 1; s <= NS; s++) analyze_segment(s)

  # A call to the API of GitHub by any program: the host name is in a command, and so is a way to write.
  if (APIHOST && BADHOST) {
    for (i = 1; i <= NL; i++) {
      t = stripped(LINE[i])
      gsub(/[(),;]/, " ", t)
      n = split(t, W, " ")
      for (k = 1; k <= n; k++) {
        w = W[k]
        lw = tolower(w)
        if (length(w) > 4096) deny("toolarge")
        if (w == "POST" || w == "PUT" || w == "PATCH" || w == "DELETE" || w ~ /^--(data|request|method|post|body|form|json|upload-file)/ || lw ~ /(^|[.])(post|put|patch|delete)$/) GENW = 1
        if (substr(w, 1, 1) == "-" && substr(w, 2, 1) != "-") { cl = substr(w, 2); sub(/[^A-Za-z].*/, "", cl); if (cl ~ /[dFTX]/) GENW = 1 }
      }
    }
    if (GENW) {
      for (i = 1; i <= NL; i++) if (index(tolower(stripped(LINE[i])), "/reviews")) deny("review")
      if (REVMUT) deny("review")
      if (LABELLINE) deny("gate")
      if (MARKER) deny("verdict")
      if (BUILDER) deny("builder")
    }
  }
  for (p in FILES) print "file:" p
}
'

# The work is bounded inside awk (at most 20000 words, 50 calls of gh, input of at most 250000 bytes), so
# the guard always finishes well inside the hook's time limit; a hook that is cut off lets the call
# through, which is why it stops itself and blocks instead. An awk that fails blocks too.
OUT=$(printf '%s\n' "$CMD" | awk -v builder="$BUILDER" -v cwd="$CWD" "$BHT_AWK_COMMAND" 2>/dev/null)
STATUS=$?
[ "$STATUS" = 0 ] || block "$REASON_TOOLARGE"

# awk prints one code for what it refuses, or the body files the command names ("file:<path>").
set -f
NL='
'
IFS=$NL
CODE=
FILES=
for L in $OUT; do
  case $L in
    file:*) FILES="$FILES$NL${L#file:}" ;;
    *) [ -n "$CODE" ] || CODE=$L ;;
  esac
done
case $CODE in
  review) block "$REASON_REVIEW" ;;
  verdict) block "$REASON_VERDICT" ;;
  gate) block "$REASON_GATE" ;;
  builder) block "$REASON_BUILDER" ;;
  alias) block "$REASON_ALIAS" ;;
  selfedit) block "$REASON_SELFEDIT" ;;
  agentcli) block "$REASON_AGENTCLI" ;;
  toolarge) block "$REASON_TOOLARGE" ;;
esac

# The body files the command names: only a regular file is opened (a named pipe or a device would hang the
# guard), and only its last 200000 bytes are read. A named file that is missing, is not a regular file, is
# not readable or is larger than that cannot be judged, so the call is blocked.
for P in $FILES; do
  [ -f "$P" ] && [ -r "$P" ] || block "$REASON_TOOLARGE"
  BODY=$(tail -c 200001 "$P" 2>/dev/null | tr 'A-Z' 'a-z')
  [ "${#BODY}" -le 200000 ] || block "$REASON_TOOLARGE"
  case $BODY in
    *'bht-reviewer head='* | *'qa-report'*) block "$REASON_VERDICT" ;;
    *addpullrequestreview* | *submitpullrequestreview*) block "$REASON_REVIEW" ;;
  esac
done
exit 0
