const deck = new BeatDeck(config);
const hud = document.querySelector('aside');
let state = deck.position(0),
  auto = false,
  paused = false,
  muted = false,
  pointer = null;
let audio,
  gain,
  last = null;
function hit(stop) {
  if (!audio || muted) return;
  const channels = strike(stop);
  const buf = audio.createBuffer(2, channels[0].length, sr);
  channels.forEach((samples, i) => buf.copyToChannel(samples, i));
  const voice = audio.createBufferSource();
  voice.buffer = buf;
  voice.connect(gain);
  voice.start();
  voice.onended = () => voice.disconnect();
}
function update() {
  document.querySelector('#count').textContent = pad(state.index + 1) + ' / ' + pad(deck.stops.length);
  hud.querySelector('[data-key=a]').textContent = auto ? 'A Pause' : 'A Play';
  hud.querySelector('[data-key=m]').textContent = muted ? 'M Unmute' : 'M Mute';
}
function action(key) {
  if (key === 'f') {
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen()?.catch(() => {});
    return;
  }
  if (!audio && window.AudioContext) {
    audio = new AudioContext({ sampleRate: sr });
    gain = audio.createGain();
    gain.gain.value = 0.85;
    gain.connect(audio.destination);
  }
  if (audio?.state === 'suspended') audio.resume();
  if (key === 'm') {
    muted = !muted;
    gain?.gain.setTargetAtTime(muted ? 0 : 0.85, audio.currentTime, 0.015);
  } else if (key === 'a') {
    auto = !auto;
    paused = !auto;
    last = null;
    if (auto && state.frame === deck.total - 1) state = deck.position(0);
    if (auto && state.frame === 0) hit(deck.stops[0]);
    pointer = null;
  } else {
    let i = state.index;
    if (key === 'ArrowLeft') i = max(0, i - 1);
    else if (key === ' ' || key === 'ArrowRight') i = (i + 1) % deck.stops.length;
    else if (deck.scenes[Number(key) - 1]) i = deck.scenes[Number(key) - 1].first;
    else return;
    auto = paused = false;
    last = null;
    pointer = null;
    const stop = deck.stops[i];
    // Do not flash a third scene on a backward or non-adjacent jump.
    const skipCut = stop.beat === 0 && stop.scene !== state.scene + 1;
    state = deck.position(stop.frame + (skipCut ? deck.scenes[stop.scene].cut : 0));
    hit(deck.stops[i]);
    render(state);
  }
  update();
}
function loop(now) {
  const step = last === null || paused ? 0 : (now - last) * 0.06;
  last = now;
  const next = deck.position(min(auto ? deck.total - 1 : state.end, state.frame + step));
  if (next.index !== state.index) {
    for (let i = state.index + 1; i <= next.index; i++) hit(deck.stops[i]);
    pointer = null;
  }
  const changed = state.frame !== next.frame;
  state = next;
  if (auto && state.frame === deck.total - 1) auto = false;
  if (changed) {
    render(state, pointer);
    update();
  }
  requestAnimationFrame(loop);
}
function setup() {
  window.addEventListener('resize', () => {
    size();
    prepare();
    render(state, pointer);
  });
  window.addEventListener('keydown', (e) => {
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (
      e.repeat ||
      e.metaKey ||
      e.ctrlKey ||
      e.altKey ||
      (![' ', 'ArrowLeft', 'ArrowRight', 'a', 'm', 'f'].includes(k) && !/^[1-9]$/.test(k))
    )
      return;
    e.preventDefault();
    action(k);
  });
  hud.querySelectorAll('button').forEach(
    (b) =>
      (b.onclick = () => {
        action(b.dataset.key);
        b.blur();
      }),
  );
  stage.onclick = () => action('ArrowRight');
  stage.onpointermove = (e) => {
    if (auto || e.pointerType === 'touch') return;
    const r = stage.getBoundingClientRect();
    pointer = { x: ((e.clientX - r.left) / r.width) * W, y: ((e.clientY - r.top) / r.height) * H };
    render(state, pointer);
  };
  stage.onpointerleave = () => {
    pointer = null;
    render(state);
  };
  update();
  requestAnimationFrame(loop);
}
window.ready = (async () => {
  await document.fonts.ready;
  size();
  prepare();
  render(state);
  document.title = deck.title;
  window.setFrame = (k, fps = 60) => {
    const target = deck.position(k, fps);
    paused = true;
    auto = false;
    pointer = null;
    state = target;
    render(state);
    return state.frame;
  };
  window.statusDeck = () => ({ ...state, auto, muted, audio: audio?.state });
  if (head) hud.hidden = true;
  else setup();
})();
