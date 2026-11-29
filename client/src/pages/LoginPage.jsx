import { useState } from 'react'
import { Button, Form, Input } from 'antd'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthContext.jsx'
import { useToast } from '../components/ToastProvider.jsx'
import { apiRequest } from '../api/api.js'

const emailPattern = /^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$/

function routeForRole(role) {
  return {
    Hiker: '/home/hiker',
    Employee: '/home/employee',
    Warden: '/home/warden',
  }[role]
}

function normalizeRole(role) {
  return ({ HIKER: 'Hiker', EMPLOYEE: 'Employee', WARDEN: 'Warden' })[role] || role
}

function tokenRequiresPasswordSetup(token) {
  try {
    const payload = token.split('.')[1].replaceAll('-', '+').replaceAll('_', '/')
    const claims = JSON.parse(atob(payload.padEnd(Math.ceil(payload.length / 4) * 4, '=')))
    return claims.purpose === 'set_password'
  } catch {
    return false
  }
}

function loginRequiresPasswordChange(result, user) {
  return Boolean(
    result.mustChangePassword
    || result.must_change_password
    || user.mustChangePassword
    || user.must_change_password
    || tokenRequiresPasswordSetup(result.token),
  )
}

function getEmailError(username) {
  if (!username.trim()) return 'Email is required.'
  if (!emailPattern.test(username.trim())) return 'Please enter a valid email address.'
  return ''
}

function LoginPage() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [touched, setTouched] = useState({})
  const [submitted, setSubmitted] = useState(false)
  const [loading, setLoading] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})
  const { signIn, signOut } = useAuth()
  const notify = useToast()
  const navigate = useNavigate()
  // a guest who pressed "Sign in to book" goes on to the booking with the search already filled in
  const availabilitySearch = useLocation().state?.availabilitySearch

  const emailError = getEmailError(username)
  const passwordError = password ? '' : 'Password is required.'
  const showEmailError = touched.username || submitted ? emailError : ''
  const showPasswordError = touched.password || submitted ? passwordError : ''

  async function handleSubmit() {
    setSubmitted(true)
    setTouched({ username: true, password: true })
    setFieldErrors({})
    if (emailError || passwordError) return

    setLoading(true)
    try {
      const result = await apiRequest('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: username.trim(), password }),
      })

      if (!result?.token || !result?.user) {
        throw new Error('The server returned an invalid login response.')
      }

      const user = { ...result.user, role: normalizeRole(result.user.role) }
      if (loginRequiresPasswordChange(result, user)) {
        signOut()
        sessionStorage.setItem('tempResetToken', result.token)
        sessionStorage.setItem('tempResetEmail', user.email)
        await navigate('/set-password', { replace: true })
      } else {
        const destination = routeForRole(user.role)
        if (!destination) {
          throw new Error('Your account role is not supported by this application.')
        }
        signIn(result.token, user)
        if (availabilitySearch && user.role === 'Hiker') {
          await navigate('/customer/book-table', { replace: true, state: { availabilitySearch } })
        } else {
          await navigate(destination, { replace: true })
        }
      }
    } catch (error) {
      setFieldErrors(error.fieldErrors || {})
      notify(error.message || 'Invalid email or password.')
    } finally {
      setLoading(false)
    }
  }

  function updateField(field, value) {
    if (field === 'username') setUsername(value)
    if (field === 'password') setPassword(value)
    setTouched((current) => ({ ...current, [field]: true }))
    setFieldErrors((current) => ({ ...current, [field]: '' }))
  }

  return (
    <main className="page register-page">
      <section className="register-card login-card" aria-labelledby="login-title">
        <Link className="back-link" to="/">MountainHut</Link>
        <h1 id="login-title">Welcome back</h1>
        <p className="form-intro">Sign in with your email and password.</p>

        <Form className="mh-form" onFinish={handleSubmit} noValidate>
          <div className="login-fields">
            <label className="form-field">
              <span>Email <span className="required-mark" aria-hidden="true">*</span></span>
              <Input
                className="mh-control"
                name="username"
                type="email"
                required
                autoComplete="username"
                value={username}
                onChange={(event) => updateField('username', event.target.value)}
                onBlur={() => setTouched((current) => ({ ...current, username: true }))}
                aria-invalid={Boolean(showEmailError || fieldErrors.username)}
                aria-describedby={showEmailError || fieldErrors.username ? 'login-email-error' : undefined}
              />
              {(showEmailError || fieldErrors.username) && <small className="field-error" id="login-email-error">{fieldErrors.username || showEmailError}</small>}
            </label>

            <label className="form-field">
              <span>Password <span className="required-mark" aria-hidden="true">*</span></span>
              <Input.Password
                className="mh-control"
                name="password"
                required
                autoComplete="current-password"
                visibilityToggle={false}
                value={password}
                onChange={(event) => updateField('password', event.target.value)}
                onBlur={() => setTouched((current) => ({ ...current, password: true }))}
                aria-invalid={Boolean(showPasswordError || fieldErrors.password)}
                aria-describedby={showPasswordError || fieldErrors.password ? 'login-password-error' : undefined}
              />
              {(showPasswordError || fieldErrors.password) && <small className="field-error" id="login-password-error">{fieldErrors.password || showPasswordError}</small>}
            </label>
          </div>

          <Button className="submit-button" type="primary" htmlType="submit" loading={loading}>
            {loading ? 'Signing in…' : 'Sign in'}
          </Button>
          <p className="login-register-link">New to MountainHut? <Link to="/register">Create an account</Link></p>
          <p className="login-register-link"><Link to="/forgot-password">Forgot password?</Link></p>
          <p className="required-note"><span className="required-mark">*</span> Required fields</p>
        </Form>
      </section>
    </main>
  )
}

export default LoginPage
