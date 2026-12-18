// All backend calls live here. When Gokul shares the API URL, put it in
// frontend/.env.local as:  VITE_API_URL=https://xxxx.execute-api.region.amazonaws.com
// (.env.local is git-ignored, so the URL never needs to be committed.)
import { FAKE_SCAN_RESULT } from './fakeData'

const API_URL = import.meta.env.VITE_API_URL

const wait = (ms) => new Promise((r) => setTimeout(r, ms))

// Send one envelope photo, get back { envelopes: [...] }
export async function scanEnvelope(file) {
  if (!API_URL) {
    await wait(1200) // pretend the AI is reading it
    return structuredClone(FAKE_SCAN_RESULT)
  }
  // TODO (step 4): match whatever shape Gokul's endpoint expects.
  const body = new FormData()
  body.append('image', file)
  const res = await fetch(`${API_URL}/scan`, { method: 'POST', body })
  if (!res.ok) throw new Error(`Scan failed (${res.status})`)
  return res.json()
}

// Save reviewed envelopes to the ledger
export async function saveGifts(gifts) {
  if (!API_URL) {
    await wait(400)
    return { ok: true }
  }
  const res = await fetch(`${API_URL}/gifts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ gifts }),
  })
  if (!res.ok) throw new Error(`Save failed (${res.status})`)
  return res.json()
}
