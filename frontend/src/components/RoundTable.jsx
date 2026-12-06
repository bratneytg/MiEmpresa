import { motion } from 'framer-motion'
import Avatar from './Avatar'

const scoreColor = (s) => `hsl(${Math.round(((s - 1) / 9) * 120)} 80% 60%)`

/**
 * Mesa redonda del departamento: los agentes sentados, quién está pensando,
 * y flechas con la nota que cada uno pone a las propuestas de los demás.
 */
export default function RoundTable({ dept, agents, proposals, debate, thinkingIds = [], stage }) {
  const W = 520, H = 300, cx = W / 2, cy = H / 2 + 4, rx = 175, ry = 92
  const seats = agents.map((a, i) => {
    const ang = Math.PI / 2 + (i / agents.length) * Math.PI * 2 + (agents.length === 3 ? Math.PI / 6 : 0) - Math.PI / 6
    return { a, x: cx + Math.cos(ang) * rx, y: cy - Math.sin(ang) * ry }
  })
  const seatOf = Object.fromEntries(seats.map((s) => [s.a.id, s]))
  const propAgent = Object.fromEntries(proposals.map((p) => [p.id, p.agent_id]))
  const arrows = []
  const lastRound = Math.max(0, ...debate.map((m) => m.round))
  for (const m of debate.filter((d) => d.round === lastRound)) {
    for (const s of m.scores || []) {
      const from = seatOf[m.agent_id], to = seatOf[propAgent[s.proposal_id]]
      if (from && to) arrows.push({ from, to, score: s.score, key: `${m.id}-${s.proposal_id}` })
    }
  }

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', height: 'auto', display: 'block' }}>
      <defs>
        <radialGradient id={`tbl${dept.id}`} cx="50%" cy="40%" r="60%">
          <stop offset="0" stopColor={dept.color} stopOpacity=".35" /><stop offset="1" stopColor="#0c1228" stopOpacity=".95" />
        </radialGradient>
        <marker id={`arr${dept.id}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill="#e8ecff" />
        </marker>
      </defs>
      <ellipse cx={cx} cy={cy + 10} rx={rx - 62} ry={ry - 50} fill="#000" opacity=".35" />
      <ellipse cx={cx} cy={cy} rx={rx - 62} ry={ry - 50} fill={`url(#tbl${dept.id})`} stroke={dept.color} strokeOpacity=".6" strokeWidth="2" />
      <text x={cx} y={cy - 4} textAnchor="middle" fontSize="26">{dept.icon}</text>
      <text x={W - 8} y={16} textAnchor="end" fontSize="11" fill="#c7d2fe" fontWeight="700" letterSpacing=".08em">
        {({ propuestas: 'PROPUESTAS', debate: 'DEBATE', evaluacion: 'EVALUACIÓN', terminado: 'CONCLUSIONES' })[stage] || 'REUNIÓN'}
      </text>

      {arrows.map(({ from, to, score, key }, i) => {
        const mx = (from.x + to.x) / 2 + (to.y - from.y) * 0.18
        const my = (from.y + to.y) / 2 - (to.x - from.x) * 0.18
        const dx = to.x - mx, dy = to.y - my, len = Math.hypot(dx, dy) || 1
        const ex = to.x - (dx / len) * 30, ey = to.y - (dy / len) * 30
        const sdx = mx - from.x, sdy = my - from.y, sl = Math.hypot(sdx, sdy) || 1
        const sx = from.x + (sdx / sl) * 30, sy = from.y + (sdy / sl) * 30
        const c = scoreColor(score)
        return (
          <g key={key}>
            <motion.path d={`M${sx} ${sy} Q${mx} ${my} ${ex} ${ey}`} fill="none" stroke={c} strokeWidth="2" markerEnd={`url(#arr${dept.id})`}
              initial={{ pathLength: 0, opacity: 0 }} animate={{ pathLength: 1, opacity: .85 }} transition={{ delay: i * .12, duration: .7 }} />
            <motion.g initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ delay: .4 + i * .12 }} style={{ transformOrigin: `${mx}px ${my}px` }}>
              <circle cx={(sx + 2 * mx + ex) / 4} cy={(sy + 2 * my + ey) / 4} r="11" fill="#0c1228" stroke={c} strokeWidth="1.5" />
              <text x={(sx + 2 * mx + ex) / 4} y={(sy + 2 * my + ey) / 4 + 4} textAnchor="middle" fontSize="11" fontWeight="800" fill={c}>{Math.round(score)}</text>
            </motion.g>
          </g>
        )
      })}

      {seats.map(({ a, x, y }) => {
        const thinking = thinkingIds.includes(a.id)
        const p = proposals.find((pp) => pp.agent_id === a.id)
        return (
          <g key={a.id}>
            {thinking && (
              <circle cx={x} cy={y} r="30" fill="none" stroke={dept.color} strokeWidth="3" strokeDasharray="10 8">
                <animateTransform attributeName="transform" type="rotate" from={`0 ${x} ${y}`} to={`360 ${x} ${y}`} dur="2.4s" repeatCount="indefinite" />
              </circle>
            )}
            {p?.rank === 1 && <text x={x} y={y - 32} textAnchor="middle" fontSize="20">👑</text>}
            <g transform={`translate(${x - 24} ${y - 24})`}>
              <Avatar seed={a.avatar_seed} color={dept.color} size={48} maverick={a.is_maverick} ring={thinking} />
            </g>
            <text x={x} y={y + 40} textAnchor="middle" fontSize="12.5" fontWeight="700" fill="#fff" paintOrder="stroke" stroke="#070b1a" strokeWidth="4">{a.name}</text>
            <text x={x} y={y + 54} textAnchor="middle" fontSize="10.5" fill={thinking ? '#22d3ee' : '#8f9bc7'} paintOrder="stroke" stroke="#070b1a" strokeWidth="3">
              {thinking ? 'pensando…' : p ? (p.final_score != null ? `nota ${p.final_score.toFixed(1)}` : 'ha propuesto') : a.is_maverick ? '⚡ disruptivo' : a.role_title.slice(0, 26)}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
