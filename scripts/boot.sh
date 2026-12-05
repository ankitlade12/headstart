#!/usr/bin/env bash
# Boots the Headstart image (scripts/build.sh) in QEMU on the Mac (spec: Build and run). The guest's
# first serial port is the console, on this terminal; its second serial port is the event log,
# written to build/qemu/events.log, which `dashboard/bridge.py live` follows. The guest has no
# network: the console and the event log need none, so nothing is exposed on any port.
#
# Usage: scripts/boot.sh           boot with the console here; Ctrl-A X quits QEMU
#        scripts/boot.sh --check   boot headless, wait for the start script to finish, print its
#                                  "headstart:" lines, and exit 0 only if its checks passed
#
# On Apple silicon the x86_64 guest runs under QEMU's software emulator (TCG), so timings are not
# hardware numbers (spec: Mac setup, Known issues).
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE="$REPO/build/image/x86_64/output"
RUN="$REPO/build/qemu"
EVENTS="$RUN/events.log"
CONSOLE="$RUN/console.log"
CHECK_TIMEOUT_S=300

[[ -f "$IMAGE/ifs.bin" && -f "$IMAGE/disk-qemu.vmdk" ]] || {
  echo "No image in $IMAGE: run scripts/build.sh first." >&2
  exit 1
}
mkdir -p "$RUN"
: > "$EVENTS" # a fresh event log for each boot; the bridge starts again from its top

qemu=(qemu-system-x86_64 -smp 2 -cpu max -m 1G -no-reboot -display none
      -drive "file=$IMAGE/disk-qemu.vmdk,if=ide,id=drv0" -kernel "$IMAGE/ifs.bin"
      -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0)

if [[ "${1:-}" != "--check" ]]; then
  echo "Booting QNX; the event log goes to ${EVENTS#"$REPO"/}. Ctrl-A X quits QEMU."
  exec "${qemu[@]}" -serial mon:stdio -serial "file:$EVENTS"
fi

: > "$CONSOLE"
"${qemu[@]}" -monitor none -serial "file:$CONSOLE" -serial "file:$EVENTS" </dev/null &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for ((i = 0; i < CHECK_TIMEOUT_S; i++)); do
  grep -q "headstart: ready" "$CONSOLE" 2>/dev/null && break
  kill -0 "$pid" 2>/dev/null || break
  sleep 1
done
sleep 1 # let the last lines reach the files
# The console's text, without carriage returns and the terminal's escape sequences.
console_text() { perl -pe 's/\e\[[0-9;?]*[A-Za-z]//g; s/\r//g' "$CONSOLE"; }
console_text | grep -E "^(headstart|roundtrip):" || true
failed=0
check() {
  if console_text | grep -qE "$1"; then echo "ok   $2"; else echo "FAIL $2"; failed=1; fi
}
check '^headstart: booted QNX 8\.' "QNX 8.0 booted"
check '^roundtrip: pid [0-9]+ sent "ping", reply 1 "PING" in [0-9]+ us$' "a message round trip"
check '^roundtrip: pid [0-9]+ sent "pong", reply 2 "PONG" in [0-9]+ us$' "a second one, same server"
check '^headstart: ready$' "the start script finished"
exit "$failed"
