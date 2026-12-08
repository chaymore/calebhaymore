// Pure counting rules for the /breath exercise. No DOM, no timers: easy to test.
//
// The player taps once on each out-breath and with two fingers on every fifth one.
// A one-finger tap on breath five, or a two-finger tap before it, starts the count again.

export type TapKind = 'one' | 'two';

export type TapOutcome =
  | { type: 'count'; count: number } // breaths 1–4 counted
  | { type: 'five' } // a correct two-finger tap on breath five
  | { type: 'miss'; reason: 'early-two' | 'missed-five'; lost: number }
  | { type: 'hurried' }; // too soon after the last breath; ignored

export interface BreathStats {
  breaths: number;
  sets: number;
  misses: number;
  hurried: number;
  run: number; // sets in a row without a miss
  bestRun: number;
}

export interface BreathState {
  count: number; // breaths counted in the current set (0–4)
  lastTapAt: number | null;
  stats: BreathStats;
}

/** A natural out-breath rarely comes sooner than this after the last one. */
export const MIN_BREATH_MS = 1200;

export function createState(): BreathState {
  return {
    count: 0,
    lastTapAt: null,
    stats: { breaths: 0, sets: 0, misses: 0, hurried: 0, run: 0, bestRun: 0 },
  };
}

export function applyTap(state: BreathState, kind: TapKind, now: number): TapOutcome {
  const { stats } = state;

  if (state.lastTapAt !== null && now - state.lastTapAt < MIN_BREATH_MS) {
    stats.hurried += 1;
    return { type: 'hurried' };
  }
  state.lastTapAt = now;
  stats.breaths += 1;

  const isFifth = state.count === 4;

  if (kind === 'two' && isFifth) {
    state.count = 0;
    stats.sets += 1;
    stats.run += 1;
    stats.bestRun = Math.max(stats.bestRun, stats.run);
    return { type: 'five' };
  }

  if (kind === 'one' && !isFifth) {
    state.count += 1;
    return { type: 'count', count: state.count };
  }

  const lost = state.count;
  state.count = 0;
  stats.misses += 1;
  stats.run = 0;
  return { type: 'miss', reason: kind === 'two' ? 'early-two' : 'missed-five', lost };
}

export interface Summary {
  breaths: number;
  sets: number;
  accuracy: number | null; // share of attempted sets completed, 0–1
  perMinute: number | null;
  bestRun: number;
}

export function summarize(stats: BreathStats, elapsedMs: number): Summary {
  const attempts = stats.sets + stats.misses;
  const minutes = elapsedMs / 60000;
  return {
    breaths: stats.breaths,
    sets: stats.sets,
    accuracy: attempts > 0 ? stats.sets / attempts : null,
    perMinute: minutes >= 0.5 && stats.breaths > 0 ? stats.breaths / minutes : null,
    bestRun: stats.bestRun,
  };
}

/**
 * Groups pointer-downs into one tap. Two fingers rarely land at the same instant,
 * so pointers that go down within `windowMs` of the first one count together.
 */
export class TapGrouper {
  private pending: Set<number> | null = null;
  private timer: ReturnType<typeof setTimeout> | null = null;

  private readonly onTap: (kind: TapKind) => void;
  private readonly windowMs: number;

  constructor(onTap: (kind: TapKind) => void, windowMs = 110) {
    this.onTap = onTap;
    this.windowMs = windowMs;
  }

  down(pointerId: number): void {
    if (this.pending) {
      this.pending.add(pointerId);
      if (this.pending.size >= 2) this.flush();
      return;
    }
    this.pending = new Set([pointerId]);
    this.timer = setTimeout(() => this.flush(), this.windowMs);
  }

  flush(): void {
    if (!this.pending) return;
    if (this.timer) clearTimeout(this.timer);
    const kind: TapKind = this.pending.size >= 2 ? 'two' : 'one';
    this.pending = null;
    this.timer = null;
    this.onTap(kind);
  }
}
