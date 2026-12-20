#!/usr/bin/env bash
# Report which TLS key-exchange group each endpoint negotiates with this computer. Report only:
# it opens one TLS connection per endpoint, sends nothing else, writes nothing and always exits 0
# unless it is misused (exit 2).
#
# Usage: pq-handshake.sh <host[:port]>...      (port 443 unless given; port 5432 is Postgres STARTTLS)
#
# Needs OpenSSL 3.5 or newer: older ones do not offer X25519MLKEM768, so the result would say
# nothing about the endpoint (the script says so and stops). The group named in the report is what
# was negotiated between THIS computer and the endpoint, not a property of the endpoint alone.
set -u
export LC_ALL=C
[ $# -ge 1 ] || { echo "usage: pq-handshake.sh <host[:port]>..." >&2; exit 2; }
command -v openssl >/dev/null 2>&1 || { echo "pq-handshake.sh: openssl is not installed" >&2; exit 2; }
ver=$(openssl version | awk '{print $2}')
major=${ver%%.*}; rest=${ver#*.}; minor=${rest%%.*}
if ! [[ $major =~ ^[0-9]+$ && $minor =~ ^[0-9]+$ ]] || [ "$major" -lt 3 ] || { [ "$major" -eq 3 ] && [ "$minor" -lt 5 ]; }; then
  echo "pq-handshake.sh: this openssl is $ver; 3.5 or newer is needed to offer X25519MLKEM768" >&2
  exit 2
fi
T=""; command -v timeout >/dev/null 2>&1 && T="timeout 20"
for ep in "$@"; do
  host=${ep%%:*}; port=443
  [[ $ep == *:* ]] && port=${ep##*:}
  if ! [[ $host =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ && $port =~ ^[0-9]+$ ]]; then
    echo "$ep: skipped (not a host or host:port)"; continue
  fi
  extra=()
  [ "$port" = 5432 ] && extra=(-starttls postgres)
  out=$(echo | $T openssl s_client -connect "$host:$port" -servername "$host" -tls1_3 -brief ${extra[@]+"${extra[@]}"} 2>&1)
  group=$(printf '%s\n' "$out" | sed -n 's/^Negotiated TLS1.3 group: //p' | head -1)
  proto=$(printf '%s\n' "$out" | sed -n 's/^Protocol version: //p' | head -1)
  if [ -z "$group" ]; then echo "$ep: no TLS 1.3 handshake (${proto:-no connection})"
  elif [ "$group" = X25519MLKEM768 ]; then echo "$ep: hybrid ($group)"
  else echo "$ep: classical only ($group)"; fi
done
