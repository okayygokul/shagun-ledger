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
      <circle cx={cx} cy={cy} r={r * 0.62} fill="#fff7" opacity="0.25" />
      <circle cx={cx - r * 0.3} cy={cy - r * 0.3} r={r * 0.25} fill="#fff" opacity="0.35" />
    </g>
  )
}

// A hanging strand of marigolds with a mango leaf at the end
function Strand({ x, len, delay, alt }) {
  const flowers = Array.from({ length: len }, (_, i) => i)
  return (
    <g className="sway" style={{ transformOrigin: `${x}px 0px`, animationDelay: `${delay}s` }}>
      <line x1={x} y1="0" x2={x} y2={len * 9 + 4} stroke="#14532d" strokeWidth="0.6" />
      {flowers.map((i) => (
        <Flower key={i} cx={x} cy={6 + i * 9} r={4.4} c={(i + alt) % 2 ? '#f59e0b' : '#ea580c'} />
      ))}
      <path
        d={`M${x} ${len * 9 + 2} q5 8 0 16 q-5 -8 0 -16`}
        fill="#16a34a" stroke="#14532d" strokeWidth="0.4"
      />
    </g>
  )
}

export function Garland({ strands = 14 }) {
  const W = 400
  const step = W / strands
  return (
    <svg
      className="pointer-events-none absolute inset-x-0 top-0 h-20 w-full md:h-24"
      viewBox={`0 0 ${W} 60`}
      preserveAspectRatio="xMidYMin slice"
      aria-hidden="true"
    >
      <rect x="0" y="0" width={W} height="3" fill="#b45309" />
      {Array.from({ length: strands }, (_, i) => (
        <Strand key={i} x={step / 2 + i * step} len={i % 2 ? 3 : 5} delay={(i % 5) * 0.4} alt={i} />
      ))}
    </svg>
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
