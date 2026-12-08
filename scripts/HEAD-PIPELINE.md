# Rebuilding the portrait

Requires Python with numpy, pillow, scipy, trimesh, and fast-simplification.

`head_scan.py` holds the placement and crop that every style shares. `prepare-head.py` builds the stipples; `prepare-head-mesh.py` builds the solid mesh for the plaster, ink, and photo styles.

1. Put the private scan files, `Caleb.obj` and `Caleb.1001.jpg`, in a working directory outside the repository.
2. Run `python prepare-head.py MODEL_DIRECTORY public/head`.
3. The script places the scan in head space with a fixed similarity transform (`ROTATION`, `SCALE`, `OFFSET`). The transform puts the pupils on the rig's eye centres, (-.170, .486) and (.268, .486) with the cornea at z = .6, and the lips near (.03, .016, .70). `MOUTH` records the measured lip-line centre and depth.
4. The script removes the shirt collar with a slanted plane under the jaw (`neck_cut`), removes a reconstruction fin on the crown, and keeps the largest connected piece.
5. The script samples the surface evenly, rank-maps texture luminance onto the previous scan's tone curve, fades the neck toward the cut, and writes quantized version-2 bust assets. It decimates the occluding surface to 30,000 triangles. Fixed seeds make rebuilds identical.
6. If the scan changes, refit the transform: render the scan face-on, mark the pupils and lip centre, and solve a similarity transform onto the targets above. Then re-measure `MOUTH_FIT` in `src/scripts/portrait-mouth.ts`, or calibrate it with `?mouth` on the site.
7. Run `python prepare-head-mesh.py MODEL_DIRECTORY public/head public/head/head-texture.jpg` for the solid styles. Leave off the last argument to skip writing the colour texture.
8. Build the website and visually check front, profiles, back, mobile, an open mouth, and both rendering modes, then `/portrait-lab` for the other styles. Opening Ask Caleb should hold the bust facing the camera.

The scan stays outside the repository. Public assets contain only the cropped head and neck. See `docs/HEAD-PORTRAIT.md` for the binary format.
