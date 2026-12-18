import { LOW_CONFIDENCE } from '../format'

// One editable field. Shows yellow when the AI wasn't sure (confidence < 0.7).
export default function Field({ label, value, onChange, confidence, type = 'text', hint, big }) {
  const low = confidence != null && confidence < LOW_CONFIDENCE
  return (
    <label className="block">
      <div className="mb-1 flex items-center justify-between">
        <span className="text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">{label}</span>
        {confidence != null && (
          <span
            className={`flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
              low ? 'bg-amber-100 text-amber-800' : 'bg-emerald-50 text-emerald-700'
            }`}
          >
            {low ? '⚠ Please check' : '✓ Looks right'} · {Math.round(confidence * 100)}%
          </span>
        )}
      </div>
      <input
        type={type}
        inputMode={type === 'number' ? 'numeric' : undefined}
        value={value ?? ''}
        onChange={(e) => onChange(type === 'number' ? e.target.value.replace(/[^0-9]/g, '') : e.target.value)}
        className={`w-full rounded-xl border px-3.5 py-3 outline-none transition focus:ring-4 ${big ? 'text-xl font-semibold' : 'text-base'} ${
          low
            ? 'low-glow border-amber-400 bg-yellow-100 focus:ring-amber-200'
            : 'border-gold-200 bg-white focus:border-gold-400 focus:ring-gold-100'
        }`}
      />
      {hint && <p className="mt-1 font-hand text-lg leading-tight text-stone-500">{hint}</p>}
    </label>
  )
}
