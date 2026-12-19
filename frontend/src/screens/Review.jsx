import { useState } from 'react'
import Field from '../components/Field'
import { mergeHouseholds, saveGifts, usingApi } from '../api'
import { LOW_CONFIDENCE, SCRIPT_NAMES, rupees } from '../format'
import { findSamePerson } from '../match'

export default function Review({ envelopes, photo, ledger = [], onSaved, onScanAgain }) {
  const [items, setItems] = useState(() => envelopes.map((e) => ({ ...e })))
  const [occasion, setOccasion] = useState('')
  const [same, setSame] = useState({}) // index -> true (same person) / false (new person)
  // demo mode: local "Same person?" before saving. With the API the server matches on save.
  const candidates = items.map((it) => (usingApi ? null : findSamePerson(it, ledger)))
  const [asks, setAsks] = useState(null) // after saving: server's "ask" questions
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  if (items.length === 0) {
    return (
      <div className="paper animate-fade-up mx-auto mt-6 flex max-w-md flex-col items-center gap-3 rounded-3xl px-6 py-14 text-center">
        <div className="animate-float text-6xl">📭</div>
        <p className="font-display text-2xl font-bold text-maroon-800">Nothing to review yet</p>
        <p className="font-hand text-xl text-stone-500">scan an envelope and it will wait here for you</p>
        <button onClick={onScanAgain} className="btn-festive mt-2 rounded-2xl px-8 py-3 font-semibold text-white">
          📷 Scan an envelope
        </button>
      </div>
    )
  }

  const update = (i, key, value) =>
    setItems((list) => list.map((it, idx) => (idx === i ? { ...it, [key]: value } : it)))

  // a field is "unsure" if its confidence is low or the AI listed it in checks.low_confidence
  const conf = (it, key) => {
    const c = it.confidence?.[key]
    if (it.checks?.low_confidence?.includes(key)) return Math.min(c ?? 0.5, LOW_CONFIDENCE - 0.01)
    return c
  }
  const needsCheck = items.reduce(
    (n, it) => n + ['name', 'place', 'amount'].filter((k) => conf(it, k) < LOW_CONFIDENCE).length,
    0,
  )

  async function save() {
    setSaving(true)
    setError('')
    const today = new Date().toISOString().slice(0, 10)
    const gifts = items.map((it, i) => ({
      ...(same[i] && candidates[i] ? { person: candidates[i].name, person_place: candidates[i].place } : {}),
      id: crypto.randomUUID(),
      name: it.name,
      name_native: it.name_native,
      place: it.place,
      amount: Number(it.amount) || 0,
      message: it.message,
      script: it.script,
      photoKey: it.photoKey,
      confidence: it.confidence,
      checks: it.checks,
      direction: 'received',
      event: occasion || 'Untitled event',
      date: today,
    }))
    try {
      const res = await saveGifts(gifts)
      const saved = res?.saved || (res?.giftId ? [res] : null)
      // use the server's ids when we get them back
      const done = saved ? gifts.map((g, i) => ({ ...g, id: saved[i]?.giftId || g.id, personId: saved[i]?.personId })) : gifts
      const questions = (saved || [])
        .map((sv, i) => ({ sv, gift: done[i] }))
        .filter(({ sv }) => sv?.match?.decision === 'ask' && sv.match.person_id && sv.match.person_id !== sv.personId)
        .map(({ sv, gift }) => ({ question: sv.match.question, keep: sv.match.person_id, merge: sv.personId, gift, answer: null }))
      if (questions.length) {
        setAsks({ list: questions, gifts: done })
        setSaving(false)
      } else onSaved(done)
    } catch (err) {
      // server down: keep it on this device so nothing is lost
      console.warn('Saving to the server failed, kept on this device', err)
      onSaved(gifts.map((g) => ({ ...g, offline: true })), { offline: true })
    }
  }

  async function answer(i, yes) {
    const q = asks.list[i]
    try {
      if (yes) await mergeHouseholds(q.keep, q.merge)
      const list = asks.list.map((x, j) => (j === i ? { ...x, answer: yes } : x))
      if (list.every((x) => x.answer !== null)) {
        onSaved(asks.gifts.map((g) => {
          const hit = list.find((x) => x.gift.id === g.id && x.answer)
          return hit ? { ...g, personId: hit.keep } : g
        }))
      } else setAsks({ ...asks, list })
    } catch (err) {
      setError(err.message)
    }
  }

  if (asks) {
    return (
      <div className="mx-auto flex max-w-xl flex-col gap-4">
        <p className="font-hand text-2xl text-gold-300">saved! one quick question</p>
        <h2 className="font-display text-4xl font-bold text-ivory">Same person?</h2>
        {asks.list.map((q, i) => (
          <div key={i} className="paper animate-fade-up rounded-3xl p-5">
            <p className="text-lg text-stone-800">{q.question}</p>
            {q.answer === null ? (
              <div className="mt-4 flex gap-2">
                <button onClick={() => answer(i, true)} className="flex-1 rounded-xl bg-emerald-600 py-3 font-semibold text-white hover:bg-emerald-700">✓ Yes, same person</button>
                <button onClick={() => answer(i, false)} className="flex-1 rounded-xl border border-stone-300 bg-white py-3 font-semibold text-stone-700 hover:bg-stone-100">No, different</button>
              </div>
            ) : (
              <p className="mt-2 font-semibold text-stone-600">{q.answer ? '✓ Joined their family timeline' : 'Kept as a new person'}</p>
            )}
          </div>
        ))}
        {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      </div>
    )
  }

  return (
    <div className="grid gap-6 pb-4 md:grid-cols-[320px_1fr] md:gap-10">
      {/* left: photo + summary */}
      <aside className="stagger md:sticky md:top-6 md:self-start">
        <div>
          <p className="font-hand text-2xl text-gold-300">step 2</p>
          <h2 className="font-display text-4xl font-bold text-ivory">Review</h2>
          <p className="mt-1 text-gold-100/80">
            {needsCheck > 0
              ? `${needsCheck} field${needsCheck > 1 ? 's' : ''} glowing yellow need${needsCheck > 1 ? '' : 's'} a quick look.`
              : 'Everything looks right. Tap any field to fix it.'}
          </p>
        </div>
        {photo && (
          <div className="polaroid relative mx-auto mt-5 hidden max-w-[280px] rotate-[2deg] md:block">
            <img src={photo} alt="Scanned envelope" className="sepia-photo aspect-[4/3] w-full object-cover" />
            <p className="absolute bottom-2 left-0 right-0 text-center font-hand text-xl text-stone-600">the envelope</p>
          </div>
        )}
        <div className="mt-5 rounded-2xl border border-gold-300/20 bg-white/5 p-4 backdrop-blur-sm">
          <Field label="Occasion" value={occasion} onChange={setOccasion} hint="e.g. Anu’s wedding, 22 Nov" />
        </div>
      </aside>

      {/* right: one card per envelope */}
      <div className="stagger flex flex-col gap-5">
        {items.map((it, i) => (
          <article key={i} className={`paper overflow-hidden rounded-3xl ${it.checks?.needs_review ? 'ring-4 ring-amber-400/70' : ''}`}>
            <div className="flex items-center gap-4 border-b border-gold-200 bg-gradient-to-r from-gold-100 to-ivory px-5 py-4">
              {photo ? (
                <img src={photo} alt="" className="h-14 w-14 rounded-xl object-cover ring-2 ring-gold-300 md:hidden" />
              ) : (
                <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-white text-3xl ring-2 ring-gold-300">✉️</div>
              )}
              <div className="min-w-0 flex-1">
                <p className="truncate font-display text-2xl font-bold text-stone-900">{it.name_native || it.name}</p>
                <p className="text-xs text-stone-500">
                  Envelope {i + 1} · written in {SCRIPT_NAMES[it.script] || it.script || 'unknown'}
                  {it.checks?.needs_review && <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 font-semibold text-amber-800">needs a check</span>}
                </p>
              </div>
              <p className="gold-text shrink-0 font-display text-2xl font-bold [-webkit-text-stroke:0.4px_#a97c14]">
                {rupees(it.amount)}
              </p>
            </div>

            {candidates[i] && (
              <div className={`mx-5 mt-4 rounded-2xl border-2 p-4 transition ${same[i] === undefined ? 'border-gold-400 bg-gold-100' : same[i] ? 'border-emerald-300 bg-emerald-50' : 'border-stone-200 bg-stone-50'}`}>
                <p className="font-display text-lg font-bold text-maroon-800">Same person?</p>
                <p className="text-sm text-stone-700">
                  Is <b>{it.name}</b>{it.place ? ` (${it.place})` : ''} the same as <b>{candidates[i].name}, {candidates[i].place}</b>, who
                  gave {rupees(candidates[i].gifts[0].amount)} at {candidates[i].gifts[0].event}?
                </p>
                {same[i] === undefined ? (
                  <div className="mt-3 flex gap-2">
                    <button onClick={() => setSame((s) => ({ ...s, [i]: true }))} className="flex-1 rounded-xl bg-emerald-600 py-2 font-semibold text-white hover:bg-emerald-700">✓ Yes, same</button>
                    <button onClick={() => setSame((s) => ({ ...s, [i]: false }))} className="flex-1 rounded-xl border border-stone-300 bg-white py-2 font-semibold text-stone-700 hover:bg-stone-100">No, new person</button>
                  </div>
                ) : (
                  <p className="mt-2 text-sm font-semibold text-stone-600">
                    {same[i] ? '✓ Linked to their family timeline.' : 'Saved as a new person.'}{' '}
                    <button className="underline" onClick={() => setSame((s) => ({ ...s, [i]: undefined }))}>change</button>
                  </p>
                )}
              </div>
            )}

            {it.checks?.issues?.length > 0 && (
              <ul className="mx-5 mt-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
                {it.checks.issues.map((msg) => (
                  <li key={msg}>⚠ {msg}</li>
                ))}
              </ul>
            )}

            <div className="grid gap-4 p-5 sm:grid-cols-2">
              <Field label="Name" value={it.name} confidence={conf(it, 'name')} onChange={(v) => update(i, 'name', v)} />
              <Field label="Place" value={it.place} confidence={conf(it, 'place')} onChange={(v) => update(i, 'place', v)} />
              <Field
                label="Amount (₹)"
                type="number"
                big
                value={it.amount}
                confidence={conf(it, 'amount')}
                onChange={(v) => update(i, 'amount', v)}
                hint={it.amount_words ? `written as “${it.amount_words}”` : undefined}
              />
              <Field label="Message" value={it.message} onChange={(v) => update(i, 'message', v)} />
            </div>
          </article>
        ))}

        {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

        <button
          onClick={save}
          disabled={saving}
          className="btn-festive sticky bottom-24 z-20 rounded-2xl py-4 text-lg font-semibold text-white disabled:opacity-60 md:relative md:bottom-auto"
        >
          {saving ? 'Saving…' : `🪔 Save ${items.length > 1 ? `${items.length} blessings` : 'blessing'} to the ledger`}
        </button>
      </div>
    </div>
  )
}
