#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
deps=$(realpath "${1:?usage: release/release01/build.sh RELEASE_ROOT}")
mkdir -p out
dest=$(mktemp -d "$PWD/out/release01-XXXXXXXX")
echo "RELEASE01 output: $dest"
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 JOBS="${JOBS:-12}"
bwrap --ro-bind / / --bind "$dest" "$dest" --unshare-net --dev /dev --proc /proc --tmpfs /tmp \
    -- python3 -u release/release01/prepare.py "$deps" "$dest" 2>&1 | tee "$dest/build.log"
