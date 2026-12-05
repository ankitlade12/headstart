#!/usr/bin/env bash
# Replays one replay file on the QNX target and checks what the trusted path did (spec: Testing and
# acceptance criteria). The guest boots in QEMU and replays the file in real time; then:
#  - every event line carries the guest's mono_ns, and the lines of each kind are counted;
#  - the trusted path's lines match the host replay of the same file (model/target_parity.py);
#  - every action fired within 100 ms of its sample's due time (model/latency.py);
#  - every event line also reached the system log (slog2);
#  - the supervisor, detectd and actiond still run at their own priorities, 60, 45 and 50: they
#    receive on fixed-priority channels, so their clients' lower priorities never passed to them
#    (ADR-0007).
# The image must be built first (scripts/build.sh). The event log stays in build/qemu/events.log.
#
# Usage: scripts/check-replay.sh [RECORDING]   run_demo RECORDING; default 2018-02-16-pinotepa-m7.2/006
#        scripts/check-replay.sh --fault       sensord on the image's test file whose second sample
#                                              is not finite: a FAULT line, and the replay goes on
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
EVENTS="$REPO/build/qemu/events.log"
CONSOLE="$REPO/build/qemu/console.log"

if [[ "${1:-}" == "--fault" ]]; then
  REPLAY_FILE="$REPO/build/image/x86_64/nan-row.hsr" # build-image.sh writes it
  replay="hsctl replay /system/share/headstart/test/nan-row.hsr"
else
  RECORDING="${1:-2018-02-16-pinotepa-m7.2/006}"
  REPLAY_FILE="$REPO/data/replay/$RECORDING.hsr"
  replay="run_demo $RECORDING"
fi
[[ -f "$REPLAY_FILE" ]] || { echo "No replay file $REPLAY_FILE: run scripts/build.sh first." >&2; exit 2; }
make -s -C "$REPO" tools # the host replay tool the comparison runs

# After the replay, the guest prints each server's priority and how many event lines slog2 holds;
# the command's exit status stays the replay's.
probe='pidin -p supervisor -F "%N %p"; pidin -p detectd -F "%N %p"; pidin -p actiond -F "%N %p"'
probe+='; echo "headstart: slog2 holds $(slog2info -b supervisor -b sensord -b detectd -b actiond | grep -c mono_ns=)"'
echo "On the guest: $replay"
failed=0
"$REPO/scripts/boot.sh" --run "$replay; s=\$?; $probe; (exit \$s)" || failed=1

console_text() { perl -pe 's/\e\[[0-9;?]*[A-Za-z]//g; s/\r//g' "$CONSOLE"; }
check() { # pass/fail, description
  if [[ "$1" == 0 ]]; then echo "ok   $2"; else echo "FAIL $2"; failed=1; fi
}
lines=$(grep -c . "$EVENTS" || true)
check "$(grep -vqE ' mono_ns=[0-9]+$' "$EVENTS"; echo $(( $? == 0 )))" \
  "all $lines event lines carry mono_ns"
echo "     $(awk '{ if (!($3 in n)) order[++k] = $3; n[$3]++ }
               END { for (i = 1; i <= k; i++) printf "%s %d%s", order[i], n[order[i]], (i < k) ? ", " : "" }' "$EVENTS")"
python3 -I "$REPO/model/target_parity.py" "$EVENTS" "$REPLAY_FILE" || failed=1
python3 -I "$REPO/model/latency.py" "$EVENTS" || failed=1
slog2=$(console_text | sed -nE 's/^headstart: slog2 holds ([0-9]+)$/\1/p' | tail -1)
check "$([[ "$slog2" == "$lines" ]]; echo $?)" "slog2 holds the same $lines lines (it holds ${slog2:-none})"
check "$(console_text | grep -qE '^supervisor +60f$'; echo $?)" "the supervisor still runs at priority 60 (FIFO)"
check "$(console_text | grep -qE '^detectd +45f$'; echo $?)" "detectd still runs at priority 45 (FIFO)"
check "$(console_text | grep -qE '^actiond +50f$'; echo $?)" "actiond still runs at priority 50 (FIFO)"
exit "$failed"
