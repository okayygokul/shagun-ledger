import { useEffect, useState } from 'react'
import { isSoundOn, onSoundChange, setSoundOn } from '../sound'

// Two round toggles: music on/off and snow on/off.
const round =
  'relative flex h-12 w-12 items-center justify-center rounded-full border border-gold-300/50 text-2xl shadow-lg shadow-black/40 transition hover:scale-110'

export default function SnowControls({ snow, setSnow }) {
  const [sound, setSound] = useState(isSoundOn())
  useEffect(() => onSoundChange(setSound), [])

  return (
    <div className="fixed right-3 top-3 z-50 flex gap-2 md:bottom-6 md:right-6 md:top-auto">
      <button
        onClick={() => setSoundOn(!sound)}
        aria-label={sound ? 'Mute music' : 'Play festive music'}
        aria-pressed={sound}
        title={sound ? 'Mute music' : 'Play music'}
        className={`${round} ${sound ? 'bg-gold-400' : 'sound-nudge bg-maroon-900'}`}
      >
        {sound ? '🔊' : '🔇'}
      </button>
      <button
        onClick={() => setSnow((s) => ({ ...s, on: !s.on }))}
        aria-label={snow.on ? 'Stop snow' : 'Start snow'}
        aria-pressed={snow.on}
        title={snow.on ? 'Stop snow' : 'Start snow'}
        className={`${round} ${snow.on ? 'bg-maroon-900' : 'bg-maroon-950'}`}
      >
        <span className={snow.on ? '' : 'opacity-40'}>❄️</span>
        {!snow.on && <span className="absolute h-0.5 w-8 rotate-45 rounded bg-gold-300" />}
      </button>
    </div>
  )
}
