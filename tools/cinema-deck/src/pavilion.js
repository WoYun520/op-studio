// Architectural study from the v2 monograph.
function building(wire) {
  const point = (x, y, z) => [335 + x * 0.82 - y * 0.69, 361 + x * 0.29 + y * 0.35 - z];
  function face(pts, c, b = '#d3dae2', d = 1) {
    let p = pts.flatMap((a) => point(...a));
    poly(p, wire ? '#fff' : c, wire ? '#b2bdcb' : b, wire ? 1.45 : d);
  }
  function box3(x, y, z, w, h, d, left, right, top) {
    face(
      [
        [x, y + h, z],
        [x + w, y + h, z],
        [x + w, y + h, z + d],
        [x, y + h, z + d],
      ],
      left,
    );
    face(
      [
        [x + w, y, z],
        [x + w, y + h, z],
        [x + w, y + h, z + d],
        [x + w, y, z + d],
      ],
      right,
    );
    face(
      [
        [x, y, z + d],
        [x + w, y, z + d],
        [x + w, y + h, z + d],
        [x, y + h, z + d],
      ],
      top,
    );
  }
  function concrete(x, y, z, w, h, d) {
    box3(
      x,
      y,
      z,
      w,
      h,
      d,
      grad(0, 0, 540, 400, white, porcelain, '#d8dee6'),
      grad(330, 0, 720, 450, '#e5ebf2', '#a5b0be'),
      white,
    );
  }
  if (!wire)
    shadow(18, 43, 42, 0.24, () =>
      face(
        [
          [0, 0, 0],
          [530, 0, 0],
          [530, 386, 0],
          [0, 386, 0],
        ],
        '#d3d9e1',
      ),
    );
  concrete(0, 0, 0, 530, 386, 19);
  for (let j = 0; j < 5; j++) concrete(110, 373 - j * 12, 18 + j * 5, 210, 12, 5);
  for (let j = 0; j < 2; j++) {
    let z = 43 + j * 141;
    concrete(45, 18, z - 10, 444, 308, 10);
    box3(
      80,
      56,
      z,
      372,
      221,
      113,
      grad(0, 270, 380, 450, '#647489', ink),
      grad(465, 230, 571, 377, '#48515e', '#111821'),
      mist,
    );
    for (let i = 0; i < 12; i++) {
      let x = 83 + i * 30.6;
      face(
        [
          [x, 278, z + 3],
          [x + 28, 278, z + 3],
          [x + 28, 278, z + 111],
          [x, 278, z + 111],
        ],
        grad(
          ...point(x, 277, z + 108),
          ...point(x, 277, z + 1),
          '#242e3c',
          i % 3 === 1 ? '#b1bac5' : '#55616f',
          '#18212e',
        ),
        null,
      );
    }
    for (let i = 0; i < 14; i++) {
      let x = 84 + i * 28;
      if ((i > 6 && i < 11 && !j) || (j && i < 5)) continue;
      box3(x, 282, z, 6, 39, 121, white, '#919daa', white);
    }
    for (let i = 0; i < 16; i++) {
      let y = 31 + i * 17;
      box3(450, y, z, 31, 5, 119, grad(539, 233, 656, 420, '#c9d2dc', '#6b7788'), '#f5f6f8', white);
    }
    concrete(55, 46, z, 21, 274, 122);
    concrete(25, 8, z + 117, 479, 340, 20);
  }
  concrete(64, 39, 321, 405, 271, 8);
  concrete(170, 76, 329, 228, 117, 18);
  for (let j = 0; j < 11; j++) concrete(180 + j * 19.5, 87, 347, 7, 93, 8);
}
function drawing(wire) {
  rect(0, 0, W, H, white);
  let x = 1050,
    y = 168,
    w = 720,
    h = 705;
  for (let n of [x, x + 210, x + 519, x + w]) line(n, y - 72, n, y + h + 94, '#e2e7ef');
  for (let n of [y, y + 80, y + 548, y + h]) line(x - 84, n, x + w + 68, n, wire ? silver : '#d6dee8');
  if (!wire) solid(x, y, w, h, 12, 5, white, 1.25);
  outline(x, y, w, h, wire ? edge : silver, 1.3);
  for (let tx of [x, x + w]) for (let ty of [y, y + h]) cross(tx, ty, 11, stone, 1.25);
  let c = wire ? '#b4bfcc' : ink;
  for (let i = 0; i < 4; i++) outline(x + 34 + 42 * i, y + 30, 24, 24, c, 1.4);
  ticks(x + w - 215, y + 52, 176, 8.5, 22, c, -1);
  line(x, y + 79, x + w, y + 79, edge);
  if (wire) xy(x + 13, y + 87, () => building(true), 0.87);
  else ctx.drawImage(model, x + 13, y + 87, 696, 583);
  ticks(x + 37, y + h - 31, 107, 8.5, 23, c, -1);
  ticks(x + 430, y + h - 31, 255, 8.5, 23, c, -1);
  if (!wire) {
    xy(1138, 589, () => {
      solid(0, 0, 60, 151, 4, 5, white, 0.52);
      for (let i = 0; i < 3; i++) {
        let yy = 29 + i * 45;
        rect(18, yy - 12, 26, 25, [porcelain, silver, ink][i], 2);
      }
    });
  }
}
