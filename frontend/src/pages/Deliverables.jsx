import { motion } from 'framer-motion'
import { GitPullRequest } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { DSTATUS, KIND } from '../components/DeliverableCard'
import { Empty, Loading } from '../components/ui'
import { ago, usd } from '../lib/format'
import { useApi, useCompany } from '../lib/store'

const FILTERS = [['', 'Todos'], ['propuesto', 'Esperan aprobación'], ['generando', 'Generándose'], ['listo', 'Listos'], ['error', 'Con error'], ['descartado', 'Descartados']]

export default function Deliverables() {
  const { deptById } = useCompany()
  const [status, setStatus] = useState('')
  const { data } = useApi(`/api/deliverables${status ? `?status=${status}` : ''}`, {
    poll: 4000, pollWhile: (d) => d?.some((x) => ['aprobado', 'generando'].includes(x.status)),
  })
  const counts = (data || []).reduce((acc, x) => ({ ...acc, [x.status]: (acc[x.status] || 0) + 1 }), {})

  return (
    <div>
      <div className="page-head">
        <div><div className="eyebrow">De la idea a la acción</div><h1>Entregables</h1>
          <p>Cada solución ganadora puede convertirse en un informe, un Excel o código real. Nada se genera ni se publica sin tu aprobación.</p></div>
      </div>
      <div className="row wrap" style={{ marginBottom: 16 }}>
        {FILTERS.map(([k, l]) => <span key={k} className={`chip click ${status === k ? 'on' : ''}`} onClick={() => setStatus(k)}>{l}{!status && k && counts[k] ? ` · ${counts[k]}` : ''}</span>)}
      </div>
      {!data ? <Loading /> : data.length === 0 ? (
        <Empty emoji="📦" title="Sin entregables">Cuando un departamento termine un desafío, aquí aparecerá su solución lista para aprobar.</Empty>
      ) : (
        <div className="grid g2">
          {data.map((d, i) => {
            const k = KIND[d.kind] || KIND.informe
            const st = DSTATUS[d.status] || DSTATUS.propuesto
            const dept = deptById[d.department_id]
            return (
              <motion.div key={d.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * .03 }}>
                <Link to={`/desafios/${d.challenge_id}`} className="card row" style={{ alignItems: 'flex-start', borderColor: d.status === 'propuesto' ? st[1] + '88' : undefined }}>
                  <div className="dept-icon" style={{ background: k.color + '26', color: k.color }}><k.icon size={22} /></div>
                  <div className="grow">
                    <div className="row wrap between" style={{ gap: 6 }}>
                      <span className="small muted">{dept?.icon} {dept?.name} · {k.label}</span>
                      <span className="tag" style={{ color: st[1], background: st[1] + '22' }}>{st[0]}</span>
                    </div>
                    <b style={{ display: 'block', marginTop: 4 }}>{d.title}</b>
                    <div className="small faint ellipsis" style={{ marginTop: 2 }}>🧩 {d.challenge_title}</div>
                    <div className="row wrap small muted" style={{ marginTop: 6, gap: 10 }}>
                      {d.proposal && <span>de {d.proposal.agent}</span>}
                      {d.files.length > 0 && <span>📎 {d.files.length} archivo(s)</span>}
                      {d.pr_url && <span className="row" style={{ gap: 4 }}><GitPullRequest size={13} /> Pull Request</span>}
                      {d.cost_usd > 0 && <span>{usd(d.cost_usd, 4)}</span>}
                      <span>{ago(d.finished_at || d.approved_at || d.created_at)}</span>
                    </div>
                  </div>
                </Link>
              </motion.div>
            )
          })}
        </div>
      )}
    </div>
  )
}
