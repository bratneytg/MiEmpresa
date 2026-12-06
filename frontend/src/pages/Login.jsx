import { motion } from 'framer-motion'
import { Fingerprint, LogIn, Server } from 'lucide-react'
import { useEffect, useState } from 'react'
import { bio, login } from '../lib/auth'
import { getServer, isNative, setServer } from '../lib/platform'

export default function Login() {
  const [server, setSrv] = useState(getServer())
  const [editServer, setEditServer] = useState(isNative && !getServer())
  const [username, setUsername] = useState(localStorage.getItem('me.user') || '')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(!!localStorage.getItem('me.remember'))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [bioReady, setBioReady] = useState(false)
  const [configured, setConfigured] = useState(true)

  useEffect(() => {
    if (bio.isEnabled()) { setBioReady(true); unlock() }
    if (!editServer) {
      fetch(getServer() + '/api/auth/status').then((r) => r.json()).then((d) => setConfigured(d.configured)).catch(() => {})
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function unlock() {
    setError('')
    try { await bio.unlock() } catch (e) { if (!/cancel/i.test(e.message)) setError(e.message) }
  }

  async function submit(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      await login(username.trim(), password, { remember })
    } catch (err) {
      setError(err.message)
    } finally { setBusy(false) }
  }

  function saveServer(e) {
    e.preventDefault()
    if (!/^https:\/\//.test(server.trim())) { setError('La dirección debe empezar por https://'); return }
    setServer(server); setEditServer(false); setError('')
    fetch(getServer() + '/api/auth/status').then((r) => r.json()).then((d) => setConfigured(d.configured))
      .catch(() => setError('No se encuentra el servidor en esa dirección'))
  }

  return (
    <div className="login-wrap">
      <motion.div className="card login-card" initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }}>
        <div className="login-hero">
          <motion.img src="./icon.svg" alt="" initial={{ rotate: -12, scale: .8 }} animate={{ rotate: 0, scale: 1 }} transition={{ type: 'spring' }} />
          <h1>MiEmpresa</h1>
          <p className="muted">Tu sede virtual con equipos de agentes</p>
        </div>

        {editServer ? (
          <form className="stack" onSubmit={saveServer}>
            <div className="row"><Server size={18} /><b>¿Dónde está tu servidor?</b></div>
            <input className="input" placeholder="https://hub.tu-red.ts.net:10000" value={server}
              onChange={(e) => setSrv(e.target.value)} autoCapitalize="none" inputMode="url" />
            {error && <div className="small" style={{ color: 'var(--bad)' }}>{error}</div>}
            <button className="btn primary big">Conectar</button>
          </form>
        ) : (
          <>
            {bioReady && (
              <div style={{ textAlign: 'center', marginBottom: 18 }}>
                <motion.div className="fingerprint" onClick={unlock} whileTap={{ scale: .92 }}>
                  <Fingerprint size={56} color="#22d3ee" />
                </motion.div>
                <div className="muted small">Toca para entrar con tu huella</div>
                <div className="row" style={{ margin: '18px 0 4px' }}><hr style={{ flex: 1, borderColor: 'var(--line)' }} /><span className="faint small">o con contraseña</span><hr style={{ flex: 1, borderColor: 'var(--line)' }} /></div>
              </div>
            )}
            {!configured && (
              <div className="card small" style={{ marginBottom: 14, borderColor: 'rgba(251,191,36,.5)' }}>
                Aún no hay usuario. Créalo en el servidor con:<br />
                <code style={{ fontFamily: 'var(--mono)' }}>docker compose exec api python -m app.cli crear-usuario</code>
              </div>
            )}
            <form className="stack" onSubmit={submit}>
              <input className="input" placeholder="Usuario" value={username} onChange={(e) => setUsername(e.target.value)}
                autoComplete="username" autoCapitalize="none" />
              <input className="input" type="password" placeholder="Contraseña" value={password}
                onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
              {!isNative && (
                <label className="row small muted" style={{ cursor: 'pointer' }}>
                  <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Recordarme en este dispositivo
                </label>
              )}
              {error && <div className="small" style={{ color: 'var(--bad)' }}>{error}</div>}
              <button className="btn primary big" disabled={busy || !username || !password}>
                <LogIn size={18} /> {busy ? 'Entrando…' : 'Entrar'}
              </button>
            </form>
            {isNative && (
              <button className="btn ghost sm mt" style={{ width: '100%' }} onClick={() => setEditServer(true)}>
                <Server size={14} /> Servidor: {getServer().replace('https://', '')}
              </button>
            )}
          </>
        )}
      </motion.div>
    </div>
  )
}
