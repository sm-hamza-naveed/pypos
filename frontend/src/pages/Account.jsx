import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Field } from '../components/common'

export default function Account() {
  const { user } = useAuth()
  const [f, setF] = useState({ old_password: '', new_password: '', confirm: '' })
  const [msg, setMsg] = useState(null)
  const save = async (e) => {
    e.preventDefault()
    if (f.new_password !== f.confirm) return setMsg({ kind: 'error', text: 'Passwords do not match' })
    try {
      await api.post('/auth/change-password', { old_password: f.old_password, new_password: f.new_password })
      setMsg({ kind: 'success', text: 'Password changed' }); setF({ old_password: '', new_password: '', confirm: '' })
    } catch (ex) { setMsg({ kind: 'error', text: ex.message }) }
  }
  return (
    <div>
      <div className="page-head"><h1>My account</h1></div>
      <form className="card narrow" onSubmit={save}>
        <p>{user.full_name} · <b>{user.username}</b> · {user.role}</p>
        <Field label="Current password"><input type="password" value={f.old_password} onChange={(e) => setF({ ...f, old_password: e.target.value })} /></Field>
        <Field label="New password"><input type="password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} /></Field>
        <Field label="Confirm new password"><input type="password" value={f.confirm} onChange={(e) => setF({ ...f, confirm: e.target.value })} /></Field>
        <Alert msg={msg?.text} kind={msg?.kind} />
        <button className="btn primary">Change password</button>
      </form>
    </div>
  )
}
