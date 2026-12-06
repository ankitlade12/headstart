"""Writes the video's music (docs/spec.md, Video script): build/video/music.wav, an original score
synthesized here from nothing but sine waves and noise, so it carries no one else's rights. A
station clock's soft tick on every second, and a pad in D minor whose chords change every eight
seconds, which grows with each scene's tension (video/edit.py) and ends on D major.

Usage: .venv-video/bin/python -I video/score.py
"""
import os
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import edit  # noqa: E402

OUT = os.path.join(HERE, "..", "build", "video", "music.wav")
SR = 48000
CHORD_S = 8.0
# MIDI notes. D minor: Dm9, B-flat major 7, G minor 9, A7sus4; then D major 9 to end.
CHORDS = [(38, [50, 53, 57, 60, 64]), (34, [50, 53, 57, 58, 62]), (31, [50, 53, 55, 58, 62]),
          (33, [52, 55, 57, 61, 64])]
LAST = (38, [50, 54, 57, 61, 64])


def starts(**fields):
    """When the first shot of video/edit.py with these fields starts."""
    return next(s["t"] for s in edit.SHOTS if all(s.get(k) == v for k, v in fields.items()))


# How full the music is through the video: (time, level), between them a straight line, set by
# the shots: building through the hook to the title, calmer under the explanations, the truck and
# the quiet noise, up again for the kill.
LEVELS = [(0.0, 0.0), (starts(scene="hook") + 0.5, 0.55), (starts(card="title") - 0.5, 0.7),
          (starts(card="title") + 1.5, 1.0), (starts(scene="quake") + 0.5, 0.6),
          (starts(scene="quake") + 14.0, 0.75), (starts(kind="held", scene="quake"), 0.5),
          (starts(scene="truck"), 0.45), (starts(scene="quiet"), 0.4), (starts(scene="kill"), 0.7),
          (starts(command="pidin"), 0.55), (starts(card="results"), 0.6), (starts(card="end"), 0.8)]


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def tone(freq, seconds, rng):
    """A soft organ-like tone: three harmonics, a little detuned, a slow swell in and out."""
    t = np.arange(int(seconds * SR)) / SR
    phase = rng.uniform(0, 2 * np.pi)
    wave = sum(a * np.sin(2 * np.pi * freq * k * t * (1 + d) + phase)
               for k, a, d in ((1, 1.0, 0.0), (2, 0.25, 0.0007), (3, 0.08, -0.0005)))
    envelope = np.minimum(1.0, np.minimum(t / 1.8, (seconds - t) / 2.2)).clip(0, 1) ** 1.5
    return wave * envelope


def ticks(length):
    """A short, high, quiet click on every second: noise, band-passed around 2.8 kHz."""
    rng = np.random.default_rng(7)
    n = int(0.012 * SR)
    noise = rng.standard_normal(n)
    spectrum = np.fft.rfft(noise)
    f = np.fft.rfftfreq(n, 1 / SR)
    spectrum *= np.exp(-((f - 2800) / 900) ** 2)
    click = np.fft.irfft(spectrum, n) * np.exp(-np.arange(n) / (0.0025 * SR))
    click /= np.abs(click).max()
    track = np.zeros(length)
    for second in range(1, int(length / SR)):
        start = second * SR
        track[start:start + n] += click * (0.9 if second % 4 == 0 else 0.6)
    return track


def reverb(signal, seconds=2.4):
    """A hall: the signal convolved with decaying noise."""
    rng = np.random.default_rng(3)
    n = int(seconds * SR)
    impulse = rng.standard_normal(n) * np.exp(-np.arange(n) / (0.45 * SR))
    impulse[0] = 0.0
    size = len(signal) + n
    wet = np.fft.irfft(np.fft.rfft(signal, size) * np.fft.rfft(impulse, size), size)[:len(signal)]
    return wet / np.abs(wet).max() * np.abs(signal).max()


def main():
    length = int((edit.LENGTH + 1.0) * SR)
    rng = np.random.default_rng(11)
    left, right = np.zeros(length), np.zeros(length)
    chord_starts = np.arange(0, edit.LENGTH + 1.0, CHORD_S)
    for i, start in enumerate(chord_starts):
        bass, notes = LAST if start >= edit.LENGTH - 2 * CHORD_S else CHORDS[i % len(CHORDS)]
        seconds = min(CHORD_S + 2.5, edit.LENGTH + 1.0 - start)
        a = int(start * SR)
        for j, note in enumerate(notes):
            voice = tone(hz(note), seconds, rng) * 0.11
            pan = (j / (len(notes) - 1)) * 0.6 + 0.2  # spread the chord across the field
            end = min(length, a + len(voice))
            left[a:end] += voice[:end - a] * (1 - pan)
            right[a:end] += voice[:end - a] * pan
        low = tone(hz(bass), seconds, rng) * 0.16
        end = min(length, a + len(low))
        left[a:end] += low[:end - a]
        right[a:end] += low[:end - a]
    t = np.arange(length) / SR
    level = np.interp(t, *zip(*LEVELS))
    tick = ticks(length) * 0.05
    music = np.stack([reverb(left) * 0.5 + left * 0.6, reverb(right) * 0.5 + right * 0.6], axis=1)
    music *= level[:, None]
    music[:, 0] += tick * 0.9
    music[:, 1] += tick
    # Out, as the end card fades.
    music[-int(2.0 * SR):] *= np.linspace(1, 0, int(2.0 * SR))[:, None]
    music *= 10 ** (-12 / 20) / np.abs(music).max()  # peaks at -12 dBFS, under the voice
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    sf.write(OUT, music.astype(np.float32), SR)
    print(f"wrote {OUT} ({length / SR:.1f} s)")


if __name__ == "__main__":
    main()
