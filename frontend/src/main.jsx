import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import Auth from './auth'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Auth>{({ signOut, user }) => <App signOut={signOut} user={user} />}</Auth>
  </StrictMode>,
)
