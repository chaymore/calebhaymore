// Pure layout math for the home-page painting. No DOM, so node tests can import it.

export interface Size { width: number; height: number }
/** A stage transform: translate (x, y) in CSS pixels, then scale. */
export interface View { x: number; y: number; scale: number }
export interface MouthShape { open: number; round: number; wide: number }

const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));

/** Scale that makes the painting cover the viewport with no empty bands. */
export function coverScale(viewport: Size, painting: Size): number {
  return Math.max(viewport.width / painting.width, viewport.height / painting.height);
}

/** The view that covers the viewport with painting point (fx, fy) (0–1) as close to centre as the edges allow. */
export function coverView(viewport: Size, painting: Size, fx = .5, fy = .5): View {
  const scale = coverScale(viewport, painting);
  return clampView({ x: viewport.width / 2 - fx * painting.width * scale, y: viewport.height / 2 - fy * painting.height * scale, scale }, viewport, painting);
}

/** Keep the painting edges outside the viewport. */
export function clampView(view: View, viewport: Size, painting: Size): View {
  const w = painting.width * view.scale, h = painting.height * view.scale;
  const x = w <= viewport.width ? (viewport.width - w) / 2 : clamp(view.x, viewport.width - w, 0);
  const y = h <= viewport.height ? (viewport.height - h) / 2 : clamp(view.y, viewport.height - h, 0);
  return { x, y, scale: view.scale };
}

/** How far the painting can pan sideways, in CSS pixels. 0 when it fits. */
export function panRange(viewport: Size, painting: Size): number {
  return Math.max(0, painting.width * coverScale(viewport, painting) - viewport.width);
}

/** The painting x (0–1) at the viewport centre. */
export function centreOf(view: View, viewport: Size, painting: Size): number {
  return (viewport.width / 2 - view.x) / (painting.width * view.scale);
}

/** A view that puts painting point (fx, fy) at viewport point (vx, vy) at `zoom` times the cover scale. Not clamped. */
export function zoomView(viewport: Size, painting: Size, fx: number, fy: number, zoom: number, vx = viewport.width / 2, vy = viewport.height / 2): View {
  const scale = coverScale(viewport, painting) * zoom;
  return { x: vx - fx * painting.width * scale, y: vy - fy * painting.height * scale, scale };
}

export function lerpView(a: View, b: View, t: number, viewport: Size): View {
  // Interpolate scale in log space so a zoom feels even from start to end, and move the
  // painting point under the viewport centre in a straight line.
  const scale = a.scale * (b.scale / a.scale) ** t;
  const cx = viewport.width / 2, cy = viewport.height / 2;
  const ax = (cx - a.x) / a.scale, bx = (cx - b.x) / b.scale, ay = (cy - a.y) / a.scale, by = (cy - b.y) / b.scale;
  return { x: cx - (ax + (bx - ax) * t) * scale, y: cy - (ay + (by - ay) * t) * scale, scale };
}

export const easeInOut = (t: number) => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;

/**
 * Opacity of each painted mouth frame for a mouth shape. The frames stack in order:
 * m1 (lips parted), m2 ("ah"), m3 ("oo"); a higher frame covers the ones below.
 */
export function mouthFrames(shape: MouthShape): { m1: number; m2: number; m3: number } {
  const open = clamp(shape.open, 0, 1), round = clamp(shape.round, 0, 1);
  const m1 = clamp((open - .04) / .22, 0, 1);
  const m2 = clamp((open - .32) / .3, 0, 1) * (1 - round);
  const m3 = clamp((open - .08) / .25, 0, 1) * clamp(round * 1.4, 0, 1);
  return { m1, m2, m3 };
}

/** Seconds until the next blink: mostly 2.5–6 s, sometimes a quick double blink. */
export function nextBlink(random: () => number = Math.random): number {
  return random() < .12 ? .25 : 2.5 + random() * 3.5;
}
