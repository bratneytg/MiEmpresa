import { App as CapApp } from '@capacitor/app'
import { Fingerprint } from 'lucide-react'
import { useEffect, useState } from 'react'
import { HashRouter, Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { Modal, ToastProvider, useToast } from './components/ui'
import { bio, expire, restoreWebSession, session } from './lib/auth'
import { isNative } from './lib/platform'
import { CompanyProvider } from './lib/store'
import ChallengeDetail from './pages/ChallengeDetail'
import Challenges from './pages/Challenges'
import Costs from './pages/Costs'
import Dashboard from './pages/Dashboard'
import Deliverables from './pages/Deliverables'
import HR from './pages/HR'
import Login from './pages/Login'
import NewChallenge from './pages/NewChallenge'
import Projects from './pages/Projects'
import Settings from './pages/Settings'

const LOCK_AFTER_MS = 5 * 60 * 1000

function BioOffer() {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  useEffect(() => {
    if (isNative && !bio.isEnabled() && !localStorage.getItem('me.bioAsked')) {
      bio.available().then((ok) => ok && setOpen(true))
    }
  }, [])
  const close = () => { localStorage.setItem('me.bioAsked', '1'); setOpen(false) }
  return (
    <Modal open={open} onClose={close}>
      <div className="stack" style={{ textAlign: 'center' }}>
        <div className="fingerprint"><Fingerprint size={56} color="#22d3ee" /></div>
        <h2 style={{ margin: 0 }}>¿Entrar con huella la próxima vez?</h2>
        <p className="muted small">La sesión se guarda cifrada en el almacén seguro del móvil y solo se abre con tu huella.</p>
        <button className="btn primary big" onClick={async () => {
          try { await bio.enable(); toast('Huella activada', 'ok') } catch { toast('No se activó la huella', 'error') }
          close()
        }}>Activar huella</button>
        <button className="btn ghost" onClick={close}>Ahora no</button>
      </div>
    </Modal>
  )
}

export default function App() {
  const [authed, setAuthed] = useState(!!session.token)
  const [booting, setBooting] = useState(true)

  useEffect(() => session.onChange(setAuthed), [])
  useEffect(() => { restoreWebSession().finally(() => setBooting(false)) }, [])

  // Android: al volver a la app tras 5 minutos en segundo plano, se vuelve a pedir la huella.
  useEffect(() => {
    if (!isNative) return
    let hiddenAt = 0
    const sub = CapApp.addListener('appStateChange', ({ isActive }) => {
      if (!isActive) hiddenAt = Date.now()
      else if (hiddenAt && Date.now() - hiddenAt > LOCK_AFTER_MS && bio.isEnabled()) expire()
    })
    return () => { sub.then((s) => s.remove()) }
  }, [])

  if (booting) {
    return <div className="login-wrap"><img src="./icon.svg" alt="" width="72" className="spin" style={{ animationDuration: '3s' }} /></div>
  }

  return (
    <ToastProvider>
      {!authed ? <Login /> : (
        <CompanyProvider>
          <BioOffer />
          <HashRouter>
            <Routes>
              <Route element={<Layout />}>
                <Route index element={<Dashboard />} />
                <Route path="desafios" element={<Challenges />} />
                <Route path="desafios/:id" element={<ChallengeDetail />} />
                <Route path="nuevo" element={<NewChallenge />} />
                <Route path="entregables" element={<Deliverables />} />
                <Route path="rrhh" element={<HR />} />
                <Route path="proyectos" element={<Projects />} />
                <Route path="costes" element={<Costs />} />
                <Route path="ajustes" element={<Settings />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </HashRouter>
        </CompanyProvider>
      )}
    </ToastProvider>
  )
}
