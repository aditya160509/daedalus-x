/** Every sound is made here, so there is nothing to download. Silent until someone asks. */
export class Sound {
  on = false;
  private ctx: AudioContext | null = null;
  private out!: GainNode;
  private rush!: GainNode;
  private tone!: BiquadFilterNode;
  private noise!: AudioBuffer;

  toggle(): boolean {
    this.on = !this.on;
    if (this.on && !this.ctx) this.build();
    void this.ctx?.resume();
    this.out.gain.setTargetAtTime(this.on ? 0.7 : 0, this.ctx?.currentTime ?? 0, 0.08);
    return this.on;
  }

  private build(): void {
    const c = (this.ctx = new AudioContext());
    this.out = new GainNode(c, { gain: 0 });
    this.out.connect(new DynamicsCompressorNode(c)).connect(c.destination);
    this.noise = c.createBuffer(1, c.sampleRate * 2, c.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const hiss = new AudioBufferSourceNode(c, { buffer: this.noise, loop: true });
    this.tone = new BiquadFilterNode(c, { type: "bandpass", frequency: 300, Q: 0.7 });
    this.rush = new GainNode(c, { gain: 0 });
    hiss.connect(this.tone).connect(this.rush).connect(this.out);
    hiss.start();
  }

  /** Moving air: 0 is still, 1 is the launch. */
  wind(amount: number): void {
    if (!this.ctx || !this.on) return;
    this.rush.gain.setTargetAtTime(amount * 0.5, this.ctx.currentTime, 0.06);
    this.tone.frequency.setTargetAtTime(240 + amount * 1900, this.ctx.currentTime, 0.06);
  }

  /** A small part leaving or landing; `weight` 0 to 1. */
  click(weight: number): void {
    const c = this.ctx;
    if (!c || !this.on) return;
    const t = c.currentTime;
    for (const [f, len, level] of [[2300 - weight * 1700, 0.05, 0.2], [4100 - weight * 2400, 0.022, 0.12], [170 - weight * 90, 0.05 + weight * 0.22, weight * 0.8]]) {
      const o = new OscillatorNode(c, { frequency: f, type: f < 400 ? "sine" : "triangle" });
      const g = new GainNode(c, { gain: level });
      g.gain.exponentialRampToValueAtTime(0.0006, t + len);
      o.connect(g).connect(this.out);
      o.start(t);
      o.stop(t + len + 0.02);
    }
  }
}
