import { motion } from 'framer-motion'
import { Plus } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Empty, Loading, Ring, StatusBadge } from '../components/ui'
import { STATUS, ago, usd } from '../lib/format'
import { useApi, useCompany } from '../lib/store'

const FILTERS = [['', 'Todos'], ['running', 'En marcha'], ['done', 'Listos'], ['queued', 'En cola'], ['error', 'Con error']]

export default function Challenges() {
  const { deptById, projects } = useCompany()
  const [status, setStatus] = useState('')
  const [params] = useSearchParams()
  const [project, setProject] = useState(params.get('project') || '')
  const q = new URLSearchParams()
  if (status) q.set('status', status)
  if (project) q.set('project_id', project)
  const { data } = useApi(`/api/challenges?${q}`, { poll: 4000, pollWhile: (d) => d?.some((c) => ['queued', 'running'].includes(c.status)) })

  return (
    <div>
      <div className="page-head">
        <div><div className="eyebrow">Sala de juntas</div><h1>Desafíos</h1><p>Cada desafío se analiza en el servidor, aunque cierres la app.</p></div>
        <Link to="/nuevo" className="btn primary"><Plus size={18} /> Nuevo</Link>
      </div>
      <div className="row wrap" style={{ marginBottom: 16 }}>
        {FILTERS.map(([k, l]) => <span key={k} className={`chip click ${status === k ? 'on' : ''}`} onClick={() => setStatus(k)}>{l}</span>)}
        <select className="select" style={{ width: 'auto', marginLeft: 'auto' }} value={project} onChange={(e) => setProject(e.target.value)}>
          <option value="">Todos los proyectos</option>
          {projects.map((p) => <option key={p.id} value={p.id}>{p.icon} {p.name}</option>)}
        </select>
      </div>
      {!data ? <Loading /> : data.length === 0 ? (
        <Empty emoji="🧩" title="No hay desafíos aquí">Plantea uno nuevo para ponerlos a trabajar.</Empty>
      ) : (
        <div className="stack">
          {data.map((c, i) => (
            <motion.div key={c.id} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * .03 }}>
              <Link to={`/desafios/${c.id}`} className="card row" style={{ padding: 16 }}>
                <Ring value={c.status === 'done' ? 1 : c.progress} size={52} stroke={5} color={STATUS[c.status]?.color}>
                  <span style={{ fontSize: 18 }}>{c.status === 'done' ? '✓' : c.status === 'error' ? '!' : `${Math.round(c.progress * 100)}`}</span>
                </Ring>
                <div className="grow">
                  <div className="row wrap" style={{ gap: 8 }}>
                    <b className="ellipsis" style={{ fontSize: 15.5 }}>{c.title}</b>
                    {c.simulation && <span className="tag" style={{ background: 'rgba(148,163,255,.15)' }}>simulación</span>}
                    {c.origin_request_id && <span className="tag" style={{ background: 'rgba(251,191,36,.18)', color: '#fbbf24' }}>consulta</span>}
                  </div>
                  <div className="row wrap small muted" style={{ marginTop: 6, gap: 6 }}>
                    {c.selected_department_ids.map((id) => deptById[id] && (
                      <span key={id} className="chip" style={{ padding: '2px 8px', borderColor: deptById[id].color + '88' }}>{deptById[id].icon} {deptById[id].name}</span>
                    ))}
                    {c.project_ids.map((id) => { const p = projects.find((x) => x.id === id); return p && <span key={id} className="chip" style={{ padding: '2px 8px' }}>{p.icon} {p.name}</span> })}
                    <span>{ago(c.created_at)}</span>
                    <span>· {usd(c.cost_usd)}</span>
                  </div>
                </div>
                <StatusBadge status={c.status} />
              </Link>
            </motion.div>
          ))}
        </div>
      )}
    </div>
  )
}
