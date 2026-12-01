"""Evaluate the forecast and the actions, holding out one earthquake at a time (spec: Metrics;
ADR-0003).

For each earthquake in model/earthquakes.csv, the forecast is fitted on every other earthquake
(train_forecast.fit) and written as a text model, and build/host/replay_scan replays the held-out
earthquake's replay files through detectd's detector and actiond's policy with it. From the
event lines:

- Range coverage: how often the 80% forecast range, the median times or divided by
  10^(1.28 sigma), holds the label (the peak measured shaking from the trigger on), per
  earthquake and per feature window.
- Action outcomes: for each action, how often the forecast fired it before strong shaking
  arrived, after it, or with no strong shaking following, and how often only the override did.
  A recording that stops early without reaching the strong level has no known outcome and is
  left out.
- Seconds gained: per action, on each recording that reaches strong shaking, from the forecast
  firing the action to strong shaking arriving (negative when it fired after); none when the
  override fired it.
- Detection rate and time to detection (model/scan_triggers.py), and false triggers
  (model/noise_test.py), the disturbances named as synthetic.
The probability thresholds and trip levels come from the compiled policy (replay_scan --policy),
their one home being src/actiond/policy_config.h.

Writes docs/results.md, and the summary between the results markers in README.md.

Usage: uv run python -I model/evaluate.py [--raw data/raw] [--earthquakes model/earthquakes.csv]
                                          [--dataset data/cache/dataset.csv]
"""
import argparse
import dataclasses
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)  # python -I leaves the script's folder off sys.path; add it last

import common  # noqa: E402
import event_log  # noqa: E402
import export_c  # noqa: E402
import features  # noqa: E402
import make_dataset  # noqa: E402
import noise_test  # noqa: E402
import replay_file  # noqa: E402
import scan_triggers  # noqa: E402
import train_forecast  # noqa: E402

ROOT = os.path.join(HERE, "..")
RESULTS = os.path.join(ROOT, "docs", "results.md")
README = os.path.join(ROOT, "README.md")
BEGIN, END = "<!-- results: written by model/evaluate.py -->", "<!-- end of results -->"
Z80 = 1.2815515655446004  # the standard normal quantile at 0.9: an 80% central range
WARNED, LATE, OVERRIDE_ONLY, NOT_FIRED = "warned", "late", "override only", "not fired"
FALSE_ALARM, QUIET = "false alarm", "quiet"


@dataclasses.dataclass(frozen=True)
class Rule:
    action: str
    threshold: float  # the strong-shaking probability at which the forecast fires it
    trip_g: float     # the measured shaking at which the override fires it


def policy():
    """The compiled policy's rules, in action order, from replay_scan's POLICY line."""
    out = subprocess.run([event_log.REPLAY_SCAN, "--policy"], capture_output=True, text=True,
                         check=True).stdout
    line = event_log.parse_line(out.strip())
    return [Rule(a, *(float(x) for x in line[a].split("/")))
            for a in ("alarm", "elevator", "exits", "gas")]


@dataclasses.dataclass
class ReplayResult:
    """What one recording did with its earthquake held out of training."""
    earthquake_id: str
    magnitude: float
    recording_id: str
    ends_early: bool
    label_g: object                                  # peak measured shaking from the trigger on
    strong_t: object                                 # replay time strong shaking arrived, or None
    fired: dict = dataclasses.field(default_factory=dict)      # action: (replay time, cause)
    forecasts: list = dataclasses.field(default_factory=list)  # (window_s, median_g, sigma)

    @property
    def strong(self):
        return self.strong_t is not None

    @property
    def outcome_known(self):
        return self.strong or not self.ends_early

    def seconds_gained(self, action):
        """From the forecast firing `action` to strong shaking; None if the forecast did not
        fire it or strong shaking never arrives."""
        t, cause = self.fired.get(action, (None, None))
        return self.strong_t - t if self.strong and cause == "forecast" else None

    def outcome(self, action):
        """WARNED, LATE (the forecast fired it after strong shaking arrived), OVERRIDE_ONLY or
        NOT_FIRED when strong shaking arrives; FALSE_ALARM or QUIET when it does not."""
        gained, cause = self.seconds_gained(action), self.fired.get(action, (None, None))[1]
        if self.strong:
            if gained is not None:
                return WARNED if gained > 0 else LATE
            return OVERRIDE_ONLY if cause == "override" else NOT_FIRED
        return FALSE_ALARM if cause else QUIET


def read_replay(earthquake, path, lines):
    """A ReplayResult from one replay file's event lines."""
    fired = {}
    for line in lines:
        if line["kind"] == "FIRE":
            fired.setdefault(line["action"], (line["t"], line["cause"]))
    peak = next(line for line in lines if line["kind"] == "PEAK")
    return ReplayResult(
        earthquake_id=earthquake["earthquake_id"], magnitude=float(earthquake["magnitude"]),
        recording_id=lines[0]["recording"], ends_early=replay_file.read(path).ends_early,
        label_g=peak.get("event_peak_g"), strong_t=event_log.first(lines, "STRONG", key="t"),
        fired=fired,
        forecasts=[(line["window"], line["median_g"], line["sigma"])
                   for line in lines if line["kind"] == "FORECAST"])


def in_range(peak_g, median_g, sigma):
    """Whether the peak lies inside the forecast's 80% range."""
    return abs(math.log10(peak_g) - math.log10(median_g)) <= Z80 * sigma


def evaluate(rows, earthquakes):
    """Every replay file of every earthquake, replayed with that earthquake held out."""
    results = []
    with tempfile.TemporaryDirectory() as folder:
        for eq in earthquakes:
            paths = make_dataset.replay_files(eq["earthquake_id"])
            if not paths:
                continue
            model_path = os.path.join(folder, "fold.txt")
            with open(model_path, "w") as f:
                f.write(export_c.model_file_text(train_forecast.fit(rows, eq["earthquake_id"])))
            results += [read_replay(eq, p, event_log.replay(p, model_path)) for p in paths]
    return results


@dataclasses.dataclass
class Coverage:
    earthquake_id: str
    magnitude: float
    recordings: int
    inside: list  # per window: forecasts whose 80% range held the label
    total: list   # per window: forecasts


def coverage(results):
    """Per earthquake with labelled forecasts, how often the 80% range held the label."""
    by_eq = {}
    for r in results:
        if r.ends_early or r.label_g is None or not r.forecasts:
            continue
        c = by_eq.setdefault(r.earthquake_id, Coverage(r.earthquake_id, r.magnitude, 0,
                                                       [0] * len(features.WINDOW_S),
                                                       [0] * len(features.WINDOW_S)))
        c.recordings += 1
        for window_s, median_g, sigma in r.forecasts:
            w = features.WINDOW_S.index(window_s)
            c.inside[w] += in_range(r.label_g, median_g, sigma)
            c.total[w] += 1
    return sorted(by_eq.values(), key=lambda c: c.earthquake_id)


def share(inside, total):
    return f"{inside}/{total}" if total else "-"


def coverage_table(rows):
    head = ["| Earthquake | Labelled recordings | " + " | ".join(
        f"{w:g} s window" for w in features.WINDOW_S) + " |", "|---|---|" + "---|" * 4]
    return head + [f"| {c.earthquake_id} (M{c.magnitude:.1f}) | {c.recordings} | "
                   + " | ".join(share(i, t) for i, t in zip(c.inside, c.total)) + " |"
                   for c in rows]


def is_truck(tally):
    return "/truck-" in tally.recording


def results_text(results, rules, scores, quiet, synthetic):
    """(docs/results.md, the README summary)."""
    known = [r for r in results if r.outcome_known]
    strong = [r for r in results if r.strong]
    cover = coverage(results)
    pooled_inside = [sum(c.inside[w] for c in cover) for w in range(len(features.WINDOW_S))]
    pooled_total = [sum(c.total[w] for c in cover) for w in range(len(features.WINDOW_S))]
    hours = sum(t.armed_s for t in quiet) / 3600
    quiet_confirmed = sum(t.confirmed for t in quiet)
    caught_s = scan_triggers.CAUGHT_S
    summary = [
        "| Metric | Result |", "|---|---|",
        f"| Detection rate | {scores.caught} of {scores.picked} recordings with a clear P-wave "
        f"pick ({scores.caught / scores.picked:.0%}) have a confirmed trigger within "
        f"{caught_s:g} s of the pick; {scores.missed} have none, {scores.late} come later and "
        f"{scores.early} earlier |",
        f"| Time to detection | median {scores.median_s:+.2f} s after the pick, "
        f"{scores.within_half_s} within 0.5 s |",
        f"| False triggers | quiet noise: {quiet_confirmed} confirmed in {hours:.1f} device-hours "
        f"({quiet_confirmed / hours:.2f} per device-hour), {sum(t.withdrawn for t in quiet)} "
        "withdrawn; each synthetic disturbance below |",
        "| Range coverage (80% range, earthquake held out) | all earthquakes pooled: "
        + ", ".join(f"{w:g} s window {share(i, t)}"
                    for w, i, t in zip(features.WINDOW_S, pooled_inside, pooled_total))
        + "; per earthquake below and in docs/results.md |",
    ]
    for rule in rules:
        counts = {k: sum(r.outcome(rule.action) == k for r in known)
                  for k in (WARNED, LATE, OVERRIDE_ONLY, NOT_FIRED, FALSE_ALARM)}
        summary.append(
            f"| {rule.action.capitalize()}, probability threshold {rule.threshold:.2f}, "
            f"trip level {rule.trip_g:g} g | the forecast fired it before strong shaking on "
            f"{counts[WARNED]} of {len(strong)} recordings that reach strong shaking"
            + (f", after it on {counts[LATE]}" if counts[LATE] else "")
            + f"; the override alone on {counts[OVERRIDE_ONLY]}"
            + (f"; not fired on {counts[NOT_FIRED]} that stayed under its trip level"
               if counts[NOT_FIRED] else "")
            + f". False alarms on {counts[FALSE_ALARM]} of {len(known) - len(strong)} "
            "recordings without strong shaking |")
    disturbances = ["| Synthetic disturbance | Triggers | Confirmed | Withdrawn | Actions fired |",
                    "|---|---|---|---|---|"]
    disturbances += [f"| {t.recording} | {t.triggers} | {t.confirmed}"
                     + (" (known limit)" if is_truck(t) and t.confirmed else "")
                     + f" | {t.withdrawn} | {t.fired} |" for t in synthetic]
    per_strong = ["| Recording | Peak shaking | " + " | ".join(
        r.action.capitalize() for r in rules) + " |", "|---|---|" + "---|" * len(rules)]
    for r in sorted(strong, key=lambda r: (r.earthquake_id, r.recording_id)):
        cells = []
        for rule in rules:
            gained = r.seconds_gained(rule.action)
            cause = r.fired.get(rule.action, (None, None))[1]
            cells.append(f"{gained:+.1f} s" if gained is not None else (cause or "not fired"))
        peak = "stops early" if r.ends_early else f"{r.label_g:.3f} g"
        per_strong.append(f"| {r.recording_id} (M{r.magnitude:.1f}) | {peak} | "
                          + " | ".join(cells) + " |")
    strong_eqs = {r.earthquake_id for r in strong}
    readme = "\n".join(
        summary
        + ["", "Seconds gained on each recording that reaches strong shaking, earthquake by "
           "earthquake (\"override\": the override fired it, so it gave no warning):", ""]
        + per_strong
        + ["", "Range coverage on the earthquakes that reach strong shaking:", ""]
        + coverage_table([c for c in cover if c.earthquake_id in strong_eqs])
        + ["", "False triggers on each synthetic disturbance (labelled synthetic, so in no "
           "rate):", ""] + disturbances)
    full = "\n".join([
        "# Results", "",
        "Written by `model/evaluate.py`. Each earthquake's recordings are replayed with a "
        "forecast trained on the other earthquakes only. Timing is that of the host replay of "
        "the recorded samples, not of QNX; synthetic recordings are in no rate.", "",
        "## Summary", "", readme, "",
        "## Range coverage per earthquake", "",
        "How often the 80% forecast range held the label, the peak measured shaking from the "
        "trigger on, per feature window, on recordings with a label (a recording that stops "
        "early has none).", ""] + coverage_table(cover)) + "\n"
    return full, readme


def replace_between_markers(text, block):
    head, rest = text.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{BEGIN}\n{block}\n{END}{tail}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--earthquakes", default=os.path.join(HERE, "earthquakes.csv"))
    ap.add_argument("--dataset", default=make_dataset.DATASET)
    args = ap.parse_args()
    earthquakes = common.read_csv(args.earthquakes)
    results = evaluate(common.read_csv(args.dataset), earthquakes)
    scores = scan_triggers.score_against_picks(scan_triggers.scan_all(earthquakes, args.raw))
    quiet, synthetic = noise_test.run(os.path.join(ROOT, "data", "replay"))
    full, readme = results_text(results, policy(), scores, quiet, synthetic)
    common.write_atomically(RESULTS, full)
    with open(README) as f:
        common.write_atomically(README, replace_between_markers(f.read(), readme))
    print(full)


if __name__ == "__main__":
    main()
