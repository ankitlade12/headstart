"""Mixes the video's sound (docs/spec.md, Video script): build/video/mix.wav, 48 kHz stereo. Each
line's take (video/voice.py) at its cue (video/edit.py), the music (video/score.py) lowered about
9 dB while the voice speaks, and the whole brought to -15 LUFS integrated with true peaks under
-2 dBTP by ffmpeg's loudnorm, in two passes: YouTube turns a louder video down, but never turns a
quieter one up. The AAC encode (video/finish.sh) raises the peaks a little, and the finished
video's must stay under -1.5 dBTP. It stops if two lines would be spoken at once.

Usage: .venv-video/bin/python -I video/mix.py
"""
import json
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import edit  # noqa: E402

BUILD = os.path.join(HERE, "..", "build", "video")
SR = 48000
DUCK = 10 ** (-9 / 20)


def upsampled(voice, rate):
    """A 24 kHz take at 48 kHz, by zero-padding its spectrum."""
    factor = SR // rate
    return np.fft.irfft(np.fft.rfft(voice), len(voice) * factor) * factor


def smoothed(active, attack_s, release_s):
    """An envelope following `active` (0 or 1 per sample), rising and falling at these times."""
    step = 480  # 10 ms blocks
    blocks = active[: len(active) // step * step].reshape(-1, step).max(axis=1)
    env, level = np.zeros(len(blocks)), 0.0
    up, down = step / (attack_s * SR), step / (release_s * SR)
    for i, a in enumerate(blocks):
        level = min(a, level + up) if a > level else max(a, level - down)
        env[i] = level
    return np.interp(np.arange(len(active)), np.arange(len(env)) * step, env)


def loudnorm(source, target):
    args = "I=-15:TP=-2:LRA=11"
    first = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", source, "-af",
                            f"loudnorm={args}:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True, check=True).stderr
    measured = json.loads(first[first.rindex("{"):first.rindex("}") + 1])
    second = (f"loudnorm={args}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
              f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
              f":offset={measured['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", source,
                    "-af", second, "-ar", str(SR), target], check=True)


def main():
    music, rate = sf.read(os.path.join(BUILD, "music.wav"), dtype="float64")
    assert rate == SR
    length = len(music)
    voice = np.zeros(length)
    next_starts = [start for _, start in edit.CUES[1:]] + [edit.LENGTH]
    for (line_id, start), next_start in zip(edit.CUES, next_starts):
        path = os.path.join(BUILD, "voice", f"{line_id}.wav")
        if not os.path.exists(path):
            print(f"{line_id}: no take yet")
            continue
        take, take_rate = sf.read(path, dtype="float64")
        take = upsampled(take, take_rate)
        if start + len(take) / SR > next_start:  # two lines would be spoken at once
            sys.exit(f"{line_id} runs {start + len(take) / SR - next_start:.1f} s into the next "
                     "line: move the cues in video/edit.py")
        take *= 10 ** (-20 / 20) / np.sqrt(np.mean(take ** 2))  # every line at the same level
        a = int(start * SR)
        voice[a:a + len(take)] += take[: length - a]
    speaking = smoothed((np.abs(voice) > 1e-3).astype(float), 0.05, 0.4)
    mixed = music * (1 - (1 - DUCK) * speaking)[:, None] + voice[:, None] * 0.9
    raw = os.path.join(BUILD, "mix-raw.wav")
    sf.write(raw, mixed.astype(np.float32), SR)
    loudnorm(raw, os.path.join(BUILD, "mix.wav"))
    print(f"wrote {os.path.join(BUILD, 'mix.wav')}")


if __name__ == "__main__":
    main()
