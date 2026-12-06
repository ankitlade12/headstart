"""Writes the claims the video speaks and shows (docs/spec.md, Video script) to
build/video/claims.json, from the same sources as the README, so the two cannot disagree:
  spoken   the values video/script.json's {names} stand for: the evidence run's recordings, its
           slowest decision in whole ms (rounded up, since the line says "within"), its quiet-noise
           hours, and how soon the supervisor had actiond back in the filmed session
  rows     the results card's rows: the README's evidence checks (model/evidence.py), and the
           filmed restart
  repo     where the code is published
It stops if the evidence fails a check, or if the filmed session does: every filmed replay must
log the same trusted-path lines as the host replay (model/target_parity.py), up to where QEMU quit
for the one it cut short, and the replay in which actiond was killed must lose nothing and fire
nothing twice (model/recovery.py).

Usage: python3 -I video/claims.py   (after scripts/evidence.sh, and video/session.py)
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.append(os.path.join(ROOT, "model"))

import event_log  # noqa: E402
import evidence  # noqa: E402
import recovery  # noqa: E402
import target_parity  # noqa: E402

OUT = os.path.join(ROOT, "build", "video", "claims.json")
SESSION = os.path.join(ROOT, "build", "video", "session")
REPLAYS = os.path.join(ROOT, "data", "replay")
REPO = "github.com/ankitlade12/headstart"


def filmed_restart_ms():
    """Checks the filmed session's replays against their host replays, and returns how soon the
    supervisor had actiond back in the scene that kills it."""
    with open(os.path.join(SESSION, "session.json"), encoding="utf-8") as f:
        session = json.load(f)
    scenes, finished = session["scenes"], session["finished"]
    _, segments = target_parity.replays(event_log.read(os.path.join(SESSION, "events.log")))
    if len(segments) != len(scenes):
        raise SystemExit(f"{len(scenes)} scenes were filmed, and the log holds {len(segments)} "
                         "replays")
    down_ms = None
    for scene, segment in zip(scenes, segments):
        host = event_log.replay(os.path.join(REPLAYS, scene["recording"] + ".hsr"))
        if scene.get("cut"):  # QEMU quit during this replay: the lines up to a second before
            cut_t = finished - scene["start_wall"] - 1.0
            host = [line for line in host if line["t"] <= cut_t]
            segment = [line for line in segment if line["t"] <= cut_t]
        found = target_parity.differences(segment, host)
        if scene["scene"] == "kill":
            found += recovery.problems(segment, host, "actiond")
            down_ms = next(line["down_ms"] for line in segment if line["kind"] == "RESTART")
        if found:
            raise SystemExit(f"the filmed {scene['scene']} scene: {'; '.join(found)}")
    return down_ms


def main():
    evidence_dir = os.path.join(ROOT, "docs", "evidence")
    evidences = evidence.load(evidence_dir, REPLAYS)
    results = evidence.checks(evidence_dir, REPLAYS, evidences, evidence.strong_level_g())
    failed = [result.title for result in results if result.problems]
    if failed:
        raise SystemExit(f"the evidence fails {', '.join(failed)}: the video states none of it")
    down_ms = filmed_restart_ms()
    numbers = {
        "spoken": {
            "recordings": str(len(evidences)),
            "slowest_ms": str(math.ceil(max(evidence.firing_latencies_ms(evidences)))),
            "quiet_hours": f"{evidence.quiet_noise_hours(evidences):.1f}",
            "down_ms": f"{down_ms:.1f}",
        },
        "rows": [[result.title, result.numbers[:1].upper() + result.numbers[1:]]
                 for result in results]
                + [["Restart, as filmed", f"actiond was back {down_ms:.1f} ms after it was killed, "
                                          "and no action was lost or fired twice"]],
        "repo": REPO,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(numbers, f, indent=1)
    print(json.dumps(numbers["spoken"]))


if __name__ == "__main__":
    main()
