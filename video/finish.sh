#!/usr/bin/env bash
# Encodes the video (docs/spec.md, Video script): build/video/headstart.mp4 from build/video/frames and
# build/video/mix.wav, H.264 at 30 fps with AAC sound. Then it reports what was made: the length,
# size, picture and frame rate, and the sound's integrated loudness and true peak (EBU R128),
# which should read -15 LUFS and no more than -1.5 dBTP.
#
# Usage: video/finish.sh
set -euo pipefail
BUILD="$(cd "$(dirname "$0")/.." && pwd)/build/video"
ffmpeg -hide_banner -loglevel error -y -framerate 30 -i "$BUILD/frames/f%05d.jpg" -i "$BUILD/mix.wav" \
  -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -movflags +faststart \
  -c:a aac -b:a 192k -shortest "$BUILD/headstart.mp4"
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate \
  -of compact=p=0 "$BUILD/headstart.mp4"
ffmpeg -hide_banner -nostats -i "$BUILD/headstart.mp4" -map 0:a -af ebur128=peak=true -f null - 2>&1 |
  sed -n '/Summary:/,$p' | grep -E "I:|Peak:"
