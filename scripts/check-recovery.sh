#!/usr/bin/env bash
# Check 6 on the QNX target (spec: Testing and acceptance criteria; ADR-0006): kills each process
# except the supervisor in turn (actiond, detectd, sensord and statusd), one per replay of
# 2018-02-16-pinotepa-m7.2/006, and checks each
# run with model/recovery.py: every action the uninterrupted replay fires still fired, none fired
# twice, the replay reached its end, the killed process was back within 1 s, and nothing else
# restarted. Each kill comes at about t=74.8 s, after the alarm fires (t=71.7 s) and before strong
# shaking arrives (t=80.8 s), so the latches that stand and the restarted path are both tested.
# Each run boots the guest afresh and takes about five minutes. The image must be built first
# (scripts/build.sh). Each run's event log is kept as build/qemu/events-killed-<process>.log.
#
# Usage: scripts/check-recovery.sh [PROCESS...]   default: actiond detectd sensord statusd
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
RECORDING=2018-02-16-pinotepa-m7.2/006
REPLAY_FILE="$REPO/data/replay/$RECORDING.hsr"
EVENTS="$REPO/build/qemu/events.log"
KILL_AFTER_S=75 # after run_demo starts; the replay starts 0.25 s after it

PROCESSES=("$@")
[[ ${#PROCESSES[@]} -gt 0 ]] || PROCESSES=(actiond detectd sensord statusd)

make -s -C "$REPO" tools # the host replay tool, for the uninterrupted replay
failed=0
for p in "${PROCESSES[@]}"; do
  echo "On the guest: run_demo $RECORDING, killing $p ${KILL_AFTER_S} s in"
  "$REPO/scripts/boot.sh" --run \
    "run_demo $RECORDING & demo=\$!; sleep $KILL_AFTER_S; slay -f -s KILL $p; wait \$demo" ||
    failed=1
  cp "$EVENTS" "$REPO/build/qemu/events-killed-$p.log"
  python3 -I "$REPO/model/recovery.py" "$EVENTS" "$REPLAY_FILE" "$p" || failed=1
  python3 -I "$REPO/model/latency.py" "$EVENTS" || failed=1
done
exit "$failed"
