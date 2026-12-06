# Caleb’s reconstructed portrait

Built from Caleb's December 2026 textured head scan (`Caleb.obj` with an 8K texture, `Caleb.1001.jpg`). It replaces the September 2026 reconstruction from an orbit video. The new scan has even lighting, open eyes, and sharper hair and skin detail. It covers the head and neck only, so the portrait is now framed on the head instead of head and shoulders.

The portrait uses 116,181 black stipples on white. The bust uses continuous surface sampling. Texture luminance and surface lighting subtly control dot size rather than gray color. The scan's luminance is rank-mapped onto the previous scan's tone curve, so the renderer's dot sizing still applies. An invisible, decimated surface occludes rear-facing points. The neck fades out through decreasing point density above a slanted cut under the jaw, which also removes the shirt collar. ASCII remains an optional rendering mode.

Visual reference: [Phantom’s 3D face particle system](https://tympanus.net/codrops/2025/06/30/invisible-forces-the-making-of-phantom-lands-interactive-grid-and-3d-face-particle-system/), particularly its use of contrast to retain facial features. This implementation uses Caleb’s own scan and original rendering code.

Public asset format (version 2, little-endian):

- `bust.json`: point count, position scale, bounds, and mouth center.
- `bust-points.bin`: seven int16 values per point: xyz / 8192, normal xyz / 32767, luminance / 32767.
- `bust-surface.bin`: unindexed triangle xyz positions, int16 / 8192.
- `speech-preview.mp3`: unused generic sample kept with the portrait assets. The homepage does not play it.

The source mesh and color texture remain outside the public website. Public geometry contains only the cropped head and neck. The scan was placed in head space so that its pupils and lip line land on the same landmarks the rig was built around, so the modeled eyes, lids, jaw, and mouth needed no change. Small reconstruction tufts remain on the crown: removing them opens holes in the hair.

The jaw hinges near the ears, so the chin swings down and back while the cheeks stretch with it; the lips add their own small shaping. A shared analytic lens-shaped opening in the visible points and depth surface reveals a recessed stippled mouth interior, with a pale band of upper teeth and a lighter tongue, over a white backdrop that hides the far side of the head. Each eye is a modeled eyeball with a stippled iris and pupil, clipped by analytic lids. The eyes look straight ahead, and glance for a few seconds at wherever the visitor clicks. Inside the open lids the scan's eye becomes pale sclera; a blink slides the upper lid down and turns that area into lid skin. This is a stylized rig, not a full anatomical facial model. See [voice integration](PORTRAIT-VOICE.md). Floating page navigation is deferred.

## Mouth calibration

The mouth is placed from `MOUTH_FIT` in `src/scripts/portrait-mouth.ts`: the scan's lip line (center, half width to the corners, slope), the x it is moved to (under the nose), and the modeled upper and lower lip heights. The shader levels and recenters the scan's lips onto that frame, draws the lips with the scan's own stipples, and sizes the opening to 68% of the lip width.

Open the site with `?mouth` to calibrate. With **Raw scan** on, drag the two red dots onto the corners of the mouth in the scan. Turn it off to preview the lips, use **Open** to test speech, and adjust the sliders. The URL updates as you go; **Copy link** gives a `?mouth=cx,cy,halfWidth,slope,center,upper,lower` link that previews those values for anyone, and the same numbers can be pasted into `MOUTH_FIT` to make them the default.
