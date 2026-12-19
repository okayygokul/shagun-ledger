import { useState } from 'react'
import { thankYou } from '../api'

// "Say thanks" → asks the AI for a warm WhatsApp message, with Copy and WhatsApp buttons.
// `request` is the /thanks body: {giftId} or {personId} or {envelope}.
export default function ThanksButton({ request, label = '💌 Say thanks', className = '' }) {
  const [open, setOpen] = useState(false)
  const [msg, setMsg] = useState(null)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const [couple, setCouple] = useState(() => localStorage.getItem('shagun-couple') || '')
  const [busy, setBusy] = useState(false)

  function start(e) {
    e.stopPropagation()
    setOpen(true)
    setMsg(null)
    setError('')
  }
  async function write() {
    if (!couple.trim()) return setError('Please type your names first (e.g. Anu & Vishnu).')
    localStorage.setItem('shagun-couple', couple.trim())
    setBusy(true)
    setError('')
    try {
      setMsg(await thankYou({ ...request, couple: couple.trim() }))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  async function copy() {
    await navigator.clipboard.writeText(msg.text)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <>
      <button onClick={start} className={`rounded-full bg-gold-100 px-3 py-1.5 text-sm font-semibold text-maroon-700 ring-1 ring-gold-300 hover:bg-gold-200 ${className}`}>
        {label}
      </button>
      {open && (
        <div className="fixed inset-0 z-[70] flex items-end justify-center bg-black/50 p-3 backdrop-blur-sm md:items-center" onClick={() => setOpen(false)}>
          <div className="paper animate-pop w-full max-w-md rounded-3xl p-5" onClick={(e) => e.stopPropagation()}>
            <p className="font-display text-2xl font-bold text-maroon-800">A thank-you note</p>
            <label className="mt-3 block text-xs font-bold uppercase tracking-wider text-stone-500">
              From (your names)
              <input
                value={couple} onChange={(e) => setCouple(e.target.value)} placeholder="Anu & Vishnu"
                className="mt-1 w-full rounded-xl border border-gold-200 bg-white px-3 py-2.5 text-base font-normal normal-case tracking-normal text-stone-800 outline-none focus:ring-4 focus:ring-gold-100"
              />
            </label>
            <button onClick={write} disabled={busy} className="btn-festive mt-3 w-full rounded-xl py-2.5 font-semibold text-white disabled:opacity-60">
              {busy ? 'Writing it with love…' : msg ? '✨ Write another' : '✨ Write the message'}
            </button>
            {error && <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
            {msg && (
              <>
                <p className="mt-3 whitespace-pre-wrap rounded-2xl bg-white p-4 text-lg leading-relaxed text-stone-800 ring-1 ring-gold-200">{msg.text}</p>
                {msg.text_en && msg.text_en !== msg.text && <p className="mt-2 text-sm italic text-stone-500">{msg.text_en}</p>}
                <div className="mt-4 flex gap-2">
                  <button onClick={copy} className="flex-1 rounded-xl border-2 border-maroon-700/70 py-2.5 font-semibold text-maroon-700">
                    {copied ? '✓ Copied' : '📋 Copy'}
                  </button>
                  <a
                    href={`https://wa.me/?text=${encodeURIComponent(msg.text)}`}
                    target="_blank" rel="noreferrer"
                    className="flex-1 rounded-xl bg-emerald-600 py-2.5 text-center font-semibold text-white hover:bg-emerald-700"
                  >
                    WhatsApp
                  </a>
                </div>
              </>
            )}
            <button onClick={() => setOpen(false)} className="mt-3 w-full text-sm text-stone-500 underline">close</button>
          </div>
        </div>
      )}
    </>
  )
}
