import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Field, Modal, useApi } from '../components/common'

const CONF = {
  customers: { title: 'Customers', one: 'customer', fields: ['name', 'phone', 'email', 'address'], editRoles: ['admin', 'manager', 'cashier'] },
  suppliers: { title: 'Suppliers', one: 'supplier', fields: ['name', 'contact_person', 'phone', 'email', 'address'], editRoles: ['admin', 'manager'] },
}
const label = (f) => f.replace('_', ' ').replace(/^./, (c) => c.toUpperCase())

export default function Partners({ kind }) {
  const c = CONF[kind]
  const { can } = useAuth()
  const [q, setQ] = useState('')
  const [rows, reload] = useApi(`/${kind}`, { q })
  const [edit, setEdit] = useState(null)
  const [err, setErr] = useState('')
  const editable = can(...c.editRoles)

  const save = async () => {
    try {
      const body = Object.fromEntries(c.fields.map((f) => [f, edit[f] || '']))
      if (edit.id) await api.put(`/${kind}/${edit.id}`, body)
      else await api.post(`/${kind}`, body)
      setEdit(null); reload()
    } catch (e) { setErr(e.message) }
  }

  return (
    <div key={kind}>
      <div className="page-head">
        <h1>{c.title}</h1>
        {editable && <button className="btn primary" onClick={() => setEdit({})}>+ New {c.one}</button>}
      </div>
      <div className="toolbar"><input placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      <div className="card">
        <table className="table hover">
          <thead><tr>{c.fields.map((f) => <th key={f}>{label(f)}</th>)}</tr></thead>
          <tbody>
            {rows?.map((r) => <tr key={r.id} onClick={() => editable && setEdit(r)}>{c.fields.map((f) => <td key={f}>{r[f]}</td>)}</tr>)}
            {rows?.length === 0 && <tr><td colSpan={c.fields.length} className="empty">None yet</td></tr>}
          </tbody>
        </table>
      </div>
      {edit && (
        <Modal title={edit.id ? `Edit ${c.one}` : `New ${c.one}`} onClose={() => setEdit(null)} footer={<button className="btn primary" onClick={save}>Save</button>}>
          <div className="form-grid">
            {c.fields.map((f, i) => (
              <Field key={f} label={label(f)}>
                <input autoFocus={i === 0} value={edit[f] || ''} onChange={(e) => setEdit({ ...edit, [f]: e.target.value })} />
              </Field>
            ))}
          </div>
          <Alert msg={err} onClose={() => setErr('')} />
        </Modal>
      )}
    </div>
  )
}
