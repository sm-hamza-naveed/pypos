import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { fmt, fmtQty } from '../util'

export function Modal({ title, onClose, children, wide, footer }) {
  useEffect(() => {
    const k = (e) => e.key === 'Escape' && onClose?.()
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [onClose])
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div className={'modal' + (wide ? ' wide' : '')}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="btn ghost small" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  )
}

/** Load data from the API; returns [data, reload, error, loading]. */
export function useApi(path, params, deps = []) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)
  const key = JSON.stringify(params ?? {})
  const load = useCallback(() => {
    if (!path) return
    setLoading(true)
    api.get(path, params).then((d) => { setData(d); setError(null) }).catch((e) => setError(e.message)).finally(() => setLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, key, ...deps])
  useEffect(load, [load])
  return [data, load, error, loading]
}

export function Alert({ msg, kind = 'error', onClose }) {
  if (!msg) return null
  return (
    <div className={`alert ${kind}`}>
      <span>{msg}</span>
      {onClose && <button className="btn ghost small" onClick={onClose}>✕</button>}
    </div>
  )
}

export function Field({ label, children, hint }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small className="muted">{hint}</small>}
    </label>
  )
}

/** Search-as-you-type product picker. Enter with an exact barcode/SKU selects immediately. */
export function ProductSearch({ onPick, autoFocus, placeholder = 'Scan barcode or search product…', activeOnly = true }) {
  const [q, setQ] = useState('')
  const [results, setResults] = useState([])
  const [idx, setIdx] = useState(0)
  const [err, setErr] = useState('')
  const inputRef = useRef()

  useEffect(() => {
    if (!q.trim()) { setResults([]); return }
    const t = setTimeout(() => {
      api.get('/products', { q, active_only: activeOnly, limit: 15 }).then((r) => { setResults(r); setIdx(0) }).catch(() => {})
    }, 150)
    return () => clearTimeout(t)
  }, [q, activeOnly])

  const pick = (p) => { onPick(p); setQ(''); setResults([]); setErr(''); inputRef.current?.focus() }

  const onKey = async (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setIdx((i) => Math.min(i + 1, results.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setIdx((i) => Math.max(i - 1, 0)) }
    else if (e.key === 'Escape') { setQ(''); setResults([]) }
    else if (e.key === 'Enter') {
      e.preventDefault()
      const code = q.trim()
      if (!code) return
      const candidate = results[idx]
      setQ(''); setResults([]) // clear at once so a fast second scan isn't wiped by this lookup
      try { onPick(await api.get(`/products/lookup/${encodeURIComponent(code)}`)); setErr('') } // scanner path
      catch {
        if (candidate) { onPick(candidate); setErr('') }
        else { setErr(`No product matches "${code}"`); setQ(code) }
      }
    }
  }

  return (
    <div className="product-search">
      <input ref={inputRef} autoFocus={autoFocus} value={q} placeholder={placeholder}
        onChange={(e) => { setQ(e.target.value); setErr('') }} onKeyDown={onKey} />
      {err && <div className="search-err">{err}</div>}
      {results.length > 0 && (
        <ul className="search-results">
          {results.map((p, i) => (
            <li key={p.id} className={i === idx ? 'active' : ''} onMouseDown={() => pick(p)} onMouseEnter={() => setIdx(i)}>
              <div><b>{p.name}</b> <small className="muted">{p.sku}{p.barcode ? ` · ${p.barcode}` : ''}</small></div>
              <div className="right">
                {fmt(p.sell_price)} <small className={p.stock_qty <= 0 ? 'neg' : 'muted'}>stock {fmtQty(p.stock_qty)}</small>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function StatusBadge({ status }) {
  const label = String(status).replace(/_/g, ' ')
  return <span className={`badge ${status}`}>{label}</span>
}

export function DateRange({ from, to, onChange }) {
  return (
    <>
      <input type="date" value={from} onChange={(e) => onChange(e.target.value, to)} />
      <span className="muted">to</span>
      <input type="date" value={to} onChange={(e) => onChange(from, e.target.value)} />
    </>
  )
}
