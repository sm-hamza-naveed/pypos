import { useAuth } from '../auth'
import { fmt, fmtDate, fmtQty } from '../util'

/** 80mm thermal-printer style receipt. Use printReceipt() to print only this block. */
export function Receipt({ sale, ret }) {
  const { shop } = useAuth()
  const doc = sale ?? ret
  return (
    <div className="receipt" id="receipt">
      <div className="r-center">
        <div className="r-shop">{shop.shop_name}</div>
        {shop.shop_address && <div>{shop.shop_address}</div>}
        {shop.shop_phone && <div>Tel: {shop.shop_phone}</div>}
        {shop.tax_number && <div>Tax No: {shop.tax_number}</div>}
        <div className="r-title">{sale ? 'SALES RECEIPT' : 'RETURN / REFUND'}</div>
      </div>
      <div className="r-row"><span>{sale ? 'Invoice' : 'Return'}</span><span>{sale ? sale.invoice_no : ret.return_no}</span></div>
      {ret && <div className="r-row"><span>Original</span><span>{ret.invoice_no}</span></div>}
      <div className="r-row"><span>Date</span><span>{fmtDate(doc.created_at)}</span></div>
      <div className="r-row"><span>{sale ? 'Cashier' : 'By'}</span><span>{sale ? sale.cashier : ret.processed_by}</span></div>
      {sale?.customer_name && <div className="r-row"><span>Customer</span><span>{sale.customer_name}</span></div>}
      <hr />
      {sale && sale.items.map((i) => (
        <div key={i.id} className="r-item">
          <div>{i.product_name}</div>
          <div className="r-row">
            <span>{fmtQty(i.qty)} × {fmt(i.unit_price)}{i.discount > 0 ? ` (-${fmt(i.discount)})` : ''}</span>
            <span>{fmt(i.line_total)}</span>
          </div>
        </div>
      ))}
      {ret && ret.items.map((i) => (
        <div key={i.id} className="r-item">
          <div>{i.product_name}</div>
          <div className="r-row"><span>{fmtQty(i.qty)} × {fmt(i.unit_refund)}</span><span>{fmt(i.line_total)}</span></div>
        </div>
      ))}
      <hr />
      {sale && (
        <>
          <div className="r-row"><span>Subtotal</span><span>{fmt(sale.subtotal)}</span></div>
          {sale.discount > 0 && <div className="r-row"><span>Discounts</span><span>-{fmt(sale.discount)}</span></div>}
          <div className="r-row"><span>Tax</span><span>{fmt(sale.tax_total)}</span></div>
          <div className="r-row r-total"><span>TOTAL</span><span>{fmt(sale.total)}</span></div>
          <div className="r-row"><span>Paid ({sale.payment_method})</span><span>{fmt(sale.paid_amount)}</span></div>
          <div className="r-row"><span>Change</span><span>{fmt(sale.change_amount)}</span></div>
        </>
      )}
      {ret && (
        <>
          <div className="r-row r-total"><span>REFUND</span><span>{fmt(ret.refund_total)}</span></div>
          <div className="r-row"><span>Method</span><span>{ret.refund_method}</span></div>
          {ret.reason && <div>Reason: {ret.reason}</div>}
        </>
      )}
      {shop.receipt_footer && <div className="r-center r-foot">{shop.receipt_footer}</div>}
    </div>
  )
}

export function printReceipt() {
  document.body.classList.add('printing-receipt')
  window.print()
  setTimeout(() => document.body.classList.remove('printing-receipt'), 500)
}
