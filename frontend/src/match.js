// Small in-browser stand-in for ai/match.py (RishtaResolve):
// finds people in the ledger who may be the same person as a new entry.

const KIN = /(ettan|chettan|chechi|uncle|aunty|auntie|ji|anna|akka|bhai|didi|mama|maman)$/i
const norm = (s = '') =>
  s.toLowerCase().replace(/[^a-z\s]/g, ' ').split(/\s+/).filter(Boolean).map((t) => t.replace(KIN, ''))

export function personKey(g) {
  return `${(g.person || g.name || '').trim()}|${(g.person_place || g.place || '').trim()}`.toLowerCase()
}

// Returns the best candidate {name, place, gifts, score} or null.
export function findSamePerson(entry, ledger) {
  const a = norm(entry.name)
  if (!a.length) return null
  const people = new Map()
  for (const g of ledger) {
    const k = personKey(g)
    if (!people.has(k)) people.set(k, { name: g.person || g.name, place: g.person_place || g.place, gifts: [] })
    people.get(k).gifts.push(g)
  }
  let best = null
  for (const p of people.values()) {
    const b = norm(p.name)
    const shared = a.filter((t) => b.some((u) => u === t || (t.length > 3 && u.startsWith(t)) || (u.length > 3 && t.startsWith(u))))
    if (!shared.length) continue
    let score = (shared.length / Math.max(a.length, b.length)) * 80
    if (entry.place && p.place && entry.place.toLowerCase() === p.place.toLowerCase()) score += 20
    if (score >= 60 && (!best || score > best.score)) best = { ...p, score: Math.round(score) }
  }
  return best
}

// Suggest a return gift: what they gave us, grown a little per year, ending in 1 (shagun).
export function suggestAmount(receivedGifts, today = new Date()) {
  if (!receivedGifts.length) return null
  const last = [...receivedGifts].sort((x, y) => y.date.localeCompare(x.date))[0]
  const years = Math.max(0, (today - new Date(last.date)) / (365.25 * 864e5))
  const grown = last.amount * Math.pow(1.05, years)
  const amount = Math.max(last.amount, Math.round(grown / 500) * 500 + 1)
  return { amount, basedOn: last, years }
}
