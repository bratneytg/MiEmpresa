import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useRef } from 'react'
import { ARCHETYPE } from '../lib/format'
import Avatar from './Avatar'

const KIND = {
  propuesta: ['💡', 'Propuesta', '#fbbf24'],
  critica: ['🔥', 'Crítica', '#f87171'],
  apoyo: ['👍', 'Apoyo', '#4ade80'],
  pregunta: ['❓', 'Pregunta', '#38bdf8'],
  replica: ['↩️', 'Réplica', '#a78bfa'],
  mezcla: ['🧪', 'Propone mezclar', '#f472b6'],
}
const scoreColor = (s) => `hsl(${Math.round(((s - 1) / 9) * 120)} 80% 60%)`

/**
 * La reunión del departamento como un chat: cada agente presenta su camino y luego
 * se responden entre ellos por turnos (a quién contestan, en qué tono y qué nota ponen).
 */
export default function MeetingChat({ dept, analysis: a, agents, thinkingIds = [], running, moderatorLabel }) {
  const endRef = useRef(null)
  const byId = Object.fromEntries(agents.map((x) => [x.id, x]))
  const side = Object.fromEntries(agents.map((x, i) => [x.id, i % 2 === 0 ? 'left' : 'right']))
  const propByAgent = Object.fromEntries(a.proposals.map((p) => [p.agent_id, p]))
  const propById = Object.fromEntries(a.proposals.map((p) => [p.id, p]))
  const rounds = [...new Set(a.debate.map((m) => m.round))]
  const done = a.status === 'done'
  const winner = propById[a.winner_proposal_id]
  const count = a.proposals.length + a.debate.length

  useEffect(() => {
    if (running) endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [count, running])

  const Who = ({ id, size = 38 }) => {
    const ag = byId[id] || {}
    return <Avatar seed={ag.avatar_seed || String(id)} color={dept.color} size={size} maverick={ag.is_maverick} title={ag.name} />
  }

  const Bubble = ({ agentId, kind, children, delay = 0 }) => {
    const ag = byId[agentId] || { name: '¿?' }
    const ar = ARCHETYPE[ag.archetype] || ARCHETYPE.otro
    const k = KIND[kind]
    const right = side[agentId] === 'right'
    return (
      <motion.div className={`mchat-row ${right ? 'right' : ''}`} initial={{ opacity: 0, y: 12, scale: .98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ delay }}>
        <Who id={agentId} />
        <div className="mchat-bubble" style={{ borderColor: ar.color + '55', background: `linear-gradient(135deg, ${ar.color}14, rgba(18,26,54,.85))` }}>
          <div className="mchat-head">
            <b>{ag.name}</b>
            <span className="small faint">{ag.is_maverick ? '⚡ ' : ''}{ag.role_title}</span>
            {k && <span className="tag" style={{ color: k[2], background: k[2] + '1f' }}>{k[0]} {k[1]}</span>}
          </div>
          {children}
        </div>
      </motion.div>
    )
  }

  return (
    <div className="card">
      <div className="row between wrap">
        <h3>🗣️ Reunión de {dept.name}</h3>
        <div className="avatars">{agents.map((x) => <Who key={x.id} id={x.id} size={28} />)}</div>
      </div>
      <div className="mchat">
        <div className="mchat-sys">📋 Empieza la reunión · {agents.map((x) => x.name).join(', ')}</div>

        {a.proposals.map((p, i) => (
          <Bubble key={'p' + p.id} agentId={p.agent_id} kind="propuesta" delay={i * .05}>
            <div>Mi propuesta es <b>«{p.title}»</b>. {p.summary}</div>
            <div className="row wrap" style={{ gap: 6, marginTop: 8 }}>
              <span className="tag" style={{ background: 'rgba(148,163,255,.12)' }}>confianza {p.confidence}%</span>
              {p.pros?.slice(0, 2).map((x, j) => <span key={'+' + j} className="mchat-chip good">＋ {x}</span>)}
              {p.cons?.slice(0, 2).map((x, j) => <span key={'-' + j} className="mchat-chip bad">－ {x}</span>)}
            </div>
          </Bubble>
        ))}

        {rounds.map((r) => (
          <div key={'r' + r} className="stack" style={{ gap: 14 }}>
            <div className="mchat-sys">— Ronda de debate {r} —</div>
            {a.debate.filter((m) => m.round === r).map((m, i) => {
              const to = byId[m.reply_to_agent_id]
              const pref = propById[m.preferred_proposal_id]
              return (
                <Bubble key={m.id} agentId={m.agent_id} kind={m.kind} delay={i * .05}>
                  {to && (
                    <div className="mchat-reply">
                      <Who id={to.id} size={18} /> respondiendo a <b>{to.name}</b>
                      {propByAgent[to.id] && <span className="faint"> · «{propByAgent[to.id].title}»</span>}
                    </div>
                  )}
                  <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
                  {m.scores?.length > 0 && (
                    <div className="mchat-scores">
                      {m.scores.map((s) => {
                        const tp = propById[s.proposal_id]
                        return (
                          <div key={s.proposal_id} className="mchat-score">
                            <span className="score-pill" style={{ border: `1px solid ${scoreColor(s.score)}`, color: scoreColor(s.score) }}>{s.score}/10</span>
                            <span><b>{tp?.agent?.name}</b>{tp && <span className="faint"> «{tp.title}»</span>}{s.comment && <>: {s.comment}</>}</span>
                          </div>
                        )
                      })}
                    </div>
                  )}
                  <div className="row wrap" style={{ gap: 6, marginTop: 8 }}>
                    {m.changed_mind && <span className="mchat-chip" style={{ color: '#fbbf24', borderColor: '#fbbf2466' }}>🔄 Ha cambiado de opinión</span>}
                    {pref && <span className="mchat-chip" style={{ color: '#86efac', borderColor: '#4ade8066' }}>❤️ {pref.agent_id === m.agent_id ? 'Prefiere la suya' : `Prefiere la de ${pref.agent?.name}`}</span>}
                  </div>
                  {m.self_critique && <div className="small muted" style={{ marginTop: 8 }}>🪞 <i>Autocrítica:</i> {m.self_critique}</div>}
                </Bubble>
              )
            })}
          </div>
        ))}

        <AnimatePresence>
          {running && thinkingIds.map((id) => (
            <motion.div key={'t' + id} className={`mchat-row ${side[id] === 'right' ? 'right' : ''}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <Who id={id} />
              <div className="mchat-bubble typing"><span className="small muted">{byId[id]?.name} está escribiendo</span> <span className="thinking"><span /><span /><span /></span></div>
            </motion.div>
          ))}
        </AnimatePresence>

        {done && (a.recommendation || winner) && (
          <motion.div className="mchat-mod" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
            <div className="mchat-head"><b>⚖️ Moderador</b>{moderatorLabel && <span className="small faint">{moderatorLabel}</span>}</div>
            {winner && <div>Gana <b>«{winner.title}»</b> de {winner.agent?.name} con un {winner.final_score?.toFixed(1)}.</div>}
            {a.recommendation && <div className="small" style={{ marginTop: 6, color: '#cdd5f5' }}>{a.recommendation.length > 420 ? a.recommendation.slice(0, 420) + '…' : a.recommendation}</div>}
          </motion.div>
        )}
        {!running && !a.debate.length && a.proposals.length <= 1 && <div className="mchat-sys">Solo hubo una propuesta: no hubo debate.</div>}
        <div ref={endRef} />
      </div>
    </div>
  )
}
