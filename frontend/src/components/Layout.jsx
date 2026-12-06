import { Building2, Coins, FolderKanban, Plus, Settings, Swords, Users } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { session } from '../lib/auth'
import { useCompany } from '../lib/store'

const NAV = [
  { to: '/', label: 'Sede', icon: Building2, end: true },
  { to: '/desafios', label: 'Desafíos', icon: Swords },
  { to: '/nuevo', label: 'Nuevo', icon: Plus, mobileOnly: true },
  { to: '/rrhh', label: 'RRHH', icon: Users, badge: true },
  { to: '/proyectos', label: 'Proyectos', icon: FolderKanban },
  { to: '/costes', label: 'Costes', icon: Coins },
  { to: '/ajustes', label: 'Ajustes', icon: Settings },
]
const MOBILE = ['/', '/desafios', '/nuevo', '/rrhh', '/ajustes']

export default function Layout() {
  const { pending, departments } = useCompany()
  const agents = departments.reduce((n, d) => n + d.agents.filter((a) => a.active).length, 0)
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <img src="./icon.svg" alt="" />
          <div><b>MiEmpresa</b><small>Sede virtual</small></div>
        </div>
        <NavLink to="/nuevo" className="btn primary" style={{ marginBottom: 14 }}><Plus size={18} /> Nuevo desafío</NavLink>
        {NAV.filter((n) => !n.mobileOnly).map(({ to, label, icon: Icon, end, badge }) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
            <Icon size={19} /> {label}
            {badge && pending > 0 && <span className="nav-badge">{pending}</span>}
          </NavLink>
        ))}
        <div className="sidebar-foot">
          <div className="row between"><span>👤 {session.username || 'Fundador'}</span></div>
          <div style={{ marginTop: 6 }}>{departments.length} departamentos · {agents} agentes</div>
        </div>
      </aside>
      <main className="main">
        <div className="mobile-top"><img src="./icon.svg" alt="" /><b>MiEmpresa</b></div>
        <Outlet />
      </main>
      <nav className="bottom-nav">
        {NAV.filter((n) => MOBILE.includes(n.to)).map(({ to, label, icon: Icon, end, badge }) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? 'active' : '')}>
            <Icon size={21} /> {label}
            {badge && pending > 0 && <span className="dot" />}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
