import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, DateRange, Field, Modal, ProductSearch, useApi } from '../components/common'
import { daysAgo, fmt, fmtDate, fmtQty, round2, today } from '../util'

function NewPurchase({ onClose, onSaved }) {
  const [suppliers] = useApi('/suppliers')
  const [supplierId, setSupplierId] = useState('')
  const [invNo, setInvNo] = useState('')
  const [lines, setLines] = useState([])
  const [paid, setPaid] = useState('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const add = (p) => setLines((ls) => ls.some((l) => l.product_id === p.id) ? ls
    : [...ls, { product_id: p.id, name: p.name, sku: p.sku, qty: 1, unit_cost: p.cost_price, tax_rate: 0, sell_price: p.sell_price, new_sell: '' }])
  const upd = (i, patch) => setLines((ls) => ls.map((l, j) => (j === i ? { ...l, ...patch } : l)))
  const lineTotal = (l) => round2(l.qty * l.unit_cost * (1 + l.tax_rate / 100))
  const total = round2(lines.reduce((a, l) => a + lineTotal(l), 0))

  const save = async () => {
    if (!supplierId) return setErr('Choose a supplier')
    if (!lines.length) return setErr('Add at least one product')
    setBusy(true)
    try {
      const p = await api.post('/purchases', {
        supplier_id: Number(supplierId), supplier_invoice_no: invNo, paid_amount: Number(paid) || 0, note,
        items: lines.map((l) => ({ product_id: l.product_id, qty: Number(l.qty), unit_cost: Number(l.unit_cost), tax_rate: Number(l.tax_rate) || 0,
          update_sell_price: l.new_sell === '' ? null : Number(l.new_sell) })),
      })
      onSaved(p)
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }

  return (
    <Modal wide title="Receive purchase (goods in)" onClose={onClose}
      footer={<><span className="big-total">Total {fmt(total)}</span><button className="btn primary" disabled={busy} onClick={save}>Save & add to stock</button></>}>
      <div className="form-grid">
        <Field label="Supplier">
          <select value={supplierId} onChange={(e) => setSupplierId(e.target.value)}>
            <option value="">— choose —</option>
            {suppliers?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </Field>
        <Field label="Supplier invoice #"><input value={invNo} onChange={(e) => setInvNo(e.target.value)} /></Field>
      </div>
      <ProductSearch onPick={add} activeOnly={false} placeholder="Scan / search product to add…" />
      <table className="table">
        <thead><tr><th>Product</th><th style={{ width: 90 }}>Qty</th><th style={{ width: 110 }}>Unit cost</th><th style={{ width: 80 }}>Tax %</th><th style={{ width: 120 }}>New sell price</th><th className="num">Line total</th><th /></tr></thead>
        <tbody>
          {lines.map((l, i) => (
            <tr key={l.product_id}>
              <td>{l.name} <small className="muted">{l.sku}</small></td>
              <td><input type="number" min="0.001" step="any" value={l.qty} onChange={(e) => upd(i, { qty: Number(e.target.value) })} /></td>
              <td><input type="number" min="0" step="0.01" value={l.unit_cost} onChange={(e) => upd(i, { unit_cost: Number(e.target.value) })} /></td>
              <td><input type="number" min="0" step="0.01" value={l.tax_rate} onChange={(e) => upd(i, { tax_rate: Number(e.target.value) })} /></td>
              <td><input type="number" min="0" step="0.01" placeholder={String(l.sell_price)} value={l.new_sell} onChange={(e) => upd(i, { new_sell: e.target.value })} /></td>
              <td className="num">{fmt(lineTotal(l))}</td>
              <td><button className="btn ghost small danger" onClick={() => setLines(lines.filter((_, j) => j !== i))}>✕</button></td>
            </tr>
          ))}
          {!lines.length && <tr><td colSpan="7" className="empty">No items yet</td></tr>}
        </tbody>
      </table>
      <div className="form-grid">
        <Field label="Amount paid to supplier"><input type="number" min="0" step="0.01" value={paid} onChange={(e) => setPaid(e.target.value)} /></Field>
        <Field label="Note"><input value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      </div>
      <Alert msg={err} onClose={() => setErr('')} />
    </Modal>
  )
}

export default function Purchases() {
  const { can } = useAuth()
  const [from, setFrom] = useState(daysAgo(29))
  const [to, setTo] = useState(today())
  const [rows, reload] = useApi('/purchases', { date_from: from, date_to: to })
  const [creating, setCreating] = useState(false)
  const [open, setOpen] = useState(null)
  const total = rows?.reduce((a, p) => a + p.total, 0) ?? 0

  return (
    <div>
      <div className="page-head">
        <h1>Purchases</h1>
        {can('admin', 'manager') && <button className="btn primary" onClick={() => setCreating(true)}>+ Receive goods</button>}
      </div>
      <div className="toolbar">
        <DateRange from={from} to={to} onChange={(f, t) => { setFrom(f); setTo(t) }} />
        <span className="spacer" /><span>Total purchased <b>{fmt(total)}</b></span>
      </div>
      <div className="card">
        <table className="table hover">
          <thead><tr><th>Purchase #</th><th>Date</th><th>Supplier</th><th>Supplier inv.</th><th>Lines</th><th>Received by</th><th className="num">Total</th><th className="num">Paid</th><th className="num">Balance</th></tr></thead>
          <tbody>
            {rows?.map((p) => (
              <tr key={p.id} onClick={() => setOpen(p)}>
                <td><b>{p.purchase_no}</b></td><td>{fmtDate(p.created_at)}</td><td>{p.supplier_name}</td><td>{p.supplier_invoice_no}</td>
                <td>{p.items.length}</td><td>{p.received_by}</td><td className="num">{fmt(p.total)}</td><td className="num">{fmt(p.paid_amount)}</td>
                <td className={`num ${p.total - p.paid_amount > 0 ? 'neg' : ''}`}>{fmt(p.total - p.paid_amount)}</td>
              </tr>
            ))}
            {rows?.length === 0 && <tr><td colSpan="9" className="empty">No purchases in this period</td></tr>}
          </tbody>
        </table>
      </div>
      {creating && <NewPurchase onClose={() => setCreating(false)} onSaved={(p) => { setCreating(false); reload(); setOpen(p) }} />}
      {open && (
        <Modal wide title={`Purchase ${open.purchase_no}`} onClose={() => setOpen(null)}>
          <div className="kv">
            <div><span>Supplier</span>{open.supplier_name}</div><div><span>Supplier inv.</span>{open.supplier_invoice_no || '—'}</div>
            <div><span>Date</span>{fmtDate(open.created_at)}</div><div><span>Received by</span>{open.received_by}</div>
            {open.note && <div><span>Note</span>{open.note}</div>}
          </div>
          <table className="table">
            <thead><tr><th>Product</th><th className="num">Qty</th><th className="num">Unit cost</th><th className="num">Tax %</th><th className="num">Total</th></tr></thead>
            <tbody>{open.items.map((i) => <tr key={i.id}><td>{i.product_name}</td><td className="num">{fmtQty(i.qty)}</td><td className="num">{fmt(i.unit_cost)}</td><td className="num">{i.tax_rate}</td><td className="num">{fmt(i.line_total)}</td></tr>)}</tbody>
            <tfoot><tr><td colSpan="4">Subtotal {fmt(open.subtotal)} · Tax {fmt(open.tax_total)}</td><td className="num"><b>{fmt(open.total)}</b></td></tr></tfoot>
          </table>
        </Modal>
      )}
    </div>
  )
}
