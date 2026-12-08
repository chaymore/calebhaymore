import test from 'node:test';
import assert from 'node:assert/strict';
import { applyTap, createState, summarize, TapGrouper, MIN_BREATH_MS } from '../src/scripts/breath/rules.ts';

const step = MIN_BREATH_MS + 1000;
const run = (state, kinds, from = 0) => kinds.map((kind, i) => applyTap(state, kind, from + i * step));

test('four single taps then a two-finger tap completes a set', () => {
  const s = createState();
  const out = run(s, ['one', 'one', 'one', 'one', 'two']);
  assert.deepEqual(out.map((o) => o.type), ['count', 'count', 'count', 'count', 'five']);
  assert.equal(s.count, 0);
  assert.equal(s.stats.sets, 1);
  assert.equal(s.stats.breaths, 5);
});

test('a single tap on breath five is a miss and restarts the count', () => {
  const s = createState();
  const out = run(s, ['one', 'one', 'one', 'one', 'one']);
  assert.deepEqual(out[4], { type: 'miss', reason: 'missed-five', lost: 4 });
  assert.equal(s.count, 0);
  assert.equal(s.stats.misses, 1);
});

test('a two-finger tap before breath five is a miss', () => {
  const s = createState();
  const out = run(s, ['one', 'two']);
  assert.deepEqual(out[1], { type: 'miss', reason: 'early-two', lost: 1 });
  assert.equal(s.count, 0);
});

test('taps that come too fast are ignored', () => {
  const s = createState();
  applyTap(s, 'one', 0);
  assert.deepEqual(applyTap(s, 'one', 300), { type: 'hurried' });
  assert.equal(s.count, 1);
  assert.equal(s.stats.breaths, 1);
  assert.equal(applyTap(s, 'one', MIN_BREATH_MS).type, 'count');
});

test('runs track sets in a row and reset on a miss', () => {
  const s = createState();
  const set = ['one', 'one', 'one', 'one', 'two'];
  run(s, [...set, ...set, 'one', 'two', ...set]);
  assert.equal(s.stats.sets, 3);
  assert.equal(s.stats.bestRun, 2);
  assert.equal(s.stats.run, 1);
  const sum = summarize(s.stats, 120000);
  assert.equal(sum.accuracy, 3 / 4);
  assert.equal(sum.perMinute, s.stats.breaths / 2);
});

test('pointers inside the window group into a two-finger tap', async () => {
  const taps = [];
  const g = new TapGrouper((k) => taps.push(k), 30);
  g.down(1);
  g.down(2);
  await new Promise((r) => setTimeout(r, 60));
  assert.deepEqual(taps, ['two']);
  g.down(1);
  await new Promise((r) => setTimeout(r, 60));
  assert.deepEqual(taps, ['two', 'one']);
});
