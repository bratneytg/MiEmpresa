import { useState } from 'react'
import {
  Area, AreaChart, Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Empty, Loading } from '../components/ui'
import { num, usd } from '../lib/format'
import { useApi } from '../lib/store'

const STAGE_NAME = { enrutado: 'Dirección', propuesta: 'Propuestas', debate: 'Debate', moderacion: 'Moderación' }
const COLORS = ['#8b5cf6', '#22d3ee', '#f472b6', '#fbbf24', '#4ade80', '#f97316']

export default function Costs() {
  const [days, setDays] = useState(30)
  const { data } = useApi(`/api/stats/costs?days=${days}`)
  if (!data) return <Loading />
  const total = data.by_model.reduce((s, m) => s + m.cost, 0)
  const tokens = data.by_model.reduce((s, m) => s + m.tokens_in + m.tokens_out, 0)

  return (
    <div>
      <div className="page-head">
        <div><div className="eyebrow">Contabilidad</div><h1>Costes de API</h1><p>Lo único que pagas: el consumo de los modelos.</p></div>
        <div className="row">{[7, 30, 90].map((d) => <span key={d} className={`chip click ${days === d ? 'on' : ''}`} onClick={() => setDays(d)}>{d} días</span>)}</div>
      </div>
      <div className="grid g3">
        <div className="card kpi"><div className="kpi-glow" style={{ background: '#8b5cf6' }} /><div className="kpi-label">Gasto del periodo</div><div className="kpi-val">{usd(total)}</div></div>
        <div className="card kpi"><div className="kpi-glow" style={{ background: '#22d3ee' }} /><div className="kpi-label">Tokens</div><div className="kpi-val">{num(tokens)}</div></div>
        <div className="card kpi"><div className="kpi-glow" style={{ background: '#f472b6' }} /><div className="kpi-label">Llamadas</div><div className="kpi-val">{num(data.by_stage.reduce((s, x) => s + x.calls, 0))}</div></div>
      </div>
      {total === 0 && <div className="card mt"><Empty emoji="🪙" title="Todavía sin gasto">Los análisis en modo simulación no cuestan nada.</Empty></div>}
      <div className="card mt">
        <h3>📈 Gasto diario</h3>
        <div style={{ height: 260, marginTop: 10 }}>
          <ResponsiveContainer>
            <AreaChart data={data.series}>
              <defs><linearGradient id="cg2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#22d3ee" stopOpacity=".6" /><stop offset="1" stopColor="#22d3ee" stopOpacity="0" /></linearGradient></defs>
              <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} minTickGap={20} />
              <YAxis tickFormatter={(v) => `${v.toFixed(2)}$`} width={56} />
              <Tooltip formatter={(v) => usd(v, 4)} />
              <Area type="monotone" dataKey="cost" name="Coste" stroke="#22d3ee" strokeWidth={2} fill="url(#cg2)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
      <div className="grid g3 mt">
        <div className="card">
          <h3>🏢 Por departamento</h3>
          <div style={{ height: 240 }}>
            <ResponsiveContainer>
              <PieChart>
                <Pie data={data.by_department} dataKey="cost" nameKey="name" innerRadius={55} outerRadius={90} paddingAngle={3}>
                  {data.by_department.map((d) => <Cell key={d.name} fill={d.color} stroke="none" />)}
                </Pie>
                <Tooltip formatter={(v) => usd(v, 4)} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="stack small" style={{ gap: 6 }}>
            {data.by_department.map((d) => <div key={d.name} className="row between"><span className="row"><span style={{ width: 10, height: 10, borderRadius: 3, background: d.color }} />{d.name}</span><b>{usd(d.cost, 4)}</b></div>)}
          </div>
        </div>
        <div className="card">
          <h3>🧠 Por modelo</h3>
          <div style={{ height: 240 }}>
            <ResponsiveContainer>
              <BarChart data={data.by_model} layout="vertical">
                <XAxis type="number" hide /><YAxis type="category" dataKey="model" width={110} />
                <Tooltip formatter={(v) => usd(v, 4)} cursor={{ fill: 'rgba(148,163,255,.06)' }} />
                <Bar dataKey="cost" name="Coste" radius={[0, 8, 8, 0]}>{data.by_model.map((m, i) => <Cell key={m.model} fill={COLORS[i % 6]} />)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <h3>⚙️ Por etapa</h3>
          <div style={{ height: 240 }}>
            <ResponsiveContainer>
              <PieChart>
                <Pie data={data.by_stage.map((s) => ({ ...s, name: STAGE_NAME[s.stage] || s.stage }))} dataKey="cost" nameKey="name" outerRadius={90}>
                  {data.by_stage.map((s, i) => <Cell key={s.stage} fill={COLORS[i % 6]} stroke="none" />)}
                </Pie>
                <Tooltip formatter={(v) => usd(v, 4)} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <p className="small faint">Consejo: el debate y la moderación son lo más caro. Bájalos en RRHH → Ajustes si quieres ahorrar.</p>
        </div>
      </div>
    </div>
  )
}
