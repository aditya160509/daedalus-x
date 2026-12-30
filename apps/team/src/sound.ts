/**
 * The sound of the film: our own score in three layers that follow the page, and real recordings for
 * everything that is touched. Nothing is downloaded, and nothing plays, until someone asks for it.
 */
const LOOPS = ["ember", "run", "wings", "pad", "pulse", "spark", "air", "roll"] as const;
const ONCE = ["hit", "rise", "pass", "latch0", "latch1", "metal0", "close", "burst", "set0", "tick"] as const;
/** Exact lengths of the loops that keep time, in seconds. The rest of the music is sixteen. */
const LONG: Partial<Record<string, number>> = { run: (16 * 60) / 87.4 };
export type Loop = (typeof LOOPS)[number];
export type Once = (typeof ONCE)[number];

export class Sound {
  on = false;
  private ctx: AudioContext | null = null;
  private master!: GainNode;
  private dry!: GainNode;
  private wet!: GainNode;
  private buffers = new Map<string, AudioBuffer>();
  private loops = new Map<Loop, { gain: GainNode; source: AudioBufferSourceNode; cut: BiquadFilterNode }>();
  private last = new Map<string, number>();

  /** The team's track is fetched as soon as there is a choice to be made, so that it is there on the first beat. */
  private early = new Map<string, Promise<ArrayBuffer>>();
  private began = new Map<Loop, number>();

  constructor(private base: string) {}

  fetch(name: Loop | Once): Promise<ArrayBuffer> {
    let file = this.early.get(name);
    if (!file) this.early.set(name, (file = fetch(`${this.base}sound/${name}.mp3`).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(name))))));
    return file;
  }

  /** Seconds since a loop was dropped, as it is heard, or null if it cannot be heard now. */
  time(name: Loop): number | null {
    const from = this.began.get(name);
    if (!this.on || !this.ctx || this.ctx.state !== "running" || from === undefined) return null;
    return Math.max(0, this.ctx.currentTime - from - (this.ctx.outputLatency || 0));
  }

  toggle(): boolean {
    this.on = !this.on;
    if (this.on && !this.ctx) this.build();
    void this.ctx?.resume();
    this.master.gain.setTargetAtTime(this.on ? 0.8 : 0, this.ctx?.currentTime ?? 0, 0.25);
    return this.on;
  }

  private build(): void {
    // On an iPhone the switch on the side would silence us; this is a film, so it plays as one.
    const session = (navigator as { audioSession?: { type: string } }).audioSession;
    if (session) session.type = "playback";
    const c = (this.ctx = new AudioContext());
    // Nobody wants music from a tab they cannot see. Some phones also need a second push to begin.
    document.addEventListener("visibilitychange", () => void (document.hidden ? c.suspend() : this.on && c.resume()));
    for (const e of ["pointerdown", "keydown", "touchend"]) addEventListener(e, () => this.on && c.state !== "running" && !document.hidden && void c.resume(), { passive: true });
    const guard = new DynamicsCompressorNode(c, { threshold: -10, knee: 8, ratio: 8, attack: 0.003, release: 0.15 });
    this.master = new GainNode(c, { gain: 0 });
    this.master.connect(guard).connect(c.destination);
    this.dry = new GainNode(c);
    this.dry.connect(this.master);
    // One large, soft room, so every part sounds as if it hangs in the same studio.
    const n = c.sampleRate * 1.9;
    const room = c.createBuffer(2, n, c.sampleRate);
    for (const side of [0, 1]) {
      const d = room.getChannelData(side);
      let soft = 0;
      for (let i = 0; i < n; i++) {
        const t = i / n;
        soft += (Math.random() * 2 - 1 - soft) * (0.75 - 0.6 * t);
        d[i] = soft * 10 ** (-3 * t) * Math.min(1, i / 400);
      }
    }
    this.wet = new GainNode(c, { gain: 0.5 });
    this.wet.connect(new ConvolverNode(c, { buffer: room })).connect(this.master);
    for (const name of [...LOOPS, ...ONCE])
      void this.fetch(name)
        .then((b) => c.decodeAudioData(b))
        .then((b) => {
          this.buffers.set(name, b);
          if ((LOOPS as readonly string[]).includes(name)) this.start(name as Loop, b);
        })
        .catch(() => undefined);
  }

  private start(name: Loop, buffer: AudioBuffer): void {
    const c = this.ctx;
    if (!c) return;
    // MP3 adds a little silence at both ends; music loops are cut back to exactly sixteen seconds.
    const music = name !== "air" && name !== "roll";
    const lead = music ? Math.max(0, buffer.duration - (LONG[name] ?? 16)) / 2 : 0.12;
    const source = new AudioBufferSourceNode(c, { buffer, loop: true, loopStart: lead, loopEnd: music ? lead + (LONG[name] ?? 16) : buffer.duration - 0.12 });
    const cut = new BiquadFilterNode(c, { type: "lowpass", frequency: 18000 });
    const gain = new GainNode(c, { gain: 0 });
    source.connect(cut).connect(gain).connect(this.dry);
    // All music starts on the same clock, so the layers stay on one beat.
    source.start(0, lead + (music ? c.currentTime % (LONG[name] ?? 16) : 0));
    this.loops.set(name, { gain, source, cut });
  }

  /** Sets a layer's level, and optionally its pitch and how bright it is. */
  layer(name: Loop, level: number, rate = 1, bright = 18000): void {
    const v = this.loops.get(name);
    if (!this.ctx || !v) return;
    const t = this.ctx.currentTime;
    v.gain.gain.setTargetAtTime(level, t, 0.12);
    v.source.playbackRate.setTargetAtTime(rate, t, 0.08);
    v.cut.frequency.setTargetAtTime(bright, t, 0.1);
  }

  /** Waits until a loop can play, but never for long. */
  async ready(name: Loop, most: number): Promise<void> {
    const end = performance.now() + most;
    while (!this.loops.has(name) && performance.now() < end) await new Promise((r) => setTimeout(r, 40));
  }

  /** Starts a loop again from its first beat, so that it lands exactly on a moment in the picture. */
  drop(name: Loop): void {
    const c = this.ctx;
    const v = this.loops.get(name);
    const buffer = this.buffers.get(name);
    if (!c || !this.on || !v || !buffer) return;
    const long = LONG[name] ?? 16;
    const lead = Math.max(0, buffer.duration - long) / 2;
    v.source.stop();
    v.source.disconnect();
    v.source = new AudioBufferSourceNode(c, { buffer, loop: true, loopStart: lead, loopEnd: lead + long });
    v.source.connect(v.cut);
    if (name === "run") v.cut.Q.value = 0.8;
    v.gain.gain.cancelScheduledValues(c.currentTime);
    v.gain.gain.setValueAtTime(0.85, c.currentTime);
    v.cut.frequency.cancelScheduledValues(c.currentTime);
    v.cut.frequency.setValueAtTime(18000, c.currentTime);
    v.source.start(0, lead);
    this.began.set(name, c.currentTime);
  }

  /** A lamp goes over: a breath of filtered air, from one side to the other. Quicker and brighter with speed. */
  lamp(speed: number): void {
    const c = this.ctx;
    if (!c || !this.on || c.currentTime - (this.last.get("lamp") ?? -9) < 0.06) return;
    this.last.set("lamp", c.currentTime);
    const long = 0.34 - 0.2 * speed;
    const buffer = c.createBuffer(1, Math.ceil(c.sampleRate * long), c.sampleRate);
    const d = buffer.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.sin((Math.PI * i) / d.length) ** 2;
    const t = c.currentTime;
    const band = new BiquadFilterNode(c, { type: "bandpass", frequency: 500 + 900 * speed, Q: 1.1 });
    band.frequency.exponentialRampToValueAtTime(260 + 300 * speed, t + long);
    const pan = new StereoPannerNode(c, { pan: -0.6 });
    pan.pan.linearRampToValueAtTime(0.7, t + long);
    const gain = new GainNode(c, { gain: 0.5 + 0.5 * speed });
    const source = new AudioBufferSourceNode(c, { buffer });
    source.connect(band).connect(pan).connect(gain).connect(this.dry);
    gain.connect(this.wet);
    source.start();
  }

  /** The finish: everything stops, and the room comes back slowly. */
  hush(): void {
    const c = this.ctx;
    if (!c || !this.on) return;
    const g = this.dry.gain;
    g.cancelScheduledValues(c.currentTime);
    g.setTargetAtTime(0, c.currentTime + 0.03, 0.02);
    g.setTargetAtTime(1, c.currentTime + 1.1, 0.7);
  }

  /** Plays a sound once. `pan` runs from -1 to 1; `gap` stops the same sound from stuttering. */
  play(name: Once, level = 1, rate = 1, pan = 0, gap = 0.05): void {
    const c = this.ctx;
    const buffer = this.buffers.get(name);
    if (!c || !this.on || !buffer || c.currentTime - (this.last.get(name) ?? -9) < gap) return;
    this.last.set(name, c.currentTime);
    const source = new AudioBufferSourceNode(c, { buffer, playbackRate: rate });
    const gain = new GainNode(c, { gain: level });
    source.connect(gain).connect(new StereoPannerNode(c, { pan })).connect(this.dry);
    gain.connect(this.wet);
    source.start();
  }
}
