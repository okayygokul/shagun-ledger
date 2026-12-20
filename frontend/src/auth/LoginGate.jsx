// Cognito login (Amplify UI Authenticator). Only loaded when the IDs are set.
import { Amplify } from 'aws-amplify'
import { Authenticator, ThemeProvider } from '@aws-amplify/ui-react'
import '@aws-amplify/ui-react/styles.css'
import { Diya } from '../components/Decor'
import Snowfall from '../components/Snowfall'

Amplify.configure({
  Auth: {
    Cognito: {
      userPoolId: import.meta.env.VITE_COGNITO_USER_POOL_ID,
      userPoolClientId: import.meta.env.VITE_COGNITO_CLIENT_ID,
      loginWith: { email: true },
      signUpVerificationMethod: 'code',
    },
  },
})

const theme = {
  name: 'shagun',
  tokens: {
    colors: {
      brand: {
        primary: { 10: '#fdf3f3', 20: '#fbe4e4', 40: '#e6b94a', 60: '#a3263a', 80: '#8a1c30', 90: '#6e1627', 100: '#4a0f1c' },
      },
      font: { interactive: '#8a1c30' },
    },
    radii: { small: '0.75rem', medium: '1rem', large: '1.5rem' },
    components: {
      authenticator: { router: { borderWidth: '0', boxShadow: 'none' } },
      tabs: { item: { _active: { color: '#8a1c30', borderColor: '#d4a12a' } } },
    },
  },
}

const components = {
  Header() {
    return (
      <div className="flex flex-col items-center pb-2 pt-6 text-center">
        <Snowfall />
        <Diya className="h-14 w-14 drop-shadow-[0_0_14px_rgba(251,191,36,.8)]" />
        <h1 className="gold-text font-display text-4xl font-bold">Shagun Ledger</h1>
        <p className="tagline mt-1 text-gold-200">where every blessing is remembered</p>
        <p className="mt-1 text-xs font-semibold tracking-wide text-sky-700">❄ Winter wedding season edition</p>
      </div>
    )
  },
  Footer() {
    return <p className="pb-6 pt-3 text-center font-hand text-lg text-gold-200/80">your family's gifts stay private to your family 🪔</p>
  },
}

export default function LoginGate({ children }) {
  return (
    <ThemeProvider theme={theme}>
      <div className="login-wrap">
        <Authenticator components={components} signUpAttributes={['name']}>
          {({ signOut, user }) => children({ signOut, user })}
        </Authenticator>

      </div>
    </ThemeProvider>
  )
}
