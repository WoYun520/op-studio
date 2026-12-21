const ink = '#0B0D10',
  stone = '#5B6472',
  porcelain = '#F5F6F8',
  edge = '#B9C2CE',
  mist = '#ECEFF3',
  silver = '#DDE2E8',
  white = '#fff',
  red = '#D9381E';
function save(fn) {
  ctx.save();
  fn();
  ctx.restore();
}
function xy(x, y, fn, s = 1, rot = 0) {
  save(() => {
    ctx.translate(x, y);
    ctx.scale(s, s);
    if (rot) ctx.rotate(rot);
    fn();
  });
}
function fade(a, fn) {
  if (a > 0)
    save(() => {
      ctx.globalAlpha *= clamp(a);
      fn();
    });
}
function grad(x, y, u, v, ...colors) {
  let g = ctx.createLinearGradient(x, y, u, v);
  colors.forEach((c, i) =>
    Array.isArray(c) ? g.addColorStop(...c) : g.addColorStop(i / (colors.length - 1), c),
  );
  return g;
}
function rect(x, y, w, h, c, r = 0) {
  ctx.fillStyle = c;
  if (!r) ctx.fillRect(x, y, w, h);
  else {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
    ctx.fill();
  }
}
function outline(x, y, w, h, c = ink, d = 1, r = 0) {
  ctx.strokeStyle = c;
  ctx.lineWidth = d;
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  ctx.stroke();
}

function poly(pts, c, stroke, width = 1) {
  ctx.beginPath();
  for (let i = 0; i < pts.length; i += 2) ctx.lineTo(pts[i], pts[i + 1]);
  if (c) {
    ctx.closePath();
    ctx.fillStyle = c;
    ctx.fill();
  }
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = width;
    ctx.stroke();
  }
}
function line(x, y, u, v, c = ink, w = 1) {
  poly([x, y, u, v], null, c, w);
}
function cross(x, y, r, c = red, w = 1.6) {
  line(x - r, y, x + r, y, c, w);
  line(x, y - r, x, y + r, c, w);
}
function disk(x, y, r, c, stroke, d = 1) {
  ctx.beginPath();
  ctx.arc(x, y, r, 0, tau);
  if (c) {
    ctx.fillStyle = c;
    ctx.fill();
  }
  if (stroke) {
    ctx.lineWidth = d;
    ctx.strokeStyle = stroke;
    ctx.stroke();
  }
}
function label(
  str,
  x,
  y,
  sz,
  w = 500,
  c = ink,
  sp = -0.044,
  align = 'left',
  family = 'system-ui',
) {
  ctx.font = w + ' ' + sz + 'px ' + family + ', sans-serif';
  ctx.letterSpacing = sz * sp + 'px';
  ctx.textAlign = align;
  ctx.fillStyle = c;
  if (str !== null) ctx.fillText(str, x, y);
  return ctx.measureText(str ?? '').width;
}
function mono(str, x, y, sz = 22, c = stone, align = 'left') {
  return label(str, x, y, sz, 400, c, -0.01, align, 'ui-monospace, monospace');
}
function shadow(dx, dy, b, s, fn) {
  save(() => {
    ctx.shadowColor = 'rgba(46,63,82,' + s + ')';
    ctx.shadowOffsetX = dx * ratio;
    ctx.shadowOffsetY = dy * ratio;
    ctx.shadowBlur = b * ratio;
    fn();
  });
}
function solid(x, y, w, h, th = 12, r = 9, c = null, z = 1) {
  const underside = grad(x, y, x + w, y, silver, '#b6bfca', silver, '#aeb9c7');
  shadow(18 * z, 30 * z, 42 * z, 0.195, () => rect(x, y + th, w, h, underside, r));
  shadow(3 * z, 7 * z, 11 * z, 0.17, () => rect(x, y + th, w, h, underside, r));
  rect(x, y + th * 0.78, w, h, grad(x, y, x + w, y, '#e0e4ea', '#ccd2db', '#dce1e7', '#bac5d3'), r);
  rect(x, y + 3, w, h, edge, r);
  rect(x, y, w, h, c || grad(x, y, x + w, y + h, white, porcelain, '#eef1f5'), r);
  outline(x + 0.8, y + 0.8, w - 1.6, h - 1.6, '#ffffffeb', 1.6, r);
}
function cast(w, h, fn, s = 1) {
  let prev = ctx,
    img = canvas(round(w * s), round(h * s));
  ctx = img.getContext('2d', { willReadFrequently: head });
  ctx.scale(s, s);
  fn();
  ctx = prev;
  return img;
}
function ticks(x, y, len, step = 10, major = 25, c = stone, dir = 1) {
  ctx.beginPath();
  for (let i = 0; i <= len / step; i++) {
    let tx = x + step * i;
    ctx.moveTo(tx, y);
    ctx.lineTo(tx, y + dir * major * (i % 10 === 0 ? 1 : i % 5 === 0 ? 0.62 : 0.31));
  }
  ctx.strokeStyle = c;
  ctx.lineWidth = 1.2;
  ctx.stroke();
}
function brushed(x, y, w, h, vert = false) {
  rect(
    x,
    y,
    w,
    h,
    grad(
      x,
      y,
      x + (vert ? w : 0),
      y + (vert ? 0 : h),
      white,
      edge,
      silver,
      porcelain,
      '#c4ccd7',
      edge,
      white,
    ),
  );
  save(() => {
    ctx.globalAlpha *= 0.22;
    ctx.fillStyle = grain;
    ctx.translate(x, y);
    if (vert) ctx.rotate(PI / 2);
    ctx.fillRect(0, vert ? -w : 0, vert ? h : w, vert ? w : h);
  });
}
function studio(t, depth = 1) {
  layer(white);
  fade(depth, () => {
    const n = 55 * sin(t * 0.59);
    rect(
      0,
      0,
      W,
      H,
      grad(
        n,
        0,
        1710 + n,
        1020,
        '#f4f7fa',
        [0.102, '#fbfcfd'],
        [0.13, white],
        [0.77, white],
        [0.821, '#f8fafc'],
        [0.85, '#f3f6f9'],
        [0.865, white],
        [0.94, white],
        '#f5f7fa',
      ),
    );
  });
}
function send(dest) {
  bind(dest);
  draw(copy, {}, upload(paintTex, paint));
}
function finish(dest, opts) {
  slab(dest, upload(paintTex, paint), null, ...opts);
}
let grain, blueprint, rendered, model;
function prepare() {
  let g = cast(320, 256, () => {
    let seed = 3456;
    for (let j = 0; j < 256; j++)
      for (let i = 0; i < 10; i++) {
        seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
        rect(i * 32, j, 32, 1, 'rgba(37,56,78,' + (seed % 100) / 500 + ')');
      }
  });
  grain = ctx.createPattern(g, 'repeat');
  model = cast(800, 670, () => building(false), 1.8);
  blueprint = cast(W, H, () => drawing(true));
  rendered = cast(W, H, () => drawing(false));
}
