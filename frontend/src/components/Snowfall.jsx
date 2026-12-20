import { useEffect, useRef } from 'react'

// Falling snow (round flakes + six-armed crystals) + marigold petals + gold sparkles.
// Only some flakes settle, in a thin layer: at the bottom of the screen and on
// top of any element marked with data-snow-ledge (e.g. the Scan card).
// Settled flakes melt away after a while, and your mouse / finger can push them.

const PUSH_RADIUS = 90
const COL = 10 // px per column on a surface
const GROUND = { chance: 0.3, perCol: 2 }
const LEDGE = { chance: 0.5, perCol: 2 }

const KINDS = [
  { kind: 'snow', weight: 0.55 },
  { kind: 'crystal', weight: 0.1 },
  { kind: 'petal', weight: 0.27 },
  { kind: 'spark', weight: 0.08 },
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
  const r = kind === 'crystal' ? 3.5 + Math.random() * 2.5 : kind === 'snow' ? 1.6 + Math.random() * 2.4 : kind === 'petal' ? 3 + Math.random() * 2.2 : 1.2 + Math.random() * 1.4
  return {
    x: Math.random() * w,
    y: fromTop ? -10 - Math.random() * 40 : Math.random() * h,
    vx: 0,
    vy: 0.5 + Math.random() * 0.8,
    r,
    kind,
    color: kind === 'petal' ? PETAL_COLORS[(Math.random() * PETAL_COLORS.length) | 0] : '#fff',
    rot: Math.random() * Math.PI * 2,
    spin: (Math.random() - 0.5) * 0.06,
    phase: Math.random() * Math.PI * 2,
    life: 1,
  }
}

export default function Snowfall({ enabled = true, density = 0.7 }) {
  const canvasRef = useRef(null)
  const opts = useRef({ enabled, density })
  useEffect(() => {
    opts.current = { enabled, density }
  }, [enabled, density])

  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    let w = 0, h = 0, raf = 0, t = 0
    let falling = []
    // settled flakes: {p, surf, col, dx, dy, melt}  (dx/dy relative to the surface's top-left)
    let settled = []
    const pointer = { x: -999, y: -999, vx: 0, vy: 0, last: 0 }

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      w = window.innerWidth
      h = window.innerHeight
      canvas.width = w * dpr
      canvas.height = h * dpr
      canvas.style.width = w + 'px'
      canvas.style.height = h + 'px'
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      settled = []
      falling = Array.from({ length: 40 }, () => makeFlake(w, false, h))
    }
    resize()

    function onMove(e) {
      pointer.vx = pointer.x < -900 ? 0 : e.clientX - pointer.x
      pointer.vy = pointer.y < -900 ? 0 : e.clientY - pointer.y
      pointer.x = e.clientX
      pointer.y = e.clientY
      pointer.last = performance.now()
    }
    window.addEventListener('resize', resize)
    window.addEventListener('pointermove', onMove, { passive: true })
    window.addEventListener('pointerdown', onMove, { passive: true })

    function push(p) {
      if (performance.now() - pointer.last > 120) return false
      const dx = p.x - pointer.x
      const dy = p.y - pointer.y
      const d2 = dx * dx + dy * dy
      if (d2 > PUSH_RADIUS * PUSH_RADIUS) return false
      const d = Math.sqrt(d2) || 1
      const force = (1 - d / PUSH_RADIUS) * 3
      p.vx += (dx / d) * force + pointer.vx * 0.08
      p.vy += (dy / d) * force + pointer.vy * 0.08 - 0.6
      return true
    }

    function drawFlake(p) {
      ctx.globalAlpha = p.life * (p.kind === 'snow' ? 0.9 : 1)
      if (p.kind === 'snow') {
        ctx.fillStyle = '#ffffff'
        ctx.beginPath()
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2)
        ctx.fill()
      } else if (p.kind === 'crystal') {
        ctx.save()
        ctx.translate(p.x, p.y)
        ctx.rotate(p.rot)
        ctx.strokeStyle = '#eef6ff'
        ctx.lineWidth = 1.1
        ctx.lineCap = 'round'
        ctx.beginPath()
        for (let a = 0; a < 6; a++) {
          const c = Math.cos((a * Math.PI) / 3), s = Math.sin((a * Math.PI) / 3)
          ctx.moveTo(0, 0); ctx.lineTo(c * p.r, s * p.r)
          // two little side branches on each arm
          const bx = c * p.r * 0.55, by = s * p.r * 0.55, k = p.r * 0.3
          const c1 = Math.cos((a * Math.PI) / 3 + 0.8), s1 = Math.sin((a * Math.PI) / 3 + 0.8)
          const c2 = Math.cos((a * Math.PI) / 3 - 0.8), s2 = Math.sin((a * Math.PI) / 3 - 0.8)
          ctx.moveTo(bx, by); ctx.lineTo(bx + c1 * k, by + s1 * k)
          ctx.moveTo(bx, by); ctx.lineTo(bx + c2 * k, by + s2 * k)
        }
        ctx.stroke()
        ctx.restore()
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
        ctx.globalAlpha = p.life * (0.6 + 0.4 * Math.sin(t * 0.15 + p.phase))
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

    // surfaces flakes can land on: the screen bottom + visible [data-snow-ledge] tops
    function surfaces() {
      const list = [{ id: 'ground', left: 0, right: w, top: h, rule: GROUND }]
      document.querySelectorAll('[data-snow-ledge], [data-amplify-router]').forEach((el, i) => {
        const r = el.getBoundingClientRect()
        if (r.width && r.top > 0 && r.top < h) list.push({ id: 'ledge' + i, left: r.left + 14, right: r.right - 14, top: r.top + 4, rule: LEDGE })
      })
      return list
    }

    function frame() {
      t++
      const { enabled: on, density: dens } = opts.current
      ctx.clearRect(0, 0, w, h)
      if (!on) {
        if (!falling.length && !settled.length) {
          // nothing left to draw: hide the canvas and check again later (no work while off)
          canvas.style.display = 'none'
          raf = 0
          sleeper = setTimeout(wake, 400)
          return
        }
        for (const s of settled) s.melt = Math.min(s.melt, t) // melt the layer quickly
        for (const p of falling) p.melting = true // and fade the falling ones
      }

      if (on && falling.length < Math.min(Math.round(((w * h) / 9000) * dens), 300) && Math.random() < 0.7) {
        falling.push(makeFlake(w))
      }

      const surfs = surfaces()
      const byId = Object.fromEntries(surfs.map((s) => [s.id, s]))
      // how many flakes already rest in each column of each surface
      const used = {}
      for (const s of settled) used[s.surf + ':' + s.col] = (used[s.surf + ':' + s.col] || 0) + 1

      const wind = Math.sin(t * 0.004) * 0.3
      const still = []
      for (const p of falling) {
        push(p)
        const prevY = p.y
        p.vx = p.vx * 0.96 + (wind + Math.sin(t * 0.02 + p.phase) * 0.25) * 0.04
        p.vy = p.vy * 0.97 + 0.03 * (0.6 + p.r * 0.18) * (p.kind === 'snow' || p.kind === 'crystal' ? 1.6 : 1.4)
        p.x += p.vx + Math.sin(t * 0.03 + p.phase) * (p.kind === 'petal' ? 0.7 : 0.35)
        p.y += p.vy
        p.rot += p.spin + p.vx * 0.02
        if (p.x < -20) p.x = w + 20
        if (p.x > w + 20) p.x = -20

        if (p.melting) {
          p.life -= 0.03
          if (p.life > 0) { still.push(p); drawFlake(p) }
          continue
        }

        // did it just cross a surface's top edge?
        let landed = false
        if (p.vy > 0 && p.kind !== 'spark' && !p.noSettle) {
          for (const s of surfs) {
            if (prevY < s.top && p.y >= s.top - p.r * 0.5 && p.x > s.left && p.x < s.right) {
              const col = Math.floor((p.x - s.left) / COL)
              const k = s.id + ':' + col
              if (Math.random() < s.rule.chance && (used[k] || 0) < s.rule.perCol) {
                used[k] = (used[k] || 0) + 1
                const lift = (used[k] - 1) * p.r * 1.1 + Math.random() * 1.5
                settled.push({ p, surf: s.id, col, dx: p.x - s.left, dy: -p.r * 0.6 - lift, melt: t + 900 + Math.random() * 1200 })
                landed = true
              } else if (s.id !== 'ground') {
                p.noSettle = true // passes over the ledge, falls on
              }
              break
            }
          }
        }
        if (landed) continue
        if (p.y > h + 10) continue // gone off screen
        still.push(p)
        drawFlake(p)
      }
      falling = still

      // settled flakes: follow their surface (scrolling), melt in time, can be pushed off
      const kept = []
      for (const s of settled) {
        const surf = byId[s.surf]
        const p = s.p
        if (!surf) { // the ledge scrolled away / screen changed: let it fall again
          p.noSettle = true
          falling.push(p)
          continue
        }
        p.x = surf.left + s.dx
        p.y = surf.top + s.dy
        if (push(p) || t > s.melt) {
          if (t > s.melt) p.melting = true
          p.noSettle = true
          falling.push(p)
          continue
        }
        kept.push(s)
        if (s.surf !== 'ground') {
          // soft shadow so white snow shows up on the cream card
          ctx.shadowColor = 'rgba(120, 60, 20, 0.45)'
          ctx.shadowBlur = 3
          drawFlake(p)
          ctx.shadowBlur = 0
          ctx.shadowColor = 'transparent'
        } else drawFlake(p)
      }
      settled = kept
      ctx.globalAlpha = 1
      raf = requestAnimationFrame(frame)
    }

    let sleeper = 0
    function wake() {
      if (opts.current.enabled) {
        canvas.style.display = ''
        raf = requestAnimationFrame(frame)
      } else sleeper = setTimeout(wake, 400)
    }

    if (!reduce) raf = requestAnimationFrame(frame)
    return () => {
      cancelAnimationFrame(raf)
      clearTimeout(sleeper)
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerdown', onMove)
    }
  }, [])

  return <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none fixed inset-0 z-40" />
}
