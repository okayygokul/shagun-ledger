import { useCallback, useEffect, useRef, useState } from 'react'
import { sfx } from '../sound'

// Two families at a wedding. The elders hand over the shagun envelope to the
// couple, who light up. Drag the envelope away and everyone gets sad;
// put it back in the couple's hands and they cheer again.

const GIVE_HAND = { x: 252, y: 186 }
const TAKE_HAND = { x: 392, y: 186 }
const SNAP = 60

const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y)

function Face({ x, y, mood }) {
  const happy = mood === 'happy'
  const sad = mood === 'sad'
  return (
    <g>
      {/* eyes */}
      {happy ? (
        <>
          <path d={`M${x - 11} ${y - 1} q4 -5 8 0`} stroke="#2b1a12" strokeWidth="2.2" fill="none" strokeLinecap="round" />
          <path d={`M${x + 3} ${y - 1} q4 -5 8 0`} stroke="#2b1a12" strokeWidth="2.2" fill="none" strokeLinecap="round" />
        </>
      ) : (
        <>
          <circle cx={x - 7} cy={y - 1} r="2.4" fill="#2b1a12" />
          <circle cx={x + 7} cy={y - 1} r="2.4" fill="#2b1a12" />
        </>
      )}
      {/* brows */}
      {sad ? (
        <>
          <path d={`M${x - 12} ${y - 8} l8 -3`} stroke="#2b1a12" strokeWidth="1.8" strokeLinecap="round" />
          <path d={`M${x + 12} ${y - 8} l-8 -3`} stroke="#2b1a12" strokeWidth="1.8" strokeLinecap="round" />
        </>
      ) : (
        <>
          <path d={`M${x - 11} ${y - 9} q4 -3 8 0`} stroke="#2b1a12" strokeWidth="1.6" fill="none" strokeLinecap="round" />
          <path d={`M${x + 3} ${y - 9} q4 -3 8 0`} stroke="#2b1a12" strokeWidth="1.6" fill="none" strokeLinecap="round" />
        </>
      )}
      {/* cheeks */}
      {happy && (
        <>
          <ellipse cx={x - 12} cy={y + 6} rx="4" ry="2.5" fill="#f472b6" opacity=".45" />
          <ellipse cx={x + 12} cy={y + 6} rx="4" ry="2.5" fill="#f472b6" opacity=".45" />
        </>
      )}
      {/* mouth */}
      {happy && <path d={`M${x - 8} ${y + 7} q8 10 16 0 z`} fill="#7f1d1d" stroke="#2b1a12" strokeWidth="1.2" />}
      {mood === 'neutral' && <path d={`M${x - 5} ${y + 9} q5 3 10 0`} stroke="#2b1a12" strokeWidth="1.8" fill="none" strokeLinecap="round" />}
      {sad && <path d={`M${x - 7} ${y + 12} q7 -7 14 0`} stroke="#2b1a12" strokeWidth="2" fill="none" strokeLinecap="round" />}
      {/* tear */}
      {sad && <path className="tear" d={`M${x + 8} ${y + 3} q-3 5 0 7 q3 -2 0 -7z`} fill="#7dd3fc" />}
    </g>
  )
}

// One person. `hand` = where their reaching hand is (or null for arms down)
function Person({ x, kind, mood, hand, delay = 0 }) {
  const skin = { elder: '#c58c5c', auntie: '#d39a6a', groom: '#b97a4b', bride: '#d9a275' }[kind]
  const headY = kind === 'bride' || kind === 'auntie' ? 150 : 140
  const shoulderY = headY + 38
  const side = x < 320 ? 1 : -1 // which way they face
  const cls = mood === 'happy' ? 'hop' : mood === 'sad' ? 'droop' : ''

  return (
    <g className={cls} style={{ animationDelay: `${delay}s` }}>
      {/* body */}
      {kind === 'elder' && (
        <>
          <rect x={x - 22} y={shoulderY - 6} width="44" height="58" rx="14" fill="#fffaf0" />
          <rect x={x - 22} y={shoulderY + 46} width="44" height="56" rx="4" fill="#fffdf5" />
          <rect x={x - 22} y={shoulderY + 92} width="44" height="6" fill="#d4a12a" />
          <path d={`M${x - 22} ${shoulderY + 20} l44 -22`} stroke="#d4a12a" strokeWidth="5" />
        </>
      )}
      {kind === 'auntie' && (
        <>
          <path d={`M${x - 20} ${shoulderY - 6} q20 -8 40 0 l10 100 h-60z`} fill="#15803d" />
          <path d={`M${x - 30} ${shoulderY + 94} h60`} stroke="#eab308" strokeWidth="6" />
          <path d={`M${x + 18} ${shoulderY - 4} q-10 40 -40 60`} stroke="#eab308" strokeWidth="5" fill="none" />
        </>
      )}
      {kind === 'groom' && (
        <>
          <rect x={x - 22} y={shoulderY - 6} width="44" height="62" rx="14" fill="#e6b94a" />
          <rect x={x - 22} y={shoulderY + 50} width="44" height="52" rx="4" fill="#fffdf5" />
          <rect x={x - 22} y={shoulderY + 92} width="44" height="6" fill="#d4a12a" />
          <circle cx={x} cy={shoulderY + 10} r="2" fill="#8a1c30" />
          <circle cx={x} cy={shoulderY + 22} r="2" fill="#8a1c30" />
          {/* garland */}
          <path d={`M${x - 16} ${shoulderY - 2} q16 40 32 0`} stroke="#f59e0b" strokeWidth="6" strokeDasharray="1 6" strokeLinecap="round" fill="none" />
        </>
      )}
      {kind === 'bride' && (
        <>
          <path d={`M${x - 20} ${shoulderY - 6} q20 -8 40 0 l12 100 h-64z`} fill="#b91c1c" />
          <path d={`M${x - 32} ${shoulderY + 94} h64`} stroke="#facc15" strokeWidth="6" />
          <path d={`M${x - 18} ${shoulderY - 4} q14 40 42 58`} stroke="#facc15" strokeWidth="5" fill="none" />
          <path d={`M${x - 16} ${shoulderY - 2} q16 40 32 0`} stroke="#f59e0b" strokeWidth="6" strokeDasharray="1 6" strokeLinecap="round" fill="none" />
        </>
      )}

      {/* arms */}
      <line x1={x - 18 * side} y1={shoulderY + 4} x2={x - 22 * side} y2={shoulderY + 50} stroke={skin} strokeWidth="9" strokeLinecap="round" />
      {hand ? (
        <>
          <path
            d={`M${x + 16 * side} ${shoulderY + 4} Q${(x + hand.x) / 2} ${shoulderY + 30} ${hand.x} ${hand.y}`}
            stroke={skin} strokeWidth="9" strokeLinecap="round" fill="none"
          />
          <circle cx={hand.x} cy={hand.y} r="6" fill={skin} />
        </>
      ) : (
        <line x1={x + 18 * side} y1={shoulderY + 4} x2={x + 22 * side} y2={shoulderY + 50} stroke={skin} strokeWidth="9" strokeLinecap="round" />
      )}

      {/* head */}
      <rect x={x - 6} y={headY + 18} width="12" height="14" fill={skin} />
      <circle cx={x} cy={headY} r="23" fill={skin} />
      {kind === 'elder' && (
        <>
          <path d={`M${x - 23} ${headY - 4} q4 -24 23 -24 q19 0 23 24 q-6 -10 -23 -12 q-17 2 -23 12z`} fill="#d6d3d1" />
          <path d={`M${x - 10} ${headY + 9} q10 -5 20 0`} stroke="#e7e5e4" strokeWidth="4" strokeLinecap="round" fill="none" />
        </>
      )}
      {kind === 'auntie' && (
        <>
          <path d={`M${x - 24} ${headY + 2} q0 -28 24 -26 q24 -2 24 26 q-4 -14 -24 -16 q-20 2 -24 16z`} fill="#57534e" />
          <circle cx={x + 18 * -side} cy={headY - 14} r="10" fill="#57534e" />
          <circle cx={x} cy={headY - 10} r="2.5" fill="#b91c1c" />
        </>
      )}
      {kind === 'groom' && (
        <>
          <path d={`M${x - 24} ${headY - 2} q2 -26 24 -26 q22 0 24 26 q-4 -12 -24 -14 q-20 2 -24 14z`} fill="#1c1917" />
          <path d={`M${x - 9} ${headY + 8} q9 -4 18 0`} stroke="#1c1917" strokeWidth="3" strokeLinecap="round" fill="none" />
        </>
      )}
      {kind === 'bride' && (
        <>
          <path d={`M${x - 25} ${headY + 14} q-4 -40 25 -40 q29 0 25 40 q-2 -26 -25 -28 q-23 2 -25 28z`} fill="#1c1917" />
          <path d={`M${x - 20} ${headY - 18} q20 -12 40 0`} stroke="#fff" strokeWidth="4" strokeDasharray="0.1 6" strokeLinecap="round" fill="none" />
          <circle cx={x} cy={headY - 10} r="2.5" fill="#b91c1c" />
          <circle cx={x - 23} cy={headY + 6} r="3" fill="#facc15" />
          <circle cx={x + 23} cy={headY + 6} r="3" fill="#facc15" />
        </>
      )}
      <Face x={x} y={headY + 2} mood={mood} />
    </g>
  )
}

function Bubble({ x, y, text, flip }) {
  if (!text) return null
  const w = Math.max(90, text.length * 7.6 + 24)
  const bx = flip ? x - w + 20 : x - 20
  return (
    <g className="bubble" key={text}>
      <rect x={bx} y={y - 30} width={w} height="30" rx="15" fill="#fffaf0" stroke="#e6b94a" />
      <path d={`M${x} ${y} l${flip ? -8 : 8} 10 l${flip ? -4 : 4} -12z`} fill="#fffaf0" />
      <text x={bx + w / 2} y={y - 10} textAnchor="middle" fontFamily="Caveat, cursive" fontSize="19" fill="#6e1627">
        {text}
      </text>
    </g>
  )
}

export default function FamilyScene() {
  const svgRef = useRef(null)
  const tween = useRef(0)
  const timer = useRef(0)
  const [env, setEnv] = useState(GIVE_HAND)
  const [dragging, setDragging] = useState(false)
  const [phase, setPhase] = useState('start') // start | giving | received | taken | returned

  const envRef = useRef(GIVE_HAND)
  const place = useCallback((p) => {
    envRef.current = p
    setEnv(p)
  }, [])

  const animateTo = useCallback((to, ms, done) => {
    cancelAnimationFrame(tween.current)
    const from = envRef.current
    const start = performance.now()
    const step = (now) => {
      const k = Math.min(1, (now - start) / ms)
      const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2
      const arc = Math.sin(k * Math.PI) * -40
      place({ x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e + arc })
      if (k < 1) tween.current = requestAnimationFrame(step)
      else done?.()
    }
    tween.current = requestAnimationFrame(step)
  }, [place])

  const give = useCallback(() => {
    setPhase('giving')
    animateTo(TAKE_HAND, 1300, () => {
      setPhase('received')
      sfx('happy')
    })
  }, [animateTo])

  // auto-play the hand-over once on load
  useEffect(() => {
    timer.current = setTimeout(give, 1400)
    return () => {
      clearTimeout(timer.current)
      cancelAnimationFrame(tween.current)
    }
  }, [give])

  function toSvg(e) {
    const svg = svgRef.current
    const pt = svg.createSVGPoint()
    pt.x = e.clientX
    pt.y = e.clientY
    const p = pt.matrixTransform(svg.getScreenCTM().inverse())
    return { x: Math.max(20, Math.min(620, p.x)), y: Math.max(30, Math.min(300, p.y)) }
  }

  function onDown(e) {
    e.preventDefault()
    clearTimeout(timer.current)
    cancelAnimationFrame(tween.current)
    e.currentTarget.setPointerCapture(e.pointerId)
    setDragging(true)
    if (phase === 'received' || phase === 'returned') sfx('sad')
    setPhase('taken')
    place(toSvg(e))
  }
  function onMove(e) {
    if (!dragging) return
    place(toSvg(e))
  }
  function onUp() {
    if (!dragging) return
    setDragging(false)
    if (dist(envRef.current, TAKE_HAND) < SNAP) {
      place(TAKE_HAND)
      setPhase('returned')
      sfx('happy')
    } else if (dist(envRef.current, GIVE_HAND) < SNAP) {
      place(GIVE_HAND)
      setPhase('start')
      timer.current = setTimeout(give, 1200)
    } else {
      setPhase('taken')
    }
  }

  const has = phase === 'received' || phase === 'returned'
  const coupleMood = has ? 'happy' : phase === 'taken' ? 'sad' : 'neutral'
  const eldersMood = has ? 'happy' : phase === 'taken' ? 'sad' : 'happy'
  const giverHand = phase === 'start' || phase === 'giving' ? GIVE_HAND : { x: 246, y: 214 }
  const takerHand = has || phase === 'giving' ? TAKE_HAND : { x: 400, y: 208 }

  const bubbles = {
    start: ['For you, with our blessings!', null],
    giving: ['For you, with our blessings!', null],
    received: [null, 'Thank you so much! 🙏'],
    returned: ['Phew!', 'Yay, it’s back! 🥳'],
    taken: ['Oh no…', 'Hey! That’s our shagun 🥺'],
  }[phase]

  return (
    <div className="relative">
      <svg
        ref={svgRef}
        viewBox="0 0 640 318"
        className="w-full touch-none select-none"
        role="img"
        aria-label="Two families exchanging a gift envelope"
      >
        {/* floor & mandapam arch */}
        <ellipse cx="320" cy="290" rx="300" ry="14" fill="#000" opacity=".25" />
        <path d="M420 290 V90 q70 -70 140 0 V290" stroke="#d4a12a" strokeWidth="6" fill="none" opacity=".55" />
        <path d="M430 96 q60 -50 120 0" stroke="#f59e0b" strokeWidth="8" strokeDasharray="1 9" strokeLinecap="round" fill="none" />
        <text x="150" y="312" textAnchor="middle" fontFamily="Caveat, cursive" fontSize="17" fill="#f1d27a" opacity=".8">the bride’s family</text>
        <text x="490" y="312" textAnchor="middle" fontFamily="Caveat, cursive" fontSize="17" fill="#f1d27a" opacity=".8">the couple</text>

        <Person x={110} kind="auntie" mood={eldersMood} delay={0.15} />
        <Person x={190} kind="elder" mood={eldersMood} hand={giverHand} />
        <Person x={450} kind="groom" mood={coupleMood} hand={takerHand} />
        <Person x={530} kind="bride" mood={coupleMood} delay={0.2} />

        {/* hearts when the couple is happy */}
        {has && (
          <g>
            {[0, 1, 2, 3, 4].map((i) => (
              <text key={i} className="heart" x={440 + i * 22} y={110} fontSize="16" style={{ animationDelay: `${i * 0.35}s` }}>
                {i % 2 ? '✨' : '💛'}
              </text>
            ))}
          </g>
        )}

        <Bubble x={170} y={92} text={bubbles[0]} />
        <Bubble x={470} y={92} text={bubbles[1]} flip />

        {/* the envelope (draggable) */}
        <g
          transform={`translate(${env.x} ${env.y}) rotate(${dragging ? -8 : -4})`}
          onPointerDown={onDown}
          onPointerMove={onMove}
          onPointerUp={onUp}
          onPointerCancel={onUp}
          className={dragging ? 'cursor-grabbing' : 'cursor-grab'}
        >
          {!dragging && phase === 'received' && <circle r="34" fill="#fde68a" opacity=".25" className="pulse-ring" />}
          <rect x="-22" y="-26" width="44" height="30" rx="3" fill="#fffaf0" stroke="#a97c14" strokeWidth="1.5" />
          <path d="M-22 -26 L0 -8 L22 -26" fill="#f8e7b5" stroke="#a97c14" strokeWidth="1.5" />
          <circle cx="0" cy="-8" r="5" fill="#b91c1c" />
          <text x="0" y="-5" textAnchor="middle" fontSize="7" fill="#fde68a" fontWeight="bold">₹</text>
          {/* bigger invisible grab area for fingers */}
          <rect x="-34" y="-40" width="68" height="56" fill="transparent" />
        </g>
      </svg>
      <p className="text-center font-hand text-lg text-gold-200/80">
        {phase === 'taken' ? 'put the envelope back in their hands ✋' : 'psst… try dragging the envelope away ✉️'}
      </p>
    </div>
  )
}
