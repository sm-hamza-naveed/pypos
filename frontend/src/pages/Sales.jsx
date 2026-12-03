import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { DateRange, Modal, StatusBadge, useApi } from '../components/common'
import { Receipt, printReceipt } from '../components/Receipt'
import { daysAgo, fmt, fmtDate, fmtQty, today } from '../util'

export default function Sales() {
  const [from, setFrom] = useState(daysAgo(6))
  const [to, setTo] = useState(today())
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [rows] = useApi('/sales', { date_from: from, date_to: to, q, status })
  const [open, setOpen] = useState(null)
  const [showReceipt, setShowReceipt] = useState(false)
  const nav = useNavigate()

  const total = rows?.reduce((a, s) => a + s.total, 0) ?? 0
  const returned = rows?.reduce((a, s) => a + s.returned_total, 0) ?? 0

  return (
    <div>
      <div className="page-head"><h1>Sales</h1></div>
      <div className="toolbar">
        <DateRange from={from} to={to} onChange={(f, t) => { setFrom(f); setTo(t) }} />
        <input placeholder="Invoice # or customer" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          <option value="completed">Completed</option>
          <option value="partially_returned">Partially returned</option>
          <option value="returned">Returned</option>
        </select>
        <span className="spacer" />
        <span>Sales <b>{fmt(total)}</b> · Returned <b>{fmt(returned)}</b> · Net <b>{fmt(total - returned)}</b></span>
      </div>
      <div className="card">
        <table className="table hover">
          <thead><tr><th>Invoice</th><th>Date</th><th>Customer</th><th>Cashier</th><th>Items</th><th>Payment</th><th>Status</th><th className="num">Total</th><th className="num">Returned</th></tr></thead>
          <tbody>
            {rows?.map((s) => (
              <tr key={s.id} onClick={() => api.get(`/sales/${s.id}`).then(setOpen)}>
                <td><b>{s.invoice_no}</b></td><td>{fmtDate(s.created_at)}</td><td>{s.customer_name || <span className="muted">Walk-in</span>}</td>
                <td>{s.cashier}</td><td>{s.item_count}</td><td>{s.payment_method}</td><td><StatusBadge status={s.status} /></td>
                <td className="num">{fmt(s.total)}</td><td className="num">{s.returned_total ? fmt(s.returned_total) : ''}</td>
              </tr>
            ))}
            {rows?.length === 0 && <tr><td colSpan="9" className="empty">No sales in this period</td></tr>}
          </tbody>
        </table>
      </div>

      {open && (
        <Modal wide title={`Invoice ${open.invoice_no}`} onClose={() => { setOpen(null); setShowReceipt(false) }}
          footer={<>
            <button className="btn" onClick={() => setShowReceipt((v) => !v)}>{showReceipt ? 'Details' : 'Receipt view'}</button>
            {showReceipt && <button className="btn" onClick={printReceipt}>🖨 Print</button>}
            {open.status !== 'returned' && <button className="btn warn" onClick={() => nav(`/returns?invoice=${open.invoice_no}`)}>↩ Return items</button>}
          </>}>
          {showReceipt ? <Receipt sale={open} /> : (
            <>
              <div className="kv">
                <div><span>Date</span>{fmtDate(open.created_at)}</div>
                <div><span>Customer</span>{open.customer_name || 'Walk-in'}</div>
                <div><span>Cashier</span>{open.cashier}</div>
                <div><span>Payment</span>{open.payment_method} · paid {fmt(open.paid_amount)}</div>
                <div><span>Status</span><StatusBadge status={open.status} /></div>
                {open.note && <div><span>Note</span>{open.note}</div>}
              </div>
              <table className="table">
                <thead><tr><th>Product</th><th className="num">Qty</th><th className="num">Price</th><th className="num">Discount</th><th className="num">Tax</th><th className="num">Total</th><th className="num">Returned</th></tr></thead>
                <tbody>
                  {open.items.map((i) => (
                    <tr key={i.id}><td>{i.product_name} <small className="muted">{i.sku}</small></td><td className="num">{fmtQty(i.qty)}</td>
                      <td className="num">{fmt(i.unit_price)}</td><td className="num">{fmt(i.discount)}</td><td className="num">{fmt(i.tax_amount)}</td>
                      <td className="num">{fmt(i.line_total)}</td><td className="num">{i.returned_qty ? fmtQty(i.returned_qty) : ''}</td></tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr><td colSpan="5">Subtotal {fmt(open.subtotal)} · Discounts {fmt(open.discount)} · Tax {fmt(open.tax_total)}</td><td className="num"><b>{fmt(open.total)}</b></td><td className="num">{open.returned_total ? fmt(open.returned_total) : ''}</td></tr>
                </tfoot>
              </table>
            </>
          )}
        </Modal>
      )}
    </div>
  )
}
