/**
 * The sound of the film: our own score in three layers that follow the page, and real recordings for
 * everything that is touched. Nothing is downloaded, and nothing plays, until someone asks for it.
 */
const LOOPS = ["pad", "pulse", "spark", "air", "cutter", "roll"] as const;
const ONCE = ["hit", "rise", "pass", "latch0", "latch1", "metal0", "metal1", "close", "burst", "coin", "set0", "tick"] as const;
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

  constructor(private base: string) {}

  toggle(): boolean {
    this.on = !this.on;
    if (this.on && !this.ctx) this.build();
    void this.ctx?.resume();
    this.master.gain.setTargetAtTime(this.on ? 0.8 : 0, this.ctx?.currentTime ?? 0, 0.25);
    return this.on;
  }

  private build(): void {
    const c = (this.ctx = new AudioContext());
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
      void fetch(`${this.base}sound/${name}.mp3`)
        .then((r) => r.arrayBuffer())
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
    const music = name === "pad" || name === "pulse" || name === "spark";
    const lead = music ? Math.max(0, buffer.duration - 16) / 2 : 0.12;
    const source = new AudioBufferSourceNode(c, { buffer, loop: true, loopStart: lead, loopEnd: music ? lead + 16 : buffer.duration - 0.12 });
    const cut = new BiquadFilterNode(c, { type: "lowpass", frequency: 18000 });
    const gain = new GainNode(c, { gain: 0 });
    source.connect(cut).connect(gain).connect(this.dry);
    // All music starts on the same clock, so the layers stay on one beat.
    source.start(0, lead + (music ? c.currentTime % 16 : 0));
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
