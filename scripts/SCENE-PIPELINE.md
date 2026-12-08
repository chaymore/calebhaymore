# Home-page painting pipeline

The home page (`src/components/FjordScene.astro`) is one wide painting with two interactive parts: the cabin and the fisherman.

## Source art

All art was generated with OpenRouter image models. GPT Image 2.6 gave the best painting. The inspiration was a 19th-century Norwegian fjord painting; the scene is original.

| File | What it is | How it was made |
|---|---|---|
| `base.png` | Full painting, 3840×1648, fisherman seen from behind | Text-to-image |
| `edit_remove.png` | Crop (2008, 588) 1024² with the fisherman painted out | Edit of the crop |
| `edit_turn2b.png` | Same crop, fisherman looking back over his shoulder | Edit with face references rendered from the head scan |
| `mask_water.png`, `mask_sky.png` | Water and sky segmentation | Edit: "paint the water white, everything else black" |
| `close.png` | Conversation close-up, 2560×1440 | Image with the turned crop and scan renders as references |
| `crop_face.png` | Close-up crop (1749, 384, 2261, 896), upscaled ×2 | Crop |
| `face_m1/m2/m3.png`, `face_blink.png` | Lips parted, "ah", "oo", eyes closed | Edits of `crop_face.png` |

The source art is not in the repository. Keep it with the head-scan files.

## Build

```bash
python scripts/prepare-scene.py /path/to/art
```

Needs numpy, pillow, and scipy. It writes `public/scene/`:

- `painting-3840.jpg`, `painting-1920.jpg`: the clean plate (no fisherman).
- `fisher-back.webp`, `fisher-turn.webp`: the fisherman overlays with alpha.
- `masks.png`: red = water, green = sky. The WebGL shader moves only these areas.
- `close-2560.jpg`, `close-1280.jpg`, `face-*.webp`: the close-up and its mouth and blink patches.
- `scene.json`: sizes and overlay positions.

Every edit is pasted back only inside a feathered mask of the pixels that changed. The rest of the painting stays identical to `base.png`.

After a rebuild, change `?v=fjord-1` in `FjordScene.astro` so browsers fetch the new files.

## Runtime

- `scene/geometry.ts`: cover fit, pan limits, zoom views, mouth-frame weights (tested in `tests/scene-geometry.test.mjs`).
- `scene/painting.ts`: WebGL water shimmer and cloud drift.
- `scene/fisherman.ts`: `window.calebPortrait` for the chat. `PortraitSpeech` reads the reply audio; the mouth shape sets the opacity of each painted mouth frame. He also blinks and breathes.
- `scene/scene.ts`: panning (drag on touch, cursor on desktop, wheel, arrow keys), the phone glide from the cabin to the fisherman, the cabin zoom into `/room`, and the fisherman turn, zoom, and chat. `/?talk` opens the conversation directly.

## Cabin door

The cabin door was added after the first painting. Crop (240, 360, 1264, 1384) of the painting was edited three times with gpt-image-2.6:

1. `door_closed.png`: add a closed plank door and a stone step to the long wall.
2. `door_ajar.png`: from `door_closed.png`, the door a hand's width open with lamplight in the gap.
3. `door_open.png`: from `door_closed.png`, the door wide open, a lamplit room inside, light on the grass.

`prepare-scene.py` pastes the closed door into the plate, and writes `door-ajar.webp` and `door-open.webp` as overlays. Hovering the cabin fades in the ajar frame, then the open frame. A click zooms to `scene.door.centre`.
