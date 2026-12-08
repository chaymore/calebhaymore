// Controller for /breath: screens, input, timing, and the summary.

import { BreathAudio } from './audio';
import { BreathScene, PLATES } from './scene';
import { applyTap, createState, summarize, TapGrouper, type BreathState, type TapKind } from './rules';

const $ = <T extends HTMLElement>(selector: string) => document.querySelector<T>(selector)!;

const root = $('#breath');
const canvas = $<HTMLCanvasElement>('#breath-canvas');
const stage = $('#br-stage');
const clock = $('#br-clock');
const place = $('#br-place');
const note = $('#br-note');
const ticks = Array.from(document.querySelectorAll<HTMLElement>('#br-ticks i'));
const soundButtons = Array.from(document.querySelectorAll<HTMLButtonElement>('[data-sound]'));
const beginButton = $<HTMLButtonElement>('#br-begin');
const loadBar = $('#br-load');

const STORAGE_KEY = 'breath:v1';

const audio = new BreathAudio();
const scene = new BreathScene(canvas);

let minutes = 5;
let state: BreathState = createState();
let startedAt = 0;
let pausedTotal = 0;
let pausedAt: number | null = null;
let clockTimer = 0;
let noteTimer = 0;
let firstTapSeen = false;
let cue = -1;
// Sets kept and lost after the guides are gone (dusk and night).
let unguided = { sets: 0, misses: 0 };

// Each stage takes one guide away. The task stays the same; only the help fades.
const STAGE_NOTES = [
  '',
  'The marks are gone. Keep the count yourself.',
  'Now each light fades. Hold the count in your head.',
  'Only a flicker now. The count is yours.',
];
let muted = localStorage.getItem(`${STORAGE_KEY}:muted`) === '1';

function setScreen(name: 'intro' | 'play' | 'end'): void {
  root.dataset.screen = name;
}

// ——— loading ———

scene
  .load((share) => loadBar.style.setProperty('--p', String(share)))
  .then(() => {
    root.dataset.ready = '1';
    beginButton.disabled = false;
    scene.start();
  })
  .catch(() => {
    root.dataset.ready = 'error';
    $('#br-load-text').textContent = 'The scenes could not load. Refresh to try again.';
  });

// ——— intro controls ———

for (const button of document.querySelectorAll<HTMLButtonElement>('[data-minutes]')) {
  button.addEventListener('click', () => {
    minutes = Number(button.dataset.minutes);
    for (const b of document.querySelectorAll<HTMLButtonElement>('[data-minutes]')) b.setAttribute('aria-pressed', String(b === button));
  });
}

function renderSound(): void {
  for (const b of soundButtons) {
    b.setAttribute('aria-pressed', String(!muted));
    b.textContent = muted ? 'Sound off' : 'Sound on';
  }
}
for (const b of soundButtons) {
  b.addEventListener('click', (e) => {
    e.stopPropagation();
    muted = !muted;
    localStorage.setItem(`${STORAGE_KEY}:muted`, muted ? '1' : '0');
    audio.setMuted(muted);
    renderSound();
  });
}
renderSound();

beginButton.addEventListener('click', () => void begin());
$('#br-again').addEventListener('click', () => void begin());
$('#br-end-now').addEventListener('click', (e) => {
  e.stopPropagation();
  finish();
});

async function begin(): Promise<void> {
  audio.setMuted(muted);
  const unlocking = audio.unlock();
  state = createState();
  firstTapSeen = false;
  pausedTotal = 0;
  pausedAt = null;
  scene.clearSky();
  scene.setPlate(0);
  unguided = { sets: 0, misses: 0 };
  cue = -1;
  setCue(0);
  scene.pushRate = 1 / ((minutes * 60) / PLATES.length + 12);
  renderTicks(0);
  place.textContent = PLATES[0].label;
  setScreen('play');
  stage.focus({ preventScroll: true });
  showNote('Breathe out. Tap.', 6000);
  startedAt = performance.now();
  clearInterval(clockTimer);
  clockTimer = window.setInterval(tickClock, 250);
  tickClock();
  await unlocking;
  if (root.dataset.screen === 'play') audio.startBed();
}

// ——— session clock and scene changes ———

function elapsed(): number {
  const now = pausedAt ?? performance.now();
  return now - startedAt - pausedTotal;
}

function tickClock(): void {
  const total = minutes * 60000;
  const ms = elapsed();
  const left = Math.max(0, total - ms);
  const m = Math.floor(left / 60000);
  const s = Math.floor((left % 60000) / 1000);
  clock.textContent = `${m}:${String(s).padStart(2, '0')}`;

  // Start each crossfade a little before its segment so the change lands on time.
  const segment = total / PLATES.length;
  scene.fadeTo(Math.min(PLATES.length - 1, Math.floor((ms + 8000) / segment)), 12);
  setCue(Math.min(PLATES.length - 1, Math.floor(ms / segment)));
  place.textContent = scene.plate.label;
  root.dataset.tone = scene.plate.id === 'fog' || scene.plate.id === 'salt' ? 'light' : 'dark';

  if (left <= 0) finish();
}

function setCue(level: number): void {
  if (level === cue) return;
  const first = cue < 0;
  cue = level;
  scene.cue = level;
  root.dataset.cue = String(level);
  if (!first && STAGE_NOTES[level]) showNote(STAGE_NOTES[level], 5500);
}

document.addEventListener('visibilitychange', () => {
  if (root.dataset.screen !== 'play') return;
  if (document.hidden) {
    pausedAt = performance.now();
    audio.suspend();
    scene.stop();
  } else if (pausedAt !== null) {
    pausedTotal += performance.now() - pausedAt;
    pausedAt = null;
    audio.resume();
    scene.start();
  }
});

// ——— input ———

const grouper = new TapGrouper(onTap);

stage.addEventListener('pointerdown', (e) => {
  if (root.dataset.screen !== 'play') return;
  if ((e.target as HTMLElement).closest('button')) return;
  e.preventDefault();
  // A two-finger click on a trackpad arrives as a secondary-button press.
  if (e.pointerType === 'mouse' && e.button === 2) {
    grouper.down(-1);
    grouper.down(-2);
    return;
  }
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  grouper.down(e.pointerId);
});
stage.addEventListener('contextmenu', (e) => e.preventDefault());

window.addEventListener('keydown', (e) => {
  if (root.dataset.screen !== 'play' || e.repeat) return;
  if (e.code === 'Space') {
    e.preventDefault();
    onTap('one');
  } else if (e.code === 'Enter' || e.code === 'NumpadEnter') {
    e.preventDefault();
    onTap('two');
  } else if (e.code === 'Escape') {
    finish();
  }
});

function onTap(kind: TapKind): void {
  if (root.dataset.screen !== 'play' || pausedAt !== null) return;
  const outcome = applyTap(state, kind, performance.now());
  if (!firstTapSeen && outcome.type !== 'hurried') {
    firstTapSeen = true;
    hideNote();
  }

  switch (outcome.type) {
    case 'count':
      scene.addMote(outcome.count);
      audio.play(`tap${outcome.count}` as 'tap1', 0.5);
      renderTicks(outcome.count);
      haptic(8);
      break;
    case 'five':
      scene.completeFive();
      audio.play('five', 0.7);
      audio.swell();
      renderTicks(5);
      setTimeout(() => renderTicks(state.count), 1800);
      haptic([8, 60, 14]);
      if (cue >= 2) unguided.sets += 1;
      if (state.stats.sets === 1) showNote('Five. Begin again at one.', 3500);
      break;
    case 'miss':
      scene.dropRow(outcome.lost);
      if (cue >= 2) unguided.misses += 1;
      audio.play('miss', 0.45);
      renderTicks(0);
      haptic(20);
      showNote(
        outcome.reason === 'missed-five'
          ? 'That was five. Use two fingers on five. Begin again at one.'
          : 'Two fingers only on five. Begin again at one.',
        4200,
      );
      break;
    case 'hurried':
      scene.shiver();
      showNote('Slower. One tap for each breath out.', 2600);
      break;
  }
}

function renderTicks(count: number): void {
  ticks.forEach((tick, i) => tick.classList.toggle('on', i < count));
  ticks[4].classList.toggle('five', count === 5);
}

function haptic(pattern: number | number[]): void {
  if ('vibrate' in navigator) navigator.vibrate(pattern);
}

function showNote(text: string, ms: number): void {
  note.textContent = text;
  note.classList.add('show');
  clearTimeout(noteTimer);
  noteTimer = window.setTimeout(hideNote, ms);
}

function hideNote(): void {
  note.classList.remove('show');
}

// ——— summary ———

function finish(): void {
  if (root.dataset.screen !== 'play') return;
  clearInterval(clockTimer);
  audio.stopBed();
  const ms = Math.min(elapsed(), minutes * 60000);
  const summary = summarize(state.stats, ms);

  const history = readHistory();
  history.sessions += 1;
  history.sets += summary.sets;
  localStorage.setItem(STORAGE_KEY, JSON.stringify(history));

  $('#br-s-sets').textContent = String(summary.sets);
  const unguidedTries = unguided.sets + unguided.misses;
  $('#br-s-unguided').textContent = unguidedTries === 0 ? '—' : `${Math.round((unguided.sets / unguidedTries) * 100)}%`;
  $('#br-s-accuracy').textContent = summary.accuracy === null ? '—' : `${Math.round(summary.accuracy * 100)}%`;
  $('#br-s-pace').textContent = summary.perMinute === null ? '—' : summary.perMinute.toFixed(1);
  $('#br-s-run').textContent = String(summary.bestRun);
  const mins = Math.max(1, Math.round(ms / 60000));
  $('#br-end-line').textContent =
    summary.sets === 0
      ? `${mins} ${mins === 1 ? 'minute' : 'minutes'} of practice. The count gets easier with time.`
      : `${summary.sets} ${summary.sets === 1 ? 'light' : 'lights'} in the sky after ${mins} ${mins === 1 ? 'minute' : 'minutes'}.`;
  $('#br-history').textContent = `${history.sessions} ${history.sessions === 1 ? 'session' : 'sessions'} · ${history.sets} ${history.sets === 1 ? 'set' : 'sets'} of five, all time`;
  hideNote();
  setScreen('end');
}

function readHistory(): { sessions: number; sets: number } {
  try {
    const value = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '');
    if (typeof value.sessions === 'number' && typeof value.sets === 'number') return value;
  } catch {
    // First visit, or storage was cleared.
  }
  return { sessions: 0, sets: 0 };
}
