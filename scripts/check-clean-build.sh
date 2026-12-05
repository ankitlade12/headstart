#!/usr/bin/env bash
# Check 8 (spec: Testing and acceptance criteria; ticket 16): a fresh clone of the committed repo
# builds from the README in a new container. It clones HEAD into build/clean-check/headstart
# (gitignored, under the home folder, which the container sees), builds a new image from scratch
# and a new container (scripts/container.sh with QNX_IMAGE, QNX_CONTAINER and QNX_NO_CACHE), and
# follows the README: scripts/build.sh, then scripts/boot.sh --check. It checks that every QNX
# program built for x86_64 and for aarch64le, with warnings as errors, that the image built, and
# that it boots. The SDP is the one already installed in ~/qnx800 (the README's one-time setup).
#
# The working qnx-build container is stopped meanwhile, so do not build with it at the same time:
# the new one takes the same hostname and MAC address, which the QNX licence is tied to. It is
# started again at the end, and the new image and container are removed, as are any a run cut
# short left behind, before the build.
#
# The summary goes to docs/evidence/checks/check-8-clean-build.txt as well as the terminal.
#
# Usage: scripts/check-clean-build.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
CHECK="$REPO/build/clean-check"
CLONE="$CHECK/headstart"
SUMMARY="$REPO/docs/evidence/checks/check-8-clean-build.txt"
export QNX_IMAGE=headstart-qnx-build-clean QNX_CONTAINER=qnx-build-clean QNX_NO_CACHE=1

was_running=$(docker inspect -f '{{.State.Running}}' qnx-build 2>/dev/null || echo false)
remove_clean() {
  docker rm -f "$QNX_CONTAINER" >/dev/null 2>&1 || true
  docker image rm "$QNX_IMAGE" >/dev/null 2>&1 || true
}
cleanup() {
  remove_clean
  if [[ "$was_running" == true ]]; then docker start qnx-build >/dev/null; fi
}
trap cleanup EXIT
remove_clean # a run cut short may have left them: never reuse them
if [[ "$was_running" == true ]]; then docker stop qnx-build >/dev/null; fi

rm -rf "$CHECK"
mkdir -p "$CHECK"
git -C "$REPO" clone --quiet "$REPO" "$CLONE"
echo "cloned $(git -C "$CLONE" log --oneline -1) into ${CLONE#"$REPO"/}"
cd "$CLONE"
scripts/build.sh 2>&1 | tee "$CHECK/build.log"

mkdir -p "$(dirname "$SUMMARY")"
{
  echo "check 8 (a fresh clone builds from the README in a new container), $(date '+%Y-%m-%d %H:%M %Z')"
  echo "commit $(git -C "$CLONE" log --oneline -1)"
} > "$SUMMARY"
failed=0
check() { # pass/fail, description
  local line="ok   $2"
  if [[ "$1" != 0 ]]; then line="FAIL $2"; failed=1; fi
  echo "$line" | tee -a "$SUMMARY"
}
# The compiler and linker write "warning:". The image build's own lines (Docker numbers each,
# "#5 ...") are about Ubuntu's packages, not the code.
warnings=$(grep -v '^#[0-9]' "$CHECK/build.log" | grep -c 'warning:' || true)
check "$([[ "$warnings" == 0 ]]; echo $?)" "the compiler and linker printed no warnings ($warnings)"
read -ra programs <<<"$(make -s ARCH=x86_64 programs)"
for arch in x86_64 aarch64le; do
  missing=()
  for program in "${programs[@]}"; do [[ -x "build/$arch/$program" ]] || missing+=("$program"); done
  check "${#missing[@]}" "all ${#programs[@]} QNX programs built for $arch${missing[*]:+ (missing: ${missing[*]})}"
done
check "$([[ -s build/image/x86_64/output/ifs.bin && -s build/image/x86_64/output/disk-qemu ]]; echo $?)" \
  "the x86_64 image built"
scripts/boot.sh --check | grep -E '^(ok|FAIL)' | tee -a "$SUMMARY" || failed=1
exit "$failed"
