"""Films the demo video's footage live on the QNX target (docs/spec.md, Video script), in one boot.

scripts/boot.sh runs with its console on a pseudo-terminal, as in a terminal window; this script
types each scene's commands into it, as a person would, at moments keyed to the event log:
  hook    run_demo 2021-09-08-acapulco-m7.0/014     every action fires before strong shaking
  quake   run_demo 2020-06-23-oaxaca-m7.4/001       the alarm, elevator and exits by forecast
  truck   run_demo synthetic/truck-5gal             a confirmed trigger, and nothing fires
  kill    run_demo 2018-02-16-pinotepa-m7.2/006 &   at replay time 75 s, after the alarm fired,
                                                    slay -f -s KILL actiond; then pidin and
                                                    cat /dev/headstart/status while it runs
  quiet   run_demo quiet/001-2018-10-16T18 &        an hour of quiet noise, filmed for its first
                                                    40 s, armed and calm; it is cut there
Meanwhile dashboard/bridge.py follows the event log, and video/capture.mjs films the dashboard.
Into build/video/session: dash/ (frames and times.json), console.cast (the console's output, each
piece with its wall-clock time, as asciinema writes it), events.log (the boot's event log) and
session.json (each scene's recording, the wall-clock time of its replay's start, when each
command was typed, and whether QEMU quit during it). Then Ctrl-A, then X quits QEMU.

Build the image first (scripts/build.sh), and run nothing else in QEMU meanwhile: the image's disk
and build/qemu are shared. Usage: python3 -I video/session.py   (about 16 minutes)
"""
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
EVENTS = os.path.join(ROOT, "build", "qemu", "events.log")
OUT = os.path.join(ROOT, "build", "video", "session")
PORT = 8710  # the bridge's, for this session only
TYPING_S = 0.06  # between two typed characters
ESCAPES = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class Console:
    """The guest's console on a pseudo-terminal: what it prints, kept with wall-clock times."""

    def __init__(self, cast_path):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:  # the child: boot.sh, its console on this pseudo-terminal
            os.chdir(ROOT)
            os.execv(os.path.join(ROOT, "scripts", "boot.sh"), ["boot.sh"])
        self.cast = open(cast_path, "w", encoding="utf-8")
        self.cast.write(json.dumps({"version": 2, "width": 100, "height": 30,
                                    "timestamp": int(time.time())}) + "\n")
        self.text = ""

    def pump(self, seconds):
        """Reads what the console prints for this long."""
        end = time.time() + seconds
        while (left := end - time.time()) > 0:
            ready, _, _ = select.select([self.fd], [], [], min(left, 0.05))
            if ready:
                try:
                    data = os.read(self.fd, 4096).decode("utf-8", "replace")
                except OSError:  # QEMU has quit, as Linux reports it
                    return
                if not data:  # QEMU has quit, as macOS reports it: the end of the file
                    return
                self.cast.write(json.dumps([time.time(), "o", data]) + "\n")
                self.text += data

    def lines(self):
        return [ESCAPES.sub("", line).replace("\r", "") for line in self.text.split("\n")]

    def type(self, text, enter=True):
        """Types text, a character at a time; returns when the typing started."""
        started = time.time()
        for ch in text + ("\r" if enter else ""):
            os.write(self.fd, ch.encode())
            self.pump(TYPING_S)
        return started

    def wait(self, pattern, timeout_s, since=0):
        """Waits for a console line matching the pattern, among lines after the first `since`."""
        end = time.time() + timeout_s
        while time.time() < end:
            if any(re.search(pattern, line) for line in self.lines()[since:]):
                return True
            self.pump(0.2)
        raise TimeoutError(f"the console never showed {pattern!r}")


def event_lines():
    try:
        with open(EVENTS, encoding="utf-8", errors="replace") as f:
            return [line.split() for line in f if line.strip()]
    except FileNotFoundError:
        return []


def wait_event(console, found, timeout_s):
    """Waits until found(event lines) returns something, reading the console meanwhile."""
    end = time.time() + timeout_s
    while time.time() < end:
        result = found(event_lines())
        if result is not None:
            return result
        console.pump(0.05)
    raise TimeoutError("an event line never came")


def field(words, key):
    return next(w.split("=", 1)[1] for w in words if w.startswith(key + "="))


def replay_started(recording):
    """The REPLAY line of this recording, once logged."""
    def found(lines):
        for words in lines:
            if (words[2] == "REPLAY" and field(words, "recording") == recording
                    and words[0] == "t=0.000"):
                return words
        return None
    return found


def after_replay(recording, process, kind, extra=None):
    """The first line of this kind after this recording's REPLAY line."""
    def found(lines):
        seen = False
        for words in lines:
            if words[2] == "REPLAY" and field(words, "recording") == recording:
                seen = True
            elif (seen and words[1] == process and words[2] == kind
                  and (extra is None or extra in words)):
                return words
        return None
    return found


def run_demo(console, session, scene, recording, background=False):
    """Types run_demo for one recording; returns its scene's record once its replay is under way."""
    typed = console.type(f"run_demo {recording}" + (" &" if background else ""))
    replay = wait_event(console, replay_started(recording), 60)
    seen = time.time()
    start_ns = int(field(replay, "start_ns"))
    # The guest's clock, mono_ns, against the Mac's wall clock: start_ns is when sample 0 was due,
    # and the REPLAY line was seen here (seen) shortly after it was logged (mono_ns).
    offset = seen - int(field(replay, "mono_ns")) / 1e9
    record = {"scene": scene, "recording": recording, "typed": typed,
              "start_wall": start_ns / 1e9 + offset, "commands": []}
    session["scenes"].append(record)
    return record


def main():
    if not os.path.exists(os.path.join(ROOT, "build", "image", "x86_64", "output", "disk-qemu")):
        sys.exit("No image: run scripts/build.sh first.")
    if subprocess.run(["pgrep", "-q", "qemu-system"]).returncode == 0:
        sys.exit("QEMU is running already, perhaps the evidence run: boot.sh would empty its "
                 "event log.")
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    session = {"scenes": []}
    console = Console(os.path.join(OUT, "console.cast"))
    helpers = []
    try:
        console.wait(r"^headstart: ready$", 300)
        bridge = os.path.join(ROOT, "dashboard", "bridge.py")
        helpers.append(subprocess.Popen([sys.executable, "-I", bridge, "live", EVENTS, "--port",
                                         str(PORT)],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        console.pump(1.0)
        helpers.append(subprocess.Popen(["node", os.path.join(HERE, "capture.mjs"), "film",
                                         f"http://127.0.0.1:{PORT}/", os.path.join(OUT, "dash")]))
        console.pump(4.0)  # the page loads, and shows the boot's lines

        for scene, recording in (("hook", "2021-09-08-acapulco-m7.0/014"),
                                 ("quake", "2020-06-23-oaxaca-m7.4/001"),
                                 ("truck", "synthetic/truck-5gal")):
            run_demo(console, session, scene, recording)
            wait_event(console, after_replay(recording, "sensord", "END"), 600)
            console.wait(r"^# ?$", 30, since=len(console.lines()) - 3)
            console.pump(3.0)

        recording = "2018-02-16-pinotepa-m7.2/006"
        kill = run_demo(console, session, "kill", recording, background=True)
        wait_event(console, after_replay(recording, "actiond", "FIRE", "action=alarm"), 200)
        console.pump(max(0.0, kill["start_wall"] + 75.0 - time.time()))
        typed = console.type("slay -f -s KILL actiond")
        kill["commands"].append({"typed": typed, "command": "slay"})
        wait_event(console, after_replay(recording, "supervisor", "RESTART"), 30)
        console.pump(max(0.0, kill["start_wall"] + 86.0 - time.time()))
        # The guest has egrep (toybox), not grep.
        pidin = 'pidin -F "%N %p" | egrep "^(supervisor|actiond|detectd|sensord|statusd) "'
        for name, command in (("pidin", pidin), ("status", "cat /dev/headstart/status")):
            kill["commands"].append({"typed": console.type(command), "command": name})
            console.pump(6.0)
        wait_event(console, after_replay(recording, "sensord", "END"), 400)
        console.pump(4.0)

        # Quiet noise last, since its replay lasts an hour: QEMU quits 40 s into it.
        recording = "quiet/001-2018-10-16T18"
        quiet = run_demo(console, session, "quiet", recording, background=True)
        quiet["cut"] = True
        wait_event(console, after_replay(recording, "detectd", "ARMED"), 60)
        console.pump(max(0.0, quiet["start_wall"] + 40.0 - time.time()))
    finally:
        session["finished"] = time.time()
        for helper in reversed(helpers):
            helper.terminate()
        try:
            console.type("\x01x", enter=False)  # Ctrl-A, then X: QEMU quits
            console.pump(3.0)
        except OSError:  # it had quit already, and its console is gone
            pass
        os.waitpid(console.pid, 0)
        console.cast.close()
        for helper in reversed(helpers):
            try:
                helper.wait(timeout=30)
            except subprocess.TimeoutExpired:
                helper.kill()
        shutil.copy(EVENTS, os.path.join(OUT, "events.log"))
        with open(os.path.join(OUT, "session.json"), "w", encoding="utf-8") as f:
            json.dump(session, f, indent=1)
    print(f"filmed {len(session['scenes'])} scenes into {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
