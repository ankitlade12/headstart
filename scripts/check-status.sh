#!/usr/bin/env bash
# statusd on the QNX target (spec: System architecture; ticket 13). Each run boots the guest afresh
# and replays 2018-02-16-pinotepa-m7.2/006, which takes about five minutes:
#  - baseline, twice: statusd idle;
#  - busy, twice: a shell loop reads /dev/headstart/status without a pause through the replay,
#    and keeps each state it reads that differs from the one before;
#  - hung: statusd stopped (SIGSTOP) from about t=65 s to t=85 s, through every firing;
#  - resets: `hsctl reset`, a replay, `hsctl reset --via-status`, the same replay.
# The checks:
#  - every run's trusted-path lines match the host replay, each replay after a RESET
#    (model/target_parity.py), and its timing passes model/latency.py;
#  - the busy and hung runs' timing is unchanged from the baseline runs' (model/unchanged.py);
#  - every state a busy reader read is whole: each action either not fired, or fired as the event
#    log has it, and never unfired once fired;
#  - after the replay the status file shows each action as the event log fired it;
#  - both resets clear every latch and re-arm the trigger: the replay after each matches the host.
# The image must be built first (scripts/build.sh). Each run's log is kept as
# build/qemu/events-status-<run>.log.
#
# Usage: scripts/check-status.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
RECORDING=2018-02-16-pinotepa-m7.2/006
REPLAY_FILE="$REPO/data/replay/$RECORDING.hsr"
GUEST_FILE="/system/share/headstart/replay/$RECORDING.hsr"
RUN="$REPO/build/qemu"

make -s -C "$REPO" tools # the host replay tool, for the comparisons
failed=0
console_text() { perl -pe 's/\e\[[0-9;?]*[A-Za-z]//g; s/\r//g' "$RUN/console.log"; }
check() { # pass/fail, description
  if [[ "$1" == 0 ]]; then echo "ok   $2"; else echo "FAIL $2"; failed=1; fi
}

# Boots the guest, runs the command, keeps the log, and checks its replays against the host.
guest_run() { # name, command, replay files...
  local name="$1" command="$2"
  shift 2
  echo "== $name: $command"
  "$REPO/scripts/boot.sh" --run "$command" || failed=1
  cp "$RUN/events.log" "$RUN/events-status-$name.log"
  python3 -I "$REPO/model/target_parity.py" "$RUN/events.log" "$@" || failed=1
  python3 -I "$REPO/model/latency.py" "$RUN/events.log" | grep -E '^(ok|FAIL)' || failed=1
}

show='echo "headstart: status after the replay"; cat /dev/headstart/status'
# The busy reader keeps each state it reads that differs from the last, as one line.
reader='(last=; while :; do { read -r a; read -r b; read -r c; read -r d; } < /dev/headstart/status'
reader+='; r="$a|$b|$c|$d"; [ "$r" != "$last" ] && echo "$r" >> /tmp/status-states; last=$r; done) &'
reader+=' busy=$!'
states='echo "headstart: states read"; cat /tmp/status-states; echo "headstart: end of states"'

for i in 1 2; do
  guest_run "baseline-$i" "run_demo $RECORDING; s=\$?; $show; (exit \$s)" "$REPLAY_FILE"
  python3 -I "$REPO/model/status_states.py" "$RUN/events.log" "$RUN/console.log" || failed=1
done
for i in 1 2; do
  guest_run "busy-$i" "rm -f /tmp/status-states; $reader; run_demo $RECORDING; s=\$?; kill \$busy; $states; $show; (exit \$s)" "$REPLAY_FILE"
  python3 -I "$REPO/model/status_states.py" "$RUN/events.log" "$RUN/console.log" || failed=1
  read_states=$(console_text | sed -n '/^headstart: states read$/,/^headstart: end of states$/p' | grep -c '|' || true)
  check "$([[ "$read_states" -ge 2 ]]; echo $?)" "the busy reader saw the status change ($read_states distinct states)"
done
guest_run hung "run_demo $RECORDING & demo=\$!; sleep 65; slay -f -h statusd; sleep 20; slay -f -u statusd; wait \$demo; s=\$?; $show; (exit \$s)" "$REPLAY_FILE"
python3 -I "$REPO/model/status_states.py" "$RUN/events.log" "$RUN/console.log" || failed=1
python3 -I "$REPO/model/unchanged.py" --baseline "$RUN"/events-status-baseline-*.log \
  --loaded "$RUN"/events-status-busy-*.log "$RUN/events-status-hung.log" || failed=1

guest_run resets "hsctl reset && hsctl replay $GUEST_FILE && hsctl reset --via-status && hsctl replay $GUEST_FILE" "$REPLAY_FILE" "$REPLAY_FILE"
resets=$(grep -cE ' actiond +RESET' "$RUN/events.log" || true)
check "$([[ "$resets" == 2 ]]; echo $?)" "hsctl reset and the devctl Reset each wrote a RESET line ($resets)"
exit "$failed"
