import words from "../content/words.json";

/**
 * A feather writes in gold. Each line is a picture that says *when* each spot is written and how thick the gold lies
 * there (`tools/write.py`). The light on it comes from that thickness; what is fresh is wet and brighter.
 */
const VERT = `#version 300 es
in vec2 p; out vec2 uv; uniform vec4 at; void main() { uv = p; vec2 q = at.xy + p * at.zw; gl_Position = vec4(q.x * 2.0 - 1.0, 1.0 - q.y * 2.0, 0.0, 1.0); }`;
const FRAG = `#version 300 es
precision highp float; in vec2 uv; out vec4 o; uniform sampler2D ink; uniform sampler2D thick; uniform vec2 px; uniform float now; uniform float fade; uniform vec2 sun; uniform float speed;
float deep(vec2 q) { return texture(thick, q).b; }
float when(vec2 q) { vec2 c = texture(ink, (floor(q / px) + 0.5) * px).rg; return (c.r * 255.0 * 256.0 + c.g * 255.0) / 65000.0; }
void main() {
  // The moment is stored in two bytes and must not be blended between spots: the nearest one counts, the edge is made soft by the thickness.
  // Seen smaller than it is stored, a thin line would break: the thickness comes from a softer copy.
  vec2 d = max(px, vec2(abs(dFdx(uv.x)), abs(dFdy(uv.y)))); vec2 h = vec2(9.0, deep(uv));
  for (int i = -1; i < 2; i++) for (int j = -1; j < 2; j++) h.x = min(h.x, when(uv + vec2(i, j) * d));
  float dry = (now - h.x) / speed; if (h.y < 0.02 || dry < 0.0) { o = vec4(0.0); return; }
  float a = deep(uv - vec2(d.x, 0.0)) - deep(uv + vec2(d.x, 0.0)), b = deep(uv - vec2(0.0, d.y)) - deep(uv + vec2(0.0, d.y));
  vec3 n = normalize(vec3(a * 1.7, b * 1.7, 0.42));
  vec3 l = normalize(vec3(sun, 0.75)); vec3 r = reflect(vec3(0.0, 0.0, -1.0), n);
  float shine = pow(max(dot(r, l), 0.0), 18.0), wide = max(dot(n, l), 0.0);
  float band = smoothstep(0.35, 0.0, abs(r.y - 0.25 - 0.35 * sun.x));
  float wet = exp(-dry * 1.6);
  vec3 c = vec3(0.80, 0.50, 0.17) * (0.42 + 0.75 * wide) + vec3(0.95, 0.70, 0.32) * band * 0.55 + vec3(1.0, 0.93, 0.74) * shine * 1.2;
  c += vec3(1.0, 0.60, 0.20) * wet * 0.85;
  float cover = smoothstep(0.05, 0.24, h.y) * fade; o = vec4(c * cover, cover);
}`;

export const LINES = words.map((w) => w.text);

export class Writer {
  private gl: WebGL2RenderingContext;
  private at: Record<string, WebGLUniformLocation | null> = {};
  private ink: [WebGLTexture, WebGLTexture][] = [];
  /** Where the pen touches now, in screen pixels, and the end of the last word. */
  readonly pen = { x: 0, y: 0, down: false };
  readonly end = { x: 0, y: 0 };

  constructor(private canvas: HTMLCanvasElement) {
    const gl = canvas.getContext("webgl2", { premultipliedAlpha: true, antialias: false });
    if (!gl) throw new Error("no webgl2");
    this.gl = gl;
    const program = gl.createProgram() as WebGLProgram;
    for (const [kind, text] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]] as const) {
      const s = gl.createShader(kind) as WebGLShader;
      gl.shaderSource(s, text);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) ?? "shader");
      gl.attachShader(program, s);
    }
    gl.linkProgram(program);
    gl.useProgram(program);
    for (const n of ["at", "px", "now", "fade", "sun", "speed"]) this.at[n] = gl.getUniformLocation(program, n);
    gl.uniform1i(gl.getUniformLocation(program, "ink"), 0);
    gl.uniform1i(gl.getUniformLocation(program, "thick"), 1);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    const p = gl.getAttribLocation(program, "p");
    gl.enableVertexAttribArray(p);
    gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  }

  async load(base: string): Promise<void> {
    const gl = this.gl;
    this.ink = await Promise.all(words.map(async (_, i) => {
      const file = await fetch(`${base}words/${i + 1}.png`).then((r) => r.blob());
      const image = await createImageBitmap(file, { colorSpaceConversion: "none", premultiplyAlpha: "none" });
      const make = (near: boolean) => {
        const t = gl.createTexture() as WebGLTexture;
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, t);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
        if (!near) gl.generateMipmap(gl.TEXTURE_2D);
        for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, near ? gl.NEAREST : gl.LINEAR_MIPMAP_LINEAR], [gl.TEXTURE_MAG_FILTER, near ? gl.NEAREST : gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
        return t;
      };
      return [make(true), make(false)] as [WebGLTexture, WebGLTexture];
    }));
  }

  /** `lines`: how far each line is written (0 to 1) and how much of it is seen. */
  draw(lines: { now: number; fade: number; seconds: number }[], wide: number, high: number, clock: number): void {
    const gl = this.gl, dense = Math.min(2, devicePixelRatio), c = this.canvas;
    const [w, h] = [Math.round(wide * dense), Math.round(high * dense)];
    if (c.width !== w || c.height !== h) [c.width, c.height] = [w, h];
    gl.viewport(0, 0, w, h);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    this.pen.down = false;
    // All three are written in one size, so it is one hand.
    const most = Math.max(...words.map((q) => q.wide));
    const scale = Math.min((wide * (wide < high ? 1.12 : 0.80)) / most, (high * 0.42) / words[0].high);
    lines.forEach((line, i) => {
      const q = words[i], lw = q.wide * scale, lh = q.high * scale, x = (wide - lw) / 2 + 40 * scale, y = high * 0.5 - lh * 0.55;
      if (i === lines.length - 1) Object.assign(this.end, { x: x + q.end[0] * lw, y: y + q.end[1] * lh });
      if (line.fade <= 0 || line.now <= 0 || !this.ink[i]) return;
      this.ink[i].forEach((t, k) => (gl.activeTexture(gl.TEXTURE0 + k), gl.bindTexture(gl.TEXTURE_2D, t)));
      gl.uniform4f(this.at.at, x / wide, y / high, lw / wide, lh / high);
      gl.uniform2f(this.at.px, 1 / q.wide, 1 / q.high);
      gl.uniform1f(this.at.now, line.now);
      gl.uniform1f(this.at.fade, line.fade);
      gl.uniform1f(this.at.speed, 1 / line.seconds);
      gl.uniform2f(this.at.sun, 0.55 * Math.sin(clock * 0.7), 0.35);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      if (line.now < 1) {
        const k = line.now * (q.pen.length - 1), a = q.pen[Math.floor(k)], b = q.pen[Math.min(q.pen.length - 1, Math.floor(k) + 1)], u = k % 1;
        Object.assign(this.pen, { x: x + (a[0] + (b[0] - a[0]) * u) * lw, y: y + (a[1] + (b[1] - a[1]) * u) * lh, down: true });
      }
    });
  }
}
