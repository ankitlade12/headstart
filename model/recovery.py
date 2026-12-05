"""Check 6 on the target (spec: Testing and acceptance criteria; ADR-0006): killing any one process
except the supervisor during a replay loses nothing. Every action that fires in the uninterrupted
replay still fires, none fires twice, the replay reaches its end, and the killed process is back
within 1 s, with no other process restarted (a restart never takes its clients down). The kill
must fall between two firings, so it tests both the latches that stand and the restarted path.

The uninterrupted replay is the host replay of the same replay file. The supervisor's RESTART line
gives down_ms, from the death to the process being back: for a server, its name attached again.
sensord is back once it resumes, which its second REPLAY line marks, so its time back runs from
the death to that line.

Usage: python3 -I model/recovery.py EVENT_LOG REPLAY_FILE PROCESS
  EVENT_LOG    the target's event log, as QEMU wrote it (build/qemu/events.log)
  REPLAY_FILE  the replay file the target replayed
  PROCESS      the process killed during the replay
Exits 1 if anything was lost. Standard library only.
"""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import event_log  # noqa: E402

BACK_WITHIN_MS = 1000.0  # the spec's restart target


def fired(lines):
    """How many FIRE lines each action has."""
    return collections.Counter(line["action"] for line in lines if line["kind"] == "FIRE")


def restart_problems(target, killed):
    """What is wrong with the restarts, and the killed process's death time if it came back."""
    restarts = [line for line in target if line["kind"] == "RESTART"]
    counts = collections.Counter(line["process"] for line in restarts)
    found = [f"{process} restarted too, though only {killed} was killed"
             for process in sorted(counts) if process != killed]
    if counts[killed] != 1:
        found.append(f"{killed} was killed once but restarted {counts[killed]} times")
        return found, None
    restart = next(line for line in restarts if line["process"] == killed)
    died_ns = restart["mono_ns"] - restart["down_ms"] * 1e6
    if restart["down_ms"] >= BACK_WITHIN_MS:
        found.append(f"{killed} was back after {restart['down_ms']} ms, not within "
                     f"{BACK_WITHIN_MS:.0f} ms")
    if killed == "sensord":
        resumed = next((line for line in target if line["kind"] == "REPLAY" and line["t"] > 0
                        and line["mono_ns"] > died_ns), None)
        if resumed is None or (resumed["mono_ns"] - died_ns) / 1e6 >= BACK_WITHIN_MS:
            found.append(f"sensord did not resume, with a second REPLAY line, within "
                         f"{BACK_WITHIN_MS:.0f} ms of its death")
    return found, died_ns


def problems(target, host, killed):
    """What the run with the kill lost, one sentence each; [] if nothing. target and host are
    parsed event lines (event_log.parse_line); killed is the process killed during the replay."""
    found, died_ns = restart_problems(target, killed)
    firings = [line["mono_ns"] for line in target if line["kind"] == "FIRE"]
    if died_ns is not None and not (firings and min(firings) < died_ns < max(firings)):
        found.append(f"{killed}'s death did not fall between two firings, so it tested neither a "
                     "latch that stands nor the restarted path")
    on_target, uninterrupted = fired(target), fired(host)
    for action in sorted(set(on_target) | set(uninterrupted)):
        if uninterrupted[action] and on_target[action] == 0:
            found.append(f"{action} fires in the uninterrupted replay but never fired")
        elif not uninterrupted[action]:
            found.append(f"{action} fired {on_target[action]} time(s), and never fires in the "
                         "uninterrupted replay")
        elif on_target[action] > 1:
            found.append(f"{action} fired {on_target[action]} times")
    if not any(line["kind"] == "END" for line in target):
        found.append("the replay never reached its END line")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("event_log", help="the target's event log (build/qemu/events.log)")
    parser.add_argument("replay_file", help="the replay file the target replayed")
    parser.add_argument("killed", help="the process killed during the replay")
    args = parser.parse_args()
    target = event_log.read(args.event_log)
    found = problems(target, event_log.replay(args.replay_file), args.killed)
    for problem in found:
        print(f"FAIL {problem}")
    if found:
        return 1
    restart = next(line for line in target if line["kind"] == "RESTART")
    actions = ", ".join(sorted(fired(target)))
    print(f"ok   {args.killed} was back {restart['down_ms']} ms after its death, nothing else "
          f"restarted, and {actions} each fired once, as in the uninterrupted replay")
    return 0


if __name__ == "__main__":
    sys.exit(main())
