"""Event lines (spec: Dashboard; ADR-0005): parse them, and get them from the host replay tool.

build/host/replay_scan (make tools) replays a replay file through detectd's C detector and writes
the event lines detectd writes, so the pipeline and the tests read the same lines the target will
log. Standard library only.
"""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
REPLAY_SCAN = os.path.join(HERE, "..", "build", "host", "replay_scan")


def parse_line(line):
    """One event line ("t=<s> <process> <KIND> key=value ...") as a dict: t, process, kind (what
    happened: TRIGGER, FORECAST, ...), and each field, as an int or a float where it reads as
    one."""
    parts = line.split()
    parsed = {"t": float(parts[0][2:]), "process": parts[1], "kind": parts[2]}
    for field in parts[3:]:
        key, value = field.split("=", 1)
        for number in (int, float):
            try:
                parsed[key] = number(value)
                break
            except ValueError:
                continue
        else:
            parsed[key] = value
    return parsed


def read(path):
    """The event lines of an event log file, parsed; blank lines are left out."""
    with open(path, encoding="utf-8") as f:
        return [parse_line(line) for line in f if line.strip()]


def replay(path, model_path=None):
    """The event lines of one replay file through the C detector, parsed. When the recording has
    an earthquake origin, each line also carries after_origin_s. model_path: a forecast model
    that model/export_c.py wrote, instead of the compiled one."""
    if not os.access(REPLAY_SCAN, os.X_OK):
        raise RuntimeError(f"{REPLAY_SCAN} is missing: run `make tools` first")
    args = [REPLAY_SCAN] + (["--model", model_path] if model_path else []) + [path]
    out = subprocess.run(args, capture_output=True, text=True, check=True).stdout
    lines = [parse_line(line) for line in out.splitlines()]
    origin_t = lines[0].get("origin_t")
    if origin_t is not None:
        for line in lines:
            line["after_origin_s"] = line["t"] - origin_t
    return lines


def first(lines, kind, key="after_origin_s"):
    """The `key` of the first line of this kind, or None."""
    return next((line[key] for line in lines if line["kind"] == kind), None)
