"""The converter keeps every sample as recorded: the same values, at the same device-clock times."""
import numpy as np

import convert
import replay_file

ORIGIN = 1000.0


def rows_like_2018(start, seconds):
    """32-sample rows at 31.25 Hz whose rows start 1.065 s apart, as the 2018 recordings do."""
    return np.array([start + r * 1.065 + i / 31.25
                     for r in range(int(seconds / 1.065)) for i in range(32)])


def values_for(t):
    v = np.zeros((len(t), 3))
    v[:, 1] = np.sin(2 * np.pi * 7.5 * t)  # energy near the sensor's 7.8 Hz low-pass
    return v


def test_every_sample_value_is_kept_exactly():
    t = rows_like_2018(ORIGIN - 60, 120)
    v = values_for(t)
    v[len(t) // 2, 2] = 444.7  # a peak that interpolation onto a grid would cut
    on_disk = replay_file.decode(replay_file.encode(convert.to_replay("x/1", t, v, ORIGIN, "xyz")))
    np.testing.assert_array_equal(on_disk.samples, v.astype(np.float32))
    assert on_disk.samples[:, 2].max() == np.float32(444.7)


def test_each_sample_keeps_its_device_clock_time():
    t = rows_like_2018(ORIGIN - 60, 120)
    rec = convert.to_replay("x/1", t, values_for(t), ORIGIN, "xyz")
    assert rec.start_unix == t[0]
    np.testing.assert_allclose(rec.start_unix + rec.times.astype(float), t, atol=1e-4)
    assert len(rec.times) == len(t)  # 120 s stay 120 s, with no samples added or removed


def test_a_gap_after_the_origin_ends_the_recording():
    t = np.concatenate([np.arange(ORIGIN - 60, ORIGIN + 50, 0.032),
                        np.arange(ORIGIN + 60, ORIGIN + 100, 0.032)])
    rec = convert.to_replay("x/1", t, values_for(t), ORIGIN, "xyz")
    assert rec.start_unix + rec.times[-1] < ORIGIN + 50


def test_a_gap_before_the_origin_starts_the_recording_after_it():
    t = np.concatenate([np.arange(ORIGIN - 60, ORIGIN - 55, 0.032),
                        np.arange(ORIGIN - 40, ORIGIN + 100, 0.032)])
    rec = convert.to_replay("x/1", t, values_for(t), ORIGIN, "xyz")
    assert rec.start_unix >= ORIGIN - 40


def test_a_recording_that_starts_too_close_to_the_origin_is_skipped():
    t = np.arange(ORIGIN - 10, ORIGIN + 100, 0.032)  # the trigger could not warm up in time
    assert convert.to_replay("x/1", t, values_for(t), ORIGIN, "xyz") is None


def test_a_recording_that_stops_before_the_window_ends_is_flagged():
    whole = np.arange(ORIGIN - 60, ORIGIN + 239.99, 0.032)
    early = np.arange(ORIGIN - 60, ORIGIN + 44, 0.032)
    assert not convert.to_replay("x/1", whole, values_for(whole), ORIGIN, "xyz").ends_early
    assert convert.to_replay("x/1", early, values_for(early), ORIGIN, "xyz").ends_early


def test_samples_out_of_order_or_repeated_are_kept_once_in_time_order():
    t = np.arange(ORIGIN - 60, ORIGIN + 100, 0.032)
    v = values_for(t)
    t2 = np.concatenate([t[:100], t[95:100], t[100:]])  # five samples repeated
    v2 = np.concatenate([v[:100], v[95:100] + 1.0, v[100:]])
    rec = convert.to_replay("x/1", t2[::-1], v2[::-1], ORIGIN, "xyz")
    assert len(rec.times) == len(t)
    assert np.all(np.diff(rec.times) > 0)


def test_quiet_noise_keeps_its_longest_stretch_without_a_gap():
    first = np.arange(0.0, 100.0, 0.032)
    second = np.arange(101.0, 401.0, 0.032)  # after a 1 s gap: the longest stretch
    t = 5000.0 + np.concatenate([first, second])
    v = np.column_stack([np.arange(len(t)), np.zeros(len(t)), np.zeros(len(t))])
    rec = convert.to_quiet_replay("quiet/x", t, v, "xyz")
    assert rec.origin_unix == 0.0 and not rec.ends_early
    assert rec.start_unix == t[len(first)] and len(rec.times) == len(second)
    np.testing.assert_array_equal(rec.samples[:, 0], v[len(first):, 0])
