import { useMemo, useState } from 'react'
import CountUp from '../components/CountUp'
import { personKey } from '../match'
import { rupees } from '../format'

// One family's gift timeline: what they gave us and what we gave them.
export default function Household({ gifts, given, personId, onPick }) {
  const people = useMemo(() => {
    const map = new Map()
    for (const g of [...gifts, ...given]) {
      const k = personKey(g)
      if (!map.has(k)) map.set(k, { key: k, name: g.person || g.name, place: g.place, native: g.name_native })
    }
    return [...map.values()]
  }, [gifts, given])

  const [q, setQ] = useState('')
  const current = people.find((p) => p.key === personId) || people[0]
  if (!current) return null

  const events = [
    ...gifts.filter((g) => personKey(g) === current.key).map((g) => ({ ...g, dir: 'in' })),
    ...given.filter((g) => personKey(g) === current.key).map((g) => ({ ...g, dir: 'out' })),
  ].sort((a, b) => b.date.localeCompare(a.date))
  const got = events.filter((e) => e.dir === 'in').reduce((s, e) => s + e.amount, 0)
  const gave = events.filter((e) => e.dir === 'out').reduce((s, e) => s + e.amount, 0)
  const shown = people.filter((p) => !q || `${p.name} ${p.place}`.toLowerCase().includes(q.toLowerCase()))

  return (
    <div className="grid gap-6 md:grid-cols-[280px_1fr] md:gap-10">
      <aside className="stagger min-w-0">
        <p className="font-hand text-2xl text-gold-300">our people</p>
        <h2 className="font-display text-4xl font-bold text-ivory">Household</h2>
        <input
          type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a family…"
          className="mt-4 w-full rounded-xl border border-gold-300/40 bg-ivory px-4 py-3 outline-none focus:ring-4 focus:ring-gold-400/40"
        />
        <ul className="mt-3 flex gap-2 overflow-x-auto pb-2 md:flex-col md:overflow-visible">
          {shown.map((p) => (
            <li key={p.key}>
              <button
                onClick={() => onPick(p.key)}
                className={`w-full whitespace-nowrap rounded-xl px-4 py-2.5 text-left text-sm font-semibold transition ${
                  p.key === current.key ? 'bg-gradient-to-r from-gold-300 to-gold-500 text-maroon-900' : 'bg-white/5 text-gold-100 hover:bg-white/10'
                }`}
              >
                {p.name} <span className="font-normal opacity-70">· {p.place}</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <section className="stagger flex min-w-0 flex-col gap-5">
        <div className="paper rounded-3xl p-5">
          <p className="font-display text-3xl font-bold text-maroon-800">{current.name}</p>
          <p className="text-stone-500">{current.native && `${current.native} · `}📍 {current.place}</p>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <div className="rounded-2xl bg-emerald-50 p-3">
              <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">They gave us</p>
              <p className="font-display text-2xl font-bold text-emerald-800"><CountUp value={got} format={rupees} /></p>
            </div>
            <div className="rounded-2xl bg-gold-100 p-3">
              <p className="text-[11px] font-bold uppercase tracking-wider text-gold-600">We gave them</p>
              <p className="font-display text-2xl font-bold text-maroon-700"><CountUp value={gave} format={rupees} /></p>
            </div>
          </div>
        </div>

        <ol className="relative ml-4 border-l-2 border-dashed border-gold-300/50 pl-6">
          {events.map((e) => (
            <li key={e.id} className="animate-fade-up relative mb-5">
              <span className={`absolute -left-[37px] top-3 flex h-6 w-6 items-center justify-center rounded-full text-xs ring-4 ring-maroon-950 ${e.dir === 'in' ? 'bg-emerald-400' : 'bg-gold-400'}`}>
                {e.dir === 'in' ? '↓' : '↑'}
              </span>
              <div className="paper rounded-2xl p-4">
                <div className="flex items-baseline justify-between gap-3">
                  <p className="font-semibold text-stone-900">{e.event}</p>
                  <p className={`font-display text-xl font-bold ${e.dir === 'in' ? 'text-emerald-700' : 'text-maroon-700'}`}>{rupees(e.amount)}</p>
                </div>
                <p className="text-sm text-stone-500">
                  {e.dir === 'in' ? 'They gave us' : 'We gave them'} · {e.date}
                </p>
                {e.message && <p className="font-hand text-lg text-maroon-700">“{e.message}”</p>}
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
