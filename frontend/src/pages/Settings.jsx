import { Fingerprint, LogOut, MonitorSmartphone, Server, ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Field, Switch, useToast } from '../components/ui'
import { api } from '../lib/api'
import { bio, logout, session } from '../lib/auth'
import { ago } from '../lib/format'
import { getServer, isNative, setServer } from '../lib/platform'
import { useApi } from '../lib/store'

export default function Settings() {
  const toast = useToast()
  const [bioOn, setBioOn] = useState(bio.isEnabled())
  const [bioAvail, setBioAvail] = useState(false)
  const [server, setSrv] = useState(getServer())
  const [pw, setPw] = useState({ current_password: '', new_password: '', repeat: '' })
  const { data: sessions, reload } = useApi('/api/auth/sessions')

  useEffect(() => { bio.available().then(setBioAvail) }, [])

  async function toggleBio(v) {
    try {
      if (v) { await bio.enable(); toast('Huella activada', 'ok') } else { await bio.disable(); toast('Huella desactivada') }
      setBioOn(bio.isEnabled())
    } catch { toast('No se pudo cambiar', 'error') }
  }

  async function changePw(e) {
    e.preventDefault()
    if (pw.new_password !== pw.repeat) return toast('Las contraseñas no coinciden', 'error')
    try {
      await api.post('/api/auth/change-password', { current_password: pw.current_password, new_password: pw.new_password })
      toast('Contraseña cambiada. Se han cerrado las demás sesiones.', 'ok')
      setPw({ current_password: '', new_password: '', repeat: '' })
      await logout()
    } catch (err) { toast(err.message, 'error') }
  }

  return (
    <div>
      <div className="page-head"><div><div className="eyebrow">Tu cuenta</div><h1>Ajustes</h1><p>Sesión, seguridad y conexión.</p></div></div>
      <div className="grid g2">
        <div className="stack">
          {isNative && (
            <div className="card stack">
              <h3><Fingerprint size={18} /> Huella</h3>
              <div className="row">
                <div className="grow small muted">{bioAvail ? 'Entra con tu huella. Al volver tras 5 minutos fuera se vuelve a pedir.' : 'Este móvil no tiene huella configurada.'}</div>
                <Switch on={bioOn} disabled={!bioAvail} onChange={toggleBio} />
              </div>
            </div>
          )}
          {isNative && (
            <div className="card stack">
              <h3><Server size={18} /> Servidor</h3>
              <input className="input" value={server} onChange={(e) => setSrv(e.target.value)} />
              <button className="btn" onClick={() => { setServer(server); toast('Servidor guardado', 'ok') }}>Guardar</button>
            </div>
          )}
          <form className="card stack" onSubmit={changePw}>
            <h3><ShieldCheck size={18} /> Cambiar contraseña</h3>
            <Field label="Actual"><input className="input" type="password" autoComplete="current-password" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} /></Field>
            <Field label="Nueva (mín. 10 caracteres)"><input className="input" type="password" autoComplete="new-password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></Field>
            <Field label="Repite la nueva"><input className="input" type="password" autoComplete="new-password" value={pw.repeat} onChange={(e) => setPw({ ...pw, repeat: e.target.value })} /></Field>
            <button className="btn primary" disabled={pw.new_password.length < 10}>Cambiar</button>
          </form>
        </div>
        <div className="stack">
          <div className="card">
            <h3><MonitorSmartphone size={18} /> Sesiones abiertas</h3>
            <div className="stack mt">
              {(sessions || []).map((s) => (
                <div key={s.id} className="row" style={{ padding: 10, borderRadius: 12, background: 'rgba(148,163,255,.05)' }}>
                  <span style={{ fontSize: 20 }}>{/Android/.test(s.device) ? '📱' : /Windows/.test(s.device) ? '🖥️' : '🌐'}</span>
                  <div className="grow"><div className="ellipsis small">{s.device || 'Dispositivo'}</div><div className="small faint">{ago(s.created_at)}</div></div>
                  <button className="btn sm danger" onClick={async () => { await api.del(`/api/auth/sessions/${s.id}`); reload() }}>Cerrar</button>
                </div>
              ))}
            </div>
          </div>
          <div className="card row">
            <div className="grow"><b>👤 {session.username}</b><div className="small muted">Conectado</div></div>
            <button className="btn danger" onClick={logout}><LogOut size={16} /> Salir</button>
          </div>
        </div>
      </div>
    </div>
  )
}
