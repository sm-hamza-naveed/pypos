import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert, Field, Modal, useApi } from '../components/common'
import { fmt, fmtQty } from '../util'

const EMPTY = { sku: '', barcode: '', name: '', category: '', unit: 'pcs', cost_price: 0, sell_price: 0, tax_rate: 0, reorder_level: 0, opening_stock: 0, is_active: true }

function ProductForm({ product, categories, onClose, onSaved }) {
  const [f, setF] = useState(product ? { ...product, barcode: product.barcode || '' } : EMPTY)
  const [err, setErr] = useState('')
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.type === 'number' ? Number(e.target.value) : e.target.value })
  const save = async () => {
    try {
      const body = { ...f }
      delete body.id; delete body.stock_qty
      if (product) { delete body.opening_stock; await api.patch(`/products/${product.id}`, body) }
      else await api.post('/products', body)
      onSaved()
    } catch (e) { setErr(e.message) }
  }
  const margin = f.sell_price > 0 ? (((f.sell_price - f.cost_price) / f.sell_price) * 100).toFixed(1) : '—'
  return (
    <Modal title={product ? `Edit ${product.name}` : 'New product'} onClose={onClose} footer={<button className="btn primary" onClick={save}>Save</button>}>
      <div className="form-grid">
        <Field label="Name *"><input autoFocus value={f.name} onChange={set('name')} /></Field>
        <Field label="SKU / code *"><input value={f.sku} onChange={set('sku')} /></Field>
        <Field label="Barcode"><input value={f.barcode} onChange={set('barcode')} placeholder="scan here" /></Field>
        <Field label="Category">
          <input list="cats" value={f.category} onChange={set('category')} />
          <datalist id="cats">{categories?.map((c) => <option key={c} value={c} />)}</datalist>
        </Field>
        <Field label="Unit"><input value={f.unit} onChange={set('unit')} /></Field>
        <Field label="Tax rate %"><input type="number" min="0" step="0.01" value={f.tax_rate} onChange={set('tax_rate')} /></Field>
        <Field label="Cost price"><input type="number" min="0" step="0.01" value={f.cost_price} onChange={set('cost_price')} /></Field>
        <Field label="Selling price (excl. tax)" hint={`Margin ${margin}%`}><input type="number" min="0" step="0.01" value={f.sell_price} onChange={set('sell_price')} /></Field>
        <Field label="Reorder level"><input type="number" min="0" step="any" value={f.reorder_level} onChange={set('reorder_level')} /></Field>
        {!product && <Field label="Opening stock"><input type="number" min="0" step="any" value={f.opening_stock} onChange={set('opening_stock')} /></Field>}
        <label className="check"><input type="checkbox" checked={f.is_active} onChange={set('is_active')} /> Active (sellable)</label>
      </div>
      {product && <p className="muted">Stock is changed through purchases, sales, returns, adjustments and audits – not here.</p>}
      <Alert msg={err} onClose={() => setErr('')} />
    </Modal>
  )
}

export default function Products() {
  const { can } = useAuth()
  const [q, setQ] = useState('')
  const [cat, setCat] = useState('')
  const [rows, reload] = useApi('/products', { q, category: cat })
  const [cats, reloadCats] = useApi('/products/categories')
  const [edit, setEdit] = useState(null)
  const editable = can('admin', 'manager')

  return (
    <div>
      <div className="page-head">
        <h1>Products</h1>
        {editable && <button className="btn primary" onClick={() => setEdit({})}>+ New product</button>}
      </div>
      <div className="toolbar">
        <input placeholder="Search name / SKU / barcode" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={cat} onChange={(e) => setCat(e.target.value)}>
          <option value="">All categories</option>
          {cats?.map((c) => <option key={c}>{c}</option>)}
        </select>
        <span className="spacer" /><span>{rows?.length ?? 0} products</span>
      </div>
      <div className="card">
        <table className="table hover">
          <thead><tr><th>SKU</th><th>Barcode</th><th>Name</th><th>Category</th><th className="num">Cost</th><th className="num">Price</th><th className="num">Tax %</th><th className="num">Stock</th><th>Status</th></tr></thead>
          <tbody>
            {rows?.map((p) => (
              <tr key={p.id} onClick={() => editable && setEdit(p)} className={p.is_active ? '' : 'disabled'}>
                <td>{p.sku}</td><td>{p.barcode}</td><td><b>{p.name}</b></td><td>{p.category}</td>
                <td className="num">{fmt(p.cost_price)}</td><td className="num">{fmt(p.sell_price)}</td><td className="num">{p.tax_rate}</td>
                <td className={`num ${p.stock_qty <= p.reorder_level ? 'neg' : ''}`}>{fmtQty(p.stock_qty)} {p.unit}</td>
                <td>{p.is_active ? 'Active' : 'Inactive'}</td>
              </tr>
            ))}
            {rows?.length === 0 && <tr><td colSpan="9" className="empty">No products</td></tr>}
          </tbody>
        </table>
      </div>
      {edit && <ProductForm product={edit.id ? edit : null} categories={cats} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); reload(); reloadCats() }} />}
    </div>
  )
}
