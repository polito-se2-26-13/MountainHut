import { useState } from 'react'
import { Button, Form, Input } from 'antd'
import { apiRequest } from '../api/api.js'
import { emailPattern } from '../utils/validation.js'

// in the card of the home, in the place of the sign-in; onBack shows the sign-in again
function ForgotPasswordPage({ onBack }) {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState('')
  async function submit() {
    setError('')
    if (!emailPattern.test(email.trim())) { setError('Enter a valid email address.'); return }
    setLoading(true)
    try {
      await apiRequest('/auth/recovery-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim() }),
      })
      setSent(true)
    } catch { // Do not expose whether an account exists, including when delivery services fail.
      setSent(true)
    } finally { setLoading(false) }
  }
  return <section className="login-section" aria-labelledby="forgot-password-title">
    <h2 id="forgot-password-title">Forgot your password?</h2>
    {sent ? <>
      <output className="reset-generic-message">
        If an account exists, a password reset link valid for 24 hours has been sent.
      </output>
      <Button className="submit-button" type="primary" onClick={onBack}>Back to sign in</Button>
    </> : <>
      <p className="form-intro">Enter the email address on your account and we’ll send a reset link if it matches.</p>
      <Form className="mh-form" onFinish={submit} noValidate>
        {/* the way back is on the line of the label, where the sign-in has "Forgot password?" */}
        <div className="field-with-link">
          <label className="form-field">
            <span>Email</span>
            <Input className="mh-control" type="email" autoComplete="email" autoFocus value={email} onChange={(event) => setEmail(event.target.value)} />
          </label>
          <button className="field-link" type="button" onClick={onBack}>Back to sign in</button>
        </div>
        {/* always there, empty without an error, so nothing moves when one appears */}
        <p className="field-error form-error" role="alert">{error}</p>
        <Button className="submit-button" type="primary" htmlType="submit" loading={loading}>Send reset link</Button>
      </Form>
    </>}
  </section>
}

export default ForgotPasswordPage
