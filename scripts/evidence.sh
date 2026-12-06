#!/usr/bin/env bash
# The evidence run (spec: Testing and acceptance criteria; ticket 15): replays every recording on
# the QNX target, each in its own boot and in real time, and keeps each boot's event log as
# docs/evidence/<recording>.log; then model/evidence.py checks checks 1, 2, 3 and 5 from the logs,
# and that every recording has one. The M7 earthquakes go first (about 3.5 hours), then the quiet
# noise and the synthetic disturbances (about 15.5 hours). A recording whose log is already there
# is skipped, so a run cut short continues where it stopped. boot.sh keeps the Mac awake while the
# guest runs: keep it on mains power with the lid open. The image must be built first
# (scripts/build.sh). --rerun replays the earthquakes a second time, into docs/evidence/rerun,
# which model/evidence.py compares with the first run's logs.
#
# The checks' summary goes to docs/evidence/checks/evidence.txt as well as the terminal. It exits 1
# if a replay did not finish or a check failed.
#
# Usage: scripts/evidence.sh [RECORDING...]   by default every replay file in data/replay
#        scripts/evidence.sh --rerun          the earthquakes again, into docs/evidence/rerun
#        scripts/evidence.sh --check          only check the logs already there
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
REPLAYS="$REPO/data/replay"
EVIDENCE="$REPO/docs/evidence"
SUMMARY="$EVIDENCE/checks/evidence.txt"
OUT="$EVIDENCE"                 # where this run's logs go
groups=(20 quiet synthetic)     # the earthquakes' folders start with their year
if [[ "${1:-}" == "--rerun" ]]; then
  OUT="$EVIDENCE/rerun"
  groups=(20)
  shift
fi
source "$REPO/scripts/replay-file.sh"

make -s -C "$REPO" tools # the host replay tool, which the checks compare with
failed=0
if [[ "${1:-}" != "--check" ]]; then
  # Awake for the whole run: between two boots this Mac has gone to sleep within seconds.
  if command -v caffeinate >/dev/null; then caffeinate -i -s -w $$ & fi
  if [[ $# -gt 0 ]]; then
    recordings=("$@")
  else
    recordings=()
    for group in "${groups[@]}"; do
      while IFS= read -r file; do
        recording="${file#"$REPLAYS"/}"
        recordings+=("${recording%.hsr}")
      done < <(find "$REPLAYS" -path "$REPLAYS/$group*" -name '*.hsr' | sort)
    done
  fi
  for recording in "${recordings[@]}"; do
    log="$OUT/$recording.log"
    if [[ ! -f "$REPLAYS/$recording.hsr" ]]; then
      echo "FAIL $recording: there is no data/replay/$recording.hsr" >&2
      failed=1
      continue
    fi
    if [[ -s "$log" ]]; then
      echo "skip $recording: its log is already in ${OUT#"$REPO"/}"
      continue
    fi
    seconds=$(replay_seconds "$REPLAYS/$recording.hsr")
    echo "$(date '+%H:%M') $recording: $((seconds / 60)) min"
    if RUN_TIMEOUT_S=$((seconds + 180)) "$REPO/scripts/boot.sh" --run "run_demo $recording"; then
      mkdir -p "$(dirname "$log")"
      cp "$REPO/build/qemu/events.log" "$log"
    else
      echo "FAIL $recording: the replay did not finish; no log kept" >&2
      failed=1
    fi
  done
fi
mkdir -p "$(dirname "$SUMMARY")"
{
  echo "checks 1, 2, 3 and 5 and the rerun, from the logs in docs/evidence, $(date '+%Y-%m-%d %H:%M %Z')"
  echo "commit $(git -C "$REPO" log --oneline -1)"
} > "$SUMMARY"
python3 -I "$REPO/model/evidence.py" "$EVIDENCE" "$REPLAYS" | tee -a "$SUMMARY" || failed=1
exit "$failed"
