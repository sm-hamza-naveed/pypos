import { Link } from 'react-router-dom'
import { useApi } from '../components/common'
import { fmt, fmtQty } from '../util'

export function Stat({ label, value, sub, tone }) {
  return (
    <div className={`stat ${tone || ''}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  )
}

export function Bars({ data }) {
  const max = Math.max(1, ...data.map((d) => d.net))
  return (
    <div className="bars">
      {data.map((d) => (
        <div key={d.date} className="bar-col" title={`${d.date}\nSales ${fmt(d.sales)}\nReturns ${fmt(d.returns)}\nNet ${fmt(d.net)}`}>
          <div className="bar" style={{ height: `${(Math.max(d.net, 0) / max) * 100}%` }} />
          <div className="bar-label">{d.date.slice(8)}</div>
        </div>
      ))}
    </div>
  )
}

export default function Dashboard() {
  const [s] = useApi('/reports/summary')
  const [daily] = useApi('/reports/daily', { days: 14 })
  const [top] = useApi('/reports/top-products', { limit: 8 })
  const [low] = useApi('/reports/low-stock')
  return (
    <div>
      <div className="page-head">
        <h1>Today</h1>
        <Link to="/pos" className="btn primary">🛒 New sale</Link>
      </div>
      {s && (
        <div className="stats">
          <Stat label="Net sales" value={fmt(s.net_sales)} sub={`${s.sale_count} sales · avg ${fmt(s.average_sale)}`} tone="good" />
          <Stat label="Returns" value={fmt(s.returns)} tone={s.returns > 0 ? 'warn' : ''} />
          <Stat label="Gross profit" value={fmt(s.gross_profit)} sub={`COGS ${fmt(s.cogs)}`} />
          <Stat label="Purchases" value={fmt(s.purchases)} />
          <Stat label="Low-stock items" value={low ? low.length : '…'} tone={low?.length ? 'bad' : ''} />
        </div>
      )}
      <div className="grid-2">
        <div className="card">
          <h3>Net sales – last 14 days</h3>
          {daily && <Bars data={daily} />}
        </div>
        <div className="card">
          <h3>Top products (30 days)</h3>
          <table className="table compact">
            <thead><tr><th>Product</th><th className="num">Qty</th><th className="num">Amount</th></tr></thead>
            <tbody>
              {top?.map((t) => <tr key={t.product_id}><td>{t.name}</td><td className="num">{fmtQty(t.qty)}</td><td className="num">{fmt(t.amount)}</td></tr>)}
              {top?.length === 0 && <tr><td colSpan="3" className="muted">No sales yet</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
      {low?.length > 0 && (
        <div className="card">
          <h3>Reorder needed</h3>
          <table className="table compact">
            <thead><tr><th>SKU</th><th>Product</th><th className="num">In stock</th><th className="num">Reorder level</th></tr></thead>
            <tbody>
              {low.map((p) => <tr key={p.id}><td>{p.sku}</td><td>{p.name}</td><td className="num neg">{fmtQty(p.stock_qty)}</td><td className="num">{fmtQty(p.reorder_level)}</td></tr>)}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
