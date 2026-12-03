import { useState } from 'react'
import { DateRange, useApi } from '../components/common'
import { daysAgo, fmt, fmtQty, today } from '../util'
import { Bars, Stat } from './Dashboard'

export default function Reports() {
  const [from, setFrom] = useState(daysAgo(29))
  const [to, setTo] = useState(today())
  const range = { date_from: from, date_to: to }
  const [s] = useApi('/reports/summary', range)
  const [top] = useApi('/reports/top-products', { ...range, limit: 20 })
  const [daily] = useApi('/reports/daily', { days: 30 })
  const presets = [['Today', 0], ['7 days', 6], ['30 days', 29], ['90 days', 89]]

  return (
    <div>
      <div className="page-head">
        <h1>Reports</h1>
        <button className="btn no-print" onClick={() => window.print()}>🖨 Print</button>
      </div>
      <div className="toolbar no-print">
        <DateRange from={from} to={to} onChange={(f, t) => { setFrom(f); setTo(t) }} />
        {presets.map(([l, d]) => <button key={l} className="btn small" onClick={() => { setFrom(daysAgo(d)); setTo(today()) }}>{l}</button>)}
      </div>
      {s && (
        <>
          <div className="stats">
            <Stat label="Gross sales" value={fmt(s.gross_sales)} sub={`${s.sale_count} invoices`} />
            <Stat label="Returns" value={fmt(s.returns)} tone="warn" />
            <Stat label="Net sales" value={fmt(s.net_sales)} tone="good" />
            <Stat label="Gross profit" value={fmt(s.gross_profit)} sub={`COGS ${fmt(s.cogs)}`} />
            <Stat label="Tax collected" value={fmt(s.tax_collected)} />
            <Stat label="Discounts given" value={fmt(s.discounts)} />
            <Stat label="Purchases" value={fmt(s.purchases)} />
          </div>
          <div className="grid-2">
            <div className="card">
              <h3>By payment method</h3>
              <table className="table compact">
                <thead><tr><th>Method</th><th className="num">Invoices</th><th className="num">Amount</th></tr></thead>
                <tbody>{s.by_payment_method.map((m) => <tr key={m.method}><td>{m.method}</td><td className="num">{m.count}</td><td className="num">{fmt(m.total)}</td></tr>)}</tbody>
              </table>
            </div>
            <div className="card">
              <h3>Net sales – last 30 days</h3>
              {daily && <Bars data={daily} />}
            </div>
          </div>
        </>
      )}
      <div className="card">
        <h3>Product sales (net of returns)</h3>
        <table className="table compact">
          <thead><tr><th>#</th><th>Product</th><th className="num">Qty</th><th className="num">Amount</th></tr></thead>
          <tbody>{top?.map((t, i) => <tr key={t.product_id}><td>{i + 1}</td><td>{t.name}</td><td className="num">{fmtQty(t.qty)}</td><td className="num">{fmt(t.amount)}</td></tr>)}</tbody>
        </table>
      </div>
    </div>
  )
}
