import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api } from './api'

const CompanyCtx = createContext(null)

/** Datos compartidos: departamentos (con agentes), modelos y proyectos. */
export function CompanyProvider({ children }) {
  const [data, setData] = useState({ departments: [], models: [], projects: [], pending: 0, toApprove: 0, loaded: false })
  const reload = useCallback(async () => {
    const [departments, models, projects, pending, toApprove] = await Promise.all([
      api.get('/api/hr/departments'), api.get('/api/hr/models'), api.get('/api/projects'),
      api.get('/api/hr/requests?status=pendiente'), api.get('/api/deliverables?status=propuesto'),
    ])
    setData({ departments, models, projects, pending: pending.length, toApprove: toApprove.length, loaded: true })
  }, [])
  useEffect(() => { reload().catch(() => {}) }, [reload])
  useEffect(() => {
    const t = setInterval(() => Promise.all([api.get('/api/hr/requests?status=pendiente'), api.get('/api/deliverables?status=propuesto')])
      .then(([r, dl]) => setData((d) => ({ ...d, pending: r.length, toApprove: dl.length }))).catch(() => {}), 30000)
    return () => clearInterval(t)
  }, [])

  const deptById = Object.fromEntries(data.departments.map((d) => [d.id, d]))
  const agentById = Object.fromEntries(data.departments.flatMap((d) => d.agents.map((a) => [a.id, { ...a, dept: d }])))
  return <CompanyCtx.Provider value={{ ...data, deptById, agentById, reload }}>{children}</CompanyCtx.Provider>
}

export const useCompany = () => useContext(CompanyCtx)

/** Carga una ruta de la API; con `poll` (ms) se refresca mientras `pollWhile(data)` sea cierto. */
export function useApi(path, { poll, pollWhile } = {}) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const alive = useRef(true)
  const load = useCallback(async () => {
    if (!path) return
    try {
      const data = await api.get(path)
      if (alive.current) setState({ data, error: null, loading: false })
      return data
    } catch (e) {
      if (alive.current) setState((s) => ({ ...s, error: e.message, loading: false }))
    }
  }, [path])
  useEffect(() => {
    alive.current = true
    load()
    return () => { alive.current = false }
  }, [load])
  useEffect(() => {
    if (!poll) return
    const t = setInterval(() => {
      if (!pollWhile || pollWhile(state.data)) load()
    }, poll)
    return () => clearInterval(t)
  }, [poll, pollWhile, load, state.data])
  return { ...state, reload: load, setData: (data) => setState((s) => ({ ...s, data })) }
}
