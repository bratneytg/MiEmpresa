import { motion } from 'framer-motion'
import { Compass, FlaskConical, Rocket } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Field, Switch, useToast } from '../components/ui'
import { api } from '../lib/api'
import { useCompany } from '../lib/store'

const IDEAS = [
  ['¿Cuánto cobrar por la suscripción?', '¿Qué precio mensual y anual debería tener la suscripción de la app cuando salga al mercado? ¿Plan gratuito o prueba?'],
  ['Primer lanzamiento', '¿Cómo lanzo la app para conseguir los primeros 500 usuarios sin presupuesto de publicidad?'],
  ['Prioridad de proyectos', 'Tengo varias apps a medias. ¿Cuál debería terminar y lanzar primero y por qué?'],
  ['Seguridad del servidor', '¿Qué riesgos tiene alojar mis apps en mi servidor de casa y qué debería reforzar primero?'],
]

export default function NewChallenge() {
  const nav = useNavigate()
  const toast = useToast()
  const { departments, projects, models } = useCompany()
  const [title, setTitle] = useState('')
  const [prompt, setPrompt] = useState('')
  const [context, setContext] = useState('')
  const [deps, setDeps] = useState([])
  const [projs, setProjs] = useState([])
  const [simulation, setSimulation] = useState(false)
  const [busy, setBusy] = useState(false)
  const hasRealModel = models.some((m) => m.provider !== 'simulacion' && m.active)

  const toggle = (arr, set, id) => set(arr.includes(id) ? arr.filter((x) => x !== id) : [...arr, id])

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    try {
      const c = await api.post('/api/challenges', {
        title: title.trim() || prompt.trim().slice(0, 80), prompt, context,
        project_ids: projs, department_ids: deps, simulation,
      })
      toast('Desafío enviado: el servidor ya está trabajando', 'ok')
      nav(`/desafios/${c.id}`)
    } catch (err) { toast(err.message, 'error') } finally { setBusy(false) }
  }

  return (
    <form onSubmit={submit}>
      <div className="page-head">
        <div><div className="eyebrow">Nuevo desafío</div><h1>¿Qué quieres resolver?</h1>
          <p>Cada departamento implicado te dará 3 caminos distintos, los debatirá y los ordenará.</p></div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'minmax(0, 1.4fr) minmax(0, 1fr)' }} data-split>
        <motion.div className="card stack" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
          <Field label="Título">
            <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Precio de la suscripción de Ganga" maxLength={200} />
          </Field>
          <Field label="El desafío">
            <textarea className="textarea" style={{ minHeight: 150 }} value={prompt} onChange={(e) => setPrompt(e.target.value)}
              placeholder="Describe la decisión o el problema. Cuanto más concreto, mejores propuestas." required minLength={5} />
          </Field>
          <Field label="Contexto (opcional)" hint="Datos que ya tengas: precios de la competencia, número de usuarios, limitaciones…">
            <textarea className="textarea" value={context} onChange={(e) => setContext(e.target.value)} />
          </Field>
          <div>
            <span className="label">Ideas rápidas</span>
            <div className="row wrap">
              {IDEAS.map(([t, p]) => <span key={t} className="chip click" onClick={() => { setTitle(t); setPrompt(p) }}>{t}</span>)}
            </div>
          </div>
        </motion.div>

        <div className="stack">
          <motion.div className="card" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .08 }}>
            <h3><Compass size={18} /> Departamentos</h3>
            <p className="card-sub">Si no eliges, la dirección asigna solo los estrictamente necesarios.</p>
            <div className="row wrap mt">
              <span className={`chip click ${deps.length === 0 ? 'on' : ''}`} onClick={() => setDeps([])}>🧭 Automático</span>
              {departments.filter((d) => d.active).map((d) => (
                <span key={d.id} className={`chip click ${deps.includes(d.id) ? 'on' : ''}`} onClick={() => toggle(deps, setDeps, d.id)}
                  style={deps.includes(d.id) ? { background: d.color + '40', borderColor: d.color } : undefined}>{d.icon} {d.name}</span>
              ))}
            </div>
          </motion.div>
          <motion.div className="card" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .14 }}>
            <h3>📦 Proyectos afectados</h3>
            <div className="row wrap mt">
              {projects.filter((p) => p.active).map((p) => (
                <span key={p.id} className={`chip click ${projs.includes(p.id) ? 'on' : ''}`} onClick={() => toggle(projs, setProjs, p.id)} title={p.has_knowledge ? 'Los agentes leerán su ficha técnica' : 'Sin ficha: conéctalo a GitHub en Proyectos'}>{p.icon} {p.name}{p.has_knowledge ? ' 📚' : ''}</span>
              ))}
            </div>
          </motion.div>
          <motion.div className="card row" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .2 }}>
            <FlaskConical size={22} color="#a78bfa" />
            <div className="grow">
              <b>Modo simulación</b>
              <div className="small muted">Respuestas de prueba, gratis y sin IA, para probar la app.</div>
            </div>
            <Switch on={simulation} onChange={setSimulation} />
          </motion.div>
          {!hasRealModel && !simulation && (
            <div className="small" style={{ color: 'var(--warn)' }}>No hay modelos reales activos. Configúralos en RRHH o usa la simulación.</div>
          )}
          <button className="btn primary big" disabled={busy || prompt.trim().length < 5}>
            <Rocket size={19} /> {busy ? 'Enviando…' : 'Convocar a los agentes'}
          </button>
          <p className="small faint" style={{ textAlign: 'center' }}>Coste orientativo con Haiku + moderador Sonnet: unos céntimos por departamento.</p>
        </div>
      </div>
    </form>
  )
}
