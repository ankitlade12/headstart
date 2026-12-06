"""The evaluation's measures (spec: Metrics): range coverage, action outcomes, seconds gained."""
import common
import evaluate


def replay(strong_t=None, ends_early=False, **fired):
    return evaluate.ReplayResult(earthquake_id="eq", magnitude=7.0, recording_id="eq/001",
                                 ends_early=ends_early, label_g=0.1, strong_t=strong_t,
                                 fired={a: tuple(v) for a, v in fired.items()})


def test_the_80_percent_range_is_the_median_times_or_divided_by_10_to_the_1_28_sigma():
    # 0.1 g against a 0.05 g median is 0.301 log10 away; 1.2816 sigma is 0.384 at sigma 0.3
    # and 0.256 at sigma 0.2.
    assert evaluate.in_range(0.1, 0.05, 0.3)
    assert not evaluate.in_range(0.1, 0.05, 0.2)
    assert evaluate.in_range(0.025, 0.05, 0.3)


def test_seconds_gained_count_only_forecast_firings_and_only_with_strong_shaking():
    r = replay(strong_t=18.0, alarm=(10.0, "forecast"), exits=(18.0, "override"))
    assert r.seconds_gained("alarm") == 8.0
    assert r.seconds_gained("exits") is None and r.seconds_gained("gas") is None
    assert replay(alarm=(10.0, "forecast")).seconds_gained("alarm") is None


def test_each_action_has_one_outcome():
    strong = replay(strong_t=18.0, alarm=(10.0, "forecast"), elevator=(18.7, "forecast"),
                    exits=(18.0, "override"))
    assert [strong.outcome(a) for a in ("alarm", "elevator", "exits", "gas")] == [
        evaluate.WARNED, evaluate.LATE, evaluate.OVERRIDE_ONLY, evaluate.NOT_FIRED]
    calm = replay(alarm=(10.0, "forecast"))
    assert [calm.outcome(a) for a in ("alarm", "elevator")] == [evaluate.FALSE_ALARM,
                                                                 evaluate.QUIET]


def test_a_recording_that_stops_early_without_strong_shaking_has_no_known_outcome():
    assert not replay(ends_early=True).outcome_known
    assert replay(strong_t=5.0, ends_early=True).outcome_known
    assert replay().outcome_known


def test_the_policy_comes_from_the_compiled_settings():
    rules = evaluate.policy()
    assert [(r.action, r.threshold, r.trip_g) for r in rules] == [
        ("alarm", 0.30, 0.085), ("elevator", 0.50, 0.085), ("exits", 0.70, 0.085),
        ("gas", 0.90, 0.15)]


def test_only_the_text_between_the_results_markers_changes():
    text = f"# Title\nbefore\n{evaluate.BEGIN}\nold\n{evaluate.END}\nafter\n"
    assert common.replace_between(text, evaluate.BEGIN, evaluate.END, "new") == (
        f"# Title\nbefore\n{evaluate.BEGIN}\nnew\n{evaluate.END}\nafter\n")
