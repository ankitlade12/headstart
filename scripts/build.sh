#!/usr/bin/env bash
# Builds Headstart for QNX from the Mac (spec: Build and run): starts the qnx-build container if
# needed, compiles the QNX programs there with qcc (make ARCH=x86_64, then ARCH=aarch64le, which
# the spec cross-compiles but does not boot), and builds the QEMU x86_64 image with mkqnximage
# (image/build-image.sh). Then scripts/boot.sh boots it.
#
# Usage: scripts/build.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
"$HERE/container.sh" >/dev/null
"$HERE/container.sh" run make ARCH=x86_64
"$HERE/container.sh" run make ARCH=aarch64le
"$HERE/container.sh" run bash image/build-image.sh
echo "built build/x86_64, build/aarch64le and the image in build/image/x86_64; boot it with scripts/boot.sh"
