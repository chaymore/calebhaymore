import test from 'node:test';
import assert from 'node:assert/strict';
import { coverScale, coverView, clampView, panRange, centreOf, zoomView, lerpView, mouthFrames, nextBlink } from '../src/scripts/scene/geometry.ts';

const painting = { width: 3840, height: 1648 };
const phone = { width: 390, height: 844 };
const desk = { width: 1440, height: 900 };

test('the painting always covers the viewport', () => {
  for (const vp of [phone, desk, { width: 3000, height: 600 }]) {
    const v = coverView(vp, painting, .3);
    assert.ok(v.x <= 0 && v.y <= 0);
    assert.ok(v.x + painting.width * v.scale >= vp.width - 1e-6);
    assert.ok(v.y + painting.height * v.scale >= vp.height - 1e-6);
  }
});

test('phones pan across most of the painting', () => {
  assert.ok(panRange(phone, painting) > phone.width * 3);
  assert.equal(coverScale(phone, painting), phone.height / painting.height);
});

test('the view centres on the requested point when the edges allow', () => {
  const v = coverView(phone, painting, .4);
  assert.ok(Math.abs(centreOf(v, phone, painting) - .4) < 1e-9);
  const edge = coverView(phone, painting, 0);
  assert.equal(edge.x, 0);
});

test('a zoom puts the target point at the requested screen point', () => {
  const v = zoomView(desk, painting, .26, .48, 6, 700, 400);
  assert.ok(Math.abs(v.x + .26 * painting.width * v.scale - 700) < 1e-6);
  assert.ok(Math.abs(v.y + .48 * painting.height * v.scale - 400) < 1e-6);
});

test('lerpView starts and ends on its views', () => {
  const a = coverView(desk, painting, .5), b = zoomView(desk, painting, .6, .6, 6);
  for (const [t, want] of [[0, a], [1, b]]) {
    const v = lerpView(a, b, t, desk);
    for (const k of ['x', 'y', 'scale']) assert.ok(Math.abs(v[k] - want[k]) < 1e-6);
  }
  const mid = lerpView(a, b, .5, desk);
  assert.ok(Math.abs(mid.scale - Math.sqrt(a.scale * b.scale)) < 1e-9);
});

test('clampView leaves a valid view alone', () => {
  const v = coverView(desk, painting, .5);
  assert.deepEqual(clampView(v, desk, painting), v);
});

test('mouth frames: closed at rest, "ah" when open, "oo" when round', () => {
  assert.deepEqual(mouthFrames({ open: 0, round: 0, wide: 0 }), { m1: 0, m2: 0, m3: 0 });
  const ah = mouthFrames({ open: .85, round: 0, wide: .15 });
  assert.equal(ah.m2, 1); assert.equal(ah.m3, 0);
  const oo = mouthFrames({ open: .7, round: .85, wide: 0 });
  assert.equal(oo.m3, 1); assert.ok(oo.m2 < .2);
  const slight = mouthFrames({ open: .2, round: 0, wide: .4 });
  assert.ok(slight.m1 > .5 && slight.m2 === 0);
});

test('blinks come every few seconds', () => {
  assert.equal(nextBlink(() => .05), .25);
  assert.ok(nextBlink(() => .5) >= 2.5 && nextBlink(() => .99) <= 6);
});
