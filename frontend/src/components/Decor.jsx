import { useEffect, useRef, useState } from 'react'

// Festive decorations: twinkling string lights and a swaying marigold garland (thoranam).

export function StringLights({ count = 18 }) {
  const colors = ['#fde047', '#fb923c', '#f472b6', '#fef3c7', '#facc15']
  const bulbs = Array.from({ length: count }, (_, i) => {
    const x = (i + 0.5) / count
    const y = 6 + Math.sin(x * Math.PI * 3) * 5 + 8 * Math.sin(x * Math.PI)
    return { x: x * 100, y, c: colors[i % colors.length], d: (i * 0.37) % 2 }
  })
  return (
    <div className="pointer-events-none absolute inset-x-0 top-0 h-10 overflow-visible" aria-hidden="true">
      <svg className="absolute inset-0 h-full w-full" preserveAspectRatio="none" viewBox="0 0 100 30">
        <path
          d={'M0 4 ' + bulbs.map((b) => `L${b.x} ${b.y}`).join(' ') + ' L100 4'}
          stroke="#3f1d1d" strokeWidth="0.4" fill="none" vectorEffect="non-scaling-stroke"
        />
      </svg>
      {bulbs.map((b, i) => (
        <span
          key={i}
          className="bulb absolute h-2.5 w-2 rounded-full"
          style={{ left: `${b.x}%`, top: `${(b.y / 30) * 100}%`, background: b.c, color: b.c, animationDelay: `${b.d}s` }}
        />
      ))}
    </div>
  )
}

function Flower({ cx, cy, r, c }) {
  return (
    <g>
      <circle cx={cx} cy={cy} r={r} fill={c} />
      <circle cx={cx} cy={cy} r={r * 0.62} fill="#fff" opacity="0.12" />
      <circle cx={cx - r * 0.3} cy={cy - r * 0.3} r={r * 0.25} fill="#fff" opacity="0.35" />
    </g>
  )
}

const BULB_COLORS = ['#fde047', '#fb923c', '#f472b6', '#fef3c7', '#facc15']

// Marigold garland draped in U-shaped swags (thoranam), with fairy lights hanging along it.
// Drawn in real pixels (no stretching), re-laid out when the window width changes.
export function Garland() {
  const ref = useRef(null)
  const [w, setW] = useState(0)
  useEffect(() => {
    const el = ref.current
    const ro = new ResizeObserver(([e]) => setW(Math.round(e.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const small = w < 640
  const R = small ? 6 : 8 // flower radius
  const span = small ? 130 : 210 // width of one swag
  const dip = small ? 46 : 72 // how low each U hangs
  const n = Math.max(1, Math.round(w / span))
  const sw = w / n
  const top = R + 2
  const H = top + dip + (small ? 52 : 70)

  // point on swag i at t: a cubic curve with both handles pointing straight down → a round U of depth `dip`
  const ctrl = (i, extra) => {
    const x1 = i * sw, x2 = (i + 1) * sw, inset = sw * 0.06, cy = top + ((dip + extra) * 4) / 3
    return { x1, x2, c1x: x1 + inset, c2x: x2 - inset, cy }
  }
  const at = (i, t, extra = 0) => {
    const { x1, x2, c1x, c2x, cy } = ctrl(i, extra)
    const u = 1 - t
    return {
      x: u * u * u * x1 + 3 * u * u * t * c1x + 3 * u * t * t * c2x + t * t * t * x2,
      y: u * u * u * top + 3 * u * u * t * cy + 3 * u * t * t * cy + t * t * t * top,
    }
  }
  const wirePath = (i, extra) => {
    const { x1, x2, c1x, c2x, cy } = ctrl(i, extra)
    return `M${x1} ${top} C${c1x} ${cy} ${c2x} ${cy} ${x2} ${top}`
  }
  const perSwag = Math.max(10, Math.round((sw + dip * 1.6) / (R * 1.55)))
  const lightOffset = small ? 16 : 24

  return (
    <div ref={ref} className="pointer-events-none absolute inset-x-0 top-0" style={{ height: H }} aria-hidden="true">
      {w > 0 && (
        <svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} className="garland-bob block overflow-visible">
          <rect x="0" y="0" width={w} height="4" fill="#b45309" />
          {Array.from({ length: n }, (_, i) => {
            const lp = (t) => at(i, t, lightOffset)
            return (
              <g key={i}>
                {/* fairy-light wire, a little below the flowers */}
                <path d={wirePath(i, lightOffset)} stroke="#3f2a10" strokeWidth="1.2" fill="none" />
                {/* the marigold swag */}
                {Array.from({ length: perSwag + 1 }, (_, k) => {
                  const p = at(i, k / perSwag)
                  return <Flower key={k} cx={p.x} cy={p.y} r={R} c={(k + i) % 3 === 0 ? '#ea580c' : k % 2 ? '#f59e0b' : '#fbbf24'} />
                })}
                {/* bulbs */}
                {[0.12, 0.3, 0.5, 0.7, 0.88].map((t, k) => {
                  const p = lp(t)
                  const c = BULB_COLORS[(i * 5 + k) % BULB_COLORS.length]
                  return (
                    <g key={'b' + k} className="bulb-svg" style={{ animationDelay: `${((i * 5 + k) * 0.37) % 2}s` }}>
                      <circle cx={p.x} cy={p.y + 6} r={small ? 6 : 8} fill={c} opacity="0.3" />
                      <rect x={p.x - 1.5} y={p.y} width="3" height="3" fill="#3f2a10" />
                      <ellipse cx={p.x} cy={p.y + 6} rx={small ? 2.6 : 3.2} ry={small ? 3.4 : 4.2} fill={c} />
                    </g>
                  )
                })}
                {/* tassel at the middle of each U: two flowers and a mango leaf */}
                {(() => {
                  const m = at(i, 0.5)
                  return (
                    <g>
                      <Flower cx={m.x} cy={m.y + R * 1.8} r={R * 0.85} c="#ea580c" />
                      <Flower cx={m.x} cy={m.y + R * 3.4} r={R * 0.75} c="#f59e0b" />
                      <path d={`M${m.x} ${m.y + R * 4} q${R * 0.7} ${R * 1.1} 0 ${R * 2.2} q${-R * 0.7} ${-R * 1.1} 0 ${-R * 2.2}`} fill="#16a34a" />
                    </g>
                  )
                })()}
              </g>
            )
          })}
          {/* rosettes where the swags meet */}
          {Array.from({ length: n + 1 }, (_, i) => (
            <Flower key={'r' + i} cx={i * sw} cy={top} r={R * 1.25} c="#c2410c" />
          ))}
          {/* fresh snow settled on the rosettes and the top of the garland */}
          <rect x="0" y="-1" width={w} height="3" rx="1.5" fill="#f4f9ff" opacity="0.9" />
          {Array.from({ length: n + 1 }, (_, i) => (
            <path
              key={'s' + i}
              d={`M${i * sw - R * 1.2} ${top - R * 0.45} q${R * 0.3} ${-R * 1.05} ${R * 1.2} ${-R * 0.95} q${R * 0.9} ${-R * 0.1} ${R * 1.2} ${R * 0.95} z`}
              fill="#fff"
              opacity="0.95"
            />
          ))}
        </svg>
      )}
    </div>
  )
}

// Glowing oil lamp
export function Diya({ className = '' }) {
  return (
    <svg viewBox="0 0 40 40" className={className} aria-hidden="true">
      <ellipse className="flame" cx="20" cy="13" rx="4" ry="9" fill="url(#fl)" />
      <defs>
        <radialGradient id="fl" cx="50%" cy="70%" r="60%">
          <stop offset="0%" stopColor="#fff7d6" />
          <stop offset="45%" stopColor="#fbbf24" />
          <stop offset="100%" stopColor="#ea580c" stopOpacity="0" />
        </radialGradient>
      </defs>
      <path d="M4 22 Q20 40 36 22 Q20 28 4 22Z" fill="#b45309" />
      <path d="M4 22 Q20 28 36 22" stroke="#fcd34d" strokeWidth="1.2" fill="none" />
    </svg>
  )
}
