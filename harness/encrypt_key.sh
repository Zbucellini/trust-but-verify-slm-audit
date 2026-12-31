#!/usr/bin/env bash
# slm-auditor-bench - encrypts the key of the test export with a passphrase that only the coordinator knows
# (harness spec §6, "Cheia exportului de test"; procedure of the coordinator, 2026-12-22)
#
#   encrypt_key.sh KEY DIR     KEY: the clear key (private/test-classA/key.json); DIR: the export, with key.sha256
#   encrypt_key.sh --proba     the same steps on a dummy key, with a throwaway passphrase
#
# 1. the clear key must match the sha256 in DIR/key.sha256 and lie outside a synchronised folder;
# 2. gpg --symmetric with --no-symkey-cache: the passphrase is typed twice, in gpg's own window;
# 3. gpg-agent is stopped, then the file is decrypted (passphrase typed again) into a temporary file in
#    memory (/dev/shm), which is compared with key.sha256 and removed with shred -u;
# 4. only if they match: the clear key is removed with shred -u and the sha256 of the encrypted file is added
#    to key.sha256. If they do not match, the encrypted file is removed and the clear key stays, to try again;
# 5. gpg-agent is stopped.
# The passphrase is never an argument, a variable or a file here. Run it in a terminal (WSL).
set -euo pipefail
umask 077

fail() { echo "OPRIT: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
stop_agent() { gpgconf --kill gpg-agent 2>/dev/null || true; }

[ -t 0 ] && [ -t 1 ] || fail "rulează scriptul într-un terminal"
for t in gpg gpgconf shred sha256sum mktemp; do command -v "$t" >/dev/null || fail "lipsește $t"; done
gpg --dump-options | grep -qx -- '--no-symkey-cache' || fail "gpg e prea vechi: nu are --no-symkey-cache"
[ -d /dev/shm ] || fail "lipsește /dev/shm"

work=""
if [ "${1:-}" = "--proba" ]; then
  work=$(mktemp -d /dev/shm/proba-cheie.XXXXXX)
  printf '{"proba": true}\n' > "$work/key.json"
  (cd "$work" && sha256sum key.json > key.sha256)
  set -- "$work/key.json" "$work"
  echo "PROBĂ, cu o cheie fictivă: folosește o parolă de aruncat, nu parola adevărată."
fi
[ $# -eq 2 ] || fail "folosire: encrypt_key.sh KEY DIR, sau encrypt_key.sh --proba"
key=$(realpath "$1"); dir=$(realpath "$2"); list="$dir/key.sha256"; out="$dir/$(basename "$key").gpg"
[ -f "$key" ] || fail "nu găsesc cheia $key"
[ -f "$list" ] || fail "nu găsesc $list"
case "${key,,}" in *onedrive*|*dropbox*|*"google drive"*|*icloud*) fail "cheia e într-un folder sincronizat: $key";; esac
[ ! -e "$out" ] || fail "există deja $out"
want=$(head -n1 "$list" | cut -d' ' -f1)
[ "$(sha "$key")" = "$want" ] || fail "cheia nu se potrivește cu key.sha256"

tmp=$(mktemp /dev/shm/verificare.XXXXXX)
cleanup() {
  [ ! -e "$tmp" ] || shred -u "$tmp"
  [ -z "$work" ] || { find "$work" -type f -exec shred -u {} +; rmdir "$work"; }
  stop_agent
}
trap cleanup EXIT
GPG_TTY=$(tty); export GPG_TTY
stop_agent

echo "1/2 Criptarea. Parola se scrie de două ori, în fereastra gpg."
gpg --quiet --no-symkey-cache --symmetric --cipher-algo AES256 --s2k-digest-algo SHA512 --s2k-count 65011712 --output "$out" "$key" \
  || { rm -f "$out"; fail "criptarea nu s-a făcut; cheia necriptată e neatinsă"; }
stop_agent
echo "2/2 Verificarea. Parola se scrie încă o dată."
if gpg --quiet --yes --no-symkey-cache --output "$tmp" --decrypt "$out" && [ "$(sha "$tmp")" = "$want" ]; then
  shred -u "$tmp"
  shred -u "$key"
  (cd "$dir" && sha256sum "$(basename "$out")" >> key.sha256)
  stop_agent
  echo "GATA: cheia decriptată se potrivește cu key.sha256; cheia necriptată și fișierul temporar au fost șterse."
  echo "Fișierul criptat: $out"
  tail -n1 "$list"
else
  rm -f "$out"
  fail "verificarea nu a trecut; fișierul criptat a fost șters, cheia necriptată e neatinsă. Reia de la început."
fi
