import { useState } from 'react'
import { useAuth } from '../auth'

export default function Login() {
  const { login, shop } = useAuth()
  const [username, setU] = useState('')
  const [password, setP] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try { await login(username, password) } catch (ex) { setErr(ex.message) } finally { setBusy(false) }
  }
  return (
    <div className="center-screen login-bg">
      <form className="card login" onSubmit={submit}>
        <h2>{shop.shop_name}</h2>
        <p className="muted">Sign in to the point of sale</p>
        <input autoFocus placeholder="Username" value={username} onChange={(e) => setU(e.target.value)} />
        <input type="password" placeholder="Password" value={password} onChange={(e) => setP(e.target.value)} />
        {err && <div className="alert error">{err}</div>}
        <button className="btn primary block" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        {shop.setup_complete === false && <small className="muted">First time? Sign in with <b>admin</b> / <b>admin123</b> – you will then be guided through setup.</small>}
      </form>
    </div>
  )
}
