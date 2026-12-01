"""The tiny replay file that both readers test against (tests/fixtures/tiny.hsr).

The Python tests check that the committed file is exactly what the writer makes of this recording,
and the C tests read the committed file. After a deliberate format change, regenerate it with:
    uv run python -I model/tests/fixture.py tests/fixtures/tiny.hsr
"""
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import replay_file  # noqa: E402


def fixture_recording():
    """Three samples whose spacing is uneven, as rebuilt device-clock times are."""
    return replay_file.Recording(
        recording_id="fixture/000", nominal_rate_hz=31.25, start_unix=1000.5,
        origin_unix=1060.5, axes="xyz", ends_early=True,
        times=[0.0, 0.032, 0.105],
        samples=[(1.5, -2.25, 0.125), (0.0, 980.0, -0.5), (3.0e-3, 4.0, -8.0)])


if __name__ == "__main__":
    with open(sys.argv[1], "wb") as f:
        f.write(replay_file.encode(fixture_recording()))
