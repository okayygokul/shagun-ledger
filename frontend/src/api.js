// All backend calls live here.
//
// Settings come from frontend/.env.local (git-ignored, never pushed):
//   VITE_API_URL=https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod
//   VITE_SCAN_PATH=scan        (optional, the route Gokul gives the extract.handler Lambda)
//
// Request/response format follows ai/README.md (extract.handler):
//   POST {image: "data:image/jpeg;base64,...", kind: "envelope" | "invite", mime_type}
//   -> {envelopes: [{name, name_native, place, amount, amount_words, message, script,
//                    confidence: {...}, checks: {low_confidence, needs_review, issues}}]}
import { FAKE_SCAN_RESULT } from './fakeData'

const API_URL = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')
const SCAN_PATH = (import.meta.env.VITE_SCAN_PATH || 'scan').replace(/^\/+/, '')
const GIFTS_PATH = (import.meta.env.VITE_GIFTS_PATH || '').replace(/^\/+/, '') // empty = keep gifts in the browser

export const usingApi = Boolean(API_URL)

const wait = (ms) => new Promise((r) => setTimeout(r, ms))

// Shrink the photo to ~1600 px JPEG before upload (API Gateway caps payloads at 10 MB,
// and smaller photos are faster and cheaper for Gemini). Returns a data: URL.
export async function photoToDataUrl(file, maxSide = 1600, quality = 0.85) {
  const url = URL.createObjectURL(file)
  try {
    const img = await new Promise((resolve, reject) => {
      const i = new Image()
      i.onload = () => resolve(i)
      i.onerror = () => reject(new Error('Could not open that photo. Try a JPG or PNG.'))
      i.src = url
    })
    const scale = Math.min(1, maxSide / Math.max(img.naturalWidth, img.naturalHeight))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(img.naturalWidth * scale)
    canvas.height = Math.round(img.naturalHeight * scale)
    canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height)
    return canvas.toDataURL('image/jpeg', quality)
  } finally {
    URL.revokeObjectURL(url)
  }
}

async function postJson(path, body) {
  let res
  try {
    res = await fetch(`${API_URL}/${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Could not reach the server. Check your internet, or the API may be missing CORS.')
  }
  let data = null
  try {
    data = await res.json()
  } catch { /* not JSON */ }
  if (!res.ok) {
    const msg = data?.error || data?.message || `HTTP ${res.status}`
    const err = new Error(
      res.status === 502 ? `The AI couldn't read this photo (${msg}). Try a clearer photo.`
        : res.status === 400 ? `The server didn't accept the photo (${msg}).`
          : res.status === 403 || res.status === 404 ? `The /${path} route isn't live on the API yet (${msg}).`
            : `Server error: ${msg}`,
    )
    err.status = res.status
    throw err
  }
  return data
}

// Send one photo, get back { envelopes: [...] }  (or the invite object for kind 'invite')
export async function scanEnvelope(file, kind = 'envelope') {
  if (!API_URL) {
    await wait(1200) // pretend the AI is reading it
    return { ...structuredClone(FAKE_SCAN_RESULT), demo: true }
  }
  const image = await photoToDataUrl(file)
  const data = await postJson(SCAN_PATH, { image, kind, mime_type: 'image/jpeg' })
  if (kind === 'envelope' && !Array.isArray(data?.envelopes)) {
    throw new Error('The server answered, but without any envelopes.')
  }
  return data
}

// Save reviewed gifts. Until Gokul adds a gifts endpoint, they stay in this browser.
export async function saveGifts(gifts) {
  if (!API_URL || !GIFTS_PATH) {
    await wait(300)
    return { ok: true, local: true }
  }
  return postJson(GIFTS_PATH, { gifts })
}
