# /breath assets

How the art and sound in `public/breath/` were made. Set `OPENROUTER_API_KEY` before the API steps.

| Step | Command | Output |
| --- | --- | --- |
| 1. Paint each plate | `python3 image.py google/gemini-3-pro-image <name> "<prompt>"` | 2752×1536 PNG |
| 2. Make a depth map | `python3 image.py google/gemini-3-pro-image depth_<name> "Convert this image into a monocular depth map…" <plate>.jpg` | Grayscale PNG, near = white |
| 3. Generate music | `python3 music.py google/lyria-3-pro-preview raw.mp3 "<prompt>"` | 3-minute MP3 |
| 4. Remove the beat | `python3 stretch.py raw.mp3 drone.wav 1 20 6 128` | 120 s seamless loop (Paulstretch of 0:01–0:21) |
| 5. Render the bowl tones | `python3 tones.py sfx` | `tap1–4`, `five`, `miss` WAV |

Then encode: plates to WebP at 2400 px and 1400 px (`-sm`), depth maps to 1024 px WebP with a 5 px blur, and sound to MP3.
For the salt and dunes depth maps, the sky above the horizon was set to black.

Plate style prompt (shared by all four):

> Wide cinematic landscape painting, quiet and vast. Muted, desaturated palette of warm sand, bone, ash grey and charcoal, almost monochrome. Painterly but photographic light, fine film grain, soft atmospheric haze. Low horizon, large calm sky occupying the upper half. No people, no animals, no buildings, no text, no sun disc. Composition is symmetric and calm, with a gentle path of open ground leading from the bottom center toward the horizon.

Lyria added a pulse to every track, even when asked for none. Only its calm opening was used, stretched six times.
