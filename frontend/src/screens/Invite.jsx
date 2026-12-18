import { useRef, useState } from 'react'
import { scanEnvelope, usingApi } from '../api'
import { FAKE_INVITE } from '../fakeData'
import { findSamePerson, suggestAmount } from '../match'
import { rupees } from '../format'

// Scan a wedding invite → who is inviting → what they gave us → a suggested amount.
export default function Invite({ gifts, onOpenFamily }) {
  const fileRef = useRef(null)
  const [busy, setBusy] = useState(false)
  const [invite, setInvite] = useState(null)
  const [error, setError] = useState('')

  async function onFile(e) {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f) return
    setBusy(true)
    setError('')
    try {
      setInvite(usingApi ? await scanEnvelope(f, 'invite') : (await new Promise((r) => setTimeout(r, 1000)), FAKE_INVITE))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  // match the host family to someone in the ledger (by surname + town)
  const who = invite && findSamePerson({ name: invite.host_family?.replace(/family/i, ''), place: invite.venue }, gifts)
  const tip = who && suggestAmount(who.gifts)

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
      <input ref={fileRef} type="file" accept="image/*" hidden onChange={onFile} />
      {error && (
        <p className="rounded-xl bg-red-50 p-3 text-sm text-red-700">
          {error}{' '}
          <button className="font-semibold underline" onClick={() => setInvite(FAKE_INVITE)}>Use a sample card</button>
        </p>
      )}

      {invite && (
        <div className="paper animate-fade-up overflow-hidden rounded-3xl">
          <div className="bg-gradient-to-r from-maroon-700 to-maroon-600 px-5 py-4 text-center text-ivory">
            <p className="font-hand text-xl text-gold-200">together with their families</p>
            <p className="gold-text font-display text-3xl font-bold">{invite.couple}</p>
            <p className="text-sm text-gold-100/80">{invite.host_family} · {invite.venue} · {invite.date}</p>
          </div>

          <div className="p-5">
            {tip ? (
              <>
                <p className="text-center text-sm font-bold uppercase tracking-widest text-stone-500">Suggested shagun</p>
                <p className="text-center font-display text-6xl font-bold text-maroon-700">{rupees(tip.amount)}</p>
                <p className="mt-1 text-center font-hand text-2xl text-gold-600">A reference, not an obligation.</p>
                <ul className="mt-4 space-y-1 rounded-2xl bg-gold-100 p-4 text-sm text-stone-700">
                  <li>💛 {who.name} ({who.place}) gave us <b>{rupees(tip.basedOn.amount)}</b> at {tip.basedOn.event}, {tip.basedOn.date}.</li>
                  {tip.years >= 1 && <li>📈 Adjusted a little for the {Math.floor(tip.years)} year(s) since then.</li>}
                  <li>🪔 Rounded to end in 1, as is custom.</li>
                </ul>
                <button onClick={() => onOpenFamily(who)} className="mt-4 w-full rounded-xl border-2 border-maroon-700/70 py-2.5 font-semibold text-maroon-700 hover:bg-maroon-50">
                  See the full family timeline →
                </button>
              </>
            ) : (
              <p className="text-center text-stone-600">
                We haven't received a gift from this family yet, so there's nothing to compare. Give what feels right. 🙏
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
