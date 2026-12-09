import { motion } from 'framer-motion'
import { ArrowRight, Inbox, Sparkles } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import Avatar from '../components/Avatar'
import OrgChart from '../components/OrgChart'
import { Empty, Loading, Ring, StatusBadge, fadeUp, useIsMobile } from '../components/ui'
import { ago, usd } from '../lib/format'
import { useApi, useCompany } from '../lib/store'

export default function Dashboard() {
  const nav = useNavigate()
  const isMobile = useIsMobile()
  const { toApprove } = useCompany()
  const { data, error } = useApi('/api/overview', { poll: 5000 })
  if (error && !data) return <Empty emoji="📡" title="Sin conexión">{error}</Empty>
  if (!data) return <Loading />

  const total = Object.values(data.counts).reduce((a, b) => a + b, 0)
  const running = (data.counts.running || 0) + (data.counts.queued || 0)
  const budgetUse = data.budget ? data.month_cost / data.budget : 0
  const agents = data.departments.reduce((n, d) => n + d.agents.filter((a) => a.active).length, 0)

  const kpis = [
    { label: 'Desafíos analizados', value: data.counts.done || 0, sub: `${total} en total`, color: '#8b5cf6' },
    { label: 'En marcha ahora', value: running, sub: running ? 'el servidor está trabajando' : 'todo tranquilo', color: '#22d3ee' },
    { label: 'Solicitudes pendientes', value: data.pending_requests, sub: 'esperan tu decisión', color: '#fbbf24', to: '/rrhh?tab=solicitudes' },
    { label: 'Plantilla', value: agents, sub: `${data.departments.length} departamentos`, color: '#f472b6', to: '/rrhh' },
  ]

  return (
    <div>
      <div className="page-head">
        <div>
          <div className="eyebrow">Sede central</div>
          <h1>Buenas, jefe 👋</h1>
          <p>Así está tu empresa ahora mismo.</p>
        </div>
        <Link to="/nuevo" className="btn primary big"><Sparkles size={18} /> Plantear un desafío</Link>
      </div>

      <div className="grid g4">
        {kpis.map((k, i) => (
          <motion.div key={k.label} {...fadeUp} transition={{ delay: i * 0.06 }} className="card kpi"
            style={{ cursor: k.to ? 'pointer' : 'default' }} onClick={() => k.to && nav(k.to)}>
            <div className="kpi-glow" style={{ background: k.color }} />
            <div className="kpi-label">{k.label}</div>
            <div className="kpi-val" style={{ color: k.color }}>{k.value}</div>
            <div className="small muted">{k.sub}</div>
          </motion.div>
        ))}
      </div>

      <div className="grid mt" style={{ gridTemplateColumns: 'minmax(0, 1.55fr) minmax(0, 1fr)' }} data-split>
        <motion.div className="card" {...fadeUp} transition={{ delay: .15 }}>
          <div className="row between">
            <h3>🏢 Organigrama vivo</h3>
            <span className="small muted hide-mobile">Las líneas se iluminan cuando un departamento trabaja</span>
          </div>
          <OrgChart departments={data.departments} />
        </motion.div>

        <div className="stack">
          <motion.div className="card" {...fadeUp} transition={{ delay: .2 }}>
            <div className="row">
              <Ring value={budgetUse} size={isMobile ? 64 : 86} color={budgetUse > .85 ? '#f87171' : budgetUse > .6 ? '#fbbf24' : '#4ade80'} />
              <div className="grow">
                <h3>💳 Gasto de este mes</h3>
                <div style={{ fontSize: isMobile ? 22 : 26, fontWeight: 800, marginTop: 4 }}>{usd(data.month_cost)}</div>
                <div className="small muted">de {usd(data.budget)} de presupuesto (solo consumo de API)</div>
              </div>
            </div>
            <div style={{ height: isMobile ? 70 : 110, marginTop: 10 }}>
              <ResponsiveContainer>
                <AreaChart data={data.cost_series}>
                  <defs>
                    <linearGradient id="cg" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0" stopColor="#8b5cf6" stopOpacity=".7" /><stop offset="1" stopColor="#8b5cf6" stopOpacity="0" />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="date" hide /><YAxis hide />
                  <Tooltip formatter={(v) => usd(v, 4)} labelFormatter={(l) => l} />
                  <Area type="monotone" dataKey="cost" stroke="#a78bfa" strokeWidth={2} fill="url(#cg)" name="Coste" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </motion.div>

          <motion.div className="card" {...fadeUp} transition={{ delay: .25 }} style={{ flex: 1 }}>
            <div className="row between"><h3>⚡ Últimos desafíos</h3><Link to="/desafios" className="small muted row">Ver todos <ArrowRight size={14} /></Link></div>
            {data.recent.length === 0 ? (
              <Empty emoji="🧩" title="Aún no hay desafíos">Plantea el primero y mira cómo debaten tus agentes.</Empty>
            ) : (
              <div className="stack mt" style={{ gap: 8 }}>
                {data.recent.map((c) => (
                  <Link key={c.id} to={`/desafios/${c.id}`} className="row" style={{ padding: '9px 10px', borderRadius: 12, background: 'rgba(148,163,255,.05)' }}>
                    <div className="row" style={{ gap: 0 }}>
                      {c.selected_department_ids.slice(0, 2).map((id) => {
                        const d = data.departments.find((x) => x.id === id)
                        return d ? <span key={id} className="dept-icon" style={{ width: 32, height: 32, fontSize: 16, background: d.color + '30', marginRight: 4 }}>{d.icon}</span> : null
                      })}
                      {!c.selected_department_ids.length && <span className="dept-icon" style={{ width: 32, height: 32, fontSize: 16, background: 'rgba(148,163,255,.12)' }}>🧭</span>}
                    </div>
                    <div className="grow">
                      <div className="ellipsis" style={{ fontWeight: 600, fontSize: 14 }}>{c.title}</div>
                      <div className="small faint">{ago(c.created_at)} {c.simulation && '· simulación'}</div>
                    </div>
                    <StatusBadge status={c.status} />
                  </Link>
                ))}
              </div>
            )}
          </motion.div>
        </div>
      </div>

      <h2 className="mt2" style={{ fontSize: 20, marginBottom: 14 }}>Departamentos</h2>
      <div className="grid g3 dept-grid">
        {data.departments.map((d, i) => (
          <motion.div key={d.id} className="card dept-card" {...fadeUp} transition={{ delay: .05 * i }}
            onClick={() => nav(`/rrhh?dep=${d.id}`)} style={{ opacity: d.active ? 1 : .5 }}>
            <div className="dept-glow" style={{ background: `radial-gradient(circle at 0 0, ${d.color}, transparent 70%)` }} />
            <div className="row">
              <div className="dept-icon" style={{ background: d.color + '30', border: `1px solid ${d.color}66` }}>{d.icon}</div>
              <div className="grow">
                <div className="row"><h3>{d.name}</h3>{d.busy && <span className="busy-dot" />}</div>
                <div className="small muted">{d.analyses} análisis</div>
              </div>
            </div>
            <p className="small muted mt hide-mobile" style={{ minHeight: 38 }}>{d.mission}</p>
            <div className="row mt between">
              <div className="avatars">
                {d.agents.filter((a) => a.active).map((a) => (
                  <Avatar key={a.id} seed={a.avatar_seed} color={d.color} size={38} maverick={a.is_maverick} title={`${a.name} · ${a.role_title}`} />
                ))}
              </div>
              <span className="small faint hide-mobile">{d.agents.filter((a) => a.active).map((a) => a.name).join(' · ')}</span>
            </div>
          </motion.div>
        ))}
      </div>
      {toApprove > 0 && (
        <Link to="/entregables" className="card row mt2" style={{ borderLeft: '4px solid #fbbf24' }}>
          <span style={{ fontSize: 24 }}>📦</span> <div className="grow"><b>{toApprove} entregable(s) esperan tu aprobación</b><div className="small muted">Soluciones ganadoras listas para convertirse en informes, Excel o código</div></div><ArrowRight />
        </Link>
      )}
      {data.pending_requests > 0 && (
        <Link to="/rrhh?tab=solicitudes" className="card row mt2 request-card">
          <Inbox /> <div className="grow"><b>{data.pending_requests} solicitud(es) entre departamentos</b><div className="small muted">Decide si se consulta a otro departamento</div></div><ArrowRight />
        </Link>
      )}
    </div>
  )
}
