# The room

The home page is being rebuilt as a 3D room. This folder holds the scene source.

- `blender/build_room.py` builds the whole room from code with Blender's Python module (`pip install bpy`). It has no binary source files.
- The room is the inside of the log cabin in the home-page painting: hewn-log walls with mortar between them, a plank ceiling with beams, and an iron lantern.
- Axes: +X east (window, piano and recliner), +Y north (bookshelf and hanging scroll), -Y south (desk, certificates, wall calendar), -X west (plank door, mirror, coat rack). Z is up. Units are metres.
- Every object carries a `group` property (`bookshelf`, `piano`, `nook`, `desk`, `notebook`, `awards`, `calendar`, `door`, `mirror`, `rack`, `room`, `window`, `outside`). The website uses the group to decide what an object opens. `notebook`, `calendar` and `awards` go straight to /writing, /calendar and /competitions.
- `blender/export_spines.py` (Pillow only) draws every book in `library.py` and writes `public/room/spines/` and `src/data/books.json` for the bookshelf browser.

Render four test views, one for each wall:

```sh
python room/blender/build_room.py --out /tmp/room --stills --samples 72 --res 1440
```

Bake the light and export the model the website loads:

```sh
python room/blender/build_room.py --out /tmp/room-bake --bake
```

Then copy `room.glb`, `manifest.json` and the `*.jpg` textures into `public/room/`.
