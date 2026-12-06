import { motion } from 'framer-motion'
import { useNavigate } from 'react-router-dom'
import Avatar from './Avatar'

/** Organigrama radial: tú en el centro, departamentos alrededor y sus agentes orbitando. */
export default function OrgChart({ departments }) {
  const nav = useNavigate()
  const W = 760, H = 600, cx = W / 2, cy = H / 2
  const R = 205
  const n = departments.length || 1

  return (
    <svg className="orgchart" viewBox={`0 0 ${W} ${H}`}>
      <defs>
        <radialGradient id="core" cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor="#8b5cf6" stopOpacity=".9" />
          <stop offset="1" stopColor="#06b6d4" stopOpacity=".35" />
        </radialGradient>
        <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="6" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      <circle cx={cx} cy={cy} r={R} fill="none" stroke="rgba(148,163,255,.12)" strokeDasharray="3 7" />
      <circle cx={cx} cy={cy} r={R + 62} fill="none" stroke="rgba(148,163,255,.06)" />

      {departments.map((d, i) => {
        const ang = (i / n) * Math.PI * 2 - Math.PI / 2
        const x = cx + Math.cos(ang) * R, y = cy + Math.sin(ang) * R
        return (
          <line key={'l' + d.id} x1={cx} y1={cy} x2={x} y2={y} stroke={d.color}
            strokeOpacity={d.busy ? 0.9 : 0.25} strokeWidth={d.busy ? 2.5 : 1.5} className={d.busy ? 'flow' : ''} />
        )
      })}

      {/* núcleo */}
      <g filter="url(#glow)">
        <circle cx={cx} cy={cy} r="56" fill="url(#core)" />
      </g>
      <circle cx={cx} cy={cy} r="56" fill="none" stroke="#fff" strokeOpacity=".35" />
      <text x={cx} y={cy - 6} textAnchor="middle" fontSize="28">👑</text>
      <text x={cx} y={cy + 20} textAnchor="middle" fontSize="13" fontWeight="700" fill="#fff">Dirección</text>
      <text x={cx} y={cy + 36} textAnchor="middle" fontSize="10.5" fill="#c7d2fe">tú decides</text>

      {departments.map((d, i) => {
        const ang = (i / n) * Math.PI * 2 - Math.PI / 2
        const x = cx + Math.cos(ang) * R, y = cy + Math.sin(ang) * R
        const agents = d.agents.filter((a) => a.active)
        return (
          <motion.g key={d.id} className="node" onClick={() => nav(`/rrhh?dep=${d.id}`)}
            initial={{ opacity: 0, scale: .6 }} animate={{ opacity: d.active ? 1 : .35, scale: 1 }}
            transition={{ delay: i * 0.05, type: 'spring', stiffness: 160, damping: 16 }}
            style={{ transformOrigin: `${x}px ${y}px` }}>
            {agents.map((a, j) => {
              const k = agents.length
              const aa = ang + ((j - (k - 1) / 2) * 0.42)
              const ax = cx + Math.cos(aa) * (R + 62), ay = cy + Math.sin(aa) * (R + 62)
              return (
                <g key={a.id}>
                  <line x1={x} y1={y} x2={ax} y2={ay} stroke={d.color} strokeOpacity=".35" />
                  <g transform={`translate(${ax - 15} ${ay - 15})`}>
                    <Avatar seed={a.avatar_seed} color={d.color} size={30} maverick={a.is_maverick} title={`${a.name} · ${a.role_title}`} />
                  </g>
                </g>
              )
            })}
            {d.busy && (
              <circle cx={x} cy={y} r="36" fill={d.color} opacity=".3">
                <animate attributeName="r" values="34;48;34" dur="1.6s" repeatCount="indefinite" />
                <animate attributeName="opacity" values=".45;0;.45" dur="1.6s" repeatCount="indefinite" />
              </circle>
            )}
            <circle cx={x} cy={y} r="33" fill="#0c1228" />
            <circle className="ring" cx={x} cy={y} r="33" fill={d.color} fillOpacity=".18" stroke={d.color} strokeWidth="2" />
            <text x={x} y={y + 8} textAnchor="middle" fontSize="24">{d.icon}</text>
            <text x={Math.abs(Math.cos(ang)) > 0.55 ? x : x - Math.cos(ang) * 54} y={Math.abs(Math.cos(ang)) > 0.55 ? y + 50 : y - Math.sin(ang) * 54 + 4} textAnchor="middle" fontSize="12" fontWeight="700"
              fill="#e8ecff" paintOrder="stroke" stroke="#070b1a" strokeWidth="4">{d.name}</text>
            {d.analyses > 0 && (
              <g>
                <circle cx={x + 25} cy={y - 24} r="10" fill={d.color} />
                <text x={x + 25} y={y - 20} textAnchor="middle" fontSize="10" fontWeight="800" fill="#0c1228">{d.analyses}</text>
              </g>
            )}
          </motion.g>
        )
      })}
    </svg>
  )
}
