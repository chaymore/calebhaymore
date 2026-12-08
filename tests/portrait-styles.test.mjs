import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseStyle, PORTRAIT_STYLES, meshVertex, meshFragment } from '../src/scripts/portrait-styles.ts';
import { decodeHeadMesh, headMeshBytes } from '../src/scripts/portrait-mesh.ts';

test('unknown or missing styles fall back to dots', () => {
  assert.deepEqual(PORTRAIT_STYLES, ['dots', 'plaster', 'ink', 'photo']);
  for (const style of PORTRAIT_STYLES) assert.equal(parseStyle(style), style);
  assert.equal(parseStyle(null), 'dots');
  assert.equal(parseStyle('marble'), 'dots');
});

test('solid styles deform with the same speech rig and cut the same mouth opening', () => {
  assert.match(meshVertex, /vec3 p = speak\(position\)/);
  assert.match(meshFragment, /if \(insideMouth\(\)\) discard/);
});

test('the published head mesh decodes to a consistent, closed-index geometry', () => {
  const meta = JSON.parse(readFileSync('public/head/head-mesh.json', 'utf8'));
  const raw = readFileSync('public/head/head-mesh.bin');
  const buffer = raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength);
  assert.equal(buffer.byteLength, headMeshBytes(meta));
  const geometry = decodeHeadMesh(buffer, meta);
  assert.equal(geometry.getAttribute('position').count, meta.vertices);
  assert.equal(geometry.getIndex().count, meta.triangles * 3);
  const index = geometry.getIndex().array;
  let max = 0; for (const i of index) if (i > max) max = i;
  assert.ok(max < meta.vertices, 'every index names a vertex');
  const n = geometry.getAttribute('normal');
  for (let i = 0; i < n.count; i += 997) {
    const length = Math.hypot(n.getX(i), n.getY(i), n.getZ(i));
    assert.ok(Math.abs(length - 1) < .03, `normal ${i} is unit length`);
  }
  assert.throws(() => decodeHeadMesh(buffer.slice(4), meta), /Invalid head mesh/);
});
