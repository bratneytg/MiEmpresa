import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft, ChevronDown, RotateCcw, Trash2, XCircle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  Bar as RBar, BarChart, Legend, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import Avatar from '../components/Avatar'
import RoundTable from '../components/RoundTable'
import { Empty, Loading, Md, Ring, StatusBadge, useIsMobile, useToast } from '../components/ui'
import { api } from '../lib/api'
import { ARCHETYPE, CRITERIA_LABEL, PRIORITY, STAGES, STATUS, ago, num, usd } from '../lib/format'
import { useApi, useCompany } from '../lib/store'

const EVENT_ICON = { cola: '⏳', inicio: '🚀', enrutado: '🧭', pensando: '💭', propuesta: '💡', debate: '🗣️', evaluacion: '⚖️', ganador: '🏆', solicitud: '📨', error: '⚠️', fin: '📜' }
const PALETTE = ['#22d3ee', '#a78bfa', '#f472b6', '#fbbf24', '#4ade80']

export default function ChallengeDetail() {
  const { id } = useParams()
  const nav = useNavigate()
  const toast = useToast()
  const { deptById, reload: reloadCompany } = useCompany()
  const live = (d) => !d || ['queued', 'running'].includes(d.status)
  const { data: c, error, reload } = useApi(`/api/challenges/${id}`, { poll: 2000, pollWhile: live })
  const [tab, setTab] = useState(0)
  const isMobile = useIsMobile()
  const wasLive = useRef(false)

  useEffect(() => {
    if (c && live(c)) wasLive.current = true
    if (c && !live(c) && wasLive.current) { wasLive.current = false; reloadCompany(); if (c.status === 'done') toast('¡Informe listo!', 'ok') }
  }, [c?.status]) // eslint-disable-line react-hooks/exhaustive-deps

  if (error && !c) return <Empty emoji="🔍" title="No encontrado">{error}</Empty>
  if (!c) return <Loading />

  const stageIdx = c.status === 'done' ? STAGES.length : Math.max(0, STAGES.findIndex((s) => s.key === c.stage))
  const analyses = c.analyses
  const current = analyses[Math.min(tab, analyses.length - 1)]

  async function act(kind) {
    try {
      if (kind === 'retry') { await api.post(`/api/challenges/${id}/retry`); toast('Relanzado', 'ok') }
      if (kind === 'cancel') { await api.post(`/api/challenges/${id}/cancel`); toast('Cancelado') }
      if (kind === 'delete') {
        if (!window.confirm('¿Borrar este desafío y su informe?')) return
        await api.del(`/api/challenges/${id}`); nav('/desafios'); return
      }
      reload()
    } catch (e) { toast(e.message, 'error') }
  }

  return (
    <div>
      <Link to="/desafios" className="row small muted" style={{ marginBottom: 14 }}><ArrowLeft size={16} /> Desafíos</Link>

      <div className="card" style={{ overflow: 'hidden' }}>
        <div className="kpi-glow" style={{ background: STATUS[c.status]?.color, position: 'absolute', width: 260, height: 260, right: -80, top: -120, filter: 'blur(70px)', opacity: .35, borderRadius: '50%' }} />
        <div className="row wrap" style={{ alignItems: 'flex-start', gap: isMobile ? 12 : 18 }}>
          <Ring value={c.status === 'done' ? 1 : c.progress} size={isMobile ? 60 : 92} stroke={isMobile ? 6 : 8} color={STATUS[c.status]?.color} />
          <div className="grow" style={{ minWidth: isMobile ? 0 : 220, flexBasis: isMobile ? 'calc(100% - 80px)' : undefined }}>
            <div className="row wrap" style={{ gap: 8 }}>
              <StatusBadge status={c.status} />
              {c.simulation && <span className="tag" style={{ background: 'rgba(148,163,255,.15)' }}>simulación</span>}
              {c.origin_request_id && <span className="tag" style={{ background: 'rgba(251,191,36,.18)', color: '#fbbf24' }}>consulta interdepartamental</span>}
            </div>
            <h1 style={{ fontSize: isMobile ? 18 : 'clamp(20px, 2.6vw, 28px)', marginTop: 8, lineHeight: 1.25 }}>{c.title}</h1>
            <div className="row wrap small muted" style={{ marginTop: 8, gap: 14 }}>
              <span>🕒 {ago(c.created_at)}</span>
              <span>💳 {usd(c.cost_usd)}</span>
              <span>🔤 {num(c.tokens_in + c.tokens_out)} tokens</span>
            </div>
          </div>
          <div className="row">
            {c.status === 'queued' && <button className="btn sm" onClick={() => act('cancel')}><XCircle size={15} /> Cancelar</button>}
            {['done', 'error', 'cancelled'].includes(c.status) && <button className="btn sm" onClick={() => act('retry')}><RotateCcw size={15} /> Relanzar</button>}
            {c.status !== 'running' && <button className="btn sm danger icon-btn" onClick={() => act('delete')} title="Borrar"><Trash2 size={15} /></button>}
          </div>
        </div>

        <div className="pipeline mt2">
          {STAGES.map((s, i) => (
            <div key={s.key} className={`pipe-step ${i < stageIdx ? 'done' : i === stageIdx && live(c) ? 'now' : ''}`}>
              <div className="bubble">{i < stageIdx ? '✓' : s.icon}</div>
              <span>{isMobile && s.key === 'evaluacion' ? 'Evaluar' : s.label}</span>
            </div>
          ))}
        </div>

        <Collapsible title="El desafío" defaultOpen={!analyses.length}>
          <p style={{ whiteSpace: 'pre-wrap', lineHeight: 1.6 }}>{c.prompt}</p>
          {c.context && <><div className="label mt">Contexto</div><p className="muted" style={{ whiteSpace: 'pre-wrap' }}>{c.context}</p></>}
          {c.router_reason && <div className="mt small" style={{ padding: 12, borderRadius: 12, background: 'rgba(34,211,238,.08)', border: '1px solid rgba(34,211,238,.25)' }}>🧭 <b>Dirección:</b> {c.router_reason}</div>}
        </Collapsible>
        {c.status === 'error' && <div className="mt" style={{ padding: 14, borderRadius: 12, background: 'rgba(248,113,113,.1)', border: '1px solid rgba(248,113,113,.4)' }}>⚠️ {c.error}</div>}
      </div>

      {analyses.length > 1 && (
        <div className="tabs mt">
          {analyses.map((a, i) => {
            const d = deptById[a.department_id]
            return <button key={a.id} className={`tab ${i === tab ? 'on' : ''}`} onClick={() => setTab(i)}>{d?.icon} {d?.name || 'Departamento'}</button>
          })}
        </div>
      )}

      {current ? <DeptAnalysis key={current.id} analysis={current} challenge={c} /> : live(c) ? (
        <div className="card mt" style={{ textAlign: 'center', padding: 40 }}>
          <div style={{ fontSize: 48 }}>🧭</div>
          <h3 style={{ justifyContent: 'center', marginTop: 10 }}>La dirección está decidiendo qué departamentos convocar <span className="thinking"><span /><span /><span /></span></h3>
          <p className="muted small mt">Puedes cerrar la app: el análisis sigue en el servidor.</p>
        </div>
      ) : null}

      {c.requests.length > 0 && (
        <div className="card mt request-card">
          <h3>📨 Solicitudes a otros departamentos</h3>
          <p className="card-sub">Los agentes no consultan a otros departamentos por su cuenta: tú decides en RRHH.</p>
          <div className="stack mt">
            {c.requests.map((r) => {
              const from = deptById[r.from_department_id], to = deptById[r.to_department_id]
              return (
                <div key={r.id} className="row wrap" style={{ padding: 12, borderRadius: 12, background: 'rgba(148,163,255,.05)', alignItems: 'flex-start' }}>
                  <span style={{ fontSize: 22 }}>{from?.icon}</span><span className="muted">→</span><span style={{ fontSize: 22 }}>{to?.icon}</span>
                  <div className="grow" style={{ minWidth: 200 }}>
                    <b>{from?.name} pide consultar a {to?.name}</b>
                    <div className="small muted" style={{ whiteSpace: 'pre-wrap', marginTop: 4 }}>{r.question}</div>
                  </div>
                  <span className="tag" style={{ color: PRIORITY[r.priority], background: PRIORITY[r.priority] + '22' }}>{r.priority}</span>
                  <span className="tag" style={{ background: 'rgba(148,163,255,.12)' }}>{r.status}</span>
                  {r.resulting_challenge_id && <Link className="btn sm" to={`/desafios/${r.resulting_challenge_id}`}>Ver consulta</Link>}
                </div>
              )
            })}
          </div>
          {c.requests.some((r) => r.status === 'pendiente') && <Link to="/rrhh?tab=solicitudes" className="btn sm primary mt">Decidir en RRHH</Link>}
        </div>
      )}

      <Collapsible title={`Actividad en directo (${c.events.length})`} defaultOpen={live(c)} card>
        <div className="feed">
          {[...c.events].reverse().map((e) => {
            const d = deptById[e.department_id]
            return (
              <motion.div key={e.id} className="feed-item" initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }}>
                <span className="ico" style={d ? { background: d.color + '30' } : undefined}>{EVENT_ICON[e.kind] || '•'}</span>
                <span className="grow">{e.message}</span>
                <time>{new Date(e.created_at + (e.created_at.endsWith('Z') || e.created_at.includes('+') ? '' : 'Z')).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}</time>
              </motion.div>
            )
          })}
        </div>
      </Collapsible>
    </div>
  )
}

function Collapsible({ title, children, defaultOpen = false, card = false }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className={card ? 'card mt' : 'mt'}>
      <button className="btn ghost sm" style={{ padding: '4px 0' }} onClick={() => setOpen(!open)}>
        <ChevronDown size={16} style={{ transform: open ? 'none' : 'rotate(-90deg)', transition: '.2s' }} /> <b>{title}</b>
      </button>
      <AnimatePresence initial={false}>
        {open && <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} style={{ overflow: 'hidden' }}>
          <div style={{ paddingTop: 10 }}>{children}</div>
        </motion.div>}
      </AnimatePresence>
    </div>
  )
}

function DeptAnalysis({ analysis: a, challenge: c }) {
  const { deptById } = useCompany()
  const dept = deptById[a.department_id] || { id: 0, name: 'Departamento', icon: '🏢', color: '#8b5cf6', agents: [] }
  const done = a.status === 'done'
  const running = c.status === 'running' && a.status === 'running'

  // Agentes: los que propusieron (foto del momento) + los activos que aún no han propuesto.
  const fromProps = a.proposals.map((p) => ({ ...p.agent, id: p.agent_id ?? p.agent.id }))
  const pending = running ? dept.agents.filter((x) => x.active && !fromProps.some((f) => f.id === x.id)) : []
  const agents = [...fromProps, ...pending]

  const lastByAgent = {}
  for (const e of c.events) if (e.agent_id) lastByAgent[e.agent_id] = e.kind
  const thinkingIds = running ? agents.filter((x) => lastByAgent[x.id] === 'pensando' || (a.stage === 'debate' && !a.debate.some((m) => m.agent_id === x.id))).map((x) => x.id) : []

  const sorted = done ? [...a.proposals].sort((x, y) => (x.rank ?? 9) - (y.rank ?? 9)) : a.proposals
  const radarData = (a.criteria?.length ? a.criteria : Object.keys(CRITERIA_LABEL)).map((k) => {
    const row = { criterio: CRITERIA_LABEL[k] || k }
    a.proposals.forEach((p) => { row[p.agent?.name || p.id] = p.criteria_scores?.[k] ?? 0 })
    return row
  })
  const barData = a.proposals.map((p) => ({ name: p.agent?.name, Compañeros: p.peer_score ?? 0, Moderador: p.moderator_score ?? 0, Final: p.final_score ?? 0 }))

  return (
    <div className="stack mt" style={{ gap: 16 }}>
      <div className="grid" style={{ gridTemplateColumns: done ? 'minmax(0, 1.2fr) minmax(0, 1fr)' : '1fr' }} data-split>
        <div className="card">
          <div className="row between">
            <h3><span className="dept-icon" style={{ width: 34, height: 34, fontSize: 18, background: dept.color + '30' }}>{dept.icon}</span> {dept.name}</h3>
            {running && <span className="small" style={{ color: 'var(--accent2)' }}>reunión en curso <span className="thinking"><span /><span /><span /></span></span>}
          </div>
          <RoundTable dept={dept} agents={agents} proposals={a.proposals} debate={a.debate} thinkingIds={thinkingIds} stage={a.stage} />
          {a.debate.length > 0 && <p className="small faint hide-mobile" style={{ textAlign: 'center' }}>Las flechas muestran la nota (1-10) que cada agente pone a las propuestas de los demás.</p>}
        </div>
        {done && <Podium proposals={sorted} color={dept.color} />}
      </div>

      {done && (a.recommendation || a.synthesis) && (
        <motion.div className="card" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
          style={{ borderColor: dept.color + '88', background: `linear-gradient(135deg, ${dept.color}22, rgba(18,26,54,.75) 60%)` }}>
          <h3>🎯 Recomendación del moderador</h3>
          <div className="mt"><Md>{a.recommendation}</Md></div>
          {a.next_steps?.length > 0 && (
            <div className="mt">
              <span className="label">Próximos pasos</span>
              <div className="stack" style={{ gap: 6 }}>
                {a.next_steps.map((s, i) => <div key={i} className="row small"><span className="tag" style={{ background: dept.color + '33' }}>{i + 1}</span>{s}</div>)}
              </div>
            </div>
          )}
          {a.synthesis && <Collapsible title="Comparación de los caminos"><Md>{a.synthesis}</Md></Collapsible>}
        </motion.div>
      )}

      <div className="grid g3">
        <AnimatePresence>
          {sorted.map((p, i) => <ProposalCard key={p.id} p={p} i={i} color={dept.color} winner={done && p.rank === 1} />)}
        </AnimatePresence>
        {pending.map((x) => (
          <div key={x.id} className="card proposal" style={{ opacity: .7 }}>
            <div className="row"><Avatar seed={x.avatar_seed} color={dept.color} size={44} maverick={x.is_maverick} />
              <div><b>{x.name}</b><div className="small muted">{x.role_title}</div></div></div>
            <div className="skeleton" style={{ height: 18, width: '70%' }} />
            <div className="skeleton" style={{ height: 60 }} />
            <div className="small muted">{thinkingIds.includes(x.id) ? <>pensando <span className="thinking"><span /><span /><span /></span></> : 'esperando turno…'}</div>
          </div>
        ))}
      </div>

      {done && a.proposals.length > 1 && (
        <div className="grid g2">
          <div className="card">
            <h3>🕸️ Perfil de cada camino</h3>
            <p className="card-sub">Coste y riesgo: más alto = más barato / más seguro.</p>
            <div style={{ height: 260 }}>
              <ResponsiveContainer>
                <RadarChart data={radarData} outerRadius="72%">
                  <PolarGrid stroke="rgba(148,163,255,.2)" />
                  <PolarAngleAxis dataKey="criterio" tick={{ fill: '#c7d2fe', fontSize: 12 }} />
                  <PolarRadiusAxis domain={[0, 10]} tick={false} axisLine={false} />
                  {a.proposals.map((p, i) => (
                    <Radar key={p.id} name={p.agent?.name} dataKey={p.agent?.name || p.id} stroke={PALETTE[i % 5]} fill={PALETTE[i % 5]} fillOpacity={.18} strokeWidth={2} />
                  ))}
                  <Legend /><Tooltip />
                </RadarChart>
              </ResponsiveContainer>
            </div>
          </div>
          <div className="card">
            <h3>📊 Votación</h3>
            <p className="card-sub">Nota media de los compañeros, nota del moderador y nota final.</p>
            <div style={{ height: 260 }}>
              <ResponsiveContainer>
                <BarChart data={barData}>
                  <XAxis dataKey="name" tick={{ fill: '#c7d2fe' }} /><YAxis domain={[0, 10]} />
                  <Tooltip cursor={{ fill: 'rgba(148,163,255,.06)' }} /><Legend />
                  <RBar dataKey="Compañeros" fill="#22d3ee" radius={[6, 6, 0, 0]} />
                  <RBar dataKey="Moderador" fill="#a78bfa" radius={[6, 6, 0, 0]} />
                  <RBar dataKey="Final" fill={dept.color} radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {a.debate.length > 0 && (
        <div className="card">
          <h3>🗣️ El debate</h3>
          <div className="chat mt">
            {a.debate.map((m) => {
              const ag = agents.find((x) => x.id === m.agent_id) || {}
              const pref = a.proposals.find((p) => p.id === m.preferred_proposal_id)
              return (
                <motion.div key={m.id} className="msg" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
                  <Avatar seed={ag.avatar_seed || 'x'} color={dept.color} size={40} maverick={ag.is_maverick} />
                  <div className="bubble">
                    <div className="row wrap" style={{ gap: 8, marginBottom: 6 }}>
                      <b>{ag.name}</b><span className="small faint">ronda {m.round}</span>
                      {pref && <span className="score-pill" style={{ background: 'rgba(74,222,128,.14)', color: '#86efac' }}>prefiere: {pref.agent?.name}</span>}
                    </div>
                    <div>{m.content}</div>
                    {m.scores?.length > 0 && (
                      <div className="row wrap" style={{ gap: 6, marginTop: 8 }}>
                        {m.scores.map((s) => {
                          const tp = a.proposals.find((p) => p.id === s.proposal_id)
                          const col = `hsl(${Math.round(((s.score - 1) / 9) * 120)} 80% 60%)`
                          return <span key={s.proposal_id} className="score-pill" title={s.comment} style={{ border: `1px solid ${col}`, color: col }}>{tp?.agent?.name}: {s.score}/10</span>
                        })}
                      </div>
                    )}
                    {m.self_critique && <div className="small muted" style={{ marginTop: 8 }}>🪞 Autocrítica: {m.self_critique}</div>}
                  </div>
                </motion.div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

function Podium({ proposals, color }) {
  const top = proposals.slice(0, 3)
  const order = top.length === 3 ? [top[1], top[0], top[2]] : top
  const heights = { 1: 150, 2: 110, 3: 80 }
  const medal = { 1: ['🥇', '#fbbf24'], 2: ['🥈', '#cbd5e1'], 3: ['🥉', '#d97706'] }
  return (
    <div className="card">
      <h3>🏆 Clasificación</h3>
      <div className="podium mt">
        {order.map((p, i) => (
          <motion.div key={p.id} className="step" initial={{ opacity: 0, y: 40 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .15 * i, type: 'spring' }}>
            <Avatar seed={p.agent?.avatar_seed} color={color} size={p.rank === 1 ? 60 : 48} maverick={p.agent?.is_maverick} ring={p.rank === 1} />
            <div className="who">{p.agent?.name}<div className="small faint" style={{ fontWeight: 500 }}>{p.title}</div></div>
            <motion.div className="block" initial={{ height: 0 }} animate={{ height: heights[p.rank] || 60 }} transition={{ delay: .3 + .15 * i, duration: .6 }}
              style={{ background: `linear-gradient(180deg, ${medal[p.rank]?.[1] || color}, ${color}55)` }}>
              <span>{medal[p.rank]?.[0]}</span>
              <span style={{ fontSize: 15, color: '#0c1228' }}>{p.final_score?.toFixed(1)}</span>
            </motion.div>
          </motion.div>
        ))}
      </div>
    </div>
  )
}

function ProposalCard({ p, i, color, winner }) {
  const [open, setOpen] = useState(false)
  const ar = ARCHETYPE[p.agent?.archetype] || ARCHETYPE.otro
  return (
    <motion.div className={`card proposal ${winner ? 'winner' : ''}`} layout initial={{ opacity: 0, y: 20, scale: .97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ delay: i * .08 }}>
      {p.rank && <div className="rank-badge" style={{ background: winner ? 'rgba(251,191,36,.2)' : 'rgba(148,163,255,.1)' }}>{['🥇', '🥈', '🥉'][p.rank - 1] || `#${p.rank}`}</div>}
      <div className="row">
        <Avatar seed={p.agent?.avatar_seed} color={color} size={46} maverick={p.agent?.is_maverick} />
        <div className="grow">
          <b>{p.agent?.name}</b>
          <div className="row" style={{ gap: 6, marginTop: 2 }}>
            <span className="tag" style={{ color: ar.color, background: ar.color + '22' }}>{p.agent?.is_maverick ? '⚡ ' : ''}{ar.label}</span>
            <span className="small faint ellipsis">{p.agent?.model}</span>
          </div>
        </div>
      </div>
      <h4>{p.title}</h4>
      <p className="small" style={{ color: '#cdd5f5', lineHeight: 1.55 }}>{p.summary}</p>
      <div className="row" style={{ gap: 14 }}>
        <Ring value={p.confidence / 100} size={48} stroke={5} color={color} />
        <div className="grow small">
          <div className="muted">Confianza del autor</div>
          {p.final_score != null && <div style={{ marginTop: 4 }}><b style={{ fontSize: 18 }}>{p.final_score.toFixed(1)}</b><span className="faint"> / 10 nota final</span></div>}
        </div>
      </div>
      {p.pros?.length > 0 && <ul className="plist list-pros">{p.pros.map((x, k) => <li key={k}>{x}</li>)}</ul>}
      {p.cons?.length > 0 && <ul className="plist list-cons">{p.cons.map((x, k) => <li key={k}>{x}</li>)}</ul>}
      {p.moderator_reason && <div className="small" style={{ padding: 10, borderRadius: 10, background: 'rgba(167,139,250,.1)' }}>⚖️ {p.moderator_reason}</div>}
      <button className="btn sm" onClick={() => setOpen(!open)}>{open ? 'Ocultar detalle' : 'Ver propuesta completa'}</button>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} style={{ overflow: 'hidden' }}>
            <Md>{p.content}</Md>
            {p.risks?.length > 0 && <><div className="label mt">Riesgos</div><ul className="plist list-risk">{p.risks.map((x, k) => <li key={k}>{x}</li>)}</ul></>}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  )
}
