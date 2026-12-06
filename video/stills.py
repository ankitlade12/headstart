"""Photographs the video's stills (docs/spec.md, Video script) into build/video/stills: each held
view that video/edit.py asks for, and each card in video/cards/cards.html, at twice the frame's
pixels. Three held views are also the README's pictures of the dashboard, copied to build/release
for release v0.1.0's assets; video/render.py draws the fourth, the console's.

A held view is the dashboard held at a replay time (?t=), played from that replay's own lines in
the session's event log (build/video/session/events.log): the boot's lines before the first
replay, then the replay's, from the line after the previous replay's END to its own END.

Usage: python3 -I video/stills.py   (Node and video/node_modules for video/capture.mjs)
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import edit  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
BUILD = os.path.join(ROOT, "build", "video")
OUT = os.path.join(BUILD, "stills")
BRIDGE_PORT, PAGES_PORT = 8711, 8712
RELEASE = os.path.join(ROOT, "build", "release")
# The README's pictures of the dashboard (README.md, its table of four): (scene, replay time).
README_VIEWS = {"earthquake": ("quake", 75.0), "recovery": ("kill", 83.0), "truck": ("truck", 75.0)}


def replay_logs(lines, recordings):
    """{recording: its lines, after the boot's}, from a boot's event log, for each of these
    recordings; each must have ended in the boot."""
    boot = []
    for line in lines:
        if line.split()[2] in ("REPLAY", "RESET"):
            break
        boot.append(line)
    found, current = {}, []
    for line in lines[len(boot):]:
        current.append(line)
        words = line.split()
        if words[1] == "sensord" and words[2] == "END":
            replay = next(w for l in current for w in l.split()
                          if w.startswith("recording=") and " REPLAY " in l)
            found[replay.split("=", 1)[1]] = boot + current
            current = []
    missing = [recording for recording in recordings if recording not in found]
    if missing:
        raise SystemExit(f"the session's event log has no END line for {', '.join(missing)}")
    return {recording: found[recording] for recording in recordings}


def photograph(url, path):
    subprocess.run(["node", os.path.join(HERE, "capture.mjs"), "still", url, path], check=True,
                   stdout=subprocess.DEVNULL)


def serve(args, port):
    """Starts a server, and returns it once it answers on its port."""
    server = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.1).close()
            return server
        except OSError:
            time.sleep(0.1)
    server.terminate()
    raise SystemExit(f"nothing answered on port {port}: {' '.join(args)}")


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(BUILD, "session", "session.json"), encoding="utf-8") as f:
        scenes = {s["scene"]: s["recording"] for s in json.load(f)["scenes"]}
    with open(os.path.join(BUILD, "session", "events.log"), encoding="utf-8") as f:
        lines = [line for line in f if line.strip()]
    held = ({(s["scene"], s["src"]) for s in edit.SHOTS if s["kind"] == "held"}
            | set(README_VIEWS.values()))
    held_scenes = sorted({scene for scene, _ in held})
    logs = replay_logs(lines, [scenes[scene] for scene in held_scenes])
    for scene in held_scenes:
        log = os.path.join(OUT, f"{scene}.log")
        with open(log, "w", encoding="utf-8") as f:
            f.writelines(logs[scenes[scene]])
        # Played from the captured log, so the page says so, and at once: a held page asks for
        # the lines only once, so they must all be there by then.
        bridge = serve([sys.executable, "-I", os.path.join(ROOT, "dashboard", "bridge.py"), "play",
                        log, "--speed", "1000000", "--port", str(BRIDGE_PORT)], BRIDGE_PORT)
        try:
            for src in sorted(src for s, src in held if s == scene):
                name = edit.still_name(dict(kind="held", scene=scene, src=src))
                photograph(f"http://127.0.0.1:{BRIDGE_PORT}/?t={src}", os.path.join(OUT, name))
                print(f"held view: {scene} at {src:.1f} s")
        finally:
            bridge.terminate()
            bridge.wait()
    os.makedirs(RELEASE, exist_ok=True)
    for name, (scene, src) in README_VIEWS.items():
        shutil.copyfile(os.path.join(OUT, edit.still_name(dict(kind="held", scene=scene, src=src))),
                        os.path.join(RELEASE, f"{name}.png"))
        print(f"README picture: build/release/{name}.png")
    pages = serve([sys.executable, "-I", "-m", "http.server", str(PAGES_PORT), "--bind",
                   "127.0.0.1", "--directory", ROOT], PAGES_PORT)
    try:
        for card in sorted({s["card"] for s in edit.SHOTS if s["kind"] == "card"}):
            photograph(f"http://127.0.0.1:{PAGES_PORT}/video/cards/cards.html?card={card}",
                       os.path.join(OUT, edit.still_name(dict(kind="card", card=card))))
            print(f"card: {card}")
    finally:
        pages.terminate()
        pages.wait()


if __name__ == "__main__":
    main()
