#!/bin/sh
# Sourced by the hook scripts. It needs a POSIX shell and awk and nothing else: no python3, node, jq
# or package manager, because a hook runs on every computer the plugin is installed on and must not
# ask for a tool the session does not already have.
#
# Everything a hook reads is untrusted: the file paths and commands in its input came from a model,
# and a model may have taken them from an issue. So nothing here uses eval, every expansion is
# quoted, and a value from the input is only ever handled as data: compared, or passed on as one
# argument. awk runs with LC_ALL=C so that it works on bytes and a name that is not valid UTF-8
# cannot stop it.

# One line on stderr. With exit 0, Claude Code writes a hook's stderr to its debug log and shows it
# to nobody, which is the "log one line and let the action through" of the hooks that fail open.
bht_log() {
  printf '%s\n' "bht-team hook $1: $2" >&2
}

# --- awk: reading JSON ---------------------------------------------------------------------------
# The whole input is read first, then walked once (scan). Two things shape the code:
#
# - Time. A hook that runs past its time limit is cut off and the action goes through, so input
#   built to be slow would be a way past the guard. Every step is therefore one pass over the text:
#   index, a split on one character, and a join in pairs. Nothing takes one character at a time
#   from a long string, and nothing runs a pattern over one: in the awk that macOS ships, each of
#   those steps costs the whole string again.
# - Structure. scan first swaps every escaped backslash and every escaped quote for a marker byte,
#   so each double quote that is left opens or closes a string. A quote, a brace or a key inside a
#   string is then never taken for structure, and a key counts only at the exact path asked for
#   (tool_input.file_path, not a file_path somewhere deeper or inside an array).
#
# One rule follows from the awk that macOS ships: a split on one character also splits at every
# newline there. So no string that is split holds a newline: JSON is joined with spaces between its
# lines (a newline between two JSON tokens is only white space), and other text is handled a line
# at a time.
BHT_AWK_LIB='
BEGIN {
  SOH = sprintf("%c", 1)
  STX = sprintf("%c", 2)
  SEP[1] = ","; SEP[2] = ":"; SEP[3] = "{"; SEP[4] = "}"; SEP[5] = "["; SEP[6] = "]"; SEP[7] = " "; SEP[8] = "\r"
}
{ LINE[NR] = $0 }

# A[1..n] joined with sep between the pieces. Joined in pairs, so many pieces do not cost many copies.
function joinparts(A, n, sep,    w, i) {
  if (n == 0) return ""
  for (w = 1; w < n; w *= 2)
    for (i = 1; i + w <= n; i += 2 * w) { A[i] = A[i] sep A[i + w]; delete A[i + w] }
  return A[1]
}

# s with every character c replaced by e. s holds no newline.
function repl(s, c, e,    n, A) {
  if (index(s, c) == 0) return s
  n = split(s, A, c)
  return joinparts(A, n, e)
}

function hexval(h,    i, v, d) {
  v = 0
  for (i = 1; i <= length(h); i++) {
    d = index("0123456789abcdef", tolower(substr(h, i, 1)))
    if (d == 0) return -1
    v = v * 16 + d - 1
  }
  return v
}

function utf8(cp) {
  if (cp < 128) return sprintf("%c", cp)
  if (cp < 2048) return sprintf("%c%c", 192 + int(cp / 64), 128 + cp % 64)
  if (cp < 65536) return sprintf("%c%c%c", 224 + int(cp / 4096), 128 + int(cp / 64) % 64, 128 + cp % 64)
  return sprintf("%c%c%c%c", 240 + int(cp / 262144), 128 + int(cp / 4096) % 64, 128 + int(cp / 64) % 64, 128 + cp % 64)
}

# A piece of a string as scan keeps it, with its two markers turned back into the characters they
# stand for.
function unmark(p) {
  return repl(repl(p, SOH, "\\"), STX, "\"")
}

# A string as scan keeps it (markers for the escaped backslash and quote, every other escape as
# written) turned into its bytes. DECODE_BAD is set for an escape JSON does not have, half a
# surrogate pair, or a NUL, which no path or command can hold.
function decode(r,    n, A, i, p, c, cp, lo) {
  DECODE_BAD = 0
  if (index(r, "\\") == 0) return unmark(r)
  n = split(r, A, "\\")
  A[1] = unmark(A[1])
  for (i = 2; i <= n; i++) {
    p = A[i]
    c = substr(p, 1, 1)
    if (c == "u") {
      cp = (length(p) >= 5) ? hexval(substr(p, 2, 4)) : -1
      if (cp >= 55296 && cp <= 56319) {
        lo = (length(p) == 5 && i < n && substr(A[i + 1], 1, 1) == "u" && length(A[i + 1]) >= 5) ? hexval(substr(A[i + 1], 2, 4)) : -1
        if (lo < 56320 || lo > 57343) { DECODE_BAD = 1; return "" }
        cp = 65536 + (cp - 55296) * 1024 + (lo - 56320)
        A[i] = ""
        i++
        p = A[i]
      } else if (cp <= 0 || (cp >= 56320 && cp <= 57343)) { DECODE_BAD = 1; return "" }
      A[i] = utf8(cp) unmark(substr(p, 6))
      continue
    }
    if (c == "n") c = "\n"
    else if (c == "t") c = "\t"
    else if (c == "r") c = "\r"
    else if (c == "b") c = "\b"
    else if (c == "f") c = "\f"
    else if (c != "/") { DECODE_BAD = 1; return "" }
    A[i] = c unmark(substr(p, 2))
  }
  return joinparts(A, n, "")
}

# A string as scan keeps it, written back the way JSON had it.
function rawjson(r) {
  return repl(repl(r, SOH, "\\\\"), STX, "\\\"")
}

# One line of text (no newline in it) made safe to stand inside a JSON string.
function jescape(s,    i, c) {
  s = repl(s, "\\", "\\\\")
  s = repl(s, "\"", "\\\"")
  s = repl(s, "\t", "\\t")
  s = repl(s, "\r", "\\r")
  for (i = 1; i < 32; i++) {
    c = sprintf("%c", i)
    if (index(s, c)) s = repl(s, c, sprintf("\\u%04x", i))
  }
  return s
}

function note(type, raw,    path) {
  path = (DEPTH == 0) ? "" : CUR[DEPTH]
  if (path in WANT) { SEEN[path]++; TYPE[path] = type; RAW[path] = raw }
}

function closed() {
  NX = (DEPTH == 0) ? "end" : "ce"
}

# One piece of JSON that is not a string: a brace, a bracket, a colon, a comma, or true, false,
# null or a number. NX says what may come next: v a value, ve a value or the end of the array,
# k a key, ke a key or the end of the object, c a colon, ce a comma or an end, end nothing more.
function token(c) {
  if (c == "{" || c == "[") {
    if (NX != "v" && NX != "ve") return 0
    note("c", "")
    BASE[DEPTH + 1] = (DEPTH == 0) ? "" : CUR[DEPTH]
    DEPTH++
    CUR[DEPTH] = "\n"
    if (c == "{") { KIND[DEPTH] = "o"; NX = "ke" } else { KIND[DEPTH] = "a"; NX = "ve" }
    return 1
  }
  if (c == "}" || c == "]") {
    if (DEPTH < 1) return 0
    if (c == "}" && (KIND[DEPTH] != "o" || (NX != "ke" && NX != "ce"))) return 0
    if (c == "]" && (KIND[DEPTH] != "a" || (NX != "ve" && NX != "ce"))) return 0
    DEPTH--
    closed()
    return 1
  }
  if (c == ":") {
    if (NX != "c") return 0
    NX = "v"
    return 1
  }
  if (c == ",") {
    if (NX != "ce") return 0
    NX = (KIND[DEPTH] == "o") ? "k" : "v"
    return 1
  }
  if (NX != "v" && NX != "ve") return 0
  if (length(c) > 400 || c !~ /^(true|false|null|-?(0|[1-9][0-9]*)([.][0-9]+)?([eE][-+]?[0-9]+)?)$/) return 0
  note("l", c)
  closed()
  return 1
}

# The text between two strings, taken apart one separator at a time (SEP, in BEGIN): each level
# splits on one character and hands the pieces to the next, so the cost is the length of the text
# however many braces or commas it holds. Levels 1 to 6 are JSON punctuation and are tokens
# themselves; 7 and 8 are white space.
function outside(seg, lvl,    c, n, T, k) {
  if (seg == "") return 1
  if (lvl > 8) return token(seg)
  c = SEP[lvl]
  if (lvl != 7 && index(seg, c) == 0) return outside(seg, lvl + 1)
  n = split(seg, T, c)
  for (k = 1; k <= n; k++) {
    if (k > 1 && lvl <= 6 && !token(c)) return 0
    if (!outside(T[k], lvl + 1)) return 0
  }
  return 1
}

# A string: a key when the object expects one, else a value.
function string(p,    key) {
  if (NX == "k" || NX == "ke") {
    key = decode(p)
    if (DECODE_BAD || index(key, ".") || index(key, "\n") || substr(BASE[DEPTH], 1, 1) == "\n") CUR[DEPTH] = "\n"
    else CUR[DEPTH] = (DEPTH == 1) ? key : BASE[DEPTH] "." key
    NX = "c"
    return 1
  }
  if (NX != "v" && NX != "ve") return 0
  note("s", p)
  closed()
  return 1
}

# Walks the JSON text of the input. For each path in WANT (keys joined by a dot) it records
# SEEN[path] (how many times the path occurs), TYPE[path] ("s" a string, "l" true, false, null or a
# number, "c" an object or an array) and RAW[path] (the string, for decode or rawjson; or the
# literal). A member of an array, and a key that itself holds a dot, never match a path. Returns 1
# when the input is one JSON value. Input that holds one of the two marker bytes is refused: JSON
# allows neither of them bare.
function scan(    s, nb, B, i, np, P) {
  s = joinparts(LINE, NR, " ")
  if (index(s, SOH) || index(s, STX)) return 0
  if (index(s, "\\")) {
    nb = split(s, B, "\\")
    for (i = 2; i <= nb; i++) {
      if (B[i] == "") {
        # Two backslashes in a row are one escaped backslash; the piece after them is plain text.
        if (i == nb) return 0
        B[i] = SOH
        i++
      } else if (substr(B[i], 1, 1) == "\"") B[i] = STX substr(B[i], 2)
      else B[i] = "\\" B[i]
    }
    s = joinparts(B, nb, "")
  }
  np = split(s, P, "\"")
  if (np % 2 == 0) return 0
  DEPTH = 0
  NX = "v"
  for (i = 1; i <= np; i++) {
    if (i % 2) {
      if (P[i] == ":" || P[i] == ",") { if (!token(P[i])) return 0 }
      else if (!outside(P[i], 1)) return 0
    } else if (!string(P[i])) return 0
  }
  return (DEPTH == 0 && NX == "end")
}
'

# Prints the string at the path `want`, decoded. Exit 3: no such key. 4: the input is not JSON.
# 5: the value is not a string, or not one a path or a command can be. 6: the key occurs twice.
BHT_AWK_GET='
END {
  WANT[want] = 1
  if (!scan()) exit 4
  if (SEEN[want] == 0) exit 3
  if (SEEN[want] > 1) exit 6
  if (TYPE[want] != "s") exit 5
  v = decode(RAW[want])
  if (DECODE_BAD) exit 5
  ORS = ""
  print v
}
'

# Reads an absolute path followed by one "x" and prints it with "//", "." and ".." resolved, by the
# text alone: the file system is not asked, so a link is not followed and nothing has to exist.
# A name may hold a newline, so a name is put together from the pieces the input lines cut it into.
BHT_AWK_NORMALIZE='
function push(c) {
  if (c == "" || c == ".") return
  if (c == "..") { if (top > 0) top--; return }
  S[++top] = c
}
END {
  if (NR == 0) exit 3
  LINE[NR] = substr(LINE[NR], 1, length(LINE[NR]) - 1)
  if (substr(LINE[1], 1, 1) != "/") exit 3
  top = 0
  held = 0
  for (j = 1; j <= NR; j++) {
    m = split(LINE[j], C, "/")
    if (m == 0) { m = 1; C[1] = "" }
    for (i = 1; i <= m; i++) {
      if (i > 1) { push(joinparts(NAME, held, "\n")); held = 0 }
      NAME[++held] = C[i]
    }
  }
  push(joinparts(NAME, held, "\n"))
  out = "/" joinparts(S, top, "/")
  ORS = ""
  print out
}
'

# Prints stdin, cut to `max` bytes, as the inside of a JSON string.
BHT_AWK_ESCAPE='
END {
  n = 0
  left = max
  for (i = 1; i <= NR && left > 0; i++) {
    l = LINE[i]
    if (length(l) > left) l = substr(l, 1, left)
    left -= length(l) + 1
    OUT[++n] = jescape(l)
  }
  ORS = ""
  print joinparts(OUT, n, "\\n")
}
'

# --- shell ---------------------------------------------------------------------------------------

# bht_json_get PATH: the string at PATH in $BHT_INPUT goes to BHT_VALUE. Returns awk's exit status
# (see BHT_AWK_GET), or 127 when there is no awk. The "x" keeps a newline at the end of a value from
# being dropped by the command substitution.
bht_json_get() {
  BHT_VALUE=$(
    printf '%s' "$BHT_INPUT" | LC_ALL=C awk -v want="$1" "$BHT_AWK_LIB$BHT_AWK_GET" 2>/dev/null
    bht_status=$?
    printf x
    exit "$bht_status"
  )
  bht_status=$?
  BHT_VALUE=${BHT_VALUE%x}
  return "$bht_status"
}

# bht_normalize PATH: BHT_PATH becomes PATH with "." and ".." resolved. Fails for a relative path.
bht_normalize() {
  BHT_PATH=$(
    printf '%sx' "$1" | LC_ALL=C awk "$BHT_AWK_LIB$BHT_AWK_NORMALIZE" 2>/dev/null
    bht_status=$?
    printf x
    exit "$bht_status"
  )
  bht_status=$?
  BHT_PATH=${BHT_PATH%x}
  return "$bht_status"
}

# bht_project_dir: BHT_PROJECT becomes the project folder: where the session started, as Claude Code
# exports it, else the working directory the hook input names, else the hook's own.
bht_project_dir() {
  BHT_PROJECT=${CLAUDE_PROJECT_DIR:-}
  if [ -z "$BHT_PROJECT" ] && bht_json_get cwd; then
    case $BHT_VALUE in /*) BHT_PROJECT=$BHT_VALUE ;; esac
  fi
  [ -n "$BHT_PROJECT" ] || BHT_PROJECT=$PWD
}

# bht_profile_above DIR: BHT_ROOT becomes the nearest folder, DIR or one above it, that holds
# .claude/bht-profile.json. DIR is absolute and already normalized. The file is not read: that it
# exists is the whole test of a repo set up for the team, so a profile of either version counts.
bht_profile_above() {
  bht_dir=$1
  while :; do
    if [ -f "$bht_dir/.claude/bht-profile.json" ]; then
      BHT_ROOT=$bht_dir
      return 0
    fi
    [ "$bht_dir" = / ] && return 1
    bht_dir=${bht_dir%/*}
    [ -n "$bht_dir" ] || bht_dir=/
  done
}

# The longest path a file can have on the systems Claude Code runs on. A longer one names no file
# the edit tools could reach, and walking up it would only spend the hook's time limit.
BHT_PATH_MAX=4096
