#!/bin/sh
# PreToolUse on Edit|Write|MultiEdit. In a repo set up for the team, lint and formatter
# configuration is the person's: an agent fixes the code, not the rule, because an agent that may
# loosen a rule to get a green build will. Exit 2 blocks the call and stderr is the reason Claude
# is given; the reason names the override.
#
# - A repo is set up when .claude/bht-profile.json exists in the project folder or in a folder above
#   the file being edited. Anywhere else the guard does nothing and prints nothing.
# - It fails closed: in a set-up repo, when it cannot tell which file the edit is for (no awk, input
#   it cannot read, its helper missing), it blocks and names the override.
# - The file path is untrusted. It is compared as text and never run, expanded or printed.
# - It looks at the name as typed, at the real path it resolves to (symlinks followed), and, for a file
#   that exists, at what the file system says it is: a file that is the same file as a lint config
#   (-ef) is that config, whatever its name, so a name the file system folds (.eſlintrc, a Kelvin sign
#   in .husKy, an 8.3 short name) or a hard link does not get past. It ignores what Windows ignores at
#   the end of every name in the path (dots, spaces, a trailing backslash, an ":stream").
# - The project's own .claude/bht-profile.json counts as lint config too: its commands.lintFile is
#   run by lint-on-write.sh outside the permission check, so an agent's Edit or Write to it is blocked
#   like an edit to eslint.config.js.
# - Besides the config files it blocks anything in a .husky folder, the git-hook runners' own files
#   (.simple-git-hooks.*, lefthook.*) and an edit of package.json that adds, removes or changes lint
#   config: the eslintConfig key, or a prettier, stylelint, lint-staged, husky or simple-git-hooks key
#   holding an object, an array or (prettier only) a shared-config name. Only the lines the edit
#   changes count, and a changed line inside such a key counts too, so an edit that only adds a
#   dependency passes. Gaps, see docs/hooks.md.
# - BHT_ALLOW_LINT_CONFIG=1 in the environment lifts the guard for a deliberate change.
#
# Needs a POSIX shell, awk and tr. Reads stdin; writes nothing but the reason.

[ "${BHT_ALLOW_LINT_CONFIG:-0}" = 1 ] && exit 0

LC_ALL=C
export LC_ALL

case $0 in */*) HERE=${0%/*} ;; *) HERE=. ;; esac
BHT_PROJECT=
OVERRIDE='To lift the guard for a deliberate change, the person sets BHT_ALLOW_LINT_CONFIG=1 in the environment Claude Code starts from.'

block() {
  printf '%s\n' "Blocked by the bht-team lint-config guard: $1 $OVERRIDE" >&2
  exit 2
}

# The guard could not decide. Whether the repo is set up is all it can still ask, and only of the
# project folder, since the file is what it could not read.
undecided() {
  [ -f "${BHT_PROJECT:-${CLAUDE_PROJECT_DIR:-$PWD}}/.claude/bht-profile.json" ] || exit 0
  block "$1, so it cannot tell whether this edit changes lint or formatter configuration, and it blocks to be safe. An agent fixes the code, not the rule."
}

BHT_INPUT=$(cat 2>/dev/null)
# The JSON reader and path helpers every hook shares live in _hook-lib.sh, which ships beside this
# script in the team's scripts folder. HERE is that folder, taken from the path this script was started
# with ($0) and never from the hook input, so the input cannot point the hook at another file.
[ -r "$HERE/_hook-lib.sh" ] || undecided "its helper file _hook-lib.sh is missing"
. "$HERE/_hook-lib.sh"
bht_project_dir

bht_json_get tool_input.file_path || undecided "it could not read the file path from the hook input"
FILE=$BHT_VALUE
[ -n "$FILE" ] || undecided "the hook input names no file"

# The path as the edit tools will resolve it: a relative one against the working directory, then
# "//", "." and ".." taken out, so that eslint.config.js/. or .prettierrc// is the file it names.
case $FILE in
  /*) ;;
  *)
    if bht_json_get cwd; then BASE=$BHT_VALUE; else BASE=$PWD; fi
    FILE=$BASE/$FILE
    ;;
esac
bht_normalize "$FILE" || undecided "it could not resolve the file path"

PKG_INPUT_MAX=250000
TOOBIG=
TOOBIG_REASON='the edit to package.json is too large for the guard to judge in its time limit, and a guard that times out lets the edit through, so it blocks. Split the edit into smaller ones, or ask the person.'
REASON='the file being edited is lint or formatter configuration, and an agent fixes the code, not the rule. Fix the code so that it passes, or tell the person which rule should change and why.'

# Lint configuration file names, for the file-identity test: a name of this list in the file's own
# folder that is the same file as the one being edited makes it that config.
NAMES=
for base in eslint.config prettier.config stylelint.config lint-staged.config; do
  for ext in js cjs mjs ts cts mts; do NAMES="$NAMES $base.$ext"; done
done
for base in .eslintrc .stylelintrc .prettierrc .lintstagedrc; do
  NAMES="$NAMES $base"
  for ext in json json5 jsonc yaml yml toml js cjs mjs ts cts mts; do NAMES="$NAMES $base.$ext"; done
done
for ext in json js cjs mjs; do NAMES="$NAMES .simple-git-hooks.$ext simple-git-hooks.$ext"; done
NAMES="$NAMES .eslintignore .stylelintignore .prettierignore biome.json biome.jsonc .editorconfig .simple-git-hooks"
for base in lefthook .lefthook lefthook-local .lefthook-local; do
  for ext in yml yaml json toml; do NAMES="$NAMES $base.$ext"; done
done

# lower TEXT: LOWER becomes TEXT in lower case, because on a file system that ignores case
# ESLint.Config.JS is the same file as eslint.config.js.
lower() {
  LOWER=$(printf '%sx' "$1" | tr 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' 'abcdefghijklmnopqrstuvwxyz' 2>/dev/null) || LOWER=
  [ -n "$LOWER" ] || return 1
  LOWER=${LOWER%x}
}

# trim_tail TEXT: TRIMMED is TEXT without the dots, spaces and backslashes Windows ignores at the end
# of a name, so that eslint.config.js\. and eslint.config.js. are the file eslint.config.js.
trim_tail() {
  TRIMMED=$1
  while :; do
    case $TRIMMED in
      *[.\ ]) TRIMMED=${TRIMMED%?} ;;
      *'\') TRIMMED=${TRIMMED%?} ;;
      *) break ;;
    esac
  done
}

# text_path PATH: TEXT becomes PATH as Windows reads it: a backslash is a separator, and every name
# in it loses its trailing dots and spaces and its ":stream" (not only the last: .husky./pre-commit).
text_path() {
  rest=$(printf '%sx' "$1" | tr '\\' / 2>/dev/null) || undecided "it could not compare the file name"
  rest=${rest%x}
  TEXT=
  LASTEMPTY=
  while :; do
    case $rest in
      */*) part=${rest%%/*}; rest=${rest#*/}; more=1 ;;
      *) part=$rest; rest=; more= ;;
    esac
    part=${part%%:*}
    trim_tail "$part"
    [ -z "$TRIMMED" ] || TEXT=$TEXT/$TRIMMED
    [ -n "$more" ] || { [ -n "$TRIMMED" ] || LASTEMPTY=1; break; }
  done
}

# The package.json check, in awk: reads the hook input, finds what the edit changes (Edit and
# MultiEdit: each old_string against its new_string; Write: content against the file on disk, which
# is named in the environment as BHT_DISK) and exits 0 when that changes lint config, 1 when it does
# not, 2 when it cannot tell. Only the changed lines count; a changed line also counts when it sits
# inside a lint key of the file on disk, even though it does not name the key.
BHT_AWK_PKG='
BEGIN { MAXDISK = 120000 }
function trim(s) { gsub(/^[ \t\r]+|[ \t\r]+$/, "", s); return s }
function odd(s) { return match(s, /\\+$/) && RLENGTH % 2 == 1 }

function jdec(raw,    n, A, i, p, c, cp, lo, k, O) {
  n = split(raw, A, "\\")
  k = 1; O[1] = A[1]
  for (i = 2; i <= n; i++) {
    p = A[i]
    if (p == "") { O[++k] = "\\"; i++; if (i <= n) O[++k] = A[i]; continue }
    c = substr(p, 1, 1)
    if (c == "u") {
      cp = (length(p) >= 5) ? hexval(substr(p, 2, 4)) : -1
      if (cp >= 55296 && cp <= 56319 && i < n && substr(A[i + 1], 1, 1) == "u") {
        lo = hexval(substr(A[i + 1], 2, 4))
        if (lo >= 56320 && lo <= 57343) { cp = 65536 + (cp - 55296) * 1024 + (lo - 56320); i++; p = A[i] }
      }
      if (cp < 0) { O[++k] = "?" substr(p, 2); continue }
      O[++k] = utf8(cp) substr(p, 6)
      continue
    }
    if (c == "n") c = "\n"; else if (c == "t") c = "\t"; else if (c == "r") c = "\r"
    else if (c == "b") c = "\b"; else if (c == "f") c = "\f"
    O[++k] = c substr(p, 2)
  }
  return joinparts(O, k, "")
}

function lintkey(k) {
  return k == "eslintConfig" || k == "prettier" || k == "stylelint" || k == "lint-staged" || k == "husky" || k == "simple-git-hooks"
}

# Does the text, read as JSON, hold lint config? Looks for the keys (any white space around the colon),
# a \u escape in a key (a way to spell a key name without writing it), and a prettier value that is a
# shared-config name rather than a version.
function lintchange(t,    s, m) {
  if (t ~ /"eslintConfig"[ \t\r\n]*:/) return 1
  if (t ~ /"(prettier|stylelint|lint-staged|husky|simple-git-hooks)"[ \t\r\n]*:[ \t\r\n]*[{[]/) return 1
  if (t ~ /"[^"\n]*\\u[0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][^"\n]*"[ \t\r\n]*:/) return 1
  s = t
  while (match(s, /"prettier"[ \t\r\n]*:[ \t\r\n]*"[^"\n]*"/)) {
    m = substr(s, RSTART, RLENGTH)
    s = substr(s, RSTART + RLENGTH)
    sub(/^"prettier"[ \t\r\n]*:[ \t\r\n]*"/, "", m); sub(/"$/, "", m)
    if (m !~ /^([~<>=*0-9^]|latest$|next$|workspace:|n[p]m:|catalog:|link:|file:|git[+:]|github:|https?:)/ && m !~ / /) return 1
  }
  return 0
}

# One pass over the JSON text on disk: RGS[r] and RGE[r] are the first and last position of each
# region that is the value (an object or an array) of a lint key, in order, outermost only. Linear in
# the text, so judging any number of changed lines against it stays linear.
function buildmap(text,    i, n, c, d, cnt, pend, j, key, k, stk, ch) {
  n = length(text); d = 0; cnt = 0; pend = 0; NREG = 0
  for (i = 1; i <= n; i++) {
    c = substr(text, i, 1)
    if (c == "\"") {
      j = i + 1; key = ""
      while (j <= n) {
        ch = substr(text, j, 1)
        if (ch == "\\") { key = key substr(text, j, 2); j += 2; continue }
        if (ch == "\"") break
        key = key ch; j++
      }
      k = j + 1
      while (k <= n && substr(text, k, 1) ~ /[ \t\r\n]/) k++
      pend = (substr(text, k, 1) == ":") ? (lintkey(key) || key ~ /\\u/) : 0
      i = j
      continue
    }
    if (c == "{" || c == "[") { d++; stk[d] = pend; if (pend) { if (cnt == 0) RGS[++NREG] = i; cnt++ } pend = 0 }
    else if (c == "}" || c == "]") { if (d > 0) { if (stk[d]) { cnt--; if (cnt == 0) RGE[NREG] = i } d-- } }
    else if (c != ":" && c != "," && c !~ /[ \t\r\n]/) pend = 0
  }
  if (cnt > 0) RGE[NREG] = n
  MAPPED = 1
}

# Is position a (1-based) inside a lint key region of the text mapped by buildmap? Binary search.
function inregion(a,    lo, hi, mid) {
  lo = 1; hi = NREG
  while (lo < hi) {
    mid = int((lo + hi + 1) / 2)
    if (RGS[mid] < a) lo = mid; else hi = mid - 1
  }
  return NREG > 0 && RGS[lo] < a && a <= RGE[lo]
}

# The lines of old that are not in new, and the lines of new that are not in old, one per line.
function changedlines(old, new,    no, nn, OL, NL, OS, NS, i, k, CH) {
  no = split(old, OL, "\n"); nn = split(new, NL, "\n")
  for (i = 1; i <= no; i++) OS[trim(OL[i])] = 1
  for (i = 1; i <= nn; i++) NS[trim(NL[i])] = 1
  k = 0
  for (i = 1; i <= no; i++) if (!(trim(OL[i]) in NS)) CH[++k] = OL[i]
  for (i = 1; i <= nn; i++) if (!(trim(NL[i]) in OS)) CH[++k] = NL[i]
  if (k == 0) return ""
  return joinparts(CH, k, "\n") "\n"
}

# One edit: do its changed lines hold lint config, or does a changed line sit inside a lint key on disk?
function pair(old, new,    no, nn, OL, NL, OS, NS, OF, LI, i, off, a, p, prev, t) {
  if (lintchange(changedlines(old, new))) return 1
  if (!DISKOK || old == "") return 0
  a = index(DISK, old)
  if (a == 0) return 0
  if (!MAPPED) buildmap(DISK)
  no = split(old, OL, "\n"); nn = split(new, NL, "\n")
  off = 1
  for (i = 1; i <= no; i++) { t = trim(OL[i]); OS[t] = 1; if (!(t in LI)) LI[t] = i; OF[i] = off; off += length(OL[i]) + 1 }
  for (i = 1; i <= nn; i++) NS[trim(NL[i])] = 1
  for (i = 1; i <= no; i++) {
    if (trim(OL[i]) in NS) continue
    p = a + OF[i] - 1 + match(OL[i], /[^ \t]/) - 1
    if (inregion(p)) return 1
  }
  prev = a
  for (i = 1; i <= nn; i++) {
    t = trim(NL[i])
    if (t in OS) prev = a + OF[LI[t]] - 1 + length(OL[LI[t]])
    else if (inregion(prev + 1)) return 1
  }
  return 0
}

END {
  r = joinparts(LINE, NR, " ")
  np = split(r, P, "\"")
  if (np % 2 == 0) exit 2
  i = 2; k = 0
  while (i <= np) {
    m = 1; SP[1] = P[i]
    while (i < np && odd(P[i])) { i++; SP[++m] = P[i] }
    k++; STR[k] = joinparts(SP, m, "\""); OUT[k] = P[i + 1]; i += 2
    delete SP
  }
  last = ""
  for (i = 1; i <= k; i++) {
    if (OUT[i] ~ /^[ \t\r\n]*:/) { last = jdec(STR[i]); continue }
    if (last == "old_string") OLDS[++no] = jdec(STR[i])
    else if (last == "new_string") NEWS[++nn] = jdec(STR[i])
    else if (last == "content") CONT[++ncont] = jdec(STR[i])
    last = ""
  }
  DISK = ""; DISKOK = 0
  f = ENVIRON["BHT_DISK"]
  if (f != "") {
    nd = 0
    while ((getline line < f) > 0) DL[++nd] = line
    close(f)
    if (nd > 0) { DISK = joinparts(DL, nd, "\n"); DISKOK = 1 }
    if (length(DISK) > MAXDISK) exit 3
  }
  if (no == 0 && ncont == 0) exit 2
  if (ncont > 0) {
    for (i = 1; i <= ncont; i++) {
      if (!DISKOK) { if (lintchange(CONT[i])) exit 0 }
      else if (pair(DISK, CONT[i])) exit 0
    }
  }
  if (no != nn) {
    all = ""
    for (i = 1; i <= no; i++) all = all OLDS[i] "\n"
    for (i = 1; i <= nn; i++) all = all NEWS[i] "\n"
    if (lintchange(all)) exit 0
    if (no + nn > 0) exit 0
  }
  for (i = 1; i <= no && no == nn; i++) if (pair(OLDS[i], NEWS[i])) exit 0
  exit 1
}
'

# package_json_changes_lint DISKFILE: true unless the edit provably leaves lint config alone.
package_json_changes_lint() {
  # Over the cap the hook would take longer than its time limit allows, and a hook that times out
  # lets the edit through, so it blocks instead (measured: 3000 changed lines in about a second).
  if [ "${#BHT_INPUT}" -gt "$PKG_INPUT_MAX" ]; then TOOBIG=1; return 0; fi
  printf '%s' "$BHT_INPUT" | BHT_DISK=$1 awk "$BHT_AWK_LIB$BHT_AWK_PKG" 2>/dev/null
  pkg_status=$?
  [ "$pkg_status" -eq 3 ] && TOOBIG=1
  [ "$pkg_status" -ne 1 ]
}

# is_lint_name TEXTPATH: true when the last name of the text path is a lint or git-hook config, or the
# path runs through a .husky folder. Sets KIND to "package" for package.json (its content decides).
is_lint_name() {
  KIND=
  lower "$1" || undecided "it could not compare the file name"
  case $LOWER in
    */.husky/*) return 0 ;;
    # The project's profile is lint config: its commands.lintFile runs outside the permission check.
    */.claude/bht-profile.json | .claude/bht-profile.json) return 0 ;;
  esac
  NAME=${LOWER##*/}
  [ -n "$NAME" ] || undecided "the file path names no file"
  case $NAME in
    eslint.config.* | .eslintrc | .eslintrc.* | .eslintignore) return 0 ;;
    stylelint.config.* | .stylelintrc | .stylelintrc.* | .stylelintignore) return 0 ;;
    prettier.config.* | .prettierrc | .prettierrc.* | .prettierignore) return 0 ;;
    biome.json | biome.jsonc | .editorconfig) return 0 ;;
    lint-staged.config.* | .lintstagedrc | .lintstagedrc.*) return 0 ;;
    .simple-git-hooks | .simple-git-hooks.* | simple-git-hooks.*) return 0 ;;
    lefthook.* | .lefthook.* | lefthook-local.* | .lefthook-local.*) return 0 ;;
    package.json) KIND=package; return 0 ;;
  esac
  return 1
}

# is_same_file REAL: true when the file REAL (a real, normalized path that exists) is the same file
# as a lint config in its folder, or sits under a folder that is the same folder as a .husky beside it.
# Sets KIND as is_lint_name does. This is what a file system that folds names (Unicode, case, 8.3
# short names) or a hard link cannot get past.
is_same_file() {
  KIND=
  [ -e "$1" ] || return 1
  sf_dir=${1%/*}
  [ -n "$sf_dir" ] || sf_dir=/
  for sf_name in package.json $NAMES; do
    if [ "$1" -ef "$sf_dir/$sf_name" ]; then
      [ "$sf_name" = package.json ] && KIND=package
      return 0
    fi
  done
  sf_up=$sf_dir
  while [ "$sf_up" != / ] && [ -n "$sf_up" ]; do
    sf_parent=${sf_up%/*}
    [ -n "$sf_parent" ] || sf_parent=/
    [ "$sf_up" -ef "${sf_parent%/}/.husky" ] && return 0
    [ "$1" -ef "$sf_up/.claude/bht-profile.json" ] && return 0
    sf_up=$sf_parent
  done
  return 1
}

# folds_into_config REAL: true when REAL (which need not exist) has a non-ASCII byte in its name and
# its folder holds a lint config or a .husky folder, or a folder in its path has one and sits beside a
# .husky folder: the names a file system folds to a config's, for a file that is not there yet.
folds_into_config() {
  fc_dir=${1%/*}
  [ -n "$fc_dir" ] || fc_dir=/
  case ${1##*/} in
    *[![:print:]]*)
      [ -d "$fc_dir/.husky" ] && return 0
      for fc_name in package.json $NAMES; do [ -e "$fc_dir/$fc_name" ] && return 0; done
      ;;
  esac
  fc_up=$fc_dir
  while [ "$fc_up" != / ] && [ -n "$fc_up" ]; do
    fc_parent=${fc_up%/*}
    [ -n "$fc_parent" ] || fc_parent=/
    case ${fc_up##*/} in
      *[![:print:]]*) [ -d "${fc_parent%/}/.husky" ] && return 0 ;;
    esac
    fc_up=$fc_parent
  done
  return 1
}

# real_path PATH: RESOLVED becomes PATH with every symlink followed, in its folders and in the file
# itself, so a link named notes.txt that points at eslint.config.js is that file. A path that does not
# exist (yet) is kept as it is. Uses readlink when there is one, else ls -ld.
real_path() {
  rp=$1
  hops=0
  while :; do
    dir=${rp%/*}
    base=${rp##*/}
    [ -n "$dir" ] || dir=/
    if [ -d "$dir" ]; then
      rd=$(cd -P -- "$dir" 2>/dev/null && { /bin/pwd -P 2>/dev/null || pwd -P; }) || return 1
      case $rd in /) rp=/$base ;; *) rp=$rd/$base ;; esac
    fi
    [ -L "$rp" ] || break
    hops=$((hops + 1))
    [ "$hops" -le 40 ] || return 1
    if command -v readlink >/dev/null 2>&1; then
      link=$(readlink -- "$rp" 2>/dev/null) || return 1
    else
      # ls -ld prints "... NAME -> TARGET": take what follows exactly this name and arrow.
      link=$(ls -ld -- "$rp" 2>/dev/null) || return 1
      case $link in
        *" $rp -> "*) link=${link#*" $rp -> "} ;;
        *) return 1 ;;
      esac
    fi
    [ -n "$link" ] || return 1
    case $link in
      /*) rp=$link ;;
      *) rp=${rp%/*}/$link ;;
    esac
    bht_normalize "$rp" || return 1
    rp=$BHT_PATH
  done
  RESOLVED=$rp
}

ORIGINAL=$BHT_PATH
RESOLVED=$ORIGINAL
# A path that cannot be followed (a loop of links) is judged as typed; the real path adds a second look.
real_path "$ORIGINAL" || RESOLVED=$ORIGINAL

# judge TYPED REAL: true when the edit is to lint config, by the name as typed (read as Windows would),
# by what the file system says the file is, or by a name that folds into a config's.
judge() {
  text_path "$1"
  [ -z "$LASTEMPTY" ] || undecided "the file path names no file"
  if is_lint_name "$TEXT"; then
    [ "$KIND" = package ] || return 0
    package_json_changes_lint "$2" && return 0
    return 1
  fi
  if is_same_file "$2"; then
    [ "$KIND" = package ] || return 0
    package_json_changes_lint "$2" && return 0
    return 1
  fi
  folds_into_config "$2" && return 0
  return 1
}

SETUP=
[ -f "$BHT_PROJECT/.claude/bht-profile.json" ] && SETUP=1
for CANDIDATE in "$ORIGINAL" "$RESOLVED"; do
  judge "$CANDIDATE" "$RESOLVED" || continue
  [ -z "$TOOBIG" ] || REASON=$TOOBIG_REASON
  [ -n "$SETUP" ] && block "$REASON"
  # Not in a set-up project folder: the repo the file itself sits in may still be one.
  [ "${#CANDIDATE}" -le "$BHT_PATH_MAX" ] || continue
  bht_profile_above "${CANDIDATE%/*}" && block "$REASON"
done
exit 0
