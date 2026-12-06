# Sourced, not run, by the scripts that give the guest time for a replay: scripts/check-replay.sh
# and scripts/evidence.sh. replay_seconds FILE prints the whole seconds past a replay file's last
# row's time, so how long its replay lasts, rounded up (model/replay_file.py: the sample count is
# at byte 12 of the 104-byte header, and each 16-byte row starts with its time, a float32).
replay_seconds() {
  python3 -I - "$1" <<'EOF_PY'
import struct, sys
with open(sys.argv[1], "rb") as f:
    count = struct.unpack_from("<I", f.read(104), 12)[0]
    f.seek(104 + 16 * (count - 1))
    print(int(struct.unpack("<f", f.read(4))[0]) + 1)
EOF_PY
}
