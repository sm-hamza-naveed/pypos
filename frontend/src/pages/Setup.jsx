import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Field } from '../components/common'
import ShopForm from './ShopForm'

/** First-run wizard shown to the admin until the shop has been set up. */
export default function Setup() {
  const { shop, refreshShop, logout } = useAuth()
  const [f, setF] = useState({ ...shop, shop_name: shop.shop_name === 'My Shop' ? '' : shop.shop_name })
  const [pw, setPw] = useState({ a: '', b: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const save = async (e) => {
    e.preventDefault()
    if (!f.shop_name?.trim()) return setErr('Please enter your shop name')
    if (pw.a.length < 6) return setErr('The new admin password must be at least 6 characters')
    if (pw.a !== pw.b) return setErr('The two passwords do not match')
    setBusy(true)
    try {
      await api.post('/settings/setup', {
        shop_name: f.shop_name, currency: f.currency || '$', shop_address: f.shop_address, shop_phone: f.shop_phone,
        tax_number: f.tax_number, receipt_footer: f.receipt_footer, admin_password: pw.a,
      })
      await refreshShop()
    } catch (ex) { setErr(ex.message) } finally { setBusy(false) }
  }

  return (
    <div className="center-screen login-bg">
      <form className="card setup" onSubmit={save}>
        <h2>Welcome to PyPOS 👋</h2>
        <p className="muted">Let's set up your shop. You can change all of this later under <b>Settings</b>.</p>
        <h3>1. Your shop</h3>
        <ShopForm value={f} onChange={setF} />
        <h3>2. Choose a new admin password</h3>
        <p className="muted">This replaces the default password <b>admin123</b>. Keep it safe – it's needed to manage users and settings.</p>
        <div className="form-grid">
          <Field label="New password"><input type="password" value={pw.a} onChange={(e) => setPw({ ...pw, a: e.target.value })} /></Field>
          <Field label="Repeat password"><input type="password" value={pw.b} onChange={(e) => setPw({ ...pw, b: e.target.value })} /></Field>
        </div>
        <Alert msg={err} onClose={() => setErr('')} />
        <div className="row end">
          <button type="button" className="btn ghost" onClick={logout}>Log out</button>
          <button className="btn primary" disabled={busy}>{busy ? 'Saving…' : 'Finish setup'}</button>
        </div>
      </form>
    </div>
  )
}
