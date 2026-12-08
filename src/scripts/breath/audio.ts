// Web Audio for /breath: a looping drone bed and pre-rendered bowl tones.

const BASE = '/breath/audio/';
const NAMES = ['drone', 'tap1', 'tap2', 'tap3', 'tap4', 'five', 'miss'] as const;
type Name = (typeof NAMES)[number];

export class BreathAudio {
  private ctx: AudioContext | null = null;
  private master: GainNode | null = null;
  private bed: GainNode | null = null;
  private buffers = new Map<Name, AudioBuffer>();
  private droneSource: AudioBufferSourceNode | null = null;
  private loading: Promise<void> | null = null;
  private muted = false;

  /** Call from a user gesture: browsers only start audio after one. */
  unlock(): Promise<void> {
    if (!this.ctx) {
      const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      this.ctx = new Ctx();
      this.master = this.ctx.createGain();
      this.master.gain.value = this.muted ? 0 : 1;
      this.master.connect(this.ctx.destination);
      this.bed = this.ctx.createGain();
      this.bed.gain.value = 0;
      this.bed.connect(this.master);
    }
    void this.ctx.resume();
    this.loading ??= Promise.all(NAMES.map((name) => this.load(name))).then(() => undefined);
    return this.loading;
  }

  private async load(name: Name): Promise<void> {
    if (!this.ctx) return;
    try {
      const response = await fetch(`${BASE}${name}.mp3`);
      const data = await response.arrayBuffer();
      this.buffers.set(name, await this.ctx.decodeAudioData(data));
    } catch {
      // Sound is optional. The exercise works without it.
    }
  }

  startBed(fadeSeconds = 6): void {
    const { ctx, bed } = this;
    const buffer = this.buffers.get('drone');
    if (!ctx || !bed || !buffer || this.droneSource) return;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.loop = true;
    source.connect(bed);
    source.start();
    this.droneSource = source;
    const now = ctx.currentTime;
    bed.gain.cancelScheduledValues(now);
    bed.gain.setValueAtTime(bed.gain.value, now);
    bed.gain.linearRampToValueAtTime(0.55, now + fadeSeconds);
  }

  stopBed(fadeSeconds = 3): void {
    const { ctx, bed, droneSource } = this;
    if (!ctx || !bed || !droneSource) return;
    const now = ctx.currentTime;
    bed.gain.cancelScheduledValues(now);
    bed.gain.setValueAtTime(bed.gain.value, now);
    bed.gain.linearRampToValueAtTime(0, now + fadeSeconds);
    droneSource.stop(now + fadeSeconds + 0.1);
    this.droneSource = null;
  }

  /** A short swell in the bed, used when a set of five completes. */
  swell(): void {
    const { ctx, bed } = this;
    if (!ctx || !bed || !this.droneSource) return;
    const now = ctx.currentTime;
    bed.gain.cancelScheduledValues(now);
    bed.gain.setValueAtTime(bed.gain.value, now);
    bed.gain.linearRampToValueAtTime(0.75, now + 1.5);
    bed.gain.linearRampToValueAtTime(0.55, now + 6);
  }

  play(name: Exclude<Name, 'drone'>, volume = 0.6): void {
    const { ctx, master } = this;
    const buffer = this.buffers.get(name);
    if (!ctx || !master || !buffer) return;
    const source = ctx.createBufferSource();
    const gain = ctx.createGain();
    const pan = ctx.createStereoPanner();
    source.buffer = buffer;
    source.playbackRate.value = 1 + (Math.random() - 0.5) * 0.004;
    gain.gain.value = volume;
    pan.pan.value = (Math.random() - 0.5) * 0.3;
    source.connect(gain).connect(pan).connect(master);
    source.start();
  }

  setMuted(muted: boolean): void {
    this.muted = muted;
    if (!this.ctx || !this.master) return;
    const now = this.ctx.currentTime;
    this.master.gain.cancelScheduledValues(now);
    this.master.gain.setTargetAtTime(muted ? 0 : 1, now, 0.15);
  }

  suspend(): void {
    void this.ctx?.suspend();
  }

  resume(): void {
    void this.ctx?.resume();
  }
}
