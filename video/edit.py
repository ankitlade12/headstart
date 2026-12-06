"""The video's edit (docs/spec.md, Video script): every shot and where its picture comes from, and
when each line of the script is spoken. Times are seconds on the video's timeline, at 30 fps,
1920x1080.

Shots:
  live    the dashboard as filmed live (build/video/session/dash), from replay time `src` of a
          scene's recording, playing at the pace it was filmed
  held    the dashboard held at replay time `src` of a scene's recording (a still, twice the
          frame's pixels), framed by `zoom`: (centre x, centre y, width) in the frame's pixels at
          the shot's start and its end, eased between
  console the QNX console as filmed live (build/video/session/console.cast), from `from_typed`
          seconds after the scene's `command` started being typed
  card    a card from video/cards/cards.html
  black   nothing
Each shot has an honesty label. The caption band, one line high, sits at the foot of the frame,
or at its head (`band='top'`) where the dashboard's foot, its health strip, matters.
"""
FPS = 30
W, H = 1920, 1080

# What the honesty labels say.
LIVE = "Live: QNX 8.0 in QEMU on a Mac. A real recording, replayed at its own pace"
SYNTHETIC = "Live: QNX 8.0 in QEMU on a Mac. A synthetic disturbance"
CONSOLE = "Live: the QNX 8.0 console"


def held(t):
    return f"Held at replay time {t:.1f} s, from this run's event log"


def shot(kind, t, d, **kw):
    return dict(kind=kind, t=t, d=d, **kw)


def still_name(still):
    """The file in build/video/stills that video/stills.py photographs a held view or a card
    into, for a shot or any dict with its kind and scene and src, or card."""
    if still["kind"] == "card":
        return f"card-{still['card']}.png"
    return f"{still['scene']}-{still['src']:.1f}.png"


# The dashboard's regions, in frame pixels (dashboard/index.html's layout at 1920x1080).
FORECAST = (640, 805, 1280)
ACTIONS = (1600, 805, 640)
DIAL = (1600, 330, 640)
GAS = (1600, 955, 640)
WHOLE = (960, 540, 1920)

SHOTS = [
    shot("black", 0.0, 0.5),
    # The hook: an earthquake's first wave, every action, then the strong shaking.
    shot("live", 0.5, 12.0, scene="hook", src=58.5, label=LIVE),
    shot("card", 12.5, 3.5, card="title"),
    # Oaxaca, 2020: the run of it in real time, then held views that explain it.
    shot("live", 16.0, 22.5, scene="quake", src=53.5, label=LIVE),
    shot("held", 38.5, 5.6, scene="quake", src=75.0, zoom=(WHOLE, FORECAST), label=held(75.0)),
    shot("held", 44.1, 11.5, scene="quake", src=75.0, zoom=(ACTIONS, ACTIONS), label=held(75.0)),
    shot("held", 55.6, 6.4, scene="quake", src=75.0, zoom=(DIAL, DIAL), label=held(75.0)),
    shot("held", 62.0, 6.2, scene="quake", src=75.0, zoom=(GAS, ACTIONS), label=held(75.0)),
    # A synthetic truck: a confirmed trigger, and nothing fires. Then quiet noise: nothing at all.
    shot("live", 68.2, 11.6, scene="truck", src=58.0, label=SYNTHETIC),
    shot("live", 79.8, 6.3, scene="quiet", src=14.0, label=LIVE),
    # Pinotepa, 2018: actiond killed after the alarm, back at once, nothing lost or repeated.
    shot("live", 86.1, 6.0, scene="kill", src=69.5, label=LIVE),
    shot("console", 92.1, 4.8, scene="kill", command="slay", from_typed=-0.4, label=CONSOLE),
    shot("live", 96.9, 8.6, scene="kill", src=76.0, label=LIVE, band="top"),
    shot("held", 105.5, 7.8, scene="kill", src=83.0, zoom=(ACTIONS, ACTIONS), label=held(83.0)),
    # Why QNX: the priorities, the design, and the status file.
    shot("console", 113.3, 9.0, scene="kill", command="pidin", from_typed=-0.4, label=CONSOLE),
    shot("card", 122.3, 12.4, card="design"),
    shot("console", 134.7, 6.0, scene="kill", command="status", from_typed=-0.4, label=CONSOLE),
    # Results, what is real, and the end.
    shot("card", 140.7, 10.8, card="results"),
    shot("card", 151.5, 8.6, card="honesty"),
    shot("card", 160.1, 6.0, card="end"),
]

# When each line of video/script.json is spoken: (line id, time).
CUES = [
    ("h1", 1.0), ("h2", 4.6), ("h3", 8.4),
    ("q1", 16.3), ("q2", 29.2), ("q3", 38.9), ("q4", 44.6), ("q5", 52.0), ("q6", 55.8),
    ("q7", 62.2),
    ("t1", 68.7), ("t2", 72.2), ("t3", 80.0),
    ("k1", 86.6), ("k2", 92.3), ("k3", 97.3), ("k4", 104.1),
    ("x1", 113.7), ("x2", 122.7), ("x3", 128.3), ("x4", 135.0),
    ("r1", 141.1), ("r2", 151.9), ("r3", 160.5),
]

LENGTH = SHOTS[-1]["t"] + SHOTS[-1]["d"]
