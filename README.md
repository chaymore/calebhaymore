# Caleb Haymore

Astro/TypeScript personal site deployed to GitHub Pages. The home page is a painted fjord. Click the cabin to zoom into the 3D room (`/room`). Click the fisherman: he turns around, and you can ask him questions through the retrieval-grounded Q&A voice.

## Local site

```sh
npm ci
npm run dev
```

Set `PUBLIC_PORTRAIT_API_URL` to the deployed Worker URL to enable **Ask Caleb**. When it is absent, the fisherman still turns, but the chat stays closed.

## Design

Every page follows Caleb's design system (a well-bound book in a forest library): forest and paper grounds, gold hairlines and the tie-medallion ornament, Cochin headings with a Cormorant Garamond fallback, and Helvetica text. The tokens and shared pieces (running head, chapter, entries, bookplate, ribbon tag, colophon) live in `src/styles/caleb.css`.

## Portrait Q&A architecture

- The private Knowledge Wiki remains in Google Drive; the service account only sees the curated `Public Portrait Context` folder.
- Wiki pages are synchronized unless marked `portrait_access: private` (`people/` and `sources/` folders are opt-in). Always-on facts live in `portrait-worker/src/persona.ts`.
- Visitor questions and answers are saved to D1 and viewable at the Worker's `/admin/inbox`.
- `.private` and `.obsidian` folders are never traversed.
- A scheduled GitHub Action reads approved files and replaces the searchable Cloudflare D1 snapshot.
- Visitors query the D1 snapshot through a Cloudflare Worker. Google Drive is never queried at request time.
- The Worker streams a grounded answer through OpenRouter, then exposes a separate speech endpoint. The browser connects returned audio to the existing portrait mouth animation.
- Where the browser supports the Web Speech API, Ask Caleb can also take a spoken question. Only the transcript is sent to the Worker. The microphone is never connected to the mouth analyser.

See [`docs/portrait-qa.md`](docs/portrait-qa.md) for deployment, privacy, and maintenance instructions.

## Calendar booking

`/calendar` lets visitors book a 15 or 30 minute Google Meet from Caleb's Google Calendar free/busy. The same Worker serves it. See [`docs/calendar-booking.md`](docs/calendar-booking.md) for the one-time Google OAuth setup.

## Breath

`/breath` is a breath-counting exercise: tap once on each out-breath and with two fingers on every fifth. It runs fully in the browser (Three.js, Web Audio) and stores only a session count in `localStorage`. Code is in `src/scripts/breath/`; assets and how they were made are in `public/breath/` and `scripts/breath-assets/`.

## Preview URLs

Every push to a branch other than `main` builds the site and publishes it to Cloudflare (`.github/workflows/preview.yml`). The run's summary on the Actions tab lists the address. `https://calebhaymore-preview.<subdomain>.workers.dev` always shows the newest push, and each branch also gets its own address. It uses the `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` repository secrets.

## Commands

| Command | Action |
| --- | --- |
| `npm run dev` | Start Astro locally |
| `npm run build` | Build the static GitHub Pages site |
| `node --test tests/*.test.mjs` | Run portrait, booking, and breath tests |
| `cd portrait-worker && npm run typecheck` | Type-check the Worker |
| `cd portrait-worker && npm run dev` | Run the Worker with local D1 |

## Key files

- `src/components/FjordScene.astro`, `src/scripts/scene/*` — the home-page painting, panning, zooms, and the talking fisherman (see [`scripts/SCENE-PIPELINE.md`](scripts/SCENE-PIPELINE.md))
- `src/pages/room.astro`, `src/scripts/room/*` — the 3D room behind the cabin door
- `src/scripts/head-portrait.ts` — Three.js scan portrait runtime, now used only by `/portrait-lab`
- `src/scripts/portrait-styles.ts`, `src/scripts/portrait-mesh.ts`, `src/pages/portrait-lab.astro` — plaster, ink, and photo styles and the side-by-side comparison page
- `src/scripts/portrait-chat.ts` — streamed chat, browser speech input, and generated speech client
- `src/scripts/portrait-speech-input.ts` — Web Speech API session; no microphone stream and no mouth analysis
- `portrait-worker/src/index.ts` — API, retrieval, rate limiting, generation, and speech
- `src/pages/calendar.astro`, `portrait-worker/src/booking.ts`, `portrait-worker/src/slots.ts` — calendar booking
- `scripts/sync-portrait-context.mjs` — private Drive-to-D1 ingestion
- `.github/workflows/sync-portrait-context.yml` — nightly/manual synchronization
