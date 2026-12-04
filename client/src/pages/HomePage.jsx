import { useState } from 'react'
import { Segmented } from 'antd'
import { Link, useLocation } from 'react-router'
import ForgotPasswordPage from './ForgotPasswordPage.jsx'
import LoginPage from './LoginPage.jsx'
import RegisterPage from './RegisterPage.jsx'

// the sign-in, the registration and the password recovery are in a card of the home, switched without leaving it;
// /login, /register and /forgot-password open the home with that form
function HomePage({ form = 'Sign in' }) {
  const [shown, setShown] = useState(form)
  // "default" is the key of the first page of the visit
  const opening = useLocation().key === 'default'

  return (
    <main className={`home-page${opening ? ' home-page-opening' : ''}`}>
      <section className="home-hero-copy" aria-labelledby="home-title">
        <p className="home-kicker">YOUR MOUNTAIN ESCAPE</p>
        <h1 id="home-title">MountainHut</h1>
        <p className="home-welcome">
          Book your table before you set off,<br />
          or <Link className="home-availability" to="/availability">check availability</Link> first.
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
