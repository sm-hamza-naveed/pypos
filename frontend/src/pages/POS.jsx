import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import { Alert, Modal, ProductSearch, useApi } from '../components/common'
import { Receipt, printReceipt } from '../components/Receipt'
import { fmt, fmtQty, round2 } from '../util'

const METHODS = ['cash', 'card', 'mobile', 'credit', 'other']

/** Mirrors the server maths so the cashier sees the right total before charging. */
function computeTotals(cart, billDiscount) {
  const lines = cart.map((l) => ({ ...l, net: Math.max(round2(l.qty * l.unit_price) - (Number(l.discount) || 0), 0) }))
  const subtotal = round2(lines.reduce((a, l) => a + l.net, 0))
  const disc = Math.min(Number(billDiscount) || 0, subtotal)
  let remaining = disc
  let tax = 0
  lines.forEach((l, i) => {
    const share = i === lines.length - 1 ? remaining : subtotal ? round2((disc * l.net) / subtotal) : 0
    remaining = round2(remaining - share)
    const t = round2(((l.net - share) * l.tax_rate) / 100)
    tax += t
    l.total = round2(l.net - share + t)
  })
  const lineDisc = lines.reduce((a, l) => a + (Number(l.discount) || 0), 0)
  return { lines, subtotal, tax: round2(tax), discount: round2(disc + lineDisc), total: round2(subtotal - disc + tax) }
}

export default function POS() {
  const [cart, setCart] = useState([])
  const [billDiscount, setBillDiscount] = useState('')
  const [method, setMethod] = useState('cash')
  const [paid, setPaid] = useState('')
  const [customerId, setCustomerId] = useState('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(null)
  const [newCust, setNewCust] = useState(null)
  const [customers, reloadCustomers] = useApi('/customers')
  const paidRef = useRef()

  const t = useMemo(() => computeTotals(cart, billDiscount), [cart, billDiscount])
  const paidNum = method === 'cash' || method === 'credit' ? Number(paid) || 0 : t.total
  const change = Math.max(round2(paidNum - t.total), 0)

  const add = (p) => {
    setErr('')
    setCart((c) => {
      const ex = c.find((l) => l.product_id === p.id)
      if (ex) return c.map((l) => (l === ex ? { ...l, qty: l.qty + 1 } : l))
      return [...c, { product_id: p.id, name: p.name, sku: p.sku, unit: p.unit, qty: 1, unit_price: p.sell_price,
        discount: 0, tax_rate: p.tax_rate, stock: p.stock_qty }]
    })
  }
  const update = (i, patch) => setCart((c) => c.map((l, j) => (j === i ? { ...l, ...patch } : l)))
  const remove = (i) => setCart((c) => c.filter((_, j) => j !== i))
  const reset = () => { setCart([]); setBillDiscount(''); setPaid(''); setMethod('cash'); setCustomerId(''); setNote(''); setErr('') }

  const checkout = useCallback(async () => {
    if (!cart.length || busy) return
    setBusy(true)
    setErr('')
    try {
      const sale = await api.post('/sales', {
        customer_id: customerId ? Number(customerId) : null,
        items: cart.map((l) => ({ product_id: l.product_id, qty: Number(l.qty), unit_price: Number(l.unit_price), discount: Number(l.discount) || 0 })),
        discount: Number(billDiscount) || 0,
        paid_amount: method === 'cash' || method === 'credit' ? Number(paid) || 0 : t.total,
        payment_method: method,
        note,
      })
      setDone(sale)
      reset()
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }, [cart, busy, customerId, billDiscount, method, paid, note, t.total])

  useEffect(() => {
    const k = (e) => {
      if (e.key === 'F9') { e.preventDefault(); checkout() }
      if (e.key === 'F8') { e.preventDefault(); paidRef.current?.focus() }
    }
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [checkout])

  const quickCash = [t.total, ...[5, 10, 20, 50, 100].map((n) => Math.ceil(t.total / n) * n)]
    .filter((v, i, a) => v > 0 && a.indexOf(v) === i).slice(0, 5)

  return (
    <div className="pos-screen">
      <section className="pos-left">
        <ProductSearch onPick={add} autoFocus />
        <div className="cart card">
          <table className="table">
            <thead>
              <tr><th>Item</th><th style={{ width: 90 }}>Qty</th><th style={{ width: 110 }}>Price</th><th style={{ width: 100 }}>Disc.</th><th className="num">Total</th><th /></tr>
            </thead>
            <tbody>
              {t.lines.map((l, i) => (
                <tr key={l.product_id}>
                  <td>
                    <b>{l.name}</b><br />
                    <small className="muted">{l.sku} · tax {l.tax_rate}%</small>
                    {l.qty > l.stock && <small className="neg"> · only {fmtQty(l.stock)} in stock</small>}
                  </td>
                  <td><input type="number" min="0.001" step="any" value={l.qty} onChange={(e) => update(i, { qty: Number(e.target.value) })} /></td>
                  <td><input type="number" min="0" step="0.01" value={l.unit_price} onChange={(e) => update(i, { unit_price: Number(e.target.value) })} /></td>
                  <td><input type="number" min="0" step="0.01" value={l.discount} onChange={(e) => update(i, { discount: e.target.value })} /></td>
                  <td className="num">{fmt(l.total)}</td>
                  <td><button className="btn ghost small danger" onClick={() => remove(i)}>✕</button></td>
                </tr>
              ))}
              {!cart.length && <tr><td colSpan="6" className="empty">Scan a barcode or search to add items</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <section className="pos-right card">
        <label className="field">
          <span>Customer</span>
          <div className="row">
            <select value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
              <option value="">Walk-in customer</option>
              {customers?.map((c) => <option key={c.id} value={c.id}>{c.name}{c.phone ? ` (${c.phone})` : ''}</option>)}
            </select>
            <button className="btn small" onClick={() => setNewCust({ name: '', phone: '' })}>+</button>
          </div>
        </label>

        <div className="totals">
          <div><span>Subtotal</span><span>{fmt(t.subtotal)}</span></div>
          <div>
            <span>Bill discount</span>
            <input type="number" min="0" step="0.01" value={billDiscount} placeholder="0.00" onChange={(e) => setBillDiscount(e.target.value)} />
          </div>
          <div><span>Tax</span><span>{fmt(t.tax)}</span></div>
          <div className="grand"><span>TOTAL</span><span>{fmt(t.total)}</span></div>
        </div>

        <div className="methods">
          {METHODS.map((m) => (
            <button key={m} className={`btn ${method === m ? 'primary' : ''}`} onClick={() => setMethod(m)}>{m}</button>
          ))}
        </div>

        {(method === 'cash' || method === 'credit') && (
          <>
            <label className="field">
              <span>{method === 'credit' ? 'Amount paid now (rest on account)' : 'Cash received (F8)'}</span>
              <input ref={paidRef} className="big" type="number" min="0" step="0.01" value={paid} onChange={(e) => setPaid(e.target.value)} />
            </label>
            {method === 'cash' && (
              <div className="quick">
                {quickCash.map((v) => <button key={v} className="btn small" onClick={() => setPaid(String(v))}>{fmt(v)}</button>)}
              </div>
            )}
            {method === 'cash' && <div className="change">Change: <b>{fmt(change)}</b></div>}
          </>
        )}

        <input placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
        <Alert msg={err} onClose={() => setErr('')} />
        <button className="btn primary block xl" disabled={!cart.length || busy} onClick={checkout}>
          {busy ? 'Processing…' : `Charge ${fmt(t.total)} (F9)`}
        </button>
        <button className="btn block ghost" disabled={!cart.length} onClick={() => confirm('Clear the cart?') && reset()}>Clear cart</button>
      </section>

      {done && (
        <Modal title={`Sale complete – ${done.invoice_no}`} onClose={() => setDone(null)}
          footer={<><button className="btn" onClick={printReceipt}>🖨 Print receipt</button><button className="btn primary" onClick={() => setDone(null)}>New sale</button></>}>
          {done.change_amount > 0 && <div className="change big-change">Change due: {fmt(done.change_amount)}</div>}
          <Receipt sale={done} />
        </Modal>
      )}

      {newCust && (
        <Modal title="Quick add customer" onClose={() => setNewCust(null)}
          footer={<button className="btn primary" onClick={async () => {
            try {
              const c = await api.post('/customers', newCust)
              reloadCustomers(); setCustomerId(String(c.id)); setNewCust(null)
            } catch (e) { alert(e.message) }
          }}>Save</button>}>
          <input autoFocus placeholder="Name" value={newCust.name} onChange={(e) => setNewCust({ ...newCust, name: e.target.value })} />
          <input placeholder="Phone" value={newCust.phone} onChange={(e) => setNewCust({ ...newCust, phone: e.target.value })} />
        </Modal>
      )}
    </div>
  )
}
