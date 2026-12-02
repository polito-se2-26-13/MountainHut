import { useState } from 'react'
import { Button, Form, Input } from 'antd'
import { Link } from 'react-router'
import { apiRequest } from '../api/api.js'
import { emailPattern } from '../utils/validation.js'

function ForgotPasswordPage() {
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
  return <main className="page register-page password-flow-page">
    <section className="register-card" aria-labelledby="forgot-password-title">
      <Link className="back-link" to="/login">← Back to sign in</Link>
      <h1 id="forgot-password-title">Forgot your password?</h1>
      {sent ? <output className="reset-generic-message">
        If an account exists, a password reset link valid for 24 hours has been sent.
      </output> : <>
        <p className="form-intro">Enter the email address on your account and we’ll send a reset link if it matches.</p>
        <Form className="mh-form password-flow-form" onFinish={submit} noValidate>
          <label className="form-field">
            <span>Email</span>
            <Input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} />
          </label>
          {/* always there, empty without an error, so the button does not move when one appears */}
          <p className="field-error form-error" role="alert">{error}</p>
          <Button className="submit-button" type="primary" htmlType="submit" loading={loading}>Send reset link</Button>
        </Form>
      </>}
    </section>
  </main>
}

export default ForgotPasswordPage
