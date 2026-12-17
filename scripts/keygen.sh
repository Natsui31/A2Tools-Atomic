#!/usr/bin/env bash
# Write the private key only outside this repository. Refuse replacement.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
dest=$(realpath -m "${1:?Specify a new key directory outside the repository}")
if [[ $dest == "$PWD" || $dest == "$PWD/"* || -e $dest || -e public.hex ]]; then
    echo "Choose a new directory outside the repository and keep any existing keys." >&2
    exit 1
fi
mkdir -p "$(dirname "$dest")"
mkdir -m 700 "$dest"
openssl genpkey -algorithm ED25519 -out "$dest/atomic.pem"
openssl pkey -in "$dest/atomic.pem" -pubout -outform DER | tail -c 32 | od -An -v -tx1 | tr -d ' \n' > public.hex
echo >> public.hex
echo "Commit the public key in public.hex."
echo "Back up the private key at $dest/atomic.pem securely outside the repository."
