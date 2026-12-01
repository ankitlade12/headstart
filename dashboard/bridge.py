"""The dashboard's bridge (spec: Dashboard; ADR-0005): serves the page and the event lines to it.

The page (dashboard/index.html) reads the event lines as a Server-Sent Events stream from /stream
(or all at once from /lines, when it is held at a replay time with ?t=<seconds>, for
screenshots), learns from /meta where they come from and at what pace, and fetches the replay
file a REPLAY line names from /replay/<recording id>.hsr, so its waveform panel plots the
recording sensord is replaying. Nothing on the target depends on the bridge or the page.

Every stream starts with a POLICY line from build/host/replay_scan --policy: the action policy
compiled from src/actiond/policy_config.h, its one home, so the page holds no copy of it. The
target is built from the same file. Then the lines come from one of three sources:
  live FILE          follow FILE as it grows: the log QEMU writes from the guest's second serial
                     port. The bridge waits for the file, and starts again from its top when a
                     reboot truncates it.
  play FILE          play a captured event log, paced by each line's replay time t
  scan REPLAY_FILE   run build/host/replay_scan on a replay file and play its lines, paced the
                     same way: the dashboard without the target

Usage: python3 -I dashboard/bridge.py {live,play,scan} PATH [--port 8000] [--speed 1]
                                     [--replay data/replay]
Standard library only.
"""
import argparse
import http.server
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
PAGE = os.path.join(HERE, "index.html")
SCRIPT = os.path.join(HERE, "headstart.mjs")  # the page's logic, an ES module
FONT = os.path.join(HERE, "fonts", "archivo-latin.woff2")  # Archivo, SIL OFL 1.1 (fonts/OFL.txt)
REPLAY_SCAN = os.path.join(ROOT, "build", "host", "replay_scan")
RECORDING_ID = re.compile(r"^[a-z0-9][a-z0-9.-]*/[A-Za-z0-9][A-Za-z0-9.-]*$")
LINE_TIME = re.compile(r"^t=(\d+(?:\.\d+)?)\s")


def replay_time(line):
    """The replay time t of an event line, or None if the line is not one."""
    m = LINE_TIME.match(line)
    return float(m.group(1)) if m else None


def paced(lines, speed=1.0, clock=time.monotonic, sleep=time.sleep):
    """Yields event lines at the pace their replay times set, `speed` times faster. A REPLAY line
    starts a new recording, and so a new clock."""
    start = None
    for line in lines:
        t = replay_time(line)
        if t is None:
            continue
        if start is None or " REPLAY " in line:
            start = clock() - t / speed
        wait = start + t / speed - clock()
        if wait > 0:
            sleep(wait)
        yield line


def followed(path, poll_s=0.1, sleep=time.sleep):
    """Yields each complete line of a growing file as it is written, from its start. It waits for
    the file to appear, and starts again from the top when the file is truncated or replaced, as
    QEMU's serial file is on each boot."""
    while not os.path.exists(path):
        sleep(poll_s)
    f = open(path, "rb")
    partial = b""
    try:
        while True:
            chunk = f.readline()
            if chunk:
                partial += chunk
                if partial.endswith(b"\n"):
                    yield partial.decode("ascii", "replace").rstrip("\r\n")
                    partial = b""
                continue
            try:
                now = os.stat(path)
                restarted = now.st_size < f.tell() or now.st_ino != os.fstat(f.fileno()).st_ino
            except FileNotFoundError:
                restarted = False  # gone for a moment: keep the open file until it is back
            if restarted:
                f.close()
                f = open(path, "rb")
                partial = b""
            else:
                sleep(poll_s)
    finally:
        f.close()


def replay_file_path(replay_root, recording_id):
    """The replay file of a recording id from a REPLAY line, or None: the id must look like one
    and the file must lie under replay_root."""
    if not RECORDING_ID.match(recording_id) or ".." in recording_id:
        return None
    root = os.path.realpath(replay_root)
    path = os.path.realpath(os.path.join(root, recording_id + ".hsr"))
    if os.path.commonpath([root, path]) != root or not os.path.isfile(path):
        return None
    return path


class LogLines:
    """Every event line so far, shared by the source thread and the page connections."""

    def __init__(self):
        self.lines = []
        self.changed = threading.Condition()

    def add(self, line):
        with self.changed:
            self.lines.append(line)
            self.changed.notify_all()

    def after(self, index, timeout_s):
        """The lines from `index` on, waiting up to timeout_s for one to arrive."""
        with self.changed:
            if len(self.lines) <= index:
                self.changed.wait(timeout_s)
            return self.lines[index:]


def sse_message(index, line):
    """One Server-Sent Events message carrying an event line, with its index as the id."""
    return f"id: {index}\ndata: {line}\n\n".encode("ascii", errors="replace")


def make_handler(log, replay_root, source="live", speed=1.0):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # quiet: the terminal shows the replay
            pass

        def send_body(self, body, content_type):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def send_file(self, path, content_type):
            with open(path, "rb") as f:
                self.send_body(f.read(), content_type)

        def do_GET(self):
            path = urllib.parse.urlsplit(self.path).path  # the page takes ?t= for itself
            if path in ("/", "/index.html"):
                self.send_file(PAGE, "text/html; charset=utf-8")
            elif path == "/headstart.mjs":
                self.send_file(SCRIPT, "text/javascript; charset=utf-8")
            elif path == "/fonts/archivo-latin.woff2":
                self.send_file(FONT, "font/woff2")
            elif path == "/meta":  # where the lines come from, and the pace of their clock
                self.send_body(json.dumps({"source": source, "speed": speed}).encode("ascii"),
                               "application/json")
            elif path == "/lines":  # every line so far, at once: the page's held view (?t=)
                self.send_body("".join(line + "\n" for line in log.after(0, 0)).encode(
                    "ascii", "replace"), "text/plain; charset=us-ascii")
            elif path == "/stream":
                self.stream_lines()
            elif path.startswith("/replay/") and path.endswith(".hsr"):
                found = replay_file_path(replay_root, path[len("/replay/"):-len(".hsr")])
                if found is None:
                    self.send_error(404, "no such replay file")
                else:
                    self.send_file(found, "application/octet-stream")
            else:
                self.send_error(404)

        def stream_lines(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            index = int(self.headers.get("Last-Event-ID", "-1")) + 1
            try:
                while True:
                    new = log.after(index, timeout_s=15.0)
                    for line in new:
                        self.wfile.write(sse_message(index, line))
                        index += 1
                    if not new:
                        self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                return

    return Handler


def replay_scan(*args):
    """The lines build/host/replay_scan writes for these arguments."""
    if not os.access(REPLAY_SCAN, os.X_OK):
        raise SystemExit(f"{REPLAY_SCAN} is missing: run `make tools` first")
    out = subprocess.run([REPLAY_SCAN, *args], capture_output=True, text=True, check=True)
    return out.stdout.splitlines()


def policy_line():
    """The POLICY line of the compiled action policy (src/actiond/policy_config.h)."""
    return replay_scan("--policy")[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", choices=["live", "play", "scan"])
    ap.add_argument("path", metavar="FILE_OR_REPLAY_FILE")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--speed", type=float, default=1.0, help="play and scan: pace multiplier")
    ap.add_argument("--replay", default=os.path.join(ROOT, "data", "replay"),
                    help="where the replay files that REPLAY lines name are")
    args = ap.parse_args()
    log = LogLines()
    log.add(policy_line())
    if args.source == "live":
        lines = followed(args.path)
    elif args.source == "play":
        with open(args.path, encoding="ascii", errors="replace") as f:
            lines = paced(f.read().splitlines(), args.speed)
    else:
        lines = paced(replay_scan(args.path), args.speed)
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", args.port),
        make_handler(log, args.replay, args.source, 1.0 if args.source == "live" else args.speed))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"dashboard: http://127.0.0.1:{args.port}/ ({args.source} {args.path})", flush=True)
    try:
        for line in lines:
            log.add(line)
        print("the event log ended; the page keeps what it has (Ctrl-C to stop)", flush=True)
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.shutdown()
        return 0


if __name__ == "__main__":
    sys.exit(main())
