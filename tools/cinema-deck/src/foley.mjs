// Shared deterministic 48 kHz voices for live and offline playback.
export const sr = 48000;
function buffer(seconds) {
  return [new Float32Array(Math.round(seconds * sr)), new Float32Array(Math.round(seconds * sr))];
}
function tone(
  out,
  offset,
  frequency,
  duration,
  amplitude,
  rise,
  decay,
  pan,
  drift = 0,
  tau = 0.13,
  vibrato = 0,
) {
  let begin = Math.round(offset * sr),
    n = Math.min(out[0].length - begin, Math.round(duration * sr));
  let left = Math.sqrt((1 - pan) * 0.5),
    right = Math.sqrt((1 + pan) * 0.5),
    p = 0;
  const w = (2 * Math.PI) / sr;
  for (let i = 0; i < n; i++) {
    let t = i / sr;
    let env = (1 - Math.exp(-t / rise)) * Math.exp(-decay * t) * Math.min(1, (n - i) / (0.08 * sr));
    p += w * (frequency + drift * Math.exp(-t / tau) + vibrato * Math.sin(3.73 * t));
    let z = amplitude * env * Math.sin(p);
    out[0][begin + i] += z * left;
    out[1][begin + i] += z * right;
  }
}
function air(out, offset, seconds, level, seed, slow = false) {
  let n = Math.round(seconds * sr),
    start = Math.round(offset * sr);
  for (let ch = 0; ch < 2; ch++) {
    let low = 0,
      sm = 0;
    for (let i = 0; i < n && i + start < out[ch].length; i++) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      let x = i / n,
        window = Math.sin(x * Math.PI);
      low += (seed / 2147483648 - 1 - low) * (slow ? 0.052 : 0.025 + 0.2 * window ** 6);
      sm += (low - sm) * 0.012;
      out[ch][i + start] += level * (low - sm) * window ** 2 * (0.9 + 0.1 * Math.sin(7 * x + ch * 3));
    }
  }
}
function room(o) {
  // Short, asymmetric early reflections from nearby stone and glass.
  for (let [ch, delay, lvl] of [
    [0, 0.018, 0.094],
    [1, 0.023, 0.086],
    [0, 0.053, 0.064],
    [1, 0.069, 0.055],
    [1, 0.131, 0.042],
    [0, 0.174, 0.033],
  ]) {
    let a = o[ch],
      b = o[1 - ch],
      d = Math.round(delay * sr);
    for (let i = d; i < a.length; i++) a[i] += lvl * b[i - d];
  }
  return o;
}

export function strike({ frame: k, sound, scene }) {
  const out = buffer(2.25),
    p = 0.39 * Math.sin(k * 0.053),
    f = [784, 659.25, 587.33, 523.25][scene % 4];
  // Tiny latch, spring return and body resonance.
  function mechanism(dt, v, pan) {
    air(out, dt, 0.013, 0.43 * v, k + 281);
    air(out, dt + 0.025, 0.016, 0.28 * v, k + 277);
    air(out, dt + 0.056, 0.027, 0.35 * v, k + 367);
    tone(out, dt, 941, 0.06, 0.128 * v, 0.00045, 128, pan);
    tone(out, dt + 0.002, 228, 0.13, 0.21 * v, 0.0012, 47, pan);
    tone(out, dt + 0.025, 1643, 0.045, 0.084 * v, 0.00052, 145, -pan);
    tone(out, dt + 0.056, 156, 0.22, 0.17 * v, 0.002, 38, pan);
  }
  function crystal(dt, gain) {
    for (let [j, r] of [1, 1.0031, 2.353, 3.982, 5.66, 7.14].entries()) {
      tone(
        out,
        dt,
        f * r,
        2.12,
        gain * [0.097, 0.038, 0.049, 0.019, 0.021, 0.007][j],
        0.0015,
        3.69 + j * 0.74,
        j % 2 ? p : -p,
      );
    }
    air(out, dt, 0.023, 0.133 * gain, k + 12);
  }
  function paper(dt, vol) {
    air(out, dt, 0.71, 0.132 * vol, k + 341, true);
    for (let j = 0; j < 44; j++) {
      let x = j / 44;
      air(
        out,
        dt + x * 0.535,
        0.02 + 0.05 * (0.5 + 0.5 * Math.sin(22 * j)),
        vol * (0.017 + 0.033 * Math.sin(x * Math.PI) ** 2),
        423 + j + k,
      );
    }
  }

  if (sound === 'glass') crystal(0, 1);
  if (sound === 'caliper') mechanism(0, 0.9, p);
  if (sound === 'paper') paper(0, 1);
  if (sound === 'overtone') tone(out, 0, f, 2.15, 0.2, 0.028, 2.1, p);
  return room(out);
}
