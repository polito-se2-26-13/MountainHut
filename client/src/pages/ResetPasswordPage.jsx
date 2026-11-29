import { useMemo, useState } from 'react'
import { Button, Form, Input } from 'antd'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useToast } from '../components/ToastProvider.jsx'

function emailFromToken(token) {
  try {
    const payload = token.split('.')[1].replaceAll('-', '+').replaceAll('_', '/')
    return JSON.parse(atob(payload.padEnd(Math.ceil(payload.length / 4) * 4, '='))).sub || ''
  } catch { return '' }
}

function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const notify = useToast()
  const urlToken = searchParams.get('token') || ''
  const firstLoginToken = sessionStorage.getItem('tempResetToken') || ''
  const token = urlToken || firstLoginToken
  const isFirstLogin = Boolean(!urlToken && firstLoginToken)
  const email = useMemo(() => (isFirstLogin ? sessionStorage.getItem('tempResetEmail') : emailFromToken(token)) || emailFromToken(token), [isFirstLogin, token])
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [expired, setExpired] = useState(!token)

  async function submit() {
    setError('')
    if (password.length < 8) { setError('Password must be at least 8 characters.'); return }
    if (password !== confirmation) { setError('The passwords do not match.'); return }
    setLoading(true)
    try {
      await apiRequest('/auth/recovery-password/setPassword', {
        method: 'POST', skipAuthRedirect: true, headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ email, password }),
      })
      sessionStorage.removeItem('tempResetToken')
      sessionStorage.removeItem('tempResetEmail')
      setDone(true)
      notify('Password updated successfully! Please log in with your new password.', 'success')
      await navigate('/login', { replace: true, state: { passwordUpdated: true } })
    } catch (requestError) {
      if (requestError.status === 401 || requestError.status === 403) setExpired(true)
      else setError(requestError.message || 'Could not update your password.')
    } finally { setLoading(false) }
  }

  if (!token || expired) return <main className="page register-page password-flow-page"><section className="register-card" aria-labelledby="reset-password-title">
    <p className="eyebrow">ACCOUNT RECOVERY</p><h1 id="reset-password-title">Reset link expired</h1>
    <p className="reset-expired-message">This link is missing, invalid, or expired. Reset links are valid for 24 hours.</p>
    <Link to="/forgot-password">Request a new reset link</Link>
  </section></main>

  return <main className="page register-page password-flow-page"><section className="register-card" aria-labelledby="reset-password-title">
    <p className="eyebrow">ACCOUNT SECURITY</p><h1 id="reset-password-title">{isFirstLogin ? 'Create your password' : 'Reset your password'}</h1>
    <p className="form-intro">{isFirstLogin ? 'Set a new password to finish signing in.' : 'Choose a new password for your account.'}</p>
    <Form className="mh-form password-flow-form" onFinish={submit} noValidate>
      <label className="form-field"><span>Email</span><Input value={email} readOnly disabled /></label>
      <label className="form-field"><span>New password</span><Input.Password autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} /></label>
      <label className="form-field"><span>Confirm new password</span><Input.Password autoComplete="new-password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} /></label>
      {error && <p className="field-error" role="alert">{error}</p>}
      <Button className="submit-button" type="primary" htmlType="submit" loading={loading}>Set password</Button>
    </Form>
    {done && <output className="reset-generic-message">Password updated successfully! Please log in with your new password.</output>}
  </section></main>
}

export default ResetPasswordPage
