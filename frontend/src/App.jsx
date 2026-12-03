import { HashRouter, NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import POS from './pages/POS'
import Sales from './pages/Sales'
import Returns from './pages/Returns'
import Purchases from './pages/Purchases'
import Products from './pages/Products'
import Inventory from './pages/Inventory'
import Audits from './pages/Audits'
import Partners from './pages/Partners'
import Reports from './pages/Reports'
import Users from './pages/Users'
import Account from './pages/Account'
import Settings from './pages/Settings'
import Setup from './pages/Setup'

const NAV = [
  { to: '/', label: 'Dashboard', icon: '▦' },
  { to: '/pos', label: 'POS / New Sale', icon: '🛒' },
  { to: '/sales', label: 'Sales', icon: '🧾' },
  { to: '/returns', label: 'Sales Returns', icon: '↩' },
  { to: '/purchases', label: 'Purchases', icon: '📦' },
  { to: '/products', label: 'Products', icon: '🏷' },
  { to: '/inventory', label: 'Inventory', icon: '📊' },
  { to: '/audits', label: 'Inventory Audit', icon: '✔' },
  { to: '/customers', label: 'Customers', icon: '👥' },
  { to: '/suppliers', label: 'Suppliers', icon: '🚚' },
  { to: '/reports', label: 'Reports', icon: '📈' },
  { to: '/users', label: 'Users', icon: '🔑', roles: ['admin'] },
  { to: '/settings', label: 'Settings', icon: '⚙', roles: ['admin'] },
]

function Layout({ children }) {
  const { user, shop, logout } = useAuth()
  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">{shop.shop_name}</div>
        <nav>
          {NAV.filter((n) => !n.roles || n.roles.includes(user.role)).map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'}>
              <span className="icon">{n.icon}</span>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <NavLink to="/account">
            {user.full_name || user.username} <small>({user.role})</small>
          </NavLink>
          <button className="btn small ghost" onClick={logout}>Log out</button>
        </div>
      </aside>
      <main className="content">{children}</main>
    </div>
  )
}

export default function App() {
  const { user, shop, loading } = useAuth()
  if (loading) return <div className="center-screen">Loading…</div>
  if (!user) return <Login />
  if (user.role === 'admin' && shop.setup_complete === false) return <Setup />
  return (
    <HashRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/pos" element={<POS />} />
          <Route path="/sales" element={<Sales />} />
          <Route path="/returns" element={<Returns />} />
          <Route path="/purchases" element={<Purchases />} />
          <Route path="/products" element={<Products />} />
          <Route path="/inventory" element={<Inventory />} />
          <Route path="/audits" element={<Audits />} />
          <Route path="/audits/:id" element={<Audits />} />
          <Route path="/customers" element={<Partners kind="customers" />} />
          <Route path="/suppliers" element={<Partners kind="suppliers" />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/users" element={<Users />} />
          <Route path="/account" element={<Account />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </Layout>
    </HashRouter>
  )
}
