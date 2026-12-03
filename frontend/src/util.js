let currency = '$'
export const setCurrency = (c) => (currency = c || '$')
export const fmt = (n) =>
  currency + Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const fmtQty = (n) => Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })
export const fmtDate = (d) => (d ? new Date(d).toLocaleString() : '')
export const today = () => {
  const d = new Date()
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}
export const daysAgo = (n) => {
  const d = new Date(Date.now() - n * 86400000)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}
export const round2 = (n) => Math.round((Number(n) + Number.EPSILON) * 100) / 100
