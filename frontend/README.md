# Shagun Ledger – Frontend

Mobile-first React (Vite) + Tailwind CSS v4 website.

## Run it
```bash
cd frontend
npm install
npm run dev        # open the link it prints; use phone size in browser dev tools
```

## Look & feel
- Festive night theme: swaying marigold garland, twinkling string lights, glowing diya, shimmering gold title.
- Falling snow + marigold petals that pile up at the bottom; move the mouse / finger to push them (`src/components/Snowfall.jsx`).
- ❄️ button: snow on/off, amount slider, sweep the pile (saved in the browser).
- Responsive: bottom tab bar on phones, top nav + two-column layouts on PC. Respects 'reduce motion'.

- Family scene (`src/components/FamilyScene.jsx`): the elders hand the envelope to the couple; drag it away and they get sad, put it back and they cheer.
- 🔊 Music button: original winter-festive music box + sleigh bells and sound effects, generated live in `src/sound.js` (no audio files, starts muted).

## Screens (src/screens)
- **Scan** – take a photo / upload from gallery → sends to the AI
- **Review** – one card per envelope; fields with confidence < 0.7 are yellow; all fields editable; Save
- **Ledger** – all gifts with total and search (name, native name, place, event, amount)

## Connecting to the backend
All backend calls are in `src/api.js` and follow `ai/README.md` (`extract.handler`).
Create `frontend/.env.local` (git-ignored, never pushed):
```
VITE_API_URL=https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod
VITE_SCAN_PATH=scan
```
- Scan sends `POST {VITE_API_URL}/{VITE_SCAN_PATH}` with `{image: data-URL JPEG (resized to 1600 px), kind: "envelope", mime_type}`.
- The Lambda must return CORS headers (extract.handler already does).
- Review highlights fields under 0.7 confidence or listed in `checks.low_confidence`, and shows `checks.issues`.
- Saved gifts stay in the browser until a gifts endpoint exists (`VITE_GIFTS_PATH`).
- Without `VITE_API_URL` the app runs in demo mode with sample data.
