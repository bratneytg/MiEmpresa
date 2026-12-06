export const usd = (v, digits) => {
  const n = Number(v || 0)
  const d = digits ?? (n > 0 && n < 0.01 ? 4 : 2)
  return `${n.toLocaleString('es-ES', { minimumFractionDigits: d, maximumFractionDigits: d })} $`
}

export const num = (v) => Number(v || 0).toLocaleString('es-ES')

export function ago(iso) {
  if (!iso) return ''
  const t = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : iso + 'Z').getTime()
  const s = Math.max(0, (Date.now() - t) / 1000)
  if (s < 60) return 'ahora'
  if (s < 3600) return `hace ${Math.floor(s / 60)} min`
  if (s < 86400) return `hace ${Math.floor(s / 3600)} h`
  return `hace ${Math.floor(s / 86400)} d`
}

export const STATUS = {
  queued: { label: 'En cola', color: '#94a3b8' },
  running: { label: 'Analizando', color: '#22d3ee' },
  done: { label: 'Listo', color: '#4ade80' },
  error: { label: 'Error', color: '#f87171' },
  cancelled: { label: 'Cancelado', color: '#64748b' },
}

export const STAGES = [
  { key: 'enrutado', label: 'Dirección', icon: '🧭' },
  { key: 'propuestas', label: 'Propuestas', icon: '💡' },
  { key: 'debate', label: 'Debate', icon: '🗣️' },
  { key: 'evaluacion', label: 'Evaluación', icon: '⚖️' },
  { key: 'terminado', label: 'Informe', icon: '📜' },
]

export const ARCHETYPE = {
  analista: { label: 'Analista', color: '#38bdf8' },
  estratega: { label: 'Estratega', color: '#a78bfa' },
  disruptivo: { label: 'Disruptivo', color: '#f472b6' },
  otro: { label: 'Especialista', color: '#94a3b8' },
}

export const CRITERIA_LABEL = {
  viabilidad: 'Viabilidad', coste: 'Bajo coste', impacto: 'Impacto', riesgo: 'Bajo riesgo', originalidad: 'Originalidad',
}

export const PRIORITY = { alta: '#f87171', media: '#fbbf24', baja: '#4ade80' }
