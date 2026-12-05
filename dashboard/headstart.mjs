// The dashboard's logic (spec: Dashboard): event lines in, what each panel shows out. No DOM, so
// node --test runs it (dashboard/tests/headstart.test.mjs). The page only draws what this works out.

export const PROCESSES = ["sensord", "detectd", "actiond", "statusd", "supervisor"];
export const ACTIONS = ["alarm", "elevator", "exits", "gas"];
export const WINDOWS_S = [0.5, 1, 2, 3];
export const DIAL_S = 20; // seconds per turn of the dial's hand: more than any seconds gained so far
const Z80 = 1.2815515655446004; // the standard normal quantile at 0.9: an 80% central range

// One event line ("t=<s> <process> <KIND> key=value ..."), or null for anything else.
export function parseLine(line) {
  const m = /^t=(\d+(?:\.\d+)?)\s+(\S+)\s+(\S+)(.*)$/.exec(line.trim());
  if (!m) return null;
  const fields = {};
  for (const part of m[4].trim().split(/\s+/)) {
    const eq = part.indexOf("=");
    if (eq <= 0) continue;
    const value = part.slice(eq + 1);
    fields[part.slice(0, eq)] = /^-?\d+(\.\d+)?(e-?\d+)?$/i.test(value) ? Number(value) : value;
  }
  return { t: Number(m[1]), process: m[2], kind: m[3], fields };
}

// A replay file (model/replay_file.py documents the format): its header and every sample.
export function parseReplayFile(buffer) {
  const view = new DataView(buffer);
  const text = (offset, size) =>
    String.fromCharCode(...new Uint8Array(buffer, offset, size)).replace(/\0+$/, "");
  if (buffer.byteLength < 104 || text(0, 4) !== "HSR1" || view.getUint16(4, true) !== 1)
    throw new Error("not a version 1 replay file");
  const count = view.getUint32(12, true);
  if (buffer.byteLength !== 104 + 16 * count) throw new Error("the replay file is cut short");
  const times = new Float32Array(count);
  const axes = [new Float32Array(count), new Float32Array(count), new Float32Array(count)];
  for (let i = 0; i < count; i++) {
    const row = 104 + 16 * i;
    times[i] = view.getFloat32(row, true);
    for (let k = 0; k < 3; k++) axes[k][i] = view.getFloat32(row + 4 + 4 * k, true);
  }
  const startUnix = view.getFloat64(16, true);
  const originUnix = view.getFloat64(24, true);
  return {
    recordingId: text(40, 64),
    endsEarly: (view.getUint16(6, true) & 1) === 1,
    originT: originUnix === 0 ? null : originUnix - startUnix,
    times, vertical: axes[0], horizontal: [axes[1], axes[2]],
  };
}

// 1 - Phi(z) by the Abramowitz and Stegun 7.1.26 erf, good to 1.5e-7.
function upperTail(z) {
  const x = Math.abs(z) / Math.SQRT2;
  const t = 1 / (1 + 0.3275911 * x);
  const erf = 1 - t * (0.254829592 + t * (-0.284496736 + t * (1.421413741
    + t * (-1.453152027 + t * 1.061405429)))) * Math.exp(-x * x);
  return z >= 0 ? (1 - erf) / 2 : (1 + erf) / 2;
}

// The strong-shaking probability: 1 - Phi((log10 S - log10 median) / sigma).
export function probability(medianG, sigma, strongLevelG) {
  return upperTail((Math.log10(strongLevelG) - Math.log10(medianG)) / sigma);
}

// The forecast's 80% range: the median times or divided by 10^(1.28 sigma).
export function range80(medianG, sigma) {
  const f = 10 ** (Z80 * sigma);
  return [medianG / f, medianG * f];
}

// A latch as the page sees it: when the action fired, and what fired it, the forecast at
// probability p or the measured-shaking override at measuredG; count FIRE lines in all.
function freshLatch() {
  return { firedT: null, cause: null, p: null, measuredG: null, count: 0, againT: null };
}

function freshEvent() {
  return {
    triggerT: null, confirmedT: null, withdrawnT: [], strongT: null, forecasts: [],
    actions: Object.fromEntries(ACTIONS.map((a) => [a, freshLatch()])),
  };
}

// The page's state before any line. The policy arrives in a POLICY line, compiled from
// src/actiond/policy_config.h, its one home; until then there is none.
export function initialState() {
  return {
    policy: null, recording: null, armedT: null, nowT: 0, ended: false, fromTarget: false,
    ...freshEvent(),
    health: Object.fromEntries(PROCESSES.map((p) => [p, { restarts: 0, lastRestartT: null, seen: false,
                                                          spawned: false }])),
  };
}

// Whether the lines report a process running: the supervisor spawned or restarted it, or it wrote a
// line of its own.
export function running(state, process) {
  const r = state.health[process];
  return r.spawned || r.seen || r.restarts > 0;
}

// The Event's state: none yet, a trigger under confirmation, or an Event under way.
export function eventState(state) {
  if (state.confirmedT !== null) return "event";
  if (state.triggerT !== null) return "confirming";
  return state.armedT !== null ? "armed" : "warming up";
}

// Seconds gained per action: from the forecast firing the action to strong shaking arriving,
// fixed when strong shaking arrives (negative when the forecast fired after it); null (none) when
// the override fired it, nothing fired it, or strong shaking has not arrived.
export function secondsGained(state, action) {
  const latch = state.actions[action];
  if (state.strongT === null || latch.cause !== "forecast") return null;
  return state.strongT - latch.firedT;
}

// Seconds since the forecast fired the action, counting until strong shaking arrives and fixed
// then; null when the forecast has not fired it (the override gives no warning).
export function secondsCounter(state, action) {
  if (state.strongT !== null) return secondsGained(state, action);
  const latch = state.actions[action];
  return latch.cause === "forecast" ? state.nowT - latch.firedT : null;
}

// The latest forecast, or null before the first.
export function latestForecast(state) {
  return state.forecasts.length ? state.forecasts[state.forecasts.length - 1] : null;
}

// The highest strong-shaking probability of the forecasts up to time t (all of them by default),
// or null when there is none.
export function highestProbability(state, t = Infinity) {
  const ps = state.forecasts.filter((f) => f.t <= t && f.p !== null).map((f) => f.p);
  return ps.length ? Math.max(...ps) : null;
}

// The dial: the seconds gained by the first action, from the forecast's first firing before
// strong shaking to strong shaking. ticks are each firing's offset from that first one.
export function dialReading(state, t) {
  const early = ACTIONS.filter((a) => state.actions[a].cause === "forecast"
    && (state.strongT === null || state.actions[a].firedT <= state.strongT));
  if (!early.length)
    return { startT: null, elapsed: 0, stopped: state.strongT !== null, overrun: false, ticks: [],
             stopAt: null };
  const startT = Math.min(...early.map((a) => state.actions[a].firedT));
  const end = state.strongT !== null ? state.strongT : t;
  const elapsed = Math.max(0, Math.min(t, end) - startT);
  const ticks = [];
  for (const a of early) {
    const at = state.actions[a].firedT - startT;
    const tick = ticks.find((k) => Math.abs(k.at - at) < 1e-9);
    if (tick) tick.actions.push(a);
    else ticks.push({ at, actions: [a] });
  }
  ticks.sort((x, y) => x.at - y.at);
  return {
    startT, elapsed, ticks,
    stopped: state.strongT !== null && t >= state.strongT,
    overrun: state.strongT === null && elapsed > DIAL_S,
    stopAt: state.strongT !== null ? state.strongT - startT : null,
  };
}

// What an action row's gauge shows: the probability that fired it, the forecast's highest before
// the override fired it, or the latest; null with no probability to show.
export function gaugePoint(state, action) {
  const latch = state.actions[action];
  if (latch.cause === "forecast") return { p: latch.p, kind: "fired" };
  if (latch.cause === "override") {
    const p = highestProbability(state, latch.firedT);
    return p === null ? null : { p, kind: "highest" };
  }
  const latest = latestForecast(state);
  return latest && latest.p !== null ? { p: latest.p, kind: "now" } : null;
}

// An action row's sentence: what fired it and why, or what would.
export function actionSentence(state, action) {
  const latch = state.actions[action];
  const rule = state.policy ? state.policy.rules[action] : null;
  const f2 = (x) => x.toFixed(2), f3 = (x) => x.toFixed(3);
  let words;
  if (latch.firedT === null) {
    words = rule ? `Fires at probability ${f2(rule.threshold)}, or at ${rule.tripG} g measured`
      : "Waiting for the action policy";
  } else if (latch.cause === "forecast") {
    words = `Fired t ${f2(latch.firedT)}: the forecast reached ${f3(latch.p)}`
      + (rule ? `, over ${f2(rule.threshold)}` : "");
    const gained = secondsGained(state, action);
    if (gained !== null && gained < 0) words += `, ${(-gained).toFixed(1)} s after strong shaking`;
  } else {
    const top = highestProbability(state, latch.firedT);
    words = `Fired t ${f2(latch.firedT)} by the override: ${f3(latch.measuredG)} g passed the `
      + (rule ? `${rule.tripG} g trip` : "trip level")
      + (top !== null && rule && top < rule.threshold
        ? `; the forecast reached at most ${f3(top)}, under ${f2(rule.threshold)}` : "");
  }
  if (latch.count > 1) words += `. Fired again at t ${f2(latch.againT)}: a latch failed`;
  return words;
}

// The waveform's window: the last 20 s until a trigger, then the span from 8 s before the trigger
// to 12 s after it, or to 3 s past strong shaking when that comes later, following the replay up
// to a minute.
export function waveWindow(state, t) {
  if (state.triggerT === null) return [Math.max(0, t - 20), Math.max(20, t)];
  const t0 = Math.max(0, state.triggerT - 8);
  const end = state.strongT !== null
    ? Math.max(state.triggerT + 12, state.strongT + 3) : state.triggerT + 12;
  return [t0, Math.max(end, Math.min(t, t0 + 60))];
}

function policyFrom(fields) {
  const rules = {};
  for (const action of ACTIONS) {
    const [threshold, tripG] = String(fields[action]).split("/").map(Number);
    rules[action] = { threshold, tripG };
  }
  return { strongLevelG: fields.strong_level_g, rules };
}

// The state after one event line. Lines that are not event lines change nothing.
export function reduce(state, line) {
  const e = typeof line === "string" ? parseLine(line) : line;
  if (!e) return state;
  const f = e.fields;
  let s = { ...state, nowT: Math.max(state.nowT, e.t) };
  if (f.mono_ns !== undefined) s.fromTarget = true; // only the target's lines carry mono_ns
  if (s.health[e.process] && !s.health[e.process].seen)
    s = { ...s, health: { ...s.health, [e.process]: { ...s.health[e.process], seen: true } } };
  switch (e.kind) {
    case "POLICY":
      return { ...s, policy: policyFrom(f) };
    case "REPLAY": {
      const recording = { id: f.recording, startNs: f.start_ns };
      // A restarted sensord resumes its replay: the Event and its latches stand. On the target the
      // REPLAY line names the replay's start, so the same start is a resume; without one (the host
      // replay), a REPLAY of the same recording after t = 0 is. Anything else is a new replay.
      const same = state.recording && state.recording.id === f.recording;
      const resumed = f.start_ns !== undefined ? same && state.recording.startNs === f.start_ns
                                               : same && e.t > 0;
      if (resumed) return { ...s, recording, ended: false };
      return { ...s, ...freshEvent(), recording, armedT: null, ended: false, nowT: e.t };
    }
    case "ARMED":
      return { ...s, armedT: e.t };
    case "TRIGGER":
      return { ...s, triggerT: e.t };
    case "WITHDRAWN":
      return { ...s, triggerT: null, withdrawnT: [...s.withdrawnT, e.t] };
    case "CONFIRMED":
      return { ...s, confirmedT: e.t };
    case "FORECAST": {
      const [lo, hi] = range80(f.median_g, f.sigma);
      const p = s.policy ? probability(f.median_g, f.sigma, s.policy.strongLevelG) : null;
      return { ...s, forecasts: [...s.forecasts, { windowS: f.window, t: e.t, medianG: f.median_g,
                                                   sigma: f.sigma, lo, hi, p }] };
    }
    case "FIRE": {
      const latch = s.actions[f.action];
      if (!latch) return s;
      const next = latch.firedT !== null
        ? { ...latch, count: latch.count + 1, againT: e.t } // the first firing stands; count the repeat
        : { ...latch, firedT: e.t, cause: f.cause, count: 1,
            p: f.cause === "forecast" ? f.p : null,
            measuredG: f.cause === "override" ? f.measured_g : null };
      return { ...s, actions: { ...s.actions, [f.action]: next } };
    }
    case "STRONG":
      return s.strongT === null ? { ...s, strongT: e.t } : s;
    case "RESET": // the latches clear and the trigger warms up again before it is armed
      return { ...s, ...freshEvent(), armedT: null };
    case "SPAWN": {
      const p = f.process;
      if (!s.health[p]) return s;
      return { ...s, health: { ...s.health, [p]: { ...s.health[p], spawned: true } } };
    }
    case "RESTART": {
      const p = f.process;
      if (!s.health[p]) return s;
      return { ...s, health: { ...s.health,
                               [p]: { ...s.health[p], restarts: s.health[p].restarts + 1, lastRestartT: e.t } } };
    }
    case "END":
      return { ...s, ended: true };
    default:
      return s;
  }
}
