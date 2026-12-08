import * as THREE from 'three';

export interface HeadMeshMeta { version: number; vertices: number; triangles: number; scale: number }

const aligned = (bytes: number) => bytes + (-bytes % 4 + 4) % 4;

/** Byte length of head-mesh.bin for this header. See scripts/prepare-head-mesh.py for the layout. */
export function headMeshBytes(meta: HeadMeshMeta): number {
  const v = meta.vertices;
  return aligned(v * 6) + aligned(v * 4) + v * 4 + v * 4 + meta.triangles * 12;
}

/** Decode head-mesh.bin into a geometry with position, uv, normal, and shading (luminance, occlusion, neck fade). */
export function decodeHeadMesh(buffer: ArrayBuffer, meta: HeadMeshMeta): THREE.BufferGeometry {
  if (meta.version !== 1 || buffer.byteLength !== headMeshBytes(meta)) throw new Error('Invalid head mesh');
  const v = meta.vertices;
  let offset = 0;
  const take = <T>(make: (o: number) => T, bytes: number) => { const view = make(offset); offset += aligned(bytes); return view; };
  const position = take(o => new Int16Array(buffer, o, v * 3), v * 6);
  const uv = take(o => new Uint16Array(buffer, o, v * 2), v * 4);
  const normal = take(o => new Int8Array(buffer, o, v * 4), v * 4);
  const shading = take(o => new Uint8Array(buffer, o, v * 4), v * 4);
  const index = take(o => new Uint32Array(buffer, o, meta.triangles * 3), meta.triangles * 12);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(Float32Array.from(position, x => x / meta.scale), 3));
  geometry.setAttribute('uv', new THREE.BufferAttribute(uv, 2, true));
  geometry.setAttribute('normal', new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(normal, 4), 3, 0, true));
  geometry.setAttribute('shading', new THREE.BufferAttribute(shading, 4, true));
  geometry.setIndex(new THREE.BufferAttribute(index, 1));
  return geometry;
}
