import { lazy, Suspense } from 'react'

// Login is switched on only when both Cognito IDs are in frontend/.env.local.
// Without them the site works as before, with no login.
export const authEnabled = Boolean(
  import.meta.env.VITE_COGNITO_USER_POOL_ID && import.meta.env.VITE_COGNITO_CLIENT_ID,
)

const LoginGate = lazy(() => import('./LoginGate'))

export default function Auth({ children }) {
  if (!authEnabled) return children({ signOut: null, user: null })
  return (
    <Suspense fallback={<p className="p-10 text-center font-hand text-2xl text-gold-200">lighting the lamps…</p>}>
      <LoginGate>{children}</LoginGate>
    </Suspense>
  )
}
