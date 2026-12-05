// Tests for the dashboard's logic (spec: Dashboard), on real event lines that build/host/replay_scan
// wrote for 2020-06-23-oaxaca-m7.4/001, on the target's event log of a 2018-02-16-pinotepa-m7.2/006
// replay during which actiond, detectd and sensord were killed (scripts/check-recovery.sh), and on
// the committed replay-file fixture.
// Run: node --test dashboard/tests/headstart.test.mjs
// The fixtures are build/host/replay_scan's own lines; after a retrain, regenerate them with
//   build/host/replay_scan --policy > dashboard/tests/fixtures/policy.log
//   build/host/replay_scan data/replay/2020-06-23-oaxaca-m7.4/001.hsr | grep -v FEATURES \
//     > dashboard/tests/fixtures/oaxaca-001.log
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import * as h from "../headstart.mjs";

const here = new URL(".", import.meta.url);
const read = (path) => readFileSync(new URL(path, here), "utf8").split("\n").filter(Boolean);
const POLICY = read("fixtures/policy.log");
const OAXACA = read("fixtures/oaxaca-001.log");
const RECOVERY = read("fixtures/recovery-2018-006.log");
const play = (lines) => lines.reduce(h.reduce, h.initialState());
const oaxaca = () => play([...POLICY, ...OAXACA]);
const before = (kind) => [...POLICY, ...OAXACA.slice(0, OAXACA.findIndex((l) => l.includes(` ${kind} `)))];
const near = (got, want, tol) => assert.ok(Math.abs(got - want) <= tol, `${got} vs ${want}`);
const line = (t, process, kind, fields = "") => `t=${t.toFixed(3)} ${process} ${kind} ${fields}`;
// What the C code logged: the first forecast, and the alarm's firing at the probability actiond saw.
const FIRST_FORECAST = h.parseLine(OAXACA.find((l) => l.includes(" FORECAST "))).fields;
const ALARM_P = h.parseLine(OAXACA.find((l) => l.includes(" FIRE ") && l.includes("action=alarm"))).fields.p;

test("an event line parses into its time, process, kind and typed fields", () => {
  const e = h.parseLine("t=67.365    actiond  FIRE       action=alarm cause=forecast p=0.569");
  assert.deepEqual(e, { t: 67.365, process: "actiond", kind: "FIRE",
                        fields: { action: "alarm", cause: "forecast", p: 0.569 } });
  assert.equal(h.parseLine("garbage"), null);
});

test("the policy comes only from the compiled POLICY line", () => {
  assert.equal(h.initialState().policy, null);
  const s = play(POLICY);
  assert.equal(s.policy.strongLevelG, 0.085);
  assert.deepEqual(s.policy.rules.gas, { threshold: 0.9, tripG: 0.15 });
  // Without it there is no strong level, so no strong-shaking probability.
  assert.equal(play(OAXACA).forecasts[0].p, null);
});

test("the probability and range follow the spec's formula", () => {
  // actiond fired the alarm at the probability its C policy computed from the first forecast.
  near(h.probability(FIRST_FORECAST.median_g, FIRST_FORECAST.sigma, 0.085), ALARM_P, 5e-4);
  const [lo, hi] = h.range80(0.1, 0.3);
  near(Math.log10(hi / 0.1), 1.2816 * 0.3, 1e-4);
  near(Math.log10(0.1 / lo), 1.2816 * 0.3, 1e-4);
});

test("a replay shows its Event, forecasts, firings and seconds gained", () => {
  const s = oaxaca();
  assert.equal(s.recording.id, "2020-06-23-oaxaca-m7.4/001");
  assert.equal(h.eventState(s), "event");
  assert.deepEqual(s.forecasts.map((f) => f.windowS), h.WINDOWS_S);
  assert.deepEqual(Object.fromEntries(h.ACTIONS.map((a) => [a, s.actions[a].cause])),
                   { alarm: "forecast", elevator: "forecast", exits: "forecast", gas: "override" });
  assert.equal(s.actions.alarm.p, ALARM_P);
  assert.equal(s.actions.gas.measuredG, 0.154);
  near(h.secondsGained(s, "alarm"), 73.846 - 67.365, 1e-9);
  near(h.secondsGained(s, "exits"), 73.846 - 68.864, 1e-9);
  assert.equal(h.secondsGained(s, "gas"), null); // the override fired it: none
});

test("a forecast firing after strong shaking gains negative seconds", () => {
  const s = play([...POLICY, line(0, "sensord", "REPLAY", "recording=x/1 samples=9"),
                  line(10, "detectd", "STRONG", "measured_g=0.09"),
                  line(10.7, "actiond", "FIRE", "action=gas cause=forecast p=0.91")]);
  near(h.secondsGained(s, "gas"), -0.7, 1e-9);
  assert.match(h.actionSentence(s, "gas"), /0\.7 s after strong shaking/);
});

test("the seconds counter runs until strong shaking arrives, then holds", () => {
  const counting = h.reduce(play(before("STRONG")), "t=70.000    detectd  ARMED");
  near(h.secondsCounter(counting, "alarm"), 70.0 - 67.365, 1e-9);
  assert.equal(h.secondsCounter(counting, "gas"), null);
  near(h.secondsCounter(oaxaca(), "alarm"), 73.846 - 67.365, 1e-9);
});

test("the dial counts seconds gained, from the first action's firing to strong shaking", () => {
  const d = h.dialReading(oaxaca(), 74.5);
  assert.equal(d.startT, 67.365);
  near(d.elapsed, 73.846 - 67.365, 1e-9);
  assert.equal(d.stopped, true);
  assert.deepEqual(d.ticks.map((k) => [Number(k.at.toFixed(3)), k.actions]),
                   [[0, ["alarm", "elevator"]], [1.499, ["exits"]]]);
  near(d.stopAt, 73.846 - 67.365, 1e-9);
  // Before any action fires the hand waits, even after a trigger.
  const waiting = h.dialReading(play(before("FIRE")), 67.3);
  assert.equal(waiting.startT, null);
  assert.equal(waiting.elapsed, 0);
  // Strong shaking with no forecast firing before it: no seconds gained.
  const late = play([...POLICY, line(0, "sensord", "REPLAY", "recording=x/1 samples=9"),
                     line(5, "detectd", "STRONG", "measured_g=0.09"),
                     line(5, "actiond", "FIRE", "action=alarm cause=override measured_g=0.09")]);
  assert.equal(h.dialReading(late, 9).startT, null);
  // A turn passes with no strong shaking: the hand rests.
  const long = play([...POLICY, line(0, "sensord", "REPLAY", "recording=x/1 samples=9"),
                     line(10, "actiond", "FIRE", "action=alarm cause=forecast p=0.4")]);
  assert.equal(h.dialReading(long, 25).overrun, false);
  assert.equal(h.dialReading(long, 31).overrun, true);
});

test("a gauge shows the firing probability, the forecast's highest, or its latest", () => {
  const s = oaxaca();
  assert.deepEqual(h.gaugePoint(s, "alarm"), { p: ALARM_P, kind: "fired" });
  const gas = h.gaugePoint(s, "gas");
  assert.equal(gas.kind, "highest");
  assert.equal(gas.p, Math.max(...s.forecasts.map((f) => f.p)));
  const unfired = h.gaugePoint(play(before("FIRE")), "gas");
  assert.equal(unfired.kind, "now");
});

test("an override row says what crossed the trip, and how high the forecast got before it", () => {
  assert.match(h.actionSentence(oaxaca(), "gas"),
               /^Fired t 74\.42 by the override: 0\.154 g passed the 0\.15 g trip; the forecast reached at most 0\.\d{3}, under 0\.90$/);
  assert.equal(h.actionSentence(oaxaca(), "alarm"),
               `Fired t 67.36: the forecast reached ${ALARM_P.toFixed(3)}, over 0.30`);
});

test("the waveform frames the warning once a trigger fires", () => {
  assert.deepEqual(h.waveWindow(play(before("TRIGGER")), 50), [30, 50]);
  const [t0, t1] = h.waveWindow(oaxaca(), 74.5);
  near(t0, 66.853 - 8, 1e-9);
  near(t1, 66.853 + 12, 1e-9);
});

test("a repeated firing keeps the first and is counted, as check 6 must see", () => {
  const s = h.reduce(oaxaca(), "t=80.000    actiond  FIRE       action=alarm cause=override measured_g=0.1");
  assert.equal(s.actions.alarm.cause, "forecast");
  assert.equal(s.actions.alarm.count, 2);
  assert.equal(s.actions.alarm.againT, 80);
  assert.match(h.actionSentence(s, "alarm"), /Fired again at t 80\.00: a latch failed/);
});

test("a restarted sensord's REPLAY of the same recording keeps the Event; another recording starts afresh", () => {
  let s = h.reduce(oaxaca(), "t=78.200    supervisor RESTART    process=sensord");
  s = h.reduce(s, "t=78.300    sensord  REPLAY     recording=2020-06-23-oaxaca-m7.4/001 samples=9397 origin_t=59.988");
  assert.equal(h.eventState(s), "event");
  assert.equal(s.actions.alarm.firedT, 67.365);
  s = h.reduce(s, "t=0.000     sensord  REPLAY     recording=x/1 samples=10");
  assert.equal(s.recording.id, "x/1");
  assert.equal(s.actions.alarm.firedT, null);
  assert.equal(s.health.sensord.restarts, 1);
});

test("on the target's log of a replay with three kills, each action fired once and each restart counts", () => {
  const s = play([...POLICY, ...RECOVERY]);
  assert.equal(s.fromTarget, true);
  assert.equal(h.eventState(s), "event"); // sensord's second REPLAY resumed the Event
  assert.deepEqual(Object.fromEntries(h.ACTIONS.map((a) => [a, [s.actions[a].cause, s.actions[a].count]])),
                   { alarm: ["forecast", 1], elevator: ["override", 1], exits: ["override", 1],
                     gas: [null, 0] });
  for (const p of ["sensord", "detectd", "actiond"]) assert.equal(s.health[p].restarts, 1, p);
  assert.equal(h.running(s, "supervisor"), true);
  assert.equal(h.running(s, "statusd"), false);
  assert.equal(s.ended, true);
});

test("after a reset, a replay of the same recording from its start starts afresh, not as a resume", () => {
  let s = h.reduce(oaxaca(), "t=299.000   actiond  RESET");
  s = h.reduce(s, "t=0.000     sensord  REPLAY     recording=2020-06-23-oaxaca-m7.4/001 samples=9397 origin_t=59.988");
  assert.equal(s.nowT, 0); // the clock starts again with the replay
  assert.equal(s.actions.alarm.firedT, null);
  assert.equal(h.eventState(s), "warming up");
});

test("on the target, a REPLAY with the replay's own start resumes it, even at t 0; a new start is a new replay", () => {
  const start = (t, ns) => line(t, "sensord", "REPLAY", `recording=x/1 samples=10 start_ns=${ns} mono_ns=1`);
  let s = play([start(0, 5000), line(3, "actiond", "FIRE", "action=alarm cause=override measured_g=0.1 mono_ns=2")]);
  s = h.reduce(s, start(0, 5000)); // sensord killed before its first sample, resumed
  assert.equal(s.actions.alarm.firedT, 3);
  s = h.reduce(s, start(0, 9000)); // the next replay of the same recording
  assert.equal(s.actions.alarm.firedT, null);
});

test("a reset clears the Event, and the trigger warms up again before it is armed", () => {
  let s = h.reduce(oaxaca(), "t=95.000    actiond  RESET");
  assert.equal(h.eventState(s), "warming up");
  assert.equal(s.actions.alarm.firedT, null);
  s = h.reduce(s, "t=105.000   detectd  ARMED");
  assert.equal(h.eventState(s), "armed");
});

test("lines with mono_ns come from the target, and each process that writes one is seen", () => {
  const host = oaxaca();
  assert.equal(host.fromTarget, false);
  const s = play([line(0, "sensord", "REPLAY", "recording=x/1 samples=10 mono_ns=1000"),
                  line(9.9, "detectd", "ARMED", "mono_ns=9900000000")]);
  assert.equal(s.fromTarget, true);
  assert.equal(s.health.sensord.seen, true);
  assert.equal(s.health.detectd.seen, true);
  assert.equal(s.health.statusd.seen, false);
});

test("the supervisor's SPAWN line reports a process running, before it writes a line of its own", () => {
  const s = play([line(0.1, "supervisor", "SPAWN", "process=statusd mono_ns=100000000"),
                  line(0.2, "supervisor", "SPAWN", "process=detectd mono_ns=200000000")]);
  assert.equal(s.health.statusd.spawned, true);
  assert.equal(s.health.statusd.seen, false);
  assert.equal(s.health.detectd.spawned, true);
  assert.equal(s.health.actiond.spawned, false);
  assert.equal(h.running(s, "statusd"), true);
  assert.equal(h.running(s, "actiond"), false);
  assert.equal(h.running(s, "supervisor"), true); // it wrote the lines
});

test("a replay file parses into its header and samples", () => {
  const bytes = readFileSync(new URL("../../tests/fixtures/tiny.hsr", here));
  const r = h.parseReplayFile(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length));
  assert.equal(r.recordingId, "fixture/000");
  assert.equal(r.endsEarly, true);
  near(r.originT, 60.0, 1e-9);
  assert.deepEqual([...r.times].map((t) => Math.round(t * 1000)), [0, 32, 105]);
  assert.deepEqual([...r.horizontal[0]], [-2.25, 980, 4]);
  assert.throws(() => h.parseReplayFile(new ArrayBuffer(8)));
});
