import { useEffect, useMemo, useState } from 'react'
import CountUp from '../components/CountUp'
import ThanksButton from '../components/ThanksButton'
import { personKey } from '../match'
import { rupees } from '../format'
import { getHousehold, listHouseholds, splitGift, usingApi } from '../api'

// One family's gift timeline: what they gave us and what we gave them.
// With the API: GET /households and /households/{personId}. Without: built from local data.
export default function Household({ gifts, given, personId, onPick }) {
  const [remote, setRemote] = useState(null) // list from the server
  const [detail, setDetail] = useState(null) // selected household with gifts
  const [error, setError] = useState('')
  const [q, setQ] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    if (!usingApi) return
    listHouseholds().then(setRemote).catch((e) => setError(e.message))
  }, [reload])

  const people = useMemo(() => {
    if (remote) {
      return remote.map((h) => ({ key: h.personId, name: h.name, place: h.place, native: h.name_native, aliases: h.aliases }))
    }
    const map = new Map()
    for (const g of [...gifts, ...given]) {
      const k = personKey(g)
      if (!map.has(k)) map.set(k, { key: k, name: g.person || g.name, place: g.place, native: g.name_native })
    }
    return [...map.values()]
  }, [remote, gifts, given])

  // Ledger links by local key; map it to the server's person when names match
  const current =
    people.find((p) => p.key === personId) ||
    people.find((p) => personId && `${p.name}|${p.place}`.toLowerCase() === personId) ||
    people[0]

  useEffect(() => {
    if (!remote || !current) return
    setDetail(null)
    getHousehold(current.key).then(setDetail).catch((e) => setError(e.message))
  }, [remote, current?.key]) // eslint-disable-line react-hooks/exhaustive-deps

  if (usingApi && !remote && !error) return <p className="py-16 text-center font-hand text-2xl text-gold-200">gathering the family…</p>
  if (!current) return <p className="py-16 text-center font-hand text-2xl text-gold-200">{error || 'No families yet. Scan an envelope first!'}</p>

  const events = remote
    ? (detail?.gifts || []).map((g) => ({
        ...g,
        id: g.giftId,
        dir: g.direction === 'given' ? 'out' : 'in',
        event: g.occasion || 'Untitled event',
        date: (g.date || g.createdAt || '').slice(0, 10),
      }))
    : [
        ...gifts.filter((g) => personKey(g) === current.key).map((g) => ({ ...g, dir: 'in' })),
        ...given.filter((g) => personKey(g) === current.key).map((g) => ({ ...g, dir: 'out' })),
      ].sort((a, b) => b.date.localeCompare(a.date))
  const got = events.filter((e) => e.dir === 'in').reduce((s, e) => s + Number(e.amount || 0), 0)
  const gave = events.filter((e) => e.dir === 'out').reduce((s, e) => s + Number(e.amount || 0), 0)
  const shown = people.filter((p) => !q || `${p.name} ${p.place}`.toLowerCase().includes(q.toLowerCase()))
  const sug = detail?.suggestion

  async function split(giftId) {
    try {
      await splitGift(giftId)
      setReload((n) => n + 1)
    } catch (e) {
      setError(e.message)
    }
  }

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
        {error && <p className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        <div className="paper rounded-3xl p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="font-display text-3xl font-bold text-maroon-800">{current.name}</p>
              <p className="text-stone-500">{current.native && `${current.native} · `}📍 {current.place}</p>
              {current.aliases?.length > 0 && <p className="font-hand text-lg text-stone-500">also known as {current.aliases.join(', ')}</p>}
            </div>
            {got > 0 && <ThanksButton request={remote ? { personId: current.key } : { envelope: { name: current.name } }} />}
          </div>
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
          {sug && (
            <div className="mt-3 rounded-2xl bg-maroon-50 p-3 text-sm text-stone-700">
              <p><b className="text-maroon-700">Next time, about {rupees(sug.amount)}</b> · <span className="font-hand text-lg text-gold-600">a reference, not an obligation</span></p>
              <p className="mt-1">{sug.explain}</p>
              {sug.placeholderCpi && <p className="mt-1 text-xs text-stone-400">(sample CPI data)</p>}
            </div>
          )}
        </div>

        {remote && !detail && <p className="font-hand text-xl text-gold-200">opening the family book…</p>}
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
                  {remote && e.name && e.name !== current.name && <> · written as “{e.name}”</>}
                </p>
                {e.message && <p className="font-hand text-lg text-maroon-700">“{e.message}”</p>}
                {remote && events.length > 1 && (
                  <button onClick={() => split(e.id)} className="mt-1 text-xs text-stone-400 underline hover:text-maroon-700">
                    not the same person? move out
                  </button>
                )}
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
