import { expire, refresh, session } from './auth'
import { getServer } from './platform'

async function request(method, path, body, retry = true) {
  const headers = { 'content-type': 'application/json' }
  if (session.token) headers.authorization = `Bearer ${session.token}`
  let res
  try {
    res = await fetch(getServer() + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new Error('No se puede conectar con el servidor')
  }
  if (res.status === 401 && retry) {
    try {
      await refresh()
    } catch {
      expire()
      throw new Error('Sesión caducada')
    }
    return request(method, path, body, false)
  }
  let data = null
  try { data = await res.json() } catch { /* sin cuerpo */ }
  if (!res.ok) {
    const detail = Array.isArray(data?.detail) ? data.detail.map((d) => d.msg).join(', ') : data?.detail
    throw new Error(detail || `Error ${res.status}`)
  }
  return data
}

export const api = {
  get: (p) => request('GET', p),
  post: (p, b = {}) => request('POST', p, b),
  put: (p, b) => request('PUT', p, b),
  del: (p) => request('DELETE', p),
}
