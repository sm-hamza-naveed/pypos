import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Field, Modal, StatusBadge, useApi } from '../components/common'
import { fmt, fmtDate, fmtQty } from '../util'

function AuditList() {
  const { can } = useAuth()
  const [rows] = useApi('/inventory/audits')
  const [cats] = useApi('/products/categories')
  const [starting, setStarting] = useState(null)
  const [err, setErr] = useState('')
  const nav = useNavigate()
  const start = async () => {
    try { const a = await api.post('/inventory/audits', starting); nav(`/audits/${a.id}`) } catch (e) { setErr(e.message) }
  }
  return (
    <div>
      <div className="page-head">
        <h1>Inventory Audit (Stock Take)</h1>
        {can('admin', 'manager') && <button className="btn primary" onClick={() => setStarting({ category: '', note: '' })}>+ Start new audit</button>}
      </div>
      <p className="muted">
        Starting an audit snapshots the system quantity of every product. Count the shelves, enter the counted quantities,
        then <b>complete</b> the audit to post the differences to stock. Sales made while counting are taken into account.
      </p>
      <div className="card">
        <table className="table hover">
          <thead><tr><th>Audit #</th><th>Started</th><th>Scope</th><th>Status</th><th className="num">Counted</th><th className="num">Variances</th><th className="num">Variance value</th><th>By</th><th>Completed</th></tr></thead>
          <tbody>
            {rows?.map((a) => (
              <tr key={a.id} onClick={() => nav(`/audits/${a.id}`)}>
                <td><b>{a.audit_no}</b></td><td>{fmtDate(a.created_at)}</td><td>{a.scope || 'All products'}</td><td><StatusBadge status={a.status} /></td>
                <td className="num">{a.counted_items}/{a.total_items}</td><td className="num">{a.variance_items}</td>
                <td className={`num ${a.variance_value < 0 ? 'neg' : ''}`}>{fmt(a.variance_value)}</td>
                <td>{a.created_by_name}</td><td>{a.completed_at ? `${fmtDate(a.completed_at)} (${a.completed_by_name})` : ''}</td>
              </tr>
            ))}
            {rows?.length === 0 && <tr><td colSpan="9" className="empty">No audits yet</td></tr>}
          </tbody>
        </table>
      </div>
      {starting && (
        <Modal title="Start inventory audit" onClose={() => setStarting(null)} footer={<button className="btn primary" onClick={start}>Start</button>}>
          <Field label="Scope">
            <select value={starting.category} onChange={(e) => setStarting({ ...starting, category: e.target.value })}>
              <option value="">All active products</option>
              {cats?.map((c) => <option key={c} value={c}>Category: {c}</option>)}
            </select>
          </Field>
          <Field label="Note"><input value={starting.note} onChange={(e) => setStarting({ ...starting, note: e.target.value })} /></Field>
          <Alert msg={err} />
        </Modal>
      )}
    </div>
  )
}

function AuditDetail({ id }) {
  const { can } = useAuth()
  const [audit, setAudit] = useState(null)
  const [counts, setCounts] = useState({})
  const [filter, setFilter] = useState('all')
  const [q, setQ] = useState('')
  const [msg, setMsg] = useState(null)
  const [dirty, setDirty] = useState(false)

  const apply = (a) => {
    setAudit(a)
    setCounts(Object.fromEntries(a.items.map((i) => [i.id, { counted: i.counted_qty ?? '', note: i.note }])))
    setDirty(false)
  }
  useEffect(() => { api.get(`/inventory/audits/${id}`).then(apply).catch((e) => setMsg({ kind: 'error', text: e.message })) }, [id])

  const items = useMemo(() => {
    if (!audit) return []
    const s = q.trim().toLowerCase()
    return audit.items.filter((i) => {
      const c = counts[i.id]?.counted
      if (s && !i.product_name.toLowerCase().includes(s) && !i.sku.toLowerCase().includes(s)) return false
      if (filter === 'uncounted') return c === ''
      if (filter === 'variance') return c !== '' && Number(c) !== i.expected_qty
      return true
    })
  }, [audit, counts, filter, q])

  if (!audit) return <Alert msg={msg?.text} />
  const open = audit.status === 'in_progress'

  const save = async () => {
    const payload = audit.items.map((i) => ({ item_id: i.id, counted_qty: counts[i.id].counted === '' ? null : Number(counts[i.id].counted), note: counts[i.id].note || '' }))
    try { apply(await api.put(`/inventory/audits/${id}/counts`, { counts: payload })); setMsg({ kind: 'success', text: 'Counts saved' }) }
    catch (e) { setMsg({ kind: 'error', text: e.message }) }
  }
  const complete = async () => {
    if (dirty) await save()
    const uncounted = audit.items.filter((i) => counts[i.id].counted === '').length
    if (!confirm(`Post stock adjustments for counted items?${uncounted ? `\n${uncounted} uncounted item(s) will be left unchanged.` : ''}\nThis cannot be undone.`)) return
    try { apply(await api.post(`/inventory/audits/${id}/complete`)); setMsg({ kind: 'success', text: 'Audit completed and stock adjusted' }) }
    catch (e) { setMsg({ kind: 'error', text: e.message }) }
  }
  const cancel = async () => {
    if (!confirm('Cancel this audit? No stock will change.')) return
    try { await api.post(`/inventory/audits/${id}/cancel`); apply(await api.get(`/inventory/audits/${id}`)) } catch (e) { setMsg({ kind: 'error', text: e.message }) }
  }
  const setCount = (iid, patch) => { setCounts({ ...counts, [iid]: { ...counts[iid], ...patch } }); setDirty(true) }

  const liveVar = (i) => { const c = counts[i.id]?.counted; return c === '' || c == null ? null : Number(c) - i.expected_qty }
  const totalVarValue = audit.items.reduce((a, i) => a + (liveVar(i) ?? 0) * i.unit_cost, 0)

  return (
    <div className="audit-detail">
      <div className="page-head">
        <h1><Link to="/audits">Audits</Link> / {audit.audit_no} <StatusBadge status={audit.status} /></h1>
        <div className="row no-print">
          <button className="btn" onClick={() => window.print()}>🖨 Print count sheet</button>
          {open && <button className="btn" disabled={!dirty} onClick={save}>💾 Save counts</button>}
          {open && can('admin', 'manager') && <button className="btn primary" onClick={complete}>✔ Complete & adjust stock</button>}
          {open && can('admin', 'manager') && <button className="btn ghost danger" onClick={cancel}>Cancel audit</button>}
        </div>
      </div>
      <p className="muted">
        Scope: {audit.scope || 'All products'} · Started {fmtDate(audit.created_at)} by {audit.created_by_name}
        {audit.completed_at && ` · Closed ${fmtDate(audit.completed_at)} by ${audit.completed_by_name}`}
        {audit.note && ` · ${audit.note}`}
      </p>
      <Alert msg={msg?.text} kind={msg?.kind} onClose={() => setMsg(null)} />
      <div className="stats">
        <div className="stat"><div className="stat-label">Items</div><div className="stat-value">{audit.total_items}</div></div>
        <div className="stat"><div className="stat-label">Counted</div><div className="stat-value">{Object.values(counts).filter((c) => c.counted !== '').length}</div></div>
        <div className="stat"><div className="stat-label">With variance</div><div className="stat-value">{audit.items.filter((i) => (liveVar(i) ?? 0) !== 0).length}</div></div>
        <div className={`stat ${totalVarValue < 0 ? 'bad' : ''}`}><div className="stat-label">Variance value (cost)</div><div className="stat-value">{fmt(totalVarValue)}</div></div>
      </div>
      <div className="toolbar no-print">
        <input placeholder="Find product / SKU" value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="seg">
          {['all', 'uncounted', 'variance'].map((f) => <button key={f} className={filter === f ? 'active' : ''} onClick={() => setFilter(f)}>{f}</button>)}
        </div>
      </div>
      <div className="card">
        <table className="table">
          <thead><tr><th>SKU</th><th>Product</th><th className="num">System qty</th><th style={{ width: 120 }}>Counted</th><th className="num">Variance</th><th className="num">Value</th><th>Note</th></tr></thead>
          <tbody>
            {items.map((i) => {
              const v = liveVar(i)
              return (
                <tr key={i.id}>
                  <td>{i.sku}</td><td>{i.product_name}</td><td className="num">{fmtQty(i.expected_qty)}</td>
                  <td>{open
                    ? <input type="number" min="0" step="any" value={counts[i.id].counted} onChange={(e) => setCount(i.id, { counted: e.target.value })} />
                    : fmtQty(i.counted_qty ?? '') || <span className="muted">not counted</span>}</td>
                  <td className={`num ${v < 0 ? 'neg' : v > 0 ? 'pos' : ''}`}>{v == null ? '' : (v > 0 ? '+' : '') + fmtQty(v)}</td>
                  <td className="num">{v ? fmt(v * i.unit_cost) : ''}</td>
                  <td>{open ? <input value={counts[i.id].note} onChange={(e) => setCount(i.id, { note: e.target.value })} /> : i.note}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default function Audits() {
  const { id } = useParams()
  return id ? <AuditDetail id={id} /> : <AuditList />
}
