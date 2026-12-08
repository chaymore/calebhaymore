"""Load Caleb's December 2026 head scan and crop it to the published head and neck.

Shared by prepare-head.py (stipple points) and prepare-head-mesh.py (solid styles),
so every portrait style uses the same placement and crop.
"""
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from trimesh.graph import connected_components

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


def neck_cut(z):
    """Height of the slanted plane under the jaw: high at the nape, low at the throat.
    Everything below it is the shirt collar and ragged scan edge."""
    return 0.0 - .5 * (z + .6) / .85


def neck_fade(p):
    """0 at the neck cut, rising smoothly to 1 at .35 above it."""
    fade = np.clip((p[:, 1] - neck_cut(p[:, 2])) / .35, 0, 1)
    return fade * fade * (3 - 2 * fade)


def load(root):
    """Return (mesh in head space, per-vertex UVs, texture as float RGB array)."""
    root = Path(root)
    source = trimesh.load(root / 'Caleb.obj', force='mesh', process=False)
    tex = np.asarray(Image.open(root / 'Caleb.1001.jpg').convert('RGB')) / 255.
    vertices = to_head(source.vertices)
    centre = vertices[source.faces].mean(axis=1)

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
    kept = kept[face_label == np.bincount(face_label).argmax()]

    mesh = trimesh.Trimesh(vertices, source.faces[kept], process=False)
    return mesh, source.visual.uv, tex


def sample_texture(tex, uv):
    h, w = tex.shape[:2]
    return tex[((1 - uv[:, 1]) * (h - 1)).astype(int).clip(0, h - 1),
               (uv[:, 0] * (w - 1)).astype(int).clip(0, w - 1)]
