"""Checks the finished video's words (docs/spec.md, Video script): Whisper transcribes
build/video/headstart.mp4 and, for each line of video/script.json, what it hears while that line
plays is compared word by word with the script; each word heard counts for the line nearest its
middle. A line the music covers, or that an edit cuts short, shows up as CHECK, and it exits 1.

Usage: .venv-video/bin/python -I video/qa_words.py
"""
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import edit  # noqa: E402
import voice  # noqa: E402

BUILD = os.path.join(HERE, "..", "build", "video")


def main():
    from faster_whisper import WhisperModel
    video = os.path.join(BUILD, "headstart.mp4")
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", video, "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    model = WhisperModel("medium.en", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(np.frombuffer(raw, dtype=np.float32), beam_size=5, language="en",
                                   word_timestamps=True)
    script = {line["id"]: line["text"] for line in voice.script()["lines"]}
    spans = {}  # when each line plays
    for line_id, start in edit.CUES:
        path = os.path.join(BUILD, "voice", f"{line_id}.wav")
        if os.path.exists(path):
            spans[line_id] = (start, start + sf.info(path).duration)
    said = {line_id: "" for line_id in spans}
    for s in segments:
        for w in s.words:  # each word carries its own leading space, and ".4" none
            middle = (w.start + w.end) / 2
            nearest = min(spans, key=lambda i: max(spans[i][0] - middle, middle - spans[i][1], 0))
            said[nearest] += w.word
    failed = 0
    for line_id, _ in edit.CUES:
        if line_id not in spans:
            print(f"{line_id}  no take")
            failed += 1
            continue
        ok = voice.words(said[line_id]) == voice.words(script[line_id])
        failed += not ok
        print(f"{line_id}  {'ok' if ok else 'CHECK, heard: ' + said[line_id].strip()}")
    print(f"{len(edit.CUES) - failed} of {len(edit.CUES)} lines heard as written")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
