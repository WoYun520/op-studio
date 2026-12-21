// Each render is an absolute seek. No wall clock, random input or previous state.
const surface = document.querySelector('canvas');
const { width: W, height: H } = edit;
surface.width = W;
surface.height = H;
const c = surface.getContext('2d', { alpha: false, willReadFrequently: true });
const tall = H > W,
  city = drawCity(),
  shots = new Map();
const ease = (t, a, b) => {
  const n = Math.min(1, Math.max(0, (t - a) / (b - a)));
  return n * n * n * (10 + n * (-15 + 6 * n));
};
const two = (n) => String(n).padStart(2, '0');

function cursor(g, x, y, press = 0) {
  g.save();
  g.translate(x, y);
  if (press > 0) dot(g, 0, 0, 54 * press, '#205BE334');
  g.scale(1 - 0.13 * press, 1 - 0.13 * press);
  const shape = new Path2D('M0 0 L11 45 L21 32 L35 52 L45 45 L31 26 L49 23Z');
  g.strokeStyle = 'white';
  g.lineWidth = 6;
  g.lineJoin = 'round';
  g.stroke(shape);
  g.fillStyle = ink;
  g.fill(shape);
  g.restore();
}
function emblem(x, y, scale = 1) {
  c.save();
  c.translate(x, y);
  c.scale(scale, scale);
  box(c, 0, 0, 68, 68, 18, blue);
  line(
    c,
    [
      [17, 47],
      [17, 24],
      [48, 24],
      [48, 44],
      [35, 44],
    ],
    '#FFF',
    6,
  );
  dot(c, 17, 47, 6, '#FFF');
  dot(c, 34, 44, 7, '#FF9778');
  c.restore();
}
function stateAt(view, t) {
  const late = ['trace', 'share', 'close'].includes(view);
  const adding = view === 'add',
    drag = view === 'order';
  const lift = drag ? ease(t, 0.26, 0.38) - ease(t, 0.72, 0.84) : 0;
  const slide = late ? 1 : drag ? ease(t, 0.38, 0.71) : 0;
  const extra = late || drag || (adding && t >= 0.49);
  const order = slide >= 0.5 ? [0, 1, 3, 2] : extra ? [0, 1, 2, 3] : [0, 1, 2];
  const press = adding ? ease(t, 0.39, 0.48) - ease(t, 0.5, 0.61) : 0;
  const approach = 1 - ease(t, 0.15, 0.44);
  const tap =
    adding && t > 0.12 && t < 0.7 ? { dx: 108 * approach, dy: 136 * approach, press } : null;
  const progress =
    view === 'trace'
      ? ease(t, 0.04, 0.93)
      : view === 'overview'
        ? ease(t, 0, 0.79)
        : adding && extra
          ? 0.72 + 0.28 * ease(t, 0.49, 0.8)
          : 1;
  return { slide, order, lift, tap, progress, reveal: adding && !extra ? t : 0 };
}
function mapArea(x, y, w, h, state, t) {
  c.save();
  c.beginPath();
  c.roundRect(x, y, w, h, 28);
  c.clip();
  const scale = Math.max(w / 840, h / 660) * (1 + 0.022 * t);
  c.translate(x + w / 2, y + h / 2);
  c.scale(scale, scale);
  c.translate(-420, -330);
  district(c, city, state);
  c.restore();
}
function itinerary(state, view, t) {
  const { order, lift, slide } = state;
  const x = tall ? 38 : 727,
    y = tall ? 712 : 170;
  const spacing = tall ? 82 : 103;
  const width = tall ? 844 : 302;
  print(c, 'Stops', x + 5, y - 22, tall ? 30 : 27, 700, ink, width);
  for (let i = 0; i < order.length; i++) {
    const offset = i === 2 ? slide : i === 3 ? -slide : 0;
    const top = y + (i + offset) * spacing;
    const raised = i === 3 ? lift : 0;
    c.save();
    if (view === 'add' && i === 3) {
      const appear = ease(t, 0.49, 0.69);
      c.translate(0, 18 * (1 - appear));
      c.globalAlpha = appear;
    }
    c.translate(x - raised * 17, top);
    if (raised > 0) {
      c.shadowColor = 'rgba(23,45,80,' + raised * 0.18 + ')';
      c.shadowBlur = 16;
      c.shadowOffsetY = 6;
    }
    box(c, 0, 0, width, spacing - 10, 17, raised > 0.25 ? '#DFEAFE' : '#F3F5F8');
    c.shadowColor = 'transparent';
    const mid = (spacing - 10) / 2;
    dot(c, 38, mid, 19, i === 0 ? ink : blue);
    print(c, String(order.indexOf(i) + 1), 38, mid + 7, 20, 700, 'white', 33, 'center');
    print(c, edit.stops[i], 76, mid + 9, tall ? 27 : 24, 600, ink, width - 122);
    for (let j = -1; j <= 1; j++) dot(c, width - 28, mid + 8 * j, 2.7, '#8393A4');
    c.restore();
  }
  if (view === 'order' && t > 0.1 && t < 0.9) {
    cursor(
      c,
      x + width - 36 - 17 * lift - 36 * (1 - ease(t, 0.1, 0.25)),
      y + (3.45 - slide) * spacing,
      lift,
    );
  }
}
function sharePanel(t) {
  const open = ease(t, 0.22, 0.48);
  const done = ease(t, 0.63, 0.7);
  if (!open) return;
  c.save();
  c.globalAlpha = open;
  box(c, 0, 0, tall ? 920 : 1060, tall ? 1190 : 760, 37, '#0B264A78');
  c.translate(tall ? 138 : 208, (tall ? 355 : 172) + 56 * (1 - open));
  box(c, 0, 0, 644, 406, 32, 'white');
  emblem(50, 53, 1.08);
  print(c, edit.trip, 145, 89, 36, 700, ink, 435);
  print(c, '4 stops   /   Walking', 145, 123, 23, 400, '#577087', 427);
  line(
    c,
    [
      [49, 173],
      [595, 173],
    ],
    '#DBE4EA',
    2,
  );
  print(c, 'Anyone with the link can view', 49, 226, 27, 500, ink, 548);
  box(c, 49, 273, 546, 85, 43, done > 0.5 ? ink : blue);
  print(c, done > 0.5 ? 'Link copied' : 'Copy link', 322, 327, 29, 700, 'white', 478, 'center');
  if (t > 0.44 && t < 0.85)
    cursor(c, 446 + 78 * (1 - ease(t, 0.44, 0.6)), 310, ease(t, 0.56, 0.63) - ease(t, 0.67, 0.76));
  c.restore();
}
function product(scene, t, state) {
  const w = tall ? 920 : 1060,
    h = tall ? 1190 : 760;
  c.save();
  const scale = 1 - 0.04 * (1 - ease(t, 0, 0.24));
  c.translate(tall ? 540 : 1270, tall ? 1184 : 540);
  c.scale(scale, scale);
  c.translate(-w / 2, -h / 2);
  c.save();
  c.shadowBlur = 35;
  c.shadowColor = '#213B5A22';
  c.shadowOffsetY = 18;
  box(c, 0, 0, w, h, 37, 'white');
  c.restore();
  if (scene.view === 'screen') {
    const image = shots.get(scene.image);
    const s = Math.min((w - 42) / image.width, (h - 42) / image.height);
    c.drawImage(
      image,
      (w - image.width * s) / 2,
      (h - image.height * s) / 2,
      image.width * s,
      image.height * s,
    );
    c.restore();
    return;
  }
  print(c, edit.trip, 37, 65, 36, 700, ink, w - 275);
  const action = scene.view === 'share';
  box(c, w - 195, 21, 160, 59, 32, action ? blue : '#E9EFF9');
  print(
    c,
    action ? 'Share' : state.order.length + ' stops',
    w - 115,
    60,
    24,
    650,
    action ? 'white' : blue,
    136,
    'center',
  );
  mapArea(27, 103, tall ? 866 : 670, tall ? 518 : 627, state, t);
  itinerary(state, scene.view, t);
  if (action && t > 0.04 && t < 0.25)
    cursor(c, w - 88, 55 + 60 * (1 - ease(t, 0.05, 0.17)), ease(t, 0.12, 0.21));
  if (action) sharePanel(t);
  c.restore();
}
function heading(scene, t, index) {
  const x = tall ? 80 : 106;
  const top = tall ? 135 : 169;
  emblem(x, top, tall ? 0.93 : 0.86);
  print(c, edit.product, x + 81, top + 45, 39, 700, ink, 422);
  const lines = scene.title.split('\n');
  const anim = ease(t, 0, 0.19);
  c.save();
  c.translate(0, 24 * (1 - anim));
  c.globalAlpha = 0.56 + 0.44 * anim;
  const width = tall ? 912 : 594;
  const y = tall ? 327 : 454;
  lines.forEach((s, i) => print(c, s, x - 5, y + i * 110, tall ? 104 : 97, 750, ink, width));
  print(c, scene.detail, x, y + lines.length * 110 - 26, tall ? 36 : 33, 400, '#415F74', width);
  c.restore();
  const pos = tall ? 946 : x;
  const baseline = tall ? 178 : 894;
  if (!tall) {
    line(
      c,
      [
        [x, 838],
        [x + 432, 838],
      ],
      '#D0D5D6',
      5,
    );
    line(
      c,
      [
        [x, 838],
        [x + (432 * (index + t)) / edit.scenes.length, 838],
      ],
      blue,
      5,
    );
  }
  print(
    c,
    two(index + 1) + '  /  ' + two(edit.scenes.length),
    pos,
    baseline,
    24,
    600,
    blue,
    170,
    tall ? 'right' : 'left',
    true,
  );
}
function finalFrame(scene, t) {
  c.save();
  c.translate(W / 2, H / 2 - 18);
  const p = ease(t, 0, 0.32);
  c.translate(0, 27 * (1 - p));
  emblem(-68, -263, 2);
  print(c, scene.title.replace('\n', ' '), 0, 52, tall ? 138 : 161, 750, ink, W * 0.78, 'center');
  print(c, scene.detail, 0, 148, 42, 400, ink, W * 0.76, 'center');
  const length = ease(t, 0.2, 0.67) * 223;
  line(
    c,
    [
      [-length, 224],
      [length, 224],
    ],
    blue,
    8,
  );
  dot(c, length, 224, 15, coral);
  c.restore();
}
function draw(k) {
  if (!Number.isSafeInteger(k) || k < 0 || k >= edit.frames) throw RangeError('Invalid frame');
  const index = edit.scenes.findLastIndex((scene) => scene.start <= k);
  const scene = edit.scenes[index];
  const t = (k - scene.start) / (scene.frames - 1);
  c.fillStyle = paper;
  c.fillRect(0, 0, W, H);
  if (scene.view === 'close') finalFrame(scene, t);
  else {
    heading(scene, t, index);
    product(scene, t, stateAt(scene.view, t));
  }
  return k;
}
window.ready = (async () => {
  for (const [key, url] of Object.entries(edit.images)) {
    const im = new Image();
    im.src = url;
    await im.decode();
    shots.set(key, im);
  }
  await document.fonts.ready;
  let loop,
    pause = false,
    base = 0,
    last = 0;
  window.setFrame = (k) => {
    cancelAnimationFrame(loop);
    pause = true;
    last = draw(k);
    return last;
  };
  draw(0);
  if (location.search !== '?export') {
    function run(now) {
      if (!base) base = now - (last * 1000) / 60;
      last = Math.min(edit.frames - 1, Math.floor((now - base) * 0.06));
      draw(last);
      if (last + 1 < edit.frames) loop = requestAnimationFrame(run);
      else pause = true;
    }
    surface.onclick = () => {
      if (pause) {
        if (last + 1 === edit.frames) last = 0;
        base = 0;
        loop = requestAnimationFrame(run);
      } else cancelAnimationFrame(loop);
      pause = !pause;
    };
    loop = requestAnimationFrame(run);
  }
})();
