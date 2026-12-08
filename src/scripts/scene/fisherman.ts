// The talking close-up of the fisherman. Painted mouth and blink frames sit over the
// close-up painting; PortraitSpeech turns the reply audio into a mouth shape, and the
// shape picks how much of each frame shows. Exposed as window.calebPortrait for the chat.
import { PortraitSpeech, type MouthShape, type VisemeCue } from '../portrait-speech.ts';
import { mouthFrames, nextBlink } from './geometry.ts';

export interface PortraitAPI {
  setMouth(shape: Partial<MouthShape>): void;
  resetMouth(): void;
  connectAudio(input: HTMLMediaElement | AudioNode | MediaStream): Promise<() => void>;
  setVisemes(cues: VisemeCue[], clock: () => number): void;
  disconnectAudio(): void;
}
declare global { interface Window { calebPortrait?: PortraitAPI } }

export interface Fisherman extends PortraitAPI {
  /** Animate only while the close-up is on screen. */
  setActive(active: boolean): void;
  dispose(): void;
}

export function createFisherman(root: HTMLElement): Fisherman {
  const layer = (name: string) => root.querySelector<HTMLElement>(`[data-face="${name}"]`);
  const frames = { m1: layer('m1'), m2: layer('m2'), m3: layer('m3') };
  const blink = layer('blink');
  const portrait = root.querySelector<HTMLElement>('[data-close-art]');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const speech = new PortraitSpeech();
  let active = false, frame = 0, last = 0, clock = 0, blinkAt = 1.5, blinkUntil = 0;

  const tick = (now: number) => {
    const dt = last ? Math.min(.1, (now - last) / 1000) : 0;
    last = now; clock += dt;
    const shape = speech.update(dt);
    const weights = mouthFrames(shape);
    for (const key of ['m1', 'm2', 'm3'] as const) {
      const el = frames[key];
      if (el) el.style.opacity = weights[key].toFixed(3);
    }
    if (!reduced.matches && clock >= blinkAt) { blinkUntil = clock + .13; blinkAt = clock + nextBlink(); }
    if (blink) blink.style.opacity = clock < blinkUntil ? '1' : '0';
    // Breathing, and a small lift of the head while he talks.
    if (portrait && !reduced.matches) {
      const breath = Math.sin(clock * 1.25) * .0035 + speech.level * .004;
      portrait.style.transform = `translateY(${(-breath * 40).toFixed(2)}px) scale(${(1 + breath).toFixed(4)})`;
    }
    frame = active ? requestAnimationFrame(tick) : 0;
  };

  const api: Fisherman = {
    setMouth: shape => speech.setMouth(shape),
    resetMouth: () => speech.reset(),
    connectAudio: input => speech.connectAudio(input),
    setVisemes: (cues, time) => speech.setVisemes(cues, time),
    disconnectAudio: () => speech.disconnect(),
    setActive(on) {
      if (on === active) return;
      active = on;
      if (on) { last = 0; frame = requestAnimationFrame(tick); }
      else { cancelAnimationFrame(frame); frame = 0; }
    },
    dispose() {
      api.setActive(false);
      speech.dispose();
      if (window.calebPortrait === api) delete window.calebPortrait;
    },
  };
  window.calebPortrait = api;
  return api;
}
