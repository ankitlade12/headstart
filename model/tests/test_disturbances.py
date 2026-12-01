"""Each disturbance states its peak and is labelled synthetic (spec: Data)."""
import numpy as np
import pytest

import disturbances
import replay_file


def silent_quiet_noise(seconds=130.0):
    """A quiet-noise Recording with no noise at all, so the added signal is all there is."""
    times = np.arange(0.0, seconds, 0.032)
    return replay_file.Recording(
        recording_id="quiet/silent", nominal_rate_hz=31.25, start_unix=1.6e9, origin_unix=0.0,
        axes="xyz", ends_early=False, times=times, samples=np.zeros((len(times), 3)))


@pytest.mark.parametrize("d", disturbances.DISTURBANCES, ids=lambda d: d.name)
def test_a_disturbance_has_its_stated_peak_and_says_synthetic(d):
    rec = disturbances.add_disturbance(d, silent_quiet_noise(), np.random.default_rng(1))
    assert rec.recording_id == f"synthetic/{d.name}" and f"{d.peak_gal:g}gal" in d.name
    assert np.abs(rec.samples[:, 0]).max() == pytest.approx(d.peak_gal)
    share = d.horizontal_share * d.peak_gal
    assert np.abs(rec.samples[:, 1:]).max(axis=0) == pytest.approx([share, share])
    before = rec.times < disturbances.START_S
    assert not rec.samples[before].any()  # the signal starts after the trigger's warm-up
