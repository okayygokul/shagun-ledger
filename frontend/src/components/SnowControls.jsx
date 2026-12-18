import { useEffect, useState } from 'react'
import { isSoundOn, onSoundChange, setSoundOn } from '../sound'

// Little floating panel to control the snowfall
export default function SnowControls({ snow, setSnow, onSweep }) {
  const [open, setOpen] = useState(false)
  const [sound, setSound] = useState(isSoundOn())
  useEffect(() => onSoundChange(setSound), [])
  return (
    <div className="fixed right-3 top-3 z-50 flex flex-col-reverse items-end gap-2 md:top-auto md:bottom-6 md:right-6 md:flex-col">
      {open && (
        <div className="animate-pop w-60 origin-bottom-right rounded-2xl border border-gold-300/40 bg-maroon-950/85 p-4 text-gold-100 shadow-2xl backdrop-blur-lg">
          <p className="font-display text-lg font-semibold text-gold-200">Festive sky</p>
          <p className="mb-3 text-xs text-gold-100/70">Move your mouse or finger to push the snow and petals.</p>
          <label className="mb-3 flex items-center justify-between text-sm">
            Snowfall
            <button
              role="switch"
              aria-checked={snow.on}
              onClick={() => setSnow((s) => ({ ...s, on: !s.on }))}
              className={`relative h-6 w-11 rounded-full transition ${snow.on ? 'bg-gold-500' : 'bg-white/20'}`}
            >
              <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${snow.on ? 'left-5.5' : 'left-0.5'}`} />
            </button>
          </label>
          <label className="mb-3 block text-sm">
            <span className="flex justify-between">Amount <span className="text-gold-300">{Math.round(snow.density * 100)}%</span></span>
            <input
              type="range" min="0.3" max="2" step="0.1" value={snow.density}
              onChange={(e) => setSnow((s) => ({ ...s, density: Number(e.target.value) }))}
              className="mt-1 w-full accent-gold-500"
            />
          </label>
          <button onClick={onSweep} className="w-full rounded-lg bg-white/10 py-2 text-sm font-semibold hover:bg-white/20">
            🧹 Sweep the snow
          </button>
        </div>
      )}
      <div className="flex gap-2">
        <button
          onClick={() => setSoundOn(!sound)}
          aria-label={sound ? 'Mute music' : 'Play festive music'}
          title={sound ? 'Mute music' : 'Play festive music'}
          className={`relative flex h-12 items-center gap-2 rounded-full border border-gold-300/50 bg-maroon-900/80 px-4 text-xl text-gold-100 shadow-xl shadow-black/50 backdrop-blur transition hover:scale-105 ${sound ? '' : 'sound-nudge'}`}
        >
          {sound ? '🔊' : '🔇'}
          <span className="hidden text-sm font-semibold sm:inline">{sound ? 'Music on' : 'Play music'}</span>
          {sound && <span className="eq absolute -right-1 -top-1 flex h-4 items-end gap-[2px]"><i /><i /><i /></span>}
        </button>
        <button
          onClick={() => setOpen((o) => !o)}
          aria-label="Snow settings"
          className="flex h-12 w-12 items-center justify-center rounded-full border border-gold-300/50 bg-maroon-900/80 text-2xl shadow-xl shadow-black/50 backdrop-blur transition hover:rotate-45 hover:scale-110"
        >
          ❄️
        </button>
      </div>
    </div>
  )
}
