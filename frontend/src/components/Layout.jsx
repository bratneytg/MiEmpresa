import { Building2, Coins, FolderKanban, Inbox, Package, Plus, Settings, Swords, Users } from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { session } from '../lib/auth'
import { useCompany } from '../lib/store'

const NAV = [
  { to: '/', label: 'Sede', icon: Building2, end: true },
  { to: '/desafios', label: 'Desafíos', icon: Swords },
  { to: '/nuevo', label: 'Nuevo', icon: Plus, mobileOnly: true },
  { to: '/entregables', label: 'Entregables', icon: Package, badge: 'toApprove' },
  { to: '/rrhh', label: 'RRHH', icon: Users, badge: 'pending' },
  { to: '/proyectos', label: 'Proyectos', icon: FolderKanban },
  { to: '/costes', label: 'Costes', icon: Coins },
  { to: '/ajustes', label: 'Ajustes', icon: Settings },
]
const MOBILE = ['/', '/desafios', '/nuevo', '/entregables', '/rrhh']

export default function Layout() {
  const company = useCompany()
  const { pending, departments } = company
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
            {badge && company[badge] > 0 && <span className="nav-badge">{company[badge]}</span>}
          </NavLink>
        ))}
        <div className="sidebar-foot">
          <div className="row between"><span>👤 {session.username || 'Fundador'}</span></div>
          <div style={{ marginTop: 6 }}>{departments.length} departamentos · {agents} agentes</div>
        </div>
      </aside>
      <main className="main">
        <div className="mobile-top">
          <img src="./icon.svg" alt="" /><b>MiEmpresa</b>
          <div className="right">
            <NavLink to="/proyectos" className={({ isActive }) => `btn sm icon-btn ${isActive ? 'primary' : ''}`} title="Proyectos"><FolderKanban size={17} /></NavLink>
            <NavLink to="/costes" className={({ isActive }) => `btn sm icon-btn ${isActive ? 'primary' : ''}`} title="Costes"><Coins size={17} /></NavLink>
            <NavLink to="/ajustes" className={({ isActive }) => `btn sm icon-btn ${isActive ? 'primary' : ''}`} title="Ajustes"><Settings size={17} /></NavLink>
            <Link to="/rrhh?tab=solicitudes" className="btn sm icon-btn" title="Solicitudes" style={{ position: 'relative' }}>
              <Inbox size={17} />{pending > 0 && <span className="nav-badge" style={{ position: 'absolute', top: -6, right: -6, padding: '0 5px' }}>{pending}</span>}
            </Link>
          </div>
        </div>
        <Outlet />
      </main>
      <nav className="bottom-nav">
        {NAV.filter((n) => MOBILE.includes(n.to)).map(({ to, label, icon: Icon, end, badge }) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? 'active' : '')}>
            <Icon size={21} /> {label}
            {badge && company[badge] > 0 && <span className="dot" />}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
