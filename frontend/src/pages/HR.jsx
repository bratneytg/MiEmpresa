import { motion } from 'framer-motion'
import { Check, Cpu, Inbox, KeyRound, Pencil, Plus, Settings2, ShieldCheck, Trash2, UserPlus, Users, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import Avatar from '../components/Avatar'
import { Empty, Field, Loading, Modal, Switch, useToast } from '../components/ui'
import { api } from '../lib/api'
import { ARCHETYPE, PRIORITY, ago, usd } from '../lib/format'
import { useApi, useCompany } from '../lib/store'

const TABS = [
  ['plantilla', 'Plantilla', Users], ['solicitudes', 'Solicitudes', Inbox], ['modelos', 'Modelos', Cpu],
  ['claves', 'Claves API', KeyRound], ['ajustes', 'Ajustes', Settings2],
]

export default function HR() {
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') || 'plantilla'
  const { pending } = useCompany()
  return (
    <div>
      <div className="page-head">
        <div><div className="eyebrow">Recursos humanos</div><h1>RRHH</h1>
          <p>Controla departamentos, agentes, modelos, claves y las solicitudes entre departamentos.</p></div>
      </div>
      <div className="tabs">
        {TABS.map(([k, l, Icon]) => (
          <button key={k} className={`tab ${tab === k ? 'on' : ''}`} onClick={() => setParams({ tab: k })}>
            <Icon size={16} /> {l} {k === 'solicitudes' && pending > 0 && <span className="nav-badge" style={{ marginLeft: 4 }}>{pending}</span>}
          </button>
        ))}
      </div>
      {tab === 'plantilla' && <Staff focus={Number(params.get('dep')) || null} />}
      {tab === 'solicitudes' && <Requests />}
      {tab === 'modelos' && <Models />}
      {tab === 'claves' && <Keys />}
      {tab === 'ajustes' && <HRSettings />}
    </div>
  )
}

/* ------------------------------------------------------------- plantilla */
function Staff({ focus }) {
  const toast = useToast()
  const { departments, models, reload } = useCompany()
  const { data: keys } = useApi('/api/hr/keys')
  const [editDept, setEditDept] = useState(null)
  const [editAgent, setEditAgent] = useState(null)

  useEffect(() => {
    if (focus) setTimeout(() => document.getElementById(`dep-${focus}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 150)
  }, [focus])

  const modelLabel = (id) => models.find((m) => m.id === id)?.label || 'Modelo por defecto'

  async function quick(agent, patch) {
    try { await api.put(`/api/hr/agents/${agent.id}`, { ...agent, ...patch }); reload() } catch (e) { toast(e.message, 'error') }
  }

  return (
    <div className="stack">
      <div className="row between wrap">
        <p className="muted small">Por defecto, cada departamento tiene 3 agentes: analista, estratega y uno disruptivo ⚡ que rompe las normas.</p>
        <button className="btn primary" onClick={() => setEditDept({ name: '', icon: '🏢', color: '#6366f1', mission: '', active: true, sort_order: departments.length, create_default_agents: true })}>
          <Plus size={17} /> Nuevo departamento
        </button>
      </div>
      {departments.map((d, i) => (
        <motion.div id={`dep-${d.id}`} key={d.id} className="card" initial={{ opacity: 0, y: 10 }} animate={{ opacity: d.active ? 1 : .55, y: 0 }}
          transition={{ delay: i * .04 }} style={focus === d.id ? { borderColor: d.color, boxShadow: `0 0 0 2px ${d.color}55` } : undefined}>
          <div className="row wrap">
            <div className="dept-icon" style={{ background: d.color + '30', border: `1px solid ${d.color}66` }}>{d.icon}</div>
            <div className="grow" style={{ minWidth: 180 }}>
              <h3>{d.name} {!d.active && <span className="tag" style={{ background: 'rgba(148,163,255,.12)' }}>inactivo</span>}</h3>
              <div className="small muted">{d.mission}</div>
            </div>
            <button className="btn sm" onClick={() => setEditAgent({ department_id: d.id, name: '', role_title: '', archetype: 'analista', profile: '', is_maverick: false, temperature: .6, model_id: null, api_key_id: null, active: true, sort_order: d.agents.length })}>
              <UserPlus size={15} /> Contratar
            </button>
            <button className="btn sm icon-btn" onClick={() => setEditDept({ ...d, create_default_agents: false })} title="Editar"><Pencil size={15} /></button>
          </div>
          <div className="grid g3 mt">
            {d.agents.map((a) => {
              const ar = ARCHETYPE[a.archetype] || ARCHETYPE.otro
              return (
                <div key={a.id} className="row" style={{ padding: 12, borderRadius: 14, background: 'rgba(148,163,255,.05)', border: '1px solid var(--line)', opacity: a.active ? 1 : .5, alignItems: 'flex-start' }}>
                  <Avatar seed={a.avatar_seed} color={d.color} size={50} maverick={a.is_maverick} />
                  <div className="grow">
                    <div className="row between"><b>{a.name}</b>
                      <Switch on={a.active} onChange={(v) => quick(a, { active: v })} />
                    </div>
                    <div className="small muted ellipsis">{a.role_title}</div>
                    <div className="row wrap" style={{ gap: 6, marginTop: 6 }}>
                      <span className="tag" style={{ color: ar.color, background: ar.color + '22' }}>{a.is_maverick ? '⚡ ' : ''}{ar.label}</span>
                      <span className="tag" style={{ background: 'rgba(148,163,255,.1)' }}>🌡 {a.temperature}</span>
                    </div>
                    <div className="small faint" style={{ marginTop: 6 }}>🧠 {modelLabel(a.model_id)}{a.api_key_id ? ' · 🔑 propia' : ''}</div>
                    <div className="row" style={{ gap: 6, marginTop: 8 }}>
                      <button className="btn sm" onClick={() => setEditAgent(a)}><Pencil size={13} /> Perfil</button>
                      <button className="btn sm danger icon-btn" title="Despedir" onClick={async () => {
                        if (!window.confirm(`¿Eliminar a ${a.name}?`)) return
                        await api.del(`/api/hr/agents/${a.id}`); reload(); toast(`${a.name} ya no forma parte del equipo`)
                      }}><Trash2 size={13} /></button>
                    </div>
                  </div>
                </div>
              )
            })}
            {d.agents.length === 0 && <div className="muted small">Sin agentes: este departamento no puede analizar nada.</div>}
          </div>
        </motion.div>
      ))}
      <DeptModal value={editDept} onClose={() => setEditDept(null)} onSaved={() => { setEditDept(null); reload() }} />
      <AgentModal value={editAgent} keys={keys || []} onClose={() => setEditAgent(null)} onSaved={() => { setEditAgent(null); reload() }} />
    </div>
  )
}

function DeptModal({ value, onClose, onSaved }) {
  const toast = useToast()
  const [f, setF] = useState(value)
  useEffect(() => setF(value), [value])
  if (!f) return <Modal open={false} />
  const set = (k) => (e) => setF({ ...f, [k]: e?.target ? e.target.value : e })
  async function save() {
    try {
      if (f.id) await api.put(`/api/hr/departments/${f.id}`, f)
      else await api.post('/api/hr/departments', f)
      toast('Departamento guardado', 'ok'); onSaved()
    } catch (e) { toast(e.message, 'error') }
  }
  async function remove() {
    if (!window.confirm(`¿Eliminar ${f.name} y sus agentes?`)) return
    await api.del(`/api/hr/departments/${f.id}`); onSaved()
  }
  return (
    <Modal open={!!value} onClose={onClose} title={f.id ? `Editar ${f.name}` : 'Nuevo departamento'}>
      <div className="stack">
        <div className="row" style={{ alignItems: 'flex-end' }}>
          <Field label="Icono"><input className="input" style={{ width: 70, textAlign: 'center', fontSize: 22 }} value={f.icon} onChange={set('icon')} /></Field>
          <Field label="Color"><input type="color" className="input" style={{ width: 70, height: 46, padding: 4 }} value={f.color} onChange={set('color')} /></Field>
          <div className="grow"><Field label="Nombre"><input className="input" value={f.name} onChange={set('name')} /></Field></div>
        </div>
        <Field label="Misión" hint="De qué se ocupa: la dirección la usa para decidir a quién convocar.">
          <textarea className="textarea" value={f.mission} onChange={set('mission')} />
        </Field>
        <div className="row"><Switch on={f.active} onChange={set('active')} /> Activo</div>
        {!f.id && <div className="row"><Switch on={f.create_default_agents} onChange={set('create_default_agents')} /> Crear los 3 agentes por defecto (con uno disruptivo)</div>}
        <div className="row between mt">
          {f.id ? <button className="btn danger" onClick={remove}><Trash2 size={15} /> Eliminar</button> : <span />}
          <div className="row"><button className="btn" onClick={onClose}>Cancelar</button><button className="btn primary" onClick={save}>Guardar</button></div>
        </div>
      </div>
    </Modal>
  )
}

function AgentModal({ value, keys, onClose, onSaved }) {
  const toast = useToast()
  const { departments, models } = useCompany()
  const { data: archetypes } = useApi('/api/hr/archetypes')
  const [f, setF] = useState(value)
  useEffect(() => setF(value), [value])
  if (!f) return <Modal open={false} />
  const set = (k) => (e) => setF({ ...f, [k]: e?.target ? e.target.value : e })
  const dept = departments.find((d) => d.id === Number(f.department_id))
  async function save() {
    const body = { ...f, department_id: Number(f.department_id), temperature: Number(f.temperature),
      model_id: f.model_id ? Number(f.model_id) : null, api_key_id: f.api_key_id ? Number(f.api_key_id) : null }
    try {
      if (f.id) await api.put(`/api/hr/agents/${f.id}`, body)
      else await api.post('/api/hr/agents', body)
      toast('Agente guardado', 'ok'); onSaved()
    } catch (e) { toast(e.message, 'error') }
  }
  return (
    <Modal open={!!value} onClose={onClose} title={f.id ? `Perfil de ${f.name}` : 'Contratar agente'} width={720}>
      <div className="stack">
        <div className="row">
          <Avatar seed={f.avatar_seed || f.name || 'nuevo'} color={dept?.color} size={64} maverick={f.is_maverick} />
          <div className="grid g2 grow">
            <Field label="Nombre"><input className="input" value={f.name} onChange={set('name')} /></Field>
            <Field label="Cargo"><input className="input" value={f.role_title} onChange={set('role_title')} /></Field>
          </div>
        </div>
        <div className="grid g2">
          <Field label="Departamento">
            <select className="select" value={f.department_id} onChange={set('department_id')}>
              {departments.map((d) => <option key={d.id} value={d.id}>{d.icon} {d.name}</option>)}
            </select>
          </Field>
          <Field label="Arquetipo">
            <select className="select" value={f.archetype} onChange={(e) => setF({ ...f, archetype: e.target.value, is_maverick: e.target.value === 'disruptivo' ? true : f.is_maverick })}>
              {Object.entries(ARCHETYPE).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
            </select>
          </Field>
          <Field label="Modelo">
            <select className="select" value={f.model_id || ''} onChange={set('model_id')}>
              <option value="">Por defecto (Ajustes de RRHH)</option>
              {models.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
            </select>
          </Field>
          <Field label="Clave API" hint="Si no eliges, usa la clave del modelo o la primera de su proveedor.">
            <select className="select" value={f.api_key_id || ''} onChange={set('api_key_id')}>
              <option value="">Automática</option>
              {keys.map((k) => <option key={k.id} value={k.id}>{k.name} ({k.masked})</option>)}
            </select>
          </Field>
        </div>
        <Field label={`Creatividad (temperatura): ${Number(f.temperature).toFixed(1)}`} hint="0 = preciso y conservador · 1 = creativo e imprevisible">
          <input type="range" min="0" max="1" step="0.1" value={f.temperature} onChange={set('temperature')} />
        </Field>
        <div className="row"><Switch on={f.is_maverick} onChange={set('is_maverick')} /> <span>⚡ Agente disruptivo (no sigue normas establecidas)</span></div>
        <Field label="Perfil e instrucciones">
          <textarea className="textarea" style={{ minHeight: 150 }} value={f.profile} onChange={set('profile')} />
        </Field>
        <div className="row wrap">
          <span className="small muted">Plantillas:</span>
          {(archetypes || []).map((a) => <span key={a.key} className="chip click" onClick={() => setF({ ...f, profile: a.text })}>{ARCHETYPE[a.key]?.label || a.key}</span>)}
        </div>
        <div className="row mt" style={{ justifyContent: 'flex-end' }}>
          <button className="btn" onClick={onClose}>Cancelar</button>
          <button className="btn primary" onClick={save} disabled={!f.name}>Guardar</button>
        </div>
      </div>
    </Modal>
  )
}

/* ----------------------------------------------------------- solicitudes */
function Requests() {
  const toast = useToast()
  const { deptById, reload: reloadCompany } = useCompany()
  const [status, setStatus] = useState('pendiente')
  const { data, reload } = useApi(`/api/hr/requests${status ? `?status=${status}` : ''}`)
  const [approving, setApproving] = useState(null)
  const [note, setNote] = useState('')
  const [sim, setSim] = useState(false)

  async function approve() {
    try {
      const r = await api.post(`/api/hr/requests/${approving.id}/approve`, { extra_context: note, simulation: sim })
      toast('Aprobada: el departamento ya está trabajando', 'ok')
      setApproving(null); setNote(''); reload(); reloadCompany()
      window.location.hash = `#/desafios/${r.challenge.id}`
    } catch (e) { toast(e.message, 'error') }
  }
  async function reject(r) {
    try { await api.post(`/api/hr/requests/${r.id}/reject`); toast('Rechazada'); reload(); reloadCompany() } catch (e) { toast(e.message, 'error') }
  }

  return (
    <div className="stack">
      <div className="row wrap">
        {[['pendiente', 'Pendientes'], ['aprobada', 'Aprobadas'], ['rechazada', 'Rechazadas'], ['', 'Todas']].map(([k, l]) =>
          <span key={k} className={`chip click ${status === k ? 'on' : ''}`} onClick={() => setStatus(k)}>{l}</span>)}
      </div>
      {!data ? <Loading /> : data.length === 0 ? (
        <Empty emoji="📭" title="Bandeja vacía">Cuando un departamento necesite la opinión de otro, la solicitud aparecerá aquí.</Empty>
      ) : data.map((r, i) => {
        const from = deptById[r.from_department_id], to = deptById[r.to_department_id]
        return (
          <motion.div key={r.id} className="card request-card" style={{ borderLeftColor: PRIORITY[r.priority] }}
            initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * .04 }}>
            <div className="row wrap" style={{ gap: 14 }}>
              <div className="row" style={{ gap: 8 }}>
                <div className="dept-icon" style={{ background: (from?.color || '#888') + '30' }}>{from?.icon}</div>
                <svg width="56" height="20"><line x1="2" y1="10" x2="46" y2="10" stroke="#8f9bc7" strokeWidth="2" className="flow" /><path d="M44 4 L54 10 L44 16 Z" fill="#8f9bc7" /></svg>
                <div className="dept-icon" style={{ background: (to?.color || '#888') + '30' }}>{to?.icon}</div>
              </div>
              <div className="grow" style={{ minWidth: 200 }}>
                <b>{from?.name} → {to?.name}</b>
                <div className="small muted">Desafío: <Link to={`/desafios/${r.challenge_id}`} style={{ textDecoration: 'underline' }}>{r.challenge_title}</Link> · {ago(r.created_at)}</div>
              </div>
              <span className="tag" style={{ color: PRIORITY[r.priority], background: PRIORITY[r.priority] + '22' }}>prioridad {r.priority}</span>
            </div>
            <div className="mt" style={{ whiteSpace: 'pre-wrap', lineHeight: 1.55 }}>{r.question}</div>
            {r.reason && <div className="small muted mt" style={{ whiteSpace: 'pre-wrap' }}>💬 {r.reason}</div>}
            {r.status === 'pendiente' ? (
              <div className="row mt" style={{ justifyContent: 'flex-end' }}>
                <button className="btn danger sm" onClick={() => reject(r)}><X size={15} /> Rechazar</button>
                <button className="btn good sm" onClick={() => setApproving(r)}><Check size={15} /> Consultar a {to?.name}</button>
              </div>
            ) : (
              <div className="row mt small muted">
                {r.status === 'aprobada' ? '✅ Aprobada' : '❌ Rechazada'} {ago(r.resolved_at)}
                {r.resulting_challenge_id && <Link className="btn sm" to={`/desafios/${r.resulting_challenge_id}`}>Ver consulta</Link>}
              </div>
            )}
          </motion.div>
        )
      })}
      <Modal open={!!approving} onClose={() => setApproving(null)} title="Aprobar consulta">
        <div className="stack">
          <p className="muted">Se creará un desafío solo para <b>{deptById[approving?.to_department_id]?.name}</b> con la pregunta y un resumen de lo que dijo el otro departamento.</p>
          <Field label="Nota para el departamento (opcional)"><textarea className="textarea" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
          <div className="row"><Switch on={sim} onChange={setSim} /> Modo simulación</div>
          <div className="row" style={{ justifyContent: 'flex-end' }}>
            <button className="btn" onClick={() => setApproving(null)}>Cancelar</button>
            <button className="btn primary" onClick={approve}>Aprobar y lanzar</button>
          </div>
        </div>
      </Modal>
    </div>
  )
}

/* ---------------------------------------------------------------- modelos */
const PROVIDER_LABEL = { anthropic: 'Anthropic (Claude)', openai_compatible: 'Compatible con OpenAI', simulacion: 'Simulación' }

function Models() {
  const toast = useToast()
  const { models, departments, reload } = useCompany()
  const { data: keys } = useApi('/api/hr/keys')
  const [edit, setEdit] = useState(null)
  const usage = (id) => departments.reduce((n, d) => n + d.agents.filter((a) => a.model_id === id).length, 0)

  async function save() {
    const body = { ...edit, price_in: Number(edit.price_in), price_out: Number(edit.price_out), max_tokens: Number(edit.max_tokens),
      default_key_id: edit.default_key_id ? Number(edit.default_key_id) : null }
    try {
      if (edit.id) await api.put(`/api/hr/models/${edit.id}`, body)
      else await api.post('/api/hr/models', body)
      setEdit(null); reload(); toast('Modelo guardado', 'ok')
    } catch (e) { toast(e.message, 'error') }
  }
  async function applyAll(m) {
    if (!window.confirm(`¿Asignar ${m.label} a todos los agentes?`)) return
    const r = await api.post(`/api/hr/apply-model-to-all?model_id=${m.id}`); reload(); toast(`${r.updated} agentes actualizados`, 'ok')
  }
  const set = (k) => (e) => setEdit({ ...edit, [k]: e?.target ? e.target.value : e })

  return (
    <div className="stack">
      <div className="row between wrap">
        <p className="muted small">Precios en dólares por millón de tokens. Se usan para calcular el gasto de cada análisis.</p>
        <button className="btn primary" onClick={() => setEdit({ label: '', provider: 'anthropic', model_name: '', base_url: '', price_in: 0, price_out: 0, max_tokens: 1800, default_key_id: null, active: true })}>
          <Plus size={17} /> Añadir modelo
        </button>
      </div>
      <div className="grid g3">
        {models.map((m) => (
          <div key={m.id} className="card" style={{ opacity: m.active ? 1 : .55 }}>
            <div className="row between"><h3>🧠 {m.label}</h3><button className="btn sm icon-btn" onClick={() => setEdit(m)}><Pencil size={14} /></button></div>
            <div className="small muted" style={{ marginTop: 4 }}>{PROVIDER_LABEL[m.provider]} · <code>{m.model_name}</code></div>
            <div className="row mt" style={{ gap: 18 }}>
              <div><div className="small faint">Entrada</div><b>{usd(m.price_in)}</b></div>
              <div><div className="small faint">Salida</div><b>{usd(m.price_out)}</b></div>
              <div><div className="small faint">Agentes</div><b>{usage(m.id)}</b></div>
            </div>
            <button className="btn sm mt" onClick={() => applyAll(m)}>Asignar a todos los agentes</button>
          </div>
        ))}
      </div>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? 'Editar modelo' : 'Nuevo modelo'}>
        {edit && (
          <div className="stack">
            <div className="grid g2">
              <Field label="Nombre visible"><input className="input" value={edit.label} onChange={set('label')} /></Field>
              <Field label="Proveedor">
                <select className="select" value={edit.provider} onChange={set('provider')}>
                  {Object.entries(PROVIDER_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </Field>
              <Field label="ID del modelo"><input className="input" value={edit.model_name} onChange={set('model_name')} placeholder="claude-haiku-5-5" /></Field>
              <Field label="Máx. tokens de respuesta"><input className="input" type="number" value={edit.max_tokens} onChange={set('max_tokens')} /></Field>
              <Field label="$ / millón (entrada)"><input className="input" type="number" step="0.01" value={edit.price_in} onChange={set('price_in')} /></Field>
              <Field label="$ / millón (salida)"><input className="input" type="number" step="0.01" value={edit.price_out} onChange={set('price_out')} /></Field>
            </div>
            {edit.provider === 'openai_compatible' && (
              <Field label="URL base" hint="OpenAI, DeepSeek, Groq, OpenRouter, Ollama local…">
                <input className="input" value={edit.base_url} onChange={set('base_url')} placeholder="https://api.openai.com/v1" />
              </Field>
            )}
            <Field label="Clave por defecto">
              <select className="select" value={edit.default_key_id || ''} onChange={set('default_key_id')}>
                <option value="">Automática (primera del proveedor)</option>
                {(keys || []).map((k) => <option key={k.id} value={k.id}>{k.name} ({k.masked})</option>)}
              </select>
            </Field>
            <div className="row"><Switch on={edit.active} onChange={set('active')} /> Activo</div>
            <div className="row between mt">
              {edit.id ? <button className="btn danger" onClick={async () => {
                try { await api.del(`/api/hr/models/${edit.id}`); setEdit(null); reload() } catch (e) { toast(e.message, 'error') }
              }}><Trash2 size={15} /> Eliminar</button> : <span />}
              <div className="row"><button className="btn" onClick={() => setEdit(null)}>Cancelar</button><button className="btn primary" onClick={save}>Guardar</button></div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}

/* ------------------------------------------------------------------ claves */
function Keys() {
  const toast = useToast()
  const { data, reload } = useApi('/api/hr/keys')
  const [f, setF] = useState({ name: '', provider: 'anthropic', value: '' })
  const [testing, setTesting] = useState(null)

  async function add(e) {
    e.preventDefault()
    try { await api.post('/api/hr/keys', f); setF({ name: '', provider: 'anthropic', value: '' }); reload(); toast('Clave guardada cifrada', 'ok') }
    catch (err) { toast(err.message, 'error') }
  }
  async function test(k) {
    setTesting(k.id)
    try {
      const base = k.provider === 'anthropic' ? '' : window.prompt('URL base del proveedor (https://…/v1)') || ''
      const r = await api.post(`/api/hr/keys/${k.id}/test?base_url=${encodeURIComponent(base)}`)
      toast(r.ok ? `✅ ${r.detail}` : `❌ ${r.detail}`, r.ok ? 'ok' : 'error')
    } catch (e) { toast(e.message, 'error') } finally { setTesting(null) }
  }

  return (
    <div className="grid" style={{ gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1.2fr)' }} data-split>
      <form className="card stack" onSubmit={add}>
        <h3><ShieldCheck size={18} color="#4ade80" /> Añadir clave</h3>
        <p className="card-sub">Se guarda cifrada en el servidor. Nunca se vuelve a mostrar y los agentes no tienen acceso a esta sección.</p>
        <Field label="Nombre"><input className="input" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Anthropic principal" /></Field>
        <Field label="Proveedor">
          <select className="select" value={f.provider} onChange={(e) => setF({ ...f, provider: e.target.value })}>
            <option value="anthropic">Anthropic (Claude)</option><option value="openai_compatible">Compatible con OpenAI</option>
          </select>
        </Field>
        <Field label="Clave"><input className="input" type="password" autoComplete="off" value={f.value} onChange={(e) => setF({ ...f, value: e.target.value })} placeholder="sk-ant-…" /></Field>
        <button className="btn primary" disabled={!f.name || f.value.length < 8}><KeyRound size={16} /> Guardar en la bóveda</button>
      </form>
      <div className="card">
        <h3>🔐 Bóveda</h3>
        {!data ? <Loading /> : data.length === 0 ? <Empty emoji="🗝️" title="Sin claves">Añade una clave de Anthropic para que los agentes piensen de verdad.</Empty> : (
          <div className="stack mt">
            {data.map((k) => (
              <div key={k.id} className="row" style={{ padding: 12, borderRadius: 12, background: 'rgba(148,163,255,.05)' }}>
                <KeyRound size={20} color="#fbbf24" />
                <div className="grow">
                  <b>{k.name}</b>
                  <div className="small muted">{k.provider === 'anthropic' ? 'Anthropic' : 'Compatible con OpenAI'} · <code>{k.masked}</code> · {k.agents} agente(s) asignados</div>
                </div>
                <button className="btn sm" onClick={() => test(k)} disabled={testing === k.id}>{testing === k.id ? 'Probando…' : 'Probar'}</button>
                <button className="btn sm danger icon-btn" onClick={async () => {
                  if (!window.confirm(`¿Borrar la clave ${k.name}?`)) return
                  await api.del(`/api/hr/keys/${k.id}`); reload()
                }}><Trash2 size={14} /></button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ ajustes */
function HRSettings() {
  const toast = useToast()
  const { models } = useCompany()
  const { data, setData } = useApi('/api/hr/settings')
  if (!data) return <Loading />
  const set = (k, num) => (e) => setData({ ...data, [k]: num ? (e.target.value === '' ? null : Number(e.target.value)) : e.target.value })
  async function save() {
    try { setData(await api.put('/api/hr/settings', data)); toast('Ajustes guardados', 'ok') } catch (e) { toast(e.message, 'error') }
  }
  const ModelSel = ({ k, label, hint }) => (
    <Field label={label} hint={hint}>
      <select className="select" value={data[k] ?? ''} onChange={set(k, true)}>
        <option value="">—</option>
        {models.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
      </select>
    </Field>
  )
  return (
    <div className="card stack">
      <div className="grid g3">
        <ModelSel k="router_model_id" label="🧭 Dirección (elige departamentos)" hint="Tarea sencilla: el modelo más barato basta." />
        <ModelSel k="moderator_model_id" label="⚖️ Moderador (evalúa y ordena)" hint="Un modelo algo mejor da evaluaciones más finas." />
        <ModelSel k="default_agent_model_id" label="👥 Modelo por defecto de agentes" />
      </div>
      <div className="grid g3">
        <Field label={`Rondas de debate: ${data.debate_rounds}`} hint="0 = sin debate (más barato) · 2-3 = más profundo">
          <input type="range" min="0" max="3" value={data.debate_rounds} onChange={set('debate_rounds', true)} />
        </Field>
        <Field label={`Máx. departamentos por desafío: ${data.max_departments}`} hint="La dirección usa el mínimo necesario.">
          <input type="range" min="1" max="5" value={data.max_departments} onChange={set('max_departments', true)} />
        </Field>
        <Field label="Presupuesto mensual (USD)" hint="Si se alcanza, no se lanzan más análisis. 0 = sin límite.">
          <input className="input" type="number" min="0" step="0.5" value={data.monthly_budget_usd} onChange={set('monthly_budget_usd', true)} />
        </Field>
      </div>
      <Field label="Idioma de las respuestas"><input className="input" value={data.language} onChange={set('language')} /></Field>
      <Field label="Contexto de la empresa" hint="Todos los agentes lo leen antes de cada desafío.">
        <textarea className="textarea" style={{ minHeight: 130 }} value={data.company_context} onChange={set('company_context')} />
      </Field>
      <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn primary" onClick={save}>Guardar ajustes</button></div>
    </div>
  )
}
