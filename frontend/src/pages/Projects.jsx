import { motion } from 'framer-motion'
import { BookOpen, ExternalLink, FolderOpen, GitBranch as Github, Pencil, Plus, RefreshCw, Sparkles, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Empty, Field, Loading, Md, Modal, Switch, useToast } from '../components/ui'
import { api } from '../lib/api'
import { ago, usd } from '../lib/format'
import { useCompany } from '../lib/store'

const STAGES = ['idea', 'desarrollo', 'beta', 'lanzado', 'pausado']
const STAGE_COLOR = { idea: '#94a3b8', desarrollo: '#22d3ee', beta: '#a78bfa', lanzado: '#4ade80', pausado: '#64748b' }
const SYNC = {
  nunca: ['Sin analizar', '#64748b'], cola: ['En cola', '#94a3b8'], analizando: ['Leyendo el código…', '#22d3ee'],
  listo: ['Ficha lista', '#4ade80'], error: ['Error', '#f87171'],
}

export default function Projects() {
  const toast = useToast()
  const nav = useNavigate()
  const { projects, reload } = useCompany()
  const [edit, setEdit] = useState(null)
  const [importing, setImporting] = useState(false)
  const [ficha, setFicha] = useState(null)
  const set = (k) => (e) => setEdit({ ...edit, [k]: e?.target ? e.target.value : e })
  const busy = projects.some((p) => ['cola', 'analizando'].includes(p.sync_status))

  useEffect(() => {
    if (!busy) return
    const t = setInterval(reload, 3000)
    return () => clearInterval(t)
  }, [busy, reload])

  async function save() {
    try {
      if (edit.id) await api.put(`/api/projects/${edit.id}`, edit)
      else await api.post('/api/projects', edit)
      setEdit(null); reload(); toast('Proyecto guardado', 'ok')
    } catch (e) { toast(e.message, 'error') }
  }
  async function sync(p) {
    try { await api.post(`/api/projects/${p.id}/sync`); reload(); toast(`Analizando ${p.name} en el servidor…`) } catch (e) { toast(e.message, 'error') }
  }

  return (
    <div>
      <div className="page-head">
        <div><div className="eyebrow">Cartera</div><h1>Proyectos</h1>
          <p>Conecta cada app con su repositorio: el servidor lee el código (solo lectura) y prepara una ficha que los agentes usan en los desafíos.</p></div>
        <div className="row">
          <button className="btn" onClick={() => setImporting(true)}><Github size={17} /> Importar de GitHub</button>
          <button className="btn primary" onClick={() => setEdit({ name: '', description: '', repo_url: '', repo_full_name: '', local_path: '', stage: 'desarrollo', color: '#22d3ee', icon: '📦', active: true, auto_sync: true })}><Plus size={17} /> Añadir</button>
        </div>
      </div>

      <div className="grid g3">
        {projects.map((p, i) => {
          const st = SYNC[p.sync_status] || SYNC.nunca
          return (
            <motion.div key={p.id} className="card dept-card" initial={{ opacity: 0, y: 12 }} animate={{ opacity: p.active ? 1 : .5, y: 0 }} transition={{ delay: i * .04 }}>
              <div className="dept-glow" style={{ background: `radial-gradient(circle at 100% 0, ${p.color}, transparent 70%)` }} />
              <div className="row">
                <div className="dept-icon" style={{ background: p.color + '30', border: `1px solid ${p.color}66` }}>{p.icon}</div>
                <div className="grow"><h3>{p.name}</h3>
                  <span className="tag" style={{ color: STAGE_COLOR[p.stage], background: (STAGE_COLOR[p.stage] || '#888') + '22' }}>{p.stage}</span></div>
                <button className="btn sm icon-btn" onClick={() => setEdit(p)}><Pencil size={14} /></button>
              </div>
              <p className="small muted mt" style={{ minHeight: 40 }}>{p.description}</p>

              <div className="mt" style={{ padding: 10, borderRadius: 12, background: 'rgba(7,11,26,.5)', border: '1px solid var(--line)' }}>
                <div className="row between">
                  <span className="small row" style={{ gap: 6 }}>
                    {p.repo_full_name ? <><Github size={14} /> {p.repo_full_name}</> : p.local_path ? <><FolderOpen size={14} /> {p.local_path}</> : <span className="faint">Sin conectar</span>}
                  </span>
                  <span className="tag" style={{ color: st[1], background: st[1] + '22' }}>
                    {p.sync_status === 'analizando' && <RefreshCw size={11} className="spin" style={{ marginRight: 4 }} />}{st[0]}
                  </span>
                </div>
                {Object.keys(p.languages || {}).length > 0 && <LangBar langs={p.languages} />}
                {p.last_commit_msg && <div className="small faint ellipsis" style={{ marginTop: 6 }}>⎇ {p.last_commit_msg} · {ago(p.synced_at)}</div>}
                {p.sync_error && <div className="small" style={{ marginTop: 6, color: p.sync_status === 'error' ? 'var(--bad)' : 'var(--warn)' }}>{p.sync_error}</div>}
              </div>

              <div className="row mt between wrap">
                <Link to={`/desafios?project=${p.id}`} className="small muted">🧩 {p.challenges} desafío(s)</Link>
                <div className="row">
                  {p.repo_url && <a className="btn sm icon-btn" href={p.repo_url} target="_blank" rel="noreferrer" title="Abrir repositorio"><ExternalLink size={14} /></a>}
                  {p.has_knowledge && <button className="btn sm" onClick={async () => setFicha(await api.get(`/api/projects/${p.id}`))}><BookOpen size={14} /> Ficha</button>}
                  {(p.repo_full_name || p.local_path) && <button className="btn sm icon-btn" title="Volver a analizar" disabled={['cola', 'analizando'].includes(p.sync_status)} onClick={() => sync(p)}><RefreshCw size={14} /></button>}
                  <button className="btn sm" onClick={() => nav('/nuevo')}><Sparkles size={14} /> Desafío</button>
                </div>
              </div>
            </motion.div>
          )
        })}
      </div>

      <ImportModal open={importing} onClose={() => setImporting(false)} onDone={() => { setImporting(false); reload() }} />

      <Modal open={!!ficha} onClose={() => setFicha(null)} title={ficha && `📚 Ficha de ${ficha.name}`} width={820}>
        {ficha && (
          <div className="stack">
            <div className="small muted">Generada leyendo {ficha.repo_full_name || ficha.local_path} · {ago(ficha.synced_at)} · coste acumulado {usd(ficha.sync_cost_usd, 4)}. Es lo que leen los agentes cuando eliges este proyecto en un desafío.</div>
            <Md>{ficha.knowledge}</Md>
            <details><summary className="small muted" style={{ cursor: 'pointer' }}>Estructura de archivos</summary>
              <pre style={{ fontFamily: 'var(--mono)', fontSize: 12, maxHeight: 320, overflow: 'auto', background: 'rgba(7,11,26,.6)', padding: 12, borderRadius: 10 }}>{ficha.file_tree}</pre>
            </details>
            <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn" onClick={() => setFicha(null)}>Cerrar</button></div>
          </div>
        )}
      </Modal>

      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? `Editar ${edit.name}` : 'Nuevo proyecto'}>
        {edit && <ProjectForm edit={edit} set={set} setEdit={setEdit} onSave={save} onDelete={async () => {
          if (!window.confirm('¿Eliminar el proyecto?')) return
          await api.del(`/api/projects/${edit.id}`); setEdit(null); reload()
        }} />}
      </Modal>
    </div>
  )
}

function LangBar({ langs }) {
  const total = Object.values(langs).reduce((a, b) => a + b, 0) || 1
  const colors = ['#8b5cf6', '#22d3ee', '#f472b6', '#fbbf24', '#4ade80', '#f97316', '#94a3b8', '#0ea5e9']
  const entries = Object.entries(langs).slice(0, 8)
  return (
    <div style={{ marginTop: 8 }}>
      <div style={{ display: 'flex', height: 6, borderRadius: 6, overflow: 'hidden' }}>
        {entries.map(([k, v], i) => <div key={k} style={{ width: `${(v / total) * 100}%`, background: colors[i] }} title={k} />)}
      </div>
      <div className="row wrap small faint" style={{ gap: 8, marginTop: 4 }}>
        {entries.slice(0, 4).map(([k, v], i) => <span key={k}><span style={{ color: colors[i] }}>●</span> {k} {Math.round((v / total) * 100)}%</span>)}
      </div>
    </div>
  )
}

function ProjectForm({ edit, set, setEdit, onSave, onDelete }) {
  const [folders, setFolders] = useState(null)
  useEffect(() => { api.get('/api/projects/local-folders').then(setFolders).catch(() => setFolders({ folders: [] })) }, [])
  return (
    <div className="stack">
      <div className="row" style={{ alignItems: 'flex-end' }}>
        <Field label="Icono"><input className="input" style={{ width: 70, textAlign: 'center', fontSize: 22 }} value={edit.icon} onChange={set('icon')} /></Field>
        <Field label="Color"><input type="color" className="input" style={{ width: 70, height: 46, padding: 4 }} value={edit.color} onChange={set('color')} /></Field>
        <div className="grow"><Field label="Nombre"><input className="input" value={edit.name} onChange={set('name')} /></Field></div>
      </div>
      <Field label="Descripción" hint="Un resumen tuyo. La ficha técnica se genera sola al conectar el código.">
        <textarea className="textarea" value={edit.description} onChange={set('description')} />
      </Field>
      <Field label="Repositorio de GitHub" hint="usuario/repo o la URL. Si es privado, añade un token de GitHub en RRHH → Claves API.">
        <input className="input" value={edit.repo_full_name} onChange={set('repo_full_name')} placeholder="bratneytg/Ganga" />
      </Field>
      <Field label="…o carpeta del servidor (solo lectura)" hint={folders?.folders?.length ? `Carpetas disponibles en ${folders.root}` : 'Configura MIEMPRESA_PROYECTOS en el .env del servidor para usar carpetas locales.'}>
        <select className="select" value={edit.local_path || ''} onChange={set('local_path')} disabled={!folders?.folders?.length}>
          <option value="">—</option>
          {(folders?.folders || []).map((f) => <option key={f} value={f}>{f}</option>)}
        </select>
      </Field>
      <div className="grid g2">
        <Field label="Fase"><select className="select" value={edit.stage} onChange={set('stage')}>{STAGES.map((s) => <option key={s}>{s}</option>)}</select></Field>
        <Field label="Repo (enlace)"><input className="input" value={edit.repo_url} onChange={set('repo_url')} placeholder="https://github.com/…" /></Field>
      </div>
      <div className="row"><Switch on={edit.auto_sync} onChange={(v) => setEdit({ ...edit, auto_sync: v })} /> Revisar cambios del código automáticamente (cada 12 h; solo se vuelve a resumir si hay commits nuevos)</div>
      <div className="row"><Switch on={edit.active} onChange={(v) => setEdit({ ...edit, active: v })} /> Activo</div>
      <div className="row between mt">
        {edit.id ? <button className="btn danger" onClick={onDelete}><Trash2 size={15} /> Eliminar</button> : <span />}
        <div className="row"><button className="btn" onClick={() => setEdit(null)}>Cancelar</button><button className="btn primary" onClick={onSave} disabled={!edit.name}>Guardar</button></div>
      </div>
    </div>
  )
}

function ImportModal({ open, onClose, onDone }) {
  const toast = useToast()
  const [owner, setOwner] = useState(localStorage.getItem('me.ghOwner') || '')
  const [data, setData] = useState(null)
  const [sel, setSel] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function load() {
    setLoading(true); setError('')
    try {
      const d = await api.get(`/api/projects/github/repos?owner=${encodeURIComponent(owner.trim())}`)
      setData(d); localStorage.setItem('me.ghOwner', owner.trim())
      setSel(d.repos.filter((r) => !r.linked_to).map((r) => r.full_name).slice(0, 0))
    } catch (e) { setError(e.message) } finally { setLoading(false) }
  }
  useEffect(() => { if (open && !data) load() }, [open]) // eslint-disable-line react-hooks/exhaustive-deps

  async function doImport() {
    try {
      const r = await api.post('/api/projects/import', { repos: sel, analyze: true })
      toast(`${r.length} proyecto(s) conectados. El servidor está leyendo el código…`, 'ok'); setSel([]); setData(null); onDone()
    } catch (e) { toast(e.message, 'error') }
  }
  const toggle = (f) => setSel(sel.includes(f) ? sel.filter((x) => x !== f) : [...sel, f])

  return (
    <Modal open={open} onClose={onClose} title="Importar de GitHub" width={720}>
      <div className="stack">
        <p className="small muted">Los repos con el mismo nombre que un proyecto que ya tienes (p. ej. «Ganga») se enlazan a él en vez de duplicarse.
          Para repos privados, añade antes un token de GitHub de <b>solo lectura</b> en RRHH → Claves API.</p>
        <div className="row">
          <input className="input" placeholder={data?.has_token ? 'Vacío = tus repos (con el token)' : 'Tu usuario de GitHub'} value={owner} onChange={(e) => setOwner(e.target.value)} />
          <button className="btn" onClick={load} disabled={loading}>{loading ? 'Buscando…' : 'Buscar'}</button>
        </div>
        {error && <div className="small" style={{ color: 'var(--bad)' }}>{error}</div>}
        {loading && !data ? <Loading /> : data && (
          data.repos.length === 0 ? <Empty emoji="🐙" title="No hay repositorios" /> : (
            <div className="stack" style={{ maxHeight: 420, overflowY: 'auto', gap: 6 }}>
              {data.repos.map((r) => (
                <label key={r.full_name} className="row" style={{ padding: 10, borderRadius: 12, background: sel.includes(r.full_name) ? 'rgba(139,92,246,.18)' : 'rgba(148,163,255,.05)', cursor: 'pointer', alignItems: 'flex-start' }}>
                  <input type="checkbox" checked={sel.includes(r.full_name)} onChange={() => toggle(r.full_name)} style={{ marginTop: 3 }} />
                  <div className="grow">
                    <div className="row wrap" style={{ gap: 6 }}><b>{r.name}</b>{r.private && <span className="tag" style={{ background: 'rgba(251,191,36,.18)', color: '#fbbf24' }}>privado</span>}
                      {r.language && <span className="tag" style={{ background: 'rgba(148,163,255,.12)' }}>{r.language}</span>}
                      {r.linked_to && <span className="tag" style={{ background: 'rgba(74,222,128,.15)', color: '#4ade80' }}>ya en {r.linked_to}</span>}</div>
                    {r.description && <div className="small muted">{r.description}</div>}
                    <div className="small faint">actualizado {ago(r.pushed_at)}</div>
                  </div>
                </label>
              ))}
            </div>
          )
        )}
        <div className="row between">
          <span className="small muted">{sel.length} seleccionado(s)</span>
          <div className="row"><button className="btn" onClick={onClose}>Cancelar</button>
            <button className="btn primary" disabled={!sel.length} onClick={doImport}><Github size={16} /> Conectar y analizar</button></div>
        </div>
      </div>
    </Modal>
  )
}
