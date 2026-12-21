// A fictional waterfront district in a fixed 840 by 660 coordinate space.
const ink = '#112E45',
  blue = '#205BE3',
  coral = '#F36945',
  paper = '#F8F6F0';
const stops = [
  [118, 485],
  [260, 182],
  [699, 176],
  [505, 375],
];
const routes = [
  [
    [118, 485],
    [118, 396],
    [179, 396],
    [179, 265],
    [260, 265],
    [260, 182],
  ],
  [
    [260, 182],
    [260, 123],
    [436, 123],
    [436, 176],
    [699, 176],
  ],
  [
    [699, 176],
    [699, 253],
    [590, 253],
    [590, 375],
    [505, 375],
  ],
  [
    [260, 182],
    [260, 265],
    [436, 265],
    [436, 375],
    [505, 375],
  ],
];
function box(c, x, y, w, h, r, color) {
  c.beginPath();
  c.roundRect(x, y, w, h, r);
  c.fillStyle = color;
  c.fill();
}
function dot(c, x, y, r, color) {
  c.beginPath();
  c.arc(x, y, r, 0, Math.PI * 2);
  c.fillStyle = color;
  c.fill();
}
function line(c, points, color, width) {
  c.strokeStyle = color;
  c.lineWidth = width;
  c.lineJoin = 'round';
  c.lineCap = 'round';
  c.beginPath();
  points.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
  c.stroke();
}
function print(c, text, x, y, size, weight, color, limit, align = 'left', mono = false) {
  c.font = weight + ' ' + size + 'px ' + (mono ? 'monospace' : 'sans-serif');
  const length = c.measureText(text).width;
  if (length > limit)
    c.font =
      weight +
      ' ' +
      Math.floor((size * limit) / length) +
      'px ' +
      (mono ? 'monospace' : 'sans-serif');
  c.textAlign = align;
  c.fillStyle = color;
  c.fillText(text, x, y);
}
function drawCity() {
  const city = document.createElement('canvas');
  city.width = 1680;
  city.height = 1320;
  const c = city.getContext('2d');
  c.scale(2, 2);
  box(c, 0, 0, 840, 660, 0, '#B4D9EC');
  for (let i = 0; i < 38; i++) {
    const x = (i * 317) % 860,
      y = 370 + ((i * 137) % 289);
    line(
      c,
      [
        [x, y],
        [x + 10, y - 3],
        [x + 20, y],
      ],
      '#D1E7F2',
      2,
    );
  }
  const coast = new Path2D(
    'M0 0 H840 V311 L747 340 L714 410 L610 436 L548 471 L434 461 L317 535 L217 517 L180 593 L0 626Z',
  );
  c.strokeStyle = '#E3F2F8';
  c.lineWidth = 15;
  c.stroke(coast);
  c.fillStyle = '#FDFCF8';
  c.fill(coast);
  c.save();
  c.clip(coast);
  const xs = [-5, 54, 118, 179, 260, 344, 436, 502, 590, 699, 756, 846];
  const ys = [-7, 49, 123, 182, 265, 328, 396, 485, 542, 607, 691];
  for (let i = 1; i < xs.length; i++)
    for (let j = 1; j < ys.length; j++) {
      const x = xs[i - 1] + 5,
        y = ys[j - 1] + 5,
        w = xs[i] - x - 5,
        h = ys[j] - y - 5;
      const fill = ['#E9E6DC', '#F0EDE5', '#E7E5DE', '#EFECE5'][(i * 29 + j * 13) % 4];
      box(c, x, y, w, h, 4, fill);
      if (w > 50 && h > 42) box(c, x + 8, y + 9, w * 0.48, h * 0.44, 2, '#DFDED6');
    }
  for (const [x, y, w, h] of [
    [60, 56, 109, 58],
    [352, 190, 74, 127],
    [600, 51, 90, 111],
    [191, 404, 140, 74],
    [19, 334, 84, 55],
  ]) {
    box(c, x, y, w, h, 8, '#B6CFBE');
    line(
      c,
      [
        [x, y + h * 0.8],
        [x + w * 0.42, y + h * 0.3],
        [x + w, y + h * 0.52],
      ],
      '#EDF2E9',
      5,
    );
    for (let i = 0; i < 9; i++)
      dot(c, x + 9 + ((37 * i) % (w - 19)), y + 9 + ((13 * i) % (h - 19)), 5, '#91B8A3');
  }
  for (const [path, width] of [
    [
      [
        [0, 396],
        [312, 396],
        [436, 375],
        [590, 375],
        [590, 253],
        [840, 253],
      ],
      18,
    ],
    [
      [
        [117, -10],
        [118, 530],
        [20, 660],
      ],
      14,
    ],
    [
      [
        [0, 265],
        [436, 265],
        [436, 176],
        [840, 176],
      ],
      14,
    ],
    [
      [
        [701, -10],
        [699, 255],
        [626, 439],
      ],
      13,
    ],
    [
      [
        [0, 536],
        [200, 489],
        [318, 511],
        [434, 440],
        [554, 450],
        [707, 386],
        [840, 290],
      ],
      18,
    ],
  ])
    line(c, path, 'white', width);
  c.restore();
  for (const [x, y, l] of [
    [70, 592, 60],
    [129, 573, 54],
    [314, 521, 62],
    [392, 481, 48],
    [616, 419, 61],
  ]) {
    box(c, x, y, 13, l, 1, '#FAF8F2');
  }
  print(c, 'WEST END', 102, 316, 14, 700, '#8B969A', 116);
  print(c, 'CENTRAL PARK', 338, 350, 14, 700, '#789285', 134);
  print(c, 'H A R B O R', 534, 561, 25, 600, '#5388AA', 230, 'center');
  line(
    c,
    [
      [610, 620],
      [675, 561],
      [730, 550],
      [821, 449],
    ],
    '#DCEEF5',
    2,
  );
  return city;
}

function travel(points, fraction) {
  const segments = points
    .slice(1)
    .map(([x, y], i) => Math.hypot(x - points[i][0], y - points[i][1]));
  let distance = fraction * segments.reduce((a, b) => a + b, 0);
  const visible = [points[0]];
  for (let i = 0; i < segments.length; i++) {
    const d = segments[i];
    if (d === 0) continue;
    visible.push(points[i].map((n, j) => n + (points[i + 1][j] - n) * Math.min(1, distance / d)));
    if (distance <= d) break;
    distance -= d;
  }
  return visible;
}

function district(c, city, state) {
  c.drawImage(city, 0, 0, 840, 660);
  const { order, progress, reveal, tap } = state;
  const path =
    order[2] === 3
      ? [...routes[0], ...routes[3], ...routes[2].slice().reverse()]
      : [...routes[0], ...routes[1], ...(order.length === 4 ? routes[2] : [])];
  const visible = travel(path, progress);
  line(c, visible, '#FFF', 19);
  line(c, visible, blue, 10);
  if (reveal) {
    const [x, y] = stops[3];
    dot(c, x, y, 53 + 8 * Math.sin(6 * reveal), '#F369453A');
    dot(c, x, y, 30, coral);
    line(
      c,
      [
        [x - 11, y],
        [x + 11, y],
      ],
      'white',
      4,
    );
    line(
      c,
      [
        [x, y - 11],
        [x, y + 11],
      ],
      'white',
      4,
    );
  }
  order.forEach((stop, i) => {
    const [x, y] = stops[stop];
    dot(c, x, y, 27, '#FFFFFF');
    dot(c, x, y, 22, i === 0 ? ink : blue);
    print(c, String(i + 1), x, y + 8, 23, 700, 'white', 32, 'center');
  });
  if (progress < 1) {
    const [x, y] = visible.at(-1);
    dot(c, x, y, 14, 'white');
    dot(c, x, y, 10, coral);
  }
  if (tap) cursor(c, 505 + tap.dx, 375 + tap.dy, tap.press);
}
