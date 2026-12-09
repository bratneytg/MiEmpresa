import { AnimatePresence, motion } from 'framer-motion'
import { Check, Download, ExternalLink, FileCode2, FileSpreadsheet, FileText, GitPullRequest, RotateCcw, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { downloadFile, openExternal } from '../lib/download'
import { ago, usd } from '../lib/format'
import { useCompany } from '../lib/store'
import Avatar from './Avatar'
import { Field, Md, Modal, useToast } from './ui'

export const KIND = {
  informe: { label: 'Informe (Word)', icon: FileText, color: '#38bdf8', verb: 'Redactar el informe' },
  hoja: { label: 'Hoja de cálculo (Excel)', icon: FileSpreadsheet, color: '#4ade80', verb: 'Preparar las hojas' },
  codigo: { label: 'Código (Pull Request)', icon: FileCode2, color: '#a78bfa', verb: 'Implementar en el código' },
}
export const DSTATUS = {
  propuesto: ['Espera tu aprobación', '#fbbf24'], aprobado: ['En cola', '#94a3b8'], generando: ['Generándose…', '#22d3ee'],
  listo: ['Listo', '#4ade80'], error: ['Error', '#f87171'], descartado: ['Descartado', '#64748b'],
}
const STEPS = ['propuesto', 'aprobado', 'generando', 'listo']

/** El paso de la idea a la acción: el entregable de un departamento, con tu aprobación. */
export default function DeliverableCard({ initial, proposals = [], projects = [], color = '#8b5cf6', onChange }) {
  const toast = useToast()
  const [d, setD] = useState(initial)
  const [approving, setApproving] = useState(false)
  useEffect(() => setD(initial), [initial?.id, initial?.status]) // eslint-disable-line react-hooks/exhaustive-deps

  const busy = ['aprobado', 'generando'].includes(d.status)
  useEffect(() => {
    if (!busy) return
    const t = setInterval(async () => {
      try {
        const nd = await api.get(`/api/deliverables/${d.id}`)
        setD(nd)
        if (nd.status === 'listo') { toast('📦 Entregable listo', 'ok'); onChange?.() }
        if (nd.status === 'error') onChange?.()
      } catch { /* reintenta */ }
    }, 2500)
    return () => clearInterval(t)
  }, [busy, d.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const k = KIND[d.kind] || KIND.informe
  const st = DSTATUS[d.status] || DSTATUS.propuesto
  const stepIdx = STEPS.indexOf(d.status)

  async function discard() {
    try { setD(await api.post(`/api/deliverables/${d.id}/discard`)); onChange?.() } catch (e) { toast(e.message, 'error') }
  }

  return (
    <motion.div className="card deliverable" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
      style={{ borderColor: st[1] + '77', background: `linear-gradient(135deg, ${k.color}14, rgba(18,26,54,.85) 55%)` }}>
      <div className="row wrap between" style={{ alignItems: 'flex-start' }}>
        <div className="row" style={{ alignItems: 'flex-start' }}>
          <div className="dept-icon" style={{ background: k.color + '26', color: k.color }}><k.icon size={22} /></div>
          <div className="grow">
            <div className="small muted">📦 Entregable · {k.label}</div>
            <h3 style={{ marginTop: 2 }}>{d.title}</h3>
          </div>
        </div>
        <span className="tag" style={{ color: st[1], background: st[1] + '22' }}>{st[0]}</span>
      </div>

      {d.status !== 'descartado' && d.status !== 'error' && (
        <div className="dl-steps mt">
          {STEPS.map((s, i) => (
            <div key={s} className={`dl-step ${i < stepIdx || d.status === 'listo' ? 'done' : i === stepIdx ? 'now' : ''}`}>
              <span />{['Propuesto', 'Aprobado', 'Generando', 'Listo'][i]}
            </div>
          ))}
        </div>
      )}

      {d.proposal && (
        <div className="row small muted mt" style={{ gap: 8 }}>
          <Avatar seed={d.proposal.avatar_seed} color={color} size={24} maverick={d.proposal.is_maverick} />
          Solución de <b style={{ color: 'var(--text)' }}>{d.proposal.agent}</b>{d.proposal.rank === 1 ? ' · 🥇 ganadora' : d.proposal.rank ? ` · puesto ${d.proposal.rank}` : ''}
        </div>
      )}

      {d.status === 'propuesto' && (
        <>
          <div className="mt"><Md>{d.plan}</Md></div>
          <div className="row wrap mt" style={{ justifyContent: 'flex-end' }}>
            <button className="btn sm danger" onClick={discard}><X size={14} /> Descartar</button>
            <button className="btn primary" onClick={() => setApproving(true)}><Check size={16} /> Aprobar y {k.verb.toLowerCase()}</button>
          </div>
        </>
      )}

      {busy && (
        <div className="mt row small" style={{ color: 'var(--accent2)' }}>
          {d.status === 'aprobado' ? 'En cola en el servidor' : `${k.verb}… puedes cerrar la app`} <span className="thinking"><span /><span /><span /></span>
        </div>
      )}

      {d.status === 'error' && (
        <div className="mt">
          <div className="small" style={{ padding: 12, borderRadius: 12, background: 'rgba(248,113,113,.1)', border: '1px solid rgba(248,113,113,.4)' }}>⚠️ {d.error}</div>
          <div className="row mt" style={{ justifyContent: 'flex-end' }}><button className="btn sm" onClick={() => setApproving(true)}><RotateCcw size={14} /> Reintentar</button></div>
        </div>
      )}

      {d.status === 'listo' && <Result d={d} />}

      {['listo', 'descartado'].includes(d.status) && (
        <div className="row wrap mt between">
          <span className="small faint">{d.model_label && `🧠 ${d.model_label} · `}{usd(d.cost_usd, 4)}{d.finished_at && ` · ${ago(d.finished_at)}`}</span>
          <button className="btn sm" onClick={() => setApproving(true)}><RotateCcw size={14} /> {d.status === 'descartado' ? 'Recuperar y generar' : 'Rehacer con cambios'}</button>
        </div>
      )}

      <ApproveModal open={approving} d={d} proposals={proposals} projects={projects} onClose={() => setApproving(false)}
        onDone={(nd) => { setD(nd); setApproving(false); onChange?.() }} />
    </motion.div>
  )
}

function Result({ d }) {
  const toast = useToast()
  const [tab, setTab] = useState(d.kind === 'hoja' ? 'hoja' : d.kind === 'codigo' ? 'codigo' : 'doc')
  async function dl(name) {
    try { await downloadFile(d.id, name) } catch (e) { toast(e.message, 'error') }
  }
  const sheets = d.preview?.sheets || []
  const files = d.preview?.files || []
  return (
    <div className="mt stack">
      {d.summary && <div style={{ lineHeight: 1.55 }}>{d.summary}</div>}
      {d.error && <div className="small" style={{ color: 'var(--warn)' }}>⚠️ {d.error}</div>}
      <div className="row wrap" style={{ gap: 8 }}>
        {d.pr_url && <button className="btn primary sm" onClick={() => openExternal(d.pr_url)}><GitPullRequest size={15} /> Revisar el Pull Request</button>}
        {d.files.map((f) => (
          <button key={f.name} className="btn sm" onClick={() => dl(f.name)} title={`${(f.size / 1024).toFixed(1)} KB`}>
            <Download size={14} /> {f.name}
          </button>
        ))}
      </div>
      {d.pr_url && <div className="small muted">El código está en la rama <code>{d.branch}</code>. No se ha tocado tu rama principal: revísalo y fusiónalo tú en GitHub si te convence.</div>}
      <div className="tabs" style={{ marginBottom: 0 }}>
        {sheets.length > 0 && <button className={`tab ${tab === 'hoja' ? 'on' : ''}`} onClick={() => setTab('hoja')}>📊 Hojas</button>}
        {files.length > 0 && <button className={`tab ${tab === 'codigo' ? 'on' : ''}`} onClick={() => setTab('codigo')}>🧩 Archivos ({files.length})</button>}
        {d.content_md && <button className={`tab ${tab === 'doc' ? 'on' : ''}`} onClick={() => setTab('doc')}>📄 Documento</button>}
      </div>
      <AnimatePresence mode="wait">
        <motion.div key={tab} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {tab === 'doc' && <div className="dl-doc"><Md>{d.content_md}</Md></div>}
          {tab === 'hoja' && <Sheets sheets={sheets} />}
          {tab === 'codigo' && <CodeFiles files={files} />}
        </motion.div>
      </AnimatePresence>
    </div>
  )
}

function Sheets({ sheets }) {
  const [i, setI] = useState(0)
  const s = sheets[i]
  if (!s) return null
  return (
    <div>
      <div className="row wrap" style={{ gap: 6, marginBottom: 8 }}>
        {sheets.map((x, j) => <span key={j} className={`chip click ${i === j ? 'on' : ''}`} onClick={() => setI(j)}>{x.name}</span>)}
      </div>
      <div className="dl-table-wrap">
        <table className="dl-table">
          <thead><tr><th>#</th>{s.columns.map((c, j) => <th key={j}>{c}</th>)}</tr></thead>
          <tbody>
            {s.rows.map((r, ri) => (
              <tr key={ri}><td className="faint">{ri + 2}</td>{(Array.isArray(r) ? r : []).map((v, ci) => (
                <td key={ci} className={String(v).startsWith('=') ? 'formula' : typeof v === 'number' ? 'num' : ''}>{String(v ?? '')}</td>
              ))}</tr>
            ))}
          </tbody>
        </table>
      </div>
      {s.notes && <div className="small muted" style={{ marginTop: 6 }}>💡 {s.notes}</div>}
      <div className="small faint" style={{ marginTop: 4 }}>Vista previa: las fórmulas (en morado) se calculan al abrir el Excel.</div>
    </div>
  )
}

function CodeFiles({ files }) {
  const [open, setOpen] = useState(0)
  const ACT = { crear: ['＋ nuevo', '#4ade80'], modificar: ['✎ modificado', '#fbbf24'], borrar: ['－ borrado', '#f87171'] }
  return (
    <div className="stack" style={{ gap: 8 }}>
      {files.map((f, i) => (
        <div key={f.path} className="dl-file">
          <button className="dl-file-head" onClick={() => setOpen(open === i ? -1 : i)}>
            <code>{f.path}</code><span className="tag" style={{ color: ACT[f.action]?.[1], background: (ACT[f.action]?.[1] || '#888') + '22' }}>{ACT[f.action]?.[0] || f.action}</span>
          </button>
          {open === i && f.action !== 'borrar' && <pre className="dl-code">{f.content}</pre>}
        </div>
      ))}
    </div>
  )
}

function ApproveModal({ open, d, proposals, projects, onClose, onDone }) {
  const toast = useToast()
  const { models, deptById } = useCompany()
  const [kind, setKind] = useState(d.kind)
  const [proposalId, setProposalId] = useState(d.proposal_id)
  const [projectId, setProjectId] = useState(d.project?.id || '')
  const [instructions, setInstructions] = useState(d.instructions || '')
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (open) { setKind(d.kind); setProposalId(d.proposal_id); setProjectId(d.project?.id || ''); setInstructions(d.instructions || '') } }, [open]) // eslint-disable-line react-hooks/exhaustive-deps
  const dept = deptById[d.department_id]
  const exec = models.find((m) => m.id === (dept?.executor_model_id || dept?.moderator_model_id))
  const repoProjects = projects.filter((p) => p.repo_full_name)

  async function go() {
    setBusy(true)
    try {
      const nd = await api.post(`/api/deliverables/${d.id}/approve`, {
        kind, proposal_id: proposalId, project_id: kind === 'codigo' ? Number(projectId) || 0 : null, instructions,
      })
      toast('Aprobado: el servidor lo está preparando', 'ok')
      onDone(nd)
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  return (
    <Modal open={open} onClose={onClose} title="✅ Aprobar el entregable" width={640}>
      <div className="stack">
        <p className="small muted">Al aprobar, el servidor genera el entregable con IA (tiene coste de API). {kind === 'codigo'
          ? 'El código se sube a una rama nueva y se abre un Pull Request: tu rama principal no se toca y fusionarlo es decisión tuya.'
          : 'Solo se crean archivos para que los descargues: no se envía ni se publica nada.'}</p>
        <Field label="Qué solución">
          <select className="select" value={proposalId || ''} onChange={(e) => setProposalId(Number(e.target.value))}>
            {proposals.map((p) => <option key={p.id} value={p.id}>{p.rank ? `#${p.rank} · ` : ''}{p.agent?.name}: {p.title}</option>)}
          </select>
        </Field>
        <Field label="Formato">
          <div className="grid g3">
            {Object.entries(KIND).map(([key, v]) => (
              <button type="button" key={key} className="card" onClick={() => setKind(key)}
                style={{ padding: 10, cursor: 'pointer', textAlign: 'left', borderColor: kind === key ? v.color : undefined, background: kind === key ? v.color + '1f' : undefined }}>
                <v.icon size={18} color={v.color} /><div className="small" style={{ fontWeight: 650, marginTop: 4 }}>{v.label}</div>
              </button>
            ))}
          </div>
        </Field>
        {kind === 'codigo' && (
          <Field label="Repositorio" hint={repoProjects.length ? 'Sin repositorio se entrega como .zip.' : 'Conecta tus proyectos a GitHub en Proyectos para abrir Pull Requests.'}>
            <select className="select" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              <option value="">Ninguno: solo descargar el código</option>
              {repoProjects.map((p) => <option key={p.id} value={p.id}>{p.icon} {p.name} ({p.repo_full_name})</option>)}
            </select>
          </Field>
        )}
        <Field label="Indicaciones (opcional)" hint="Lo que quieras que tenga en cuenta: tono, alcance, datos, qué no tocar…">
          <textarea className="textarea" value={instructions} onChange={(e) => setInstructions(e.target.value)} placeholder="Ej.: precios en euros con IVA; no cambies la pantalla de login" />
        </Field>
        <div className="small faint">🧠 Lo hará: {exec ? exec.label : 'el modelo por defecto'}{dept && ` (RRHH → ${dept.name})`}</div>
        <div className="row" style={{ justifyContent: 'flex-end' }}>
          <button className="btn" onClick={onClose}>Cancelar</button>
          <button className="btn primary" disabled={busy || !proposalId} onClick={go}><Check size={16} /> Aprobar y generar</button>
        </div>
      </div>
    </Modal>
  )
}

export function ProposeDeliverable({ analysisId, onCreated }) {
  const toast = useToast()
  return (
    <button className="btn" onClick={async () => {
      try { await api.post(`/api/analyses/${analysisId}/deliverable`); onCreated?.() } catch (e) { toast(e.message, 'error') }
    }}><ExternalLink size={15} /> Preparar entregable de esta solución</button>
  )
}
