import assert from 'node:assert/strict';
import fs from 'node:fs';
import { BeatDeck, cuts } from './src/beat-deck.mjs';
import { strike, sr } from './src/foley.mjs';

const config = JSON.parse(fs.readFileSync(new URL('./examples/monograph.json', import.meta.url)));
const deck = new BeatDeck(config);
assert.deepEqual(
  deck.scenes.slice(1).map((s) => s.transition),
  cuts,
);
for (const [index, stop] of deck.stops.entries()) {
  const state = deck.position(stop.frame);
  assert.equal(index, state.index);
  assert.equal(stop.scene, state.scene);
  assert.equal(stop.beat, state.beat);
  assert.equal(stop.sample, stop.frame * (sr / 60));
  if (index) assert.equal(deck.position(stop.frame - 1).end, stop.frame - 1);
  assert.deepEqual(deck.position(stop.frame / 2, 30), state);
}
for (const sound of new Set(deck.stops.map((s) => s.sound))) {
  const stop = deck.stops.find((s) => s.sound === sound);
  const voice = strike(stop);
  assert.deepEqual(voice, strike(stop));
  assert(
    voice.every((ch) => ch.every(Number.isFinite) && ch.some((sample) => Math.abs(sample) > 0.001)),
  );
}
assert.equal(deck.position(-10).frame, 0);
assert.equal(deck.position(deck.total).frame, deck.total - 1);
assert.throws(() => deck.position(NaN), RangeError);
assert.throws(() => deck.position(1, Infinity), RangeError);
for (const bad of [
  { frames: 0 },
  { transition: 'unknown' },
  { beats: [{ at: 1, sound: 'glass' }] },
  {
    beats: [
      { at: 0, sound: 'paper' },
      { at: 10, sound: 'glass' },
    ],
  },
]) {
  const copy = structuredClone(config);
  Object.assign(copy.scenes[1], bad);
  assert.throws(() => new BeatDeck(copy), /Scene 2/);
}
console.log('PASS: BeatDeck boundaries, five cuts, deterministic voices and invalid input');
