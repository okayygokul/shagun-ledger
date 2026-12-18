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

## Fake data vs. real backend
Right now everything uses fake data (`src/fakeData.js`). All backend calls are in `src/api.js`.
When Gokul sends the API URL, create `frontend/.env.local` (not committed) with:
```
VITE_API_URL=https://xxxx.execute-api.ap-south-1.amazonaws.com
```
and adjust the paths in `src/api.js` (`/scan`, `/gifts`) to match his endpoints.
Saved gifts are kept in the browser (localStorage) until the backend is connected.
