#!/usr/bin/env bash
# Only used on the publisher runner. Never source or execute build outputs.
set -euo pipefail
umask 077
key=$(mktemp)
trap 'rm -f -- "$key"' EXIT
printf '%s\n' "${ATOMIC_SIGNING_KEY:?}" > "$key"
unset ATOMIC_SIGNING_KEY
pub=$(openssl pkey -in "$key" -pubout -outform DER | od -An -v -tx1 | tr -d ' \n')
[[ "$pub" == "302a300506032b6570032100${ATOMIC_PUBLIC_KEY:?}" ]] || { echo "Wrong signing key" >&2; exit 1; }
openssl pkeyutl -sign -inkey "$key" -rawin -in out/latest-v2.json | od -An -v -tx1 | tr -d ' \n' > out/latest-v2.json.sig
test "$(wc -c < out/latest-v2.json.sig)" -eq 128
