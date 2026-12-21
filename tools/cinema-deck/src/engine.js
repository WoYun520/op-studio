const W = 1920,
  H = 1080,
  tau = Math.PI * 2,
  { sin, cos, exp, abs, sqrt, pow, min, max, floor, round, PI } = Math;
const clamp = (x, a = 0, b = 1) => min(b, max(a, x)),
  mix = (a, b, q) => a + (b - a) * q;
function ease(x) {
  x = clamp(x);
  return x * x * x * (10 + x * (-15 + 6 * x));
}
const move = (t, a, b) => ease((t - a) / (b - a)),
  pad = (x, n = 2) => String(x).padStart(n, '0');
const head = new URLSearchParams(location.search).has('headless'),
  stage = document.querySelector('canvas');
const gl = stage.getContext('webgl2', {
  antialias: false,
  alpha: false,
  premultipliedAlpha: false,
  preserveDrawingBuffer: head,
  powerPreference: 'high-performance',
});
if (!gl) {
  let m = document.querySelector('#problem');
  m.hidden = false;
  m.textContent = '请在启用硬件加速的 WebGL2 浏览器中打开';
  throw Error('WebGL2 required');
}
gl.disable(gl.DITHER);
let ratio = 1,
  A,
  B,
  C,
  ctx,
  paint,
  paintTex;
const VS = `#version 300 es
out vec2 uv;
void main(){uv=vec2(gl_VertexID<<1&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0.,1.);}`;
const common = `#version 300 es
precision highp float;
in vec2 uv;
out vec4 frag;
uniform sampler2D tA,tB;
uniform float T,P,K,L;
uniform vec2 pt;
const vec2 screen=vec2(1920.,1080.);
const float pi=3.14159265;
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
float hash(vec2 p){vec3 v=fract(vec3(p.xyx)*vec3(.1031,.103,.0973));v+=dot(v,v.yzx+33.33);return fract((v.x+v.y)*v.z);}
float box(vec2 p,vec2 size,float r){vec2 q=abs(p)-size+r;return length(max(q,0.))+min(max(q.x,q.y),0.)-r;}
float beam(float x,float w){return exp(-sq(x/w));}
vec3 color(sampler2D s,vec2 p){return texture(s,p).rgb;}
vec3 dispersion(sampler2D s,vec2 p,vec2 d){return vec3(texture(s,p+d).r,texture(s,p).g,texture(s,p-d).b);}
`;
function program(fs, vs = VS) {
  let pg = gl.createProgram();
  for (let [type, str] of [
    [gl.VERTEX_SHADER, vs],
    [gl.FRAGMENT_SHADER, common + fs],
  ]) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, str);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS))
      throw Error(gl.getShaderInfoLog(sh) + '\n' + str);
    gl.attachShader(pg, sh);
    gl.deleteShader(sh);
  }
  gl.linkProgram(pg);
  if (!gl.getProgramParameter(pg, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(pg));
  return { pg, loc: {} };
}
function begin(s, props = {}, a, b) {
  gl.useProgram(s.pg);
  const at = (n) => s.loc[n] ?? (s.loc[n] = gl.getUniformLocation(s.pg, n));
  for (let [k, v] of Object.entries(props)) {
    const u = at(k);
    if (u == null) continue;
    if (typeof v === 'number') gl.uniform1f(u, v);
    else gl['uniform' + v.length + 'fv'](u, v);
  }
  for (let [i, x] of [a, b].entries())
    if (x) {
      gl.activeTexture(gl.TEXTURE0 + i);
      gl.bindTexture(gl.TEXTURE_2D, x.tex || x);
      gl.uniform1i(at(i ? 'tB' : 'tA'), i);
    }
}
function draw(s, props, a, b) {
  begin(s, props, a, b);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}
function makeTex(src) {
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  for (let param of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T])
    gl.texParameteri(gl.TEXTURE_2D, param, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  if (src) upload(tex, src);
  return tex;
}
function upload(tex, src) {
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
  return tex;
}
function target(w, h) {
  const tex = makeTex(),
    fbo = gl.createFramebuffer();
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
  gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
    throw Error('Incomplete WebGL target');
  return { tex, fbo, w, h };
}
function bind(dest) {
  gl.bindFramebuffer(gl.FRAMEBUFFER, dest?.fbo || null);
  gl.viewport(0, 0, dest?.w || stage.width, dest?.h || stage.height);
  gl.disable(gl.BLEND);
  gl.disable(gl.DEPTH_TEST);
}

const copy = program('void main(){frag=texture(tA,uv);}'),
  output = program('void main(){frag=texture(tA,vec2(uv.x,1.-uv.y));}');
function canvas(w, h) {
  let c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return c;
}
function size() {
  let r = head
    ? 1
    : clamp(Math.ceil(min(innerWidth / W, innerHeight / H) * devicePixelRatio * 4) / 4, 0.75, 1.5);
  if (A && ratio === r) return;
  ratio = r;
  stage.width = r * W;
  stage.height = r * H;
  for (let t of [A, B, C])
    if (t) {
      gl.deleteFramebuffer(t.fbo);
      gl.deleteTexture(t.tex);
    }
  A = target(stage.width, stage.height);
  B = target(stage.width, stage.height);
  C = target(stage.width, stage.height);
  paint = canvas(stage.width, stage.height);
  ctx = paint.getContext('2d', { willReadFrequently: head });
  ctx.scale(r, r);
  paintTex ??= makeTex();
}
function layer(bg) {
  ctx.clearRect(0, 0, W, H);
  if (bg) rect(0, 0, W, H, bg);
}
