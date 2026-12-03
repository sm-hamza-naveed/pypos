import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { Alert, DateRange, Field, Modal, useApi } from '../components/common'
import { Receipt, printReceipt } from '../components/Receipt'
import { daysAgo, fmt, fmtDate, fmtQty, round2, today } from '../util'

function NewReturn({ initialInvoice, onDone }) {
  const [invoice, setInvoice] = useState(initialInvoice || '')
  const [sale, setSale] = useState(null)
  const [lines, setLines] = useState({})
  const [reason, setReason] = useState('')
  const [method, setMethod] = useState('cash')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async (inv = invoice) => {
    setErr('')
    setSale(null)
    try {
      const s = await api.get(`/sales/by-invoice/${encodeURIComponent(inv.trim())}`)
      setSale(s)
      setLines(Object.fromEntries(s.items.map((i) => [i.id, { qty: 0, restock: true }])))
    } catch (e) { setErr(e.message) }
  }
  useEffect(() => { if (initialInvoice) load(initialInvoice) }, [initialInvoice]) // eslint-disable-line

  const refund = sale ? sale.items.reduce((a, i) => a + round2((i.line_total / i.qty) * (lines[i.id]?.qty || 0)), 0) : 0

  const submit = async () => {
    const items = Object.entries(lines).filter(([, l]) => l.qty > 0).map(([id, l]) => ({ sale_item_id: Number(id), qty: Number(l.qty), restock: l.restock }))
    if (!items.length) return setErr('Enter a quantity to return for at least one item')
    setBusy(true)
    try {
      const r = await api.post('/returns', { sale_id: sale.id, items, reason, refund_method: method })
      onDone(r)
      setSale(null); setInvoice(''); setReason('')
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }

  return (
    <div className="card">
      <h3>New sales return</h3>
      <div className="toolbar">
        <input placeholder="Invoice number e.g. INV-000012" value={invoice} onChange={(e) => setInvoice(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && load()} />
        <button className="btn primary" onClick={() => load()}>Find invoice</button>
      </div>
      <Alert msg={err} onClose={() => setErr('')} />
      {sale && (
        <>
          <p>
            <b>{sale.invoice_no}</b> · {fmtDate(sale.created_at)} · {sale.customer_name || 'Walk-in'} · total {fmt(sale.total)} · paid by {sale.payment_method}
          </p>
          <table className="table">
            <thead><tr><th>Product</th><th className="num">Sold</th><th className="num">Already returned</th><th className="num">Paid / unit</th><th style={{ width: 110 }}>Return qty</th><th>Back to stock?</th><th className="num">Refund</th></tr></thead>
            <tbody>
              {sale.items.map((i) => {
                const avail = i.qty - i.returned_qty
                const l = lines[i.id]
                return (
                  <tr key={i.id} className={avail <= 0 ? 'disabled' : ''}>
                    <td>{i.product_name}</td><td className="num">{fmtQty(i.qty)}</td><td className="num">{fmtQty(i.returned_qty)}</td>
                    <td className="num">{fmt(i.line_total / i.qty)}</td>
                    <td><input type="number" min="0" max={avail} step="any" disabled={avail <= 0} value={l.qty}
                      onChange={(e) => setLines({ ...lines, [i.id]: { ...l, qty: Math.min(Math.max(Number(e.target.value), 0), avail) } })} /></td>
                    <td><label className="check"><input type="checkbox" checked={l.restock} disabled={avail <= 0}
                      onChange={(e) => setLines({ ...lines, [i.id]: { ...l, restock: e.target.checked } })} /> {l.restock ? 'Restock' : 'Damaged'}</label></td>
                    <td className="num">{fmt((i.line_total / i.qty) * l.qty)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          <div className="form-grid">
            <Field label="Reason"><input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. defective, wrong size" /></Field>
            <Field label="Refund method">
              <select value={method} onChange={(e) => setMethod(e.target.value)}>
                {['cash', 'card', 'mobile', 'credit', 'other'].map((m) => <option key={m}>{m}</option>)}
              </select>
            </Field>
          </div>
          <div className="row end">
            <span className="big-total">Refund ≈ {fmt(refund)}</span>
            <button className="btn warn" disabled={busy} onClick={submit}>Process return</button>
          </div>
        </>
      )}
    </div>
  )
}

export default function Returns() {
  const [params] = useSearchParams()
  const [from, setFrom] = useState(daysAgo(29))
  const [to, setTo] = useState(today())
  const [rows, reload] = useApi('/returns', { date_from: from, date_to: to })
  const [receipt, setReceipt] = useState(null)

  return (
    <div>
      <div className="page-head"><h1>Sales Returns</h1></div>
      <NewReturn initialInvoice={params.get('invoice')} onDone={(r) => { setReceipt(r); reload() }} />
      <div className="toolbar"><DateRange from={from} to={to} onChange={(f, t) => { setFrom(f); setTo(t) }} /></div>
      <div className="card">
        <table className="table hover">
          <thead><tr><th>Return #</th><th>Date</th><th>Invoice</th><th>Items</th><th>Reason</th><th>Method</th><th>By</th><th className="num">Refund</th></tr></thead>
          <tbody>
            {rows?.map((r) => (
              <tr key={r.id} onClick={() => setReceipt(r)}>
                <td><b>{r.return_no}</b></td><td>{fmtDate(r.created_at)}</td><td>{r.invoice_no}</td>
                <td>{r.items.map((i) => `${i.product_name} ×${fmtQty(i.qty)}${i.restock ? '' : ' (damaged)'}`).join(', ')}</td>
                <td>{r.reason}</td><td>{r.refund_method}</td><td>{r.processed_by}</td><td className="num">{fmt(r.refund_total)}</td>
              </tr>
            ))}
            {rows?.length === 0 && <tr><td colSpan="8" className="empty">No returns in this period</td></tr>}
          </tbody>
        </table>
      </div>
      {receipt && (
        <Modal title={`Return ${receipt.return_no}`} onClose={() => setReceipt(null)}
          footer={<button className="btn" onClick={printReceipt}>🖨 Print</button>}>
          <Receipt ret={receipt} />
        </Modal>
      )}
    </div>
  )
}
