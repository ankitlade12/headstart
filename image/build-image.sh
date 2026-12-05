#!/usr/bin/env bash
# Builds the QEMU x86_64 image with mkqnximage, in the qnx-build container (scripts/build.sh runs
# it). The work directory is build/image/x86_64: its local/snippets come from image/, and the QNX
# programs from build/x86_64 (make ARCH=x86_64). Into the image's /system go the programs and
# run_demo (bin/), every replay file in data/replay (share/headstart/replay/), and a copy of the
# test fixture tests/fixtures/tiny.hsr whose second row is not finite (share/headstart/test/), for
# checking that sensord stops a replay at such a row.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
ARCH=x86_64
WORK="$REPO/build/image/$ARCH"
read -ra PROGRAMS <<<"$(make -s -C "$REPO" ARCH="$ARCH" programs)"

# The fixture with a row that is not finite: its second row's vertical value becomes a float NaN.
NAN_ROW="$WORK/nan-row.hsr"
mkdir -p "$WORK"
cp "$REPO/tests/fixtures/tiny.hsr" "$NAN_ROW"
printf '\000\000\300\177' | dd of="$NAN_ROW" bs=1 seek=$((104 + 16 + 4)) conv=notrunc status=none

rm -rf "$WORK/local/snippets" # rebuilt from image/ each time, so no stale snippet lingers
mkdir -p "$WORK/local/snippets"
{
  for prog in "${PROGRAMS[@]}"; do
    [[ -x "$REPO/build/$ARCH/$prog" ]] || { echo "build/$ARCH/$prog is missing: run make ARCH=$ARCH" >&2; exit 1; }
    echo "[perms=555] bin/$prog=$REPO/build/$ARCH/$prog"
  done
  echo "[perms=555] bin/run_demo=$REPO/image/run_demo"
  (cd "$REPO/data/replay" && find . -name '*.hsr' | sort) | while read -r file; do
    echo "[perms=444] share/headstart/replay/${file#./}=$REPO/data/replay/${file#./}"
  done
  echo "[perms=444] share/headstart/test/nan-row.hsr=$NAN_ROW"
} > "$WORK/local/snippets/system_files.custom"
cp "$REPO/image/"*.custom "$WORK/local/snippets/"
cd "$WORK"
mkqnximage --type=qemu --arch="$ARCH" --noprompt --ssh-ident=none --hostname=headstart --build
ls -l output/ifs.bin output/disk-qemu.vmdk
