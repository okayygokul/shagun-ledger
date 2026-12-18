import { useEffect, useRef } from 'react'

// Falling snow + marigold petals + gold sparkles.
// They pile up at the bottom of the screen, and your mouse / finger pushes
// both the falling ones and the fallen pile around.
//
// Props: enabled (bool), density (0.3 – 2), clearSignal (number: change it to sweep the pile)

const MAX_SETTLED = 700
const PUSH_RADIUS = 90

const KINDS = [
  { kind: 'snow', weight: 0.62 },
  { kind: 'petal', weight: 0.28 },
  { kind: 'spark', weight: 0.1 },
]
const PETAL_COLORS = ['#f59e0b', '#f97316', '#fbbf24', '#ea580c', '#facc15']

function pickKind() {
  let r = Math.random()
  for (const k of KINDS) {
    if ((r -= k.weight) < 0) return k.kind
  }
  return 'snow'
}

function makeFlake(w, fromTop = true, h = 0) {
  const kind = pickKind()
  const r = kind === 'snow' ? 1.6 + Math.random() * 2.8 : kind === 'petal' ? 3 + Math.random() * 2.5 : 1.2 + Math.random() * 1.4
  return {
    x: Math.random() * w,
    y: fromTop ? -10 - Math.random() * 40 : Math.random() * h,
    vx: 0,
    vy: 0.4 + Math.random() * 0.9 + (kind === 'snow' ? r * 0.12 : 0),
    r,
    kind,
    color: kind === 'petal' ? PETAL_COLORS[(Math.random() * PETAL_COLORS.length) | 0] : '#fff',
    rot: Math.random() * Math.PI * 2,
    spin: (Math.random() - 0.5) * 0.06,
    phase: Math.random() * Math.PI * 2,
    settled: false,
    life: 1,
  }
}

export default function Snowfall({ enabled = true, density = 1, clearSignal = 0 }) {
  const canvasRef = useRef(null)
  const state = useRef({ falling: [], settled: [], pointer: { x: -999, y: -999, vx: 0, vy: 0, active: false } })
  const opts = useRef({ enabled, density })
  useEffect(() => {
    opts.current = { enabled, density }
  }, [enabled, density])

  // sweep the pile away (melt)
  useEffect(() => {
    if (!clearSignal) return
    for (const p of state.current.settled) {
      p.settled = false
      p.vy = -2 - Math.random() * 4
      p.vx = (Math.random() - 0.5) * 6
      p.melting = true
    }
  }, [clearSignal])

  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    let w = 0, h = 0, dpr = 1, raf = 0, t = 0
    const COL = 6
    let heights = new Float32Array(1)

    function resize() {
      dpr = Math.min(window.devicePixelRatio || 1, 2)
      w = window.innerWidth
      h = window.innerHeight
      canvas.width = w * dpr
      canvas.height = h * dpr
      canvas.style.width = w + 'px'
      canvas.style.height = h + 'px'
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      heights = new Float32Array(Math.ceil(w / COL) + 2)
      state.current.settled = []
      state.current.falling = Array.from({ length: 60 }, () => makeFlake(w, false, h))
    }
    resize()

    const s = state.current
    function onMove(e) {
      const p = s.pointer
      p.vx = e.clientX - (p.x < -900 ? e.clientX : p.x)
      p.vy = e.clientY - (p.y < -900 ? e.clientY : p.y)
      p.x = e.clientX
      p.y = e.clientY
      p.active = true
      p.last = performance.now()
    }
    function onLeave() {
      s.pointer.active = false
      s.pointer.x = s.pointer.y = -999
    }
    window.addEventListener('resize', resize)
    window.addEventListener('pointermove', onMove, { passive: true })
    window.addEventListener('pointerdown', onMove, { passive: true })
    document.addEventListener('pointerleave', onLeave)

    function groundAt(x) {
      const c = Math.max(0, Math.min(heights.length - 1, Math.round(x / COL)))
      return h - heights[c]
    }

    function rebuildHeights() {
      heights.fill(0)
      for (const p of s.settled) {
        const c = Math.round(p.x / COL)
        const top = h - p.y + p.r * 0.8
        for (let k = -1; k <= 1; k++) {
          const i = c + k
          if (i >= 0 && i < heights.length) {
            const v = top - Math.abs(k) * p.r * 0.5
            if (v > heights[i]) heights[i] = v
          }
        }
      }
    }

    function push(p) {
      const pt = s.pointer
      if (!pt.active || performance.now() - pt.last > 120) return false
      const dx = p.x - pt.x
      const dy = p.y - pt.y
      const d2 = dx * dx + dy * dy
      if (d2 > PUSH_RADIUS * PUSH_RADIUS) return false
      const d = Math.sqrt(d2) || 1
      const force = (1 - d / PUSH_RADIUS) * 3.2
      p.vx += (dx / d) * force + pt.vx * 0.08
      p.vy += (dy / d) * force + pt.vy * 0.08 - 0.6
      return true
    }

    function drawFlake(p) {
      ctx.globalAlpha = p.life * (p.kind === 'snow' ? 0.9 : 1)
      if (p.kind === 'snow') {
        ctx.fillStyle = '#ffffff'
        ctx.beginPath()
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2)
        ctx.fill()
      } else if (p.kind === 'petal') {
        ctx.save()
        ctx.translate(p.x, p.y)
        ctx.rotate(p.rot)
        ctx.fillStyle = p.color
        ctx.beginPath()
        ctx.ellipse(0, 0, p.r, p.r * 0.55, 0, 0, Math.PI * 2)
        ctx.fill()
        ctx.restore()
      } else {
        const tw = 0.6 + 0.4 * Math.sin(t * 0.15 + p.phase)
        ctx.globalAlpha = p.life * tw
        ctx.fillStyle = '#fde68a'
        ctx.save()
        ctx.translate(p.x, p.y)
        ctx.rotate(p.rot)
        const r = p.r * 2.2
        ctx.beginPath()
        ctx.moveTo(0, -r); ctx.lineTo(r * 0.25, 0); ctx.lineTo(0, r); ctx.lineTo(-r * 0.25, 0); ctx.closePath()
        ctx.moveTo(-r, 0); ctx.lineTo(0, r * 0.25); ctx.lineTo(r, 0); ctx.lineTo(0, -r * 0.25); ctx.closePath()
        ctx.fill()
        ctx.restore()
      }
    }

    function frame() {
      t++
      const { enabled: on, density: dens } = opts.current
      ctx.clearRect(0, 0, w, h)

      // spawn
      const target = Math.round(((w * h) / 9000) * dens)
      if (on && s.falling.length < Math.min(target, 420) && Math.random() < 0.9) {
        s.falling.push(makeFlake(w))
        if (Math.random() < 0.5) s.falling.push(makeFlake(w))
      }

      rebuildHeights()
      const wind = Math.sin(t * 0.004) * 0.35

      // falling flakes
      const still = []
      for (const p of s.falling) {
        push(p)
        p.vx = p.vx * 0.96 + (wind + Math.sin(t * 0.02 + p.phase) * 0.25) * 0.04
        const fallSpeed = p.kind === 'petal' ? 0.9 : p.kind === 'spark' ? 0.7 : 1
        p.vy = p.vy * 0.97 + 0.03 * (0.6 + p.r * 0.18) * fallSpeed * 1.6
        p.x += p.vx + Math.sin(t * 0.03 + p.phase) * (p.kind === 'petal' ? 0.7 : 0.35)
        p.y += p.vy
        p.rot += p.spin + p.vx * 0.02
        if (p.x < -20) p.x = w + 20
        if (p.x > w + 20) p.x = -20
        if (p.melting) {
          p.life -= 0.02
          if (p.life > 0) still.push(p)
          drawFlake(p)
          continue
        }
        if (p.y < -60) { still.push(p); drawFlake(p); continue }
        const g = groundAt(p.x)
        if (p.y + p.r * 0.6 >= g && p.vy > 0) {
          if (p.kind === 'spark') continue // sparkles fade on landing
          p.y = g - p.r * 0.6
          p.vx = 0; p.vy = 0
          p.settled = true
          p.born = t
          s.settled.push(p)
        } else {
          still.push(p)
        }
        drawFlake(p)
      }
      s.falling = still

      // fallen pile: can be pushed back into the air
      const kept = []
      for (const p of s.settled) {
        if (push(p)) {
          p.settled = false
          s.falling.push(p)
          continue
        }
        kept.push(p)
      }
      s.settled = kept
      while (s.settled.length > Math.min(MAX_SETTLED, w * 1.1)) {
        const old = s.settled.shift()
        old.melting = true
        old.settled = false
        s.falling.push(old)
      }
      for (const p of s.settled) drawFlake(p)
      ctx.globalAlpha = 1

      raf = requestAnimationFrame(frame)
    }

    if (!reduce) raf = requestAnimationFrame(frame)
    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerdown', onMove)
      document.removeEventListener('pointerleave', onLeave)
    }
  }, [])

  return <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none fixed inset-0 z-40" />
}
