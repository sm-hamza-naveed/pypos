import { Field } from '../components/common'

const CURRENCIES = ['$', '€', '£', '₹', 'Rs ', '৳', '¥', 'R ', 'AED ', 'SAR ', 'KES ', 'NGN ', 'PKR ']

/** Shop details form shared by the Settings page and the first-run Setup wizard. */
export default function ShopForm({ value: f, onChange }) {
  const set = (k) => (e) => onChange({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  return (
    <div className="form-grid">
      <Field label="Shop name *" hint="Shown on the login screen and receipts"><input value={f.shop_name ?? ''} onChange={set('shop_name')} /></Field>
      <Field label="Currency symbol *" hint={`Example: ${f.currency || '$'}1,234.50`}>
        <input list="currencies" value={f.currency ?? ''} onChange={set('currency')} />
        <datalist id="currencies">{CURRENCIES.map((c) => <option key={c} value={c} />)}</datalist>
      </Field>
      <Field label="Address"><input value={f.shop_address ?? ''} onChange={set('shop_address')} /></Field>
      <Field label="Phone"><input value={f.shop_phone ?? ''} onChange={set('shop_phone')} /></Field>
      <Field label="Tax / VAT / GST number" hint="Printed on receipts if filled in"><input value={f.tax_number ?? ''} onChange={set('tax_number')} /></Field>
      <Field label="Receipt footer"><input value={f.receipt_footer ?? ''} onChange={set('receipt_footer')} /></Field>
    </div>
  )
}
