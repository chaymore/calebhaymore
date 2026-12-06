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
from PIL import Image
from trimesh.graph import connected_components

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
source = trimesh.load(root / 'Caleb.obj', force='mesh', process=False)
tex = np.asarray(Image.open(root / 'Caleb.1001.jpg').convert('RGB')) / 255.

# Head space. A similarity transform fitted so this scan's pupils and lip line
# land on the landmarks the renderer is built around: eye centres
# (-.170,.486) and (.268,.486) with the cornea at z=.6, and the lips near
# (.03,.016,.70). Face points +z, up is +y. Refit if the scan changes.
ROTATION = np.array([
    [0.32857174490950447, 0.5068379297975385, 0.7969667002865729],
    [0.030646346145250733, 0.8376505959507571, -0.5453460191211509],
    [-0.9439816788026497, 0.2036094104453093, 0.259695587299909],
])
SCALE = 2.9334332090023922
OFFSET = np.array([4.672950018904578, -2.6873805559883346, 1.70719332248136])
MOUTH = [0.041, -0.006, 0.691]   # measured closed lip line centre and depth

def to_head(p):
    return (p @ ROTATION.T) * SCALE + OFFSET

def texture(uv):
    h, w = tex.shape[:2]
    return tex[((1 - uv[:, 1]) * (h - 1)).astype(int).clip(0, h - 1),
               (uv[:, 0] * (w - 1)).astype(int).clip(0, w - 1)]

vertices = to_head(source.vertices)
tri = vertices[source.faces]
centre = tri.mean(axis=1)

def neck_cut(z):
    """Height of the slanted plane under the jaw: high at the nape, low at the throat.
    Everything below it is the shirt collar and ragged scan edge."""
    return 0.0 - .5 * (z + .6) / .85

keep = centre[:, 1] > neck_cut(centre[:, 2])
# A reconstruction fin rises off the crown behind the head.
keep &= ~((centre[:, 1] > 1.28) & (centre[:, 2] < .2))

# Keep only the main connected piece. Seams duplicate vertices in the OBJ, so
# connectivity is measured on a position-welded copy with the same face order.
welded = trimesh.Trimesh(source.vertices, source.faces, process=False)
welded.merge_vertices(merge_tex=True, merge_norm=True)
assert len(welded.faces) == len(source.faces)
kept = np.flatnonzero(keep)
labels = np.full(len(welded.vertices), -1)
sub = welded.faces[kept]
for i, group in enumerate(connected_components(np.vstack([sub[:, [0, 1]], sub[:, [1, 2]]]),
                                              nodes=np.unique(sub))):
    labels[group] = i
face_label = labels[sub[:, 0]]
main = np.bincount(face_label).argmax()
kept = kept[face_label == main]

mesh = trimesh.Trimesh(vertices, source.faces[kept], process=False)
uvs = source.visual.uv[source.faces[kept]]   # per-corner UVs, aligned with mesh.faces

# The camera frames the head more closely than the old shoulders bust, so the
# surface carries about 1.6x the old dot density.
count = int(mesh.area * 18500)
rng_seed = 37
p, fi = trimesh.sample.sample_surface_even(mesh, count, seed=rng_seed)
bary = trimesh.triangles.points_to_barycentric(mesh.triangles[fi], p)
uv = (uvs[fi] * bary[:, :, None]).sum(axis=1)
n = (mesh.vertex_normals[mesh.faces[fi]] * bary[:, :, None]).sum(axis=1)
n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-8)
luma = texture(uv) @ np.array([.2126, .7152, .0722])

# The renderer sizes dots from luminance and was tuned on the previous scan's
# tone. Map this scan's luminance ranks onto that curve: hair stays dark, skin
# stays light, and local contrast (brows, lashes, lips) is kept in order.
OLD_TONE = np.array([0, .101, .303, .626, .788, .914, 1.])
OLD_RANKS = np.array([0, .05, .25, .5, .75, .95, 1.])
ranks = np.argsort(np.argsort(luma)) / (len(luma) - 1)
luma = np.interp(ranks, OLD_RANKS, OLD_TONE)

# Fade the neck toward the cut by removing samples, never by turning dots gray.
fade = np.clip((p[:, 1] - neck_cut(p[:, 2])) / .35, 0, 1)
fade = fade * fade * (3 - 2 * fade)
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
