import { useMemo, useState } from 'react'
import CountUp from '../components/CountUp'
import { rupees } from '../format'
import ThanksButton from '../components/ThanksButton'
import { usingApi } from '../api'

const AVATAR_BG = [
  'from-amber-300 to-orange-500',
  'from-rose-300 to-maroon-600',
  'from-gold-300 to-gold-600',
  'from-orange-300 to-rose-500',
  'from-yellow-200 to-amber-500',
]

// India's wedding season runs through the winter, roughly November to February.
// Returns the year the season started in (Nov 2026 – Feb 2027 → 2026), or null outside it.
function winterSeason(dateStr) {
  const d = dateStr ? new Date(dateStr) : null
  if (!d || isNaN(d)) return null
  const m = d.getMonth() + 1
  if (m >= 11) return d.getFullYear()
  if (m <= 2) return d.getFullYear() - 1
  return null
}

// the season we're in now (outside winter: the one coming up this November)
const nowSeason = winterSeason(new Date().toISOString()) ?? new Date().getFullYear()

function hash(s = '') {
  let h = 0
  for (const c of s) h = (h * 31 + c.charCodeAt(0)) | 0
  return Math.abs(h)
}

export default function Ledger({ gifts, onOpen }) {
  const [q, setQ] = useState('')

  const filtered = useMemo(() => {
    const s = q.trim().toLowerCase()
    if (!s) return gifts
    return gifts.filter((g) =>
      [g.name, g.name_native, g.place, g.event, g.message, String(g.amount)]
        .filter(Boolean)
        .some((f) => f.toLowerCase().includes(s)),
    )
  }, [gifts, q])

  // group into "chapters" by occasion
  const chapters = useMemo(() => {
    const map = new Map()
    for (const g of filtered) {
      const key = g.event || 'Other'
      if (!map.has(key)) map.set(key, [])
      map.get(key).push(g)
    }
    return [...map.entries()]
  }, [filtered])

  const total = filtered.reduce((sum, g) => sum + (Number(g.amount) || 0), 0)
  const places = new Set(filtered.map((g) => g.place).filter(Boolean)).size
  const biggest = filtered.reduce((m, g) => Math.max(m, Number(g.amount) || 0), 0)

  const thisWinter = filtered.filter((g) => winterSeason(g.date) === nowSeason)
  const winterTotal = thisWinter.reduce((sum, g) => sum + (Number(g.amount) || 0), 0)
  const winterWeddings = new Set(thisWinter.map((g) => g.event).filter(Boolean)).size
  const seasonLabel = `Nov ${nowSeason} – Feb ${nowSeason + 1}`

  const stats = [
    { label: q ? 'Matching total' : 'Blessings received', value: total, fmt: rupees, big: true },
    { label: 'Envelopes', value: filtered.length },
    { label: 'Towns & cities', value: places },
    { label: 'Largest blessing', value: biggest, fmt: rupees },
  ]

  return (
    <div className="flex flex-col gap-6">
      <div className="stagger">
        <p className="font-hand text-2xl text-gold-300">the family book</p>
        <h2 className="font-display text-4xl font-bold text-ivory md:text-5xl">Gift Ledger</h2>
      </div>

      <div className="stagger grid grid-cols-3 gap-3 md:grid-cols-4 md:gap-4">
        {stats.map((s) => (
          <div
            key={s.label}
            className={`rounded-2xl p-3 md:p-4 ${
              s.big
                ? 'col-span-3 bg-gradient-to-br from-gold-300 via-gold-400 to-gold-600 text-maroon-900 shadow-xl shadow-gold-500/20 md:col-span-1'
                : 'border border-gold-300/20 bg-white/5 text-ivory backdrop-blur-sm'
            }`}
          >
            <p className={`text-[10px] md:text-[11px] font-bold uppercase tracking-[0.1em] ${s.big ? 'text-maroon-800/80' : 'text-gold-200/70'}`}>
              {s.label}
            </p>
            <p className={`font-display font-bold ${s.big ? 'text-4xl' : 'text-xl md:text-3xl'}`}>
              <CountUp value={s.value} format={s.fmt} />
            </p>
          </div>
        ))}
      </div>

      <div className="frost flex flex-wrap items-center gap-x-4 gap-y-1 rounded-2xl px-4 py-3">
        <span className="text-2xl" aria-hidden="true">❄</span>
        <div className="mr-auto">
          <p className="text-[10px] font-bold uppercase tracking-[0.12em] text-sky-100/80 md:text-[11px]">This winter wedding season</p>
          <p className="frost-text font-display text-sm md:text-base">{seasonLabel}</p>
        </div>
        <p className="font-display text-sm md:text-base">
          <b className="text-lg text-white md:text-xl"><CountUp value={thisWinter.length} /></b> envelopes ·{' '}
          <b className="text-lg text-white md:text-xl"><CountUp value={winterWeddings} /></b> {winterWeddings === 1 ? 'celebration' : 'celebrations'} ·{' '}
          <b className="text-lg text-white md:text-xl"><CountUp value={winterTotal} format={rupees} /></b>
        </p>
      </div>

      <div className="relative">
        <span className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-lg">🔍</span>
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search name, place, occasion…"
          className="w-full rounded-2xl border border-gold-300/40 bg-ivory py-4 pl-12 pr-4 text-base shadow-lg shadow-black/30 outline-none transition focus:ring-4 focus:ring-gold-400/40"
        />
      </div>

      {filtered.length === 0 ? (
        <div className="paper rounded-3xl py-12 text-center">
          <p className="text-4xl">🕯️</p>
          <p className="mt-2 font-hand text-2xl text-stone-500">no one found for “{q}”</p>
        </div>
      ) : (
        chapters.map(([event, list]) => (
          <section key={event}>
            <div className="mb-3 flex items-center gap-3">
              <h3 className="font-hand text-3xl text-gold-200">{event}</h3>
              <span className="h-px flex-1 bg-gradient-to-r from-gold-300/50 to-transparent" />
              <span className="text-sm text-gold-100/70">{list.length} · {rupees(list.reduce((s, g) => s + Number(g.amount || 0), 0))}</span>
            </div>
            <ul className="stagger grid gap-3 md:grid-cols-2">
              {list.map((g) => (
                <li
                  key={g.id}
                  onClick={() => onOpen?.(g)}
                  title="Open this family's timeline"
                  className="paper group cursor-pointer flex items-center gap-4 rounded-2xl p-4 transition duration-300 hover:-translate-y-1 hover:rotate-[-0.4deg]"
                >
                  <div
                    className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-gradient-to-br ${
                      AVATAR_BG[hash(g.name) % AVATAR_BG.length]
                    } font-display text-2xl font-bold text-white ring-4 ring-gold-100 transition group-hover:scale-110`}
                  >
                    {(g.name || '?').charAt(0)}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-display text-lg font-bold text-stone-900">{g.name}</p>
                    <p className="truncate text-sm text-stone-500">
                      {g.name_native && <span className="mr-1">{g.name_native} ·</span>}📍 {g.place}
                    </p>
                    {g.message && <p className="truncate font-hand text-lg leading-tight text-maroon-700">“{g.message}”</p>}
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="font-display text-xl font-bold text-maroon-700">{rupees(g.amount)}</p>
                    <p className="text-xs text-stone-400">{g.date}</p>
                    <ThanksButton
                      label="💌 Thank"
                      className="mt-1 !px-2 !py-0.5 !text-xs"
                      request={usingApi && g.giftId ? { giftId: g.giftId } : { envelope: { name: g.name, name_native: g.name_native, script: g.script } }}
                    />
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  )
}
