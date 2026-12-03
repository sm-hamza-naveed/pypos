import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, DateRange, Field, Modal, ProductSearch, useApi } from '../components/common'
import { daysAgo, fmt, fmtDate, fmtQty, today } from '../util'

const TYPES = ['sale', 'sale_return', 'purchase', 'audit_adjustment', 'manual_adjustment', 'opening']

function AdjustModal({ product, onClose, onSaved }) {
  const [p, setP] = useState(product)
  const [change, setChange] = useState('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const save = async () => {
    try { await api.post('/inventory/adjust', { product_id: p.id, change_qty: Number(change), note }); onSaved() }
    catch (e) { setErr(e.message) }
  }
  return (
    <Modal title="Stock adjustment" onClose={onClose} footer={<button className="btn primary" disabled={!p} onClick={save}>Post adjustment</button>}>
      {!p ? <ProductSearch onPick={setP} autoFocus activeOnly={false} /> : (
        <>
          <p><b>{p.name}</b> ({p.sku}) – current stock <b>{fmtQty(p.stock_qty)}</b></p>
          <Field label="Change quantity (+ add / − remove)" hint={change !== '' ? `New stock: ${fmtQty(p.stock_qty + Number(change))}` : ''}>
            <input autoFocus type="number" step="any" value={change} onChange={(e) => setChange(e.target.value)} />
          </Field>
          <Field label="Reason (required)"><input value={note} onChange={(e) => setNote(e.target.value)} placeholder="damaged, expired, theft, found…" /></Field>
        </>
      )}
      <Alert msg={err} onClose={() => setErr('')} />
    </Modal>
  )
}

export default function Inventory() {
  const { can } = useAuth()
  const [tab, setTab] = useState('stock')
  const [q, setQ] = useState('')
  const [lowOnly, setLowOnly] = useState(false)
  const [stock, reloadStock] = useApi('/products', { q, low_stock: lowOnly, active_only: true })
  const [val, reloadVal] = useApi('/inventory/valuation')
  const [type, setType] = useState('')
  const [from, setFrom] = useState(daysAgo(6))
  const [to, setTo] = useState(today())
  const [productFilter, setProductFilter] = useState(null)
  const [moves, reloadMoves] = useApi(tab === 'moves' ? '/inventory/movements' : null,
    { movement_type: type, date_from: from, date_to: to, product_id: productFilter?.id })
  const [adjust, setAdjust] = useState(null)

  return (
    <div>
      <div className="page-head">
        <h1>Inventory</h1>
        {can('admin', 'manager') && <button className="btn" onClick={() => setAdjust({})}>± Stock adjustment</button>}
      </div>
      {val && (
        <div className="stats">
          <div className="stat"><div className="stat-label">Stock value (cost)</div><div className="stat-value">{fmt(val.total_cost_value)}</div></div>
          <div className="stat"><div className="stat-label">Stock value (retail)</div><div className="stat-value">{fmt(val.total_retail_value)}</div></div>
          <div className="stat"><div className="stat-label">Potential margin</div><div className="stat-value">{fmt(val.total_retail_value - val.total_cost_value)}</div></div>
        </div>
      )}
      <div className="tabs">
        <button className={tab === 'stock' ? 'active' : ''} onClick={() => setTab('stock')}>Stock levels</button>
        <button className={tab === 'moves' ? 'active' : ''} onClick={() => setTab('moves')}>Stock ledger (movements)</button>
        <button className={tab === 'val' ? 'active' : ''} onClick={() => setTab('val')}>Valuation by category</button>
      </div>

      {tab === 'stock' && (
        <>
          <div className="toolbar">
            <input placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} />
            <label className="check"><input type="checkbox" checked={lowOnly} onChange={(e) => setLowOnly(e.target.checked)} /> Low stock only</label>
          </div>
          <div className="card">
            <table className="table hover">
              <thead><tr><th>SKU</th><th>Product</th><th>Category</th><th className="num">On hand</th><th className="num">Reorder at</th><th className="num">Cost</th><th className="num">Value</th><th /></tr></thead>
              <tbody>
                {stock?.map((p) => (
                  <tr key={p.id}>
                    <td>{p.sku}</td><td>{p.name}</td><td>{p.category}</td>
                    <td className={`num ${p.stock_qty <= p.reorder_level ? 'neg' : ''}`}>{fmtQty(p.stock_qty)} {p.unit}</td>
                    <td className="num">{fmtQty(p.reorder_level)}</td><td className="num">{fmt(p.cost_price)}</td><td className="num">{fmt(p.cost_price * p.stock_qty)}</td>
                    <td className="row">
                      <button className="btn small ghost" onClick={() => { setProductFilter(p); setTab('moves'); setFrom(daysAgo(365)) }}>History</button>
                      {can('admin', 'manager') && <button className="btn small ghost" onClick={() => setAdjust(p)}>Adjust</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === 'moves' && (
        <>
          <div className="toolbar">
            <DateRange from={from} to={to} onChange={(f, t) => { setFrom(f); setTo(t) }} />
            <select value={type} onChange={(e) => setType(e.target.value)}>
              <option value="">All movement types</option>
              {TYPES.map((t) => <option key={t} value={t}>{t.replace(/_/g, ' ')}</option>)}
            </select>
            {productFilter && <span className="chip">{productFilter.name} <button onClick={() => setProductFilter(null)}>✕</button></span>}
          </div>
          <div className="card">
            <table className="table">
              <thead><tr><th>Date</th><th>Product</th><th>Type</th><th>Reference</th><th className="num">Change</th><th className="num">Balance</th><th>User</th><th>Note</th></tr></thead>
              <tbody>
                {moves?.map((m) => (
                  <tr key={m.id}>
                    <td>{fmtDate(m.created_at)}</td><td>{m.product_name} <small className="muted">{m.sku}</small></td>
                    <td><span className={`badge ${m.movement_type}`}>{m.movement_type.replace(/_/g, ' ')}</span></td><td>{m.ref_no}</td>
                    <td className={`num ${m.change_qty < 0 ? 'neg' : 'pos'}`}>{m.change_qty > 0 ? '+' : ''}{fmtQty(m.change_qty)}</td>
                    <td className="num">{fmtQty(m.balance_after)}</td><td>{m.user_name}</td><td>{m.note}</td>
                  </tr>
                ))}
                {moves?.length === 0 && <tr><td colSpan="8" className="empty">No movements</td></tr>}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === 'val' && val && (
        <div className="card">
          <table className="table">
            <thead><tr><th>Category</th><th className="num">Products</th><th className="num">Units</th><th className="num">Cost value</th><th className="num">Retail value</th></tr></thead>
            <tbody>{val.categories.map((c) => <tr key={c.category}><td>{c.category}</td><td className="num">{c.products}</td><td className="num">{fmtQty(c.qty)}</td><td className="num">{fmt(c.cost_value)}</td><td className="num">{fmt(c.retail_value)}</td></tr>)}</tbody>
          </table>
        </div>
      )}

      {adjust && <AdjustModal product={adjust.id ? adjust : null} onClose={() => setAdjust(null)}
        onSaved={() => { setAdjust(null); reloadStock(); reloadVal(); reloadMoves() }} />}
    </div>
  )
}
