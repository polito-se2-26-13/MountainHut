import { useState } from 'react'
import { Segmented } from 'antd'
import { Link, Navigate, useLocation } from 'react-router'
import { useAuth } from '../auth/AuthContext.jsx'
import ForgotPasswordPage from './ForgotPasswordPage.jsx'
import LoginPage from './LoginPage.jsx'
import RegisterPage from './RegisterPage.jsx'

// sign-in, registration and password recovery in one card of the home; /login, /register and /forgot-password open it on that form
function HomePage({ form = 'Sign in' }) {
  const [shown, setShown] = useState(form)
  // "default" is the key of the first page of the visit
  const opening = useLocation().key === 'default'
  const { session } = useAuth()

  // signed in, the forms make no sense: the home of the role, as the logo in the top bar does
  if (session?.isAuthenticated) return <Navigate to={`/home/${session.userProfile.role.toLowerCase()}`} replace />

  return (
    <main className={`home-page${opening ? ' home-page-opening' : ''}`}>
      <section className="home-hero-copy" aria-labelledby="home-title">
        <p className="home-kicker">RIFUGIO ALPE GRANDE · 2,150 M</p>
        <h1 id="home-title">MountainHut</h1>
        <p className="home-welcome">
          Book your table before you set off,<br />
          or <><Link className="home-availability" to="/availability">check availability</Link> and <Link className="home-availability" to="/meals">explore our menus</Link></> first.
        </p>
      </section>
      <div className="register-card home-auth-card">
        <Segmented
          className="home-auth-switch"
          block
          aria-label="Sign in or create an account"
          options={['Sign in', 'Create account']}
          // the recovery is part of the sign-in, so the switch stays on it
          value={shown === 'Forgot password' ? 'Sign in' : shown}
          onChange={setShown}
        />
        {shown === 'Sign in' && <LoginPage onForgot={() => setShown('Forgot password')} />}
        {shown === 'Forgot password' && <ForgotPasswordPage onBack={() => setShown('Sign in')} />}
        {shown === 'Create account' && <RegisterPage onSignIn={() => setShown('Sign in')} />}
      </div>
    </main>
  )
}

export default HomePage
