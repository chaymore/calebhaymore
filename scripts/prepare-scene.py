"""Build the home-page painting assets in public/scene/ from the generated source art.

Usage: python scripts/prepare-scene.py ART_DIR

ART_DIR holds the generated images (see scripts/SCENE-PIPELINE.md):
  base.png          the full painting, 3840x1648, fisherman seen from behind
  edit_remove.png   crop (2008, 588, 3032, 1612) of base with the fisherman painted out
  edit_turn2b.png   the same crop with the fisherman turned to look back
  mask_water.png    white water, black everything else (full painting size)
  mask_sky.png      white sky, black everything else
  close.png         the conversation close-up, 2560x1440
  crop_face.png     close-up crop (1749, 384, 2261, 896) upscaled to 1024
  face_m1/m2/m3.png crop_face edits: lips parted, "ah", "oo"
  face_blink.png    crop_face edit with the eyes closed
  door_closed.png   crop (240, 360, 1264, 1384) of the painting with a closed cabin door added
  door_ajar.png     door_closed edited so the door stands a hand's width open, light in the gap
  door_open.png     door_closed edited so the door is wide open and lamplight spills on the grass

Every edit is pasted back only inside a feathered mask of what changed, so the rest of
the painting stays pixel-identical to the original.
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

ART = Path(sys.argv[1])
OUT = Path(__file__).resolve().parent.parent / 'public' / 'scene'
OUT.mkdir(parents=True, exist_ok=True)

CROP = (2008, 588)          # fisherman crop origin in the painting
FACE = (1749, 384, 2261, 896)  # face crop in the close-up (512 px, edited at 1024)
DOOR = (240, 360)           # cabin crop origin in the painting


def load(name):
    return np.asarray(Image.open(ART / name).convert('RGB')).astype(np.float32)


def diff(a, b):
    return np.abs(a - b).max(-1)


def feather(mask, grow, blur):
    mask = ndimage.binary_dilation(mask, iterations=grow) if grow else mask
    return np.clip(ndimage.gaussian_filter(mask.astype(np.float32), blur) * 1.15, 0, 1)


def keep_blobs(mask, min_size):
    labels, count = ndimage.label(mask)
    sizes = ndimage.sum(mask, labels, range(1, count + 1))
    return np.isin(labels, [i + 1 for i, s in enumerate(sizes) if s >= min_size])


def bbox(alpha, pad=2):
    ys, xs = np.nonzero(alpha > 1 / 255)
    h, w = alpha.shape
    return int(max(0, xs.min() - pad)), int(max(0, ys.min() - pad)), int(min(w, xs.max() + pad + 1)), int(min(h, ys.max() + pad + 1))


def rgba(rgb, alpha, box):
    x0, y0, x1, y1 = box
    a = (alpha[y0:y1, x0:x1, None] * 255).round()
    return Image.fromarray(np.concatenate([rgb[y0:y1, x0:x1], a], -1).astype(np.uint8), 'RGBA')


def save_jpg(rgb, name, width, quality=84):
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    if width != img.width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    img.save(OUT / name, quality=quality, optimize=True, progressive=True)


meta = {'version': 1}

# Painting: the fisherman lives in overlays, so the base layer is the clean plate.
base = load('base.png')
H, W = base.shape[:2]
x, y = CROP
crop = base[y:y + 1024, x:x + 1024]
clean = load('edit_remove.png')
turn = load('edit_turn2b.png')
region = np.zeros((1024, 1024), bool)
region[370:740, 370:900] = True  # the man, his rod and the line, with margin
changed = ((diff(crop, clean) > 45) | (diff(turn, clean) > 45)) & region
alpha = feather(keep_blobs(changed, 12), 5, 2.5) * region
plate = base.copy()
plate[y:y + 1024, x:x + 1024] = crop * (1 - alpha[..., None]) + clean * alpha[..., None]

# Cabin door: the closed door goes into the plate; ajar and open are overlays for the hover.
dx, dy = DOOR
cabin = plate[dy:dy + 1024, dx:dx + 1024].copy()
closed, ajar, opened = (load(f'door_{n}.png') for n in ('closed', 'ajar', 'open'))
door_box = np.zeros((1024, 1024), bool)
door_box[372:626, 312:462] = True  # frame, door and the stone step
door_alpha = feather(ndimage.binary_fill_holes(ndimage.binary_closing((diff(closed, cabin) > 30) & door_box, iterations=4)), 4, 2.5) * feather(door_box, 0, 2)
cabin = cabin * (1 - door_alpha[..., None]) + closed * door_alpha[..., None]
plate[dy:dy + 1024, dx:dx + 1024] = cabin
spill = np.zeros((1024, 1024), np.float32)
spill[372:790, 250:640] = 1
spill = ndimage.gaussian_filter(spill, 22)  # soft-edged area around the doorway
light_alpha = np.clip((np.maximum(diff(ajar, closed), diff(opened, closed)) - 14) / 30, 0, 1)
light_alpha = np.maximum(ndimage.gaussian_filter(light_alpha, 3), door_alpha * door_box) * spill
light_alpha = np.clip(light_alpha * 1.1, 0, 1)
dbox = bbox(light_alpha)
rgba(ajar, light_alpha, dbox).save(OUT / 'door-ajar.webp', quality=90)
rgba(opened, light_alpha, dbox).save(OUT / 'door-open.webp', quality=90)
ys, xs = np.nonzero(door_alpha > .5)
meta['door'] = {'x': dx + dbox[0], 'y': dy + dbox[1], 'width': dbox[2] - dbox[0], 'height': dbox[3] - dbox[1],
                'centre': {'x': int(dx + xs.mean()), 'y': int(dy + ys.mean())}}

for width in (3840, 1920):
    save_jpg(plate, f'painting-{width}.jpg', width)
box = bbox(alpha)
rgba(crop, alpha, box).save(OUT / 'fisher-back.webp', quality=90)
rgba(turn, alpha, box).save(OUT / 'fisher-turn.webp', quality=90)
meta['painting'] = {'width': W, 'height': H}
meta['fisher'] = {'x': x + box[0], 'y': y + box[1], 'width': box[2] - box[0], 'height': box[3] - box[1]}

# Water and sky: R = water, G = sky, at a quarter of the painting width.
def region_mask(name, largest):
    m = np.asarray(Image.open(ART / name).convert('L').resize((W, H), Image.LANCZOS)) > 128
    if largest:
        labels, count = ndimage.label(m)
        sizes = ndimage.sum(m, labels, range(1, count + 1))
        m = labels == (np.argmax(sizes) + 1)
    m = ndimage.binary_erosion(m, iterations=6)
    return ndimage.gaussian_filter(m.astype(np.float32), 3)

water = region_mask('mask_water.png', False)
sky = region_mask('mask_sky.png', True)
fisher = np.zeros((H, W), np.float32)
fisher[y:y + 1024, x:x + 1024] = ndimage.binary_dilation(alpha > .02, iterations=20)
water *= 1 - fisher  # keep the shoreline under the fisherman still
masks = np.stack([water, sky, np.zeros_like(water)], -1) * 255
Image.fromarray(masks.astype(np.uint8)).resize((W // 4, H // 4), Image.LANCZOS).save(OUT / 'masks.png', optimize=True)

# Close-up and face frames.
close = load('close.png')
CH, CW = close.shape[:2]
for width in (2560, 1280):
    save_jpg(close, f'close-{width}.jpg', width, 86)
meta['close'] = {'width': CW, 'height': CH}
fx0, fy0, fx1, fy1 = FACE
small = lambda name: np.asarray(Image.open(ART / name).convert('RGB').resize((fx1 - fx0, fy1 - fy0), Image.LANCZOS)).astype(np.float32)
face = close[fy0:fy1, fx0:fx1]
frames = {name: small(f'face_{name}.png') for name in ('m1', 'm2', 'm3', 'blink')}
rows = np.arange(face.shape[0])[:, None] * np.ones((1, face.shape[1]))
lower, upper = rows > 185, rows < 185
mouth_alpha = feather(keep_blobs(np.any([diff(frames[k], face) > 28 for k in ('m1', 'm2', 'm3')], 0) & lower, 20), 8, 5) * lower
eye_alpha = feather(keep_blobs((diff(frames['blink'], face) > 28) & upper, 20), 6, 4) * upper
meta['face'] = {}
for name, a in (('m1', mouth_alpha), ('m2', mouth_alpha), ('m3', mouth_alpha), ('blink', eye_alpha)):
    b = bbox(a)
    rgba(frames[name], a, b).save(OUT / f'face-{name}.webp', quality=92)
    meta['face'][name] = {'x': fx0 + b[0], 'y': fy0 + b[1], 'width': b[2] - b[0], 'height': b[3] - b[1]}

(OUT / 'scene.json').write_text(json.dumps(meta, indent=1) + '\n')
print(json.dumps(meta))
for f in sorted(OUT.iterdir()):
    print(f.name, f.stat().st_size // 1024, 'KB')
