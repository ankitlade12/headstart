"""Draws the video's pictures (docs/spec.md, Video script): build/video/frames/f#####.jpg, 30 a
second, 1920x1080, cut as video/edit.py says from the session's footage (video/session.py), the
held views and the cards (video/stills.py), with each spoken line as a caption and each shot's
honesty label in a band one line high. A whole run also draws the README's picture of the
console, build/release/console.png. The look is the dashboard's: white enamel, black ink, two
greys, Archivo, square corners, nothing floating; the QNX console is drawn in JetBrains Mono,
black on white.

Usage: .venv-video/bin/python -I video/render.py [FROM_S TO_S]   (a stretch, for checking)
"""
import bisect
import json
import os
import re
import sys

import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import edit  # noqa: E402
import voice  # noqa: E402

ROOT = os.path.join(HERE, "..")
BUILD = os.path.join(ROOT, "build", "video")
SESSION = os.path.join(BUILD, "session")
OUT = os.path.join(BUILD, "frames")
RELEASE = os.path.join(ROOT, "build", "release")
W, H, FPS = edit.W, edit.H, edit.FPS

PAPER, INK, QUIET, RULE = (255, 255, 255), (17, 17, 17), (95, 95, 90), (212, 212, 207)
BAND = 72        # the caption band's height
GUTTER = 32
ARCHIVO = os.path.join(ROOT, "dashboard", "fonts", "archivo-latin.woff2")
MONO = os.path.join(HERE, "fonts", "JetBrainsMono.ttf")


def font(path, size, weight):
    f = ImageFont.truetype(path, size)
    f.set_variation_by_axes([weight])
    return f


CAPTION = font(ARCHIVO, 36, 500)
LABEL = font(ARCHIVO, 18, 400)
CONSOLE_SIZE = 34
CONSOLE_LINE = 48
CONSOLE_TEXT = font(MONO, CONSOLE_SIZE, 400)
CONSOLE_TYPED = font(MONO, CONSOLE_SIZE, 600)
ESCAPES = re.compile(r"\x1b(\[[0-9;?]*[A-Za-z]|[()][0-9A-Za-z]|[=>])")


class Session:
    """The live footage: the dashboard's frames, the console's output, and each scene's times."""

    def __init__(self):
        with open(os.path.join(SESSION, "session.json"), encoding="utf-8") as f:
            self.scenes = {s["scene"]: s for s in json.load(f)["scenes"]}
        with open(os.path.join(SESSION, "dash", "times.json"), encoding="utf-8") as f:
            self.frame_times = json.load(f)
        self.cast_times, self.cast_text = [], []
        with open(os.path.join(SESSION, "console.cast"), encoding="utf-8") as f:
            next(f)  # the header
            for line in f:
                t, _, text = json.loads(line)
                self.cast_times.append(t)
                self.cast_text.append(text)

    def dash_frame(self, wall):
        """The dashboard as last filmed at or before this wall-clock time."""
        i = max(0, bisect.bisect_right(self.frame_times, wall) - 1)
        return os.path.join(SESSION, "dash", f"f{i:06d}.jpg")

    def console_lines(self, wall):
        """The console's lines at this wall-clock time, as a terminal shows them."""
        n = bisect.bisect_right(self.cast_times, wall)
        text = ESCAPES.sub("", "".join(self.cast_text[:n])).replace("\x07", "")
        lines, line = [], ""
        for ch in text:
            if ch == "\n":
                lines.append(line)
                line = ""
            elif ch == "\r":
                pass  # QEMU's console ends lines with \r\n; a lone \r rewrites nothing we show
            elif ch == "\b":
                line = line[:-1]
            elif ch >= " ":
                line += ch
        return lines + [line]

    def wall(self, shot, now):
        """The wall-clock time a shot shows at `now` on the timeline."""
        scene = self.scenes[shot["scene"]]
        if "command" in shot:
            typed = next(c["typed"] for c in scene["commands"] if c["command"] == shot["command"])
            return typed + shot["from_typed"] + (now - shot["t"])
        return scene["start_wall"] + shot["src"] + (now - shot["t"])


def eased(a, b, x):
    x = x * x * (3 - 2 * x)  # smoothstep
    return tuple(p + (q - p) * x for p, q in zip(a, b))


def framed(image, zoom, scale):
    """The part of an image a zoom (centre x, centre y, width, in frame pixels) frames."""
    cx, cy, w = (v * scale for v in zoom)
    h = w * H / W
    left = min(max(cx - w / 2, 0), image.width - w)
    top = min(max(cy - h / 2, 0), image.height - h)
    return image.resize((W, H), Image.LANCZOS, box=(left, top, left + w, top + h))


def console_picture(lines):
    """The console, black on white, its last lines filling the frame above the band."""
    picture = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(picture)
    rows = (H - BAND - 2 * GUTTER) // CONSOLE_LINE
    shown = lines[-rows:]
    for row, line in enumerate(shown):
        y = GUTTER + row * CONSOLE_LINE
        if line.startswith("# "):  # the shell's prompt, then what was typed after it
            draw.text((GUTTER * 2, y), "#", font=CONSOLE_TEXT, fill=QUIET)
            draw.text((GUTTER * 2 + CONSOLE_TEXT.getlength("# "), y), line[2:], font=CONSOLE_TYPED,
                      fill=INK)
        else:
            draw.text((GUTTER * 2, y), line, font=CONSOLE_TEXT, fill=INK)
    last = shown[-1] if shown else ""
    x = GUTTER * 2 + (CONSOLE_TYPED if last.startswith("# ") else CONSOLE_TEXT).getlength(last)
    y = GUTTER + (len(shown) - 1) * CONSOLE_LINE
    draw.rectangle((x + 2, y + 4, x + 2 + CONSOLE_SIZE * 0.6, y + CONSOLE_SIZE + 6),
                   fill=INK)  # the cursor
    return picture


def caption_chunks(text, start, duration):
    """A spoken line as captions one band wide: (text, from, to), timed by their share of words."""
    width = W - 2 * GUTTER - 520  # the label's room at the right
    chunks, current = [], []
    for word in text.split():
        if current and CAPTION.getlength(" ".join(current + [word])) > width:
            chunks.append(current)
            current = []
        current.append(word)
    chunks.append(current)
    total = sum(len(c) for c in chunks)
    timed, at = [], start
    for chunk in chunks:
        length = duration * len(chunk) / total
        timed.append((" ".join(chunk), at, at + length))
        at += length
    return timed


def captions():
    lines = {line["id"]: line["text"] for line in voice.script()["lines"]}
    timed = []
    for line_id, start in edit.CUES:
        path = os.path.join(BUILD, "voice", f"{line_id}.wav")
        if os.path.exists(path):
            timed += caption_chunks(lines[line_id], start, sf.info(path).duration)
    return timed


def draw_band(picture, caption, label, top):
    draw = ImageDraw.Draw(picture)
    y0 = 0 if top else H - BAND
    draw.rectangle((0, y0, W, y0 + BAND), fill=PAPER)
    rule = y0 + BAND - 1 if top else y0
    draw.line((0, rule, W, rule), fill=INK, width=1)
    middle = y0 + BAND / 2
    if caption:
        draw.text((GUTTER, middle), caption, font=CAPTION, fill=INK, anchor="lm")
    if label:
        draw.text((W - GUTTER, middle), label, font=LABEL, fill=QUIET, anchor="rm")


def main():
    session = Session()
    timed = captions()
    stills = {}

    def still(path):
        if path not in stills:
            stills[path] = Image.open(path).convert("RGB")
        return stills[path]

    first, last = 0, int(edit.LENGTH * FPS)
    if len(sys.argv) == 3:
        first, last = int(float(sys.argv[1]) * FPS), int(float(sys.argv[2]) * FPS)
    os.makedirs(OUT, exist_ok=True)
    for i in range(first, last):
        now = i / FPS
        shot = next(s for s in edit.SHOTS if s["t"] <= now < s["t"] + s["d"])
        kind = shot["kind"]
        if kind == "black":
            picture = Image.new("RGB", (W, H), (0, 0, 0))
        elif kind == "live":
            picture = Image.open(session.dash_frame(session.wall(shot, now))).convert("RGB")
        elif kind == "held":
            image = still(os.path.join(BUILD, "stills", edit.still_name(shot)))
            x = (now - shot["t"]) / shot["d"]
            picture = framed(image, eased(shot["zoom"][0], shot["zoom"][1], x), image.width / W)
        elif kind == "console":
            picture = console_picture(session.console_lines(session.wall(shot, now)))
        else:  # a card
            picture = still(os.path.join(BUILD, "stills", edit.still_name(shot))).resize(
                (W, H), Image.LANCZOS)
        if kind != "black":
            caption = next((text for text, a, b in timed if a <= now < b), None)
            draw_band(picture, caption, shot.get("label"), shot.get("band") == "top")
        fade = min(1.0, now / 0.5, (edit.LENGTH - now) / 1.0)
        if fade < 1.0:
            picture = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), picture, max(0.0, fade))
        picture.save(os.path.join(OUT, f"f{i:05d}.jpg"), quality=92)
    print(f"drew frames {first} to {last - 1} into {os.path.relpath(OUT, ROOT)}")
    if len(sys.argv) != 3:  # a whole run
        # The README's picture of the console (README.md, its table of four), for release
        # v0.1.0's assets: the status shot's last frame, pidin's priorities above the latches.
        shot = next(s for s in edit.SHOTS if s.get("command") == "status")
        lines = session.console_lines(session.wall(shot, shot["t"] + shot["d"] - 1 / FPS))
        os.makedirs(RELEASE, exist_ok=True)
        console_picture(lines).save(os.path.join(RELEASE, "console.png"))
        print("README picture: build/release/console.png")


if __name__ == "__main__":
    main()
