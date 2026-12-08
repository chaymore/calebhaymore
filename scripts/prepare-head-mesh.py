"""Build the solid head mesh used by the plaster, ink, and photo portrait styles.

Usage: python prepare-head-mesh.py MODEL_DIRECTORY public/head [TEXTURE_OUTPUT]

Writes head-mesh.json and head-mesh.bin to the output directory. With
TEXTURE_OUTPUT, also writes a 4096 px JPEG of the colour texture for the photo
style. The texture is a full photograph of Caleb's face: publish it only on purpose.

head-mesh.bin, little-endian, blocks in this order (each starts on a 4-byte boundary):
  position  int16  x3 per vertex, head space * 8192
  uv        uint16 x2 per vertex, texture coordinate * 65535 (v up, as in OBJ)
  normal    int8   x4 per vertex, smooth unit normal * 127, then padding
  shade     uint8  x4 per vertex: texture luminance, ambient occlusion, neck fade, padding
  index     uint32 x3 per triangle
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter
from scipy.sparse import coo_matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from head_scan import load, neck_cut, neck_fade, sample_texture  # noqa: E402
import trimesh  # noqa: E402

root, out = Path(sys.argv[1]), Path(sys.argv[2])
texture_out = Path(sys.argv[3]) if len(sys.argv) > 3 else None
out.mkdir(parents=True, exist_ok=True)
mesh, vertex_uv, tex = load(root)
small = np.asarray(Image.fromarray((tex * 255).astype(np.uint8)).resize((1024, 1024), Image.BOX)) / 255.
LUMA = np.array([.2126, .7152, .0722])

# Drop vertices no kept face uses. The OBJ splits vertices at UV seams, so each
# vertex has exactly one UV.
used = np.unique(mesh.faces)
remap = np.full(len(mesh.vertices), -1)
remap[used] = np.arange(len(used))
faces = remap[mesh.faces]
position = mesh.vertices[used].copy()
uv = vertex_uv[used].copy()


def weld(position):
    """Index shared by vertices at the same place (UV seams split them in the OBJ)."""
    return np.unique(np.round(position * 1e5).astype(np.int64), axis=0, return_inverse=True)[1].ravel()


def adjacency_of(key, faces):
    k = key.max() + 1
    edges = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    a, b = key[edges[:, 0]], key[edges[:, 1]]
    m = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), shape=(k, k)).tocsr()
    m.data[:] = 1
    return m, np.asarray(m.sum(axis=1)).ravel()


# --- Fill holes --------------------------------------------------------------
# Removing the reconstruction fin leaves an opening in the crown, and the scan
# has a thin slit at the back of the head. Each opening (but the neck cut) gets
# a patch: rings drawn in from the rim, lifted onto a quadratic surface fitted
# to the scalp around it, coloured with one hair sample so the texture never smears.
key = weld(position)
edge_count = {}
for f in key[faces]:
    for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
        e = (min(a, b), max(a, b))
        edge_count[e] = edge_count.get(e, 0) + 1
rim_edges = [e for e, n in edge_count.items() if n == 1]
neighbours = {}
for a, b in rim_edges:
    neighbours.setdefault(a, []).append(b)
    neighbours.setdefault(b, []).append(a)
representative = np.zeros(key.max() + 1, int)
representative[key] = np.arange(len(key))
rim_vertices = representative[np.unique(np.array(rim_edges))]   # vertex indices stay valid as patches are appended
loops, seen, filled = [], set(), []
for start in neighbours:
    if start in seen or len(neighbours[start]) != 2:
        continue
    loop, previous, current = [start], None, start
    while True:
        seen.add(current)
        options = [n for n in neighbours[current] if n != previous]
        if not options or len(neighbours[current]) != 2:
            loop = None
            break
        previous, current = current, options[0]
        if current == start:
            break
        loop.append(current)
    if loop:
        loops.append(np.array(loop))

for loop in loops:
    rim = position[representative[loop]]
    # The neck cut stays open: the styles fade it to white.
    if np.mean(np.abs(rim[:, 1] - neck_cut(rim[:, 2]))) < .05:
        continue
    centre = rim.mean(axis=0)
    # Fit the scalp around the opening as a quadratic height field over the
    # opening's own plane, then lift the patch onto it.
    reach = np.linalg.norm(rim - centre, axis=1).max()
    near = position[(np.linalg.norm(position - centre, axis=1) < reach + .2)]
    # The opening faces along the surface normal around it. (A thin slit's rim is
    # nearly a line, so a plane fitted to the rim alone would tilt at random.)
    ring_faces = np.isin(faces, representative[loop]).any(axis=1)
    t = position[faces[ring_faces]]
    axis = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).sum(axis=0)
    axis /= np.linalg.norm(axis)
    if axis @ (centre - position.mean(axis=0)) < 0:
        axis = -axis
    e1 = np.cross(axis, [0, 0, 1.] if abs(axis[2]) < .9 else [1., 0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(axis, e1)
    def local(p):
        q = p - centre
        return q @ e1, q @ e2, q @ axis
    u, v, h = local(near)
    outward = h > -.05   # the scalp, not the far side of the head
    terms = lambda u, v: np.column_stack([np.ones_like(u), u, v, u * u, u * v, v * v])
    coef = np.linalg.lstsq(terms(u[outward], v[outward]), h[outward], rcond=None)[0]
    rings = max(4, int(reach / .03))
    n = len(loop)
    grid = [rim]
    for j in range(1, rings):
        ring = rim + (centre - rim) * (j / rings)
        ru, rv, _ = local(ring)
        grid.append(centre + np.outer(ru, e1) + np.outer(rv, e2) + np.outer(terms(ru, rv) @ coef, axis))
    tip = centre + axis * coef[0]
    # One mid-tone hair sample for the whole patch.
    rim_uv = uv[representative[loop]]
    rim_luma = sample_texture(small, rim_uv) @ LUMA
    patch_uv = rim_uv[np.argsort(rim_luma)[len(rim_luma) // 2]]
    base = len(position)
    points = np.vstack(grid + [tip[None]])
    position = np.vstack([position, points])
    uv = np.vstack([uv, np.repeat(patch_uv[None], len(points), axis=0)])
    new = []
    for j in range(rings - 1):
        for i in range(n):
            a, b = base + j * n + i, base + j * n + (i + 1) % n
            c, d = a + n, b + n
            new += [[a, b, d], [a, d, c]]
    last = base + (rings - 1) * n
    new += [[last + i, last + (i + 1) % n, len(position) - 1] for i in range(n)]
    new = np.array(new)
    # Face the patch outward, along the opening's axis.
    t = position[new]
    out_normal = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    if np.mean(out_normal @ axis) < 0:
        new = new[:, [0, 2, 1]]
    faces = np.vstack([faces, new])
    filled.append(representative[loop])
    print(f'filled opening: {n} rim vertices, {len(new)} triangles')

# --- Smooth the hair ---------------------------------------------------------
# The scanned hair is lumpy. Colour hides that in the photo style, but plaster
# and ink light it bare. Brows and lashes are dark too, so the hair mask also
# needs the vertex to sit above the forehead or behind the face.
key = weld(position)
adjacency, degree = adjacency_of(key, faces)
k = key.max() + 1
luma = sample_texture(small, uv) @ LUMA
dark = np.zeros(k); np.maximum.at(dark, key, 1 - np.clip((luma - .26) / .2, 0, 1))
place = np.zeros(k); np.maximum.at(place, key, np.clip((position[:, 1] - .68) / .12, 0, 1) + np.clip((.3 - position[:, 2]) / .15, 0, 1))
hair = dark * np.clip(place, 0, 1)
# Hold the open neck rim where it is. Patched rims move with their patches.
rim_keys = np.zeros(k, bool)
rim_keys[key[np.setdiff1d(rim_vertices, np.concatenate(filled) if filled else [])]] = True
unique_position = np.zeros((k, 3)); unique_position[key] = position
# Hair relaxes fully; the skin gets a light pass that removes scan noise but keeps features.
strength = np.maximum(hair, .3) * ~rim_keys
for _ in range(45):   # Taubin smoothing: shrink, then grow, so the head keeps its size
    for factor in (.5, -.53):
        mean = adjacency @ unique_position / np.maximum(degree[:, None], 1)
        unique_position += (factor * strength)[:, None] * (mean - unique_position)
position = unique_position[key]

# --- Normals, occlusion, fade --------------------------------------------------
tri = position[faces]
face_normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])   # area weighted
accum = np.zeros((k, 3))
for corner in range(3):
    np.add.at(accum, key[faces[:, corner]], face_normal)
smooth = accum / np.maximum(np.linalg.norm(accum, axis=1)[:, None], 1e-9)
for _ in range(30):   # finer hair texture than the shape keeps; soften its lighting too
    mean = adjacency @ smooth / np.maximum(degree[:, None], 1)
    smooth += hair[:, None] * (mean - smooth)
    smooth /= np.maximum(np.linalg.norm(smooth, axis=1)[:, None], 1e-9)
normal = smooth[key]

# Ambient occlusion: for many directions all around, test whether the head
# blocks the view of each vertex. Depth maps are splatted from dense surface
# samples, which is quick and robust to small holes.
solid = trimesh.Trimesh(position, faces, process=False)
rng = np.random.default_rng(7)
dense, _ = trimesh.sample.sample_surface_even(solid, 900000, seed=11)
directions = rng.normal(size=(96, 3))
directions /= np.linalg.norm(directions, axis=1)[:, None]
res, lo, hi = 640, position.min(axis=0) - .05, position.max(axis=0) + .05
span = (hi - lo).max()
lit = np.zeros(len(position))
weight = np.zeros(len(position))
for d in directions:
    a = np.array([0, 1, 0]) if abs(d[1]) < .9 else np.array([1, 0, 0])
    e1 = np.cross(a, d); e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)

    def project(p):
        q = p - (lo + hi) / 2
        x = ((q @ e1) / span + .5) * (res - 1)
        y = ((q @ e2) / span + .5) * (res - 1)
        return x.astype(int).clip(0, res - 1), y.astype(int).clip(0, res - 1), q @ d
    x, y, z = project(dense)
    depth = np.full((res, res), -np.inf)
    np.maximum.at(depth, (y, x), z)
    depth = maximum_filter(depth, size=3)   # close pinholes between splats
    vx, vy, vz = project(position)
    cos = normal @ d
    facing = cos > 0
    lit += facing * (vz >= depth[vy, vx] - .025) * cos
    weight += facing * cos
ao = np.clip(np.where(weight > 0, lit / np.maximum(weight, 1e-9), 1.), 0, 1)
fade = neck_fade(position)

# --- Write -------------------------------------------------------------------
blocks = [
    np.rint(position * 8192).astype('<i2'),
    np.rint(np.clip(uv, 0, 1) * 65535).astype('<u2'),
    np.column_stack([np.rint(normal * 127), np.zeros(len(normal))]).astype('i1'),
    np.rint(np.column_stack([luma, ao, fade, np.zeros(len(luma))]) * 255).astype('u1'),
    faces.astype('<u4'),
]
assert np.max(abs(blocks[0])) <= 32767
payload = b''
for block in blocks:
    raw = block.tobytes()
    payload += raw + b'\0' * (-len(raw) % 4)
(out / 'head-mesh.bin').write_bytes(payload)
meta = dict(version=1, vertices=len(position), triangles=len(faces), scale=8192)
(out / 'head-mesh.json').write_text(json.dumps(meta, indent=2) + '\n')

if texture_out:
    Image.fromarray((tex * 255).astype(np.uint8)).resize((4096, 4096), Image.LANCZOS) \
        .save(texture_out, quality=82, optimize=True, progressive=True)

print(json.dumps(dict(meta, bytes=len(payload), ao=np.percentile(ao, [5, 50, 95]).round(2).tolist())))
