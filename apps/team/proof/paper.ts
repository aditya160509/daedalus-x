/** The blueprint, the pencil line and the gold: one picture, drawn by the graphics card. */
const VERT = `#version 300 es
in vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`;
const FRAG = `#version 300 es
precision highp float; precision highp sampler2D;
uniform vec2 size; uniform float ratio, now, graph, pour, wind, lamp, hard; uniform vec4 box; uniform sampler2D lines; uniform vec2 far;
out vec4 o;
float h1(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p){ float s = 0., a = .5; for (int i = 0; i < 4; i++) { s += a * n2(p); p = p * 2.03 + 7.1; a *= .5; } return s; }
float rule(float x, float w){ float d = abs(fract(x - .5) - .5) / fwidth(x); return 1. - smoothstep(w - .5, w + .5, d); }
/* lines: r gold height, g when the gold arrives (s), b pencil height (below 0: nothing) */
vec4 at(float u){ float x = clamp(u, 0., 1.) * 511.; int i = int(min(floor(x), 510.)); return mix(texelFetch(lines, ivec2(i, 0), 0), texelFetch(lines, ivec2(i + 1, 0), 0), x - float(i)); }
vec3 room(vec3 d){ /* what the gold sees: a dark hall with warm windows */
  vec3 c = mix(vec3(.030, .018, .010), vec3(.10, .055, .025), smoothstep(-.7, .9, d.y));
  c += vec3(5.2, 4.0, 2.7) * smoothstep(.30, .08, abs(d.y - .66 - .10 * sin(d.x * 2.))) * smoothstep(1.1, .3, abs(d.x + .1));
  c += vec3(.95, .50, .20) * smoothstep(.55, .0, abs(d.y + .30));
  c += vec3(.22, .42, .75) * smoothstep(.22, .0, abs(d.y + .86));
  return c; }
vec3 film(vec3 x){ x *= .92; return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
void main(){
  vec2 px = vec2(gl_FragCoord.x, size.y - gl_FragCoord.y) / ratio, S = size / ratio; float m = min(S.x, S.y);
  vec2 q = px; float w = wind * exp(-wind * 2.6); q.y += w * 26. * sin(px.x * .021 - wind * 13.) * smoothstep(0., .5, px.y / S.y); q.x += w * 11. * sin(px.y * .03 + wind * 9.);
  /* paper under one lamp, light through a window */
  float fibre = fbm(q * .55) * .55 + fbm(q * vec2(.06, .9)) * .25 + fbm(q * .012) * .5;
  vec3 c = mix(vec3(.0042, .0150, .0420), vec3(.0078, .0290, .0740), fibre);
  float fine = max(rule(q.x / 14., .5), rule(q.y / 14., .5)), wide = max(rule(q.x / 70., .6), rule(q.y / 70., .6));
  c += vec3(.16, .30, .46) * (fine * .020 + wide * .050) * (.6 + .8 * n2(q * .3));
  vec2 l = (px - S * vec2(.30, .22)) / max(m, 420.);
  float pool = exp(-dot(l, l) * .62); vec2 g = vec2(px.x + px.y * .42, px.y - px.x * .16) / max(m, 420.);
  float pane = smoothstep(.0, .03, abs(fract(g.x * 1.5 + .18) - .5) - .035) * smoothstep(.0, .03, abs(fract(g.y * 1.7 + .3) - .5) - .035);
  float light = .16 + lamp * pow(pool, 1.5) * (1.05 + 1.25 * pane);
  c *= light;
  vec2 b0 = box.xy, b1 = box.zw; float u = (px.x - b0.x) / (b1.x - b0.x);
  /* the frame of the drawing */
  float base = 1. - smoothstep(.6, 1.5, abs(px.y - b1.y)), in_ = step(0., u) * step(u, 1.);
  float tick = in_ * (1. - smoothstep(.5, 1.3, abs(fract(u * 20. + .5) - .5) * (b1.x - b0.x) / 20.)) * step(b1.y, px.y) * step(px.y, b1.y + (abs(fract(u * 4. + .5) - .5) < .02 ? 13. : 6.));
  float stand = in_ * (1. - smoothstep(.4, 1.1, abs(fract(u * 4. + .5) - .5) * (b1.x - b0.x) / 4.)) * step(b0.y, px.y) * step(px.y, b1.y) * step(.5, fract(px.y / 9.)) * .35;
  c += vec3(.42, .62, .84) * graph * (max(base * in_, tick) + stand) * (.55 + .5 * n2(q * .8)) * (.35 + light * .5);
  /* the nearest place on both lines */
  float du = 1. / (b1.x - b0.x), high = b1.y - b0.y, dp = 1e4, dg = 1e4, ug = u; vec2 tg = vec2(1, 0); vec2 off = vec2(0);
  if (px.y > b0.y - 90. && px.y < b1.y + 90.) {
    float u0 = clamp(u - 22. * du, 0., 1.), uw = (clamp(u + 22. * du, 0., 1.) - u0) / 14.; vec4 a = at(u0); vec2 was = vec2(b0.x + u0 / du, b1.y - a.r * high), wasp = vec2(was.x, b1.y - a.b * high); float wb = a.b;
    for (int i = 1; i <= 14; i++) { float uu = u0 + float(i) * uw; a = at(uu); vec2 is = vec2(b0.x + uu / du, b1.y - a.r * high), isp = vec2(is.x, b1.y - a.b * high);
      vec2 w = is - was, r = px - was; float k = clamp(dot(r, w) / max(dot(w, w), 1e-5), 0., 1.); r -= w * k; float d = length(r); if (d < dg) { dg = d; ug = uu - uw * (1. - k); off = r; }
      if (a.b > -.001 && wb > -.001) { w = isp - wasp; r = px - wasp; r -= w * clamp(dot(r, w) / max(dot(w, w), 1e-5), 0., 1.); dp = min(dp, length(r)); }
      was = is; wasp = isp; wb = a.b; } }
  float chalk = (1. - smoothstep(.9, 2.2, dp)) * (.45 + .75 * n2(px * 1.1));
  c += vec3(.74, .86, 1.) * chalk * .8;
  /* gold: thickness, heat and waves all follow from how long ago it came by */
  float age = pour - at(ug).g, calm = mix(1., .25, hard);
  float e = .004, sl = (at(ug + e).r - at(ug - e).r) * high / ((min(ug + e, 1.) - max(ug - e, 0.)) / du); tg = normalize(vec2(1., -sl)); vec2 nn = vec2(-tg.y, tg.x);
  float side = dot(off, nn), lead = dot(off, tg);
  float R = clamp(m * .0215, 8., 15.), finger = fbm(vec2(ug * 46., side * .11 + 3.)) - .45;
  age += finger * .24; float body = smoothstep(.0, .34, age);
  float r = R * (body * (1. + .55 * exp(-pow((age - .42) * 2.6, 2.))) + .13 * sin(ug * 23. - now * 1.3 * calm) * calm * body + .30 * (n2(vec2(ug * 17., now * .22 * calm)) - .5));
  float cover = smoothstep(.7, -.7, dg - r) * step(.001, body);
  float nearest = exp(-max(dg - r, 0.) / (m * .030)) * body, hotnow = exp(-max(age, 0.) * 1.15) * (1. - hard);
  c += vec3(1., .42, .10) * nearest * (.60 * hotnow + .016) * 1.1;                       /* its light on the paper */
  vec2 front = far; float fd = length(px - front); c += vec3(1., .46, .13) * (exp(-fd / (m * .045)) * .7 + exp(-fd / (m * .19)) * .13) * (1. - hard) * step(0., front.x);
  vec2 sh = off - vec2(3., 5.); float shade = step(dg, 200.) * smoothstep(r + 11., r - 3., length(sh)) * body * (1. - cover); c *= 1. - .62 * shade * (1. - hotnow);
  if (cover > 0.) {
    float t = clamp(side / max(r, .01), -1., 1.), up = sqrt(max(1. - t * t, .0));
    vec2 wv = vec2(n2(px * .034 + vec2(now * .35, 0.) * calm) - .5, n2(px * .034 + vec2(9., now * .3) * calm) - .5) * (.62 * calm + .22);
    vec3 N = normalize(vec3(nn * t + wv, up * .9 + .12)); N.y = -N.y;
    vec3 V = normalize(vec3((px - S * .5) / S.y * .5 * vec2(-1., 1.), 1.)), Rf = reflect(-V, N);
    float F = pow(1. - max(dot(N, V), 0.), 5.); vec3 au = mix(vec3(1., .66, .23), vec3(1., .93, .78), F);
    vec3 mirror = room(Rf) * au, skin = vec3(.86, .50, .16) * (.16 + .62 * max(dot(N, normalize(vec3(-.4, .75, .5))), 0.) + .12 * up);
    vec3 metal = mix(mirror, skin, .30) * (.55 + .45 * light);
    float heat = 1. - smoothstep(.0, 3.8, age), white = 1. - smoothstep(.10, .52, age); float crust = fbm(px * .075 - vec2(now * .6, 0.));
    vec3 fire = mix(vec3(.52, .062, .004), vec3(1.55, .36, .028), smoothstep(.34, .80, crust + white + .22 * up)) + vec3(3.4, 2.1, .8) * white;
    metal = mix(metal, fire, pow(heat, .8) * (1. - hard) * (.72 + .28 * up));
    c = mix(c, metal, cover);
  }
  vec2 v = (px / S - .5) * vec2(1., .92); c *= 1. - smoothstep(.10, .50, dot(v, v)) * .90;
  c = film(c * 1.35); c = pow(c, vec3(1. / 2.2)); c += (h1(gl_FragCoord.xy + fract(now) * 61.) - .5) * .022;
  o = vec4(c, 1.);
}`;
export class Paper {
  readonly gl: WebGL2RenderingContext; private at: Record<string, WebGLUniformLocation | null> = {}; private list = new Float32Array(512 * 4);
  ratio = 1; sharp = 1; dirty = true;
  constructor(readonly canvas: HTMLCanvasElement) {
    const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, powerPreference: "high-performance" }); if (!gl) throw new Error("no WebGL 2");
    this.gl = gl; const made = gl.createProgram()!;
    for (const [kind, text] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]] as const) { const s = gl.createShader(kind)!; gl.shaderSource(s, text); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)!); gl.attachShader(made, s); }
    gl.linkProgram(made); if (!gl.getProgramParameter(made, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(made)!); gl.useProgram(made);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const p = gl.getAttribLocation(made, "p"); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);
    for (const n of ["size", "ratio", "now", "graph", "pour", "wind", "lamp", "hard", "box", "lines", "far"]) this.at[n] = gl.getUniformLocation(made, n);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    for (let i = 0; i < 512; i++) this.list[i * 4 + 2] = -1;
  }
  gold(f: (u: number) => [number, number]) { for (let i = 0; i < 512; i++) [this.list[i * 4], this.list[i * 4 + 1]] = f(i / 511); this.dirty = true; }
  pencil(f: ArrayLike<number>) { for (let i = 0; i < 512; i++) this.list[i * 4 + 2] = f[i]; this.dirty = true; }
  draw(s: { now: number; graph: number; pour: number; wind: number; lamp: number; hard: number; box: [number, number, number, number]; far: [number, number] }) {
    const { gl, canvas, at } = this, d = Math.min(devicePixelRatio || 1, 2) * this.sharp, w = Math.round(innerWidth * d), h = Math.round(innerHeight * d); this.ratio = w / innerWidth;
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); }
    if (this.dirty) { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 512, 1, 0, gl.RGBA, gl.FLOAT, this.list); this.dirty = false; }
    gl.uniform2f(at.size, w, h); gl.uniform1f(at.ratio, this.ratio); for (const k of ["now", "graph", "pour", "wind", "lamp", "hard"] as const) gl.uniform1f(at[k], s[k]); gl.uniform4f(at.box, ...s.box); gl.uniform2f(at.far, ...s.far); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
