import { useEffect, useState } from 'react'
import { api, getToken } from '../api'
import { useAuth } from '../auth'
import { Alert, useApi } from '../components/common'
import { fmtDate } from '../util'
import ShopForm from './ShopForm'

export default function Settings() {
  const { can, refreshShop } = useAuth()
  const [f, setF] = useState(null)
  const [msg, setMsg] = useState(null)
  const [backups, reloadBackups] = useApi(can('admin') ? '/settings/backups' : null)

  useEffect(() => { if (can('admin')) api.get('/settings').then(setF) }, []) // eslint-disable-line
  if (!can('admin')) return <Alert msg="Only an admin can change settings" />
  if (!f) return null

  const save = async () => {
    try {
      setF(await api.put('/settings', {
        shop_name: f.shop_name, shop_address: f.shop_address, shop_phone: f.shop_phone, tax_number: f.tax_number,
        currency: f.currency, receipt_footer: f.receipt_footer, allow_negative_stock: f.allow_negative_stock,
      }))
      await refreshShop()
      setMsg({ kind: 'success', text: 'Settings saved' })
    } catch (e) { setMsg({ kind: 'error', text: e.message }) }
  }

  const backupNow = async () => {
    try { const r = await api.post('/settings/backups'); reloadBackups(); setMsg({ kind: 'success', text: `Backup created: ${r.name}` }) }
    catch (e) { setMsg({ kind: 'error', text: e.message }) }
  }

  const download = async (name) => {
    const res = await fetch(`/api/settings/backups/${encodeURIComponent(name)}`, { headers: { Authorization: `Bearer ${getToken()}` } })
    if (!res.ok) return setMsg({ kind: 'error', text: 'Download failed' })
    const url = URL.createObjectURL(await res.blob())
    Object.assign(document.createElement('a'), { href: url, download: name }).click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <div>
      <div className="page-head"><h1>Settings</h1><button className="btn primary" onClick={save}>💾 Save settings</button></div>
      <Alert msg={msg?.text} kind={msg?.kind} onClose={() => setMsg(null)} />
      <div className="card">
        <h3>Shop & receipt</h3>
        <ShopForm value={f} onChange={setF} />
      </div>
      <div className="card">
        <h3>Selling rules</h3>
        <label className="check">
          <input type="checkbox" checked={f.allow_negative_stock} onChange={(e) => setF({ ...f, allow_negative_stock: e.target.checked })} />
          Allow selling items that are out of stock (stock can go below zero)
        </label>
      </div>
      <div className="card">
        <div className="page-head">
          <h3>Backups</h3>
          <button className="btn" onClick={backupNow}>Back up now</button>
        </div>
        <p className="muted">
          A backup is made automatically every day; the last 30 are kept in <code>{backups?.folder}</code>.
          Download one now and then to a USB stick or cloud drive for safety.
        </p>
        <table className="table compact">
          <thead><tr><th>File</th><th>Created</th><th className="num">Size</th><th /></tr></thead>
          <tbody>
            {backups?.backups.map((b) => (
              <tr key={b.name}><td>{b.name}</td><td>{fmtDate(b.created_at)}</td><td className="num">{(b.size / 1024).toFixed(0)} KB</td>
                <td className="num"><button className="btn small" onClick={() => download(b.name)}>Download</button></td></tr>
            ))}
            {backups?.backups.length === 0 && <tr><td colSpan="4" className="empty">No backups yet</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  )
}
