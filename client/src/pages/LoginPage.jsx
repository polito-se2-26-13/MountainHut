import { useState } from 'react'
import { Button, Form, Input } from 'antd'
import { useLocation, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthContext.jsx'
import { apiRequest } from '../api/api.js'
import { emailPattern } from '../utils/validation.js'
import FormMessage from '../components/FormMessage.jsx'


function routeForRole(role) {
  return {
    Hiker: '/home/hiker',
    Employee: '/home/employee',
    Warden: '/home/warden',
  }[role]
}

function getEmailError(username) {
  if (!username.trim()) return 'Email is required.'
  if (!emailPattern.test(username.trim())) return 'Please enter a valid email address.'
  return ''
}

// onForgot shows the password recovery in the same card
function LoginPage({ onForgot }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [touched, setTouched] = useState({})
  const [submitted, setSubmitted] = useState(false)
  const [loading, setLoading] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})
  const [formError, setFormError] = useState('')
  const { signIn, signOut } = useAuth()
  const navigate = useNavigate()
  // a guest who pressed "Sign in to book" goes on to the booking with the search already filled in;
  // done is the confirmation of the page that sent here, as after a new password
  const { availabilitySearch, done } = useLocation().state || {}

  const emailError = getEmailError(username)
  const passwordError = password ? '' : 'Password is required.'
  const showEmailError = touched.username || submitted ? emailError : ''
  const showPasswordError = touched.password || submitted ? passwordError : ''

  async function handleSubmit() {
    setSubmitted(true)
    setTouched({ username: true, password: true })
    setFieldErrors({})
    setFormError('')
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

      const user = result.user
      // first login of an account made by the staff: the token only opens the password change (PO #36)
      if (result.mustChangePassword) {
        signOut()
        sessionStorage.setItem('tempResetToken', result.token)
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
          // the home lets its text come up only on this way in
          await navigate(destination, { replace: true, state: { welcome: true } })
        }
      }
    } catch (error) {
      // only here: after a success the button stays "Signing in…" until the next page shows
      setLoading(false)
      setFieldErrors(error.fieldErrors || {})
      setFormError(error.message || 'Invalid email or password.')
    }
  }

  function updateField(field, value) {
    if (field === 'username') setUsername(value)
    if (field === 'password') setPassword(value)
    setTouched((current) => ({ ...current, [field]: true }))
    setFieldErrors((current) => ({ ...current, [field]: '' }))
  }

  return (
    <section className="login-section" aria-labelledby="login-title">
      <h2 id="login-title">Welcome back</h2>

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

          {/* the link sits on the line of the label, outside it: a link inside a label would not be clickable on its own */}
          <div className="field-with-link">
            <label className="form-field">
              <span>Password <span className="required-mark" aria-hidden="true">*</span></span>
              <Input.Password
                className="mh-control"
                name="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(event) => updateField('password', event.target.value)}
                onBlur={() => setTouched((current) => ({ ...current, password: true }))}
                aria-invalid={Boolean(showPasswordError || fieldErrors.password)}
                aria-describedby={showPasswordError || fieldErrors.password ? 'login-password-error' : undefined}
              />
              {/* under the field, as the line of the label has the link; always there, so nothing moves when it appears */}
              <small className="field-error field-message" id="login-password-error">{fieldErrors.password || showPasswordError || ' '}</small>
            </label>
            <button className="field-link" type="button" onClick={onForgot}>Forgot password?</button>
          </div>
        </div>

        {/* always there, empty without an error, so the button does not move when one appears */}
        <FormMessage error={formError} done={done} />
        <Button className="submit-button" type="primary" htmlType="submit" loading={loading}>
          {loading ? 'Signing in…' : 'Sign in'}
        </Button>
      </Form>
    </section>
  )
}

export default LoginPage
