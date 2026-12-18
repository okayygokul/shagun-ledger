import { useEffect, useState } from 'react'

const QUERY = '(min-width: 768px)'

// true on PC-sized screens (Tailwind's md breakpoint)
export default function useIsDesktop() {
  const [desktop, setDesktop] = useState(() => window.matchMedia(QUERY).matches)
  useEffect(() => {
    const mq = window.matchMedia(QUERY)
    const fn = (e) => setDesktop(e.matches)
    mq.addEventListener('change', fn)
    return () => mq.removeEventListener('change', fn)
  }, [])
  return desktop
}
