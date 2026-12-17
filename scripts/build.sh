#!/usr/bin/env bash
# Run in the distribution checkout. source/ is an isolated upstream checkout.
set -euo pipefail
: "${ATOMIC_REVISION:?}" "${ATOMIC_REPO:?}" "${ATOMIC_PUBLIC_KEY:?}" "${VERSION:?}" "${COMMIT:?}"
[[ "$ATOMIC_PUBLIC_KEY" =~ ^[0-9a-f]{64}$ ]]
[[ "$ATOMIC_REVISION" =~ ^[1-9][0-9]{0,5}$ ]]
[[ "$(git -C source rev-parse HEAD)" == "$COMMIT" ]]
[[ "$(jq -r .version source/src-tauri/tauri.conf.json)" == "$VERSION" ]]
root=$PWD
git -C source apply "$root/patches/atomic.patch"
cp patches/atomic_updater.rs source/src-tauri/src/platform/linux/
mkdir -p out build/payload/data
# Assemble corresponding sources before running build scripts.
tar --exclude=.git -czf out/sources.tar.gz source patches scripts LICENSE README.md .github upstream.lock
cd source
mkdir -p public/i18n public/data public/src/data
cp -R src/data/i18n/. public/i18n/
for dir in public/data public/src/data; do
    cp src/data/{skill_icons,dot_skill_ids}.json "$dir/"
done
npm ci
cargo build --locked --release --manifest-path src-tauri/Cargo.toml --bin a2tools-hotkeys
./node_modules/.bin/tauri build --no-bundle
git diff --exit-code -- src-tauri/Cargo.lock package-lock.json
for binary in a2tools-dps-meter a2tools-hotkeys; do
    install -m755 "src-tauri/target/release/$binary" "$root/build/payload/"
done
cp src/data/*.json "$root/build/payload/data/"
cp LICENSE "$root/build/payload/"
cd "$root"
tar -C build/payload -czf out/a2tools-atomic.tar.gz a2tools-dps-meter a2tools-hotkeys LICENSE data
