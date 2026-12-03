import { createContext, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'
import { setCurrency } from './util'

const AuthCtx = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [shop, setShop] = useState({ shop_name: 'PyPOS', currency: '$' })
  const [loading, setLoading] = useState(true)

  const refreshShop = () =>
    api.get('/settings/public').then((s) => { setShop(s); setCurrency(s.currency); document.title = s.shop_name }).catch(() => {})

  useEffect(() => {
    refreshShop()
    if (getToken()) api.get('/auth/me').then(setUser).catch(() => setToken(null)).finally(() => setLoading(false))
    else setLoading(false)
    const onLogout = () => setUser(null)
    window.addEventListener('pypos-logout', onLogout)
    return () => window.removeEventListener('pypos-logout', onLogout)
  }, [])

  const login = async (username, password) => {
    const r = await api.post('/auth/login', { username, password })
    setToken(r.access_token)
    setUser(r.user)
  }
  const logout = () => { setToken(null); setUser(null) }
  const can = (...roles) => !!user && roles.includes(user.role)

  return <AuthCtx.Provider value={{ user, shop, refreshShop, loading, login, logout, can }}>{children}</AuthCtx.Provider>
}

export const useAuth = () => useContext(AuthCtx)
