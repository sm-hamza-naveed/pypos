import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Field, Modal, useApi } from '../components/common'

export default function Users() {
  const { can } = useAuth()
  const [rows, reload] = useApi(can('admin') ? '/users' : null)
  const [edit, setEdit] = useState(null)
  const [err, setErr] = useState('')
  if (!can('admin')) return <Alert msg="Admins only" />

  const save = async () => {
    try {
      if (edit.id) await api.patch(`/users/${edit.id}`, { full_name: edit.full_name, role: edit.role, is_active: edit.is_active, password: edit.password || null })
      else await api.post('/users', edit)
      setEdit(null); reload()
    } catch (e) { setErr(e.message) }
  }
  return (
    <div>
      <div className="page-head"><h1>Users</h1><button className="btn primary" onClick={() => setEdit({ username: '', full_name: '', role: 'cashier', password: '' })}>+ New user</button></div>
      <p className="muted"><b>Cashier</b>: sell, return, count stock. <b>Manager</b>: + products, purchases, adjustments, audits. <b>Admin</b>: + users.</p>
      <div className="card">
        <table className="table hover">
          <thead><tr><th>Username</th><th>Name</th><th>Role</th><th>Status</th></tr></thead>
          <tbody>{rows?.map((u) => <tr key={u.id} onClick={() => setEdit({ ...u, password: '' })}><td>{u.username}</td><td>{u.full_name}</td><td>{u.role}</td><td>{u.is_active ? 'Active' : 'Disabled'}</td></tr>)}</tbody>
        </table>
      </div>
      {edit && (
        <Modal title={edit.id ? `Edit ${edit.username}` : 'New user'} onClose={() => setEdit(null)} footer={<button className="btn primary" onClick={save}>Save</button>}>
          <div className="form-grid">
            {!edit.id && <Field label="Username"><input value={edit.username} onChange={(e) => setEdit({ ...edit, username: e.target.value })} /></Field>}
            <Field label="Full name"><input value={edit.full_name} onChange={(e) => setEdit({ ...edit, full_name: e.target.value })} /></Field>
            <Field label="Role">
              <select value={edit.role} onChange={(e) => setEdit({ ...edit, role: e.target.value })}>
                <option value="cashier">Cashier</option><option value="manager">Manager</option><option value="admin">Admin</option>
              </select>
            </Field>
            <Field label={edit.id ? 'New password (leave blank to keep)' : 'Password'}>
              <input type="password" value={edit.password} onChange={(e) => setEdit({ ...edit, password: e.target.value })} />
            </Field>
            {edit.id && <label className="check"><input type="checkbox" checked={edit.is_active} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} /> Active</label>}
          </div>
          <Alert msg={err} onClose={() => setErr('')} />
        </Modal>
      )}
    </div>
  )
}
