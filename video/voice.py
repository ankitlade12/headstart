"""Voices the video's lines with Kokoro-82M (Apache 2.0), voice hm_omega read with British
pronunciation: build/video/voice/<id>.wav, 24 kHz, each take read back by Whisper and compared
word by word with the script; it exits 1 if a take reads back differently. A line's `text` is
its caption; its `say`, when it has one, is the same words as Kokoro is to read them: numbers
spelled out, and names it would say wrongly given as [name](/phonemes/). Each {name} in a line is
filled in from build/video/claims.json (video/claims.py); a line that still has one is left out.

Usage: .venv-video/bin/python -I video/voice.py [ID...]   (every line by default)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "build", "video", "voice")
CLAIMS_JSON = os.path.join(HERE, "..", "build", "video", "claims.json")
SR = 24000
SILENCE = 0.004  # quieter than this, at a take's ends, is trimmed
# Replaced in this order, so "fifty-six" before "fifty" and "forty-five" before "forty".
NUMBERS = {"fifty-six": "56", "fifty": "50", "seventy": "70", "ninety": "90", "sixty": "60",
           "forty-five": "45", "forty": "40", "six and a half": "6.5", "eight point oh": "8.0",
           "seven point four": "7.4"}
# How Whisper writes the names it hears, as the script writes them.
NAMES = {"head start": "headstart", "open eew": "openeew", "action d": "actiond",
         "sensor d": "sensord", "detect d": "detectd", "qnx8": "qnx 8.0", "wehaka": "oaxaca"}
# Words Kokoro says as written that sound like another, which Whisper may write instead.
SOUNDS_ALIKE = {"colonel": "kernel"}


def script():
    """video/script.json, with each {name} filled in from build/video/claims.json once
    video/claims.py has written it."""
    with open(os.path.join(HERE, "script.json"), encoding="utf-8") as f:
        loaded = json.load(f)
    try:
        with open(CLAIMS_JSON, encoding="utf-8") as f:
            spoken = json.load(f)["spoken"]
    except FileNotFoundError:
        spoken = {}
    for line in loaded["lines"]:
        for key in ("text", "say"):
            if key in line:
                line[key] = re.sub(r"\{(\w+)\}", lambda m: spoken.get(m[1], m[0]), line[key])
    return loaded


def pipeline(lang):
    import espeakng_loader
    from kokoro import KPipeline
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    data = espeakng_loader.get_data_path()
    if len(data) > 150:  # eSpeak cannot open a data path this long: use a short copy
        short = os.path.join(tempfile.mkdtemp(prefix="espeak-"), "data")
        shutil.copytree(data, short)
        data = short
    EspeakWrapper.set_data_path(data)
    return KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")


def speak(pipe, text, voice, speed):
    audio = np.concatenate([np.asarray(a) for _, _, a in pipe(text, voice=voice, speed=speed)
                            if a is not None])
    loud = np.flatnonzero(np.abs(audio) > SILENCE)
    return audio[max(0, loud[0] - int(0.2 * SR)): loud[-1] + int(0.15 * SR)] if loud.size else audio


def heard(path):
    """What Whisper hears in a take."""
    from faster_whisper import WhisperModel
    if not hasattr(heard, "model"):
        heard.model = WhisperModel("medium.en", device="cpu", compute_type="int8")
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    segments, _ = heard.model.transcribe(np.frombuffer(raw, dtype=np.float32), beam_size=5,
                                         language="en")
    return " ".join(s.text.strip() for s in segments)


def words(text):
    """A line's words, for comparing the script with what Whisper heard."""
    text = " ".join(text.lower().replace("'", "").replace("%", " percent").split())
    for spoken, written in {**NUMBERS, **NAMES, **SOUNDS_ALIKE}.items():
        text = text.replace(spoken, written)
    return re.findall(r"[a-z]+|[0-9]+(?:\.[0-9]+)?", text)


def main():
    loaded = script()
    only = set(sys.argv[1:])
    os.makedirs(OUT, exist_ok=True)
    pipe = pipeline(loaded["lang"])
    failed = 0
    for line in loaded["lines"]:
        if only and line["id"] not in only:
            continue
        if "{" in line["text"]:
            print(f"{line['id']}  waits for its numbers: {line['text']}")
            continue
        path = os.path.join(OUT, f"{line['id']}.wav")
        audio = speak(pipe, line.get("say", line["text"]), loaded["voice"], line.get("speed", 1.0))
        sf.write(path, audio, SR, subtype="PCM_16")
        text = heard(path)
        ok = words(text) == words(line["text"])
        failed += not ok
        print(f"{line['id']} {len(audio) / SR:4.1f} s  {'ok' if ok else 'CHECK, heard: ' + text}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
