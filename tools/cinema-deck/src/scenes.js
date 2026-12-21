// Each view paints a complete frame, independent of prior seeks or live input.
// Static glyphs should not change with the browser's glyph-cache warmup.
// Keep a bounded atlas for offline seeks, separate from live resizes.
const headlines = new Map();
function typeset(...args) {
  if (!head) return paintHeadline(...args);
  const key = JSON.stringify(args);
  if (!headlines.has(key)) {
    if (headlines.size >= 12) headlines.delete(headlines.keys().next().value);
    headlines.set(key, cast(W, H, () => paintHeadline(...args)));
  }
  ctx.drawImage(headlines.get(key), 0, 0);
}
function paintHeadline(text, x, y, limit, size, align = 'left') {
  const lines = text.split('\n');
  const spacing = size > 500 ? 0.008 : -0.04;
  label(null, 0, 0, size, 620, ink, spacing);
  const width = max(...lines.map((s) => ctx.measureText(s).width));
  const fitted = min(size, (size * limit) / width);
  lines.forEach((s, i) =>
    label(s, x, y + fitted * 0.95 * (i - (lines.length - 1) / 2), fitted, 620, ink, spacing, align),
  );
}
function paintScene(dest, state, pointer) {
  const { scene, local, progress: p } = state;
  const { title, caption, view } = deck.scenes[scene];
  const t = local / 60,
    q = move(p, 0.5, 0.92);
  studio(t);
  const lens = (x, y, w, h, angle = -0.17, depth = 110) => {
    if (pointer) {
      x = pointer.x;
      y = pointer.y;
    }
    finish(dest, [x, y, w, h, angle, depth, 20, [-0.31, -0.18], t]);
  };
  if (view === 'pavilion') ctx.drawImage(blueprint, 940, 0, 980, H, 940, 0, 980, H);
  mono(deck.title.toUpperCase(), 100, 94, 23);
  mono(pad(scene + 1) + ' / ' + pad(deck.scenes.length), 1816, 94, 23, stone, 'right');
  if (view === 'pavilion' || view === 'louvres') {
    rect(102, 275, 78, 9, red);
    typeset(title, 95, 530, 800, 168);
    fade(move(p, 0.5, 0.675), () => label(caption, 102, 827, 38, 470, stone, -0.025));
    if (view === 'pavilion') {
      bind(C);
      draw(copy, {}, upload(paintTex, paint));
      ctx.drawImage(rendered, 955, 0, 965, H, 955, 0, 965, H);
      slab(
        dest,
        C,
        upload(paintTex, paint),
        pointer?.x ?? mix(2340, 1410, q),
        pointer?.y ?? 540,
        645,
        647,
        -0.16 + 0.047 * sin(t),
        131,
        24,
        [-0.37, -0.31],
        t,
      );
    } else {
      for (let i = 0; i < 8; i++) {
        const phase = move(p, 0.48 + i * 0.015, 0.87 + i * 0.015);
        const x = 1060 + i * 81,
          y = 256 + 56 * cos(i * 0.59 + t * 0.63);
        xy(
          x,
          y,
          () => {
            solid(
              0,
              0,
              72,
              575,
              10 + 14 * phase,
              2,
              grad(0, 0, 72, 3, porcelain, white),
              0.3 + 1.46 * phase,
            );
          },
          1,
          -0.13 * phase,
        );
      }
      send(dest);
    }
  } else if (view === 'index' || view === 'type') {
    const type = view === 'type';
    const baseline = type ? 764 : 739;
    line(125, baseline, 1795, baseline, edge, 1.4);
    ticks(124, baseline, 1670, 10, 19, edge);
    typeset(title, 960, baseline, 1510, type ? 752 : 682, 'center');
    rect(124, baseline - 4, 74, 8, red);
    label(caption, 960, 956, 39, 470, stone, -0.024, 'center');
    lens(
      mix(type ? 459 : 1438, type ? 1201 : 755, q),
      490 + 10 * sin(t),
      type ? 503 : 426,
      602,
      type ? 0.19 : -0.22,
    );
  } else if (view === 'ruler') {
    typeset(title, 106, 360, 1680, 156);
    const x = mix(493, 1320, q);
    solid(126, 525, 1668, 127, 11, 6);
    brushed(128, 526, 1664, 123);
    ticks(160, 527, 1600, 10, 45, ink);
    for (let i = 0; i <= 16; i++) mono(String(i), 160 + i * 100, 615, 25, ink, 'center');
    solid(x - 78, 490, 156, 205, 11, 6, white);
    brushed(x - 74, 504, 148, 162);
    rect(x - 3, 475, 6, 249, red);
    label(caption, 114, 898, 40, 460, stone);
    send(dest);
  } else {
    typeset(title, 960, 606, 1620, 206, 'center');
    fade(move(p, 0.5, 0.72), () => label(caption, 960, 965, 39, 470, stone, -0.025, 'center'));
    rect(927, 257, 66, 8, red);
    lens(
      mix(-610, 960, move(p, 0.15, 0.91)),
      534 + sin(t) * 6,
      1680,
      420,
      1.1 - 1.06 * move(p, 0.24, 0.96),
    );
  }
}

function render(state, pointer = null) {
  const scene = deck.scenes[state.scene];
  paintScene(B, state, pointer);
  let source = B;
  if (state.local < scene.cut) {
    paintScene(A, deck.position(scene.start - 1), null);
    const focus = scene.transition === 'daylight-focus';
    if (focus)
      for (const slot of [A, B]) {
        gl.bindTexture(gl.TEXTURE_2D, slot.tex);
        gl.generateMipmap(gl.TEXTURE_2D);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      }
    const P = move(state.local, 0, scene.cut);
    bind(C);
    draw(
      transitions[scene.transition],
      {
        T: state.local / 60,
        P,
        center: [mix(-440, 2360, P), 540],
        radii: [195, 800],
        tilt: 0.176,
        height: 146,
        bevel: 29,
        shear: [-0.33, -0.13],
        reveal: 0,
      },
      A,
      B,
    );
    if (focus)
      for (const slot of [A, B]) {
        gl.bindTexture(gl.TEXTURE_2D, slot.tex);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      }
    source = C;
  }
  bind(null);
  draw(output, {}, source);
  if (head && (gl.getError() !== gl.NO_ERROR || gl.isContextLost()))
    throw Error('WebGL sampling failed at ' + state.frame);
}
