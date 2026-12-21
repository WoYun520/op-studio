// Package trusted local engine sources with JSON-only, HTML-escaped content.
import fs from 'node:fs';
import path from 'node:path';
import { BeatDeck } from './src/beat-deck.mjs';
import { strike, sr } from './src/foley.mjs';
import { execFileSync } from 'node:child_process';

const [, , script, out, ...flags] = process.argv;
const config = JSON.parse(fs.readFileSync(script, 'utf8'));
new BeatDeck(config);
if (flags.includes('--smoke')) {
  config.scenes = config.scenes.map((scene) => ({
    ...scene,
    frames: 42,
    cutFrames: 14,
    beats: [scene.beats[0], { ...scene.beats.at(-1), at: 20 }],
  }));
}
const deck = new BeatDeck(config);
const contents = [
  'beat-deck.mjs',
  'foley.mjs',
  'engine.js',
  'glass.js',
  'cuts.js',
  'studio.js',
  'pavilion.js',
  'scenes.js',
  'player.js',
]
  .map((file) => fs.readFileSync(new URL('./src/' + file, import.meta.url), 'utf8'))
  .join('\n');
const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Live Cinema Deck</title>
<style>
body{margin:0;background:white;display:grid;height:100dvh;place-items:center;overflow:hidden;user-select:none}
canvas{display:block;width:min(100vw,177.77778dvh);aspect-ratio:16/9}
aside:not([hidden]){display:flex}aside{position:fixed;bottom:0;left:0;padding:16px 22px;font:14px system-ui;opacity:0;transition:opacity .25s;align-items:center;gap:18px;background:#ffffffed;color:#0b0d10}
aside:hover,aside:focus-within{opacity:1}
button{background:none;border:none;color:inherit;font:inherit;padding:5px;cursor:pointer}
button:hover{color:#D9381E}#problem{position:fixed;font:20px sans-serif}
</style></head><body>
<canvas aria-label="Space to advance, left arrow to return, A for playback, M to mute, F for fullscreen"></canvas>
<aside><b id="count"></b><button data-key="ArrowLeft">←</button><button data-key="ArrowRight">→</button><button data-key="a"></button><button data-key="m"></button><button data-key="f">F Fullscreen</button></aside><div id="problem" hidden></div>
<script type="module">
const config=${JSON.stringify(config).replaceAll('<', '\\u003c')};
${contents}
</script></body></html>`;
fs.writeFileSync(path.join(out, 'deck.html'), html);
fs.writeFileSync(path.join(out, 'timeline.json'), JSON.stringify(deck, null, 2));

// 800 stereo sample frames per video frame. Fade the tail without shifting cues.
if (flags.includes('--silent')) process.exit(0);
const samples = (deck.total * sr) / 60;
const track = new Float32Array(samples * 2);
for (const stop of deck.stops) {
  const voice = strike(stop);
  for (let i = 0; i < Math.min(samples - stop.sample, voice[0].length); i++) {
    const n = stop.sample + i;
    for (let ch = 0; ch < 2; ch++) track[2 * n + ch] += voice[ch][i];
  }
}
// Normalize the score before soft limiting. Preserve silent holds and sample timing.
const rms = Math.sqrt(track.reduce((sum, v) => sum + v * v, 0) / track.length);
const gain = Math.min(14, 0.135 / Math.max(1e-6, rms));
for (let n = 0; n < samples; n++) {
  const env = Math.min(1, (samples - n) / 2400);
  for (let ch = 0; ch < 2; ch++)
    track[2 * n + ch] = 0.82 * Math.tanh((gain * track[2 * n + ch]) / 0.82) * env;
}
execFileSync(
  'ffmpeg',
  [
    '-v',
    'error',
    '-n',
    '-f',
    'f32le',
    '-ar',
    String(sr),
    '-ac',
    '2',
    '-i',
    'pipe:0',
    '-c:a',
    'pcm_s24le',
    path.join(out, 'score.wav'),
  ],
  { input: Buffer.from(track.buffer) },
);
