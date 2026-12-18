import { useEffect, useRef, useState } from 'react'

// Smoothly counts from the previous value to the new one.
export default function CountUp({ value, format = (n) => n, duration = 900 }) {
  const [shown, setShown] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    const start = performance.now()
    const a = from.current
    let raf
    const tick = (now) => {
      const k = Math.min(1, (now - start) / duration)
      const e = 1 - Math.pow(1 - k, 3)
      const v = Math.round(a + (value - a) * e)
      setShown(v)
      if (k < 1) raf = requestAnimationFrame(tick)
      else from.current = value
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [value, duration])
  return <>{format(shown)}</>
}
