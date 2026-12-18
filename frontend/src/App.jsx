import { useEffect, useState } from 'react'
import Scan from './screens/Scan'
import Review from './screens/Review'
import Ledger from './screens/Ledger'
import Household from './screens/Household'
import Invite from './screens/Invite'
import { personKey } from './match'
import Snowfall from './components/Snowfall'
import SnowControls from './components/SnowControls'
import { Garland, StringLights, Diya } from './components/Decor'
import { FAKE_LEDGER, FAKE_GIVEN } from './fakeData'
import { sfx } from './sound'
import { loadGifts, usingApi } from './api'

const TABS = [
  { id: 'scan', label: 'Scan', icon: '📷' },
  { id: 'review', label: 'Review', icon: '✍️' },
  { id: 'ledger', label: 'Ledger', icon: '📒' },
  { id: 'family', label: 'Family', icon: '👨‍👩‍👧' },
  { id: 'invite', label: 'Invite', icon: '💌' },
]

function loadLedger() {
  try {
    const saved = JSON.parse(localStorage.getItem('shagun-ledger'))
    if (Array.isArray(saved)) return saved
  } catch { /* ignore bad data */ }
  return FAKE_LEDGER
}

function loadSnow() {
  try {
    return { on: true, density: 1, ...JSON.parse(localStorage.getItem('shagun-snow')) }
  } catch {
    return { on: true, density: 1 }
  }
}

export default function App({ signOut, user }) {
  const [tab, setTab] = useState('scan')
  const [pending, setPending] = useState([]) // envelopes waiting for review
  const [photo, setPhoto] = useState(null) // preview URL of last scanned photo
  const [ledger, setLedger] = useState(loadLedger)
  const [given, setGiven] = useState(FAKE_GIVEN)

  // load the family's gifts from the server; keep the local copy if it fails
  useEffect(() => {
    if (!usingApi) return
    loadGifts()
      .then(({ received, given: gv }) => {
        setLedger((local) => [...local.filter((g) => g.offline), ...received])
        if (gv.length) setGiven(gv)
      })
      .catch((err) => {
        console.warn('Could not load gifts from the server, showing the copy on this device', err)
        setToast('📴 Offline: showing gifts saved on this device')
      })
  }, [])
  const [snow, setSnow] = useState(loadSnow)
  const [sweep, setSweep] = useState(0)
  const [personId, setPersonId] = useState(null)
  const [toast, setToast] = useState('')

  useEffect(() => {
    if (!toast) return
    const id = setTimeout(() => setToast(''), 3200)
    return () => clearTimeout(id)
  }, [toast])

  useEffect(() => {
    localStorage.setItem('shagun-ledger', JSON.stringify(ledger))
  }, [ledger])
  useEffect(() => {
    localStorage.setItem('shagun-snow', JSON.stringify(snow))
  }, [snow])

  function onScanned(envelopes, photoUrl) {
    setPending(envelopes)
    setPhoto(photoUrl)
    setTab('review')
  }

  function onSaved(gifts, { offline } = {}) {
    setLedger((l) => [...gifts, ...l])
    setPending([])
    setPhoto(null)
    setTab('ledger')
    sfx('save')
    setToast(offline ? '📴 Server busy: saved on this device for now' : `🎉 ${gifts.length > 1 ? gifts.length + ' blessings' : 'Blessing'} saved to the family book`)
  }

  const openFamily = (g) => {
    setPersonId(personKey(g))
    go('family')
  }

  const go = (id) => {
    setTab(id)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div className="pattern relative min-h-screen pb-28 md:pb-16">
      <Snowfall enabled={snow.on} density={snow.density} clearSignal={sweep} />

      <header className="relative overflow-hidden pt-24 md:pt-28">
        <Garland strands={16} />
        <div className="relative mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 pb-6 md:px-8">
          <button onClick={() => go('scan')} className="flex items-center gap-3 text-left">
            <Diya className="h-12 w-12 drop-shadow-[0_0_14px_rgba(251,191,36,.8)] md:h-14 md:w-14" />
            <div>
              <h1 className="gold-text font-display text-3xl font-bold leading-none md:text-4xl">Shagun Ledger</h1>
              <p className="font-hand text-lg leading-tight text-gold-200/90 md:text-xl">
                where every blessing is remembered
              </p>
            </div>
          </button>

          {signOut && (
            <button
              onClick={signOut}
              title={user?.signInDetails?.loginId}
              className="order-last rounded-full border border-gold-300/40 px-3 py-1.5 text-xs font-semibold text-gold-100 hover:bg-white/10 md:ml-2"
            >
              Sign out
            </button>
          )}

          {/* desktop nav */}
          <nav className="hidden items-center gap-1 rounded-full border border-gold-300/30 bg-white/5 p-1 backdrop-blur md:flex">
            {TABS.map((t) => (
              <button
                key={t.id}
                onClick={() => go(t.id)}
                className={`relative rounded-full px-4 py-2 text-sm font-semibold transition ${
                  tab === t.id
                    ? 'bg-gradient-to-r from-gold-300 to-gold-500 text-maroon-900 shadow-lg shadow-gold-500/30'
                    : 'text-gold-100 hover:bg-white/10'
                }`}
              >
                <span className="mr-1.5">{t.icon}</span>
                {t.label}
                {t.id === 'review' && pending.length > 0 && (
                  <span className="ml-2 rounded-full bg-maroon-600 px-1.5 text-[11px] text-white">{pending.length}</span>
                )}
              </button>
            ))}
          </nav>
        </div>
        <div className="relative h-8">
          <StringLights count={22} />
        </div>
      </header>

      <main key={tab} className="relative z-10 mx-auto max-w-6xl px-4 md:px-8">
        {tab === 'scan' && <Scan onScanned={onScanned} recent={ledger} />}
        {tab === 'review' && (
          <Review envelopes={pending} photo={photo} ledger={ledger} onSaved={onSaved} onScanAgain={() => go('scan')} />
        )}
        {tab === 'ledger' && <Ledger gifts={ledger} onOpen={openFamily} />}
        {tab === 'family' && <Household gifts={ledger} given={given} personId={personId} onPick={setPersonId} />}
        {tab === 'invite' && <Invite gifts={ledger} onOpenFamily={openFamily} />}
      </main>

      {toast && (
        <div className="animate-pop fixed left-1/2 top-5 z-[60] -translate-x-1/2 whitespace-nowrap rounded-full border border-gold-300 bg-ivory px-5 py-3 font-semibold text-maroon-800 shadow-2xl shadow-black/50">
          {toast}
        </div>
      )}

      <SnowControls snow={snow} setSnow={setSnow} onSweep={() => setSweep((n) => n + 1)} />

      {/* phone nav */}
      <nav className="fixed inset-x-3 bottom-3 z-50 grid grid-cols-5 rounded-2xl border border-gold-300/30 bg-maroon-950/80 p-1.5 pb-[max(.375rem,env(safe-area-inset-bottom))] shadow-2xl shadow-black/60 backdrop-blur-lg md:hidden">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => go(t.id)}
            className={`relative flex flex-col items-center gap-0.5 rounded-xl py-2 text-[11px] font-semibold transition ${
              tab === t.id ? 'bg-gradient-to-b from-gold-300 to-gold-500 text-maroon-900' : 'text-gold-100/80'
            }`}
          >
            <span className={`text-xl transition ${tab === t.id ? 'scale-110' : ''}`}>{t.icon}</span>
            {t.label}
            {t.id === 'review' && pending.length > 0 && (
              <span className="animate-pop absolute right-[12%] top-1 rounded-full bg-maroon-600 px-1.5 text-[10px] text-white">
                {pending.length}
              </span>
            )}
          </button>
        ))}
      </nav>
    </div>
  )
}
