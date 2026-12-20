import { useRef, useState } from 'react'
import { scanPhoto, usingApi } from '../api'
import { FAKE_SCAN_RESULT } from '../fakeData'
import { rupees } from '../format'
import FamilyScene from '../components/FamilyScene'
import useIsDesktop from '../useIsDesktop'

const STEPS = [
  { icon: '📸', title: 'Snap the envelope', text: 'Malayalam, Tamil, Hindi or English handwriting.' },
  { icon: '✨', title: 'AI reads it', text: 'Name, place, amount and the blessing, in seconds.' },
  { icon: '🤝', title: 'Remember & return', text: 'Know what to give back when their invite arrives.' },
]

export default function Scan({ onScanned, recent = [] }) {
  const cameraRef = useRef(null)
  const uploadRef = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [preview, setPreview] = useState(null)
  const [drag, setDrag] = useState(false)
  const [retry, setRetry] = useState(null) // {file, key} when the AI was busy

  async function handleFile(file, key = null) {
    if (!file) return
    const url = key ? preview : URL.createObjectURL(file)
    setPreview(url)
    setError('')
    setRetry(null)
    setBusy(true)
    try {
      const result = await scanPhoto(file, 'envelope', key)
      if (!result.envelopes?.length) throw new Error('No envelope found in this photo. Try a closer, clearer photo.')
      onScanned(result.envelopes, url)
    } catch (err) {
      setError(err.message || 'Something went wrong')
      if (err.retryable || err.key) setRetry({ file, key: err.key })
    } finally {
      setBusy(false)
    }
  }
  const onInput = (e) => {
    const f = e.target.files?.[0]
    e.target.value = ''
    handleFile(f)
  }

  const memories = recent.slice(0, 3)
  const desktop = useIsDesktop()

  return (
    <div className="grid items-start gap-8 md:grid-cols-[1.1fr_1fr] md:gap-12">
      {!desktop && (
        <section className="animate-fade-up -mt-2">
          <p className="text-center font-hand text-2xl text-gold-200">a blessing, passed from hand to hand</p>
          <FamilyScene />
        </section>
      )}
      {/* story side */}
      <section className="stagger order-3 md:order-1 md:pt-4">
        <p className="font-hand text-2xl text-gold-300">Moi · Shagun · Chandlo</p>
        <p className="frost mt-2 inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-semibold md:text-sm">
          <span aria-hidden="true">❄</span> In India, winter is wedding season
        </p>
        <h2 className="mt-1 font-display text-4xl font-bold leading-tight text-ivory md:text-6xl">
          Every envelope <br className="hidden md:block" />
          carries a <span className="gold-text italic">blessing.</span>
        </h2>
        <p className="mt-4 max-w-lg text-base leading-relaxed text-gold-100/80 md:text-lg">
          Turn the stack of wedding gift envelopes into a family memory book: who came, from where,
          what they gave, so when their family celebrates, you remember too. From November to February the
          invites pile up as fast as the snow; Shagun Ledger keeps every one of them straight.
        </p>

        {desktop && (
          <div className="mt-6 rounded-3xl border border-gold-300/20 bg-white/5 p-3 backdrop-blur-sm">
            <FamilyScene />
          </div>
        )}

        <ol className="mt-8 grid gap-3 sm:grid-cols-3">
          {STEPS.map((s, i) => (
            <li key={s.title} className="rounded-2xl border border-gold-300/20 bg-white/5 p-4 backdrop-blur-sm transition hover:-translate-y-1 hover:bg-white/10">
              <div className="flex items-center gap-2">
                <span className="text-2xl">{s.icon}</span>
                <span className="font-display text-sm font-bold text-gold-300">0{i + 1}</span>
              </div>
              <p className="mt-2 font-semibold text-ivory">{s.title}</p>
              <p className="text-sm text-gold-100/70">{s.text}</p>
            </li>
          ))}
        </ol>

        {memories.length > 0 && (
          <div className="mt-10">
            <p className="font-hand text-2xl text-gold-200">From the family album…</p>
            <div className="mt-4 flex justify-center gap-2 sm:justify-start sm:gap-4">
              {memories.map((g, i) => (
                <figure
                  key={g.id}
                  className="polaroid animate-float w-28 sm:w-36"
                  style={{ '--r': `${[-6, 3, -2][i]}deg`, animationDelay: `${i * 0.8}s` }}
                >
                  <div className="sepia-photo flex aspect-square flex-col items-center justify-center bg-gradient-to-br from-gold-200 via-gold-100 to-maroon-100 text-center">
                    <span className="text-3xl">💌</span>
                    <span className="mt-1 font-display text-lg font-bold text-maroon-700">{rupees(g.amount)}</span>
                  </div>
                  <figcaption className="mt-2 text-center font-hand text-lg leading-none text-stone-700">
                    {g.name_native || g.name}
                    <span className="block text-sm text-stone-500">{g.place}</span>
                  </figcaption>
                </figure>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* scan card */}
      <section className="order-1 md:order-2 md:sticky md:top-6">
        <div
          data-snow-ledge
          className={`paper animate-fade-up rounded-3xl p-5 transition md:p-7 ${drag ? 'scale-[1.02] ring-4 ring-gold-400' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); handleFile(e.dataTransfer.files?.[0]) }}
        >
          <div className="flex items-baseline justify-between">
            <h3 className="font-display text-2xl font-bold text-maroon-800">Scan an envelope</h3>
            <span className="font-hand text-lg text-gold-600">step 1</span>
          </div>
          <p className="text-sm text-stone-500">Lay it flat in good light. We'll do the reading.</p>

          <div className="relative mx-auto mt-5 w-full max-w-sm rotate-[-1.5deg] transition hover:rotate-0">
            <div className="polaroid">
              <div className="relative flex aspect-[4/3] items-center justify-center overflow-hidden bg-gradient-to-br from-gold-100 to-gold-200">
                {preview ? (
                  <img src={preview} alt="Envelope" className="sepia-photo h-full w-full object-cover" />
                ) : (
                  <div className="text-center text-stone-500">
                    <div className="animate-float text-6xl">✉️</div>
                    <p className="mt-2 hidden text-sm md:block">Drop a photo here</p>
                  </div>
                )}
                {busy && (
                  <div className="absolute inset-0 overflow-hidden bg-maroon-900/30">
                    <div className="scanline absolute inset-x-0 h-16 bg-gradient-to-b from-transparent via-gold-300/70 to-transparent" />
                  </div>
                )}
              </div>
              <p className="absolute bottom-2 left-0 right-0 text-center font-hand text-xl text-stone-600">
                {busy ? 'reading the handwriting…' : preview ? 'got it!' : 'your envelope goes here'}
              </p>
            </div>
            <span className="absolute -top-3 left-1/2 h-6 w-20 -translate-x-1/2 rotate-2 bg-gold-200/80 shadow-sm" />
          </div>

          <div className="mt-7 flex flex-col gap-3">
            <button
              disabled={busy}
              onClick={() => cameraRef.current.click()}
              className="btn-festive rounded-2xl py-4 text-lg font-semibold text-white disabled:opacity-60"
            >
              {busy ? (
                <span className="inline-flex items-center gap-3">
                  <span className="h-5 w-5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                  Reading…
                </span>
              ) : (
                '📷 Take photo'
              )}
            </button>
            <button
              disabled={busy}
              onClick={() => uploadRef.current.click()}
              className="rounded-2xl border-2 border-maroon-700/80 bg-white/60 py-3 font-semibold text-maroon-700 transition hover:bg-maroon-50 disabled:opacity-60"
            >
              🖼️ Upload from gallery
            </button>
          </div>

          {error && (
            <div className="mt-3 rounded-xl bg-red-50 p-3 text-sm text-red-700">
              <p>{error}</p>
              {retry && (
                <button onClick={() => handleFile(retry.file, retry.key)} className="mr-4 mt-2 font-semibold text-maroon-700 underline">
                  🔄 Try again
                </button>
              )}
              <button
                onClick={() => onScanned(structuredClone(FAKE_SCAN_RESULT).envelopes, preview)}
                className="mt-2 font-semibold text-maroon-700 underline"
              >
                Use a sample envelope instead
              </button>
            </div>
          )}
          <p className="mt-4 flex items-center justify-center gap-2 text-xs text-stone-500">
            <span className={`h-2 w-2 rounded-full ${usingApi ? 'bg-emerald-500' : 'bg-amber-400'}`} />
            {usingApi ? 'Live AI reader (AWS + Gemini)' : 'Demo mode: sample data, no server'}
          </p>
        </div>
      </section>

      <input ref={cameraRef} type="file" accept="image/*" capture="environment" hidden onChange={onInput} />
      <input ref={uploadRef} type="file" accept="image/*" hidden onChange={onInput} />
    </div>
  )
}
