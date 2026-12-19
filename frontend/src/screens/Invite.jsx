import { useRef, useState } from 'react'
import { inviteForPerson, inviteFromPhoto, usingApi } from '../api'
import { FAKE_INVITE } from '../fakeData'
import { findSamePerson, suggestAmount } from '../match'
import { rupees } from '../format'

// Scan a wedding invite → which family → what they gave us → a suggested amount.
// With the API: POST /invite (match / ask + candidates / new). Without: local sample.
function localResult(gifts) {
  const who = findSamePerson({ name: FAKE_INVITE.host_family.replace(/family/i, ''), place: FAKE_INVITE.venue }, gifts)
  const tip = who && suggestAmount(who.gifts)
  return {
    invite: FAKE_INVITE,
    match: { decision: who ? 'match' : 'new' },
    household: who && { name: who.name, place: who.place, personKey: true, _local: who },
    suggestion: tip && {
      amount: tip.amount,
      explain: `${who.name} gave us ${rupees(tip.basedOn.amount)} at ${tip.basedOn.event} (${tip.basedOn.date}). Rounded to end in 1, as is custom.`,
    },
  }
}

export default function Invite({ gifts, onOpenFamily }) {
  const fileRef = useRef(null)
  const [busy, setBusy] = useState(false)
  const [res, setRes] = useState(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(null)

  async function scan(file, key = null) {
    setBusy(true)
    setError('')
    setRetry(null)
    try {
      setRes(usingApi ? await inviteFromPhoto(file, key) : (await new Promise((r) => setTimeout(r, 1000)), localResult(gifts)))
    } catch (err) {
      setError(err.message)
      if (err.key) setRetry({ file, key: err.key })
    } finally {
      setBusy(false)
    }
  }

  async function pick(personId) {
    setBusy(true)
    try {
      setRes(await inviteForPerson(res.invite, personId))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const inv = res?.invite
  const decision = res?.match?.decision
  const sug = res?.suggestion

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-5">
      <div className="stagger">
        <p className="font-hand text-2xl text-gold-300">an invite arrived!</p>
        <h2 className="font-display text-4xl font-bold text-ivory">What should we give?</h2>
        <p className="mt-1 text-gold-100/80">Scan the wedding card. We'll look up what that family gave us.</p>
      </div>

      <button onClick={() => fileRef.current.click()} disabled={busy} className="btn-festive rounded-2xl py-4 text-lg font-semibold text-white disabled:opacity-60">
        {busy ? 'Reading the card…' : '💌 Scan wedding card'}
      </button>
      <input
        ref={fileRef} type="file" accept="image/*" hidden
        onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) scan(f) }}
      />
      {error && (
        <div className="rounded-xl bg-red-50 p-3 text-sm text-red-700">
          {error}{' '}
          {retry && <button className="mr-3 font-semibold underline" onClick={() => scan(retry.file, retry.key)}>🔄 Try again</button>}
          <button className="font-semibold underline" onClick={() => setRes(localResult(gifts))}>Use a sample card</button>
        </div>
      )}

      {inv && (
        <div className="paper animate-fade-up overflow-hidden rounded-3xl">
          <div className="bg-gradient-to-r from-maroon-700 to-maroon-600 px-5 py-4 text-center text-ivory">
            <p className="font-hand text-xl text-gold-200">together with their families</p>
            <p className="gold-text font-display text-3xl font-bold">{inv.couple}</p>
            <p className="text-sm text-gold-100/80">{[inv.host_family, inv.venue, inv.date].filter(Boolean).join(' · ')}</p>
          </div>

          <div className="p-5">
            {decision === 'ask' && !sug && (
              <div className="mb-4">
                <p className="font-display text-xl font-bold text-maroon-800">Which family is this?</p>
                {res.match.question && <p className="text-sm text-stone-600">{res.match.question}</p>}
                <div className="mt-3 flex flex-col gap-2">
                  {(res.candidates || []).map((c) => (
                    <button key={c.personId} onClick={() => pick(c.personId)} disabled={busy}
                      className="flex items-center justify-between rounded-xl border border-gold-300 bg-white px-4 py-3 text-left hover:bg-gold-100">
                      <span><b>{c.name}</b> · {c.place}</span>
                      {c.suggestion && <span className="text-sm text-stone-500">≈ {rupees(c.suggestion.amount)}</span>}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {sug ? (
              <>
                {res.household && <p className="text-center text-sm text-stone-500">for {res.household.name}, {res.household.place}</p>}
                <p className="text-center text-sm font-bold uppercase tracking-widest text-stone-500">Suggested shagun</p>
                <p className="text-center font-display text-6xl font-bold text-maroon-700">{rupees(sug.amount)}</p>
                <p className="mt-1 text-center font-hand text-2xl text-gold-600">A reference, not an obligation.</p>
                <p className="mt-4 rounded-2xl bg-gold-100 p-4 text-sm text-stone-700">💛 {sug.explain}</p>
                {sug.placeholderCpi && <p className="mt-1 text-center text-xs text-stone-400">(sample CPI data)</p>}
                {res.household && (
                  <button
                    onClick={() => onOpenFamily(res.household._local ? res.household._local.gifts[0] : res.household)}
                    className="mt-4 w-full rounded-xl border-2 border-maroon-700/70 py-2.5 font-semibold text-maroon-700 hover:bg-maroon-50"
                  >
                    See the full family timeline →
                  </button>
                )}
              </>
            ) : (
              decision !== 'ask' && (
                <p className="text-center text-stone-600">
                  We haven't exchanged gifts with this family yet, so there's nothing to compare. Give what feels right. 🙏
                </p>
              )
            )}
          </div>
        </div>
      )}
    </div>
  )
}
