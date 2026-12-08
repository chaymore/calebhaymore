"""Build the stippled bust from Caleb's December 2026 textured head scan.

Usage: python prepare-head.py MODEL_DIRECTORY public/head

MODEL_DIRECTORY holds Caleb.obj and its texture Caleb.1001.jpg. The scan stays
private; only the cropped, quantized bust assets below are published.
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from head_scan import MOUTH, load, neck_fade, sample_texture  # noqa: E402

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
mesh, vertex_uv, tex = load(root)
uvs = vertex_uv[mesh.faces]   # per-corner UVs, aligned with mesh.faces

# The camera frames the head more closely than the old shoulders bust, so the
# surface carries about 1.6x the old dot density.
count = int(mesh.area * 18500)
rng_seed = 37
p, fi = trimesh.sample.sample_surface_even(mesh, count, seed=rng_seed)
bary = trimesh.triangles.points_to_barycentric(mesh.triangles[fi], p)
uv = (uvs[fi] * bary[:, :, None]).sum(axis=1)
n = (mesh.vertex_normals[mesh.faces[fi]] * bary[:, :, None]).sum(axis=1)
n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-8)
luma = sample_texture(tex, uv) @ np.array([.2126, .7152, .0722])

# The renderer sizes dots from luminance and was tuned on the previous scan's
# tone. Map this scan's luminance ranks onto that curve: hair stays dark, skin
# stays light, and local contrast (brows, lashes, lips) is kept in order.
OLD_TONE = np.array([0, .101, .303, .626, .788, .914, 1.])
OLD_RANKS = np.array([0, .05, .25, .5, .75, .95, 1.])
ranks = np.argsort(np.argsort(luma)) / (len(luma) - 1)
luma = np.interp(ranks, OLD_RANKS, OLD_TONE)

# Fade the neck toward the cut by removing samples, never by turning dots gray.
fade = neck_fade(p)
keep_dot = np.random.default_rng(rng_seed).random(len(p)) < fade
points = np.column_stack([p[keep_dot], n[keep_dot], luma[keep_dot]])
# Shuffle keeps each quality-level prefix spatially representative.
np.random.default_rng(123).shuffle(points)
encoded = points.copy()
encoded[:, :3] *= 8192
encoded[:, 3:6] *= 32767
encoded[:, 6] *= 32767
assert np.isfinite(encoded).all() and np.max(abs(encoded)) <= 32767
np.rint(encoded).astype('<i2').tofile(out / 'bust-points.bin')

# The invisible depth surface only occludes rear-facing dots, so a decimated
# copy is enough and keeps the download small.
occluder = mesh.copy()
occluder.merge_vertices()
occluder = occluder.simplify_quadric_decimation(face_count=30000)
np.rint(occluder.vertices[occluder.faces] * 8192).astype('<i2').tofile(out / 'bust-surface.bin')

meta = dict(version=2, count=len(points), scale=8192, mouth=MOUTH,
            bounds=[points[:, :3].min(axis=0).tolist(), points[:, :3].max(axis=0).tolist()])
(out / 'bust.json').write_text(json.dumps(meta, indent=2) + '\n')
print(json.dumps(dict(meta, faces=len(mesh.faces), occluder=len(occluder.faces))))
