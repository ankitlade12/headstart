"""The status file as the guest's console showed it (spec: ticket 13). After the replay,
/dev/headstart/status must show each action as the event log fired it. If a busy reader recorded
the states it read during the replay (scripts/check-status.sh), each must be whole, every action
either not fired or fired as the event log has it, and no action may be unfired once fired: a read
never shows half a change.

Usage: python3 -I model/status_states.py EVENT_LOG CONSOLE_LOG
Exits 1 on a problem. Standard library only.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import event_log  # noqa: E402

ACTIONS = ("alarm", "elevator", "exits", "gas")
LINE = re.compile(r"^(\w+) +(?:not fired|fired at t=([0-9.]+) by the (\w+):)")


def fired_as_logged(events):
    """action -> (t, cause) of its first FIRE line."""
    found = {}
    for line in events:
        if line["kind"] == "FIRE" and line["action"] not in found:
            found[line["action"]] = (f"{line['t']:.3f}", line["cause"])
    return found


def parse_state(lines):
    """action -> (t, cause) if fired or None, from one status text's lines; None if malformed."""
    state = {}
    for text in lines:
        m = LINE.match(text.strip())
        if not m or m.group(1) not in ACTIONS:
            return None
        state[m.group(1)] = (m.group(2), m.group(3)) if m.group(2) else None
    return state if tuple(state) == ACTIONS else None


def section(console, start, end_pattern):
    """The console lines after the line `start`, up to the next line matching end_pattern."""
    lines = console.splitlines()
    if start not in lines:
        return None
    rest = lines[lines.index(start) + 1:]
    stop = next((i for i, text in enumerate(rest) if re.match(end_pattern, text)), len(rest))
    return rest[:stop]


def problems(events, console):
    """What is wrong with the status the console showed, one sentence each; [] if nothing."""
    logged = fired_as_logged(events)
    found = []
    after = section(console, "headstart: status after the replay", r"^headstart: ")
    if after is not None:
        state = parse_state([text for text in after if text.strip()])
        if state is None:
            found.append("after the replay the status file was not four action lines")
        else:
            for action in ACTIONS:
                if state[action] != logged.get(action):
                    found.append(f"after the replay the status file shows {action} as "
                                 f"{state[action] or 'not fired'}, the event log as "
                                 f"{logged.get(action) or 'not fired'}")
    states = section(console, "headstart: states read", r"^headstart: end of states")
    previous = None
    for number, record in enumerate(states or [], start=1):
        state = parse_state(record.split("|"))
        if state is None:
            found.append(f"state {number} read was not four action lines: {record}")
            continue
        for action in ACTIONS:
            if state[action] is not None and state[action] != logged.get(action):
                found.append(f"state {number} read shows {action} fired as {state[action]}, "
                             f"which the event log never fired")
            if previous and previous[action] is not None and state[action] is None:
                found.append(f"state {number} read shows {action} not fired after it had fired")
        previous = state
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("event_log", help="the target's event log (build/qemu/events.log)")
    parser.add_argument("console_log", help="the guest's console (build/qemu/console.log)")
    args = parser.parse_args()
    with open(args.console_log, encoding="utf-8", errors="replace") as f:
        console = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\r", "", f.read())
    found = problems(event_log.read(args.event_log), console)
    for problem in found:
        print(f"FAIL {problem}")
    if found:
        return 1
    states = section(console, "headstart: states read", r"^headstart: end of states")
    read = f", and all {len(states)} distinct states read during it were whole" if states else ""
    print(f"ok   after the replay the status file showed each action as the event log fired it{read}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
