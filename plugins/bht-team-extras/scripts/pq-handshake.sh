#!/usr/bin/env bash
# Report which TLS key-exchange group each endpoint negotiates with this computer. Report only:
# it opens one TLS connection per endpoint, sends no application data, writes no file, and exits 0
# unless it is misused (exit 2).
#
# Usage: pq-handshake.sh [--postgres] <host[:port]>...
#   Port 443 unless given. Port 5432, or --postgres, starts TLS the way Postgres does (STARTTLS).
#   Give it only hosts the repo's base branch already names; never one a diff adds (see the
#   security-standards skill, "Post-quantum").
#
# One line per endpoint: the key exchange (post-quantum, classical only, or no TLS 1.3), then the
# certificate result. Needs OpenSSL 3.5 or newer: older ones do not offer X25519MLKEM768, so their
# result says nothing about the endpoint. The group is what was negotiated between THIS computer and
# the endpoint. Only OpenSSL's own summary (stderr) is read; what the server sends is never printed.
set -u
export LC_ALL=C
die() { echo "pq-handshake.sh: $*" >&2; exit 2; }
postgres=0
if [ "${1:-}" = --postgres ]; then postgres=1; shift; fi
[ $# -ge 1 ] || die "usage: pq-handshake.sh [--postgres] <host[:port]>..."
command -v openssl >/dev/null 2>&1 || die "openssl is not installed"
vline=$(openssl version)
case $vline in "OpenSSL "*) ;; *) die "this openssl is not OpenSSL ($vline); OpenSSL 3.5 or newer is needed" ;; esac
ver=$(printf '%s\n' "$vline" | awk '{print $2}')
major=${ver%%.*}; rest=${ver#*.}; minor=${rest%%.*}
if ! [[ $major =~ ^[0-9]+$ && $minor =~ ^[0-9]+$ ]] || [ "$major" -lt 3 ] || { [ "$major" -eq 3 ] && [ "$minor" -lt 5 ]; }; then
  die "this openssl is $ver; 3.5 or newer is needed to offer X25519MLKEM768"
fi
T=""
if command -v timeout >/dev/null 2>&1; then T="timeout 20"
elif command -v gtimeout >/dev/null 2>&1; then T="gtimeout 20"
else die "no timeout or gtimeout on this computer; a connection would have no time limit"; fi
clean() { tr -cd '[:print:]'; }
for ep in "$@"; do
  if ! [[ $ep =~ ^([A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?)(:([0-9]{1,5}))?$ ]]; then
    printf 'skipped (not a host or host:port): %q\n' "$ep"; continue
  fi
  host=${BASH_REMATCH[1]}; port=${BASH_REMATCH[4]:-443}
  extra=()
  { [ "$port" = 5432 ] || [ "$postgres" = 1 ]; } && extra=(-starttls postgres)
  out=$($T openssl s_client -connect "$host:$port" -servername "$host" -tls1_3 -brief -verify_hostname "$host" ${extra[@]+"${extra[@]}"} </dev/null 2>&1 >/dev/null)
  proto=$(printf '%s\n' "$out" | sed -n 's/^Protocol version: //p' | head -1 | clean)
  neg=$(printf '%s\n' "$out" | sed -n 's/^Negotiated TLS1.3 group: //p' | head -1 | clean)
  temp=$(printf '%s\n' "$out" | sed -n -e 's/^Peer Temp Key: //p' -e 's/^Server Temp Key: //p' | head -1 | clean)
  if [ "$proto" != TLSv1.3 ]; then
    echo "$host:$port: no TLS 1.3 handshake (${proto:-no TLS 1.3 session})"; continue
  fi
  if [ -n "$neg" ]; then
    case $neg in
      *MLKEM*) kx="post-quantum ($neg)" ;;
      *) kx="classical only ($neg)" ;;
    esac
  elif [ -n "$temp" ]; then
    case $temp in
      ECDH,\ *) g=${temp#ECDH, }; g=${g%%,*} ;;
      *) g=${temp%%,*} ;;
    esac
    kx="classical only ($g)"
  else
    kx="TLS 1.3, group not reported"
  fi
  if printf '%s\n' "$out" | grep -q '^Verification: OK'; then cert="certificate ok"
  elif printf '%s\n' "$out" | grep -q '^Verification error: '; then
    cert="certificate NOT verified ($(printf '%s\n' "$out" | sed -n 's/^Verification error: //p' | head -1 | clean))"
  else cert="certificate not checked"; fi
  echo "$host:$port: $kx; $cert"
done
