// All backend calls live here. Follows Gokul's API.md.
//
// frontend/.env.local (git-ignored):
//   VITE_API_URL=https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod
//   VITE_FAMILY_ID=            (optional; empty = the shared "demo" family)
//
// Flow for a photo: GET /upload-url → PUT photo to S3 → POST /scan {key, kind}
// Gifts: POST /gifts {gifts: [...]}, GET /gifts
import { FAKE_SCAN_RESULT } from './fakeData'
import { authEnabled } from './auth'

const API_URL = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')
const FAMILY = import.meta.env.VITE_FAMILY_ID || ''

export const usingApi = Boolean(API_URL)

const wait = (ms) => new Promise((r) => setTimeout(r, ms))
const withFamily = (q = {}) => new URLSearchParams(FAMILY ? { ...q, familyId: FAMILY } : q).toString()

// Cognito ID token for API calls (only when login is switched on). Not used for the S3 PUT.
async function authHeaders() {
  if (!authEnabled) return {}
  const { fetchAuthSession } = await import('aws-amplify/auth')
  const { tokens } = await fetchAuthSession() // refreshes the token when needed
  return { Authorization: tokens?.idToken?.toString() ?? '' }
}

async function call(path, { method = 'GET', body, query } = {}) {
  let res
  const auth = await authHeaders()
  try {
    res = await fetch(`${API_URL}/${path}?${withFamily(query)}`, {
      method,
      headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...auth },
      body: body ? JSON.stringify(FAMILY ? { familyId: FAMILY, ...body } : body) : undefined,
    })
  } catch {
    throw Object.assign(new Error('Could not reach the server. Check your internet connection.'), { retryable: true })
  }
  let data = {}
  try {
    data = await res.json()
  } catch { /* not JSON */ }
  if (!res.ok) {
    throw Object.assign(new Error(data.error || data.message || `Server error (${res.status})`), {
      status: res.status,
      code: data.code,
      retryable: Boolean(data.retryable),
    })
  }
  return data
}

// Shrink the photo to ~1600 px JPEG (faster upload, cheaper AI).
export async function shrinkPhoto(file, maxSide = 1600, quality = 0.85) {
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
    return await new Promise((r) => canvas.toBlob(r, 'image/jpeg', quality))
  } finally {
    URL.revokeObjectURL(url)
  }
}

// Upload a photo to S3, return its key.
async function uploadPhoto(file) {
  const blob = await shrinkPhoto(file)
  const up = await call('upload-url', { query: { contentType: 'image/jpeg' } })
  const put = await fetch(up.uploadUrl, { method: 'PUT', headers: { 'Content-Type': up.contentType }, body: blob })
  if (!put.ok) throw new Error(`Photo upload failed (${put.status})`)
  return up.key
}

// Read a photo with the AI. kind = 'envelope' | 'invite'.
// Pass `key` to re-try a photo that is already uploaded.
// Errors carry .key so the screen can offer "Try again" without uploading again.
export async function scanPhoto(file, kind = 'envelope', key = null) {
  if (!API_URL) {
    await wait(1200) // pretend the AI is reading it
    return structuredClone(FAKE_SCAN_RESULT)
  }
  key = key || (await uploadPhoto(file))
  const data = await withRetry(key, () => call('scan', { method: 'POST', body: { key, kind, save: false } }))
  if (kind === 'envelope') {
    if (!Array.isArray(data.envelopes)) throw new Error('The server answered, but without any envelopes.')
    data.envelopes.forEach((e) => (e.photoKey = key))
  }
  return data
}

// AI busy → wait 5 s and try once more. Errors carry .key for a manual "Try again".
async function withRetry(key, fn) {
  for (let attempt = 0; ; attempt++) {
    try {
      return await fn()
    } catch (err) {
      err.key = key
      if (err.retryable && attempt === 0) {
        await wait(5000)
        continue
      }
      throw err
    }
  }
}

// Kept for older screens
export const scanEnvelope = (file, kind) => scanPhoto(file, kind)

// Save reviewed gifts. Frontend shape → API shape.
export async function saveGifts(gifts) {
  if (!API_URL) {
    await wait(300)
    return { local: true }
  }
  const body = gifts.map((g) => ({
    ...g,
    occasion: g.event,
    direction: g.direction || 'received',
  }))
  return call('gifts', { method: 'POST', body: { gifts: body } })
}

// Load all gifts. API shape → frontend shape. Returns {received, given}.
export async function loadGifts() {
  const data = await call('gifts')
  const list = (data.gifts || []).map((g) => ({
    ...g,
    id: g.giftId || g.id,
    event: g.occasion || g.event || 'Untitled event',
    date: (g.date || g.createdAt || '').slice(0, 10),
    amount: Number(g.amount) || 0,
  }))
  return {
    received: list.filter((g) => g.direction !== 'given'),
    given: list.filter((g) => g.direction === 'given'),
  }
}

// ── Households (one relative's history) ──────────────────────────────────
export const listHouseholds = () => call('households').then((d) => d.households || [])
export const getHousehold = (personId) => call(`households/${encodeURIComponent(personId)}`)
export const mergeHouseholds = (keep, merge) => call('households/merge', { method: 'POST', body: { keep, merge } })
export const splitGift = (giftId) => call('households/split', { method: 'POST', body: { giftId } })

// ── Invite: scan a wedding card → who + suggested amount ─────────────────
export async function inviteFromPhoto(file, key = null) {
  key = key || (await uploadPhoto(file))
  return withRetry(key, () => call('invite', { method: 'POST', body: { key } }))
}
// user picked the family themselves (no AI call)
export const inviteForPerson = (invite, personId) => call('invite', { method: 'POST', body: { invite, personId } })

// ── Thank-you message ────────────────────────────────────────────────────
export async function thankYou(body) {
  if (!API_URL) {
    await wait(600)
    const to = body.envelope?.name || 'dear'
    const text = `Dear ${to}, thank you so much for your blessings and for being with us on our special day. It meant the world to our family. 🙏`
    return { text, text_en: text, language: 'en', source: 'template' }
  }
  return call('thanks', { method: 'POST', body })
}
