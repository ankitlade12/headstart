#!/usr/bin/env bash
# Boots the Headstart image (scripts/build.sh) in QEMU on the Mac (spec: Build and run). The guest's
# first serial port is the console; its second serial port is the event log, written to
# build/qemu/events.log, which `dashboard/bridge.py live` follows. The guest has no network: the
# console and the event log need none, so nothing is exposed on any port.
#
# Usage: scripts/boot.sh             boot with the console on this terminal; Ctrl-A X quits QEMU
#        scripts/boot.sh --check     boot headless, wait for the start script to finish, print its
#                                    "headstart:" lines, and exit 0 only if its checks passed
#        scripts/boot.sh --run CMD   boot headless, type CMD at the guest's shell once the start
#                                    script has finished, wait for CMD to finish (RUN_TIMEOUT_S,
#                                    default 1200), and exit with its exit status
# A headless boot keeps the console's output in build/qemu/console.log. QEMU_CPUS sets the guest's
# CPU count, 1 by default: with one CPU, QNX's priorities alone decide what runs, which is what the
# trusted path relies on; a second emulated CPU added tens of milliseconds of jitter on a busy Mac
# (decided on Dec 5, 2026).
#
# On Apple silicon the x86_64 guest runs under QEMU's software emulator (TCG), so timings are not
# hardware numbers (spec: Mac setup, Known issues). While the guest runs, the Mac is kept awake
# (caffeinate: no idle sleep, and on mains power no system sleep, which also ends the short
# maintenance wakes of a Mac already asleep): a host that sleeps stops the guest, whose clock then
# jumps forward on wake, so every sample left in a replay falls due at once.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE="$REPO/build/image/x86_64/output"
RUN="$REPO/build/qemu"
EVENTS="$RUN/events.log"
CONSOLE="$RUN/console.log"
BOOT_TIMEOUT_S=300
RUN_TIMEOUT_S="${RUN_TIMEOUT_S:-1200}"

[[ -f "$IMAGE/ifs.bin" && -f "$IMAGE/disk-qemu" ]] || {
  echo "No image in $IMAGE: run scripts/build.sh first." >&2
  exit 1
}
mkdir -p "$RUN"
: > "$EVENTS" # a fresh event log for each boot; the bridge starts again from its top
if command -v caffeinate >/dev/null; then caffeinate -i -s -w $$ & fi # no sleep until we exit

# The disk is the flat file disk-qemu, booted raw. mkqnximage's disk-qemu.vmdk only describes it,
# without a CID line, so each boot that writes to the disk makes QEMU add a line to that 512-byte
# description, until, after about 20 boots, the line naming the file no longer fits and QEMU
# refuses the disk (spec: Known issues).
qemu=(qemu-system-x86_64 -smp "${QEMU_CPUS:-1}" -cpu max -m 1G -no-reboot -display none
      -drive "file=$IMAGE/disk-qemu,format=raw,if=ide,id=drv0" -kernel "$IMAGE/ifs.bin"
      -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0)

case "${1:-}" in
  "")
    echo "Booting QNX; the event log goes to ${EVENTS#"$REPO"/}. Ctrl-A X quits QEMU."
    exec "${qemu[@]}" -serial mon:stdio -serial "file:$EVENTS" ;;
  --check) ;;
  --run) [[ -n "${2:-}" ]] || { echo "usage: scripts/boot.sh --run CMD" >&2; exit 2; } ;;
  *) echo "usage: scripts/boot.sh [--check | --run CMD]" >&2; exit 2 ;;
esac

# Headless: QEMU reads the console's input from console.in and writes its output to console.out,
# two named pipes, and a reader copies the output into console.log.
for pipe in "$RUN/console.in" "$RUN/console.out"; do [[ -p "$pipe" ]] || mkfifo "$pipe"; done
: > "$CONSOLE"
"${qemu[@]}" -monitor none -chardev "pipe,id=console,path=$RUN/console" -serial chardev:console \
  -serial "file:$EVENTS" </dev/null &
qemu_pid=$!
cat "$RUN/console.out" >> "$CONSOLE" &
reader_pid=$!
exec 3<> "$RUN/console.in" # read-write, so opening the pipe never waits for QEMU
trap 'kill "$qemu_pid" "$reader_pid" 2>/dev/null || true' EXIT

# The console's text, without carriage returns and the terminal's escape sequences.
console_text() { perl -pe 's/\e\[[0-9;?]*[A-Za-z]//g; s/\r//g' "$CONSOLE"; }
# Waits until a console line matches the pattern; fails if QEMU stops or the time runs out.
wait_for() {
  local pattern="$1" timeout_s="$2" i
  for ((i = 0; i < timeout_s; i++)); do
    console_text | grep -qE "$pattern" && return 0
    kill -0 "$qemu_pid" 2>/dev/null || return 1
    sleep 1
  done
  return 1
}

wait_for "^headstart: (ready|Headstart's processes did not start)\$" "$BOOT_TIMEOUT_S" || true
sleep 1 # let the last lines reach the files

if [[ "$1" == "--run" ]]; then
  console_text | grep -qx "headstart: ready" || {
    console_text | grep -E "^headstart:" >&2 || true
    echo "The guest did not finish starting, so nothing was run." >&2
    exit 1
  }
  # The marker's status comes from $?, so the typed line, echoed back, never matches it.
  printf '%s; echo "headstart: done $?"\r' "$2" >&3
  if ! wait_for '^headstart: done [0-9]+$' "$RUN_TIMEOUT_S"; then
    echo "\`$2\` did not finish within $RUN_TIMEOUT_S s." >&2
    exit 1
  fi
  sleep 1
  status=$(console_text | grep -E '^headstart: done [0-9]+$' | tail -1 | grep -oE '[0-9]+$')
  echo "\`$2\` exited with status $status on the guest."
  exit "$status"
fi

console_text | grep -E "^(headstart|roundtrip):" || true
failed=0
check() {
  if console_text | grep -qE "$1"; then echo "ok   $2"; else echo "FAIL $2"; failed=1; fi
}
check '^headstart: booted QNX 8\.' "QNX 8.0 booted"
check '^roundtrip: pid [0-9]+ sent "ping", reply 1 "PING" in [0-9]+ us$' "a message round trip"
check '^roundtrip: pid [0-9]+ sent "pong", reply 2 "PONG" in [0-9]+ us$' "a second one, same server"
check '^headstart: ready$' "the start script finished, with the trusted path's servers up"
exit "$failed"
