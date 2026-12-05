#!/usr/bin/env bash
# Builds the QEMU x86_64 image with mkqnximage, in the qnx-build container (scripts/build.sh runs
# it). The work directory is build/image/x86_64: its local/snippets come from image/, and the QNX
# programs from build/x86_64 (make ARCH=x86_64).
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
ARCH=x86_64
WORK="$REPO/build/image/$ARCH"
read -ra PROGRAMS <<<"$(make -s -C "$REPO" ARCH="$ARCH" programs)"

rm -rf "$WORK/local/snippets" # rebuilt from image/ each time, so no stale snippet lingers
mkdir -p "$WORK/local/snippets"
for prog in "${PROGRAMS[@]}"; do
  [[ -x "$REPO/build/$ARCH/$prog" ]] || { echo "build/$ARCH/$prog is missing: run make ARCH=$ARCH" >&2; exit 1; }
  echo "[perms=555] bin/$prog=$REPO/build/$ARCH/$prog"
done > "$WORK/local/snippets/system_files.custom"
cp "$REPO/image/"*.custom "$WORK/local/snippets/"
cd "$WORK"
mkqnximage --type=qemu --arch="$ARCH" --noprompt --ssh-ident=none --hostname=headstart --build
ls -l output/ifs.bin output/disk-qemu.vmdk
