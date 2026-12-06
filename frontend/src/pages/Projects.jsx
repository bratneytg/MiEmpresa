import { motion } from 'framer-motion'
import { ExternalLink, Pencil, Plus, Sparkles, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Field, Modal, Switch, useToast } from '../components/ui'
import { api } from '../lib/api'
import { useCompany } from '../lib/store'

const STAGES = ['idea', 'desarrollo', 'beta', 'lanzado', 'pausado']
const STAGE_COLOR = { idea: '#94a3b8', desarrollo: '#22d3ee', beta: '#a78bfa', lanzado: '#4ade80', pausado: '#64748b' }

export default function Projects() {
  const toast = useToast()
  const nav = useNavigate()
  const { projects, reload } = useCompany()
  const [edit, setEdit] = useState(null)
  const set = (k) => (e) => setEdit({ ...edit, [k]: e?.target ? e.target.value : e })

  async function save() {
    try {
      if (edit.id) await api.put(`/api/projects/${edit.id}`, edit)
      else await api.post('/api/projects', edit)
      setEdit(null); reload(); toast('Proyecto guardado', 'ok')
    } catch (e) { toast(e.message, 'error') }
  }

  return (
    <div>
      <div className="page-head">
        <div><div className="eyebrow">Cartera</div><h1>Proyectos</h1><p>Tus apps. Vincúlalas a los desafíos, juntas o por separado.</p></div>
        <button className="btn primary" onClick={() => setEdit({ name: '', description: '', repo_url: '', stage: 'desarrollo', color: '#22d3ee', icon: '📦', active: true })}><Plus size={17} /> Añadir</button>
      </div>
      <div className="grid g3">
        {projects.map((p, i) => (
          <motion.div key={p.id} className="card dept-card" initial={{ opacity: 0, y: 12 }} animate={{ opacity: p.active ? 1 : .5, y: 0 }} transition={{ delay: i * .04 }}>
            <div className="dept-glow" style={{ background: `radial-gradient(circle at 100% 0, ${p.color}, transparent 70%)` }} />
            <div className="row">
              <div className="dept-icon" style={{ background: p.color + '30', border: `1px solid ${p.color}66` }}>{p.icon}</div>
              <div className="grow"><h3>{p.name}</h3>
                <span className="tag" style={{ color: STAGE_COLOR[p.stage], background: (STAGE_COLOR[p.stage] || '#888') + '22' }}>{p.stage}</span></div>
              <button className="btn sm icon-btn" onClick={() => setEdit(p)}><Pencil size={14} /></button>
            </div>
            <p className="small muted mt" style={{ minHeight: 40 }}>{p.description}</p>
            <div className="row mt between">
              <Link to={`/desafios?project=${p.id}`} className="small muted">🧩 {p.challenges} desafío(s)</Link>
              <div className="row">
                {p.repo_url && <a className="btn sm icon-btn" href={p.repo_url} target="_blank" rel="noreferrer"><ExternalLink size={14} /></a>}
                <button className="btn sm" onClick={() => nav('/nuevo')}><Sparkles size={14} /> Desafío</button>
              </div>
            </div>
          </motion.div>
        ))}
      </div>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? `Editar ${edit.name}` : 'Nuevo proyecto'}>
        {edit && (
          <div className="stack">
            <div className="row" style={{ alignItems: 'flex-end' }}>
              <Field label="Icono"><input className="input" style={{ width: 70, textAlign: 'center', fontSize: 22 }} value={edit.icon} onChange={set('icon')} /></Field>
              <Field label="Color"><input type="color" className="input" style={{ width: 70, height: 46, padding: 4 }} value={edit.color} onChange={set('color')} /></Field>
              <div className="grow"><Field label="Nombre"><input className="input" value={edit.name} onChange={set('name')} /></Field></div>
            </div>
            <Field label="Descripción" hint="Los agentes la leen cuando vinculas el proyecto a un desafío.">
              <textarea className="textarea" value={edit.description} onChange={set('description')} />
            </Field>
            <div className="grid g2">
              <Field label="Repositorio"><input className="input" value={edit.repo_url} onChange={set('repo_url')} placeholder="https://github.com/…" /></Field>
              <Field label="Fase"><select className="select" value={edit.stage} onChange={set('stage')}>{STAGES.map((s) => <option key={s}>{s}</option>)}</select></Field>
            </div>
            <div className="row"><Switch on={edit.active} onChange={set('active')} /> Activo</div>
            <div className="row between mt">
              {edit.id ? <button className="btn danger" onClick={async () => {
                if (!window.confirm('¿Eliminar el proyecto?')) return
                await api.del(`/api/projects/${edit.id}`); setEdit(null); reload()
              }}><Trash2 size={15} /> Eliminar</button> : <span />}
              <div className="row"><button className="btn" onClick={() => setEdit(null)}>Cancelar</button><button className="btn primary" onClick={save} disabled={!edit.name}>Guardar</button></div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
